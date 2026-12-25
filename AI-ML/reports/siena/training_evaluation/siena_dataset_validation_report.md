# Siena Stage 2 — Task 1: Dataset Loading & Validation Report

## 1. Summary
- **Preprocessed NPZ files loaded:** `40 / 40` (`0` corrupted)
- **Patients represented:** `14` (`['PN00', 'PN01', 'PN03', 'PN05', 'PN06', 'PN07', 'PN09', 'PN10', 'PN11', 'PN12', 'PN13', 'PN14', 'PN16', 'PN17']`)
- **Unique recordings:** `40`
- **Window shapes `(channels, samples)`:** `{(19, 1280): 40}`
- **Sampling frequencies (Hz):** `{256.0: 40}`
- **Channel-order mismatches:** `0`
- **Non-finite (`NaN`/`Inf`) recordings:** `0`
- **Duplicate global window IDs:** `0`
- **Recordings missing from split manifest:** `[]`

## 2. Channel Format Note vs. CHB-MIT
- **CHB-MIT:** `(N, 18, 1280)` — 18 longitudinal bipolar channel pairs.
- **Siena:** `(N, 19, 1280)` — 19 unipolar 10-20 scalp EEG electrodes (`['FP1', 'FP2', 'F3', 'F4', 'C3', 'C4', 'P3', 'P4', 'O1', 'O2', 'F7', 'F8', 'T3', 'T4', 'T5', 'T6', 'FZ', 'CZ', 'PZ']`).
- **Decision:** All 19 verified connected Siena channels are retained directly (zero dropped channels, zero fabricated channels). Deep learning architectures (`CNN1D`, `CNNLSTM`, `LightCNN1D`) and feature extraction accept `in_channels=19` dynamically.

## 3. Window & Label Counts
- **Total raw processed windows:** `101019` (`seizure=519`, `non_seizure=100417`, `boundary=83`)
- **All-zero/near-zero dropout windows identified & excluded:** `16` (`PN10-7.8.9`, `450–530 s`)
- **Model-ready windows (`include_standard == True`):** **`100920`** (`seizure=519`, `non_seizure=100401`, seizure rate **`0.5143%`**)
