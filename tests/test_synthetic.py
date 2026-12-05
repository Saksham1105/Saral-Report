"""Unit and integration tests for the Phase 1 synthetic lab report generator."""

from __future__ import annotations

import json
from pathlib import Path

from src.synthetic.generate import TEST_TYPE_ORDER, generate_dataset

REQUIRED_TEST_KEYS = {
    "printed_name",
    "canonical_name",
    "printed_value",
    "canonical_value",
    "printed_unit",
    "canonical_unit",
    "printed_reference_range",
    "flag",
}
VALID_FLAGS = {"normal", "high", "low", "critical"}


def test_deterministic_five_reports(tmp_path: Path) -> None:
    """Generating 5 reports twice with the same seed produces identical SHA-256 hashes."""
    dir_a = tmp_path / "run_a"
    dir_b = tmp_path / "run_b"

    man_a = generate_dataset(Path("configs/synthetic.yaml"), output_dir=dir_a, count=5, seed=42, copy_samples=False)
    man_b = generate_dataset(Path("configs/synthetic.yaml"), output_dir=dir_b, count=5, seed=42, copy_samples=False)

    hashes_a = [(r["report_id"], r["image_sha256"], r["json_sha256"]) for r in man_a["reports"]]
    hashes_b = [(r["report_id"], r["image_sha256"], r["json_sha256"]) for r in man_b["reports"]]
    assert hashes_a == hashes_b


def test_full_fifty_reports_schema_coverage_and_split_minimums(tmp_path: Path) -> None:
    """Validate schema, all 6 test types, unseen layout isolation, and split minimums."""
    manifest = generate_dataset(
        Path("configs/synthetic.yaml"),
        output_dir=tmp_path / "syn50",
        count=50,
        seed=42,
        copy_samples=False,
    )
    reports = manifest["reports"]
    assert len(reports) == 50
    assert manifest["split_counts"] == {"dev": 30, "test": 20}
    assert set(manifest["library_versions"].keys()) == {"Pillow", "OpenCV", "NumPy"}
    assert len(manifest["font_sha256"]) == 7

    seen_test_types = set()
    dev_reports = [r for r in reports if r["split"] == "dev"]
    test_reports = [r for r in reports if r["split"] == "test"]

    assert sum(1 for r in dev_reports if r["has_critical"]) >= 6
    assert sum(1 for r in dev_reports if r["has_abnormal"]) >= 7
    assert sum(1 for r in dev_reports if r["is_distorted"]) >= 9
    assert all(r["layout_id"] != "layout_e" for r in dev_reports)

    assert sum(1 for r in test_reports if r["has_critical"]) >= 4
    assert sum(1 for r in test_reports if r["has_abnormal"]) >= 5
    assert sum(1 for r in test_reports if r["is_distorted"]) >= 6
    assert any(r["layout_id"] == "layout_e" for r in test_reports)

    for entry in reports:
        assert Path(entry["image_path"]).exists()
        json_path = Path(entry["json_path"])
        assert json_path.exists()
        data = json.loads(json_path.read_text(encoding="utf-8"))
        assert data["ranges_are_synthetic"] is True
        assert data["footer_text"] == "SYNTHETIC SAMPLE - NOT A REAL REPORT"
        assert data["split"] in {"dev", "test"}
        assert isinstance(data["is_distorted"], bool)
        seen_test_types.add(data["test_type"])
        for row in data["tests"]:
            assert REQUIRED_TEST_KEYS.issubset(row.keys())
            assert row["flag"] in VALID_FLAGS

    assert seen_test_types == set(TEST_TYPE_ORDER)
