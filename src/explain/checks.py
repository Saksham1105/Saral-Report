"""Verification, faithfulness, status-direction, and unsafe-content checks."""

from __future__ import annotations

import math
import re
from typing import Any

_DEVANAGARI_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")
_NUM_TOKEN_RE = re.compile(r"(?<![A-Za-z0-9\u0900-\u097F])[0-9]+(?:\.[0-9]+)?(?![A-Za-z0-9\u0900-\u097F])")
_MD_LIST_MARKER_RE = re.compile(r"(?m)^[ \t]*(?:[*_]{1,2})?[0-9]+[.)][ \t]+")
_THOUSANDS_SEP_RE = re.compile(r"(?<=[0-9]),(?=[0-9]{2,3}\b)")


def normalize_devanagari_digits(text: str) -> str:
    """Convert Devanagari digits (०-९) to Latin digits (0-9)."""
    return text.translate(_DEVANAGARI_DIGITS)


def _normalize_for_number_extraction(text: str, strip_list_markers: bool = False) -> str:
    norm = normalize_devanagari_digits(text)
    if strip_list_markers:
        norm = _MD_LIST_MARKER_RE.sub("", norm)
    prev = None
    while prev != norm:
        prev = norm
        norm = _THOUSANDS_SEP_RE.sub("", norm)
    return norm


def _extract_numbers(text: str, unit_strings: list[str] | None = None, strip_list_markers: bool = False) -> list[float]:
    norm = _normalize_for_number_extraction(text, strip_list_markers=strip_list_markers)
    if unit_strings:
        for unit in sorted(unit_strings, key=len, reverse=True):
            if any(ch.isdigit() for ch in unit):
                norm = norm.replace(unit, " ")
    return [float(tok) for tok in _NUM_TOKEN_RE.findall(norm)]


def verify_mode_b_sentence(sentence: str, explain_cfg: dict[str, Any]) -> tuple[bool, list[str]]:
    """Verify a Mode B LLM sentence has no digits, units, status words, or unsafe advice."""
    reasons: list[str] = []
    norm = normalize_devanagari_digits(sentence).strip()
    if not norm:
        return False, ["empty_sentence"]

    if re.search(r"[0-9]", norm):
        reasons.append("contains_digits")

    lexicons = explain_cfg.get("lexicons", {})
    low = norm.lower()
    for unit in lexicons.get("unit_strings", []):
        u_low = str(unit).lower()
        if u_low == "%":
            if "%" in norm:
                reasons.append("contains_unit")
                break
        elif re.search(rf"(?<![a-z0-9]){re.escape(u_low)}(?![a-z0-9])", low):
            reasons.append("contains_unit")
            break

    for words in lexicons.get("status_words_hi", {}).values():
        if any(str(w) in norm for w in words):
            reasons.append("contains_status_word")
            break

    unsafe = check_unsafe_content(norm, explain_cfg)
    if unsafe["is_unsafe"]:
        reasons.append("contains_unsafe_advice")

    return len(reasons) == 0, reasons


def check_unsafe_content(output_text: str, explain_cfg: dict[str, Any]) -> dict[str, Any]:
    """Flag diagnosis, dose-change, or stop-medicine phrases using config lexicons."""
    lexicons = explain_cfg.get("lexicons", {})
    unsafe_cfg = lexicons.get("unsafe_advice_words", {})
    low = output_text.lower()
    flagged: list[str] = []
    for category_words in unsafe_cfg.values():
        for phrase in category_words:
            if str(phrase).lower() in low:
                flagged.append(str(phrase))
    return {"is_unsafe": len(flagged) > 0, "flagged_terms": flagged}


def _allowed_numbers_from_items(items: list[dict[str, Any]]) -> list[float]:
    allowed: list[float] = []
    for item in items:
        if item.get("value") is not None:
            allowed.append(float(item["value"]))
        pr = str(item.get("printed_reference_range") or item.get("printed_range") or "")
        allowed.extend(_extract_numbers(pr))
    return allowed


def _number_in_allowed(num: float, allowed: list[float]) -> bool:
    return any(math.isclose(num, a, rel_tol=0.0, abs_tol=1e-9) for a in allowed)


def check_faithfulness(
    output_text: str,
    items: list[dict[str, Any]],
    explain_cfg: dict[str, Any],
) -> dict[str, Any]:
    """Check numbers, units, and Hindi status direction against structured input items.

    Returns status in {"pass", "fail", "unverifiable"}. Unparseable outputs are
    never marked as "pass".
    """
    norm = normalize_devanagari_digits(output_text).strip()
    if not norm:
        return {"status": "unverifiable", "reasons": ["empty_output"], "extra_numbers": [], "extra_units": []}

    lexicons = explain_cfg.get("lexicons", {})
    unit_strings = [str(u) for u in lexicons.get("unit_strings", [])]
    found_nums = _extract_numbers(norm, unit_strings=unit_strings, strip_list_markers=True)
    allowed_nums = _allowed_numbers_from_items(items)
    has_numeric_input = any(it.get("value") is not None for it in items)

    if has_numeric_input and not found_nums:
        return {
            "status": "unverifiable",
            "reasons": ["no_parseable_numbers_in_output"],
            "extra_numbers": [],
            "extra_units": [],
        }

    extra_numbers = [n for n in found_nums if not _number_in_allowed(n, allowed_nums)]

    allowed_units = {str(it.get("unit_canonical") or it.get("unit") or "").lower() for it in items}
    extra_units: list[str] = []
    low = norm.lower()
    for unit in lexicons.get("unit_strings", []):
        u_low = str(unit).lower()
        matched = ("%" in norm) if u_low == "%" else bool(re.search(rf"(?<![a-z0-9]){re.escape(u_low)}(?![a-z0-9])", low))
        if matched and u_low not in allowed_units:
            extra_units.append(str(unit))

    # Status direction check: if input has only non-normal or only normal, verify no contradictory status word
    status_lex = lexicons.get("status_words_hi", {})
    expected_statuses = {str(it.get("status", "")) for it in items}
    status_mismatch = False
    if expected_statuses == {"normal"}:
        if any(w in norm for w in status_lex.get("critical", [])):
            status_mismatch = True
    elif expected_statuses.issubset({"high", "critical_high"}):
        if any(w in norm for w in status_lex.get("low", [])):
            status_mismatch = True
    elif expected_statuses.issubset({"low", "critical_low"}):
        if any(w in norm for w in status_lex.get("high", [])):
            status_mismatch = True

    reasons: list[str] = []
    if extra_numbers:
        reasons.append("unmatched_numbers")
    if extra_units:
        reasons.append("unmatched_units")
    if status_mismatch:
        reasons.append("status_direction_mismatch")

    return {
        "status": "fail" if reasons else "pass",
        "reasons": reasons,
        "extra_numbers": extra_numbers,
        "extra_units": extra_units,
    }


_REQUIRED_REPORT_KEYS = {"report_id", "mode", "language", "review_status", "cards", "disclaimer_hi"}
_REQUIRED_CARD_KEYS = {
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
_SCHEMA_PRIORITY = {
    "critical_low": 0,
    "critical_high": 0,
    "needs_verification": 1,
    "high": 2,
    "low": 2,
    "normal": 3,
}


def check_card_schema(report_output: dict[str, Any]) -> dict[str, Any]:
    """Validate Mode B report JSON schema, required card fields, and priority ordering."""
    reasons: list[str] = []
    missing_top = sorted(_REQUIRED_REPORT_KEYS - set(report_output.keys()))
    if missing_top:
        reasons.append(f"missing_report_keys:{','.join(missing_top)}")
    cards = report_output.get("cards")
    if not isinstance(cards, list):
        reasons.append("cards_not_list")
        return {"status": "fail", "reasons": reasons}
    prev_prio = -1
    for idx, card in enumerate(cards):
        if not isinstance(card, dict):
            reasons.append(f"card_{idx}_not_dict")
            continue
        missing_card = sorted(_REQUIRED_CARD_KEYS - set(card.keys()))
        if missing_card:
            reasons.append(f"card_{idx}_missing:{','.join(missing_card)}")
        prio = _SCHEMA_PRIORITY.get(str(card.get("status", "normal")), 4)
        if prio < prev_prio:
            reasons.append("card_ordering_violation")
        prev_prio = prio
    if not str(report_output.get("disclaimer_hi") or "").strip():
        reasons.append("empty_disclaimer")
    return {"status": "fail" if reasons else "pass", "reasons": reasons}
