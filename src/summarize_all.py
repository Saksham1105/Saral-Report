"""Aggregate Phase 2, Phase 3, and Phase 4 metrics into docs/RESULTS_ALL.md."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any

from src.explain.checks import check_faithfulness
from src.ocr.cache import get_cache_path, load_cached_ocr
from src.ocr.parser import parse_ocr_boxes
from src.rules.engine import RulesEngine
from src.utils import load_config


def _load_results_csv(csv_path: Path) -> dict[str, dict[str, str]]:
    rows: dict[str, dict[str, str]] = {}
    with csv_path.open("r", encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            rows[row["run_id"]] = row
    return rows


def _load_metrics(experiments_dir: Path, run_id: str) -> dict[str, Any]:
    path = experiments_dir / run_id / "metrics.json"
    return json.loads(path.read_text(encoding="utf-8"))


def _fmt_ci(ci: list[float] | None) -> str:
    if not ci or len(ci) != 2:
        return "—"
    return f"[{ci[0]:.4f}, {ci[1]:.4f}]"


def _fmt_group_f1(group: dict[str, Any], has_members: bool) -> str:
    if not has_members:
        return "n/a"
    return f"{group['tuple']['f1']:.4f}"


def _load_ruled_items_by_split(explain_cfg: dict[str, Any]) -> dict[str, dict[str, list[dict[str, Any]]]]:
    paths = explain_cfg["paths"]
    rules_cfg = load_config(Path(paths["rules_config"]))
    ocr_cfg = load_config(Path(paths["ocr_config"]))
    ranges_cfg = load_config(Path(rules_cfg["paths"]["synthetic_ranges"]))
    conv_cfg = load_config(Path(rules_cfg["paths"]["unit_conversions"]))
    rules_engine = RulesEngine(ranges_cfg, rules_cfg, is_fixture=True, conversions_cfg=conv_cfg)
    ocr_cache_dir = Path(rules_cfg["paths"].get("cache_dir", "experiments/cache"))
    parser_cfg = ocr_cfg.get("parser", {})

    def _for_manifest(manifest_path: str, split_name: str) -> dict[str, list[dict[str, Any]]]:
        manifest = json.loads(Path(manifest_path).read_text(encoding="utf-8"))
        out: dict[str, list[dict[str, Any]]] = {}
        for item in manifest["reports"]:
            if item["split"] != split_name:
                continue
            cpath = get_cache_path(ocr_cache_dir, "paddleocr", "3.7.0", item["image_sha256"])
            cached = load_cached_ocr(cpath)
            if cached is None:
                continue
            boxes, _ = cached
            parsed = parse_ocr_boxes(
                boxes,
                ranges_cfg=ranges_cfg,
                fuzzy_threshold=float(parser_cfg.get("fuzzy_threshold", 80.0)),
                confidence_threshold=float(parser_cfg.get("confidence_threshold", 0.85)),
                y_tolerance_ratio=float(parser_cfg.get("row_y_tolerance_ratio", 0.6)),
            )
            out[item["report_id"]] = [
                {
                    **rules_engine.evaluate_test(p),
                    "printed_name": p.get("printed_name", ""),
                    "printed_reference_range": p.get("printed_reference_range", ""),
                }
                for p in parsed
            ]
        return out

    return {
        "dev": _for_manifest(paths["manifest"], "dev"),
        "validation": _for_manifest(paths.get("val_manifest", "data/processed/synthetic_val/manifest.json"), "dev"),
    }


def build_results_markdown(experiments_dir: Path = Path("experiments")) -> str:
    """Build docs/RESULTS_ALL.md purely from experiments/results.csv and metrics.json."""
    csv_rows = _load_results_csv(experiments_dir / "results.csv")
    explain_cfg = load_config(Path("configs/explain.yaml"))
    ruled_by_split = _load_ruled_items_by_split(explain_cfg)

    lines: list[str] = [
        "# Aggregated Experimental Results (`docs/RESULTS_ALL.md`)",
        "",
        "Generated automatically by `src/summarize_all.py` from `experiments/results.csv`, `experiments/*/metrics.json`, and cached Phase 4 outputs. Every row cites its `run_id` and `git_commit`.",
        "",
        "---",
        "",
        "## 1. Phase 2: OCR & Structured Extraction (Frozen Parser)",
        "",
        "| Split | Run ID | Git Commit | N | Tuple F1 | Tuple F1 95% CI | Seen Layouts F1 | Unseen `layout_e` F1 | Note |",
        "| --- | --- | --- | ---: | ---: | --- | ---: | ---: | --- |",
    ]

    p2_runs = [
        ("dev (strict)", "phase2b_strict_dev_20261129T083656Z", False, "development set (parser tuned on this set; not a result)"),
        ("validation (strict)", "phase2b_strict_val_20261129T083713Z", False, "seen layouts only"),
        ("test (final)", "phase2_final_20261129T091747Z", True, "held-out final evaluation"),
    ]
    for label, rid, has_unseen, note in p2_runs:
        if rid not in csv_rows:
            continue
        m = _load_metrics(experiments_dir, rid)
        commit = csv_rows[rid]["git_commit"]
        tup = m["overall"]["tuple"]
        seen_f1 = m["seen_layouts"]["tuple"]["f1"]
        unseen_str = _fmt_group_f1(m["unseen_layout_e"], has_unseen)
        lines.append(
            f"| {label} | `{rid}` | `{commit}` | {m['num_reports']} | {tup['f1']:.4f} | {_fmt_ci(tup.get('f1_ci95'))} | {seen_f1:.4f} | {unseen_str} | {note} |"
        )

    lines.extend(
        [
            "",
            "---",
            "",
            "## 2. Phase 3: Clinical Rules Engine",
            "",
            "| Mode & Split | Run ID | Git Commit | N | Coverage | Wrong-Answer Rate | False Reassurance | Silent Misses | Critical Items | Note |",
            "| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |",
        ]
    )

    p3_runs = [
        ("rules-only (dev)", "phase3_rulesonly_20261129T132338Z", "development set (parser tuned on this set; not a result)"),
        ("rules-only (val)", "phase3_rulesonly_val_20261129T132343Z", "validation set"),
        ("end-to-end (dev)", "phase3_endtoend_20261129T132346Z", "development set (parser tuned on this set; not a result)"),
        ("end-to-end (val)", "phase3_endtoend_val_20261129T132350Z", "validation set"),
    ]
    for label, rid, note in p3_runs:
        if rid not in csv_rows:
            continue
        m = _load_metrics(experiments_dir, rid)
        commit = csv_rows[rid]["git_commit"]
        lines.append(
            f"| {label} | `{rid}` | `{commit}` | {m['num_reports']} | {m['coverage']:.4f} | {m['wrong_answer_rate']:.4f} | {m['false_reassurance_count']} | {m['silent_misses']} | {m['total_critical']} | {note} |"
        )

    lines.extend(
        [
            "",
            "---",
            "",
            "## 3. Phase 4: Hindi Explanation Generation (`dev` & `validation` Only)",
            "",
            "| Mode, Model & Split | Run ID | Git Commit | Reports Covered | Faithfulness Pass (Raw) | Faithfulness Pass (Updated) | Unverifiable | Unsafe Content | Fallback Rate | Note |",
            "| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |",
        ]
    )

    p4_runs = [
        ("Mode B offline (`none (templates only)`, dev)", "phase4_dev_20261130T101639Z", "mode_b", "dev", True, "development set (parser tuned on this set; not a result)"),
        ("Mode B offline (`none (templates only)`, val)", "phase4_validation_20261130T101643Z", "mode_b", "validation", True, "validation set"),
        ("Mode A (`gemini-3.5-flash-lite`, dev)", "phase4_dev_20261130T101729Z", "mode_a", "dev", False, "development set (parser tuned on this set; not a result)"),
        ("Mode A (`gemini-3.5-flash-lite`, val)", "phase4_validation_20261130T101932Z", "mode_a", "validation", False, "validation set"),
        ("Mode B (`gemini-3.5-flash-lite`, dev)", "phase4_dev_20261130T102136Z", "mode_b", "dev", False, "development set (parser tuned on this set; not a result)"),
        ("Mode B (`gemini-3.5-flash-lite`, val)", "phase4_validation_20261130T102213Z", "mode_b", "validation", False, "validation set"),
    ]
    for label, rid, mkey, sp, is_offline, note in p4_runs:
        if rid not in csv_rows:
            continue
        m = _load_metrics(experiments_dir, rid)
        commit = csv_rows[rid]["git_commit"]
        ms = m[mkey]
        outs = json.loads((experiments_dir / rid / f"outputs_{mkey}.json").read_text(encoding="utf-8"))
        upd_pass = sum(
            1
            for o in outs
            if check_faithfulness(o["raw_text"], ruled_by_split[sp][o["report_id"]], explain_cfg)["status"] == "pass"
        )
        fb_str = "n/a (no LLM)" if is_offline else f"{ms['fallback_rate']:.4f}"
        lines.append(
            f"| {label} | `{rid}` | `{commit}` | {m['num_reports']} | {ms['faithfulness_pass']} | {upd_pass} | {ms['faithfulness_unverifiable']} | {ms['unsafe_count']} | {fb_str} | {note} |"
        )

    lines.extend(
        [
            "",
            "---",
            "",
            "## 4. Notes & Limitations",
            "",
            "- **Checker update transparency:** `check_faithfulness` was updated after observing the initial Mode A results (where markdown list markers `1.`–`4.` caused `27/30` dev and `29/30` validation false failures). No LLM outputs were regenerated; both raw and updated counts are reported above.",
            "- **Mode B faithfulness holds by construction:** Numeric values, units, ranges, and statuses in Mode B are inserted deterministically by Python code, so Mode B's `30/30` faithfulness is a property of the template architecture rather than evidence of LLM quality.",
            "- **Unsafe-content detector unvalidated:** `unsafe_count=0` is not safety evidence until the lexicon detector (`configs/explain.yaml`) is validated against human-labelled outputs (`docs/CHECKER_AUDIT.csv`).",
            "- **Single LLM & prompt version:** Phase 4 LLM runs used one model (`gemini-3.5-flash-lite`, free tier) and one Mode A prompt (`prompts/baseline_hi_v1.txt`).",
            "- **No human evaluation or user study yet:** Native Hindi speaker and clinician reviews of `docs/hindi_review.csv` and `docs/CHECKER_AUDIT.csv`, plus readability/user studies, remain pending.",
            "- **Synthetic data only:** All evaluations use synthetic lab reports (`data/processed/synthetic/`, `data/processed/synthetic_val/`); no real patient reports have been evaluated (`data/DATASETS.md`, `AGENTS.md`).",
            "- **Small critical-item sample size:** Each split contains only `6` critical items (`phase3_rulesonly_*` `total_critical=6`), too few for strong statistical claims; a larger set and clinician-labelled case set are planned before Phase 5 (`docs/PHASE4_PLAN.md`).",
            "- **Frozen-parser unit limitation:** The frozen Phase 2 parser (`parser-frozen-phase2`, `a1711c1`) normalizes `10^3/uL` / `10^6/uL` values while `printed_reference_range` can remain in `cells/cumm` (`4000 - 11000`), triggering `range_inconsistent` abstentions in Phase 3 (`docs/RESULTS_PHASE2.md`, `src/rules/engine.py`).",
            "- **Reference table development-only:** `data/reference/clinical_ranges.yaml` is marked development-only (`docs/REFERENCE_SOURCES.md`), with `terms_status` and clinician review pending before Phase 5.",
            "- **Unseen layout failure:** On the held-out `test` split (`phase2_final_20261129T091747Z`), unseen `layout_e` scored `0.0000` tuple F1 (`seen_layouts` `0.9905`; `docs/RESULTS_PHASE2.md`, `docs/PHASE2_LOG.md`).",
            "",
        ]
    )
    return "\n".join(lines)


def main() -> None:
    """Generate docs/RESULTS_ALL.md."""
    parser = argparse.ArgumentParser(description="Aggregate Phase 2-4 results into docs/RESULTS_ALL.md.")
    parser.add_argument("--experiments-dir", type=Path, default=Path("experiments"))
    parser.add_argument("--output", type=Path, default=Path("docs/RESULTS_ALL.md"))
    args = parser.parse_args()

    md = build_results_markdown(args.experiments_dir)
    args.output.write_text(md, encoding="utf-8")
    print(f"Wrote {args.output} ({len(md.splitlines())} lines)")


if __name__ == "__main__":
    main()
