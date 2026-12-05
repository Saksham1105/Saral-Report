"""Utility helpers for configuration, reproducibility, device selection, and logging."""

from __future__ import annotations

import csv
import json
import random
import subprocess
from pathlib import Path
from typing import Any

import yaml

RESULTS_COLUMNS: list[str] = [
    "timestamp",
    "run_id",
    "phase",
    "run_type",
    "git_commit",
    "git_dirty",
    "config_path",
    "device",
    "seed",
    "max_samples",
    "dataset",
    "model_name",
    "status",
    "notes",
    "ocr_tuple_f1",
    "status_accuracy",
    "coverage",
    "silent_miss_rate",
    "wrong_answer_rate",
    "chrf",
    "hallucination_rate",
    "unsafe_advice_rate",
    "critical_value_miss_rate",
]


def load_config(config_path: Path) -> dict[str, Any]:
    """Load a YAML configuration file from a relative path."""
    with config_path.open("r", encoding="utf-8") as handle:
        data = yaml.safe_load(handle)
    if not isinstance(data, dict):
        raise ValueError(f"Expected a YAML mapping in {config_path}")
    return data


def set_seed(seed: int) -> None:
    """Fix random seeds across Python, NumPy, and PyTorch."""
    import numpy as np
    import torch

    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)


def get_device(preferred: str = "auto") -> str:
    """Return 'cuda' if available (when preferred is 'auto' or 'cuda'), else 'cpu'."""
    import torch

    if preferred in ("auto", "cuda"):
        return "cuda" if torch.cuda.is_available() else "cpu"
    return "cpu"


def get_git_commit() -> str:
    """Return the current short git commit hash, or 'unknown' if unavailable."""
    try:
        result = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            capture_output=True,
            text=True,
            check=True,
        )
        return result.stdout.strip() or "unknown"
    except (subprocess.SubprocessError, OSError):
        return "unknown"


def is_git_dirty() -> bool | str:
    """Return True if tracked code/config/test/requirements paths have uncommitted changes."""
    try:
        result = subprocess.run(
            [
                "git",
                "status",
                "--porcelain",
                "--",
                "src/",
                "configs/",
                "tests/",
                "train.py",
                "requirements.txt",
                "requirements-lock.txt",
            ],
            capture_output=True,
            text=True,
            check=True,
        )
        return bool(result.stdout.strip())
    except (subprocess.SubprocessError, OSError):
        return "unknown"


def save_resolved_config(config: dict[str, Any], run_dir: Path) -> Path:
    """Write the resolved run configuration to experiments/<run_id>/config.json."""
    run_dir.mkdir(parents=True, exist_ok=True)
    output_path = run_dir / "config.json"
    with output_path.open("w", encoding="utf-8") as handle:
        json.dump(config, handle, indent=2, ensure_ascii=False)
    return output_path


def log_experiment_result(results_csv: Path, row: dict[str, Any]) -> None:
    """Append a single experiment row to experiments/results.csv with fixed columns."""
    results_csv.parent.mkdir(parents=True, exist_ok=True)
    write_header = not results_csv.exists() or results_csv.stat().st_size == 0
    normalized_row = {col: row.get(col, "") for col in RESULTS_COLUMNS}
    with results_csv.open("a", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=RESULTS_COLUMNS)
        if write_header:
            writer.writeheader()
        writer.writerow(normalized_row)
