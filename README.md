# Medical Report Simplifier

An **explanation aid** (NOT a diagnostic tool) that converts lab report images into structured, plain-Hindi explanation cards.

- **Scope:** Output language is **Hindi (`hi`)** only (Marathi and other Indian languages are future work). Covers 6 lab panels (22 tests): CBC, Lipid, Thyroid, LFT, KFT, and Blood Sugar.
- **Safety Notice:** This system is strictly an explanation aid. It must never diagnose conditions, recommend dose changes, or advise users to stop or alter medication. Reference ranges and Hindi templates are currently marked `draft_unreviewed` / development-only pending clinician and native Hindi speaker review.

---

## Installation

1. Create and activate the Python virtual environment (Windows PowerShell):
   ```powershell
   python -m venv venv
   .\venv\Scripts\Activate.ps1
   ```
2. Install the demo dependencies:
   ```powershell
   venv\Scripts\python.exe -m pip install -r requirements.txt
   ```
   The root requirements file includes `requirements-demo.txt`, so Streamlit Community Cloud installs only what the web demo needs. For research, training, or running the full test suite, install the complete development set instead:
   ```powershell
   venv\Scripts\python.exe -m pip install -r requirements-research.txt
   ```
3. *(Optional, for synthetic LLM runs only)* Copy `.env.example` to `.env` and set `GEMINI_API_KEY`. Never send real or uploaded patient images to external APIs.

---

## Running Tests

Run the full unit test suite (all tests use mocked LLM clients and cached OCR):
```powershell
venv\Scripts\python.exe -m pytest -v
```
Verified: `73 passed` (`tests/test_explain.py`, `tests/test_ocr.py`, `tests/test_pipeline_and_app.py`, `tests/test_rules.py`, `tests/test_synthetic.py`, `tests/test_utils.py`).

---

## Run the Demo

- **CLI Pipeline (templates mode by default — no LLM/API calls):**
  ```powershell
  venv\Scripts\python.exe -m src.pipeline --image docs\samples\sample_normal_syn_0001.png --age 35 --sex M --table cited --mode templates
  ```
  OCR model files may download on the first run; templates mode does not call an LLM/API.
- **Streamlit Web Demo (offline templates mode):**
  ```powershell
  venv\Scripts\streamlit.exe run app\streamlit_app.py
  ```
  Upload a PNG/JPG report or choose a synthetic sample. The app displays Hindi explanation cards, offers a Hindi PDF download, and provides copyable text for sharing. The first uncached OCR run may download PaddleOCR model files.
- **Docker Demo (offline templates mode, port `8501`):**
  ```powershell
  docker build -t medical-report-simplifier-demo .
  docker run --rm -p 127.0.0.1:8501:8501 medical-report-simplifier-demo
  ```
  Then open `http://localhost:8501` in your browser. See [docs/DEMO_GUIDE.md](docs/DEMO_GUIDE.md) for walkthrough steps.

## Deploy on Streamlit Community Cloud

1. Create a new app for `Saksham1105/Saral-Report`, branch `main`, with main file `app/streamlit_app.py`.
2. In **Advanced settings**, select **Python 3.12** before deploying. `paddlepaddle==3.3.1` does not provide a Python 3.14 wheel; Streamlit fixes the Python version when the app is created.
3. Deploy. Community Cloud reads the root `requirements.txt`, which includes only `requirements-demo.txt`. The first uncached OCR run may take longer while PaddleOCR downloads its model files.

For research, training, and the full test suite, use `requirements-research.txt` in a local development environment instead of the smaller Community Cloud dependency set.

- **Privacy and demo limits:** Templates mode runs OCR and explanations locally without sending the report to an LLM/API. Uploaded temporary image files are deleted after processing; results remain in the active app session. The first OCR run may download model files. Use only synthetic or properly anonymized reports. Replacing a name with “Patient A” alone does not anonymize a report. Arbitrary layouts may not parse correctly; uncertain readings must be checked against the original.
- **Synthetic demo uploads:** Ten synthetic PNGs with JSON sidecars are in [`sample data to test/`](sample%20data%20to%20test/README.md). They cover the six supported lab panels and are separate from the frozen 50-report research evaluation set.
- **Model status:** The demo uses pretrained PaddleOCR for OCR; this project has not trained or fine-tuned its own model. See [`docs/MODEL_READINESS.md`](docs/MODEL_READINESS.md).
- **Project credit:** Developed by Tech Bros.

---

## Regenerating Aggregated Results

```powershell
venv\Scripts\python.exe -m src.summarize_all
```
This reads `experiments/results.csv`, `experiments/*/metrics.json`, and cached Phase 4 outputs to regenerate [docs/RESULTS_ALL.md](docs/RESULTS_ALL.md).

---

## Folder Structure

- `app/` — Offline Streamlit demo (`streamlit_app.py`)
- `assets/fonts/` — Open-license SIL OFL fonts for synthetic report generation
- `configs/` — YAML configs (`ocr.yaml`, `rules.yaml`, `explain.yaml`, `glossary_hi.yaml`, `templates_hi.yaml`, `synthetic_ranges.yaml`, `unit_conversions.yaml`)
- `data/` — `processed/` (gitignored synthetic datasets), `reference/` (`clinical_ranges.yaml`, development-only)
- `docs/` — Plans, architecture, demo guide, review sheets (`hindi_review.csv`, `CHECKER_AUDIT.csv`), research samples (`docs/samples/`), and `RESULTS_ALL.md`
- `sample data to test/` — 10 uploadable synthetic report images, JSON sidecars, README, and manifest
- `experiments/` — `results.csv`, per-run `metrics.json` / `progress.json` / `config.json`, and gitignored caches (`cache/`, `llm_cache/`)
- `prompts/` — Versioned Hindi prompt templates (`baseline_hi_v1.txt`, `constrained_hi_v1.txt`)
- `src/` — `synthetic/`, `ocr/` (frozen), `rules/`, `explain/`, `pipeline.py`, `summarize_all.py`, `utils.py`
- `tests/` — Unit tests

---

## Frozen Components & Pending Reviews

- **Frozen Phase 2 Parser:** `src/ocr/` is frozen at tag `parser-frozen-phase2` (`a1711c1`). Do not modify `src/ocr/` without a versioned re-evaluation.
- **Pending Items:**
  - Clinician & native Hindi speaker review of `docs/hindi_review.csv` (`configs/glossary_hi.yaml`, `configs/templates_hi.yaml`).
  - Human audit of `docs/CHECKER_AUDIT.csv` to measure precision/recall of the automatic faithfulness and unsafe-content checkers.
  - Clinician & terms review of `data/reference/clinical_ranges.yaml` (`docs/REFERENCE_SOURCES.md`).
  - Phase 5 safety evaluation and Phase 4 `--final` evaluation on the held-out `test` split (currently locked).
