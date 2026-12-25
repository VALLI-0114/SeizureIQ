# Siena Scalp EEG — Pilot Preprocessing & Validation Report

## 1. Pilot Configuration
- **Config version:** `siena-v1.0.0-prep-1`
- **Channels selected:** 19 verified common scalp EEG channels (`['FP1', 'FP2', 'F3', 'F4', 'C3', 'C4', 'P3', 'P4', 'O1', 'O2', 'F7', 'F8', 'T3', 'T4', 'T5', 'T6', 'FZ', 'CZ', 'PZ']`)
- **Filtering:** Butterworth order-4 zero-phase SOS bandpass (0.5–40.0 Hz) + conditional 50 Hz notch (PSD ratio threshold `3.0`)
- **Resampling:** Anti-aliased `scipy.signal.resample_poly` (512 Hz → 256 Hz)
- **Windowing:** 5 s non-overlapping (`1280` samples/channel)

## 2. Pilot Results (5 Representative Recordings)
| Recording | Orig/Out Hz | Shape | Seizure | Non-Seizure | Boundary | 50Hz PSD Ratio | Notch | Max µV | Flag | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| PN00-1.edf | 512.0/256.0 | (525, 19, 1280) | 13 | 510 | 2 | 1.298 | False | 1326.523 | WARNING | PASS |
| PN06-1.edf | 512.0/256.0 | (1923, 19, 1280) | 12 | 1909 | 2 | 4.012 | True | 4383.492 | MANUAL_REVIEW | PASS |
| PN10-1.edf | 512.0/256.0 | (1996, 19, 1280) | 13 | 1982 | 1 | 1.371 | False | 5646.079 | MANUAL_REVIEW | PASS |
| PN12-1.2.edf | 512.0/256.0 | (1954, 19, 1280) | 25 | 1927 | 2 | 0.906 | False | 3557.321 | MANUAL_REVIEW | PASS |
| PN14-1.edf | 512.0/256.0 | (1573, 19, 1280) | 4 | 1567 | 2 | 1.11 | False | 2184.394 | MANUAL_REVIEW | PASS |

## 3. Overall Pilot Gate Decision
- **All shape/finite/seizure-alignment checks passed:** `YES`
- **Representative onset/offset plots saved under:** `AI-ML/datasets/siena/pilot/plots/`
- **Gate status:** `APPROVED — Proceed to full batch preprocessing`
