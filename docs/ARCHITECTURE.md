# System Architecture (`docs/ARCHITECTURE.md`)

## End-to-End Pipeline

```mermaid
flowchart LR
    IMG["Lab Report Image (PNG/JPG)"] --> OCR["Stage 1: OCR (Cached / PaddleOCR enable_mkldnn=False)"]
    OCR -->|"list[OCRBox]: (text, bbox, confidence)"| PARSER["Stage 2: Frozen Parser (src/ocr/parser.py)"]
    PARSER -->|"Structured items: test_name_canonical, value, unit_canonical, printed_reference_range, field_confidences"| RULES["Stage 3: Clinical Rules Engine (src/rules/engine.py)"]
    RULES -->|"Classified items: status, provenance, reason_code, possible_critical"| CARDS["Stage 4: Hindi Card Generator (src/explain/generator.py)"]
    CARDS -->|"Ordered JSON + Hindi Cards + Disclaimer"| CHECKS["Automatic Checks: Faithfulness, Unsafe Content, Card Schema"]
```

---

## Stage Data Contracts

1. **Stage 1 — OCR (`src/ocr/cache.py`, `src/ocr/paddle_engine.py` [frozen]):**
   - **Input:** Image file path (`PNG`/`JPG`).
   - **Behavior:** Computes SHA-256 of image bytes; loads cached boxes if present, otherwise runs `PaddleOCR(..., enable_mkldnn=False)`.
   - **Output:** `list[OCRBox]`, where each `OCRBox` is `(text: str, (x1, y1, x2, y2), confidence: float)`.

2. **Stage 2 — Frozen Parser (`src/ocr/parser.py` [frozen at `parser-frozen-phase2`]):**
   - **Input:** `list[OCRBox]`, `configs/synthetic_ranges.yaml` alias table, `configs/ocr.yaml` thresholds (`fuzzy_threshold=80.0`, `confidence_threshold=0.85`).
   - **Output:** List of structured dicts per extracted row: `test_name_canonical`, `value`, `unit_canonical`, `printed_reference_range`, `confidence`, `field_confidences`, `needs_verification`.

3. **Stage 3 — Clinical Rules Engine (`src/rules/engine.py`):**
   - **Input:** Parsed item + optional `age`, `sex`, `configs/rules.yaml`, `configs/unit_conversions.yaml`, and either `data/reference/clinical_ranges.yaml` (`--table cited`, default) or `configs/synthetic_ranges.yaml` (`--table fixture`).
   - **Decision Order:** Pediatric gate (`age < 18` -> `needs_verification`) -> missing value/name -> low OCR confidence abstention (with `possible_critical` flag) -> cited critical values (`union` across sources) -> printed reference range (with plausibility/scale check) -> cited fallback range (requires `age` and `sex`).
   - **Output:** `status` (`critical_low`, `critical_high`, `needs_verification`, `low`, `high`, `normal`), `provenance`, `triggering_sources`, `reason_code`, `possible_critical`.

4. **Stage 4 — Hindi Explanation Cards (`src/explain/generator.py`, `src/explain/checks.py`):**
   - **Input:** Structured output of Stage 3 **only** (never raw OCR text).
   - **Ordering:** `critical_low`/`critical_high` first, then `needs_verification`, then `high`/`low`/`normal`, followed by the fixed `disclaimer_hi`.
   - **Scale Note:** Adds `range_note_hi` (`"पैमाना/इकाई जांचें"`) when value and printed range are on different scales (`>= 50x` or `range_inconsistent`/`unit_mismatch_no_cited_factor`), without altering `status`.

---

## LLM Isolation & Boundaries (Mode B)

- **What the LLM may do:** In `--mode llm` (Mode B), the LLM receives **only** `(test_name_canonical, glossary_entry, prompt_version, model_id)` and generates a single plain-Hindi *"what this test measures"* sentence. All reports share at most `22` cached calls (`1` per canonical test).
- **What the LLM may NOT do:**
  - Never receives raw OCR text, report values, units, statuses, or report IDs.
  - Never generates or modifies numbers, units, reference ranges, statuses, critical notices, or disclaimers (all inserted deterministically by Python from `configs/templates_hi.yaml`).
  - Never diagnoses, recommends dose changes, or advises stopping medication.
  - Every LLM sentence must pass `verify_mode_b_sentence` (no digits, no units, no status words, no unsafe advice); on failure, verbatim `configs/glossary_hi.yaml` text is substituted.
- **Offline Default (`--mode templates`):** Uses verbatim `configs/glossary_hi.yaml` and `configs/templates_hi.yaml` with **zero** network or LLM SDK imports.
