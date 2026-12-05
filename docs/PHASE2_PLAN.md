# Phase 2 Plan: OCR & Structured Extraction (`docs/PHASE2_PLAN.md`)

Status: **Plan approved with amendments — implementing Phase 2a.**  
Current Phase: Phase 2a (Baseline PaddleOCR + Parser v1 + Evaluator on `dev` split only).

---

## 1. Goal
Convert each lab report image (`.png`) into a structured list of extracted tuples:
`(test_name_canonical, value, unit_canonical, printed_reference_range, confidence)` per report, plus `needs_verification` flags for low-confidence fields.

---

## 2. OCR Engines (Verified on Windows CPU)

1. **PaddleOCR (`paddleocr==3.7.0`, `paddlepaddle==3.3.1` — already installed in `venv`)**
   - Verified via `pip show paddleocr paddlepaddle`.
   - **First-run downloads:** Downloads PP-OCR detection (`det`), text-line orientation (`cls`), and recognition (`rec`) model files into user cache (`~/.paddlex` / `~/.paddleocr`) on first run.
   - **Windows CPU oneDNN/PIR issue & resolution (2026-11-29):** Default `PaddleOCR(...)` failed on Windows CPU with `NotImplementedError: (Unimplemented) ConvertPirAttribute2RuntimeAttribute not support [pir::ArrayAttribute<pir::DoubleAttribute>] (at ..\paddle\fluid\framework\new_executor\instruction\onednn\onednn_instruction.cc:118)`. Attempt A (using the documented `enable_mkldnn=False` constructor argument in `paddleocr._common_args.parse_common_args`) resolved the error and ran cleanly on `docs/samples/sample_normal_syn_0001.png` (`PP-OCRv6_medium_det` + `PP-OCRv6_medium_rec`). Therefore, Phase 2a uses `PaddleOCR(..., enable_mkldnn=False, lang="en")`.
2. **RapidOCR (`rapidocr-onnxruntime==1.4.4` — verified installable via `pip install --dry-run`)**
   - Verified `pip install --dry-run rapidocr-onnxruntime` resolves `rapidocr_onnxruntime-1.4.4-py3-none-any.whl` and `onnxruntime-1.23.2-cp310-win_amd64.whl` on Windows CPU.
   - **Note:** RapidOCR uses the **same PP-OCR model family** via ONNX, so it is **not** an independent model comparison against PaddleOCR (it compares ONNX Runtime vs. PaddlePaddle inference).
3. **EasyOCR (`pip install --dry-run easyocr` — excluded due to dependency conflict)**
   - `pip install --dry-run easyocr` resolves `opencv-python-headless==5.1.0.95` alongside our pinned `opencv-contrib-python==4.10.0.84` (and `torchvision==0.29.2`), creating a `cv2` package conflict risk. Excluded per amendment.
4. **Tesseract (`where.exe tesseract` — NOT installed on this machine)**
   - Confirmed absent via `where.exe tesseract` (exit code `1`).

---

## 3. Image Preprocessing (Tested One at a Time — Phase 2b)
Run controlled ablations on the `dev` split, changing **one** preprocessing step per experiment:
1. Baseline: raw image (no preprocessing).
2. Deskew (angle correction for rotated reports).
3. Denoise (filtering).
4. Contrast enhancement (CLAHE on luminance channel).

---

## 4. Structured Parsing & Normalization
1. **Row & Column Grouping:** Cluster OCR bounding boxes by vertical (`y`-center) proximity into table rows, then sort left-to-right (`x`-coordinate) to separate `test_name`, `value`, `unit`, and `printed_reference_range` (handling both tabular layouts and inline `Ref:` formats).
2. **Test-Name Matching:** Match extracted test names against the alias dictionary in `configs/synthetic_ranges.yaml` using `RapidFuzz` (`RapidFuzz==3.14.5` installed) with a configurable similarity threshold.
3. **Unit Normalization:** Normalize extracted units (`cells/cumm`, `10^3/uL`, `gm/dL`, `mIU/L`, etc.) to `canonical_unit` and scale `canonical_value` accordingly.
4. **Robust Number Parsing:** Handle common OCR confusions (`O`->`0`, `l`/`I`->`1`, `,`->`.`, stray spaces) and extract range pairs (`low - high`).

---

## 5. Confidence Handling
- Every extracted field (`test_name`, `value`, `unit`, `printed_reference_range`) carries an OCR/match confidence score in `[0.0, 1.0]`.
- Fields below a configured threshold (in `configs/ocr.yaml`) are marked `needs_verification: true` instead of being silently guessed.

---

## 6. Metrics, Bootstrap CIs & Evaluation Protocol
- **Computed by script (`src/ocr/evaluate.py`), never typed by hand:**
  - Precision, recall, and F1 for each field type (`test_name`, `value`, `unit`, `printed_reference_range`) and for **complete tuples**.
  - **Bootstrap 95% confidence intervals** for F1 scores (resampling over reports, fixed seed, `1000` resamples).
  - Stratified reporting: **seen layouts** (`layout_a`–`layout_d`) vs. **unseen layout** (`layout_e`, evaluated only in `final`), and **clean** (`is_distorted: false`) vs. **distorted** (`is_distorted: true`).
  - **CPU timing:** Record mean OCR time per report (seconds) in run output and in `experiments/results.csv` `notes`.
- **Split Guard & Discipline:**
  - The evaluation script **refuses** to evaluate the `test` split unless invoked with `--final`. A `--final` run always logs `run_type=final`.
  - All development and ablations use the **30 `dev` reports ONLY** (`run_type=dev`), logging one row per run in `experiments/results.csv` with `ocr_field_f1` filled by the script.
  - The **20 `test` reports** are evaluated **exactly once** at the end of Phase 2 with `--final` (`run_type=final`).

---

## 7. Error Analysis
- Every evaluation run writes per-field/tuple errors to `experiments/<run_id>/errors.csv` with columns:
  `report_id,field,expected,got,reason`

---

## 8. Phase 2b Fix Plan (Prioritized by `dev` Errors Removed)

Baseline clean run `phase2_dev_baseline_20261129T074410Z` (`30` `dev` reports, `tuple` F1 = `0.7489`) produced `32` errors: `parser_miss: 28`, `normalization_error: 2`, `other: 2`, `ocr_miss: 0`, `alias_miss: 0`.

1. **Priority 1 — Multi-line / sub-line `Ref Range:` attachment (`parser_miss`, expected to remove up to 23 `dev` errors):**
   - *Rule:* If a line immediately below a parsed test row contains `Ref` / `Reference` and a numeric range (without matching a new test name), attach that range to the preceding test row.
   - *Why general:* Multi-line analyte blocks (name/result on line 1, reference range on line 2) occur across real summary cards and narrow lab slips, not just one synthetic layout.
2. **Priority 2 — Rotation-tolerant row grouping & column-position assignment (`parser_miss`, expected to remove up to 5 `dev` errors):**
   - *Rule:* Group boxes using vertical overlap / adaptive `y`-tolerance and assign `value`, `unit`, and `range` using column `x`-positions and token patterns so slightly rotated rows on distorted scans do not drop `test_name` or `value` cells.
   - *Why general:* Skewed/rotated phone photos of any tabular report require `y`-overlap and column-aware assignment.
3. **Priority 3 — `I`/`l`/`1` confusion in unit normalization (`normalization_error`, expected to remove 2 `dev` errors):**
   - *Rule:* Add systematic OCR character-confusion mappings in `_UNIT_SYNONYMS` (e.g., `ulU/mL` -> `uIU/mL`, `mlU/L` -> `mIU/L`).
   - *Why general:* Sans-serif fonts make `I`, `l`, and `1` visually ambiguous in units across all reports.
4. **Priority 4 — Ignore panel header / section title lines (`other`, expected to remove 2 `dev` errors):**
   - *Rule:* Filter out panel/section header lines (`panel`, `profile`, `function test`, `complete blood count`, `report id`) before fuzzy test-name matching.
   - *Why general:* Real lab reports always have section headers above analyte rows that should not be matched as test names.
5. **Preprocessing ablations: DEFERRED**
   - *Reason:* `ocr_miss = 0 on synthetic dev; evaluate on real reports.` (Not run in Phase 2b.)
6. **RapidOCR comparison (deferred until after parser freeze / Linux or real-report check):**
   - Before any install, verify via `pip install --dry-run` that RapidOCR will **not** install a conflicting `opencv-python` alongside pinned `opencv-contrib-python==4.10.0.84`. Note that RapidOCR uses the same PP-OCR model family via ONNX Runtime.

---

## 9. Definition of Done (Measurable)
Phase 2 is complete when:
1. OCR + parser + evaluator + `--final` guard pass unit tests (`pytest`).
2. `dev` ablations (Phase 2a baseline PaddleOCR, then RapidOCR & preprocessing steps) are logged in `experiments/results.csv` with `run_type=dev`.
3. `experiments/<run_id>/errors.csv` is generated and top failure modes are reviewed.
4. Held-out `test` set (20 reports) is evaluated **once** with `--final` (`run_type=final`) and logged to `experiments/results.csv`.

---

## 9. Risks
- **Mixed-script (Devanagari) limitation:** Mixed-script (Devanagari) OCR is not evaluated on synthetic data because Pillow's BASIC layout engine cannot shape Devanagari (`raqm` unavailable); to be evaluated later on real reports or with browser-rendered fixtures.
- **Overfitting to synthetic layouts:** Tuning row-grouping heuristics or regexes too tightly to `layout_a`–`layout_d` may fail on `layout_e` or real-world reports.
- **Synthetic vs. real domain gap:** Real scanned reports have stamps, handwritten ticks, multi-page tables, and varied fonts/resolutions not fully captured by synthetic PNGs.
- **CPU latency:** PaddleOCR on CPU may take several seconds per image; `--max-samples` and caching raw OCR outputs per run will keep iterations fast.
