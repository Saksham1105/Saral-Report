"""LLM client abstraction, secure API key loading, and disk caching."""

from __future__ import annotations

import hashlib
import json
import os
import random
import re
import time
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any, Callable

RETRYABLE_STATUS_CODES = {429, 503}
NON_RETRYABLE_STATUS_CODES = {400, 401, 403, 404}


class LLMAPIError(RuntimeError):
    """Error raised when an LLM API call fails permanently or exhausts retries."""

    def __init__(self, message: str, status_code: int | None = None, attempts: int = 1) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.attempts = attempts


def _extract_status_code(exc: Exception) -> int | None:
    """Extract HTTP status code from an SDK or HTTP exception."""
    for attr in ("code", "status_code"):
        val = getattr(exc, attr, None)
        if isinstance(val, int):
            return val
    resp = getattr(exc, "response", None)
    if resp is not None:
        val = getattr(resp, "status_code", None)
        if isinstance(val, int):
            return val
    return None


def _parse_delay_seconds(raw: Any) -> float | None:
    """Parse a retry delay string (e.g. '45s', '120.5', '2m', '1h') into seconds."""
    if raw is None:
        return None
    text = str(raw).strip()
    m = re.match(r"^([0-9]+(?:\.[0-9]+)?)\s*(s|m|h)?$", text, flags=re.IGNORECASE)
    if not m:
        return None
    val = float(m.group(1))
    unit = (m.group(2) or "s").lower()
    if unit == "m":
        val *= 60.0
    elif unit == "h":
        val *= 3600.0
    return max(0.0, val)


def _extract_details_dicts(exc: Exception) -> list[dict[str, Any]]:
    """Collect structured error JSON dicts from an exception if present."""
    found: list[dict[str, Any]] = []
    for attr in ("details", "response_json"):
        obj = getattr(exc, attr, None)
        if isinstance(obj, dict):
            found.append(obj)
            err = obj.get("error")
            if isinstance(err, dict):
                found.append(err)
    return found


def _extract_retry_after(exc: Exception) -> float | None:
    """Extract Retry-After hint (in seconds) from response headers, error details, or message."""
    resp = getattr(exc, "response", None)
    headers = getattr(resp, "headers", None) if resp is not None else None
    if headers:
        for key in ("retry-after", "Retry-After"):
            val = headers.get(key) if hasattr(headers, "get") else None
            parsed = _parse_delay_seconds(val)
            if parsed is not None:
                return parsed

    for err_dict in _extract_details_dicts(exc):
        for detail in err_dict.get("details", []) or []:
            if isinstance(detail, dict) and "retryDelay" in detail:
                parsed = _parse_delay_seconds(detail["retryDelay"])
                if parsed is not None:
                    return parsed

    msg = f"{getattr(exc, 'message', '') or ''} {exc}"
    for pat in (
        r"retryDelay['\":\s]+([0-9]+(?:\.[0-9]+)?\s*[smh]?)",
        r"retry\s+in\s+([0-9]+(?:\.[0-9]+)?)\s*s",
    ):
        m = re.search(pat, msg, flags=re.IGNORECASE)
        if m:
            parsed = _parse_delay_seconds(m.group(1))
            if parsed is not None:
                return parsed
    return None


def _is_daily_quota_error(exc: Exception) -> bool:
    """Return True if the exception indicates a daily quota exhaustion."""
    daily_markers = ("perday", "per_day", "requests per day", "generaterequestsperday", "daily quota", "rpd")
    for err_dict in _extract_details_dicts(exc):
        for detail in err_dict.get("details", []) or []:
            if not isinstance(detail, dict):
                continue
            for violation in detail.get("violations", []) or []:
                if isinstance(violation, dict):
                    qid = str(violation.get("quotaId", "")).lower()
                    if any(marker in qid for marker in daily_markers):
                        return True
    combined = f"{getattr(exc, 'message', '') or ''} {exc}".lower()
    return any(marker in combined for marker in daily_markers)


def _format_reset_duration(seconds: float | None) -> str:
    """Format a retry/reset duration in seconds for error messages."""
    if seconds is None:
        return "unknown (daily quota resets at provider window)"
    if seconds >= 3600:
        return f"{seconds:.0f}s (~{seconds / 3600:.1f}h)"
    if seconds >= 60:
        return f"{seconds:.0f}s (~{seconds / 60:.1f}m)"
    return f"{seconds:.0f}s"


def call_with_retry(
    fn: Callable[[], Any],
    *,
    max_attempts: int = 6,
    base_delay: float = 2.0,
    max_delay: float = 60.0,
    max_retry_wait: float = 120.0,
    sleep_fn: Callable[[float], None] = time.sleep,
    rand_fn: Callable[[float, float], float] = random.uniform,
) -> tuple[Any, dict[str, int]]:
    """Retry on 429/503 only for short waits (<= max_retry_wait); fail immediately on daily quota or long waits."""
    for attempt in range(1, max_attempts + 1):
        try:
            result = fn()
            return result, {"attempts": attempt, "retries": attempt - 1}
        except Exception as exc:
            code = _extract_status_code(exc)
            if code in NON_RETRYABLE_STATUS_CODES or code not in RETRYABLE_STATUS_CODES:
                raise LLMAPIError(
                    f"LLM API request failed without retry (status_code={code}, attempts={attempt}): {exc}",
                    status_code=code,
                    attempts=attempt,
                ) from exc
            hint = _extract_retry_after(exc)
            if _is_daily_quota_error(exc) or (hint is not None and hint > max_retry_wait):
                reset_str = _format_reset_duration(hint)
                raise LLMAPIError(
                    f"LLM API daily quota exhausted (status_code={code}, attempts={attempt}, reset_in={reset_str}): {exc}",
                    status_code=code,
                    attempts=attempt,
                ) from exc
            if attempt >= max_attempts:
                raise LLMAPIError(
                    f"LLM API request failed after {attempt} attempts (status_code={code}, attempts={attempt}): {exc}",
                    status_code=code,
                    attempts=attempt,
                ) from exc
            exp_delay = min(max_delay, base_delay * (2 ** (attempt - 1)))
            jitter = rand_fn(0.0, min(1.0, exp_delay * 0.25))
            delay = max(hint, exp_delay + jitter) if hint is not None else (exp_delay + jitter)
            sleep_fn(delay)
    raise AssertionError("Unreachable")


def load_gemini_api_key(dotenv_path: Path = Path(".env")) -> str:
    """Load GEMINI_API_KEY from environment or gitignored .env without logging it."""
    env_val = os.environ.get("GEMINI_API_KEY", "").strip()
    if env_val:
        return env_val
    if dotenv_path.exists():
        for line in dotenv_path.read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if not stripped or stripped.startswith("#") or "=" not in stripped:
                continue
            key, val = stripped.split("=", 1)
            if key.strip() == "GEMINI_API_KEY":
                cleaned = val.strip().strip('"').strip("'")
                if cleaned:
                    return cleaned
    raise RuntimeError("GEMINI_API_KEY is missing. Set it in environment or gitignored .env.")


def sha256_text(text: str) -> str:
    """Return hex SHA-256 of UTF-8 text."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class LLMClient(ABC):
    """Abstract interface for text-generation LLMs."""

    model_id: str

    @abstractmethod
    def generate(self, prompt: str, temperature: float = 0.0, max_output_tokens: int = 1024) -> str:
        """Generate text for a prompt."""
        raise NotImplementedError


def _extract_answer_text(response: Any) -> str:
    """Extract only non-thought answer text; reject truncated (MAX_TOKENS) or empty responses."""
    candidates = getattr(response, "candidates", None)
    if candidates:
        cand = candidates[0]
        finish_reason = getattr(cand, "finish_reason", None)
        fr_val = getattr(finish_reason, "value", finish_reason)
        if fr_val is not None and "MAX_TOKENS" in str(fr_val).upper():
            raise LLMAPIError("LLM response truncated (finish_reason=MAX_TOKENS)", status_code=None, attempts=1)
        content = getattr(cand, "content", None)
        parts = getattr(content, "parts", None) if content is not None else None
        if parts is not None:
            answer_chunks = [
                str(getattr(part, "text", ""))
                for part in parts
                if not bool(getattr(part, "thought", False)) and getattr(part, "text", None)
            ]
            answer = "".join(answer_chunks).strip()
            if not answer:
                raise LLMAPIError("LLM response returned empty answer text", status_code=None, attempts=1)
            return answer
    text = (getattr(response, "text", None) or "").strip()
    if not text:
        raise LLMAPIError("LLM response returned empty answer text", status_code=None, attempts=1)
    return text


class GeminiClient(LLMClient):
    """Google Gemini API client using the current google-genai SDK."""

    def __init__(
        self,
        model_id: str = "gemini-3.5-flash-lite",
        dotenv_path: Path = Path(".env"),
        thinking_level: str | None = None,
        max_attempts: int = 6,
        base_delay: float = 2.0,
        max_delay: float = 60.0,
        max_retry_wait: float = 120.0,
        sleep_fn: Callable[[float], None] = time.sleep,
        rand_fn: Callable[[float, float], float] = random.uniform,
        client_override: Any | None = None,
    ) -> None:
        self.model_id = model_id
        self.thinking_level = thinking_level
        self.max_attempts = max_attempts
        self.base_delay = base_delay
        self.max_delay = max_delay
        self.max_retry_wait = max_retry_wait
        self.sleep_fn = sleep_fn
        self.rand_fn = rand_fn
        self.last_call_meta: dict[str, Any] = {}
        if client_override is not None:
            self._client = client_override
        else:
            from google import genai

            api_key = load_gemini_api_key(dotenv_path=dotenv_path)
            self._client = genai.Client(api_key=api_key)

    def generate(self, prompt: str, temperature: float = 0.0, max_output_tokens: int = 2048) -> str:
        """Call Gemini models.generate_content with deterministic temperature and retry handling."""
        from google.genai import types

        config_kwargs: dict[str, Any] = {
            "temperature": temperature,
            "max_output_tokens": max_output_tokens,
        }
        if self.thinking_level:
            config_kwargs["thinking_config"] = types.ThinkingConfig(thinking_level=self.thinking_level)

        def _invoke() -> Any:
            return self._client.models.generate_content(
                model=self.model_id,
                contents=prompt,
                config=types.GenerateContentConfig(**config_kwargs),
            )

        response, retry_meta = call_with_retry(
            _invoke,
            max_attempts=self.max_attempts,
            base_delay=self.base_delay,
            max_delay=self.max_delay,
            max_retry_wait=self.max_retry_wait,
            sleep_fn=self.sleep_fn,
            rand_fn=self.rand_fn,
        )
        answer_text = _extract_answer_text(response)
        usage_raw = getattr(response, "usage_metadata", None)
        token_usage = None
        if usage_raw is not None:
            token_usage = {
                "prompt_token_count": getattr(usage_raw, "prompt_token_count", None),
                "candidates_token_count": getattr(usage_raw, "candidates_token_count", None),
                "total_token_count": getattr(usage_raw, "total_token_count", None),
            }
        self.last_call_meta = {
            "attempts": retry_meta["attempts"],
            "retries": retry_meta["retries"],
            "model_version": getattr(response, "model_version", None),
            "token_usage": token_usage,
        }
        return answer_text


class CachedLLMClient:
    """Disk-backed cache wrapper keyed by prompt hash, model_id, and input hash."""

    def __init__(self, client: LLMClient, cache_dir: Path) -> None:
        self.client = client
        self.cache_dir = cache_dir
        self.call_log: list[dict[str, Any]] = []

    def get_cache_path(self, prompt_template: str, input_payload: str) -> Path:
        """Compute deterministic cache file path inside experiments/llm_cache/."""
        prompt_hash = sha256_text(prompt_template)
        input_hash = sha256_text(input_payload)
        key = sha256_text(f"{prompt_hash}|{self.client.model_id}|{input_hash}")
        safe_model = self.client.model_id.replace("/", "_")
        return self.cache_dir / safe_model / f"{key}.json"

    def generate_cached(
        self,
        prompt_template: str,
        rendered_prompt: str,
        input_payload: str,
        temperature: float = 0.0,
        max_output_tokens: int = 1024,
    ) -> tuple[str, bool]:
        """Return ``(response_text, cache_hit)``."""
        cache_path = self.get_cache_path(prompt_template, input_payload)
        if cache_path.exists():
            data = json.loads(cache_path.read_text(encoding="utf-8"))
            self.call_log.append(
                {
                    "cache_hit": True,
                    "model_id": data.get("model_id", self.client.model_id),
                    "model_version": data.get("model_version"),
                    "attempts": 0,
                    "retries": 0,
                    "token_usage": data.get("token_usage"),
                }
            )
            return str(data["response_text"]), True

        response_text = self.client.generate(
            rendered_prompt,
            temperature=temperature,
            max_output_tokens=max_output_tokens,
        )
        meta = getattr(self.client, "last_call_meta", None) or {
            "attempts": 1,
            "retries": 0,
            "model_version": None,
            "token_usage": None,
        }
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        payload: dict[str, Any] = {
            "model_id": self.client.model_id,
            "model_version": meta.get("model_version"),
            "prompt_sha256": sha256_text(prompt_template),
            "input_sha256": sha256_text(input_payload),
            "temperature": temperature,
            "attempts": meta.get("attempts", 1),
            "retries": meta.get("retries", 0),
            "token_usage": meta.get("token_usage"),
            "response_text": response_text,
        }
        cache_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
        self.call_log.append(
            {
                "cache_hit": False,
                "model_id": self.client.model_id,
                "model_version": meta.get("model_version"),
                "attempts": meta.get("attempts", 1),
                "retries": meta.get("retries", 0),
                "token_usage": meta.get("token_usage"),
            }
        )
        return response_text, False
