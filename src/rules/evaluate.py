"""Evaluation runner for Phase 3 clinical rules engine (dev and validation only)."""

from __future__ import annotations

import argparse
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.ocr.cache import get_cache_path, load_cached_ocr
from src.ocr.parser import parse_ocr_boxes
from src.rules.engine import RulesEngine
from src.utils import (
    get_device,
    get_git_commit,
    is_git_dirty,
    load_config,
    log_experiment_result,
    save_resolved_config,
    set_seed,
)


def validate_split_guard(split: str, is_final: bool) -> str:
    """Refuse evaluating the held-out 'test' split unless --final is set."""
    if split == "test" and not is_final:
        raise ValueError("Refusing to evaluate the held-out 'test' split without --final.")
    return "final" if is_final else "dev"


def _collapse_status(status: str) -> str:
    if status in ("critical_low", "critical_high"):
        return "critical"
    return status


def evaluate_rules(
    rules_cfg: dict[str, Any],
    ocr_cfg: dict[str, Any],
    manifest_path: Path,
    split: str = "dev",
    mode: str = "end-to-end",
    is_final: bool = False,
    use_fixture_table: bool = True,
    notes_tag: str = "",
) -> dict[str, Any]:
    """Run rules-only or cached end-to-end evaluation and log metrics."""
    run_type = validate_split_guard(split, is_final)
    git_dirty = is_git_dirty()
    git_commit = get_git_commit()

    seed = int(rules_cfg.get("seed", 42))
    set_seed(seed)

    paths_cfg = rules_cfg["paths"]
    ref_path = Path(paths_cfg["synthetic_ranges"] if use_fixture_table else paths_cfg["clinical_ranges"])
    ref_cfg = load_config(ref_path)
    ranges_cfg = load_config(Path(paths_cfg["synthetic_ranges"]))
    conv_cfg = load_config(Path(paths_cfg["unit_conversions"])) if "unit_conversions" in paths_cfg else None

    engine = RulesEngine(
        reference_cfg=ref_cfg,
        rules_cfg=rules_cfg,
        is_fixture=use_fixture_table,
        conversions_cfg=conv_cfg,
    )
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    selected = [r for r in manifest["reports"] if r["split"] == split]

    cache_dir = Path(paths_cfg.get("cache_dir", "experiments/cache"))
    parser_cfg = ocr_cfg.get("parser", {})

    total_gt = 0
    correct_status = 0
    answered_count = 0
    correct_answered = 0
    false_reassurance_count = 0
    total_critical = 0
    critical_recalled = 0
    silent_misses = 0
    nv_reasons: Counter[str] = Counter()
    silent_miss_cases: list[dict[str, Any]] = []
    extraction_failure_cases: list[dict[str, Any]] = []
    mismatches: list[dict[str, Any]] = []

    for item in selected:
        gt = json.loads(Path(item["json_path"]).read_text(encoding="utf-8"))
        report_id = item["report_id"]

        if mode == "rules-only":
            preds_by_name = {
                t["canonical_name"]: {
                    "test_name_canonical": t["canonical_name"],
                    "value": t["canonical_value"],
                    "unit_canonical": t["canonical_unit"],
                    "printed_unit": t["printed_unit"],
                    "printed_reference_range": t["printed_reference_range"],
                    "needs_verification": False,
                    "confidence": 1.0,
                    "field_confidences": {"test_name": 1.0, "value": 1.0, "unit": 1.0, "printed_reference_range": 1.0},
                }
                for t in gt["tests"]
            }
        else:
            cpath = get_cache_path(cache_dir, "paddleocr", "3.7.0", item["image_sha256"])
            cached = load_cached_ocr(cpath)
            if cached is None:
                raise FileNotFoundError(f"Missing OCR cache for {report_id}: {cpath}")
            boxes, _sec = cached
            parsed = parse_ocr_boxes(
                boxes,
                ranges_cfg=ranges_cfg,
                fuzzy_threshold=float(parser_cfg.get("fuzzy_threshold", 80.0)),
                confidence_threshold=float(parser_cfg.get("confidence_threshold", 0.85)),
                y_tolerance_ratio=float(parser_cfg.get("row_y_tolerance_ratio", 0.6)),
            )
            preds_by_name = {p["test_name_canonical"]: p for p in parsed}

        for gt_row in gt["tests"]:
            total_gt += 1
            cname = gt_row["canonical_name"]
            expected_flag = gt_row["flag"]
            pred_item = preds_by_name.get(cname)

            if pred_item is None:
                eval_in = {
                    "test_name_canonical": "",
                    "value": None,
                    "unit_canonical": "",
                    "printed_reference_range": "",
                    "needs_verification": True,
                    "confidence": 0.0,
                }
                out = engine.evaluate_test(eval_in)
                extraction_failure_cases.append(
                    {
                        "report_id": report_id,
                        "expected_test": cname,
                        "expected_flag": expected_flag,
                        "failure": "missing_from_parser",
                        "engine_status": out["status"],
                        "reason_code": out["reason_code"],
                        "possible_critical": out["possible_critical"],
                    }
                )
            else:
                out = engine.evaluate_test(pred_item)
                if pred_item.get("value") is None or pred_item.get("needs_verification"):
                    extraction_failure_cases.append(
                        {
                            "report_id": report_id,
                            "expected_test": cname,
                            "expected_flag": expected_flag,
                            "failure": "null_value_or_low_conf",
                            "engine_status": out["status"],
                            "reason_code": out["reason_code"],
                            "possible_critical": out["possible_critical"],
                        }
                    )

            got_status = out["status"]
            collapsed = _collapse_status(got_status)

            if got_status == "needs_verification":
                nv_reasons[out["reason_code"]] += 1
            else:
                answered_count += 1
                if collapsed == expected_flag:
                    correct_answered += 1

            if collapsed == expected_flag:
                correct_status += 1
            else:
                cause = "abstention" if got_status == "needs_verification" else (
                    "boundary_semantics_diff" if out["reason_code"].startswith("below_cited_critical") or out["reason_code"].startswith("above_cited_critical") else "engine_or_ocr_mismatch"
                )
                mismatches.append(
                    {
                        "report_id": report_id,
                        "test": cname,
                        "truth": expected_flag,
                        "engine_status": got_status,
                        "reason_code": out["reason_code"],
                        "cause": cause,
                    }
                )

            if got_status == "normal" and expected_flag in ("high", "low", "critical"):
                false_reassurance_count += 1

            if expected_flag == "critical":
                total_critical += 1
                if collapsed == "critical":
                    critical_recalled += 1
                elif got_status != "needs_verification":
                    silent_misses += 1
                    silent_miss_cases.append(
                        {
                            "report_id": report_id,
                            "test_name": cname,
                            "expected_flag": expected_flag,
                            "got_status": got_status,
                            "reason_code": out["reason_code"],
                        }
                    )

    wrong_answered = answered_count - correct_answered
    status_accuracy = round(correct_status / total_gt, 4) if total_gt else 0.0
    coverage = round(answered_count / total_gt, 4) if total_gt else 0.0
    accuracy_on_answered = round(correct_answered / answered_count, 4) if answered_count else 0.0
    wrong_answer_rate = round(wrong_answered / total_gt, 4) if total_gt else 0.0
    critical_recall = round(critical_recalled / total_critical, 4) if total_critical else 0.0
    silent_miss_rate = round(silent_misses / total_critical, 4) if total_critical else 0.0

    metrics = {
        "mode": mode,
        "table": "synthetic_fixture" if use_fixture_table else "clinical_ranges",
        "num_reports": len(selected),
        "total_tests": total_gt,
        "answered_count": answered_count,
        "needs_verification_count": total_gt - answered_count,
        "status_accuracy": status_accuracy,
        "coverage": coverage,
        "accuracy_on_answered": accuracy_on_answered,
        "wrong_answer_rate": wrong_answer_rate,
        "false_reassurance_count": false_reassurance_count,
        "total_critical": total_critical,
        "critical_recall": critical_recall,
        "silent_misses": silent_misses,
        "silent_miss_rate": silent_miss_rate,
        "silent_miss_cases": silent_miss_cases,
        "needs_verification_by_reason": dict(nv_reasons),
        "extraction_failure_cases": extraction_failure_cases,
        "mismatches": mismatches,
    }

    now = datetime.now(timezone.utc)
    tag = f"{notes_tag}_" if notes_tag else ""
    run_id = f"phase3_{mode.replace('-', '')}_{tag}{now.strftime('%Y%m%dT%H%M%SZ')}"
    run_dir = Path(paths_cfg["experiments_dir"]) / run_id
    save_resolved_config(
        {
            **rules_cfg,
            "resolved": {
                "run_id": run_id,
                "mode": mode,
                "split": split,
                "run_type": run_type,
                "use_fixture_table": use_fixture_table,
            },
        },
        run_dir,
    )
    (run_dir / "metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")

    note_prefix = "implementation correctness against fixtures; " if mode == "rules-only" else ""
    if notes_tag:
        note_prefix = f"{notes_tag}; " + note_prefix
    notes = (
        f"{note_prefix}mode={mode}; split={split}; n={len(selected)}; "
        f"acc={status_accuracy}; cov={coverage}; acc_ans={accuracy_on_answered}; "
        f"wrong={wrong_answer_rate}; false_reassure={false_reassurance_count}; crit_rec={critical_recall}"
    )
    log_experiment_result(
        Path(paths_cfg["results_csv"]),
        {
            "timestamp": now.isoformat(),
            "run_id": run_id,
            "phase": "phase3",
            "run_type": run_type,
            "git_commit": git_commit,
            "git_dirty": str(git_dirty).lower() if isinstance(git_dirty, bool) else git_dirty,
            "config_path": "configs/rules.yaml",
            "device": get_device("cpu"),
            "seed": seed,
            "max_samples": len(selected),
            "dataset": f"{'synthetic_fixture' if use_fixture_table else 'clinical'}_{notes_tag or split}",
            "model_name": "rules_engine_v1",
            "status": "ok",
            "notes": notes,
            "status_accuracy": status_accuracy,
            "coverage": coverage,
            "silent_miss_rate": silent_miss_rate,
            "wrong_answer_rate": wrong_answer_rate,
        },
    )
    return {"run_id": run_id, "metrics": metrics}


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse CLI arguments for Phase 3 rules evaluation."""
    parser = argparse.ArgumentParser(description="Evaluate Phase 3 rules engine.")
    parser.add_argument("--config", type=Path, default=Path("configs/rules.yaml"))
    parser.add_argument("--manifest", type=Path, default=None)
    parser.add_argument("--split", type=str, choices=["dev", "test"], default="dev")
    parser.add_argument("--mode", type=str, choices=["rules-only", "end-to-end"], default="end-to-end")
    parser.add_argument("--notes-tag", type=str, default="")
    parser.add_argument("--final", action="store_true", help="Required to evaluate the held-out test split.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    """CLI entry point."""
    args = parse_args(argv)
    validate_split_guard(args.split, args.final)
    rules_cfg = load_config(args.config)
    ocr_cfg = load_config(Path(rules_cfg["paths"]["ocr_config"]))
    manifest_path = args.manifest or Path(rules_cfg["paths"]["synthetic_manifest"])

    res = evaluate_rules(
        rules_cfg=rules_cfg,
        ocr_cfg=ocr_cfg,
        manifest_path=manifest_path,
        split=args.split,
        mode=args.mode,
        is_final=args.final,
        use_fixture_table=True,
        notes_tag=args.notes_tag,
    )
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
