# Results CSV Schema (`docs/RESULTS_SCHEMA.md`)

Every experiment run appends one row to `experiments/results.csv`.

## Column Definitions

| Column | Type / Values | Description |
| --- | --- | --- |
| `timestamp` | ISO-8601 UTC string | When the run completed. |
| `run_id` | string | Unique run identifier (`<prefix>_<YYYYMMDDTHHMMSSZ>`), matching `experiments/<run_id>/`. |
| `phase` | string | Project phase (e.g., `phase0`, `phase2a`, `phase2b`, `phase3`). |
| `run_type` | `smoke`, `dev`, `final` | Run category. Only `final` runs evaluate the held-out `test` split. |
| `git_commit` | string | Short `HEAD` git commit hash when the run started. |
| `git_dirty` | `true`, `false`, `unknown` | Whether `src/`, `configs/`, `tests/`, `train.py`, or `requirements*.txt` had uncommitted changes when the run started (`experiments/`, `data/`, `docs/` excluded). |
| `config_path` | relative path | YAML config used for the run. |
| `device` | `cpu` or `cuda` | Compute device used. |
| `seed` | integer | Random seed used for reproducibility. |
| `max_samples` | integer | Sample cap (`--max-samples`) or full split count. |
| `dataset` | string | Dataset identifier (e.g., `synthetic_v1`, `synthetic_fixture_dev`). |
| `model_name` | string | Engine/model name and version (e.g., `paddleocr==3.7.0`, `rules_engine_v1`). |
| `status` | string | Run outcome (`ok`, `placeholder_ok`, etc.). |
| `notes` | string | Summary metadata (split, sample count, cache hit/miss counts, timings). |
| `ocr_tuple_f1` | float or empty | Overall complete-tuple F1 (`metrics["overall"]["tuple"]["f1"]`) computed by `src/ocr/evaluate.py`. |
| `status_accuracy` | float or empty | Phase 3 overall status match rate across all ground-truth items. |
| `coverage` | float or empty | Phase 3 fraction of items answered (`status != "needs_verification"`). |
| `silent_miss_rate` | float or empty | Phase 3 share of truly critical items neither flagged critical nor `needs_verification`. |
| `wrong_answer_rate` | float or empty | Phase 3 share of all items given an incorrect non-abstention status. |
| `chrf` | float or empty | Phase 4+ text generation chrF score. |
| `hallucination_rate` | float or empty | Phase 5+ hallucination rate. |
| `unsafe_advice_rate` | float or empty | Phase 5+ unsafe-advice rate. |
| `critical_value_miss_rate` | float or empty | Phase 5+ end-to-end critical-value miss rate. |
