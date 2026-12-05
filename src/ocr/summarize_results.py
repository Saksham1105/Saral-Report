"""Generate docs/RESULTS_PHASE2.md directly from saved metrics.json files."""

from __future__ import annotations

import json
from pathlib import Path


def _fmt(metric_dict: dict) -> str:
    f1 = metric_dict["f1"]
    ci = metric_dict["f1_ci95"]
    return f"{f1:.4f} [{ci[0]:.4f}, {ci[1]:.4f}]"


def main() -> None:
    """Read dev, validation, and final test metrics.json and write docs/RESULTS_PHASE2.md."""
    runs = [
        ("Dev (strict)", Path("experiments/phase2b_strict_dev_20261129T083656Z/metrics.json")),
        ("Validation (strict)", Path("experiments/phase2b_strict_val_20261129T083713Z/metrics.json")),
        ("Test (final)", Path("experiments/phase2_final_20261129T091747Z/metrics.json")),
    ]

    lines = [
        "# Phase 2 OCR & Extraction Results (`docs/RESULTS_PHASE2.md`)",
        "",
        "Generated directly from `metrics.json` files by `src/ocr/summarize_results.py`.",
        "",
        "> **Protocol Note:** The 30-report `dev` split was used for development. The 30-report `validation` set (`seed=101`, seen layouts) was used as a generalization check. The 20-report `test` split was evaluated **once** after freezing the parser (`parser-frozen-phase2`).",
        "",
        "## Summary Table (F1 with 95% Bootstrap CI, 1000 Resamples)",
        "",
        "| Split | Reports | Tuple F1 [95% CI] | Test Name F1 [95% CI] | Value F1 [95% CI] | Unit F1 [95% CI] | Ref Range F1 [95% CI] |",
        "| --- | ---: | --- | --- | --- | --- | --- |",
    ]

    for label, path in runs:
        data = json.loads(path.read_text(encoding="utf-8"))
        ov = data["overall"]
        lines.append(
            f"| {label} | {data['num_reports']} | {_fmt(ov['tuple'])} | "
            f"{_fmt(ov['test_name'])} | {_fmt(ov['value'])} | "
            f"{_fmt(ov['unit'])} | {_fmt(ov['printed_reference_range'])} |"
        )

    final_data = json.loads(runs[2][1].read_text(encoding="utf-8"))
    lines.extend(
        [
            "",
            "## Final Test Split Breakdown (`phase2_final_20261129T091747Z`)",
            "",
            "| Subgroup | Tuple F1 [95% CI] | Test Name F1 [95% CI] | Value F1 [95% CI] | Unit F1 [95% CI] | Ref Range F1 [95% CI] |",
            "| --- | --- | --- | --- | --- | --- |",
        ]
    )
    for key, label in [
        ("seen_layouts", "Seen layouts (`layout_a`–`layout_d`)"),
        ("unseen_layout_e", "Unseen layout (`layout_e`)"),
        ("clean", "Clean (`is_distorted=false`)"),
        ("distorted", "Distorted (`is_distorted=true`)"),
    ]:
        sub = final_data[key]
        lines.append(
            f"| {label} | {_fmt(sub['tuple'])} | {_fmt(sub['test_name'])} | "
            f"{_fmt(sub['value'])} | {_fmt(sub['unit'])} | {_fmt(sub['printed_reference_range'])} |"
        )

    out_path = Path("docs/RESULTS_PHASE2.md")
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote {out_path.as_posix()}")


if __name__ == "__main__":
    main()
