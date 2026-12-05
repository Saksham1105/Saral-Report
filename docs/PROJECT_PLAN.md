# Project Plan

**Project:** Medical Report Simplifier (Explanation Aid — NOT a diagnostic tool)  
**Scope:** Output language: Hindi. Marathi and other Indian languages are future work. Covers 5–6 test types (CBC, lipid, thyroid, LFT, KFT, blood sugar).  
**Current Phase:** Phase 6 Demo (offline upload-to-Hindi-report flow implemented; formal evaluation, user study, and paper remain)

## Phases

| Phase | Work | Done when |
| --- | --- | --- |
| 0 | Skeleton, config, git, environment | `python train.py --max-samples 5` runs on CPU |
| 1 | Dataset search and synthetic report generator | `data/DATASETS.md` reviewed by user; 50 synthetic reports exist |
| 2 | OCR and structured extraction | Field-level F1 measured on a test set, logged |
| 3 | Rules engine (normal/high/low, critical) | Unit tests pass against cited reference ranges |
| 4 | Hindi explanation generation | Dev/validation outputs generated; held-out final run pending |
| 5 | Safety layer and before/after evaluation | Human-reviewed hallucination and unsafe-advice rates logged |
| 6 | Streamlit demo, user study, paper | Demo runs end to end; user study and paper remain pending |

## Phase 1 Design Decisions & Amendments

1. **Reference-range precedence:** The rules engine uses the reference range printed on the report first; it falls back to a cited source in `data/reference/` (name, URL, date) only if none is printed.
2. **Synthetic report formatting & disclaimer:** Synthetic report range cells show normal-looking ranges. Synthetic status is recorded in the ground-truth JSON as `ranges_are_synthetic: true`, and each report has a small footer `"SYNTHETIC SAMPLE - NOT A REAL REPORT"`. The disclaimer text never replaces a range.
3. **Synthetic range fixtures:** Synthetic range values live in `configs/synthetic_ranges.yaml`, labelled as test fixtures, not clinical reference. The cited clinical reference table is built in Phase 3.
4. **Dev / Test split:** The 50 reports are split into 30 `dev` and 20 held-out `test` with a fixed seed, recorded in `manifest.json`. Tuning uses `dev` only; the `test` set is never used for tuning.
5. **Determinism, git policy, and `--count`:** Generation is deterministic (same seed produces identical files). Commit the generator, configs, `manifest.json` (with file hashes), and 3 sample reports (with a `.gitignore` exception if needed). The 50 generated files stay out of git. The generator supports `--count` so the set can grow to 100–200 later.
6. **Pre-generator dependency verification:** Before writing the generator, name the libraries and fonts it will use, verify each exists in the environment, and pin them. No guessing.
