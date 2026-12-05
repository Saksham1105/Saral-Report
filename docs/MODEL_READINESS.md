# Model Readiness

## What the demo currently runs

The live upload path in `src/pipeline.py` runs an installed, pretrained PaddleOCR model to detect and recognize text in a report image. It then passes OCR text to the frozen project parser, evaluates recognized values with the rules engine, and creates Hindi explanation cards from templates. The web demo uses templates mode and does not call a text-generation API.

## What “ready” means here

- **Ready for a local inference demo:** the pretrained OCR dependency is installed by the project requirements, and the pipeline can initialize it and process a synthetic report image. The first run may download its model files.
- **Not a project-trained model:** `train.py` is explicitly a placeholder and reports that it computes no training or real metrics. The project has not fine-tuned PaddleOCR or trained a report-to-Hindi model.
- **Not validated for arbitrary real reports:** the current generated examples are synthetic. Phase 2 records an unseen-layout failure, and the OCR/parser may miss or misread unfamiliar formatting. Any result marked for verification must be checked against the source image.

## Current ML contribution and limits

The system includes pretrained deep-learning OCR, but the extraction parser, reference-range rules, and Hindi templates are deterministic components. The ten files in `sample data to test/` are demo inputs only; they were generated after the research evaluation and are not training data or evidence of accuracy. Do not describe them as model training.

Before claiming a project-trained model or measured generalization, define a separate ethically sourced dataset, annotation protocol, train/validation/test split, baseline, and evaluation metrics. Keep the frozen Phase 2 test split untouched. Any actual clinical or language-quality use also requires the reviews listed in `human review things.pdf`.
