# Phase 3 Plan: Clinical Rules Engine & Cited Reference Ranges (`docs/PHASE3_PLAN.md`)

Status: **Plan amended — executing Step 1 (Reference sources) only; awaiting review before coding `src/rules/`.**  
Current Phase: Phase 3 (Rules engine: normal/high/low, critical values).

---

## 1. Behaviour & Decision Order

For each extracted test item from Phase 2 (`test_name_canonical`, `value`, `unit_canonical`, `printed_reference_range`, `field_confidences`, `confidence`, `needs_verification`) plus optional user-provided `age` and `sex`:

1. **Abstention Gate (First Check) & `possible_critical` Flag:**
   - **Adult-only scope:** If the user supplies `age < 18`, the engine abstains (`status = "needs_verification"`, `reason_code = "pediatric_not_supported"`) for both fallback ranges and critical flags.
   - Return `status = "needs_verification"` immediately with a specific `reason_code` if **any** of the following hold:
     - `value is None` (`reason_code="missing_value"`)
     - Phase 2 `needs_verification is True` or `min(field_confidences["test_name"], field_confidences["value"]) < threshold` (`reason_code="low_ocr_confidence"`)
     - Extraction failed / `test_name_canonical` is empty or unknown (`reason_code="failed_extraction"`)
   - **`possible_critical` check:** When abstaining for `low_ocr_confidence` or `failed_extraction` (when a numeric `value` was read and its unit is compatible with or convertible by a cited factor to the cited critical-value table), if the value as read would be critical under the cited critical-value table, set `possible_critical: true` on the `needs_verification` output (do not invent new rules).
2. **Unit Compatibility & Cited Unit Conversion:**
   - Unit compatibility is checked against **whichever table or range is used in each step**, including the critical-value table, the printed range, and the cited fallback range.
   - Apply unit conversion **only** using an explicit, cited conversion factor in `data/reference/` (never heuristic scaling).
   - If units do not match and no cited factor exists -> `status = "needs_verification"`, `reason_code = "unit_mismatch_no_cited_factor"`.
3. **Critical Value Check (Cited Critical-Value Table Only — Configured Union Rule):**
   - Check `value` (after unit compatibility/cited conversion) against **all** configured critical-value sources whose population applies (configured `critical_rule: union` and `critical_sources` list in `configs/rules.yaml`).
   - If the value crosses a critical threshold of **any** configured source whose population applies, `status` is `critical_low` or `critical_high`, and `provenance` / `triggering_sources` lists all triggering `source_id`s.
   - If `test_name_canonical` has **no** cited critical entry, it can **never** be flagged `critical_low` or `critical_high` (never invent multiples or heuristics).
   - Respect `inclusive` per threshold: e.g., if `inclusive: true`, `value <= critical_low` -> `critical_low`; if `inclusive: false`, `value < critical_low` -> `critical_low` (and similarly for `critical_high`).
   - Output `reason_code = "below_cited_critical_low"` or `"above_cited_critical_high"`.
4. **Printed Reference Range (Used First) & Sanity Check:**
   - Parse `printed_reference_range` supporting:
     - `"x - y"` (the **only** form observed in our 50 synthetic reports, verified by script)
     - `"x-y"`, `"<x"`, `"<=x"`, `">x"`, `">=x"`, `"up to x"` (case-insensitive)
   - Any other form (e.g., `"Negative"`, `"Reactive"`, `"See note"`, or unparseable text) -> `status = "needs_verification"`, `reason_code = "unparseable_or_qualitative_range"`.
   - **Range sanity check:** `low < high` must hold for two-sided ranges, and if a cited plausible range exists for `test_name_canonical`, the printed range must overlap it; otherwise -> `status = "needs_verification"`, `reason_code = "range_inconsistent"`.
   - **Boundary semantics:**
     - For `"x - y"`, `"x-y"`, `"<=x"`, `">=x"`, and `"up to x"`: limits are **inclusive** (`value == limit` counts as `normal`).
     - For strict forms `"<x"` and `">x"`: limits are **exclusive** (`"<x"` with `value == x` is `high`; `">x"` with `value == x` is `low`).
   - Output `status` in `{"normal", "high", "low"}` with `provenance = "printed_range"`.
5. **Cited Fallback Range (Only When No Printed Range Exists):**
   - `age` and `sex` come from the **user** (optional input to the app/pipeline), **not** from the OCR parser.
   - If `printed_reference_range` is empty/missing, look up the cited fallback range stratified by `(test_name_canonical, age, sex)`.
   - If `age` or `sex` is unknown/missing -> `status = "needs_verification"`, `reason_code = "missing_age_or_sex_for_fallback"`.
   - If no cited fallback entry matches `(test_name_canonical, age, sex)` -> `status = "needs_verification"`, `reason_code = "missing_cited_fallback_range"`.
   - Otherwise compare against fallback limits with `provenance = <cited_source_id>`.
   - **Limitation:** The fallback path cannot be evaluated on the frozen synthetic set (no `age`/`sex` in the synthetic data); it will be tested with hand-made unit cases only. The synthetic data is not modified.
6. **Output Schema per Test:**
   - `test_name_canonical`, `value`, `unit_canonical`, `status` ∈ `{"normal", "high", "low", "critical_high", "critical_low", "needs_verification"}`, `provenance` (`"printed_range"` or cited `source_id`), `reason_code`, `possible_critical` (`bool`, default `false`).
   - **Strict safety rule:** No diagnosis, no clinical interpretation, and no advice text from this module.

---

## 2. Reference Sources (`data/reference/` & `docs/REFERENCE_SOURCES.md`)

- **Files:**
  - `data/reference/clinical_ranges.yaml` (cited fallback ranges, cited critical values with `inclusive: true/false`, cited plausible ranges, and cited unit conversion factors).
  - `docs/REFERENCE_SOURCES.md` (human-readable citation registry + 22-test coverage table).
  - `docs/reference_review.csv` (one row per entry with `test`, `entry_type`, `canonical_unit`, `population`, `value_or_range`, `inclusive`, `source_name`, `url`, `location`, `access_date`, `caveats`, `reviewer_decision`, `reviewer_comment`).
- **Required fields per entry:**
  - `test` (`canonical_name`), `canonical_unit`, `population` (`age_min`, `age_max`, `sex`), `value_or_range`, `entry_type` (`fallback_range` or `critical_value`), `inclusive` (for critical entries), `source_name`, `url` (**must be actually opened during the session**), `location` (section, table, or page), `access_date`, and `caveats` (method, fasting, pregnancy).
- **Source & Verification Policy:**
  - Prefer authoritative sources: WHO, ICMR (and other Indian national sources), ADA, professional society guidelines, MedlinePlus/NIH, established hospital laboratory references. Note that critical-value lists differ between institutions; record whose list each value comes from.
  - Rows whose source URL cannot be opened or do not show the number on the opened page are marked `UNVERIFIED` and **excluded** from `clinical_ranges.yaml`. Never fill numbers from memory; if nothing is found, write `"none found"`.
  - Do not copy long passages — record numbers and cite only.
- **Medical Review Gate:**
  - Mark clearly in `data/reference/clinical_ranges.yaml`, `docs/REFERENCE_SOURCES.md`, and `docs/reference_review.csv`: **"Requires review by a doctor or medical student before Phase 5."**

---

## 3. Config vs. Code Separation

- All critical thresholds and fallback ranges live in YAML config files (never hardcoded in Python):
  - **Synthetic fixture evaluation:** Engine points at `configs/synthetic_ranges.yaml` (test fixtures only).
  - **Real / production use:** Engine points at `data/reference/clinical_ranges.yaml` (cited clinical sources only).

---

## 4. Evaluation Plan (`dev` and `validation` ONLY — `test` Split Untouched)

1. **Unit Tests (`tests/test_rules.py`):**
   - Test every boundary case (`"x - y"`, `"x-y"`, `"<=x"`, `">=x"`, `"up to x"` inclusive; `"<x"` and `">x"` exclusive where `value == x` is `high`/`low`), `"Negative"` -> `needs_verification`, range sanity check (`low >= high`, non-overlapping printed range -> `range_inconsistent`), unit mismatch across printed/fallback/critical tables, cited unit conversion, missing `age`/`sex` on fallback, missing critical entry never flagged critical, and abstention with `possible_critical=true`.
2. **Rules-Only Evaluation (Ground-Truth Inputs):**
   - Run the rules engine on ground-truth extracted `(test_name, value, unit, printed_reference_range)` from `dev` (30 reports) and `validation` (30 reports) against synthetic ground-truth `flag`.
   - **Reporting rule:** Report this metric strictly as **"implementation correctness against fixtures"**, never as clinical accuracy.
   - **Phase 5 plan:** Plan a clinician-labelled case set of 30 to 50 cases for Phase 5 to evaluate clinical accuracy, including a **critical-value sensitivity analysis** (`arup_critical_2026` only, `umich_mlabs_2025` only, and `union`) on the clinician-labelled case set (not on synthetic data).
3. **End-to-End Evaluation with Frozen Parser (`parser-frozen-phase2`):**
   - Run frozen Phase 2 OCR + parser + Phase 3 rules engine on `dev` (30 reports) and `validation` (30 reports) using cached OCR outputs.
   - **Metrics (computed by script):** `status_accuracy`, `critical_recall`, and `silent_miss_rate` (share of truly critical values that were neither flagged critical nor `needs_verification`).
4. **Read-Only Failure Analysis on Frozen Parser Outputs:**
   - Inspect `dev` and `validation` cases where the frozen parser missed fields or produced `None`/wrong units to verify safe `needs_verification` abstention. **No parser changes.**

---

## 5. Measurable Done Criteria, Risks & Step Order

- **Done when:**
  1. Cited reference table `data/reference/clinical_ranges.yaml`, `docs/REFERENCE_SOURCES.md`, and `docs/reference_review.csv` created with all URLs verified open.
  2. `src/rules/` implemented (`engine.py`, `range_parser.py`, `evaluate.py`), using config-driven thresholds and Phase 2 confidence/abstention.
  3. `tests/test_rules.py` passes all unit tests (including every boundary case).
  4. Rules-only ("implementation correctness against fixtures") and end-to-end (`dev` + `validation`) metrics computed by script and logged.
- **Risks:**
  - Reference ranges vary by lab, age, sex, and assay method (mitigated by printed-range-first and age/sex-required fallback).
  - Critical-value thresholds differ across institutions (mitigated by recording the exact institution/source per entry).
  - Synthetic ground-truth flags are fixture-derived (`configs/synthetic_ranges.yaml`) and not clinically validated.
- **Small-Step Order:**
  1. Source verification & `data/reference/clinical_ranges.yaml` + `docs/REFERENCE_SOURCES.md` + `docs/reference_review.csv`.
  2. `src/rules/range_parser.py` + `src/rules/engine.py` + `tests/test_rules.py`.
  3. `src/rules/evaluate.py` + read-only failure analysis on `dev` & `validation`.

---

## 6. Known Limitations (Observed on `dev` and `validation`, No Parser Changes)
- **(a) Frozen parser WBC/platelet unit mismatch:** The frozen Phase 2 parser (`src/ocr/parser.py`) leaves WBC and platelet printed ranges in `cells/cumm` while scaling the extracted `value` to `10^3/uL`, causing `range_inconsistent` abstentions (`9` on `dev`, `10` on `validation`). *Parser v2 item: carry the unit alongside the printed range.*
- **(b) Header token read as unit:** On distorted `val` report `syn_0008`, a header word (`"Pathology"`) was OCR'd as the unit and the rules engine abstained safely (`unit_mismatch_no_cited_factor`).
