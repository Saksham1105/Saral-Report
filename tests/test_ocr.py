"""Unit tests for Phase 2 parser, metrics, and --final split guard."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from src.ocr.base import OCRBox, OCREngine
from src.ocr.cache import compute_image_sha256, extract_with_cache, get_cache_path
from src.ocr.evaluate import aggregate_metrics, classify_error_cause, score_report, validate_split_guard
from src.ocr.parser import parse_ocr_boxes


def _load_ranges() -> dict:
    with Path("configs/synthetic_ranges.yaml").open("r", encoding="utf-8") as handle:
        return yaml.safe_load(handle)


def test_parser_handles_ocr_confusions_and_unit_scaling() -> None:
    """Verify O/0, l/1 fixes, cells/cumm -> 10^3/uL scaling, and low-confidence flag."""
    ranges_cfg = _load_ranges()
    boxes: list[OCRBox] = [
        ("Haemoglobin", (40.0, 200.0, 180.0, 224.0), 0.99),
        ("l4.O", (360.0, 200.0, 420.0, 224.0), 0.72),
        ("g/dL", (520.0, 200.0, 580.0, 224.0), 0.98),
        ("13.0 - 17.0", (690.0, 200.0, 820.0, 224.0), 0.97),
        ("WBC Count", (40.0, 260.0, 180.0, 284.0), 0.98),
        ("8500", (360.0, 260.0, 420.0, 284.0), 0.96),
        ("cells/cumm", (520.0, 260.0, 640.0, 284.0), 0.95),
        ("4000 - 11000", (690.0, 260.0, 840.0, 284.0), 0.94),
    ]
    parsed = parse_ocr_boxes(boxes, ranges_cfg=ranges_cfg, confidence_threshold=0.85)
    assert len(parsed) == 2

    hb = parsed[0]
    assert hb["test_name_canonical"] == "hemoglobin"
    assert hb["value"] == 14.0
    assert hb["unit_canonical"] == "g/dL"
    assert hb["needs_verification"] is True

    wbc = parsed[1]
    assert wbc["test_name_canonical"] == "wbc_count"
    assert wbc["value"] == 8.5
    assert wbc["unit_canonical"] == "10^3/uL"
    assert wbc["needs_verification"] is False


def test_metrics_and_bootstrap_ci() -> None:
    """Verify field/tuple scoring and deterministic bootstrap CIs."""
    expected = [
        {
            "canonical_name": "hemoglobin",
            "canonical_value": 14.0,
            "canonical_unit": "g/dL",
            "printed_reference_range": "13.0 - 17.0",
        }
    ]
    predicted = [
        {
            "test_name_canonical": "hemoglobin",
            "value": 14.0,
            "unit_canonical": "g/dL",
            "printed_reference_range": "13.0 - 17.0",
        }
    ]
    counts, errors = score_report("syn_0001", expected, predicted)
    assert errors == []
    summary = aggregate_metrics([counts], seed=42, n_resamples=100)
    assert summary["tuple"]["f1"] == 1.0
    assert summary["tuple"]["f1_ci95"] == [1.0, 1.0]


def test_final_split_guard() -> None:
    """Verify test split is refused without --final and allowed with --final."""
    assert validate_split_guard("dev", is_final=False) == "dev"
    assert validate_split_guard("test", is_final=True) == "final"
    with pytest.raises(ValueError, match="--final"):
        validate_split_guard("test", is_final=False)


def test_strict_numeric_scoring_no_tolerance() -> None:
    """Verify scoring requires exact numeric match (5.1 vs 5.2 is wrong; 12.0 == 12)."""
    exp = [
        {
            "canonical_name": "hemoglobin",
            "canonical_value": 5.1,
            "canonical_unit": "g/dL",
            "printed_reference_range": "12 - 16",
        }
    ]
    pred_wrong = [
        {
            "test_name_canonical": "hemoglobin",
            "value": 5.2,
            "unit_canonical": "g/dL",
            "printed_reference_range": "12.0 - 16.0",
        }
    ]
    counts_wrong, errs_wrong = score_report("r1", exp, pred_wrong)
    assert counts_wrong["value"] == (0, 1, 1)
    assert counts_wrong["printed_reference_range"] == (1, 0, 0)
    assert counts_wrong["tuple"] == (0, 1, 1)
    assert any(e["field"] == "value" for e in errs_wrong)


class _DummyEngine(OCREngine):
    def __init__(self, version: str = "1.0") -> None:
        self.name = "dummy"
        self.version = version
        self.calls = 0

    def extract(self, image_path: Path) -> list[OCRBox]:
        self.calls += 1
        return [("Hemoglobin", (0.0, 0.0, 10.0, 10.0), 0.99)]


def test_ocr_cache_hit_miss_and_key_invalidation(tmp_path: Path) -> None:
    """Verify cache miss -> hit, and key change when image or engine version changes."""
    img = tmp_path / "img.png"
    img.write_bytes(b"fake-image-v1")
    cache_dir = tmp_path / "cache"

    eng1 = _DummyEngine(version="1.0")
    boxes1, _sec1, hit1 = extract_with_cache(eng1, img, cache_dir)
    assert hit1 is False
    assert eng1.calls == 1

    boxes2, _sec2, hit2 = extract_with_cache(eng1, img, cache_dir)
    assert hit2 is True
    assert eng1.calls == 1
    assert boxes1 == boxes2

    eng2 = _DummyEngine(version="2.0")
    _b3, _s3, hit3 = extract_with_cache(eng2, img, cache_dir)
    assert hit3 is False
    assert eng2.calls == 1

    img.write_bytes(b"fake-image-v2")
    _b4, _s4, hit4 = extract_with_cache(eng1, img, cache_dir)
    assert hit4 is False
    assert get_cache_path(cache_dir, "dummy", "1.0", compute_image_sha256(img)).exists()


def test_error_classification_causes() -> None:
    """Verify deterministic error cause classification from cached OCR text."""
    assert classify_error_cause("printed_reference_range", "10 - 40", "", "range_mismatch", ["AST", "25", "U/L"]) == "ocr_miss"
    assert classify_error_cause("printed_reference_range", "10 - 40", "", "range_mismatch", ["AST", "Ref Range: 10 - 40 U/L"]) == "parser_miss"
    assert classify_error_cause("unit", "uIU/mL", "ulU/mL", "unit_mismatch", ["TSH", "2.1", "ulU/mL"]) == "normalization_error"
    assert classify_error_cause("test_name", "ldl_cholesterol", "<MISSING>", "ocr_or_alias_miss", ["LDL Cholestero1"], {"ldl_cholesterol": ["LDL Cholesterol"]}) == "alias_miss"
    assert classify_error_cause("test_name", "<NONE>", "blood_urea", "false_positive_test_name", ["Blood Sugar Panel"]) == "other"


def test_fix1_multiline_ref_range() -> None:
    """Verify sub-line Ref Range is attached to the preceding test row."""
    ranges_cfg = _load_ranges()
    boxes: list[OCRBox] = [
        ("Total Bilirubin", (60.0, 180.0, 220.0, 204.0), 0.99),
        ("0.59 mg/dL", (700.0, 185.0, 820.0, 209.0), 0.98),
        ("Ref Range: 0.20 - 1.20 mg/dL", (62.0, 215.0, 310.0, 238.0), 0.97),
    ]
    parsed = parse_ocr_boxes(boxes, ranges_cfg=ranges_cfg)
    assert len(parsed) == 1
    assert parsed[0]["test_name_canonical"] == "total_bilirubin"
    assert parsed[0]["printed_reference_range"] == "0.20 - 1.20"


def test_fix2_rotated_block_value_attachment() -> None:
    """Verify slightly rotated standalone or sub-line value boxes attach to their test row."""
    ranges_cfg = _load_ranges()
    boxes: list[OCRBox] = [
        ("145 mg/dL", (690.0, 260.0, 798.0, 291.0), 0.99),
        ("LDL-C", (52.0, 282.0, 116.0, 306.0), 0.98),
        ("Ref Range: 50 - 100 mg/dL", (54.0, 302.0, 235.0, 330.0), 0.97),
    ]
    parsed = parse_ocr_boxes(boxes, ranges_cfg=ranges_cfg)
    assert len(parsed) == 1
    assert parsed[0]["test_name_canonical"] == "ldl_cholesterol"
    assert parsed[0]["value"] == 145.0
    assert parsed[0]["printed_reference_range"] == "50 - 100"


def test_fix3_unit_il_normalization() -> None:
    """Verify I/l/1 OCR confusion is normalized only in known unit strings."""
    ranges_cfg = _load_ranges()
    boxes: list[OCRBox] = [
        ("TSH", (40.0, 200.0, 120.0, 224.0), 0.99),
        ("2.73", (360.0, 200.0, 420.0, 224.0), 0.99),
        ("ulU/mL", (520.0, 200.0, 610.0, 224.0), 0.98),
        ("0.40 - 4.50", (690.0, 200.0, 820.0, 224.0), 0.99),
    ]
    parsed = parse_ocr_boxes(boxes, ranges_cfg=ranges_cfg)
    assert len(parsed) == 1
    assert parsed[0]["unit_canonical"] == "uIU/mL"
    assert parsed[0]["value"] == 2.73


def test_fix4_ignore_panel_and_metadata_headers() -> None:
    """Verify panel titles and Report ID metadata lines are ignored before alias matching."""
    ranges_cfg = _load_ranges()
    boxes: list[OCRBox] = [
        ("Report ID: syn_0012 (SYN-PT-0012)", (520.0, 70.0, 810.0, 100.0), 0.99),
        ("Blood Sugar Panel", (40.0, 130.0, 240.0, 160.0), 0.99),
        ("Fasting Blood Sugar", (40.0, 190.0, 240.0, 214.0), 0.99),
        ("91 mg/dL", (680.0, 190.0, 780.0, 214.0), 0.98),
        ("Ref Range: 70 - 99 mg/dL", (40.0, 220.0, 260.0, 244.0), 0.98),
    ]
    parsed = parse_ocr_boxes(boxes, ranges_cfg=ranges_cfg)
    assert len(parsed) == 1
    assert parsed[0]["test_name_canonical"] == "fasting_glucose"
    assert parsed[0]["value"] == 91.0
