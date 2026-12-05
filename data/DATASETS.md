# Candidate Datasets (`data/DATASETS.md`)

Status: **Awaiting user review** (no datasets downloaded yet).  
Verification date: **2026-11-28**.

## Gap Statement & Limitation
No public dataset of **printed medical lab report images** with a verified license and zero patient-identifiable data was found, which is why Phase 1 builds a deterministic synthetic lab report generator (`src/synthetic/`).  
**Limitation:** synthetic data only; plan to add a small set of consented, anonymized real reports to the final test set. Mixed-script (Devanagari) OCR is not evaluated on synthetic data because Pillow's BASIC layout engine cannot shape Devanagari (`raqm` unavailable); to be evaluated later on real reports or with browser-rendered fixtures.

---

## (a) Printed Medical Lab Report Images or OCR Text

- **None found.**
  - *Checked and excluded:* [`chinmays18/medical-prescription-dataset`](https://huggingface.co/datasets/chinmays18/medical-prescription-dataset) (verified via Hugging Face API `HTTP 200`, `2004` files, `gated: false`, `license: not_listed`, `language: not_listed`) — excluded because it contains handwritten prescriptions rather than printed lab reports and has no listed license.

---

## (b) Hindi and Marathi Health or Medical Text

| Name | Link | Size | License (and Confirmation Status) | Language | Patient-Identifiable Data | Intended Use | How Verified |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `ekacare/MedMCQA-Indic` | https://huggingface.co/datasets/ekacare/MedMCQA-Indic | `UNVERIFIED` row count (`17` files in repo; `size_categories` not listed) | `apache-2.0` (**Confirmed** in `README.md`: "Released under the Apache License 2.0") | `en`, `hi`, `mr` (+ 9 other Indic languages) | No (medical exam QA derived from MedMCQA) | Terminology, medical QA evaluation, and Hindi/Marathi medical glossary building (not report-explanation training data) | Opened HF API (`HTTP 200`, `gated: false`) and raw `README.md` (`HTTP 200`) on 2026-11-28 |
| `ekacare/Eka-IndicMTEB` | https://huggingface.co/datasets/ekacare/Eka-IndicMTEB | `1K<n<10K` (`13` files in repo) | `cc-by-sa-4.0` (**Confirmed** in `README.md`: "This dataset is released under CC-BY-SA-4.0") | `en`, `hi`, `mr` (+ 5 other Indic languages) | No (doctor-verified queries mapped to SNOMED CT) | Terminology/glossary building and retrieval evaluation only | Opened HF API (`HTTP 200`, `gated: false`) and raw `README.md` (`HTTP 200`) on 2026-11-28 |
| `ai4bharat/MILU` | https://huggingface.co/datasets/ai4bharat/MILU | `10K<n<100K` (`24` files in repo; multi-domain, includes Health & Medicine subset) | `cc-by-4.0` in API `cardData` (**UNCONFIRMED** against `README.md`: raw `README.md` returned `HTTP 401 Unauthorized` due to `gated: auto`) | `en`, `hi`, `mr` (+ 8 other Indic languages) | No (exam/benchmark multiple-choice questions) | Evaluation only (Hindi/Marathi health domain benchmark; not report-explanation training data) | Opened HF API (`HTTP 200`, `gated: auto`); raw `README.md` failed (`HTTP 401`) on 2026-11-28 |
| `coild-aikosh/Health_v2` | https://huggingface.co/datasets/coild-aikosh/Health_v2 | `UNVERIFIED` row count (`19` files in repo; `size_categories` not listed) | `cc-by-4.0` in API `cardData` (**UNCONFIRMED** against `README.md`: raw `README.md` returned `HTTP 401 Unauthorized` due to `gated: manual`) | `hi`, `mr` (+ 18 other Indian languages) | No (public health advisories) | Hindi/Marathi public-health phrasing reference and glossary building (subject to manual access approval) | Opened HF API (`HTTP 200`, `gated: manual`); raw `README.md` failed (`HTTP 401`) on 2026-11-28 |

---

## (c) Lab Test Reference Information

| Name | Link | Size | License | Language | Patient-Identifiable Data | Intended Use & Reuse Note | How Verified |
| --- | --- | --- | --- | --- | --- | --- | --- |
| MedlinePlus Lab Tests (NIH / U.S. National Library of Medicine) | https://medlineplus.gov/lab-tests/ | Web portal (`UNVERIFIED` page count) | **UNCONFIRMED** (copyright/reuse page not yet read) | `en` | No (general test explanations; explicitly notes normal ranges vary by lab) | Reference lookup for plain-language test descriptions. **Reuse note:** link and cite only; do not copy large passages into our data or paper until user has read its copyright/reuse statement. | Opened URL via HTTP GET (`HTTP 200`, `text/html`) on 2026-11-28 |

*Note:* Numeric clinical reference ranges and critical values with exact citations (source name, URL, date) will be curated into `data/reference/` during **Phase 3**.
