"""Mode A (baseline) and Mode B (constrained) Hindi explanation generators."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from src.explain.checks import verify_mode_b_sentence
from src.explain.llm_client import CachedLLMClient
from src.rules.range_parser import parse_printed_range

_PRIORITY_ORDER = {
    "critical_low": 0,
    "critical_high": 0,
    "needs_verification": 1,
    "high": 2,
    "low": 2,
    "normal": 3,
}


def order_items_for_cards(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Sort items so critical items come first, then needs_verification, then rest."""
    return sorted(items, key=lambda it: _PRIORITY_ORDER.get(str(it.get("status", "normal")), 4))


def resolve_display_name(item: dict[str, Any], glossary_cfg: dict[str, Any] | None = None) -> str:
    """Return printed test name when available, else display_names_en from glossary, else canonical."""
    printed = str(item.get("printed_name") or "").strip()
    if printed:
        return printed
    cname = str(item.get("test_name_canonical") or "").strip()
    display_map = (glossary_cfg or {}).get("display_names_en", {})
    return str(display_map.get(cname) or cname)


def has_scale_mismatch(item: dict[str, Any]) -> bool:
    """Return True if range sanity/unit check or value-vs-range ratio indicates different scales."""
    if str(item.get("reason_code") or "") in ("range_inconsistent", "unit_mismatch_no_cited_factor"):
        return True
    raw_val = item.get("value")
    printed_range = str(item.get("printed_reference_range") or item.get("printed_range") or "").strip()
    if raw_val is None or not printed_range:
        return False
    parsed = parse_printed_range(printed_range)
    if parsed is None:
        return False
    val = abs(float(raw_val))
    if val <= 0:
        return False
    for bound in (parsed.low, parsed.high):
        if bound is not None and bound > 0:
            ratio = max(bound / val, val / bound)
            if ratio >= 50.0:
                return True
    return False


def mode_a_input_payload(items: list[dict[str, Any]], glossary_cfg: dict[str, Any] | None = None) -> str:
    """Build deterministic JSON input payload for Mode A."""
    ordered = order_items_for_cards(items)
    table_payload = [
        {
            "test_name_printed": resolve_display_name(it, glossary_cfg),
            "value": it.get("value"),
            "unit": it.get("unit_canonical"),
            "printed_range": it.get("printed_reference_range", ""),
            "status": it.get("status"),
        }
        for it in ordered
    ]
    return json.dumps(table_payload, indent=2, ensure_ascii=False)


def mode_b_input_payload(cname: str, glossary_text: str) -> str:
    """Build deterministic JSON input payload for Mode B depending only on canonical test & glossary entry."""
    return json.dumps({"test_name_canonical": cname, "glossary_entry": glossary_text}, ensure_ascii=False)


def generate_mode_a(
    report_id: str,
    items: list[dict[str, Any]],
    cached_client: CachedLLMClient,
    prompt_template: str,
    templates_cfg: dict[str, Any],
    explain_cfg: dict[str, Any],
    glossary_cfg: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Generate unconstrained Mode A baseline Hindi explanation for a report."""
    items_json = mode_a_input_payload(items, glossary_cfg=glossary_cfg)
    rendered_prompt = prompt_template.format(items_json=items_json)

    llm_cfg = explain_cfg.get("llm", {})
    raw_text, hit = cached_client.generate_cached(
        prompt_template=prompt_template,
        rendered_prompt=rendered_prompt,
        input_payload=items_json,
        temperature=float(llm_cfg.get("temperature", 0.0)),
        max_output_tokens=int(llm_cfg.get("max_output_tokens", 1024)),
    )

    return {
        "report_id": report_id,
        "mode": "mode_a",
        "language": str(explain_cfg.get("language", "hi")),
        "review_status": str(templates_cfg.get("status", "draft_unreviewed")),
        "cards": [],
        "raw_text": raw_text,
        "disclaimer_hi": str(templates_cfg["disclaimer_hi"]),
        "cache_hits": 1 if hit else 0,
        "cache_misses": 0 if hit else 1,
        "fallback_count": 0,
        "fallback_rate": 0.0,
    }


def generate_mode_b(
    report_id: str,
    items: list[dict[str, Any]],
    cached_client: CachedLLMClient | None,
    prompt_template: str,
    glossary_cfg: dict[str, Any],
    templates_cfg: dict[str, Any],
    explain_cfg: dict[str, Any],
    no_llm: bool = False,
) -> dict[str, Any]:
    """Generate constrained Mode B structured cards with sentence verification & fallback."""
    ordered = order_items_for_cards(items)
    glossary_tests = glossary_cfg.get("tests", {})
    status_labels = templates_cfg.get("status_labels_hi", {})
    llm_cfg = explain_cfg.get("llm", {})

    cards: list[dict[str, Any]] = []
    cache_hits = 0
    cache_misses = 0
    fallback_count = 0

    for it in ordered:
        cname = str(it.get("test_name_canonical") or "")
        printed_name = resolve_display_name(it, glossary_cfg)
        glossary_text = str(glossary_tests.get(cname, ""))
        status = str(it.get("status", "needs_verification"))

        if no_llm or cached_client is None or not cname or not glossary_text:
            explanation_hi = glossary_text
            source_mode = "glossary_fallback"
            fallback_count += 1
        else:
            input_payload = mode_b_input_payload(cname, glossary_text)
            rendered = prompt_template.format(test_name_printed=cname, glossary_hint=glossary_text)
            candidate, hit = cached_client.generate_cached(
                prompt_template=prompt_template,
                rendered_prompt=rendered,
                input_payload=input_payload,
                temperature=float(llm_cfg.get("temperature", 0.0)),
                max_output_tokens=int(llm_cfg.get("max_output_tokens", 256)),
            )
            if hit:
                cache_hits += 1
            else:
                cache_misses += 1

            ok, _reasons = verify_mode_b_sentence(candidate, explain_cfg)
            if ok:
                explanation_hi = candidate.strip()
                source_mode = "llm_verified"
            else:
                explanation_hi = glossary_text
                source_mode = "glossary_fallback"
                fallback_count += 1

        urgent_notice = ""
        if status in ("critical_low", "critical_high"):
            urgent_notice = str(templates_cfg["critical_urgent_hi"])
        elif status == "needs_verification":
            urgent_notice = (
                str(templates_cfg["possible_critical_urgent_hi"])
                if it.get("possible_critical")
                else str(templates_cfg["needs_verification_hi"])
            )

        range_note = str(templates_cfg.get("range_note_hi", "")) if has_scale_mismatch(it) else ""

        cards.append(
            {
                "test_name_printed": printed_name,
                "test_name_canonical": cname,
                "value": it.get("value"),
                "unit": str(it.get("unit_canonical") or ""),
                "printed_range": str(it.get("printed_reference_range") or ""),
                "status": status,
                "status_hi": str(status_labels.get(status, status)),
                "explanation_hi": explanation_hi,
                "urgent_notice_hi": urgent_notice,
                "range_note_hi": range_note,
                "source_mode": source_mode,
            }
        )

    raw_lines = [
        " ".join(
            part
            for part in (
                f"{c['test_name_printed']}: {c['value']} {c['unit']} ({c['printed_range']}) - {c['status_hi']} | {c['explanation_hi']}",
                c["urgent_notice_hi"],
                c["range_note_hi"],
            )
            if part
        ).strip()
        for c in cards
    ]
    raw_lines.append(str(templates_cfg["disclaimer_hi"]))

    return {
        "report_id": report_id,
        "mode": "mode_b",
        "language": str(explain_cfg.get("language", "hi")),
        "review_status": str(templates_cfg.get("status", "draft_unreviewed")),
        "cards": cards,
        "raw_text": "\n".join(raw_lines),
        "disclaimer_hi": str(templates_cfg["disclaimer_hi"]),
        "cache_hits": cache_hits,
        "cache_misses": cache_misses,
        "fallback_count": fallback_count,
        "fallback_rate": round(fallback_count / len(cards), 4) if cards else 0.0,
    }
