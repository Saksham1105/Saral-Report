# Phase 2 OCR & Extraction Results (`docs/RESULTS_PHASE2.md`)

Generated directly from `metrics.json` files by `src/ocr/summarize_results.py`.

> **Protocol Note:** The 30-report `dev` split was used for development. The 30-report `validation` set (`seed=101`, seen layouts) was used as a generalization check. The 20-report `test` split was evaluated **once** after freezing the parser (`parser-frozen-phase2`).

## Summary Table (F1 with 95% Bootstrap CI, 1000 Resamples)

| Split | Reports | Tuple F1 [95% CI] | Test Name F1 [95% CI] | Value F1 [95% CI] | Unit F1 [95% CI] | Ref Range F1 [95% CI] |
| --- | ---: | --- | --- | --- | --- | --- |
| Dev (strict) | 30 | 1.0000 [1.0000, 1.0000] | 1.0000 [1.0000, 1.0000] | 1.0000 [1.0000, 1.0000] | 1.0000 [1.0000, 1.0000] | 1.0000 [1.0000, 1.0000] |
| Validation (strict) | 30 | 0.9589 [0.8837, 1.0000] | 0.9954 [0.9858, 1.0000] | 0.9589 [0.8869, 1.0000] | 0.9772 [0.9434, 1.0000] | 0.9680 [0.9005, 1.0000] |
| Test (final) | 20 | 0.7222 [0.5313, 0.8889] | 0.9722 [0.9197, 1.0000] | 0.7222 [0.5241, 0.8921] | 0.9583 [0.9000, 1.0000] | 0.7222 [0.5233, 0.9128] |

## Final Test Split Breakdown (`phase2_final_20261129T091747Z`)

| Subgroup | Tuple F1 [95% CI] | Test Name F1 [95% CI] | Value F1 [95% CI] | Unit F1 [95% CI] | Ref Range F1 [95% CI] |
| --- | --- | --- | --- | --- | --- |
| Seen layouts (`layout_a`–`layout_d`) | 0.9905 [0.9703, 1.0000] | 0.9905 [0.9697, 1.0000] | 0.9905 [0.9703, 1.0000] | 0.9905 [0.9709, 1.0000] | 0.9905 [0.9703, 1.0000] |
| Unseen layout (`layout_e`) | 0.0000 [0.0000, 0.0000] | 0.9231 [0.7097, 1.0000] | 0.0000 [0.0000, 0.0000] | 0.8718 [0.6250, 1.0000] | 0.0000 [0.0000, 0.0000] |
| Clean (`is_distorted=false`) | 0.6739 [0.4129, 0.9167] | 1.0000 [1.0000, 1.0000] | 0.6739 [0.4043, 0.9149] | 0.9783 [0.9318, 1.0000] | 0.6739 [0.4043, 0.9149] |
| Distorted (`is_distorted=true`) | 0.8077 [0.5281, 0.9836] | 0.9231 [0.7619, 1.0000] | 0.8077 [0.5128, 1.0000] | 0.9231 [0.7619, 1.0000] | 0.8077 [0.5259, 0.9836] |
