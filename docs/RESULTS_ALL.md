# Aggregated Experimental Results (`docs/RESULTS_ALL.md`)

Generated automatically by `src/summarize_all.py` from `experiments/results.csv`, `experiments/*/metrics.json`, and cached Phase 4 outputs. Every row cites its `run_id` and `git_commit`.

---

## 1. Phase 2: OCR & Structured Extraction (Frozen Parser)

| Split | Run ID | Git Commit | N | Tuple F1 | Tuple F1 95% CI | Seen Layouts F1 | Unseen `layout_e` F1 | Note |
| --- | --- | --- | ---: | ---: | --- | ---: | ---: | --- |
| dev (strict) | `phase2b_strict_dev_20261129T083656Z` | `f278a60` | 30 | 1.0000 | [1.0000, 1.0000] | 1.0000 | n/a | development set (parser tuned on this set; not a result) |
| validation (strict) | `phase2b_strict_val_20261129T083713Z` | `f278a60` | 30 | 0.9589 | [0.8837, 1.0000] | 0.9589 | n/a | seen layouts only |
| test (final) | `phase2_final_20261129T091747Z` | `a1711c1` | 20 | 0.7222 | [0.5313, 0.8889] | 0.9905 | 0.0000 | held-out final evaluation |

---

## 2. Phase 3: Clinical Rules Engine

| Mode & Split | Run ID | Git Commit | N | Coverage | Wrong-Answer Rate | False Reassurance | Silent Misses | Critical Items | Note |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| rules-only (dev) | `phase3_rulesonly_20261129T132338Z` | `2f4c138` | 30 | 1.0000 | 0.0000 | 0 | 0 | 6 | development set (parser tuned on this set; not a result) |
| rules-only (val) | `phase3_rulesonly_val_20261129T132343Z` | `2f4c138` | 30 | 1.0000 | 0.0000 | 0 | 0 | 6 | validation set |
| end-to-end (dev) | `phase3_endtoend_20261129T132346Z` | `2f4c138` | 30 | 0.9182 | 0.0000 | 0 | 0 | 6 | development set (parser tuned on this set; not a result) |
| end-to-end (val) | `phase3_endtoend_val_20261129T132350Z` | `2f4c138` | 30 | 0.8636 | 0.0000 | 0 | 0 | 6 | validation set |

---

## 3. Phase 4: Hindi Explanation Generation (`dev` & `validation` Only)

| Mode, Model & Split | Run ID | Git Commit | Reports Covered | Faithfulness Pass (Raw) | Faithfulness Pass (Updated) | Unverifiable | Unsafe Content | Fallback Rate | Note |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Mode B offline (`none (templates only)`, dev) | `phase4_dev_20261130T101639Z` | `fa4f84c` | 30 | 30 | 30 | 0 | 0 | n/a (no LLM) | development set (parser tuned on this set; not a result) |
| Mode B offline (`none (templates only)`, val) | `phase4_validation_20261130T101643Z` | `fa4f84c` | 30 | 30 | 30 | 0 | 0 | n/a (no LLM) | validation set |
| Mode A (`gemini-3.5-flash-lite`, dev) | `phase4_dev_20261130T101729Z` | `fa4f84c` | 30 | 3 | 25 | 0 | 0 | 0.0000 | development set (parser tuned on this set; not a result) |
| Mode A (`gemini-3.5-flash-lite`, val) | `phase4_validation_20261130T101932Z` | `fa4f84c` | 30 | 1 | 26 | 0 | 0 | 0.0000 | validation set |
| Mode B (`gemini-3.5-flash-lite`, dev) | `phase4_dev_20261130T102136Z` | `fa4f84c` | 30 | 30 | 30 | 0 | 0 | 0.0000 | development set (parser tuned on this set; not a result) |
| Mode B (`gemini-3.5-flash-lite`, val) | `phase4_validation_20261130T102213Z` | `fa4f84c` | 30 | 30 | 30 | 0 | 0 | 0.0000 | validation set |

---

## 4. Notes & Limitations

- **Checker update transparency:** `check_faithfulness` was updated after observing the initial Mode A results (where markdown list markers `1.`–`4.` caused `27/30` dev and `29/30` validation false failures). No LLM outputs were regenerated; both raw and updated counts are reported above.
- **Mode B faithfulness holds by construction:** Numeric values, units, ranges, and statuses in Mode B are inserted deterministically by Python code, so Mode B's `30/30` faithfulness is a property of the template architecture rather than evidence of LLM quality.
- **Unsafe-content detector unvalidated:** `unsafe_count=0` is not safety evidence until the lexicon detector (`configs/explain.yaml`) is validated against human-labelled outputs (`docs/CHECKER_AUDIT.csv`).
- **Single LLM & prompt version:** Phase 4 LLM runs used one model (`gemini-3.5-flash-lite`, free tier) and one Mode A prompt (`prompts/baseline_hi_v1.txt`).
- **No human evaluation or user study yet:** Native Hindi speaker and clinician reviews of `docs/hindi_review.csv` and `docs/CHECKER_AUDIT.csv`, plus readability/user studies, remain pending.
- **Synthetic data only:** All evaluations use synthetic lab reports (`data/processed/synthetic/`, `data/processed/synthetic_val/`); no real patient reports have been evaluated (`data/DATASETS.md`, `AGENTS.md`).
- **Small critical-item sample size:** Each split contains only `6` critical items (`phase3_rulesonly_*` `total_critical=6`), too few for strong statistical claims; a larger set and clinician-labelled case set are planned before Phase 5 (`docs/PHASE4_PLAN.md`).
- **Frozen-parser unit limitation:** The frozen Phase 2 parser (`parser-frozen-phase2`, `a1711c1`) normalizes `10^3/uL` / `10^6/uL` values while `printed_reference_range` can remain in `cells/cumm` (`4000 - 11000`), triggering `range_inconsistent` abstentions in Phase 3 (`docs/RESULTS_PHASE2.md`, `src/rules/engine.py`).
- **Reference table development-only:** `data/reference/clinical_ranges.yaml` is marked development-only (`docs/REFERENCE_SOURCES.md`), with `terms_status` and clinician review pending before Phase 5.
- **Unseen layout failure:** On the held-out `test` split (`phase2_final_20261129T091747Z`), unseen `layout_e` scored `0.0000` tuple F1 (`seen_layouts` `0.9905`; `docs/RESULTS_PHASE2.md`, `docs/PHASE2_LOG.md`).
