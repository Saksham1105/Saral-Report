# Synthetic Lab Report Generator Design (`docs/SYNTHETIC_DESIGN.md`)

Status: **Amended design — implementing in Phase 1.**  
Target module: `src/synthetic/`  
Target configs: `configs/synthetic.yaml`, `configs/synthetic_ranges.yaml`

---

## 1. Verified Libraries & Open-License Fonts

### Python Libraries (verified in `venv` via `pip show` and pinned in `requirements.txt`)
- `pillow==12.3.0` (`MIT-CMU`) — PNG canvas rendering, text/table drawing, and font loading (`Image`, `ImageDraw`, `ImageFont`).
- `opencv-contrib-python==4.10.0.84` (`Apache 2.0`) — photo-like distortions (rotation via `getRotationMatrix2D`/`warpAffine`, Gaussian blur via `GaussianBlur`).
- `numpy==2.2.6` (`BSD`) — deterministic RNG (`np.random.default_rng`), Gaussian noise, and synthetic shadow gradient masks.
- `PyYAML==6.0.2` (`MIT`) — loading `configs/synthetic.yaml` and `configs/synthetic_ranges.yaml`.
- Python stdlib: `pathlib`, `json`, `hashlib`, `random`, `argparse`.

### Open-License Fonts (stored in `assets/fonts/` with license files)
All Windows system fonts are excluded. Only SIL Open Font License 1.1 (`SIL OFL 1.1`, permitting redistribution with license text) fonts downloaded from official sources are used:

| Font File | Family | License | Official Source URL | SHA-256 |
| --- | --- | --- | --- | --- |
| `assets/fonts/liberation/LiberationSans-Regular.ttf` | Liberation Sans | SIL OFL 1.1 (`assets/fonts/liberation/LICENSE`) | https://github.com/liberationfonts/liberation-fonts/files/7261482/liberation-fonts-ttf-2.1.5.tar.gz | `76d04c18ea243f426b7de1f3ad208e927008f961dc5945e5aad352d0dfde8ee8` |
| `assets/fonts/liberation/LiberationSans-Bold.ttf` | Liberation Sans | SIL OFL 1.1 (`assets/fonts/liberation/LICENSE`) | https://github.com/liberationfonts/liberation-fonts/files/7261482/liberation-fonts-ttf-2.1.5.tar.gz | `788abee4c806d660e8aee46689dd8540cd4bb98da03dcc9d171ce3efd99a9173` |
| `assets/fonts/liberation/LiberationSerif-Regular.ttf` | Liberation Serif | SIL OFL 1.1 (`assets/fonts/liberation/LICENSE`) | https://github.com/liberationfonts/liberation-fonts/files/7261482/liberation-fonts-ttf-2.1.5.tar.gz | `058ea80864aef09a23f45cbec2bb5400bc3dfbdea01c3f10538a21fcb497fb74` |
| `assets/fonts/liberation/LiberationSerif-Bold.ttf` | Liberation Serif | SIL OFL 1.1 (`assets/fonts/liberation/LICENSE`) | https://github.com/liberationfonts/liberation-fonts/files/7261482/liberation-fonts-ttf-2.1.5.tar.gz | `d754ba427cfe0bca54ae052384baa8f842da5bd6550ad4da024ac441e7a7d5ce` |
| `assets/fonts/liberation/LiberationMono-Regular.ttf` | Liberation Mono | SIL OFL 1.1 (`assets/fonts/liberation/LICENSE`) | https://github.com/liberationfonts/liberation-fonts/files/7261482/liberation-fonts-ttf-2.1.5.tar.gz | `f2b83c763e8afd21709333370bed4774337fae82267937e2b5aea7e2fbd922c1` |
| `assets/fonts/liberation/LiberationMono-Bold.ttf` | Liberation Mono | SIL OFL 1.1 (`assets/fonts/liberation/LICENSE`) | https://github.com/liberationfonts/liberation-fonts/files/7261482/liberation-fonts-ttf-2.1.5.tar.gz | `bd62a0672d0b9b6710b01df434c80ad54fa5f0835207eb7b17b7a761463067bb` |
| `assets/fonts/noto/NotoSansDevanagari.ttf` | Noto Sans Devanagari | SIL OFL 1.1 (`assets/fonts/noto/OFL.txt`) | https://raw.githubusercontent.com/google/fonts/main/ofl/notosansdevanagari/NotoSansDevanagari%5Bwdth%2Cwght%5D.ttf | `14ec4af41f27482216d1c2229f417ff9b1425e1babb014e57d1d40d03229853e` |

---

## 2. Layouts, Aliases, Units & Fictional Entities

At least **5 distinct layouts** (`layout_a`–`layout_e`), all in English (`layout_b` uses an English-only banner header).

> **Limitation:** Mixed-script (Devanagari) OCR is not evaluated on synthetic data because Pillow's BASIC layout engine cannot shape Devanagari (`raqm` unavailable); to be evaluated later on real reports or with browser-rendered fixtures.

| Layout ID | Style | Font Family | Split Assignment |
| --- | --- | --- | --- |
| `layout_a` | Classic 4-column bordered table (`Test | Result | Unit | Reference Range`) | Liberation Sans | `dev` + `test` |
| `layout_b` | Teal banner clinic header (English only) with shaded row bands | Liberation Sans | `dev` + `test` |
| `layout_c` | Compact thermal/receipt-style monospace slip | Liberation Mono | `dev` + `test` |
| `layout_d` | Two-column summary card with serif header and horizontal dividers | Liberation Serif + Liberation Sans | `dev` + `test` |
| `layout_e` | **Unseen-layout test:** Left-aligned block layout with inline `(Ref: ...)` ranges and flag tag | Liberation Sans + Liberation Mono | **`test` ONLY** |

- **Aliases & Unit Conventions (`configs/synthetic_ranges.yaml`):**
  - Each test parameter defines name aliases (e.g., `Hemoglobin`, `Haemoglobin`, `Hb`, `HGB`; `Total Leukocyte Count`, `WBC`, `TLC`; `Platelet Count`, `PLT`; `Fasting Blood Sugar`, `FBS`, `Glucose Fasting`, etc.).
  - Count-based parameters include at least two unit conventions (e.g., `cells/cumm` and `10^3/uL` for WBC/Platelets; `million/cumm` and `10^6/uL` for RBC) with consistent numeric scaling between printed and canonical values.
  - Different layouts sample different aliases and unit conventions so OCR/extraction is tested across format variations.
- **Fictional Lab & Patient Names:** Fictional lab names only (e.g., *Nirman Synthetic Diagnostics*, *Kaveri Clinical Test Lab*, *Aravalli Pathology Centre*, *Surya Reference Diagnostics*, *Vindhya Bio-Lab*) and fictional patient names + synthetic IDs (`SYN-PT-0001`).
- **Footer Disclaimer:** Every report renders `"SYNTHETIC SAMPLE - NOT A REAL REPORT"`. Range cells always display normal-looking numeric ranges; the disclaimer never replaces a range.

---

## 3. Test Types, Value Generation & Split Minimums

- **6 Test Types Covered:** `cbc`, `lipid`, `thyroid`, `lft`, `kft`, `blood_sugar`.
- **Fixture Ranges (`configs/synthetic_ranges.yaml`):**
  - Marked as `# TEST FIXTURES ONLY — NOT CLINICAL REFERENCE`.
  - **Medical Review Note:** *The values in `configs/synthetic_ranges.yaml` are synthetic test fixtures for OCR/pipeline development and need review by a medical student or doctor before they are relied on.* (The cited clinical reference table for the rules engine is built in Phase 3.)
- **Split & Flag/Distortion Minimums (50 reports = 30 `dev` + 20 `test`):**
  - **`test` split (20 reports):** at least **4** reports with a `critical` value, at least **5** with `high` or `low` values, and at least **6** distorted reports; includes `layout_e` (exclusive to `test`).
  - **`dev` split (30 reports):** proportional minimums — at least **6** reports with a `critical` value, at least **7** with `high` or `low` values, and at least **9** distorted reports; uses `layout_a`–`layout_d` only.
  - **Evaluation grouping:** `layout_id` and `split` in every ground-truth JSON allow reporting metrics separately for seen layouts (`layout_a`–`layout_d`) and the unseen layout (`layout_e`).

---

## 4. Photo-Like Distortion Pipeline

Applied to ~40% of reports (`>= 9` in `dev`, `>= 6` in `test`), with all parameters in `configs/synthetic.yaml`:
1. **Rotation:** random angle in `[-3.0, +3.0]` degrees (paper-colored border fill).
2. **Shadow / Uneven Lighting:** smooth 2D illumination gradient multiplied onto the image (`alpha` in `[0.65, 1.0]`).
3. **Gaussian Blur:** `ksize=(3, 3)` or `(5, 5)` with configurable probability.
4. **Sensor Noise:** zero-mean Gaussian noise (`sigma` in `[3.0, 8.0]`, clipped to `[0, 255]`).

---

## 5. Manifest, Determinism & Git Policy

- **CLI Options:** `--count` (default `50`, scalable to `100–200`), `--seed` (default from `configs/synthetic.yaml`), `--config` (default `configs/synthetic.yaml`), `--max-samples` (smoke test).
- **`data/processed/synthetic/manifest.json`:** Records:
  - `seed`, `count`, `split_counts`
  - `library_versions` (`Pillow`, `OpenCV`, `NumPy`)
  - `font_sha256` (SHA-256 of every font file used)
  - `reports`: list of `{report_id, split, test_type, layout_id, is_distorted, has_critical, has_abnormal, image_path, json_path, image_sha256, json_sha256}`
- **Determinism:** Fixed `random` and `numpy` seeds produce byte-identical PNGs, JSONs, and `manifest.json` hashes.
- **Git Policy:** Commit `src/synthetic/`, `configs/synthetic.yaml`, `configs/synthetic_ranges.yaml`, `assets/fonts/` (OFL fonts + licenses), `data/processed/synthetic/manifest.json`, and **3 sample PNG+JSON pairs** in `docs/samples/` (with a `.gitignore` exception for `docs/samples/*.png`). The full 50 generated PNG/JSON files in `data/processed/synthetic/` stay out of git.

---

## 6. Ground-Truth JSON Schema

Stores both printed text and canonical test name/unit (no bounding boxes needed):

```json
{
  "report_id": "syn_0001",
  "split": "dev",
  "test_type": "cbc",
  "layout_id": "layout_a",
  "lab_name": "Nirman Synthetic Diagnostics",
  "patient_name": "Aarav Verma",
  "patient_id": "SYN-PT-0001",
  "is_distorted": false,
  "ranges_are_synthetic": true,
  "footer_text": "SYNTHETIC SAMPLE - NOT A REAL REPORT",
  "tests": [
    {
      "printed_name": "Haemoglobin",
      "canonical_name": "hemoglobin",
      "printed_value": "8.4",
      "canonical_value": 8.4,
      "printed_unit": "g/dL",
      "canonical_unit": "g/dL",
      "printed_reference_range": "13.0 - 17.0",
      "flag": "low"
    }
  ]
}
```

---

## 7. Validation Checks (`tests/test_synthetic.py`)

1. Schema validation on all generated JSONs (`ranges_are_synthetic is True`, printed + canonical fields, valid `flag`, `split`, `layout_id`, `is_distorted`).
2. Determinism: generating 5 reports twice with the same seed produces identical SHA-256 hashes (plus full 50-report determinism check via CLI).
3. All 6 test types (`cbc`, `lipid`, `thyroid`, `lft`, `kft`, `blood_sugar`) covered.
4. Split minimums met: `dev` = 30 (`>=6` critical, `>=7` high/low, `>=9` distorted, 0 `layout_e`); `test` = 20 (`>=4` critical, `>=5` high/low, `>=6` distorted, includes `layout_e`).
5. `docs/samples/` contains 3 sample PNG+JSON pairs committed for review.
