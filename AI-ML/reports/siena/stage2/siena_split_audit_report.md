# Siena Stage 2 — Task 4: Patient-Independent Split Audit Report

## 1. Split Strategy
- **Unit of splitting:** Patient level (zero random window splitting)
- **Random seed:** `42` (from `AI-ML/preprocessing/siena/preprocessing_config.yaml`)
- **Cross-split patient overlap:** `train∩val=0`, `train∩test=0`, `val∩test=0` (Total: **`0`**)
- **Recording coverage:** `40 / 40` verified recordings (`PN00-3.edf` excluded in Stage 1)

## 2. Partition Summary
| Split | Patients | Patient IDs | Recordings | Seizure Win | Non-Seizure Win | Boundary Win |
|---|---:|---|---:|---:|---:|---:|
| `train` | 10 | `PN00, PN01, PN03, PN05, PN07, PN10, PN11, PN13, PN14, PN16` | 27 | 344 | 78913 | 63 |
| `val` | 2 | `PN12, PN17` | 5 | 84 | 7987 | 7 |
| `test` | 2 | `PN06, PN09` | 8 | 91 | 13517 | 13 |

## 3. Seizure Representation & Small-Cohort Note
- Every partition (`train`, `val`, `test`) contains multiple patients and substantial seizure windows (`344`, `84`, `91`).
- Because Siena contains only **14 patients**, a 14-fold Leave-One-Patient-Out CV manifest is also maintained at `AI-ML/datasets/siena/splits/siena_lopo_cv_manifest.csv` for future benchmarking.
