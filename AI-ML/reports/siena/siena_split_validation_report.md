# Siena Scalp EEG — Patient-Independent Split Validation Report

## 1. Split Protocol
- **Strategy:** Strict patient-independent split (zero patient, recording, or window leakage)
- **Target proportions:** train=70%, val=15%, test=15%
- **Random seed:** `42`
- **Status:** `PROVISIONAL_VALID_WITH_SMALL_COHORT_LIMITATION`

## 2. Partition Summary
| Split | Patients | Patient IDs | Recordings | Seizure Win | Non-Seizure Win | Boundary Win | Seizure % (excl. bnd) |
|---|---|---|---|---|---|---|---|
| train | 10 | `PN00, PN01, PN03, PN05, PN07, PN10, PN11, PN13, PN14, PN16` | 27 | 344 | 78913 | 63 | 0.434% |
| val | 2 | `PN12, PN17` | 5 | 84 | 7987 | 7 | 1.0408% |
| test | 2 | `PN06, PN09` | 8 | 91 | 13517 | 13 | 0.6687% |

## 3. Overlap Verification
- **Patient overlap:** `train∩val=0`, `train∩test=0`, `val∩test=0`
- **Recording overlap:** `train∩val=0`, `train∩test=0`, `val∩test=0`

## 4. Scientific Feasibility Note (14-Patient Cohort)
- With only **14 patients** total, a single 70/15/15 split places only **2 patients in validation** and **2 patients in test**. Variance across test estimates will be high and heavily dependent on which patients fall into test.
- **Recommended evaluation protocol for Stage 2 model development:** Use **Leave-One-Patient-Out Cross-Validation (LOPO-CV)** or **5-fold / 7-fold patient-grouped CV** as the primary benchmark, keeping this fixed 70/15/15 split only for rapid prototyping / debugging.
- **Window-level splitting was explicitly NOT used**, as it causes severe patient-signature leakage.
