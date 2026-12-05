"""End-to-end offline-first pipeline: OCR -> frozen parser -> rules engine -> Hindi cards."""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path
from typing import Any

from src.explain.checks import check_card_schema, check_faithfulness, check_unsafe_content
from src.explain.generator import generate_mode_b
from src.ocr.cache import compute_image_sha256, get_cache_path, load_cached_ocr
from src.ocr.parser import parse_ocr_boxes
from src.rules.engine import RulesEngine
from src.utils import load_config


def run_pipeline(
    image_path: Path,
    age: int | None = None,
    sex: str | None = None,
    table: str = "cited",
    mode: str = "templates",
    synthetic_confirmed: bool = False,
    explain_config_path: Path = Path("configs/explain.yaml"),
) -> dict[str, Any]:
    """Run OCR -> frozen parser -> rules engine -> Mode B Hindi cards on a single image."""
    if not image_path.exists():
        raise FileNotFoundError(f"Image not found: {image_path}")
    if table not in ("cited", "fixture"):
        raise ValueError(f"Unsupported table '{table}'; expected 'cited' or 'fixture'.")
    if mode not in ("templates", "llm"):
        raise ValueError(f"Unsupported mode '{mode}'; expected 'templates' or 'llm'.")
    if mode == "llm" and not synthetic_confirmed:
        raise ValueError(
            "Refusing to run LLM mode without --synthetic-confirmed. "
            "External APIs may only be used with synthetic images."
        )

    explain_cfg = load_config(explain_config_path)
    paths = explain_cfg["paths"]
    rules_cfg = load_config(Path(paths["rules_config"]))
    ocr_cfg = load_config(Path(paths["ocr_config"]))
    ranges_cfg = load_config(Path(rules_cfg["paths"]["synthetic_ranges"]))
    conv_cfg = load_config(Path(rules_cfg["paths"]["unit_conversions"]))
    glossary_cfg = load_config(Path(paths["glossary"]))
    templates_cfg = load_config(Path(paths["templates"]))
    prompt_b = Path(paths["prompt_mode_b"]).read_text(encoding="utf-8")

    # 1. OCR (cached when image SHA-256 is known, else PaddleOCR with enable_mkldnn=False)
    ocr_cache_dir = Path(rules_cfg["paths"].get("cache_dir", "experiments/cache"))
    image_sha = compute_image_sha256(image_path)
    cpath = get_cache_path(ocr_cache_dir, "paddleocr", "3.7.0", image_sha)
    cached_ocr = load_cached_ocr(cpath)
    if cached_ocr is not None:
        boxes, ocr_seconds = cached_ocr
        ocr_cache_hit = True
    else:
        from src.ocr.paddle_engine import PaddleOCREngine

        t0 = time.perf_counter()
        engine_cfg = ocr_cfg.get("engine")
        lang = engine_cfg.get("lang", "en") if isinstance(engine_cfg, dict) else ocr_cfg.get("lang", "en")
        enable_mkldnn = engine_cfg.get("enable_mkldnn", False) if isinstance(engine_cfg, dict) else ocr_cfg.get("enable_mkldnn", False)
        engine = PaddleOCREngine(lang=str(lang), enable_mkldnn=bool(enable_mkldnn))
        boxes = engine.extract(image_path)
        ocr_seconds = time.perf_counter() - t0
        ocr_cache_hit = False

    # 2. Frozen Phase 2 parser
    parser_cfg = ocr_cfg.get("parser", {})
    parsed = parse_ocr_boxes(
        boxes,
        ranges_cfg=ranges_cfg,
        fuzzy_threshold=float(parser_cfg.get("fuzzy_threshold", 80.0)),
        confidence_threshold=float(parser_cfg.get("confidence_threshold", 0.85)),
        y_tolerance_ratio=float(parser_cfg.get("row_y_tolerance_ratio", 0.6)),
    )

    # 3. Phase 3 rules engine
    is_fixture = table == "fixture"
    ref_cfg = ranges_cfg if is_fixture else load_config(Path(rules_cfg["paths"]["clinical_ranges"]))
    rules_engine = RulesEngine(ref_cfg, rules_cfg, is_fixture=is_fixture, conversions_cfg=conv_cfg)

    ruled_items: list[dict[str, Any]] = []
    extracted_table: list[dict[str, Any]] = []
    for p in parsed:
        r_out = rules_engine.evaluate_test(p, age=age, sex=sex)
        ruled_items.append(
            {
                **r_out,
                "printed_name": p.get("printed_name", ""),
                "printed_reference_range": p.get("printed_reference_range", ""),
            }
        )
        extracted_table.append(
            {
                "test": p["test_name_canonical"],
                "value": p.get("value"),
                "unit": p.get("unit_canonical", ""),
                "range": p.get("printed_reference_range", ""),
                "confidence": round(float(p.get("confidence", 0.0)), 4),
                "status": r_out["status"],
                "reason_code": r_out["reason_code"],
            }
        )

    # 4. Phase 4 Mode B Hindi cards
    if mode == "templates":
        report = generate_mode_b(
            report_id=image_path.stem,
            items=ruled_items,
            cached_client=None,
            prompt_template=prompt_b,
            glossary_cfg=glossary_cfg,
            templates_cfg=templates_cfg,
            explain_cfg=explain_cfg,
            no_llm=True,
        )
    else:
        from src.explain.llm_client import CachedLLMClient, GeminiClient

        client = GeminiClient(
            model_id=str(explain_cfg["llm"]["model_id"]),
            thinking_level=explain_cfg["llm"].get("thinking_level"),
        )
        cached_client = CachedLLMClient(client, Path(paths["cache_dir"]))
        report = generate_mode_b(
            report_id=image_path.stem,
            items=ruled_items,
            cached_client=cached_client,
            prompt_template=prompt_b,
            glossary_cfg=glossary_cfg,
            templates_cfg=templates_cfg,
            explain_cfg=explain_cfg,
            no_llm=False,
        )

    report["faithfulness"] = check_faithfulness(report["raw_text"], ruled_items, explain_cfg)
    report["unsafe"] = check_unsafe_content(report["raw_text"], explain_cfg)
    report["card_schema"] = check_card_schema(report)

    return {
        "image_path": str(image_path).replace("\\", "/"),
        "image_sha256": image_sha,
        "ocr_cache_hit": ocr_cache_hit,
        "ocr_seconds": round(ocr_seconds, 4),
        "table": table,
        "mode": mode,
        "extracted_table": extracted_table,
        "report": report,
    }


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse CLI arguments for the end-to-end pipeline."""
    parser = argparse.ArgumentParser(description="Run end-to-end lab report explanation pipeline.")
    parser.add_argument("--image", type=Path, required=True, help="Path to lab report PNG/JPG image.")
    parser.add_argument("--age", type=int, default=None, help="Optional patient age in years.")
    parser.add_argument("--sex", type=str, choices=["M", "F"], default=None, help="Optional patient sex (M or F).")
    parser.add_argument("--table", type=str, choices=["cited", "fixture"], default="cited")
    parser.add_argument("--mode", type=str, choices=["templates", "llm"], default="templates")
    parser.add_argument(
        "--synthetic-confirmed",
        action="store_true",
        help="Required confirmation when --mode llm is used (synthetic images only).",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    """CLI entry point."""
    args = parse_args(argv)
    result = run_pipeline(
        image_path=args.image,
        age=args.age,
        sex=args.sex,
        table=args.table,
        mode=args.mode,
        synthetic_confirmed=args.synthetic_confirmed,
    )
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
