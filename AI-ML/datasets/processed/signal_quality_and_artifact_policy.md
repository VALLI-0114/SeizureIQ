# Signal-Quality and Artifact-Handling Policy (CHB-MIT, Reconciled)

## 1. Implemented Preprocessing & Filtering (`batch_preprocess.py`)
- **Channels:** 18 standardized bipolar channels (`standard_channels.py`).
- **Sampling Rate:** 256 Hz.
- **Bandpass Filter:** 0.5–40.0 Hz (`mne.filter.filter_data`).
- **Notch Filter:** 60.0 Hz (`mne.filter.notch_filter`).
- **Windowing:** 5-second non-overlapping windows (`1,280` samples/channel).
- **Boundary Exclusion:** Windows partially overlapping seizure onset/offset are discarded (`label = -1`).

## 2. Implemented Quality & Artifact Rules
1. **`non_finite` (DROPPED):** Windows with `NaN` or `Inf` are dropped during preprocessing.
2. **`flatline_channel` (FLAGGED):** Any channel with `std < 0.1 µV` (`1e-7 V`) over a 5s window.
3. **`high_amplitude` (FLAGGED):** Any window with peak `|x| > 500 µV` (`5e-4 V`).
4. **`extreme_amplitude` (AUDITED):** Any window with peak `|x| > 1500 µV` (`1.5e-3 V`).
5. **Manual Review Rule:** Recordings with `> 20%` flagged windows (`flatline_windows + high_amp_windows`) are marked `manual_review_flagged = True` in `full_dataset_signal_quality_audit.csv` for downstream weighting/inspection.
