"""Unit tests for Phase 0 configuration, seeding, and CSV logging utilities."""

from __future__ import annotations

import csv
import random
from pathlib import Path

import numpy as np
import torch

from src.utils import RESULTS_COLUMNS, is_git_dirty, load_config, log_experiment_result, set_seed


def test_load_config_reads_baseline_yaml() -> None:
    """Verify load_config parses configs/baseline.yaml and required keys."""
    cfg = load_config(Path("configs/baseline.yaml"))
    assert cfg["project"]["languages"] == ["hi"]
    assert cfg["seed"] == 42
    assert cfg["training"]["status"] == "placeholder, not tuned"


def test_set_seed_is_reproducible() -> None:
    """Verify set_seed produces identical random sequences across calls."""
    set_seed(123)
    py_a = random.random()
    np_a = float(np.random.rand())
    torch_a = float(torch.rand(1).item())

    set_seed(123)
    py_b = random.random()
    np_b = float(np.random.rand())
    torch_b = float(torch.rand(1).item())

    assert py_a == py_b
    assert np_a == np_b
    assert torch_a == torch_b


def test_log_experiment_result_writes_run_type_and_columns(tmp_path: Path) -> None:
    """Verify CSV logger writes the full schema including run_type and git_dirty."""
    csv_path = tmp_path / "results.csv"
    log_experiment_result(
        csv_path,
        {
            "timestamp": "2026-11-28T00:00:00+00:00",
            "run_id": "test_run_1",
            "phase": "phase0",
            "run_type": "smoke",
            "git_dirty": "false",
            "status": "placeholder_ok",
        },
    )

    with csv_path.open("r", encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))

    assert len(rows) == 1
    assert list(rows[0].keys()) == RESULTS_COLUMNS
    assert "git_dirty" in RESULTS_COLUMNS
    assert rows[0]["run_type"] == "smoke"
    assert rows[0]["git_dirty"] == "false"
    assert rows[0]["ocr_tuple_f1"] == ""


def test_is_git_dirty_returns_bool_or_unknown() -> None:
    """Verify is_git_dirty returns a boolean in a valid git repository."""
    dirty = is_git_dirty()
    assert isinstance(dirty, bool) or dirty == "unknown"


def test_is_git_dirty_ignores_docs_and_experiments(monkeypatch: object) -> None:
    """Verify is_git_dirty passes only code/config/test/requirements pathspecs to git."""
    import subprocess
    from src import utils

    captured: list[list[str]] = []

    def fake_run(cmd: list[str], **_kwargs: object) -> subprocess.CompletedProcess[str]:
        captured.append(cmd)
        return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")

    monkeypatch.setattr(subprocess, "run", fake_run)  # type: ignore[attr-defined]
    assert utils.is_git_dirty() is False
    assert captured
    cmd = captured[0]
    assert "src/" in cmd
    assert "configs/" in cmd
    assert "docs/" not in cmd
    assert "experiments/" not in cmd
    assert "data/" not in cmd
