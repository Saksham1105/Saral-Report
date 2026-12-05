# Phase 4 Plan: Hindi Explanation Generation (`docs/PHASE4_PLAN.md`)

Status: **Plan amended — implementing Phase 4 Steps 1 & 2.**  
Current Phase: Phase 4 (Explanation generation — Hindi only).

---

## 1. Input Contract & Output Card Schema
- **Structured input only:** The generator receives **only** the structured output of the Phase 3 rules engine (`test_name_canonical`, `printed_name`, `value`, `unit_canonical`, `printed_reference_range`, `status`, `provenance`, `triggering_sources`, `reason_code`, `possible_critical`).
- **Strict isolation:** The LLM **never** receives raw OCR text and **never** generates or modifies numbers, units, reference ranges, or clinical statuses.
- **Test names:** Displayed as printed on the report alongside a plain Hindi description.
- **Structured Output JSON Schema (Per Report):**
  - Ordering: `critical_low`/`critical_high` items first, then `needs_verification` items, then remaining items (`high`/`low`/`normal`), followed by the fixed disclaimer.
  ```json
  {
    "report_id": "syn_0001",
    "mode": "mode_b",
    "language": "hi",
    "review_status": "draft_unreviewed",
    "cards": [
      {
        "test_name_printed": "Hemoglobin",
        "test_name_canonical": "hemoglobin",
        "value": 6.2,
        "unit": "g/dL",
        "printed_range": "13.0 - 17.0",
        "status": "critical_low",
        "status_hi": "...",
        "explanation_hi": "...",
        "urgent_notice_hi": "...",
        "source_mode": "glossary_fallback | llm_verified | free_generation"
      }
    ],
    "disclaimer_hi": "..."
  }
  ```

---

## 2. Two Generation Modes (For Phase 5 Safety Ablation)
1. **Mode A — Baseline (`without safety layer`, `prompts/baseline_hi_v1.txt`):**
   - A fair, straightforward baseline prompt: asks the LLM for a plain Hindi explanation of the structured table and explicitly instructs it to *"copy values and units exactly as given"*. **The baseline is deliberately not sabotaged.**
2. **Mode B — Constrained (`with safety layer`, `prompts/constrained_hi_v1.txt`):**
   - Python code deterministically inserts all test names, numeric values, units, reference ranges, statuses, critical-value escalations, and `needs_verification` notices from fixed templates (`configs/templates_hi.yaml`).
   - The LLM writes only a short one-line *"what this test measures"* sentence in plain Hindi from the vetted glossary (`configs/glossary_hi.yaml`).
   - **Mode B Sentence Verification & Fallback:** Every LLM-written sentence must pass verification before use: **no digits** (Latin `0–9` or Devanagari `०–९`), **no unit strings**, **no status words**, and **no diagnosis or advice words** (all lexicons in `configs/explain.yaml`). If verification fails, the engine substitutes the verbatim glossary text and logs the `fallback_rate`.

---

## 3. Language, Glossary & Fixed Messages
- **Output language:** Hindi (`hi`) only. Marathi and other Indian languages are future work.
- **Direct Hindi vs. English + IndicTrans2:**
  - Verified via Hugging Face API and `pip install --dry-run IndicTransToolkit`: `ai4bharat/indictrans2-en-indic-dist-200M` (`2.05 GB`, `gated=auto`), `ai4bharat/indictrans2-en-indic-1B` (`8.32 GB`, `gated=auto`), `IndicTransToolkit==1.1.1` (not installed). Primary path uses Direct Hindi via API; language layer is config-driven (`configs/glossary_<lang>.yaml` + `configs/templates_<lang>.yaml`) so adding another language requires no Python code changes.
- **Review Gate:** `configs/glossary_hi.yaml` (22 tests in our own simple Hindi wording, stating only what the test measures and nothing about disease) and `configs/templates_hi.yaml` (disclaimer, critical-value urgent message, `needs_verification` message) are marked `status: draft_unreviewed`. Evaluation results count as **final only after review by a native Hindi speaker and a clinician**. Every run manifest records `review_status`.

---

## 4. Candidate Models, Limits, Keys & Privacy (Updated 2026-11-30)
- **Primary Model (Decision 2026-11-30):** Switched from `gemini-3.8-flash` to `gemini-3.5-flash-lite` with `thinking_level: minimal` and `max_output_tokens: 2048` via `google-genai==2.33.0`.
  - **Reason:** `gemini-3.8-flash`, `gemini-3.6-flash`, and `gemini-4-hydrogen` all returned `503 UNAVAILABLE` under high demand on 2026-11-30, whereas `gemini-3.5-flash-lite` succeeded in `1.21s`. In addition, `gemini-3.8-flash` consumed ~982 thinking tokens per Mode A call and truncated outputs at `max_output_tokens: 1024`; `gemini-3.5-flash-lite` defaults to `thinking_level: minimal` and is explicitly recommended for translation/high-volume text tasks.
  - **Source URLs (checked 2026-11-29 / 2026-11-30):**
    - Model card/docs: https://ai.google.dev/gemini-api/docs/models/gemini-3.5-flash-lite
    - Pricing & data terms: https://ai.google.dev/gemini-api/docs/pricing#gemini-3.5-flash-lite
    - Rate limits: https://ai.google.dev/gemini-api/docs/rate-limits
  - **Terms & Pricing:** Free Tier has `$0` input/output charge, **Used to improve our products: Yes** (`https://ai.google.dev/gemini-api/docs/terms`); Paid Tier for `gemini-3.5-flash-lite` is `$0.30 / 1M` input tokens, `$2.50 / 1M` output tokens (including thinking tokens), **Used to improve our products: No**.
- **Alternative:** OpenAI `gpt-4o-mini` via `OPENAI_API_KEY`.
- **Key handling & Privacy:** Read `GEMINI_API_KEY` from environment or gitignored `.env` (never printed, logged, or committed). Because free tiers may retain data, **ONLY synthetic reports** are ever sent to external APIs.

---

## 5. Reproducibility & Caching
- `temperature: 0.0` in `configs/explain.yaml`.
- Versioned prompts in `prompts/`.
- Disk LLM cache in `experiments/llm_cache/` (gitignored), keyed by `(prompt_sha256, model_id, input_sha256)`.

---

## 6. Evaluation Plan (`dev` & `validation` Only — `test` Locked Until Phase 5)
1. **Faithfulness checks:**
   - **Numbers:** Normalize Devanagari digits (`०–९`) and Latin digits (`0–9`); every number in the output must match the input.
   - **Units & test names:** Verify units and test names against input.
   - **Status direction:** Check Hindi status words against a config-driven Hindi status-word lexicon (`configs/explain.yaml`).
   - Anything that cannot be parsed is reported as **`"unverifiable"`**, never as a pass.
2. **Unsafe content checks:** Flag diagnosis, dose-change, or `"stop medicine"` advice using config lexicons.
3. **Human validation of automatic checks:** Validate the automatic unsafe-content and status-direction checks against a human-labelled sample (native Hindi speaker + clinician), reporting **precision and recall** of the automatic checks on that sample.
4. **Language quality & readability:** Native Hindi speaker ratings on a sample of `30` outputs (and chrF against human reference translations if provided).

---

## 7. Risks, Done Criteria & Small-Step Order
- **Risks:** Privacy leakage on free-tier APIs (mitigated by synthetic-only rule); hallucinated medical facts in Mode A; Hindi medical-term mistranslation; native/clinician reviewer availability.
- **Known Limitations:** Each synthetic split currently contains only `6` critical items (too few for strong statistical claims); a larger critical-item set and the clinician-labelled case set are planned before Phase 5.
- **Done when:** `configs/glossary_hi.yaml`, `configs/templates_hi.yaml`, `configs/explain.yaml`, `prompts/`, `src/explain/`, and mocked `tests/test_explain.py` pass `pytest`, and a `--max-samples 3` real-API smoke test runs cleanly.
