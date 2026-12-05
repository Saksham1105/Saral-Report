# Reference Verification Pass (`docs/reference_verification.md`)

Second verification pass performed on **2026-11-29** by re-opening every source URL and comparing against `data/reference/clinical_ranges.yaml`.

| Entry | Type | Value in File | Value on Opened Page | Match | Notes |
| --- | --- | --- | --- | --- | --- |
| `hemoglobin` (M) | fallback | `13.8 - 17.2 g/dL` | `13.8 to 17.2 grams per deciliter (g/dL)` | Yes | `003645.htm` |
| `hemoglobin` (F) | fallback | `12.1 - 15.1 g/dL` | `12.1 to 15.1 g/dL` | Yes | `003645.htm` |
| `wbc_count` | fallback | `4.5 - 11.0 10^3/uL` | `4,500 to 11,000 cells/mcL` | Yes | `003642.htm` (`x 0.001`) |
| `rbc_count` (M) | fallback | `4.6 - 6.2 10^6/uL` | `4.6 to 6.2 million cells/mcL` | Yes | `003642.htm` |
| `rbc_count` (F) | fallback | `4.2 - 5.4 10^6/uL` | `4.2 to 5.4 million cells/mcL` | Yes | `003642.htm` |
| `platelet_count` | fallback | `150.0 - 400.0 10^3/uL` | `150,000 to 400,000 platelets per microliter (mcL)` | Yes | `003647.htm` |
| `total_cholesterol` | fallback | `< 200.0 mg/dL` | `Less than 200 mg/dL` | Yes | `cholesterol-levels/` |
| `ldl_cholesterol` | fallback | `< 100.0 mg/dL` | `Less than 100 mg/dL` | Yes | `cholesterol-levels/` |
| `hdl_cholesterol` (M) | fallback | `>= 40.0 mg/dL` | `Levels less than 40 mg/dL are considered low` | Yes | `cholesterol-levels/` |
| `hdl_cholesterol` (F) | fallback | `>= 50.0 mg/dL` | `Levels less than 50 mg/dL are considered low` | Yes | `cholesterol-levels/` |
| `triglycerides` | fallback | `< 150.0 mg/dL` | `Normal: Less than 150 mg/dL` | Yes | `003493.htm` |
| `tsh` | fallback | `0.4 - 4.8 uIU/mL` | `0.4 to 4.8 microunits per milliliter (µU/mL)` | Yes | `003684.htm` |
| `free_t4` | fallback | `0.8 - 1.9 ng/dL` | `0.8 to 1.9 nanograms per deciliter (ng/dL)` | Yes | `003517.htm` |
| `free_t3` | fallback | `2.1 - 4.4 pg/mL` | `Free T3 -- 210 to 440 picograms per deciliter (pg/dL)` | Yes | `003687.htm` (confirmed Free T3, not Total T3; `0.01` conversion) |
| `total_bilirubin` | fallback | `0.1 - 1.2 mg/dL` | `Total bilirubin: 0.1 to 1.2 mg/dL` | Yes | `003479.htm` |
| `alt_sgpt` | fallback | `4.0 - 36.0 U/L` | `4 to 36 U/L` | Yes | `003473.htm` |
| `ast_sgot` | fallback | `8.0 - 33.0 U/L` | `8 to 33 U/L` | Yes | `003472.htm` |
| `alkaline_phosphatase` | fallback | `40.0 - 129.0 U/L` | `40 to 129 international units per liter (IU/L)` | Yes | `003470.htm` |
| `serum_creatinine` (M) | fallback | `0.7 - 1.3 mg/dL` | `0.7 to 1.3 mg/dL for men` | Yes | `003475.htm` |
| `serum_creatinine` (F) | fallback | `0.5 - 0.95 mg/dL` | `0.5 to 0.95 mg/dL for women` | Yes | `003475.htm` |
| `blood_urea` | fallback | **Removed (`none found`)** | `6 to 20 mg/dL` was BUN (`003474.htm`), not Blood Urea | **Fixed** | Removed BUN range from `blood_urea` |
| `serum_potassium` | fallback | `3.7 - 5.2 mEq/L` | `3.7 to 5.2 milliequivalents per liter (mEq/L)` | Yes | `003484.htm` |
| `serum_sodium` | fallback | `135.0 - 145.0 mEq/L` | `135 to 145 milliequivalents per liter (mEq/L)` | Yes | `003481.htm` |
| `fasting_glucose` | fallback | `70.0 - 99.0 mg/dL` | `70 to 99 mg/dL` | Yes | `003482.htm` |
| `hba1c` | fallback | `< 5.7 %` | `Normal (no diabetes): Less than 5.7%` | Yes | `003640.htm` |
| `hemoglobin` (ARUP) | critical | `<7.0 g/dL` | `Hemoglobin (≥7 days to adult)* <7.0 g/dL` | Yes | ARUP PDF Page 1 |
| `wbc_count` (ARUP) | critical | `<=2.0 or >=40.0 10^3/uL` | `White Blood Cell Count* ≤2.0 or ≥40 x 103 /µL` | Yes | ARUP PDF Page 1 |
| `platelet_count` (ARUP) | critical | `<=20 or >=1000 10^3/uL` | `Platelet Count* ≤20 or ≥1000 x 103 /µL` | Yes | ARUP PDF Page 1 |
| `total_bilirubin` (ARUP) | critical | `>15.0 mg/dL` | `Bilirubin, Total >15 mg/dL` (no age qualifier on row) | Yes | ARUP PDF Page 1 (contrast UMich newborn-only) |
| `serum_potassium` (ARUP) | critical | `<3.0 or >6.1 mEq/L` | `Potassium <3.0 or >6.1 mmol/L` | Yes | ARUP PDF Page 1 |
| `serum_sodium` (ARUP) | critical | `<120 or >160 mEq/L` | `Sodium <120 or >160 mmol/L` | Yes | ARUP PDF Page 1 |
| `fasting_glucose` (ARUP) | critical | `<55 or >450 mg/dL` | `Glucose (>30 days to adult) <55 or >450 mg/dL` | Yes | ARUP PDF Page 1 |
| `postprandial_glucose` (ARUP) | critical | `<55 or >450 mg/dL` | `Glucose (>30 days to adult) <55 or >450 mg/dL` | Yes | Tagged *inferred from generic glucose entry* |
| Unit conversions (9) | conversion | `0.001`, `1.0`, `0.01` | Confirmed exact metric/unit definitions on opened pages | Yes | `003642`, `003647`, `003684`, `003470`, `003484`, `003687` |
