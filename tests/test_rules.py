"""Comprehensive unit tests for Phase 3 range parser and clinical rules engine."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from src.rules.engine import RulesEngine
from src.rules.evaluate import validate_split_guard
from src.rules.range_parser import parse_printed_range


def _clinical_engine() -> RulesEngine:
    ref = yaml.safe_load(Path("data/reference/clinical_ranges.yaml").read_text(encoding="utf-8"))
    rules = yaml.safe_load(Path("configs/rules.yaml").read_text(encoding="utf-8"))
    conv = yaml.safe_load(Path("configs/unit_conversions.yaml").read_text(encoding="utf-8"))
    return RulesEngine(ref, rules, is_fixture=False, conversions_cfg=conv)


def _item(
    name: str = "tsh",
    value: float | None = 2.0,
    unit: str = "uIU/mL",
    printed_range: str = "0.4 - 4.8",
    needs_verification: bool = False,
    confidence: float = 0.99,
) -> dict:
    return {
        "test_name_canonical": name,
        "value": value,
        "unit_canonical": unit,
        "printed_reference_range": printed_range,
        "needs_verification": needs_verification,
        "confidence": confidence,
        "field_confidences": {
            "test_name": confidence,
            "value": confidence,
            "unit": confidence,
            "printed_reference_range": confidence,
        },
    }


@pytest.mark.parametrize(
    "raw,val,expected",
    [
        ("10 - 20", 10.0, "normal"),
        ("10 - 20", 20.0, "normal"),
        ("10-20", 10.0, "normal"),
        ("10-20", 9.9, "low"),
        ("10-20", 20.1, "high"),
        ("<=20", 20.0, "normal"),
        ("<=20", 20.1, "high"),
        ("<20", 20.0, "high"),
        ("<20", 19.9, "normal"),
        (">=10", 10.0, "normal"),
        (">=10", 9.9, "low"),
        (">10", 10.0, "low"),
        (">10", 10.1, "normal"),
        ("up to 20", 20.0, "normal"),
        ("up to 20", 20.1, "high"),
    ],
)
def test_boundary_and_range_forms(raw: str, val: float, expected: str) -> None:
    """Verify inclusive vs exclusive boundary semantics for all supported range forms."""
    eng = _clinical_engine()
    res = eng.evaluate_test(_item(name="alt_sgpt", value=val, unit="U/L", printed_range=raw))
    assert res["status"] == expected


@pytest.mark.parametrize("raw", ["Negative", "See note", "Reactive", ""])
def test_qualitative_and_unparseable_ranges(raw: str) -> None:
    """Verify qualitative ranges give needs_verification; empty falls back when age/sex absent."""
    eng = _clinical_engine()
    res = eng.evaluate_test(_item(name="alt_sgpt", value=15.0, unit="U/L", printed_range=raw))
    assert res["status"] == "needs_verification"
    if raw:
        assert res["reason_code"] == "unparseable_or_qualitative_range"


def test_unit_mismatch_with_and_without_cited_factor() -> None:
    """Verify unit conversion works with cited factor and abstains without one."""
    eng = _clinical_engine()
    ok = eng.evaluate_test(_item(name="tsh", value=2.5, unit="mIU/L", printed_range="0.4 - 4.8 uIU/mL"))
    assert ok["status"] == "normal"

    bad = eng.evaluate_test(_item(name="tsh", value=2.5, unit="mg/dL", printed_range="0.4 - 4.8 uIU/mL"))
    assert bad["status"] == "needs_verification"
    assert bad["reason_code"] == "unit_mismatch_no_cited_factor"


def test_critical_union_two_sources_and_inclusivity() -> None:
    """Verify union across ARUP & UMich and inclusive vs exclusive critical thresholds."""
    eng = _clinical_engine()
    # Potassium 2.4 triggers both ARUP (<3.0) and UMich (<2.5)
    both = eng.evaluate_test(_item(name="serum_potassium", value=2.4, unit="mEq/L", printed_range="3.5 - 5.1"))
    assert both["status"] == "critical_low"
    assert set(both["triggering_sources"]) == {"arup_critical_2026", "umich_mlabs_2025"}

    # Potassium 2.8 triggers ARUP (<3.0) only
    arup_only = eng.evaluate_test(_item(name="serum_potassium", value=2.8, unit="mEq/L", printed_range="3.5 - 5.1"))
    assert arup_only["status"] == "critical_low"
    assert arup_only["triggering_sources"] == ["arup_critical_2026"]

    # Platelet 20.0: ARUP is <=20 (inclusive: true) -> triggers ARUP; UMich is <20 (inclusive: false)
    plt_20 = eng.evaluate_test(_item(name="platelet_count", value=20.0, unit="10^3/uL", printed_range="150 - 450"))
    assert plt_20["status"] == "critical_low"
    assert plt_20["triggering_sources"] == ["arup_critical_2026"]


def test_fallback_age_sex_pediatric_and_blood_urea() -> None:
    """Verify age/sex fallback, pediatric abstention, and blood_urea without printed range."""
    eng = _clinical_engine()
    # Missing age/sex
    no_demo = eng.evaluate_test(_item(name="hemoglobin", value=14.0, unit="g/dL", printed_range=""))
    assert no_demo["status"] == "needs_verification"
    assert no_demo["reason_code"] == "missing_age_or_sex_for_fallback"

    # Pediatric age < 18
    ped = eng.evaluate_test(_item(name="hemoglobin", value=6.0, unit="g/dL", printed_range=""), age=12, sex="male")
    assert ped["status"] == "needs_verification"
    assert ped["reason_code"] == "pediatric_not_supported"

    # Adult female hemoglobin fallback (12.1 - 15.1)
    fem = eng.evaluate_test(_item(name="hemoglobin", value=12.5, unit="g/dL", printed_range=""), age=30, sex="female")
    assert fem["status"] == "normal"
    assert fem["provenance"] == "medlineplus_003645"

    # blood_urea has no cited fallback range
    urea = eng.evaluate_test(_item(name="blood_urea", value=30.0, unit="mg/dL", printed_range=""), age=30, sex="male")
    assert urea["status"] == "needs_verification"
    assert urea["reason_code"] == "missing_cited_fallback_range"


def test_range_inconsistent_and_abstention_possible_critical() -> None:
    """Verify range_inconsistent, missing_value, and possible_critical on low confidence."""
    eng = _clinical_engine()
    bad_order = eng.evaluate_test(_item(name="alt_sgpt", value=20.0, unit="U/L", printed_range="50 - 10"))
    assert bad_order["status"] == "needs_verification"
    assert bad_order["reason_code"] == "range_inconsistent"

    non_overlap = eng.evaluate_test(_item(name="alt_sgpt", value=20.0, unit="U/L", printed_range="500 - 900"))
    assert non_overlap["status"] == "needs_verification"
    assert non_overlap["reason_code"] == "range_inconsistent"

    missing = eng.evaluate_test(_item(name="alt_sgpt", value=None, unit="U/L", printed_range="4 - 36"))
    assert missing["status"] == "needs_verification"
    assert missing["reason_code"] == "missing_value"

    low_conf_crit = eng.evaluate_test(
        _item(name="serum_potassium", value=2.4, unit="mEq/L", printed_range="3.5 - 5.1", needs_verification=True, confidence=0.6)
    )
    assert low_conf_crit["status"] == "needs_verification"
    assert low_conf_crit["reason_code"] == "low_ocr_confidence"
    assert low_conf_crit["possible_critical"] is True


def test_rules_evaluate_final_guard() -> None:
    """Verify Phase 3 evaluator refuses test split without --final."""
    assert validate_split_guard("dev", is_final=False) == "dev"
    assert validate_split_guard("test", is_final=True) == "final"
    with pytest.raises(ValueError, match="--final"):
        validate_split_guard("test", is_final=False)


def test_cells_cumm_range_conversion_and_mismatched_units() -> None:
    """Verify cells/cumm 4000-11000 converts to 10^3/uL cleanly and unknown units abstain."""
    eng = _clinical_engine()
    ok = eng.evaluate_test(
        _item(name="wbc_count", value=8.5, unit="10^3/uL", printed_range="4000 - 11000 cells/cumm")
    )
    assert ok["status"] == "normal"

    bad = eng.evaluate_test(
        _item(name="wbc_count", value=8.5, unit="mg/dL", printed_range="4000 - 11000 cells/cumm")
    )
    assert bad["status"] == "needs_verification"
    assert bad["reason_code"] == "unit_mismatch_no_cited_factor"
