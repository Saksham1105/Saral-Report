"""Deterministic synthetic lab report generator for Phase 1."""

from __future__ import annotations

import argparse
import hashlib
import json
import random
import shutil
from pathlib import Path
from typing import Any

import cv2
import numpy as np
import PIL
import yaml

from src.synthetic.distort import apply_photo_distortion
from src.synthetic.layouts import FontCache, render_report

TEST_TYPE_ORDER: list[str] = ["cbc", "lipid", "thyroid", "lft", "kft", "blood_sugar"]


def sha256_file(path: Path) -> str:
    """Return the hex SHA-256 digest of a file."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _load_yaml(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        data = yaml.safe_load(handle)
    if not isinstance(data, dict):
        raise ValueError(f"Expected YAML mapping in {path}")
    return data


def _format_num(value: float, decimals: int) -> str:
    if decimals <= 0:
        return str(int(round(value)))
    return f"{value:.{decimals}f}"


def _sample_parameter(
    param: dict[str, Any],
    target_flag: str,
    rng: random.Random,
    layout_idx: int,
) -> dict[str, Any]:
    """Sample a single test row with printed alias/unit and canonical values."""
    aliases = param["aliases"]
    printed_name = aliases[layout_idx % len(aliases)]

    variants = param["unit_variants"]
    variant = variants[layout_idx % len(variants)]
    unit = str(variant["unit"])
    scale = float(variant["scale"])
    decimals = int(variant["decimals"])

    n_low = float(param["normal_low"])
    n_high = float(param["normal_high"])
    c_low = float(param["critical_low"])
    c_high = float(param["critical_high"])

    if target_flag == "normal":
        canonical_val = rng.uniform(n_low + 0.05 * (n_high - n_low), n_high - 0.05 * (n_high - n_low))
    elif target_flag == "low":
        low_bound = max(c_low + 0.05 * (n_low - c_low), c_low * 1.05)
        canonical_val = rng.uniform(low_bound, max(low_bound, n_low * 0.95))
    elif target_flag == "high":
        high_bound = min(c_high - 0.05 * (c_high - n_high), c_high * 0.95)
        canonical_val = rng.uniform(min(high_bound, n_high * 1.05), high_bound)
    elif target_flag == "critical":
        if rng.random() < 0.5:
            canonical_val = rng.uniform(max(0.1, c_low * 0.55), c_low * 0.92)
        else:
            canonical_val = rng.uniform(c_high * 1.05, c_high * 1.35)
    else:
        raise ValueError(f"Unsupported flag: {target_flag}")

    canonical_decimals = int(variants[0]["decimals"])
    canonical_val = round(canonical_val, canonical_decimals)
    printed_val_num = round(canonical_val * scale, decimals)

    printed_low = _format_num(n_low * scale, decimals)
    printed_high = _format_num(n_high * scale, decimals)

    return {
        "printed_name": printed_name,
        "canonical_name": param["canonical_name"],
        "printed_value": _format_num(printed_val_num, decimals),
        "canonical_value": canonical_val,
        "printed_unit": unit,
        "canonical_unit": param["canonical_unit"],
        "printed_reference_range": f"{printed_low} - {printed_high}",
        "flag": target_flag,
    }


def _build_split_plan(
    count: int,
    cfg: dict[str, Any],
    rng: random.Random,
) -> list[dict[str, Any]]:
    """Create a deterministic per-report plan meeting dev/test split minimums."""
    dev_count = int(round(count * float(cfg.get("dev_ratio", 0.6))))
    test_count = count - dev_count

    seen_layouts: list[str] = list(cfg["layouts"]["seen"])
    unseen_layouts: list[str] = list(cfg["layouts"]["unseen_test_only"])
    dist_ratio = float(cfg.get("distortion", {}).get("ratio", 0.4))

    mins = cfg.get("split_minimums", {})
    dev_min_crit = min(dev_count, int(mins.get("dev", {}).get("critical", 6)))
    dev_min_abn = min(dev_count - dev_min_crit, int(mins.get("dev", {}).get("abnormal", 7)))
    dev_min_dist = min(dev_count, max(int(round(dev_count * dist_ratio)), int(mins.get("dev", {}).get("distorted", 9))))

    test_min_crit = min(test_count, int(mins.get("test", {}).get("critical", 4)))
    test_min_abn = min(test_count - test_min_crit, int(mins.get("test", {}).get("abnormal", 5)))
    test_min_dist = min(test_count, max(int(round(test_count * dist_ratio)), int(mins.get("test", {}).get("distorted", 6))))

    def make_modes(total: int, n_crit: int, n_abn: int) -> list[str]:
        modes = ["critical"] * n_crit + ["abnormal"] * n_abn + ["normal"] * max(0, total - n_crit - n_abn)
        rng.shuffle(modes)
        return modes[:total]

    def make_distortions(total: int, n_dist: int) -> list[bool]:
        flags = [True] * n_dist + [False] * max(0, total - n_dist)
        rng.shuffle(flags)
        return flags[:total]

    dev_modes = make_modes(dev_count, dev_min_crit, dev_min_abn)
    dev_dists = make_distortions(dev_count, dev_min_dist)
    test_modes = make_modes(test_count, test_min_crit, test_min_abn)
    test_dists = make_distortions(test_count, test_min_dist)

    plan: list[dict[str, Any]] = []
    for i in range(dev_count):
        plan.append(
            {
                "split": "dev",
                "mode": dev_modes[i],
                "is_distorted": dev_dists[i],
                "layout_id": seen_layouts[i % len(seen_layouts)],
            }
        )

    test_layouts: list[str] = []
    for i in range(test_count):
        if i < max(1, test_count // 3):
            test_layouts.append(unseen_layouts[i % len(unseen_layouts)])
        else:
            test_layouts.append(seen_layouts[i % len(seen_layouts)])
    rng.shuffle(test_layouts)

    for i in range(test_count):
        plan.append(
            {
                "split": "test",
                "mode": test_modes[i],
                "is_distorted": test_dists[i],
                "layout_id": test_layouts[i],
            }
        )

    return plan


def generate_dataset(
    config_path: Path,
    ranges_path: Path | None = None,
    output_dir: Path | None = None,
    count: int | None = None,
    seed: int | None = None,
    copy_samples: bool = True,
    seen_only: bool = False,
) -> dict[str, Any]:
    """Generate synthetic lab report PNGs, ground-truth JSONs, and manifest.json."""
    cfg = _load_yaml(config_path)
    if seen_only:
        cfg = {**cfg, "dev_ratio": 1.0, "layouts": {**cfg["layouts"], "unseen_test_only": []}}
    resolved_ranges = ranges_path or Path(cfg["paths"]["ranges_config"])
    ranges_cfg = _load_yaml(resolved_ranges)

    resolved_seed = int(seed if seed is not None else cfg.get("seed", 42))
    resolved_count = int(count if count is not None else cfg.get("count", 50))
    out_dir = output_dir or Path(cfg["paths"]["output_dir"])
    out_dir.mkdir(parents=True, exist_ok=True)

    py_rng = random.Random(resolved_seed)
    np_rng = np.random.default_rng(resolved_seed)

    fonts = FontCache(cfg["fonts"])
    font_sha256 = {k: sha256_file(Path(v)) for k, v in cfg["fonts"].items()}

    labs: list[str] = list(cfg["fictional_labs"])
    patients: list[str] = list(cfg["fictional_patients"])
    footer_text = str(cfg.get("footer_text", "SYNTHETIC SAMPLE - NOT A REAL REPORT"))

    plan = _build_split_plan(resolved_count, cfg, py_rng)
    all_layouts = list(cfg["layouts"]["seen"]) + list(cfg["layouts"]["unseen_test_only"])

    manifest_reports: list[dict[str, Any]] = []
    sample_candidates: dict[str, dict[str, Any]] = {}

    for idx, item in enumerate(plan):
        report_id = f"syn_{idx + 1:04d}"
        test_type = TEST_TYPE_ORDER[idx % len(TEST_TYPE_ORDER)]
        panel_cfg = ranges_cfg["test_types"][test_type]
        params = panel_cfg["parameters"]
        layout_id = item["layout_id"]
        layout_idx = all_layouts.index(layout_id)

        flags = ["normal"] * len(params)
        if item["mode"] == "critical":
            crit_pos = py_rng.randrange(len(params))
            flags[crit_pos] = "critical"
        elif item["mode"] == "abnormal":
            abn_pos = py_rng.randrange(len(params))
            flags[abn_pos] = py_rng.choice(["high", "low"])

        tests = [
            _sample_parameter(param, flags[p_idx], py_rng, layout_idx + p_idx)
            for p_idx, param in enumerate(params)
        ]

        report_json: dict[str, Any] = {
            "report_id": report_id,
            "split": item["split"],
            "test_type": test_type,
            "layout_id": layout_id,
            "lab_name": labs[idx % len(labs)],
            "patient_name": patients[idx % len(patients)],
            "patient_id": f"SYN-PT-{idx + 1:04d}",
            "is_distorted": bool(item["is_distorted"]),
            "ranges_are_synthetic": True,
            "footer_text": footer_text,
            "tests": tests,
        }

        img = render_report(report_json, panel_cfg["display_name"], fonts)
        if item["is_distorted"]:
            img = apply_photo_distortion(img, np_rng, cfg.get("distortion", {}))

        png_path = out_dir / f"{report_id}.png"
        json_path = out_dir / f"{report_id}.json"
        img.save(png_path, format="PNG")
        with json_path.open("w", encoding="utf-8") as handle:
            json.dump(report_json, handle, indent=2, ensure_ascii=False)

        entry = {
            "report_id": report_id,
            "split": item["split"],
            "test_type": test_type,
            "layout_id": layout_id,
            "is_distorted": bool(item["is_distorted"]),
            "has_critical": any(t["flag"] == "critical" for t in tests),
            "has_abnormal": any(t["flag"] in ("high", "low") for t in tests),
            "image_path": png_path.as_posix(),
            "json_path": json_path.as_posix(),
            "image_sha256": sha256_file(png_path),
            "json_sha256": sha256_file(json_path),
        }
        manifest_reports.append(entry)

        if not item["is_distorted"] and layout_id != "layout_e" and "normal" not in sample_candidates:
            sample_candidates["normal"] = entry
        if item["is_distorted"] and layout_id != "layout_e" and "distorted" not in sample_candidates:
            sample_candidates["distorted"] = entry
        if layout_id == "layout_e" and "layout_e" not in sample_candidates:
            sample_candidates["layout_e"] = entry

    manifest: dict[str, Any] = {
        "seed": resolved_seed,
        "count": resolved_count,
        "split_counts": {
            "dev": sum(1 for r in manifest_reports if r["split"] == "dev"),
            "test": sum(1 for r in manifest_reports if r["split"] == "test"),
        },
        "library_versions": {
            "Pillow": PIL.__version__,
            "OpenCV": cv2.__version__,
            "NumPy": np.__version__,
        },
        "font_sha256": font_sha256,
        "reports": manifest_reports,
    }
    manifest_path = out_dir / "manifest.json"
    with manifest_path.open("w", encoding="utf-8") as handle:
        json.dump(manifest, handle, indent=2, ensure_ascii=False)

    if copy_samples and "samples_dir" in cfg["paths"]:
        samples_dir = Path(cfg["paths"]["samples_dir"])
        samples_dir.mkdir(parents=True, exist_ok=True)
        for label, entry in sample_candidates.items():
            shutil.copy2(Path(entry["image_path"]), samples_dir / f"sample_{label}_{entry['report_id']}.png")
            shutil.copy2(Path(entry["json_path"]), samples_dir / f"sample_{label}_{entry['report_id']}.json")

    return manifest


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse CLI arguments for synthetic report generation."""
    parser = argparse.ArgumentParser(description="Generate synthetic lab report images and ground-truth JSONs.")
    parser.add_argument("--config", type=Path, default=Path("configs/synthetic.yaml"))
    parser.add_argument("--output-dir", type=Path, default=None, help="Override output directory.")
    parser.add_argument("--count", type=int, default=None, help="Number of reports to generate.")
    parser.add_argument("--seed", type=int, default=None, help="Random seed override.")
    parser.add_argument("--max-samples", type=int, default=None, help="Smoke-test cap on report count.")
    parser.add_argument("--seen-only", action="store_true", help="Generate seen layouts in dev split only.")
    parser.add_argument("--no-samples", action="store_true", help="Skip copying sample PNG/JSONs to docs/samples/.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    """CLI entry point."""
    args = parse_args(argv)
    count = args.max_samples if args.max_samples is not None else args.count
    manifest = generate_dataset(
        config_path=args.config,
        output_dir=args.output_dir,
        count=count,
        seed=args.seed,
        copy_samples=not args.no_samples,
        seen_only=args.seen_only,
    )
    print(
        f"Generated {manifest['count']} synthetic reports "
        f"(dev={manifest['split_counts']['dev']}, test={manifest['split_counts']['test']}) "
        f"with seed={manifest['seed']}."
    )


if __name__ == "__main__":
    main()
