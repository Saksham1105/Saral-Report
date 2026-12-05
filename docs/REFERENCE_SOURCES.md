# Clinical Reference Sources (`docs/REFERENCE_SOURCES.md`)

> **Medical Review Gate:** **Requires review by a doctor or medical student before Phase 5.**  
> Access date for all opened URLs: **2026-11-29**.

---

## 1. Opened & Verified Source URLs

| Source ID | Source Name | URL | Status | Terms (`terms_status` & Terms URL) |
| --- | --- | --- | --- | --- |
| `arup_critical_2026` | ARUP Laboratories Critical Values List (CORP-APPEND-0104A, Rev. 47, Sept 2026) | https://www.aruplab.com/files/resources/testing/ARUP_Critical_Values.pdf | `HTTP 200` (PDF, 3 pages) | `unknown` — terms not found (`/terms-of-use` returned `404`) |
| `umich_mlabs_2025` | Michigan Medicine Laboratories (MLabs) Critical Value Policy (2025-07-31) | https://mlabs.umich.edu/sites/default/files/2025-08/file/25.07.31.critical-values-policy-3.pdf | `HTTP 200` (PDF, 5 pages) | `unknown` — terms not found on PDF or home page |
| `medlineplus_cholesterol` | MedlinePlus Lab Tests — Cholesterol Levels | https://medlineplus.gov/lab-tests/cholesterol-levels/ | `HTTP 200` | `permissive` — NLM/U.S. government public-domain content (excluding third-party copyrighted sections), https://medlineplus.gov/about/using/usingcontent/ |
| `medlineplus_003642` – `medlineplus_003640` (16 `ency/article` pages) | MedlinePlus Medical Encyclopedia (A.D.A.M. articles: `003642`, `003645`, `003647`, `003493`, `003684`, `003517`, `003687`, `003479`, `003473`, `003472`, `003470`, `003475`, `003484`, `003481`, `003482`, `003640`) | https://medlineplus.gov/ency/article/003642.htm (and corresponding `ency/article/*.htm` pages) | `HTTP 200` | `restricted` — A.D.A.M. Medical Encyclopedia content is protected by U.S. copyright law; automated access, dataset creation, and redistribution are restricted, https://medlineplus.gov/about/using/usingcontent/ |

---

## 2. Critical Value Cross-Check: ARUP vs. UMich MLabs

| Canonical Test | ARUP (`arup_critical_2026`) | UMich MLabs (`umich_mlabs_2025`, outpatient) | Agree? | More Conservative |
| --- | --- | --- | --- | --- |
| `hemoglobin` | `<7.0 g/dL` (>=7d, `inclusive: false`) | `<6.0` or `>20.0 g/dL` (>3m for high, `inclusive: false`) | Differ | ARUP on low (`<7.0`); UMich on high (`>20.0`) |
| `wbc_count` | `<=2.0` or `>=40.0 10^3/uL` (`inclusive: true`) | `>100 K/uL` (no low, `inclusive: false`) | Differ | ARUP on both low and high |
| `platelet_count` | `<=20` or `>=1000 10^3/uL` (`inclusive: true`) | `<20` or `>1000 K/uL` (`inclusive: false`) | Numbers agree; inclusivity differs | ARUP (`<=20`, `>=1000` inclusive) |
| `total_bilirubin` | `>15 mg/dL` (no age qualifier, `inclusive: false`) | `>15 mg/dL` (newborn only, `inclusive: false`) | Differ in population | ARUP (no age restriction vs newborn-only) |
| `serum_potassium` | `<3.0` or `>6.1 mmol/L` (`inclusive: false`) | `<2.5` or `>6.0 mmol/L` (`inclusive: false`) | Differ | ARUP on low (`<3.0`); UMich on high (`>6.0`) |
| `serum_sodium` | `<120` or `>160 mmol/L` (`inclusive: false`) | `<120` or `>160 mmol/L` (`inclusive: false`) | **Agree** | Identical |
| `fasting_glucose` | `<55` or `>450 mg/dL` (>30d, `inclusive: false`) | `<50` or `>450 mg/dL` (`inclusive: false`) | Differ on low; agree on high | ARUP on low (`<55`); identical on high (`>450`) |
| `postprandial_glucose` | `<55` or `>450 mg/dL` (*inferred from generic glucose*) | `<50` or `>450 mg/dL` (*inferred from generic glucose*) | Differ on low; agree on high | ARUP on low (`<55`); identical on high (`>450`) |

---

## 3. Coverage Table (22 Tests × {Fallback Range, Critical Value})

| Panel | Canonical Test | Fallback Range Found (`kind`) | Critical Value Found | Notes / Gaps |
| --- | --- | --- | --- | --- |
| `cbc` | `hemoglobin` | Yes (`reference_interval`, M/F) | Yes (ARUP + UMich) | — |
| `cbc` | `wbc_count` | Yes (`reference_interval`) | Yes (ARUP + UMich) | — |
| `cbc` | `rbc_count` | Yes (`reference_interval`, M/F) | **none found** | Not in ARUP/UMich lists |
| `cbc` | `platelet_count` | Yes (`reference_interval`) | Yes (ARUP + UMich) | — |
| `lipid` | `total_cholesterol` | Yes (`guideline_target`, `<200`) | **none found** | No critical threshold |
| `lipid` | `ldl_cholesterol` | Yes (`guideline_target`, `<100`) | **none found** | No critical threshold |
| `lipid` | `hdl_cholesterol` | Yes (`guideline_target`, M `>=40`, F `>=50`) | **none found** | No critical threshold |
| `lipid` | `triglycerides` | Yes (`guideline_target`, `<150`) | **none found** | No critical threshold |
| `thyroid` | `tsh` | Yes (`reference_interval`) | **none found** | Not in ARUP/UMich lists |
| `thyroid` | `free_t4` | Yes (`reference_interval`) | **none found** | Not in ARUP/UMich lists |
| `thyroid` | `free_t3` | Yes (`reference_interval`) | **none found** | Converted from `210-440 pg/dL` |
| `lft` | `total_bilirubin` | Yes (`reference_interval`) | Yes (ARUP + UMich) | UMich is newborn-only |
| `lft` | `alt_sgpt` | Yes (`reference_interval`) | **none found** | Not in ARUP/UMich lists |
| `lft` | `ast_sgot` | Yes (`reference_interval`) | **none found** | Not in ARUP/UMich lists |
| `lft` | `alkaline_phosphatase` | Yes (`reference_interval`) | **none found** | Not in ARUP/UMich lists |
| `kft` | `serum_creatinine` | Yes (`reference_interval`, M/F) | **none found** | Not in ARUP/UMich lists |
| `kft` | `blood_urea` | **none found** | **none found** | BUN range removed (not equivalent to Blood Urea) |
| `kft` | `serum_potassium` | Yes (`reference_interval`) | Yes (ARUP + UMich) | — |
| `kft` | `serum_sodium` | Yes (`reference_interval`) | Yes (ARUP = UMich) | — |
| `blood_sugar` | `fasting_glucose` | Yes (`reference_interval`) | Yes (ARUP + UMich) | — |
| `blood_sugar` | `postprandial_glucose` | **none found** | Yes (ARUP + UMich, *inferred from generic glucose*) | MedlinePlus `003482` covers fasting/random only |
| `blood_sugar` | `hba1c` | Yes (`reference_interval`, `<5.7%`) | **none found** | Not in ARUP/UMich lists |

**Summary:** `20 / 22` tests have a cited fallback range (`blood_urea` = `none found`, `postprandial_glucose` = `none found`); `8 / 22` tests have cited critical values.

---

## 4. Limitations
- **US-based general-population sources:** All fallback ranges and critical values come from US resources (MedlinePlus/NIH, ARUP Laboratories, Michigan Medicine MLabs).
- **Printed range priority:** Because assay methods, units, and populations vary by laboratory, the range printed on the patient's report always takes precedence over any fallback range.
- **Non-pregnant adult female ranges:** Sex-stratified female ranges (hemoglobin, RBC, creatinine, HDL) apply to non-pregnant adults; pregnancy alters reference intervals.
- **Institutional variation in critical values:** Critical-value thresholds differ between institutions (as shown in the ARUP vs. UMich comparison above).
- **Indian laboratory conventions:** Indian lab reports frequently report **Blood Urea** rather than **BUN** (Blood Urea Nitrogen), and use `cells/cumm` or `million/cumm`. In `configs/synthetic_ranges.yaml` (lines 177–178), `Blood Urea`, `Urea`, and `BUN` are currently aliases of `blood_urea`; separating `blood_urea` and `bun` (or adding a cited conversion) is proposed before Phase 5.

## 5. Terms-of-Use Status and Next Steps
- The current `data/reference/clinical_ranges.yaml` is a **development-only** table (`distribution: "development only; not for redistribution or publication until terms are resolved"`).
- **Next steps:** Consult the project guide/institution regarding acceptable clinical reference sources; prefer sources with clear, permissive reuse terms; and allow the clinician reviewer (doctor or medical student) to supply or approve reference intervals from an open/shareable clinical guideline or institutional source before Phase 5 or publication.
