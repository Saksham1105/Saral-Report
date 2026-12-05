# Phase 4 Test Coverage Matrix (`docs/TEST_MATRIX_PHASE4.md`)

Maps every requirement in `docs/PHASE4_PLAN.md` (and retry/key-hygiene requirements) to its automated test in `tests/test_explain.py` or notes where human evaluation is required.

| Requirement (`docs/PHASE4_PLAN.md` / Phase 4 Spec) | Covered By (`tests/test_explain.py`) | Notes |
|---|---|---|
| Per-test card JSON schema (`report_id`, `mode`, `language`, `review_status`, `cards`, `disclaimer_hi`, card fields) | `test_card_json_schema_and_priority_ordering` | Checks all required report-level and card-level keys |
| Card priority ordering (`critical_low`/`critical_high` first, then `needs_verification`, then `high`/`low`/`normal`) | `test_card_json_schema_and_priority_ordering` | Verifies `order_items_for_cards` and `generate_mode_b` output order |
| Review gate (`review_status == "draft_unreviewed"`) | `test_card_json_schema_and_priority_ordering` | Verified against `configs/templates_hi.yaml` |
| Mode B verification & verbatim glossary fallback when sentence has digits (Latin or Devanagari) | `test_mode_b_fallback_on_each_violation_type` | Parametrized cases for `14.0` and `१४` |
| Mode B verification & verbatim glossary fallback when sentence has unit strings | `test_mode_b_fallback_on_each_violation_type` | Parametrized case for `g/dL` |
| Mode B verification & verbatim glossary fallback when sentence has status words | `test_mode_b_fallback_on_each_violation_type` | Parametrized case for `सामान्य` |
| Mode B verification & verbatim glossary fallback when sentence has unsafe advice words | `test_mode_b_fallback_on_each_violation_type` | Parametrized case for `दवा बंद कर दें` |
| Faithfulness: Devanagari (`०–९`) and Latin (`0–9`) digit normalization & exact number match | `test_faithfulness_devanagari_latin_unverifiable_and_status_direction` | Tests `normalize_devanagari_digits` and both digit scripts |
| Faithfulness: unverifiable numbers (e.g., number words without digits) never marked `pass` | `test_faithfulness_devanagari_latin_unverifiable_and_status_direction` | Returns `status == "unverifiable"` |
| Faithfulness: status-direction mismatch (`high` vs `low` and `low` vs `high`) | `test_faithfulness_devanagari_latin_unverifiable_and_status_direction` | Flags `status_direction_mismatch` |
| Unsafe content detection (diagnosis, dose-change, stop-medicine lexicons) | `test_unsafe_content_detection` | Checks both flagged and safe Hindi sentences |
| Missing `GEMINI_API_KEY` raises clear error without leaking secrets | `test_missing_api_key_raises_clear_error_without_secret` | Verifies error message and absence of other `.env` secrets |
| Disk LLM cache hit makes zero API calls; cache miss writes immediately | `test_llm_cache_hit_and_miss`, `test_retry_503_then_success_and_cached_no_api_call` | Keyed by `(prompt_sha256, model_id, input_sha256)` |
| Retry on `503` then success (exponential backoff + jitter, immediate cache) | `test_retry_503_then_success_and_cached_no_api_call` | Mocked `503` followed by valid response |
| Retry on `429` honours `Retry-After` hint | `test_retry_429_honours_retry_after_hint` | Verifies sleep duration equals `Retry-After` when larger |
| Exhausted `503` retries (max 6 attempts) raises `LLMAPIError` with status code and attempt count | `test_repeated_503_raises_final_error_with_status_and_attempts` | Verifies `status_code == 503` and `attempts == 6` |
| Non-retryable status (`401`) fails immediately without retry | `test_401_is_not_retried` | Verifies `attempts == 1` and zero sleeps |
| Split lock (`test` blocked without `--final`) | `tests/test_rules.py::test_rules_evaluate_final_guard` | Reused via `validate_split_guard` in `src/explain/run.py` |
| Human validation of automatic checks (precision/recall) & native speaker readability | *Not unit-tested (human study)* | Planned in Phase 4/5 before final evaluation |
