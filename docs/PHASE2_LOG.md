# Phase 2b Experiment Log (`docs/PHASE2_LOG.md`)

| Run ID | Fix Name | Rationale | Errors by Cause (Before -> After) | Tuple F1 (Before -> After, 95% CI) | Regressions |
| --- | --- | --- | --- | --- | --- |
| `phase2_dev_baseline_20261129T074410Z` | Baseline (Phase 2a) | Initial PaddleOCR (`enable_mkldnn=False`) + Parser v1 | `parser_miss: 28, normalization_error: 2, other: 2` | `0.7489` (`[0.5981, 0.887]`) | — |
| `phase2b_fix1_20261129T080458Z` | Fix 1: Multi-line `Ref Range:` attachment | Attach sub-line `Ref Range:` to preceding row when missing | `parser_miss: 28->5, normalization_error: 2->2, other: 2->2` | `0.7489 -> 0.9406` (`[0.8744, 0.9865]`) | `0` |
| `phase2b_fix2_20261129T080621Z` | Fix 2: Rotated block value/range attachment | Flush pending single-box names and attach co-aligned/orphan values | `parser_miss: 5->0, normalization_error: 2->4, other: 2->2` | `0.9406 -> 0.9640` (`[0.9273, 0.9911]`) | `0` (2 newly-found rows had value/unit mismatches) |
| `phase2b_fix3_20261129T080725Z` | Fix 3: `I`/`l`/`1` normalization in unit strings | Normalize known unit OCR confusions (`ulU/mL` -> `uIU/mL`) without altering numbers | `normalization_error: 4->2, other: 2->2` | `0.9640 -> 0.9820` (`[0.9596, 1.0]`) | `0` |
| `phase2b_fix4_20261129T080818Z` | Fix 4: Ignore panel & metadata headers | Filter out `panel`, `profile`, `function test`, `report id`, `patient id` before alias matching | `normalization_error: 2->0, other: 2->0` | `0.9820 -> 1.0` (`[1.0, 1.0]`) | `0` |
| `phase2b_val_20261129T083139Z` | Validation check (`seed=101`, `n=30`, seen layouts) | Frozen parser check on fresh validation set (`notes=val`) | `parser_miss: 6, normalization_error: 4` | `0.9589` (`[0.8837, 1.0]`) | — |

> **Note on generalization:** The `dev` score of `1.0` is not evidence of generalization; the validation score (`0.9589` before strict-match check) is the honest estimate. Note that `parser_miss` was `0` on `dev` but `6` on distorted validation reports.

## Known Limitations (Observed on Validation, Not Fixed)

| Report ID | Field | Expected | Got | Cause | Likely Reason |
| --- | --- | --- | --- | --- | --- |
| `syn_0002` | `value` | `141.0` | `11.0` | `normalization_error` | Lab/header line token paired with first test row on distorted report |
| `syn_0002` | `unit` | `mg/dL` | `Pathology` | `normalization_error` | Lab name token (`Pathology`) captured as unit on rotated header |
| `syn_0002` | `printed_reference_range` | `125 - 200` | `` | `parser_miss` | Sub-line `Ref Range` not attached after distorted row-grouping shift |
| `syn_0002` | `value` | `55.0` | `None` | `parser_miss` | Value box shifted across rows by rotation/blur on distorted image |
| `syn_0002` | `printed_reference_range` | `50 - 100` | `` | `parser_miss` | Sub-line `Ref Range` not attached when preceding row lacked value |
| `syn_0002` | `value` | `44.0` | `None` | `parser_miss` | Value box shifted across rows by rotation/blur on distorted image |
| `syn_0002` | `printed_reference_range` | `40 - 60` | `` | `parser_miss` | Sub-line `Ref Range` not attached when preceding row lacked value |
| `syn_0002` | `test_name` | `triglycerides` | `<MISSING>` | `parser_miss` | Test row merged/dropped under distortion |
| `syn_0008` | `value` | `141.0` | `11.0` | `normalization_error` | Lab/header line token paired with first test row on distorted report |
| `syn_0008` | `unit` | `mg/dL` | `Pathology` | `normalization_error` | Lab name token (`Pathology`) captured as unit on rotated header |

## Final Evaluation (`phase2_final_20261129T091747Z`, Tagged `parser-frozen-phase2`, `n=20`)

- **Overall Tuple F1:** `0.7222` (`[0.5313, 0.8889]`); `mean_ocr_seconds_per_report = 120.1633`.
- **Seen vs. Unseen Layout Comparison:**
  - **Seen layouts (`layout_a`–`layout_d`):** Tuple F1 = `0.9905` (`[0.9703, 1.0]`); per-field F1 (`test_name`, `value`, `unit`, `printed_reference_range`) = `0.9905` each. Only 1 test-name miss (`syn_0035`, `serum_potassium`, `alias_miss`).
  - **Unseen layout (`layout_e`):** Tuple F1 = `0.0` (`[0.0, 0.0]`), `test_name` F1 = `0.9231`, `unit` F1 = `0.8718`, `value` F1 = `0.0`, `printed_reference_range` F1 = `0.0`.
- **Factual Failure Summary (41 error rows total: `parser_miss: 32`, `ocr_miss: 6`, `normalization_error: 2`, `alias_miss: 1`):**
  - `layout_e` reports (`syn_0031`, `syn_0036`, `syn_0037`, `syn_0039`, `syn_0049`) accounted for `34` errors because Fix 2 flushed single-box test names before the inline `Result: ... (Ref: ...)` sub-line was parsed, and `cells/cumm` values triggered `ocr_miss` in the unscaled check.
  - Distorted seen-layout `syn_0033` had `6` errors (`Pathology` / `11.0` header-token capture and missed sub-line values/ranges), and `syn_0035` had `1` `alias_miss` (`serum_potassium`).

| Report ID | Field | Expected | Got | Cause |
| --- | --- | --- | --- | --- |
| `syn_0031` | `value` | `13.8` | `None` | `parser_miss` |
| `syn_0031` | `printed_reference_range` | `13.0 - 17.0` | `` | `parser_miss` |
| `syn_0031` | `value` | `6.22` | `None` | `ocr_miss` |
| `syn_0031` | `printed_reference_range` | `4000 - 11000` | `` | `parser_miss` |
| `syn_0031` | `value` | `5.79` | `None` | `parser_miss` |
| `syn_0031` | `printed_reference_range` | `4.50 - 5.90` | `` | `parser_miss` |
| `syn_0031` | `value` | `1213.0` | `None` | `ocr_miss` |
| `syn_0031` | `printed_reference_range` | `150000 - 450000` | `` | `parser_miss` |
| `syn_0033` | `value` | `0.81` | `11.0` | `normalization_error` |
| `syn_0033` | `unit` | `uIU/mL` | `Pathology` | `normalization_error` |
| `syn_0033` | `printed_reference_range` | `0.40 - 4.50` | `` | `parser_miss` |
| `syn_0033` | `value` | `1.31` | `None` | `parser_miss` |
| `syn_0033` | `printed_reference_range` | `0.80 - 1.80` | `` | `parser_miss` |
| `syn_0033` | `value` | `7.13` | `None` | `parser_miss` |
| `syn_0033` | `printed_reference_range` | `2.30 - 4.20` | `` | `parser_miss` |
| `syn_0035` | `test_name` | `serum_potassium` | `<MISSING>` | `alias_miss` |
| `syn_0036` | `test_name` | `fasting_glucose` | `<MISSING>` | `parser_miss` |
| `syn_0036` | `test_name` | `postprandial_glucose` | `<MISSING>` | `parser_miss` |
| `syn_0036` | `test_name` | `hba1c` | `<MISSING>` | `parser_miss` |
| `syn_0037` | `value` | `14.1` | `None` | `parser_miss` |
| `syn_0037` | `printed_reference_range` | `13.0 - 17.0` | `` | `parser_miss` |
| `syn_0037` | `value` | `6.84` | `None` | `ocr_miss` |
| `syn_0037` | `printed_reference_range` | `4000 - 11000` | `` | `parser_miss` |
| `syn_0037` | `value` | `5.42` | `None` | `parser_miss` |
| `syn_0037` | `printed_reference_range` | `4.50 - 5.90` | `` | `parser_miss` |
| `syn_0037` | `value` | `246.0` | `None` | `ocr_miss` |
| `syn_0037` | `printed_reference_range` | `150000 - 450000` | `` | `parser_miss` |
| `syn_0039` | `value` | `4.29` | `None` | `parser_miss` |
| `syn_0039` | `printed_reference_range` | `0.40 - 4.50` | `` | `parser_miss` |
| `syn_0039` | `value` | `1.75` | `None` | `parser_miss` |
| `syn_0039` | `printed_reference_range` | `0.80 - 1.80` | `` | `parser_miss` |
| `syn_0039` | `value` | `2.52` | `None` | `parser_miss` |
| `syn_0039` | `printed_reference_range` | `2.30 - 4.20` | `` | `parser_miss` |
| `syn_0049` | `value` | `15.7` | `None` | `parser_miss` |
| `syn_0049` | `printed_reference_range` | `13.0 - 17.0` | `` | `parser_miss` |
| `syn_0049` | `value` | `5.29` | `None` | `ocr_miss` |
| `syn_0049` | `printed_reference_range` | `4000 - 11000` | `` | `parser_miss` |
| `syn_0049` | `value` | `4.62` | `None` | `parser_miss` |
| `syn_0049` | `printed_reference_range` | `4.50 - 5.90` | `` | `parser_miss` |
| `syn_0049` | `value` | `265.0` | `None` | `ocr_miss` |
| `syn_0049` | `printed_reference_range` | `150000 - 450000` | `` | `parser_miss` |
