"""Evaluation runner for Phase 2 OCR & structured extraction."""

from __future__ import annotations

import argparse
import csv
import json
import math
import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import yaml
from rapidfuzz import fuzz

from src.ocr.base import OCRBox, OCREngine
from src.ocr.cache import extract_with_cache
from src.ocr.parser import clean_ocr_number, parse_ocr_boxes, parse_range_text
from src.utils import (
    get_device,
    get_git_commit,
    is_git_dirty,
    load_config,
    log_experiment_result,
    save_resolved_config,
    set_seed,
)


def _prf1(tp: int, fp: int, fn: int) -> dict[str, float]:
    prec = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    rec = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = (2.0 * prec * rec / (prec + rec)) if (prec + rec) > 0 else 0.0
    return {"precision": round(prec, 4), "recall": round(rec, 4), "f1": round(f1, 4)}


def _values_match(pred: float | None, exp: float, rel_tol: float = 0.0) -> bool:
    if pred is None:
        return False
    return math.isclose(pred, exp, rel_tol=0.0, abs_tol=1e-9)


def _ranges_match(pred_range: str, exp_range: str) -> bool:
    p = parse_range_text(pred_range)
    e = parse_range_text(exp_range)
    if p is None or e is None:
        return False
    return math.isclose(p[0], e[0], rel_tol=0.0, abs_tol=1e-9) and math.isclose(
        p[1], e[1], rel_tol=0.0, abs_tol=1e-9
    )


def _text_contains_range(ocr_texts: list[str], exp_range: str) -> bool:
    exp_pair = parse_range_text(exp_range)
    if exp_pair is None:
        return False
    joined = " ".join(ocr_texts)
    for txt in [*ocr_texts, joined]:
        parsed = parse_range_text(txt)
        if parsed is not None and _ranges_match(f"{parsed[0]} - {parsed[1]}", exp_range):
            return True
    return False


def _text_contains_number(ocr_texts: list[str], target: str) -> bool:
    try:
        exp_val = float(target)
    except ValueError:
        return False
    for txt in ocr_texts:
        for tok in re.findall(r"[0-9OoIl.,]+", txt):
            val = clean_ocr_number(tok)
            if val is not None and math.isclose(val, exp_val, rel_tol=0.02, abs_tol=0.05):
                return True
    return False


def classify_error_cause(
    field: str,
    expected: str,
    got: str,
    reason: str,
    ocr_texts: list[str],
    aliases_by_canonical: dict[str, list[str]] | None = None,
) -> str:
    """Classify an error row into ocr_miss, parser_miss, alias_miss, normalization_error, or other."""
    if reason == "false_positive_test_name":
        return "other"

    if field == "test_name" and reason == "ocr_or_alias_miss":
        aliases = (aliases_by_canonical or {}).get(expected, [expected])
        best_fuzzy = 0.0
        for txt in ocr_texts:
            low_txt = txt.lower()
            for alias in aliases:
                low_alias = alias.lower()
                if low_alias in low_txt or low_txt == low_alias:
                    return "parser_miss"
                best_fuzzy = max(best_fuzzy, float(fuzz.WRatio(low_txt, low_alias)))
        if best_fuzzy >= 65.0:
            return "alias_miss"
        return "ocr_miss"

    if field == "printed_reference_range":
        in_ocr = _text_contains_range(ocr_texts, expected)
        if not in_ocr:
            return "ocr_miss"
        if not got or got in ("<MISSING>", "None"):
            return "parser_miss"
        return "normalization_error"

    if field == "value":
        in_ocr = _text_contains_number(ocr_texts, expected)
        if not in_ocr:
            return "ocr_miss"
        if not got or got in ("<MISSING>", "None"):
            return "parser_miss"
        return "normalization_error"

    if field == "unit":
        low_ocr = [t.lower() for t in ocr_texts]
        if any(expected.lower() in t for t in low_ocr):
            if not got or got in ("<MISSING>", "None"):
                return "parser_miss"
            return "normalization_error"
        if got and got not in ("<MISSING>", "None"):
            return "normalization_error"
        return "ocr_miss"

    return "other"


def score_report(
    report_id: str,
    expected_tests: list[dict[str, Any]],
    predicted_tests: list[dict[str, Any]],
    rel_tol: float = 0.02,
    ocr_texts: list[str] | None = None,
    aliases_by_canonical: dict[str, list[str]] | None = None,
) -> tuple[dict[str, tuple[int, int, int]], list[dict[str, str]]]:
    """Compare predicted vs expected test rows for one report."""
    counts: dict[str, list[int]] = {
        "test_name": [0, 0, 0],
        "value": [0, 0, 0],
        "unit": [0, 0, 0],
        "printed_reference_range": [0, 0, 0],
        "tuple": [0, 0, 0],
    }
    errors: list[dict[str, str]] = []
    texts = ocr_texts or []

    pred_by_name = {p["test_name_canonical"]: p for p in predicted_tests}
    exp_by_name = {e["canonical_name"]: e for e in expected_tests}

    def _add_error(field: str, expected: str, got: str, reason: str) -> None:
        cause = classify_error_cause(
            field=field,
            expected=expected,
            got=got,
            reason=reason,
            ocr_texts=texts,
            aliases_by_canonical=aliases_by_canonical,
        )
        errors.append(
            {
                "report_id": report_id,
                "field": field,
                "expected": expected,
                "got": got,
                "reason": reason,
                "cause": cause,
            }
        )

    for name, exp in exp_by_name.items():
        pred = pred_by_name.get(name)
        if pred is None:
            for field in ("test_name", "value", "unit", "printed_reference_range", "tuple"):
                counts[field][2] += 1
            _add_error("test_name", name, "<MISSING>", "ocr_or_alias_miss")
            continue

        counts["test_name"][0] += 1
        val_ok = _values_match(pred.get("value"), float(exp["canonical_value"]), rel_tol=rel_tol)
        unit_ok = pred.get("unit_canonical") == exp["canonical_unit"]
        range_ok = _ranges_match(str(pred.get("printed_reference_range", "")), str(exp["printed_reference_range"]))

        if val_ok:
            counts["value"][0] += 1
        else:
            counts["value"][1] += 1
            counts["value"][2] += 1
            _add_error("value", str(exp["canonical_value"]), str(pred.get("value")), "value_mismatch")

        if unit_ok:
            counts["unit"][0] += 1
        else:
            counts["unit"][1] += 1
            counts["unit"][2] += 1
            _add_error("unit", str(exp["canonical_unit"]), str(pred.get("unit_canonical")), "unit_mismatch")

        if range_ok:
            counts["printed_reference_range"][0] += 1
        else:
            counts["printed_reference_range"][1] += 1
            counts["printed_reference_range"][2] += 1
            _add_error(
                "printed_reference_range",
                str(exp["printed_reference_range"]),
                str(pred.get("printed_reference_range")),
                "range_mismatch",
            )

        if val_ok and unit_ok and range_ok:
            counts["tuple"][0] += 1
        else:
            counts["tuple"][1] += 1
            counts["tuple"][2] += 1

    for name in pred_by_name:
        if name not in exp_by_name:
            for field in ("test_name", "tuple"):
                counts[field][1] += 1
            _add_error("test_name", "<NONE>", name, "false_positive_test_name")

    return {k: (v[0], v[1], v[2]) for k, v in counts.items()}, errors


def aggregate_metrics(
    per_report_counts: list[dict[str, tuple[int, int, int]]],
    seed: int = 42,
    n_resamples: int = 1000,
) -> dict[str, Any]:
    """Compute micro P/R/F1 and bootstrap 95% CIs over reports."""
    fields = ("test_name", "value", "unit", "printed_reference_range", "tuple")
    summary: dict[str, Any] = {}
    rng = np.random.default_rng(seed)

    for field in fields:
        tp = sum(c[field][0] for c in per_report_counts)
        fp = sum(c[field][1] for c in per_report_counts)
        fn = sum(c[field][2] for c in per_report_counts)
        stats = _prf1(tp, fp, fn)

        if per_report_counts:
            n = len(per_report_counts)
            boot_f1s: list[float] = []
            for _ in range(n_resamples):
                idxs = rng.integers(0, n, size=n)
                b_tp = sum(per_report_counts[i][field][0] for i in idxs)
                b_fp = sum(per_report_counts[i][field][1] for i in idxs)
                b_fn = sum(per_report_counts[i][field][2] for i in idxs)
                boot_f1s.append(_prf1(b_tp, b_fp, b_fn)["f1"])
            ci_low = round(float(np.percentile(boot_f1s, 2.5)), 4)
            ci_high = round(float(np.percentile(boot_f1s, 97.5)), 4)
        else:
            ci_low, ci_high = 0.0, 0.0

        summary[field] = {**stats, "f1_ci95": [ci_low, ci_high]}

    return summary


def validate_split_guard(split: str, is_final: bool) -> str:
    """Enforce split discipline: refuse 'test' split unless --final is set."""
    if split == "test" and not is_final:
        raise ValueError("Refusing to evaluate the held-out 'test' split without --final.")
    return "final" if is_final else "dev"


def _build_aliases_by_canonical(ranges_cfg: dict[str, Any]) -> dict[str, list[str]]:
    mapping: dict[str, list[str]] = {}
    for test_type_cfg in ranges_cfg.get("test_types", {}).values():
        for param in test_type_cfg.get("parameters", []):
            mapping[str(param["canonical_name"])] = [str(a) for a in param.get("aliases", [])]
    return mapping


def evaluate_split(
    engine: OCREngine,
    cfg: dict[str, Any],
    split: str = "dev",
    is_final: bool = False,
    max_samples: int | None = None,
    run_id_prefix: str | None = None,
    manifest_override: Path | None = None,
    notes_tag: str | None = None,
) -> dict[str, Any]:
    """Run OCR + parser evaluation on the requested split and log results."""
    run_type = validate_split_guard(split, is_final)
    git_dirty = is_git_dirty()
    git_commit = get_git_commit()

    seed = int(cfg.get("seed", 42))
    set_seed(seed)

    paths_cfg = cfg["paths"]
    manifest_path = manifest_override or Path(paths_cfg["manifest"])
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    with Path(paths_cfg["ranges_config"]).open("r", encoding="utf-8") as handle:
        ranges_cfg = yaml.safe_load(handle)
    aliases_by_canonical = _build_aliases_by_canonical(ranges_cfg)

    selected = [r for r in manifest["reports"] if r["split"] == split]
    if max_samples is not None:
        selected = selected[:max_samples]

    parser_cfg = cfg.get("parser", {})
    eval_cfg = cfg.get("evaluation", {})
    n_resamples = int(eval_cfg.get("bootstrap_resamples", 1000))
    rel_tol = float(eval_cfg.get("value_rel_tol", 0.02))
    cache_dir = Path(paths_cfg.get("cache_dir", "experiments/cache"))

    per_report_counts: list[dict[str, tuple[int, int, int]]] = []
    report_meta: list[dict[str, Any]] = []
    all_errors: list[dict[str, str]] = []
    timings: list[float] = []
    cache_hits = 0
    cache_misses = 0

    for item in selected:
        gt = json.loads(Path(item["json_path"]).read_text(encoding="utf-8"))
        boxes, ocr_sec, hit = extract_with_cache(
            engine=engine,
            image_path=Path(item["image_path"]),
            cache_dir=cache_dir,
            preprocessing={"mode": "none"},
        )
        timings.append(ocr_sec)
        if hit:
            cache_hits += 1
        else:
            cache_misses += 1

        preds = parse_ocr_boxes(
            boxes,
            ranges_cfg=ranges_cfg,
            fuzzy_threshold=float(parser_cfg.get("fuzzy_threshold", 80.0)),
            confidence_threshold=float(parser_cfg.get("confidence_threshold", 0.85)),
            y_tolerance_ratio=float(parser_cfg.get("row_y_tolerance_ratio", 0.6)),
        )
        counts, errs = score_report(
            item["report_id"],
            gt["tests"],
            preds,
            rel_tol=rel_tol,
            ocr_texts=[b[0] for b in boxes],
            aliases_by_canonical=aliases_by_canonical,
        )
        per_report_counts.append(counts)
        report_meta.append(item)
        all_errors.extend(errs)

    def _subset(predicate: Any) -> dict[str, Any]:
        sub = [c for c, m in zip(per_report_counts, report_meta) if predicate(m)]
        return aggregate_metrics(sub, seed=seed, n_resamples=n_resamples)

    cause_counts = dict(Counter(err["cause"] for err in all_errors))
    metrics = {
        "overall": aggregate_metrics(per_report_counts, seed=seed, n_resamples=n_resamples),
        "seen_layouts": _subset(lambda m: m["layout_id"] != "layout_e"),
        "unseen_layout_e": _subset(lambda m: m["layout_id"] == "layout_e"),
        "clean": _subset(lambda m: not m["is_distorted"]),
        "distorted": _subset(lambda m: bool(m["is_distorted"])),
        "mean_ocr_seconds_per_report": round(sum(timings) / len(timings), 4) if timings else 0.0,
        "num_reports": len(selected),
        "cache_hits": cache_hits,
        "cache_misses": cache_misses,
        "error_cause_counts": cause_counts,
    }

    now = datetime.now(timezone.utc)
    prefix = run_id_prefix or f"phase2_{run_type}"
    run_id = f"{prefix}_{now.strftime('%Y%m%dT%H%M%SZ')}"
    run_dir = Path(paths_cfg["experiments_dir"]) / run_id
    save_resolved_config({**cfg, "resolved": {"run_id": run_id, "split": split, "run_type": run_type}}, run_dir)

    (run_dir / "metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    errors_csv = run_dir / "errors.csv"
    with errors_csv.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["report_id", "field", "expected", "got", "reason", "cause"])
        writer.writeheader()
        writer.writerows(all_errors)

    overall_tuple_f1 = metrics["overall"]["tuple"]["f1"]
    notes_prefix = f"{notes_tag}; " if notes_tag else ""
    notes = (
        f"{notes_prefix}split={split}; n={len(selected)}; "
        f"cache=hit:{cache_hits},miss:{cache_misses}; "
        f"mean_ocr_sec={metrics['mean_ocr_seconds_per_report']}; "
        f"tuple_f1={overall_tuple_f1}"
    )
    log_experiment_result(
        Path(paths_cfg["results_csv"]),
        {
            "timestamp": now.isoformat(),
            "run_id": run_id,
            "phase": "phase2a",
            "run_type": run_type,
            "git_commit": git_commit,
            "git_dirty": str(git_dirty).lower() if isinstance(git_dirty, bool) else git_dirty,
            "config_path": "configs/ocr.yaml",
            "device": get_device("cpu"),
            "seed": seed,
            "max_samples": max_samples if max_samples is not None else len(selected),
            "dataset": "synthetic_v1",
            "model_name": f"{engine.name}=={engine.version}",
            "status": "ok",
            "notes": notes,
            "ocr_tuple_f1": overall_tuple_f1,
        },
    )
    return {"run_id": run_id, "metrics": metrics, "errors_csv": errors_csv.as_posix()}


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse CLI arguments for Phase 2 OCR evaluation."""
    parser = argparse.ArgumentParser(description="Evaluate OCR + parser on synthetic reports.")
    parser.add_argument("--config", type=Path, default=Path("configs/ocr.yaml"))
    parser.add_argument("--split", type=str, choices=["dev", "test"], default="dev")
    parser.add_argument("--final", action="store_true", help="Required to evaluate the held-out test split.")
    parser.add_argument("--max-samples", type=int, default=None)
    parser.add_argument("--run-id-prefix", type=str, default=None)
    parser.add_argument("--manifest", type=Path, default=None, help="Optional override manifest.json path.")
    parser.add_argument("--notes-tag", type=str, default=None, help="Optional tag prepended to results.csv notes.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    """CLI entry point."""
    args = parse_args(argv)
    validate_split_guard(args.split, args.final)
    cfg = load_config(args.config)

    from src.ocr.paddle_engine import PaddleOCREngine

    engine = PaddleOCREngine(
        lang=str(cfg.get("lang", "en")),
        enable_mkldnn=bool(cfg.get("enable_mkldnn", False)),
    )
    result = evaluate_split(
        engine=engine,
        cfg=cfg,
        split=args.split,
        is_final=args.final,
        max_samples=args.max_samples,
        run_id_prefix=args.run_id_prefix,
        manifest_override=args.manifest,
        notes_tag=args.notes_tag,
    )
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
