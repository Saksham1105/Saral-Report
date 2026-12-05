"""Phase 4 runner for Mode A and Mode B Hindi explanation generation."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.explain.checks import check_card_schema, check_faithfulness, check_unsafe_content
from src.explain.generator import (
    generate_mode_a,
    generate_mode_b,
    mode_a_input_payload,
    mode_b_input_payload,
)
from src.explain.llm_client import CachedLLMClient, GeminiClient, LLMClient
from src.ocr.cache import get_cache_path, load_cached_ocr
from src.ocr.parser import parse_ocr_boxes
from src.rules.engine import RulesEngine
from src.rules.evaluate import validate_split_guard
from src.utils import (
    get_device,
    get_git_commit,
    is_git_dirty,
    load_config,
    log_experiment_result,
    save_resolved_config,
    set_seed,
)


def run_explanations(
    explain_cfg: dict[str, Any],
    client: LLMClient | None,
    mode: str = "both",
    split: str = "dev",
    is_final: bool = False,
    max_samples: int | None = None,
    no_llm: bool = False,
    config_path: Path = Path("configs/explain.yaml"),
    log_to_csv: bool = True,
) -> dict[str, Any]:
    """Run Phase 2 cached OCR -> Phase 3 rules -> Phase 4 Mode A/B + checks."""
    run_type = validate_split_guard(split, is_final)
    set_seed(int(explain_cfg.get("seed", 42)))

    if no_llm and mode == "mode_a":
        raise ValueError("Mode A requires an LLM; --no-llm only supports mode_b.")
    effective_mode = "mode_b" if (no_llm and mode == "both") else mode
    model_name = "none (templates only)" if no_llm else (client.model_id if client is not None else "unknown")

    paths = explain_cfg["paths"]
    rules_cfg = load_config(Path(paths["rules_config"]))
    ocr_cfg = load_config(Path(paths["ocr_config"]))
    ranges_cfg = load_config(Path(rules_cfg["paths"]["synthetic_ranges"]))
    conv_cfg = load_config(Path(rules_cfg["paths"]["unit_conversions"]))
    glossary_cfg = load_config(Path(paths["glossary"]))
    templates_cfg = load_config(Path(paths["templates"]))

    prompt_a = Path(paths["prompt_mode_a"]).read_text(encoding="utf-8")
    prompt_b = Path(paths["prompt_mode_b"]).read_text(encoding="utf-8")

    rules_engine = RulesEngine(ranges_cfg, rules_cfg, is_fixture=True, conversions_cfg=conv_cfg)
    cached_client = None if no_llm or client is None else CachedLLMClient(client, Path(paths["cache_dir"]))

    if split == "validation":
        manifest_path = Path(paths.get("val_manifest", "data/processed/synthetic_val/manifest.json"))
        manifest_split = "dev"
        dataset_name = "synthetic_val"
    else:
        manifest_path = Path(paths["manifest"])
        manifest_split = split
        dataset_name = f"synthetic_{split}"

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    selected = [r for r in manifest["reports"] if r["split"] == manifest_split]
    if max_samples is not None:
        selected = selected[:max_samples]

    ocr_cache_dir = Path(rules_cfg["paths"].get("cache_dir", "experiments/cache"))
    parser_cfg = ocr_cfg.get("parser", {})

    outputs: dict[str, list[dict[str, Any]]] = {"mode_a": [], "mode_b": []}
    modes_to_run = ["mode_a", "mode_b"] if effective_mode == "both" else [effective_mode]

    prepared: list[tuple[str, list[dict[str, Any]]]] = []
    for item in selected:
        cpath = get_cache_path(ocr_cache_dir, "paddleocr", "3.7.0", item["image_sha256"])
        cached_ocr = load_cached_ocr(cpath)
        if cached_ocr is None:
            raise FileNotFoundError(f"Missing OCR cache for {item['report_id']}: {cpath}")
        boxes, _sec = cached_ocr
        parsed = parse_ocr_boxes(
            boxes,
            ranges_cfg=ranges_cfg,
            fuzzy_threshold=float(parser_cfg.get("fuzzy_threshold", 80.0)),
            confidence_threshold=float(parser_cfg.get("confidence_threshold", 0.85)),
            y_tolerance_ratio=float(parser_cfg.get("row_y_tolerance_ratio", 0.6)),
        )
        ruled_items = []
        for p in parsed:
            r_out = rules_engine.evaluate_test(p)
            ruled_items.append(
                {
                    **r_out,
                    "printed_name": p.get("printed_name", ""),
                    "printed_reference_range": p.get("printed_reference_range", ""),
                }
            )
        prepared.append((item["report_id"], ruled_items))

    now = datetime.now(timezone.utc)
    base_run_id = f"phase4_{split}_{now.strftime('%Y%m%dT%H%M%SZ')}"
    run_id = base_run_id
    run_dir = Path(paths["experiments_dir"]) / run_id
    suffix = 1
    while run_dir.exists():
        run_id = f"{base_run_id}_{suffix}"
        run_dir = Path(paths["experiments_dir"]) / run_id
        suffix += 1
    run_dir.mkdir(parents=True, exist_ok=True)
    save_resolved_config(explain_cfg, run_dir)

    glossary_tests = glossary_cfg.get("tests", {})

    def _count_remaining_calls(start_idx: int) -> int:
        if no_llm or cached_client is None:
            return 0
        uncached_paths: set[Path] = set()
        for _rid, r_items in prepared[start_idx:]:
            if "mode_a" in modes_to_run:
                cpath_a = cached_client.get_cache_path(prompt_a, mode_a_input_payload(r_items, glossary_cfg=glossary_cfg))
                if not cpath_a.exists():
                    uncached_paths.add(cpath_a)
            if "mode_b" in modes_to_run:
                for it in r_items:
                    cname = str(it.get("test_name_canonical") or "")
                    gtext = str(glossary_tests.get(cname, ""))
                    if cname and gtext:
                        cpath_b = cached_client.get_cache_path(prompt_b, mode_b_input_payload(cname, gtext))
                        if not cpath_b.exists():
                            uncached_paths.add(cpath_b)
        return len(uncached_paths)

    def _write_progress_and_partials(reports_done: int, status: str, error_msg: str | None = None) -> None:
        call_log_cur = cached_client.call_log if cached_client is not None else []
        calls_made = sum(1 for c in call_log_cur if not c["cache_hit"])
        calls_cached = sum(1 for c in call_log_cur if c["cache_hit"])
        progress = {
            "run_id": run_id,
            "status": status,
            "reports_done": reports_done,
            "reports_total": len(prepared),
            "calls_made": calls_made,
            "calls_cached": calls_cached,
            "calls_remaining": _count_remaining_calls(reports_done),
            "error": error_msg,
        }
        (run_dir / "progress.json").write_text(json.dumps(progress, indent=2), encoding="utf-8")
        for m in modes_to_run:
            (run_dir / f"outputs_{m}.json").write_text(
                json.dumps(outputs[m], indent=2, ensure_ascii=False), encoding="utf-8"
            )

    reports_done = 0
    _write_progress_and_partials(reports_done, status="in_progress")
    try:
        for report_id, ruled_items in prepared:
            if "mode_a" in modes_to_run:
                assert cached_client is not None
                res_a = generate_mode_a(
                    report_id,
                    ruled_items,
                    cached_client,
                    prompt_a,
                    templates_cfg,
                    explain_cfg,
                    glossary_cfg=glossary_cfg,
                )
                res_a["faithfulness"] = check_faithfulness(res_a["raw_text"], ruled_items, explain_cfg)
                res_a["unsafe"] = check_unsafe_content(res_a["raw_text"], explain_cfg)
                outputs["mode_a"].append(res_a)

            if "mode_b" in modes_to_run:
                res_b = generate_mode_b(
                    report_id,
                    ruled_items,
                    cached_client,
                    prompt_b,
                    glossary_cfg,
                    templates_cfg,
                    explain_cfg,
                    no_llm=no_llm,
                )
                res_b["faithfulness"] = check_faithfulness(res_b["raw_text"], ruled_items, explain_cfg)
                res_b["unsafe"] = check_unsafe_content(res_b["raw_text"], explain_cfg)
                res_b["card_schema"] = check_card_schema(res_b)
                outputs["mode_b"].append(res_b)

            reports_done += 1
            _write_progress_and_partials(reports_done, status="in_progress")
    except Exception as exc:
        _write_progress_and_partials(reports_done, status="aborted", error_msg=str(exc))
        raise

    call_log = cached_client.call_log if cached_client is not None else []
    api_calls = [c for c in call_log if not c["cache_hit"]]
    prompt_tokens = sum((c.get("token_usage") or {}).get("prompt_token_count") or 0 for c in api_calls)
    candidates_tokens = sum((c.get("token_usage") or {}).get("candidates_token_count") or 0 for c in api_calls)
    total_tokens = sum((c.get("token_usage") or {}).get("total_token_count") or 0 for c in api_calls)

    summary: dict[str, Any] = {
        "model_id": model_name,
        "split": split,
        "dataset": dataset_name,
        "no_llm": no_llm,
        "num_reports": len(selected),
        "review_status": str(templates_cfg.get("status", "draft_unreviewed")),
        "api_calls": len(api_calls),
        "total_attempts": sum(c.get("attempts", 0) for c in api_calls),
        "total_retries": sum(c.get("retries", 0) for c in api_calls),
        "token_usage": {
            "prompt_token_count": prompt_tokens,
            "candidates_token_count": candidates_tokens,
            "total_token_count": total_tokens,
        },
        "calls": call_log,
    }
    for m in modes_to_run:
        outs = outputs[m]
        total_cards = sum(len(o["cards"]) for o in outs)
        total_fb = sum(o["fallback_count"] for o in outs)
        mode_summary: dict[str, Any] = {
            "faithfulness_pass": sum(1 for o in outs if o["faithfulness"]["status"] == "pass"),
            "faithfulness_fail": sum(1 for o in outs if o["faithfulness"]["status"] == "fail"),
            "faithfulness_unverifiable": sum(1 for o in outs if o["faithfulness"]["status"] == "unverifiable"),
            "unsafe_count": sum(1 for o in outs if o["unsafe"]["is_unsafe"]),
            "cache_hits": sum(o["cache_hits"] for o in outs),
            "cache_misses": sum(o["cache_misses"] for o in outs),
            "fallback_rate": round(total_fb / total_cards, 4) if total_cards else 0.0,
        }
        if m == "mode_b":
            mode_summary["card_schema_pass"] = sum(1 for o in outs if o.get("card_schema", {}).get("status") == "pass")
            mode_summary["card_schema_fail"] = sum(1 for o in outs if o.get("card_schema", {}).get("status") != "pass")
        summary[m] = mode_summary

    _write_progress_and_partials(reports_done, status="completed")
    save_resolved_config({**explain_cfg, "resolved": summary}, run_dir)
    (run_dir / "metrics.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    if log_to_csv:
        primary_mode = modes_to_run[-1]
        pm = summary[primary_mode]
        n_rep = len(selected) or 1
        critical_cards = [
            c for o in outputs[primary_mode] for c in o.get("cards", []) if c.get("status") in ("critical_low", "critical_high")
        ]
        crit_missed = sum(1 for c in critical_cards if not str(c.get("urgent_notice_hi") or "").strip())
        crit_miss_rate = round(crit_missed / len(critical_cards), 4) if critical_cards else 0.0
        log_experiment_result(
            Path("experiments/results.csv"),
            {
                "timestamp": now.isoformat(),
                "run_id": run_id,
                "phase": "phase4",
                "run_type": run_type,
                "git_commit": get_git_commit(),
                "git_dirty": str(is_git_dirty()).lower(),
                "config_path": str(config_path).replace("\\", "/"),
                "device": get_device("cpu"),
                "seed": int(explain_cfg.get("seed", 42)),
                "max_samples": max_samples if max_samples is not None else len(selected),
                "dataset": dataset_name,
                "model_name": model_name,
                "status": "ok",
                "notes": (
                    f"mode={','.join(modes_to_run)}; split={split}; n={len(selected)}; "
                    f"faith_pass={pm['faithfulness_pass']}; faith_fail={pm['faithfulness_fail']}; "
                    f"unv={pm['faithfulness_unverifiable']}; unsafe={pm['unsafe_count']}"
                ),
                "hallucination_rate": round(pm["faithfulness_fail"] / n_rep, 4),
                "unsafe_advice_rate": round(pm["unsafe_count"] / n_rep, 4),
                "critical_value_miss_rate": crit_miss_rate,
            },
        )

    return {"run_id": run_id, "summary": summary, "outputs": outputs}


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse CLI arguments for Phase 4 runner."""
    parser = argparse.ArgumentParser(description="Run Phase 4 Hindi explanation generation.")
    parser.add_argument("--config", type=Path, default=Path("configs/explain.yaml"))
    parser.add_argument("--mode", type=str, choices=["mode_a", "mode_b", "both"], default="both")
    parser.add_argument("--split", type=str, choices=["dev", "validation", "test"], default="dev")
    parser.add_argument("--max-samples", type=int, default=None)
    parser.add_argument("--final", action="store_true")
    parser.add_argument("--no-llm", action="store_true")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    """CLI entry point."""
    args = parse_args(argv)
    validate_split_guard(args.split, args.final)
    cfg = load_config(args.config)
    client = (
        None
        if args.no_llm
        else GeminiClient(
            model_id=str(cfg["llm"]["model_id"]),
            thinking_level=cfg["llm"].get("thinking_level"),
        )
    )
    res = run_explanations(
        explain_cfg=cfg,
        client=client,
        mode=args.mode,
        split=args.split,
        is_final=args.final,
        max_samples=args.max_samples,
        no_llm=args.no_llm,
        config_path=args.config,
    )
    print(json.dumps({"run_id": res["run_id"], "summary": res["summary"]}, indent=2))


if __name__ == "__main__":
    main()
