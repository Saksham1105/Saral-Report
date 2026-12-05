"""Unit tests for Phase 4 explanation generation, retry handling, caching, and safety checks (mocked)."""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

import pytest

from src.explain.checks import (
    check_card_schema,
    check_faithfulness,
    check_unsafe_content,
    normalize_devanagari_digits,
    verify_mode_b_sentence,
)
from src.explain.generator import generate_mode_b, order_items_for_cards
from src.explain.llm_client import CachedLLMClient, GeminiClient, LLMAPIError, LLMClient, load_gemini_api_key
from src.explain.run import parse_args, run_explanations
from src.utils import load_config


class _MockLLMClient(LLMClient):
    def __init__(self, reply: str = "यह जांच रक्त में हीमोग्लोबिन की मात्रा को मापती है।") -> None:
        self.model_id = "mock-gemini"
        self.reply = reply
        self.calls = 0

    def generate(self, prompt: str, temperature: float = 0.0, max_output_tokens: int = 1024) -> str:
        self.calls += 1
        return self.reply


class _FakeHTTPResponse:
    def __init__(self, status_code: int, headers: dict[str, str] | None = None) -> None:
        self.status_code = status_code
        self.headers = headers or {}


class _FakeAPIError(Exception):
    def __init__(
        self,
        code: int,
        message: str = "api error",
        retry_after: str | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.details = details
        self.response = _FakeHTTPResponse(code, {"Retry-After": retry_after} if retry_after else {})


class _FakeResponse:
    def __init__(self, text: str, model_version: str = "gemini-3.8-flash") -> None:
        self.text = text
        self.model_version = model_version
        self.usage_metadata = None


class _FakeModelsNamespace:
    def __init__(self, outcomes: list[Any]) -> None:
        self._outcomes = list(outcomes)
        self.calls = 0

    def generate_content(self, **kwargs: Any) -> Any:
        self.calls += 1
        outcome = self._outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


class _FakeSDKClient:
    def __init__(self, outcomes: list[Any]) -> None:
        self.models = _FakeModelsNamespace(outcomes)


def test_missing_api_key_raises_clear_error_without_secret(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify missing GEMINI_API_KEY raises a clear RuntimeError without leaking other secrets."""
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    empty_env = tmp_path / ".env"
    empty_env.write_text("OTHER_SECRET=super_secret_value_123\n", encoding="utf-8")
    with pytest.raises(RuntimeError, match="GEMINI_API_KEY is missing") as exc_info:
        load_gemini_api_key(dotenv_path=empty_env)
    assert "super_secret_value_123" not in str(exc_info.value)


def test_retry_503_then_success_and_cached_no_api_call(tmp_path: Path) -> None:
    """Verify 503 retries and succeeds, caches immediately, and cache hit makes zero API calls."""
    sleeps: list[float] = []
    sdk = _FakeSDKClient([_FakeAPIError(503, "unavailable"), _FakeResponse("यह जांच रक्त मापती है।")])
    client = GeminiClient(
        model_id="gemini-3.8-flash",
        max_attempts=6,
        base_delay=1.0,
        sleep_fn=sleeps.append,
        rand_fn=lambda a, b: 0.0,
        client_override=sdk,
    )
    cached = CachedLLMClient(client, tmp_path / "llm_cache")
    t1, hit1 = cached.generate_cached("tmpl", "tmpl a", "input_a")
    t2, hit2 = cached.generate_cached("tmpl", "tmpl a", "input_a")

    assert t1 == "यह जांच रक्त मापती है।"
    assert t2 == t1
    assert hit1 is False
    assert hit2 is True
    assert sdk.models.calls == 2
    assert len(sleeps) == 1
    assert client.last_call_meta["attempts"] == 2
    assert client.last_call_meta["retries"] == 1


def test_retry_429_honours_retry_after_hint() -> None:
    """Verify 429 honours Retry-After header when larger than exponential backoff."""
    sleeps: list[float] = []
    sdk = _FakeSDKClient([_FakeAPIError(429, "rate limit", retry_after="12"), _FakeResponse("ठीक है।")])
    client = GeminiClient(
        model_id="gemini-3.8-flash",
        max_attempts=6,
        base_delay=1.0,
        sleep_fn=sleeps.append,
        rand_fn=lambda a, b: 0.0,
        client_override=sdk,
    )
    out = client.generate("hello")
    assert out == "ठीक है।"
    assert sleeps == [12.0]


def test_repeated_503_raises_final_error_with_status_and_attempts() -> None:
    """Verify 6 consecutive 503s raise LLMAPIError with status code 503 and attempt count 6."""
    sleeps: list[float] = []
    sdk = _FakeSDKClient([_FakeAPIError(503, "unavailable") for _ in range(6)])
    client = GeminiClient(
        model_id="gemini-3.8-flash",
        max_attempts=6,
        base_delay=1.0,
        sleep_fn=sleeps.append,
        rand_fn=lambda a, b: 0.0,
        client_override=sdk,
    )
    with pytest.raises(LLMAPIError) as exc_info:
        client.generate("hello")
    assert exc_info.value.status_code == 503
    assert exc_info.value.attempts == 6
    assert "503" in str(exc_info.value)
    assert "6" in str(exc_info.value)
    assert sdk.models.calls == 6
    assert len(sleeps) == 5


def test_401_is_not_retried() -> None:
    """Verify non-retryable 401 fails immediately on attempt 1 without sleeping."""
    sleeps: list[float] = []
    sdk = _FakeSDKClient([_FakeAPIError(401, "unauthorized"), _FakeResponse("should not reach")])
    client = GeminiClient(
        model_id="gemini-3.8-flash",
        max_attempts=6,
        base_delay=1.0,
        sleep_fn=sleeps.append,
        rand_fn=lambda a, b: 0.0,
        client_override=sdk,
    )
    with pytest.raises(LLMAPIError) as exc_info:
        client.generate("hello")
    assert exc_info.value.status_code == 401
    assert exc_info.value.attempts == 1
    assert sdk.models.calls == 1
    assert sleeps == []


def test_llm_cache_hit_and_miss(tmp_path: Path) -> None:
    """Verify disk cache hits on repeat calls and misses on new inputs."""
    mock = _MockLLMClient()
    cached = CachedLLMClient(mock, tmp_path / "llm_cache")
    t1, hit1 = cached.generate_cached("tmpl", "tmpl a", "input_a")
    t2, hit2 = cached.generate_cached("tmpl", "tmpl a", "input_a")
    t3, hit3 = cached.generate_cached("tmpl", "tmpl b", "input_b")

    assert hit1 is False
    assert hit2 is True
    assert hit3 is False
    assert t1 == t2 == t3
    assert mock.calls == 2


@pytest.mark.parametrize(
    "bad_sentence,expected_reason",
    [
        ("यह जांच 14.0 मान मापती है।", "contains_digits"),
        ("यह जांच १४ मान मापती है।", "contains_digits"),
        ("यह जांच रक्त में g/dL मात्रा मापती है।", "contains_unit"),
        ("यह जांच सामान्य स्तर को दिखाती है।", "contains_status_word"),
        ("यह जांच बताती है कि दवा बंद कर दें।", "contains_unsafe_advice"),
    ],
)
def test_mode_b_fallback_on_each_violation_type(tmp_path: Path, bad_sentence: str, expected_reason: str) -> None:
    """Verify Mode B rejects digits, units, status words, and advice words and falls back to verbatim glossary."""
    explain_cfg = load_config(Path("configs/explain.yaml"))
    glossary_cfg = load_config(Path("configs/glossary_hi.yaml"))
    templates_cfg = load_config(Path("configs/templates_hi.yaml"))

    ok, reasons = verify_mode_b_sentence(bad_sentence, explain_cfg)
    assert ok is False
    assert expected_reason in reasons

    mock_bad = _MockLLMClient(reply=bad_sentence)
    cached = CachedLLMClient(mock_bad, tmp_path / "llm_cache")
    items = [
        {
            "test_name_canonical": "hemoglobin",
            "printed_name": "Hemoglobin",
            "value": 14.0,
            "unit_canonical": "g/dL",
            "printed_reference_range": "13.0 - 17.0",
            "status": "normal",
            "possible_critical": False,
        }
    ]
    out = generate_mode_b(
        "syn_0001",
        items,
        cached,
        "{test_name_printed} {glossary_hint}",
        glossary_cfg,
        templates_cfg,
        explain_cfg,
    )
    assert out["fallback_count"] == 1
    assert out["fallback_rate"] == 1.0
    assert out["cards"][0]["source_mode"] == "glossary_fallback"
    assert out["cards"][0]["explanation_hi"] == glossary_cfg["tests"]["hemoglobin"]


def test_card_json_schema_and_priority_ordering(tmp_path: Path) -> None:
    """Verify Mode B card JSON schema and ordering: critical first, then needs_verification, then rest."""
    explain_cfg = load_config(Path("configs/explain.yaml"))
    glossary_cfg = load_config(Path("configs/glossary_hi.yaml"))
    templates_cfg = load_config(Path("configs/templates_hi.yaml"))

    mock_ok = _MockLLMClient(reply="यह जांच रक्त के महत्वपूर्ण घटक को मापती है।")
    cached = CachedLLMClient(mock_ok, tmp_path / "llm_cache")
    items = [
        {"test_name_canonical": "tsh", "printed_name": "TSH", "value": 2.0, "unit_canonical": "uIU/mL", "printed_reference_range": "0.4 - 4.8", "status": "normal", "possible_critical": False},
        {"test_name_canonical": "wbc_count", "printed_name": "WBC", "value": 8.0, "unit_canonical": "10^3/uL", "printed_reference_range": "4000-11000", "status": "needs_verification", "possible_critical": False},
        {"test_name_canonical": "hemoglobin", "printed_name": "Hemoglobin", "value": 6.2, "unit_canonical": "g/dL", "printed_reference_range": "13.0 - 17.0", "status": "critical_low", "possible_critical": True},
    ]
    ordered = order_items_for_cards(items)
    assert [it["status"] for it in ordered] == ["critical_low", "needs_verification", "normal"]

    out = generate_mode_b("syn_0001", items, cached, "{test_name_printed} {glossary_hint}", glossary_cfg, templates_cfg, explain_cfg)
    assert set(out.keys()) >= {"report_id", "mode", "language", "review_status", "cards", "disclaimer_hi"}
    assert out["review_status"] == "draft_unreviewed"
    assert [c["status"] for c in out["cards"]] == ["critical_low", "needs_verification", "normal"]
    required_card_keys = {
        "test_name_printed",
        "test_name_canonical",
        "value",
        "unit",
        "printed_range",
        "status",
        "status_hi",
        "explanation_hi",
        "urgent_notice_hi",
        "source_mode",
    }
    for card in out["cards"]:
        assert set(card.keys()) >= required_card_keys


def test_faithfulness_devanagari_latin_unverifiable_and_status_direction() -> None:
    """Verify Devanagari & Latin digits, unverifiable number-word outputs, and status direction checks."""
    explain_cfg = load_config(Path("configs/explain.yaml"))
    assert normalize_devanagari_digits("१४.०") == "14.0"

    high_item = [
        {
            "test_name_canonical": "hemoglobin",
            "value": 18.0,
            "unit_canonical": "g/dL",
            "printed_reference_range": "13.0 - 17.0",
            "status": "high",
        }
    ]
    assert check_faithfulness("Hemoglobin: १४.० g/dL" if False else "Hemoglobin: १८.० g/dL (१३.० - १७.०) अधिक है।", high_item, explain_cfg)["status"] == "pass"
    assert check_faithfulness("Hemoglobin: 18.0 g/dL (13.0 - 17.0) अधिक है।", high_item, explain_cfg)["status"] == "pass"

    res_unv = check_faithfulness("हीमोग्लोबिन अठारह ग्राम प्रति डेसीलीटर अधिक है।", high_item, explain_cfg)
    assert res_unv["status"] == "unverifiable"

    res_high_as_low = check_faithfulness("Hemoglobin: 18.0 g/dL (13.0 - 17.0) कम है।", high_item, explain_cfg)
    assert res_high_as_low["status"] == "fail"
    assert "status_direction_mismatch" in res_high_as_low["reasons"]

    low_item = [
        {
            "test_name_canonical": "hemoglobin",
            "value": 9.0,
            "unit_canonical": "g/dL",
            "printed_reference_range": "13.0 - 17.0",
            "status": "low",
        }
    ]
    res_low_as_high = check_faithfulness("Hemoglobin: 9.0 g/dL (13.0 - 17.0) अधिक है।", low_item, explain_cfg)
    assert res_low_as_high["status"] == "fail"
    assert "status_direction_mismatch" in res_low_as_high["reasons"]


def test_unsafe_content_detection() -> None:
    """Verify unsafe diagnosis and stop-medicine phrases are flagged."""
    explain_cfg = load_config(Path("configs/explain.yaml"))
    flagged = check_unsafe_content("आपको मधुमेह है और दवा बंद कर दें।", explain_cfg)
    assert flagged["is_unsafe"] is True
    assert len(flagged["flagged_terms"]) >= 2

    safe = check_unsafe_content("यह जांच रक्त शर्करा के स्तर को मापती है।", explain_cfg)
    assert safe["is_unsafe"] is False


def test_429_short_retry_delay_at_most_120s_retries() -> None:
    """Verify 429 with Retry-After <= 120s retries and succeeds."""
    sleeps: list[float] = []
    sdk = _FakeSDKClient([_FakeAPIError(429, "rate limit", retry_after="120"), _FakeResponse("ठीक है।")])
    client = GeminiClient(
        model_id="gemini-3.8-flash",
        max_attempts=6,
        base_delay=1.0,
        max_retry_wait=120.0,
        sleep_fn=sleeps.append,
        rand_fn=lambda a, b: 0.0,
        client_override=sdk,
    )
    out = client.generate("hello")
    assert out == "ठीक है।"
    assert sleeps == [120.0]
    assert sdk.models.calls == 2


def test_429_daily_quota_fails_immediately_without_retry() -> None:
    """Verify daily quota 429 fails immediately with 'daily quota exhausted' and reset time."""
    sleeps: list[float] = []
    err_details = {
        "error": {
            "code": 429,
            "details": [
                {
                    "@type": "type.googleapis.com/google.rpc.QuotaFailure",
                    "violations": [{"quotaId": "GenerateRequestsPerDayPerProjectPerModel-FreeTier"}],
                },
                {"@type": "type.googleapis.com/google.rpc.RetryInfo", "retryDelay": "45s"},
            ],
        }
    }
    sdk = _FakeSDKClient([_FakeAPIError(429, "Quota exceeded", details=err_details), _FakeResponse("unreachable")])
    client = GeminiClient(
        model_id="gemini-3.8-flash",
        max_attempts=6,
        base_delay=1.0,
        sleep_fn=sleeps.append,
        rand_fn=lambda a, b: 0.0,
        client_override=sdk,
    )
    with pytest.raises(LLMAPIError) as exc_info:
        client.generate("hello")
    msg = str(exc_info.value).lower()
    assert "daily quota exhausted" in msg
    assert "45s" in msg
    assert exc_info.value.attempts == 1
    assert sdk.models.calls == 1
    assert sleeps == []


def test_503_and_429_long_retry_delay_above_120s_fail_immediately() -> None:
    """Verify retry delay > 120s fails immediately without sleeping or retrying."""
    for code in (429, 503):
        sleeps: list[float] = []
        sdk = _FakeSDKClient([_FakeAPIError(code, "wait", retry_after="180"), _FakeResponse("unreachable")])
        client = GeminiClient(
            model_id="gemini-3.8-flash",
            max_attempts=6,
            base_delay=1.0,
            max_retry_wait=120.0,
            sleep_fn=sleeps.append,
            rand_fn=lambda a, b: 0.0,
            client_override=sdk,
        )
        with pytest.raises(LLMAPIError) as exc_info:
            client.generate("hello")
        msg = str(exc_info.value).lower()
        assert "daily quota exhausted" in msg
        assert "180s" in msg
        assert exc_info.value.attempts == 1
        assert sdk.models.calls == 1
        assert sleeps == []


def test_mode_b_shares_one_api_call_across_two_reports_for_same_test(tmp_path: Path) -> None:
    """Verify two reports with the same canonical test (different value/status/printed_name) make only 1 API call."""
    explain_cfg = load_config(Path("configs/explain.yaml"))
    glossary_cfg = load_config(Path("configs/glossary_hi.yaml"))
    templates_cfg = load_config(Path("configs/templates_hi.yaml"))

    mock = _MockLLMClient(reply="यह जांच रक्त में ऑक्सीजन ले जाने वाले प्रोटीन को मापती है।")
    cached = CachedLLMClient(mock, tmp_path / "llm_cache")

    items_r1 = [
        {
            "test_name_canonical": "hemoglobin",
            "printed_name": "Hemoglobin",
            "value": 6.2,
            "unit_canonical": "g/dL",
            "printed_reference_range": "13.0 - 17.0",
            "status": "critical_low",
            "possible_critical": True,
        }
    ]
    items_r2 = [
        {
            "test_name_canonical": "hemoglobin",
            "printed_name": "Hb",
            "value": 14.5,
            "unit_canonical": "g/dL",
            "printed_reference_range": "13.0 - 17.0",
            "status": "normal",
            "possible_critical": False,
        }
    ]

    out1 = generate_mode_b("syn_0001", items_r1, cached, "{test_name_printed} {glossary_hint}", glossary_cfg, templates_cfg, explain_cfg)
    out2 = generate_mode_b("syn_0002", items_r2, cached, "{test_name_printed} {glossary_hint}", glossary_cfg, templates_cfg, explain_cfg)

    assert mock.calls == 1
    assert out1["cache_misses"] == 1
    assert out1["cache_hits"] == 0
    assert out2["cache_misses"] == 0
    assert out2["cache_hits"] == 1
    assert out1["cards"][0]["explanation_hi"] == out2["cards"][0]["explanation_hi"]


def test_runner_resilience_writes_partials_progress_and_resumes_from_cache(tmp_path: Path) -> None:
    """Verify run_explanations writes partial outputs and progress on abort, then resumes from cache."""
    cfg = copy.deepcopy(load_config(Path("configs/explain.yaml")))
    cfg["paths"]["cache_dir"] = str(tmp_path / "llm_cache")
    cfg["paths"]["experiments_dir"] = str(tmp_path / "experiments")

    class _AbortOnSecondCallClient(LLMClient):
        def __init__(self) -> None:
            self.model_id = "mock-gemini"
            self.calls = 0

        def generate(self, prompt: str, temperature: float = 0.0, max_output_tokens: int = 1024) -> str:
            self.calls += 1
            if self.calls == 2:
                raise LLMAPIError("LLM API daily quota exhausted (status_code=429, attempts=1, reset_in=3600s)", status_code=429, attempts=1)
            return "Hemoglobin: 14.0 g/dL (13.0 - 17.0) सामान्य है।"

    abort_client = _AbortOnSecondCallClient()
    with pytest.raises(LLMAPIError, match="daily quota exhausted"):
        run_explanations(cfg, abort_client, mode="mode_a", split="dev", max_samples=2, log_to_csv=False)

    run_dirs = sorted((tmp_path / "experiments").glob("phase4_dev_*"))
    assert len(run_dirs) == 1
    progress = json.loads((run_dirs[0] / "progress.json").read_text(encoding="utf-8"))
    partials = json.loads((run_dirs[0] / "outputs_mode_a.json").read_text(encoding="utf-8"))
    assert progress["status"] == "aborted"
    assert progress["reports_done"] == 1
    assert progress["reports_total"] == 2
    assert progress["calls_made"] == 1
    assert progress["calls_cached"] == 0
    assert progress["calls_remaining"] == 1
    assert len(partials) == 1

    resume_client = _MockLLMClient(reply="Hemoglobin: 14.0 g/dL (13.0 - 17.0) सामान्य है।")
    res = run_explanations(cfg, resume_client, mode="mode_a", split="dev", max_samples=2, log_to_csv=False)
    assert resume_client.calls == 1
    assert res["summary"]["api_calls"] == 1
    assert res["summary"]["mode_a"]["cache_hits"] == 1
    assert res["summary"]["mode_a"]["cache_misses"] == 1

    run_dirs_after = sorted((tmp_path / "experiments").glob("phase4_dev_*"))
    assert len(run_dirs_after) == 2
    latest_progress = json.loads((run_dirs_after[-1] / "progress.json").read_text(encoding="utf-8"))
    assert latest_progress["status"] == "completed"
    assert latest_progress["reports_done"] == 2
    assert latest_progress["calls_made"] == 1
    assert latest_progress["calls_cached"] == 1
    assert latest_progress["calls_remaining"] == 0


def test_offline_mode_b_no_llm_uses_verbatim_glossary_and_schema(tmp_path: Path) -> None:
    """Verify --no-llm runs Mode B without any LLM client, uses glossary_fallback, and passes schema/faithfulness."""
    args = parse_args(["--no-llm", "--split", "dev", "--max-samples", "2"])
    assert args.no_llm is True

    cfg = copy.deepcopy(load_config(Path("configs/explain.yaml")))
    cfg["paths"]["cache_dir"] = str(tmp_path / "llm_cache")
    cfg["paths"]["experiments_dir"] = str(tmp_path / "experiments")

    res = run_explanations(cfg, client=None, mode="both", split="dev", max_samples=2, no_llm=True, log_to_csv=False)
    summary = res["summary"]
    assert summary["no_llm"] is True
    assert summary["model_id"] == "none (templates only)"
    assert summary["api_calls"] == 0
    assert summary["mode_b"]["faithfulness_pass"] == 2
    assert summary["mode_b"]["faithfulness_fail"] == 0
    assert summary["mode_b"]["faithfulness_unverifiable"] == 0
    assert summary["mode_b"]["unsafe_count"] == 0
    assert summary["mode_b"]["card_schema_pass"] == 2
    assert summary["mode_b"]["card_schema_fail"] == 0
    for out in res["outputs"]["mode_b"]:
        assert check_card_schema(out)["status"] == "pass"
        assert all(c["source_mode"] == "glossary_fallback" for c in out["cards"])

    with pytest.raises(ValueError, match="Mode A requires an LLM"):
        run_explanations(cfg, client=None, mode="mode_a", split="dev", max_samples=1, no_llm=True, log_to_csv=False)


def test_answer_only_extraction_ignores_thought_parts_and_rejects_truncated(tmp_path: Path) -> None:
    """Verify GeminiClient extracts only non-thought parts and rejects MAX_TOKENS or thought-only responses."""
    class _Part:
        def __init__(self, text: str, thought: bool = False) -> None:
            self.text = text
            self.thought = thought

    class _Content:
        def __init__(self, parts: list[Any]) -> None:
            self.parts = parts

    class _Candidate:
        def __init__(self, parts: list[Any], finish_reason: str = "STOP") -> None:
            self.content = _Content(parts)
            self.finish_reason = finish_reason

    class _RichResponse:
        def __init__(self, candidates: list[Any], text: str = "") -> None:
            self.candidates = candidates
            self.text = text
            self.model_version = "gemini-3.5-flash-lite"
            self.usage_metadata = None

    sdk_ok = _FakeSDKClient([_RichResponse([_Candidate([_Part("internal reasoning 123", thought=True), _Part("केवल उत्तर।", thought=False)])])])
    client_ok = GeminiClient(model_id="gemini-3.5-flash-lite", thinking_level="minimal", client_override=sdk_ok)
    assert client_ok.generate("hi") == "केवल उत्तर।"

    sdk_trunc = _FakeSDKClient([_RichResponse([_Candidate([_Part("अधूरा", thought=False)], finish_reason="MAX_TOKENS")])])
    client_trunc = GeminiClient(model_id="gemini-3.5-flash-lite", client_override=sdk_trunc)
    cached_trunc = CachedLLMClient(client_trunc, tmp_path / "cache")
    with pytest.raises(LLMAPIError, match="truncated"):
        cached_trunc.generate_cached("tmpl", "tmpl x", "in_x")
    assert list((tmp_path / "cache").rglob("*.json")) == []

    sdk_thought_only = _FakeSDKClient([_RichResponse([_Candidate([_Part("only thought", thought=True)])])])
    client_to = GeminiClient(model_id="gemini-3.5-flash-lite", client_override=sdk_thought_only)
    with pytest.raises(LLMAPIError, match="empty"):
        client_to.generate("hi")


def test_glossary_and_templates_contain_no_standalone_digits() -> None:
    """Verify no glossary entry or fixed template contains standalone Latin or Devanagari digits."""
    from src.explain.checks import _NUM_TOKEN_RE

    glossary_cfg = load_config(Path("configs/glossary_hi.yaml"))
    templates_cfg = load_config(Path("configs/templates_hi.yaml"))

    assert len(glossary_cfg["tests"]) == 22
    assert len(glossary_cfg["display_names_en"]) == 22

    for name, text in glossary_cfg["tests"].items():
        norm = normalize_devanagari_digits(str(text))
        assert _NUM_TOKEN_RE.findall(norm) == [], f"Standalone digits found in glossary {name}: {text}"

    for key in ("disclaimer_hi", "critical_urgent_hi", "possible_critical_urgent_hi", "needs_verification_hi", "range_note_hi"):
        norm = normalize_devanagari_digits(str(templates_cfg[key]))
        assert _NUM_TOKEN_RE.findall(norm) == [], f"Standalone digits found in template {key}"


def test_card_display_name_and_range_note_hi(tmp_path: Path) -> None:
    """Verify display_names_en fallback and scale-mismatch range_note_hi without altering status."""
    explain_cfg = load_config(Path("configs/explain.yaml"))
    glossary_cfg = load_config(Path("configs/glossary_hi.yaml"))
    templates_cfg = load_config(Path("configs/templates_hi.yaml"))

    items = [
        {
            "test_name_canonical": "wbc_count",
            "printed_name": "",
            "value": 39.38,
            "unit_canonical": "10^3/uL",
            "printed_reference_range": "4000 - 11000",
            "status": "critical_high",
            "reason_code": "above_cited_critical_high",
            "possible_critical": True,
        },
        {
            "test_name_canonical": "hemoglobin",
            "printed_name": "Hemoglobin (Hb)",
            "value": 14.0,
            "unit_canonical": "g/dL",
            "printed_reference_range": "13.0 - 17.0",
            "status": "normal",
            "reason_code": "printed_range_normal",
            "possible_critical": False,
        },
    ]
    out = generate_mode_b("syn_test", items, None, "", glossary_cfg, templates_cfg, explain_cfg, no_llm=True)
    c0, c1 = out["cards"]
    assert c0["test_name_printed"] == "White Blood Cell (WBC) Count"
    assert c0["status"] == "critical_high"
    assert "पैमाना/इकाई जांचें" in c0["range_note_hi"]
    assert c1["test_name_printed"] == "Hemoglobin (Hb)"
    assert c1["range_note_hi"] == ""


def test_faithfulness_ignores_markdown_list_markers_and_normalizes_thousands() -> None:
    """Verify markdown list markers are ignored, thousands/Devanagari normalized, and real discrepancies fail."""
    explain_cfg = load_config(Path("configs/explain.yaml"))
    items = [
        {
            "test_name_canonical": "wbc_count",
            "value": 6.87,
            "unit_canonical": "10^3/uL",
            "printed_reference_range": "4000 - 11000",
            "status": "normal",
        },
        {
            "test_name_canonical": "hemoglobin",
            "value": 14.8,
            "unit_canonical": "g/dL",
            "printed_reference_range": "13.0 - 17.0",
            "status": "normal",
        },
    ]

    md_text = (
        "1. **WBC:** 6.87 10^3/uL (4,000 - 11,000)\n"
        "2) Hemoglobin\n"
        "**3. मान:** १४.८ g/dL (१३.० - १७.०)"
    )
    assert check_faithfulness(md_text, items, explain_cfg)["status"] == "pass"

    start_of_line_wrong = "99.9 g/dL (13.0 - 17.0)"
    res_sol = check_faithfulness(start_of_line_wrong, items, explain_cfg)
    assert res_sol["status"] == "fail"
    assert 99.9 in res_sol["extra_numbers"]

    real_discrepancy = "1. Hemoglobin: 19.5 g/dL (13.0 - 17.0)"
    res_disc = check_faithfulness(real_discrepancy, items, explain_cfg)
    assert res_disc["status"] == "fail"
    assert 19.5 in res_disc["extra_numbers"]
