# Progress Log

**Current Phase:** Phase 6 Demo (upload, Hindi explanation, PDF export, and copy-to-share flow implemented; evaluation/user study/paper remain)

## Phase Status

| Phase | Status | Notes |
| --- | --- | --- |
| 0 | Done | Skeleton (`src/utils.py`, `train.py`), `configs/baseline.yaml`, `README.md`, `.env.example`, `tests/test_utils.py`, `experiments/results.csv`, and CPU smoke test (`python train.py --max-samples 5`) + `pytest` verified. |
| 1 | Done | `data/DATASETS.md` verified & reviewed; SIL OFL fonts downloaded to `assets/fonts/`; `src/synthetic/` generated 50 deterministic reports (30 `dev` / 20 `test`) with `manifest.json` and 3 sample PNG+JSON pairs in `docs/samples/`; `pytest` (6 passed). Devanagari header removed from `layout_b` (`0c98417`). |
| 2 | Done | Frozen at `parser-frozen-phase2` (`a1711c1`). Strict exact scoring (`pytest` 16 passed); `dev` (`n=30`) tuple F1 = `1.0`, `val` (`n=30`) tuple F1 = `0.9589`, `test` (`n=20`, `--final`) tuple F1 = `0.7222` (seen layouts `0.9905`, unseen `layout_e` `0.0`). Results in `docs/RESULTS_PHASE2.md` and `docs/PHASE2_LOG.md`. |
| 3 | Done | Development-only reference table (`data/reference/clinical_ranges.yaml`) + `docs/REFERENCE_SOURCES.md` (`terms_status` documented); `src/rules/` (`range_parser.py`, `engine.py`, `evaluate.py`), `configs/rules.yaml`, `tests/test_rules.py` (`pytest` 40 passed); `dev` & `val` rules-only/end-to-end evaluations logged (`critical_recall=1.0`, `silent_miss_rate=0.0`). |
| 4 | Implemented | Hindi template/LLM paths and dev/validation runs exist; held-out Phase 4 final run remains locked/pending. |
| 5 | Not Started | Human checker audit, clinician review, and before/after safety evaluation remain. |
| 6 | Demo implemented | Streamlit upload-to-Hindi flow, PDF download, copyable share text, and Docker packaging are implemented; Docker build and user study are not yet verified/completed. |

## Task Log

### 2026-11-28 — Phase 0: Initialize rules, plan, progress log, and git
- Created/updated `AGENTS.md` with full project rules.
- Created `docs/PROJECT_PLAN.md` and `docs/PROGRESS.md`.
- Created `.gitignore` and initialized git with the first commit (`ea0f6b4`).

### 2026-11-28 — Phase 0: Narrow `.gitignore` rules
- Narrowed `.gitignore` patterns to `.env`, `.env.*`, `!.env.example`, `*.key`, `*.pem`, `secrets.json`, `token.txt`, `data/patient_records/`, and `checkpoints/` (`e828052`).

### 2026-11-28 — Phase 0: Skeleton, config, placeholder `train.py`, tests
- Updated `docs/PROJECT_PLAN.md` with second language: Marathi.
- Added `configs/baseline.yaml` (hyperparameters marked `placeholder, not tuned`), `src/utils.py`, `train.py`, `tests/test_utils.py`, `README.md`, `.env.example`, and `pytest==8.3.5` in `requirements.txt`.
- Ran `python train.py --max-samples 5` on CPU (`[PLACEHOLDER]` step, archived resolved config to `experiments/phase0_smoke_20261128T074113Z/config.json`, logged `run_type=smoke` row to `experiments/results.csv`).
- Ran `pytest -v` (3 passed).

### 2026-11-28 — Phase 0: Add `git_dirty` column & audit `requirements.txt`
- Added `git_dirty` column to `RESULTS_COLUMNS` in `src/utils.py`, `train.py`, `experiments/results.csv`, and `tests/test_utils.py`.
- Ran `pytest -v` (4 passed).
- Audited `requirements.txt` (proposal presented to user; no packages deleted).

### 2026-11-28 — Phase 1: Trim requirements, plan amendments, and dataset search
- Trimmed `requirements.txt` to 28 top-level pinned packages and saved full freeze as `requirements-lock.txt` (`0b53a41`).
- Added Phase 1 design decisions & amendments to `docs/PROJECT_PLAN.md` (`8e5a6ac`).
- Searched and verified candidate datasets in `data/DATASETS.md` (no files downloaded).
- Updated `data/DATASETS.md` with intended-use notes, gap statement/limitation, MedlinePlus reuse note, and license confirmation status.
- Designed the Phase 1 synthetic report generator in `docs/SYNTHETIC_DESIGN.md` (awaiting user approval before coding).

### 2026-11-28 — Phase 1: Design amendments & synthetic report generator
- Amended `docs/SYNTHETIC_DESIGN.md` and downloaded open-license SIL OFL fonts (`Liberation Sans/Serif/Mono`, `Noto Sans Devanagari`) into `assets/fonts/` with license files and SHA-256 hashes (`e63e367`).
- Implemented `src/synthetic/` (`generate.py`, `layouts.py`, `distort.py`), `configs/synthetic.yaml`, `configs/synthetic_ranges.yaml`, and `tests/test_synthetic.py`.
- Generated 50 deterministic reports into `data/processed/synthetic/` (kept out of git via `.gitignore`, committing `manifest.json` and 3 sample PNG+JSON pairs in `docs/samples/`).
- Verified full 50-report determinism (`manifest.json` SHA-256 identical across two runs) and `pytest -v` (6 passed).

### 2026-11-28 — Phase 1 Review: Devanagari check & Phase 2 plan
- Ran `PIL.features.check('raqm')` (`False` on Pillow `12.3.0`) and rendered `docs/samples/devanagari_check.png`.
- Added Phase 2+ split discipline rule to `AGENTS.md`.
- Drafted `docs/PHASE2_PLAN.md` (awaiting user approval before coding).

### 2026-11-29 — Phase 2a: Baseline PaddleOCR (`enable_mkldnn=False`) & Parser v1
- Removed Devanagari header from `layout_b` and regenerated 50 reports (`0c98417`).
- Recorded OCR engine decision in `docs/PHASE2_PLAN.md` (`8ec63bd`): `PaddleOCR(..., enable_mkldnn=False)` resolved the Windows CPU oneDNN/PIR `NotImplementedError`.
- Implemented `src/ocr/` (`base.py`, `paddle_engine.py`, `parser.py`, `evaluate.py`), `configs/ocr.yaml`, and `tests/test_ocr.py`.
- Ran `pytest -v` (9 passed) and evaluated the 30 `dev` reports (`phase2_dev_20261129T072310Z`): tuple F1 = `0.7489`, mean OCR time = `26.3908s`/report.

### 2026-11-29 — Phase 2: OCR cache, error classification, clean baseline & Phase 2b fix plan
- Added disk OCR cache (`src/ocr/cache.py`, `experiments/cache/` gitignored), deterministic error cause classification (`ocr_miss`, `parser_miss`, `alias_miss`, `normalization_error`, `other`), and `docs/RESULTS_SCHEMA.md` (`c967689`, `pytest` 11 passed).
- Re-ran clean-tree baseline (`phase2_dev_baseline_20261129T074410Z`): `git_dirty=false`, `git_commit=c967689`, `tuple_f1=0.7489` (exact match), `mean_ocr_sec=24.8232`, error causes: `parser_miss=28`, `normalization_error=2`, `other=2`.
- Added prioritized Phase 2b fix plan to `docs/PHASE2_PLAN.md`.

### 2026-11-29 — Phase 2b: Schema rename, 4 parser fixes, and validation check
- Renamed `ocr_field_f1` to `ocr_tuple_f1` across `experiments/results.csv`, `src/utils.py`, `src/ocr/evaluate.py`, `tests/test_utils.py`, and `docs/RESULTS_SCHEMA.md` (`e992116`).
- Applied 4 general parser fixes one commit/experiment at a time on cached `dev` (`n=30`):
  - Fix 1 (multi-line `Ref Range:`): `tuple` F1 `0.7489 -> 0.9406` (`0` regressions).
  - Fix 2 (rotated block attachment): `tuple` F1 `0.9406 -> 0.9640` (`0` regressions).
  - Fix 3 (`I`/`l`/`1` unit normalization): `tuple` F1 `0.9640 -> 0.9820` (`0` regressions).
  - Fix 4 (ignore panel/metadata headers): `tuple` F1 `0.9820 -> 1.0` (`0` regressions, `0` errors).
- Deferred preprocessing ablations (`ocr_miss = 0` on synthetic `dev`).
- Generated 30-report validation set (`data/processed/synthetic_val/`, `seed=101`, seen layouts only) and ran frozen parser (`phase2b_val_20261129T083139Z`): `tuple` F1 = `0.9589` (`clean` = `1.0`, `distorted` = `0.8941`). Held-out `test` split untouched (`--final` not run).

### 2026-11-29 — Phase 2: Freeze, final evaluation, and results
- Removed numeric scoring tolerance in `src/ocr/evaluate.py` (`pytest` 16 passed) and re-ran strict `dev` (`1.0`) and `val` (`0.9589`) from cache (`a1711c1`).
- Tagged `parser-frozen-phase2` (`a1711c1`), added freeze rule to `AGENTS.md`, and ran `--split test --final` once (`phase2_final_20261129T091747Z`, `n=20`): overall tuple F1 = `0.7222` (seen layouts `0.9905`, unseen `layout_e` `0.0`).
- Generated `docs/RESULTS_PHASE2.md` via `src/ocr/summarize_results.py` and logged all 41 test errors in `docs/PHASE2_LOG.md`.

### 2026-11-29 — Phase 3: Plan amendments & cited reference sources
- Amended `docs/PHASE3_PLAN.md` (`982b4fe`).
- Built `data/reference/clinical_ranges.yaml`, `docs/REFERENCE_SOURCES.md`, and `docs/reference_review.csv` from 19 directly opened URLs (`MedlinePlus/NIH` fallback ranges for `21/22` tests; `ARUP Laboratories` critical values for `8/22` tests). Marked as requiring medical review before Phase 5. No `src/rules` code written yet.
- Completed second verification pass (`docs/reference_verification.md`): removed BUN range from `blood_urea` (`20/22` fallback coverage), cross-checked all `8` critical values against UMich MLabs (`2025-07-31`) and added differing UMich entries, added `kind` (`reference_interval`/`guideline_target`) and `inferred from generic glucose entry` tags, saved local `data/reference/evidence/evidence_log.csv` (gitignored), and added Limitations to `docs/REFERENCE_SOURCES.md`.

### 2026-11-29 — Phase 3: Terms status, rules engine, and dev/val evaluation
- Documented `terms_status` (`restricted`/`permissive`/`unknown`) and `distribution: development only` (`8cef434`), and recorded adult-only + critical `union` decisions in `docs/PHASE3_PLAN.md` (`fc663b9`).
- Implemented `configs/rules.yaml`, `src/rules/` (`range_parser.py`, `engine.py`, `evaluate.py`), and `tests/test_rules.py` (`40` passed in `pytest`).
- Evaluated `rules-only` and `end-to-end` (cached frozen parser) on `dev` (`n=30`) and `val` (`n=30`): `critical_recall=1.0`, `silent_miss_rate=0.0` across all 4 runs (`test` split untouched).

### 2026-11-29 — Scope change, Phase 3 fixes, and Phase 4 plan
- Updated scope to Hindi only (Marathi deferred as future work) across `docs/PROJECT_PLAN.md`, `README.md`, `AGENTS.md`, `configs/baseline.yaml`, and `tests/test_utils.py` (`6335dd1`).
- Added `configs/unit_conversions.yaml` (definitional basis), scoped `is_git_dirty()` to code/configs/tests/requirements, added `coverage`, `accuracy_on_answered`, `wrong_answer_rate`, `false_reassurance_count` and migrated `experiments/results.csv` (`27cd237`, `pytest` 42 passed).
- Re-ran clean-tree `dev` and `val` evaluations (`git_dirty=false`): `rules-only` achieved `status_accuracy=1.0` (`0` mismatches) on both `dev` and `val`; `end-to-end` achieved `accuracy_on_answered=1.0`, `wrong_answer_rate=0.0`, `silent_miss_rate=0.0`.
- Wrote `docs/PHASE4_PLAN.md` (plan only, no code or API calls).

### 2026-11-30 — Phase 4: Quota-aware retry, shared per-test cache, resilient runner
- Updated `src/explain/llm_client.py` to retry 429/503 only when suggested wait <= 120s and fail immediately with "daily quota exhausted" and reset time on daily quota or retry delay > 120s.
- Updated `src/explain/generator.py` so Mode B LLM inputs depend only on `(test_name_canonical, glossary_entry, prompt_version, model_id)` (shared per-test cache across all reports).
- Updated `src/explain/run.py` to write `progress.json` and partial `outputs_*.json` on every report and on abort, resuming from cache on re-run.
- Added mocked tests for all three in `tests/test_explain.py` (`pytest -v`: 61 passed).
- Smoke test (`--mode both --split dev --max-samples 3`) resumed from cache (`calls_cached=1` for Mode A report 1) and aborted on `503 UNAVAILABLE` (`This model is currently experiencing high demand. Spikes in demand are usually temporary. Please try again later.`) after 6 attempts in `phase4_dev_20261130T094034Z`; `progress.json` (`status=aborted`, `calls_remaining=12`) saved. Smoke test pending model availability.

### 2026-11-30 — Phase 4: Offline Mode B, Hindi review sheet, model comparison
- Added `--no-llm` Mode B (`source_mode="glossary_fallback"`, `model_name="none (templates only)"`), `check_card_schema`, and `experiments/results.csv` logging (`cb09237`).
- Ran offline `--no-llm` Mode B on `dev` (`n=30`, `phase4_dev_20261130T095211Z`) and `validation` (`n=30`, `phase4_validation_20261130T095220Z`) with clean tree (`git_dirty=false`): `faithfulness_pass=25`, `faithfulness_fail=5` (all 5 due to `hba1c` glossary `"2 से 3 महीनों"`), `faithfulness_unverifiable=0`, `unsafe_count=0`, `card_schema_pass=30` on both splits.
- Created `docs/hindi_review.csv` (`draft_unreviewed`) with all 22 glossary entries, templates, status labels, and checker lexicons with English back-translations.
- Verified thinking tokens are billed as output tokens (`$0.388434` paid-tier estimate for 102 calls including thinking tokens vs `$0.038842` without); tested 3 candidate models (`gemini-3.5-flash-lite` succeeded in `1.21s`; `gemini-3.6-flash` and `gemini-4-hydrogen` returned `503 UNAVAILABLE`). Awaiting user decision on `model_id` / `thinking_level` in `configs/explain.yaml`.

### 2026-11-30 — Phase 4 & 6: Model switch, baseline runs, offline pipeline, Streamlit demo, aggregated results
- **Part A (`fa4f84c`):** Switched `configs/explain.yaml` to `gemini-3.5-flash-lite` (`thinking_level: minimal`, `max_output_tokens: 2048`), added answer-only extraction (ignoring `thought=True` parts and rejecting `MAX_TOKENS`/empty), moved 9 old `gemini-3.8-flash` cache files to `experiments/llm_cache/_discarded/`, rewrote `hba1c` glossary without digits/number words, added `display_names_en` and `range_note_hi`. Re-running `--no-llm` Mode B on `dev` (`30`) and `validation` (`30`) achieved `faithfulness_pass=30, faithfulness_fail=0` on both splits.
- **Part B (`c0796b4`):** Ran real-API smoke test (`phase4_dev_20261130T101653Z`, `14` calls, `0` retries) and full `dev` (`n=30`) + `validation` (`n=30`) runs for Mode A (`faithfulness_pass=3/30` dev, `1/30` val; `unsafe=0`) and Mode B (`22` shared LLM calls total; `faithfulness_pass=30/30` dev & val, `fallback_rate=0.0`, `unsafe=0`, `card_schema_pass=30/30`).
- **Part C (`9f20d85`):** Implemented offline-first `src/pipeline.py` (OCR -> frozen parser -> rules engine -> Mode B Hindi cards) and `app/streamlit_app.py` (with draft-unreviewed banner, sample selector, temp-file upload cleanup, and zero LLM/network imports in templates mode).
- **Part D:** Added `src/summarize_all.py` generating `docs/RESULTS_ALL.md` from `experiments/results.csv` and `experiments/*/metrics.json`.

### 2026-11-30 — Phase 6: Demo upload validation, error handling, and Docker packaging
- Updated `app/streamlit_app.py` with `validate_uploaded_image` (`.png`/`.jpg`/`.jpeg`, `<= 10 MB`, `Pillow` verification), `try/except` error handling around `run_pipeline`, guaranteed temporary-file cleanup, and `सत्यापन आवश्यक` notices for empty or uncertain extractions.
- Added `Dockerfile`, `.dockerignore`, and `requirements-demo.txt` (excluding `.env`, secrets, private/raw/generated data, caches, and `venv/`).
- Added upload-validation unit tests in `tests/test_pipeline_and_app.py`; ran `venv\Scripts\python.exe -m pytest -v` (`71 passed in 20.58s`).
- Updated `README.md` and `docs/DEMO_GUIDE.md` with Windows PowerShell and Docker commands.
- Docker check: `Docker 29.8.2` is available, `python:3.10-slim` pulled, and `apt-get` system libraries installed, but `docker build` timed out downloading large Python wheels (`opencv-contrib-python`, `paddlepaddle`, `torch+cpu`) over the current network (~220 KB/s) and was not completed/started.

### 2026-11-30 — Phase 6: Examiner-facing report UI and export
- Reworked `app/streamlit_app.py` into a clean Hindi-first upload/sample flow with instructions, image preview, local processing status, uncertainty notices, readable result cards, and an expandable extraction detail table.
- Added `src/report_export.py` for a Hindi PDF download and copyable share text; added pinned `fpdf2`/`uharfbuzz` dependencies and bundled the existing Noto Devanagari and Liberation Sans fonts with their licenses. Lazy-loaded PyTorch in utility functions so inference can import without PyTorch; training helpers still import it when called.
- Added Streamlit static font configuration and updated Docker font inclusion; corrected the documentation to explain that first-run OCR may download its model files, while report explanation itself uses no LLM/API.
- Updated project phase status and added PDF/share guidance to the demo walkthrough.
- Verified `src.pipeline` imports with `torch_imported=False`; rendered a sample Hindi PDF via PDFium and visually confirmed the Devanagari and mixed Latin result fields. Streamlit `AppTest` processed the cached synthetic sample with `0` exceptions and exposed the PDF download button.
- Full test suite: `73 passed in 26.01s`.
- Docker CLI and daemon are available. Attempted `docker build -t medical-report-simplifier-demo .`; the build stalled during pip wheel downloads with no further output and was stopped. Docker image build/start remains unverified.

### 2026-12-05 — Phase 6: Readability and Hindi/Hinglish interface
- Improved Hindi typography, line spacing, contrast, upload controls, and PDF download button styling in `app/streamlit_app.py` after browser review of the demo.
- Added an interface language selector for Hindi and Roman-script Hinglish. Navigation, instructions, and controls follow the selection; extracted values, safety statuses, medical explanations, and PDF/share report content remain Hindi.
- Verified both interface modes in the browser and ran the bundled synthetic sample in Hinglish mode. The app rendered four test cards and showed PDF/share controls; WBC and platelet cards displayed source-verification warnings because the sample's printed values/ranges use a different scale than the normalized values. This sample-data issue remains open.
- Ran `venv\Scripts\python.exe -m pytest -q`: `73 passed in 14.80s`.
- Docker build remains unverified; no Docker configuration was changed in this task.

### 2026-12-05 — Phase 6: Synthetic examiner sample pack and handoff prep
- Generated 10 separate synthetic, seen-layout, `dev`-only PNG reports with JSON sidecars and manifest under `sample data to test/` (seed `7305`); covers six supported panels and does not touch the frozen 50-report dev/test data or final evaluation.
- Updated the Streamlit demo to load those samples and show five image previews; added Hindi/Hinglish privacy copy and the “Developed by Tech Bros” credit.
- Added a human-review checklist PDF from the existing Hindi review CSV and cited project review notes. It explicitly remains pending review.
- Updated README and demo guide. Dockerfile copies the sample pack into the image. Docker rebuild/browser verification for this update is pending.
- First uncached end-to-end smoke run exposed an OCR config shape mismatch in `src/pipeline.py`; updated the demo pipeline to read the actual top-level `lang` and `enable_mkldnn` keys (no parser changes). A fresh generated KFT sample then completed with 4 extracted rows/cards, faithfulness `pass`, unsafe `false`, and schema `pass`; one card was correctly flagged critical by the synthetic fixture.
- Re-ran the full existing suite after the pipeline fix: `73 passed in 14.62s`. Docker rebuild remains unverified.
- Added `docs/MODEL_READINESS.md` to distinguish pretrained OCR inference from project training; added the pinned PDF/font-shaping dependencies to `requirements-demo.txt` after Docker review found they were missing.
- Docker runtime check initially showed Streamlit could not import `src` even though the package was present. Added `PYTHONPATH=/app` to the image, rebuilt successfully, and verified the container can import `src.pipeline`, `fpdf`, and `uharfbuzz`.
- Started `saral-report-demo` on `http://127.0.0.1:8504/`; HTTP returned `200`, the browser rendered the Hindi/Hinglish UI and five-image sample gallery, and the UI generated cards/PDF/share content for `syn_0001.png`. A separate container pipeline smoke run on `syn_0005.png` returned 4 cards with faithfulness `pass`, unsafe `false`, schema `pass`.
- Browser mobile viewport check at 375 px had no horizontal document overflow (`documentElement.scrollWidth == innerWidth == 375`). The Docker container is left running for the demo. The selected CBC example emits verification warnings for mismatched printed and normalized WBC/platelet scales; this is a known synthetic sample limitation.
- Restricted the local Docker port mapping to loopback (`127.0.0.1`) in the guide and live container to keep the demo off the local network by default.

### 2026-12-05 — Phase 6: Examiner UI refresh
- Redesigned the Streamlit interface with a clinic-inspired palette, stronger brand/header hierarchy, compact workflow panel, clearer upload/sample workspace, restrained notices, structured result cards, and responsive styling. Hindi/Hinglish copy and all existing upload, safety, PDF, share, and privacy behaviors remain available.
- Made the upload/sample radio use stable internal values so changing interface language preserves the current selection.
- Removed the requested `.agents/` directory from this handoff folder and updated `AGENTS.md` so its skill guidance no longer assumes the directory exists.
- AppTest verification: no exceptions, all 10 synthetic samples appear, and the sample selection remains selected after switching to Hinglish. Browser desktop/mobile visual checks and Docker rebuild completed successfully; see verification entry below.

### 2026-12-05 — Phase 6: UI refresh verification
- Refreshed the Streamlit demo with a responsive clinic-style interface, clearer upload guidance, Hindi/Hinglish interface selection, sample gallery, output cards, PDF/share options, privacy notice, and Tech Bros credit.
- Removed the handoff folder's .agents directory as requested.
- Verified AppTest (0 exceptions, 10 sample options, selection preserved after interface-language switch); selected tests: 4 passed, 3 deselected.
- Built and ran Docker image locally; HTTP 200 at http://127.0.0.1:8504/. Browser confirmed synthetic sample syn_0001.png produces Hindi result cards, verification notices, disclaimer, PDF control and share text.
- Desktop and mobile layouts visually checked. Model accuracy and clinical validation remain out of scope for this demo refresh.

### 2026-12-05 - GitHub handoff
- Published the prepared handoff project to https://github.com/Saksham1105/Saral-Report on main. Preserved the repository MIT license and kept the project README as the repository README.
- Included the requested human review checklist PDF; verified its extracted content is a review checklist, not a patient report. The .env file is absent and .env.example contains empty placeholders.
- Verified the remote main branch and confirmed 120 tracked project paths.

### 2026-12-05 - Streamlit deployment dependency cleanup
- Changed the root `requirements.txt` to include only `requirements-demo.txt`, which is the runtime set already used by Docker.
- Preserved the previous full pinned package list in `requirements-research.txt` for research, training, and the complete test suite; clarified both install paths in README.
- The failed deployment used Python 3.14, for which `paddlepaddle==3.3.1` has no wheel. The README now says to select Python 3.12 in Streamlit Community Cloud Advanced settings when creating the app.
- Verified the root demo requirements with a successful `pip install --dry-run --ignore-installed -r requirements.txt` on local Python 3.10. Streamlit Cloud redeployment remains pending and must be checked on the newly created app.

### 2026-12-05 - Streamlit Cloud import path fix
- The Python 3.12 deployment installed all demo dependencies, but Streamlit ran `app/streamlit_app.py` without the repository root on `sys.path`, so importing `src.pipeline` failed.
- Added a startup bootstrap that inserts the repository root into `sys.path`, sets it as the working directory for relative config/font paths, and resolves the synthetic sample folder from that root.
- Started Streamlit from the `app/` directory with no `PYTHONPATH` override; the health endpoint returned `HTTP 200 ok`. The Streamlit Cloud redeployment must still be retried.

### 2026-12-05 - Report processing error diagnostics
- Confirmed the displayed Hindi/Hinglish processing message is a generic fallback and the app previously swallowed the underlying exception.
- Added server-side traceback logging for pipeline failures. The uploaded report bytes and OCR text are not logged by this handler; the UI continues to show the generic message.
- Python 3.10 `py_compile` passed. The actual OCR/pipeline failure remains unknown until the hosted app is retried and its logs are reviewed.

### 2026-12-05 - Streamlit Cloud OpenCV runtime libraries
- Reproduced the report-processing failure using the built-in synthetic sample and inspected the Streamlit Cloud traceback. The first failure was `ImportError: libGL.so.1: cannot open shared object file` while PaddleX imported OpenCV; a subsequent Streamlit rerun then emitted PaddleX's duplicate-initialization error.
- Added root `packages.txt` listing the Linux runtime libraries already installed by the project's Dockerfile (`libgl1`, `libglib2.0-0`, `libgomp1`, `libsm6`, `libxext6`, `libxrender1`) so Streamlit Community Cloud installs the same OS-level dependencies.
- Verified Streamlit Community Cloud's current dependency documentation specifies root `packages.txt` with one apt package name per line and automatically detects/installs it after a GitHub update. After pushing commit `c82983e`, Cloud logs confirmed apt dependencies installed and the PaddleOCR detection/recognition models fetched.
- Verified the existing Docker demo container can import OpenCV `4.10.0` and PaddleOCR, then processed `/app/sample data to test/syn_0001.png` through the offline pipeline. It returned 3 Hindi cards, `faithfulness.status=pass`, `unsafe.is_unsafe=false`, and `card_schema.status=pass`; expected scale-mismatch warnings appeared for WBC and platelet values.
- Re-ran `syn_0001.png` on the hosted app after redeploy. It completed with 3 extracted checks and Hindi explanation cards; the page exposed the PDF download and share sections and no processing error. WBC and platelet values were correctly flagged for original-report verification because their units/scales do not match the printed ranges. Hosted demo path now works; broader image quality and model accuracy remain separate evaluation work.
- Pushed a follow-up documentation update after the hosted verification.
