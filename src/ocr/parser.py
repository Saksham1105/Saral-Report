"""Engine-agnostic parser v1 converting OCRBox tuples into structured lab rows."""

from __future__ import annotations

import re
import statistics
from typing import Any

from rapidfuzz import fuzz

from src.ocr.base import OCRBox

_RANGE_RE = re.compile(r"([0-9OoIl.,]+)\s*[-–to]+\s*([0-9OoIl.,]+)")
_NUM_RE = re.compile(r"([0-9OoIl.,]+)")
_INLINE_REF_RE = re.compile(r"Ref(?:erence)?(?:\s*Range)?[:\s]*([0-9OoIl.,]+\s*[-–]\s*[0-9OoIl.,]+)", re.IGNORECASE)

_HEADER_SKIP_TOKENS = {
    "test name",
    "result",
    "unit",
    "units",
    "reference range",
    "investigation",
    "observed",
    "ref. interval",
    "synthetic sample",
    "not a real report",
}

_UNIT_SYNONYMS: dict[str, str] = {
    "g/dl": "g/dL",
    "g/d1": "g/dL",
    "gm/dl": "g/dL",
    "10^3/ul": "10^3/uL",
    "103/ul": "10^3/uL",
    "cells/cumm": "cells/cumm",
    "10^6/ul": "10^6/uL",
    "106/ul": "10^6/uL",
    "million/cumm": "million/cumm",
    "mg/dl": "mg/dL",
    "mg/d1": "mg/dL",
    "uiu/ml": "uIU/mL",
    "ulu/ml": "uIU/mL",
    "u1u/ml": "uIU/mL",
    "miu/l": "mIU/L",
    "mlu/l": "mIU/L",
    "ng/dl": "ng/dL",
    "ng/d1": "ng/dL",
    "pg/ml": "pg/mL",
    "pg/m1": "pg/mL",
    "u/l": "U/L",
    "u/1": "U/L",
    "iu/l": "IU/L",
    "iu/1": "IU/L",
    "meq/l": "mEq/L",
    "meq/1": "mEq/L",
    "mmol/l": "mmol/L",
    "mmol/1": "mmol/L",
    "%": "%",
}


def clean_ocr_number(raw: str) -> float | None:
    """Parse a numeric token while fixing common OCR confusions (O/0, l/I/1, comma)."""
    text = raw.strip()
    if not text:
        return None
    trans = str.maketrans({"O": "0", "o": "0", "l": "1", "I": "1", "|": "1", ",": "."})
    cleaned = text.translate(trans)
    cleaned = re.sub(r"[^0-9.]", "", cleaned)
    if cleaned.count(".") > 1:
        parts = cleaned.split(".")
        cleaned = parts[0] + "." + "".join(parts[1:])
    if not cleaned or cleaned == ".":
        return None
    try:
        return float(cleaned)
    except ValueError:
        return None


def parse_range_text(raw: str) -> tuple[float, float] | None:
    """Extract a ``(low, high)`` numeric tuple from a reference range string."""
    match = _RANGE_RE.search(raw)
    if not match:
        return None
    low = clean_ocr_number(match.group(1))
    high = clean_ocr_number(match.group(2))
    if low is None or high is None:
        return None
    return (low, high)


def normalize_unit(raw_unit: str) -> str:
    """Normalize common OCR unit variants to a standard display form."""
    key = re.sub(r"\s+", "", raw_unit.strip().lower())
    return _UNIT_SYNONYMS.get(key, raw_unit.strip())


def build_alias_index(ranges_cfg: dict[str, Any]) -> list[dict[str, Any]]:
    """Flatten test parameters and their aliases/unit variants from config."""
    entries: list[dict[str, Any]] = []
    for test_type_cfg in ranges_cfg.get("test_types", {}).values():
        for param in test_type_cfg.get("parameters", []):
            entries.append(param)
    return entries


def match_test_alias(
    raw_name: str,
    alias_entries: list[dict[str, Any]],
    fuzzy_threshold: float,
) -> tuple[dict[str, Any] | None, float]:
    """Fuzzy-match ``raw_name`` against configured test aliases."""
    candidate = raw_name.strip().lower()
    if not candidate:
        return None, 0.0

    best_entry: dict[str, Any] | None = None
    best_score = 0.0
    for entry in alias_entries:
        for alias in entry.get("aliases", []):
            score = float(fuzz.WRatio(candidate, alias.lower()))
            if score > best_score:
                best_score = score
                best_entry = entry

    if best_entry is not None and best_score >= fuzzy_threshold:
        return best_entry, best_score / 100.0
    return None, best_score / 100.0


def group_boxes_into_rows(boxes: list[OCRBox], y_tolerance_ratio: float = 0.6) -> list[list[OCRBox]]:
    """Cluster OCR boxes into horizontal rows sorted top-to-bottom, left-to-right."""
    if not boxes:
        return []
    heights = [max(1.0, b[1][3] - b[1][1]) for b in boxes]
    y_tol = max(6.0, statistics.median(heights) * y_tolerance_ratio)

    sorted_boxes = sorted(boxes, key=lambda b: ((b[1][1] + b[1][3]) / 2.0, b[1][0]))
    rows: list[list[OCRBox]] = []
    row_y_centers: list[float] = []

    for box in sorted_boxes:
        yc = (box[1][1] + box[1][3]) / 2.0
        if rows and abs(yc - row_y_centers[-1]) <= y_tol:
            rows[-1].append(box)
            row_y_centers[-1] = sum((b[1][1] + b[1][3]) / 2.0 for b in rows[-1]) / len(rows[-1])
        else:
            rows.append([box])
            row_y_centers.append(yc)

    for row in rows:
        row.sort(key=lambda b: b[1][0])
    return rows


def _is_header_or_meta(row_text: str) -> bool:
    low = row_text.lower()
    if any(tok in low for tok in _HEADER_SKIP_TOKENS):
        return True
    if any(
        kw in low
        for kw in (
            "panel",
            "profile",
            "function test",
            "complete blood count",
            "report id",
            "patient id",
        )
    ):
        return True
    if low.startswith("patient") or low.startswith("name:"):
        return True
    return False


def _scale_to_canonical(
    value: float | None,
    raw_unit: str,
    param_entry: dict[str, Any],
) -> tuple[float | None, str]:
    norm_u = normalize_unit(raw_unit)
    for variant in param_entry.get("unit_variants", []):
        if normalize_unit(str(variant["unit"])) == norm_u:
            scale = float(variant.get("scale", 1.0))
            if value is not None and scale != 0.0:
                return round(value / scale, 4), str(param_entry["canonical_unit"])
            return value, str(param_entry["canonical_unit"])
    return value, norm_u or str(param_entry["canonical_unit"])


def parse_ocr_boxes(
    boxes: list[OCRBox],
    ranges_cfg: dict[str, Any],
    fuzzy_threshold: float = 80.0,
    confidence_threshold: float = 0.85,
    y_tolerance_ratio: float = 0.6,
) -> list[dict[str, Any]]:
    """Parse OCRBox list into structured test records with per-field confidence."""
    alias_entries = build_alias_index(ranges_cfg)
    rows = group_boxes_into_rows(boxes, y_tolerance_ratio=y_tolerance_ratio)

    extracted: list[dict[str, Any]] = []
    pending_param: dict[str, Any] | None = None
    pending_name_conf: float = 0.0
    pending_orphan_val: tuple[float | None, float, str, float] | None = None

    for row in rows:
        texts = [b[0] for b in row if b[0]]
        if not texts:
            continue
        joined = " ".join(texts)
        if _is_header_or_meta(joined):
            continue

        # Handle two-line inline blocks (e.g., layout_e: name on line 1, Result: ... (Ref: ...) on line 2)
        if len(row) == 1 and not _NUM_RE.search(joined):
            param, name_conf = match_test_alias(joined, alias_entries, fuzzy_threshold)
            if param is not None:
                pending_param = param
                pending_name_conf = min(row[0][2], name_conf)
            continue

        if pending_param is not None and ("result:" in joined.lower() or "ref:" in joined.lower()):
            ref_match = _INLINE_REF_RE.search(joined)
            ref_str = ref_match.group(1).strip() if ref_match else ""
            res_part = joined.split("(Ref")[0]
            val_match = re.search(r"Result[:\s]*([0-9OoIl.,]+)\s*([^\s(]+)?", res_part, re.IGNORECASE)
            val_num = clean_ocr_number(val_match.group(1)) if val_match else None
            raw_unit = val_match.group(2) if val_match and val_match.group(2) else ""
            canon_val, canon_unit = _scale_to_canonical(val_num, raw_unit, pending_param)
            box_conf = min(b[2] for b in row)
            confs = {
                "test_name": pending_name_conf,
                "value": box_conf,
                "unit": box_conf if raw_unit else 0.0,
                "printed_reference_range": box_conf if ref_str else 0.0,
            }
            extracted.append(
                {
                    "test_name_canonical": pending_param["canonical_name"],
                    "value": canon_val,
                    "unit_canonical": canon_unit,
                    "printed_reference_range": ref_str,
                    "field_confidences": confs,
                    "confidence": round(min(confs.values()), 4),
                    "needs_verification": any(c < confidence_threshold for c in confs.values()),
                }
            )
            pending_param = None
            pending_orphan_val = None
            continue

        # If a single-box test name was pending and the next row is not an inline "Result:",
        # flush it as an open row so pending_orphan_val / Ref Range can attach.
        if pending_param is not None:
            v_num, v_conf, r_unit, u_conf = pending_orphan_val if pending_orphan_val is not None else (None, 0.0, "", 0.0)
            c_val, c_unit = _scale_to_canonical(v_num, r_unit, pending_param)
            confs = {
                "test_name": pending_name_conf,
                "value": v_conf,
                "unit": u_conf if r_unit else 0.0,
                "printed_reference_range": 0.0,
            }
            extracted.append(
                {
                    "test_name_canonical": pending_param["canonical_name"],
                    "value": c_val,
                    "unit_canonical": c_unit,
                    "printed_reference_range": "",
                    "field_confidences": confs,
                    "confidence": round(min(confs.values()), 4),
                    "needs_verification": any(c < confidence_threshold for c in confs.values()),
                }
            )
            pending_param = None
            pending_orphan_val = None

        # Handle sub-line "Ref Range: X - Y" (and any co-aligned value/unit box from slight rotation)
        if extracted and (not extracted[-1]["printed_reference_range"] or extracted[-1]["value"] is None):
            ref_only_match = _INLINE_REF_RE.search(joined)
            if ref_only_match and "result:" not in joined.lower():
                last = extracted[-1]
                box_conf = min(b[2] for b in row)
                last["printed_reference_range"] = ref_only_match.group(1).strip()
                last["field_confidences"]["printed_reference_range"] = box_conf
                for text, _bbox, score in row:
                    if not _INLINE_REF_RE.search(text) and last["value"] is None and _NUM_RE.search(text):
                        tokens = text.split()
                        v_num = clean_ocr_number(tokens[0])
                        r_unit = tokens[1] if len(tokens) > 1 else ""
                        param_entry = next(
                            (e for e in alias_entries if e["canonical_name"] == last["test_name_canonical"]),
                            None,
                        )
                        if param_entry is not None:
                            c_val, c_unit = _scale_to_canonical(v_num, r_unit, param_entry)
                            last["value"] = c_val
                            last["unit_canonical"] = c_unit
                        else:
                            last["value"] = v_num
                        last["field_confidences"]["value"] = float(score)
                        last["field_confidences"]["unit"] = float(score) if r_unit else last["field_confidences"]["unit"]
                last["confidence"] = round(min(last["field_confidences"].values()), 4)
                last["needs_verification"] = any(
                    c < confidence_threshold for c in last["field_confidences"].values()
                )
                pending_orphan_val = None
                continue

        pending_param = None
        param, match_conf = match_test_alias(row[0][0], alias_entries, fuzzy_threshold)
        if param is None:
            # Capture standalone "value [unit]" box shifted upward by slight rotation
            if len(row) == 1 and _NUM_RE.search(row[0][0]) and not _RANGE_RE.search(row[0][0]):
                tokens = row[0][0].split()
                v_num = clean_ocr_number(tokens[0])
                r_unit = tokens[1] if len(tokens) > 1 else ""
                if v_num is not None:
                    pending_orphan_val = (v_num, float(row[0][2]), r_unit, float(row[0][2]))
            continue

        name_conf = round(min(row[0][2], match_conf), 4)
        rest_boxes = row[1:]
        val_num: float | None = None
        val_conf = 0.0
        raw_unit = ""
        unit_conf = 0.0
        ref_str = ""
        ref_conf = 0.0

        for text, _bbox, score in rest_boxes:
            if not ref_str and _RANGE_RE.search(text):
                ref_str = _RANGE_RE.search(text).group(0)  # type: ignore[union-attr]
                ref_conf = float(score)
                continue
            if val_num is None and _NUM_RE.search(text):
                tokens = text.split()
                val_num = clean_ocr_number(tokens[0])
                val_conf = float(score)
                if len(tokens) > 1 and not raw_unit:
                    raw_unit = tokens[1]
                    unit_conf = float(score)
                continue
            if not raw_unit and text:
                raw_unit = text
                unit_conf = float(score)

        if val_num is None and pending_orphan_val is not None:
            val_num, val_conf, raw_unit, unit_conf = pending_orphan_val
        pending_orphan_val = None

        canon_val, canon_unit = _scale_to_canonical(val_num, raw_unit, param)
        confs = {
            "test_name": name_conf,
            "value": val_conf,
            "unit": unit_conf,
            "printed_reference_range": ref_conf,
        }
        extracted.append(
            {
                "test_name_canonical": param["canonical_name"],
                "value": canon_val,
                "unit_canonical": canon_unit,
                "printed_reference_range": ref_str,
                "field_confidences": confs,
                "confidence": round(min(confs.values()), 4),
                "needs_verification": any(c < confidence_threshold for c in confs.values()),
            }
        )

    return extracted
