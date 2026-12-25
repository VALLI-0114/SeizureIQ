# Siena Scalp EEG — Final Dataset Integrity Validation Report

## 1. Structural & Metadata Audit (Re-opened from Disk)
- **Config version verified:** `siena-v1.0.0-prep-1`
- **Canonical channel order (19 ch):** `['FP1', 'FP2', 'F3', 'F4', 'C3', 'C4', 'P3', 'P4', 'O1', 'O2', 'F7', 'F8', 'T3', 'T4', 'T5', 'T6', 'FZ', 'CZ', 'PZ']`
- **Processed NPZ files verified:** 40
- **Shape errors (expected `(N, 19, 1280)`):** 0
- **Sampling frequency errors (expected `256.0` Hz):** 0
- **Channel order mismatches:** 0
- **Non-finite (`NaN`/`Inf`) files:** 0
- **Invalid label values:** 0
- **Metadata parity mismatches:** 0
- **Config version mismatches:** 0
- **Duplicate global window IDs:** 0

## 2. Final Window & Class Distribution
- **Total validated windows:** 101019
- **SEIZURE (`1`):** 519 (0.5138%)
- **NON_SEIZURE (`0`):** 100417 (99.4041%)
- **UNCERTAIN_BOUNDARY (`-1`):** 83 (0.0822%)

## 3. Patient-Level Accounting
| Patient | Total EDF | Processed | Excluded/Held | Total Win | Seizure | Non-Seizure | Boundary |
|---|---|---|---|---|---|---|---|
| PN00 | 5 | 4 | 1 | 1833 | 50 | 1777 | 6 |
| PN01 | 1 | 1 | 0 | 9711 | 24 | 9683 | 4 |
| PN03 | 2 | 2 | 0 | 17443 | 46 | 17393 | 4 |
| PN05 | 3 | 3 | 0 | 4344 | 18 | 4320 | 6 |
| PN06 | 5 | 5 | 0 | 8692 | 53 | 8631 | 8 |
| PN07 | 1 | 1 | 0 | 6289 | 12 | 6275 | 2 |
| PN09 | 3 | 3 | 0 | 4929 | 38 | 4886 | 5 |
| PN10 | 6 | 6 | 0 | 13481 | 59 | 13399 | 23 |
| PN11 | 1 | 1 | 0 | 1735 | 10 | 1723 | 2 |
| PN12 | 3 | 3 | 0 | 4389 | 55 | 4329 | 5 |
| PN13 | 3 | 3 | 0 | 6238 | 50 | 6183 | 5 |
| PN14 | 4 | 4 | 0 | 14733 | 30 | 14696 | 7 |
| PN16 | 2 | 2 | 0 | 3513 | 45 | 3464 | 4 |
| PN17 | 2 | 2 | 0 | 3689 | 29 | 3658 | 2 |

## 4. Overall Verdict
- **Integrity Gate:** `PASS — ALL CHECKS SATISFIED`
