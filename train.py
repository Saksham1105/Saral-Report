"""Phase 0 entry point for the Medical Report Simplifier.

Runs a clearly labelled PLACEHOLDER pipeline step on CPU/CUDA to verify
configuration loading, seed fixing, resolved config archiving, and CSV logging.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.utils import (
    get_device,
    get_git_commit,
    is_git_dirty,
    log_experiment_result,
    load_config,
    save_resolved_config,
    set_seed,
)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse CLI arguments for the training/smoke-test entry point."""
    parser = argparse.ArgumentParser(
        description="Medical Report Simplifier — Phase 0 placeholder runner."
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=Path("configs/baseline.yaml"),
        help="Relative path to YAML configuration file.",
    )
    parser.add_argument(
        "--max-samples",
        type=int,
        default=None,
        help="Maximum number of samples to process (for smoke tests).",
    )
    parser.add_argument(
        "--run-type",
        type=str,
        choices=["smoke", "dev", "final"],
        default="smoke",
        help="Run category recorded in experiments/results.csv.",
    )
    return parser.parse_args(argv)


def run_placeholder_step(sample_count: int, device: str) -> None:
    """Execute a Phase 0 placeholder step without fake training or fake metrics."""
    print(
        f"[PLACEHOLDER] Phase 0 skeleton run on device={device} "
        f"with sample_count={sample_count}. No training or real metrics computed."
    )
    for idx in range(sample_count):
        _ = {"placeholder_sample_id": idx, "status": "skipped_phase0"}


def main(argv: list[str] | None = None) -> None:
    """Run the Phase 0 placeholder pipeline and log the run metadata."""
    git_dirty = is_git_dirty()
    git_commit = get_git_commit()
    args = parse_args(argv)
    config: dict[str, Any] = load_config(args.config)

    seed = int(config.get("seed", 42))
    set_seed(seed)

    device = get_device(str(config.get("device", "auto")))
    default_samples = int(config.get("run", {}).get("default_placeholder_samples", 10))
    sample_count = args.max_samples if args.max_samples is not None else default_samples

    now = datetime.now(timezone.utc)
    run_id = f"phase0_{args.run_type}_{now.strftime('%Y%m%dT%H%M%SZ')}"

    paths_cfg = config.get("paths", {})
    experiments_dir = Path(paths_cfg.get("experiments_dir", "experiments"))
    results_csv = Path(paths_cfg.get("results_csv", "experiments/results.csv"))

    resolved_config: dict[str, Any] = {
        **config,
        "resolved": {
            "run_id": run_id,
            "run_type": args.run_type,
            "device": device,
            "seed": seed,
            "max_samples": sample_count,
            "config_path": args.config.as_posix(),
            "git_commit": git_commit,
            "git_dirty": git_dirty,
        },
    }
    saved_cfg_path = save_resolved_config(resolved_config, experiments_dir / run_id)
    print(f"Saved resolved config to {saved_cfg_path.as_posix()}")

    run_placeholder_step(sample_count=sample_count, device=device)

    log_experiment_result(
        results_csv=results_csv,
        row={
            "timestamp": now.isoformat(),
            "run_id": run_id,
            "phase": "phase0",
            "run_type": args.run_type,
            "git_commit": git_commit,
            "git_dirty": str(git_dirty).lower() if isinstance(git_dirty, bool) else git_dirty,
            "config_path": args.config.as_posix(),
            "device": device,
            "seed": seed,
            "max_samples": sample_count,
            "dataset": "placeholder_none",
            "model_name": "placeholder_none",
            "status": "placeholder_ok",
            "notes": "Phase 0 CPU/GPU skeleton placeholder run; no training or metrics.",
        },
    )
    print(f"Logged run {run_id} to {results_csv.as_posix()}")


if __name__ == "__main__":
    main()
