# SeizureIQ — Siena Scalp EEG Preprocessing Protocol

## 1. Scope & Separation from CHB-MIT
- This protocol governs **Stage 1** preparation of the **Siena Scalp EEG Database v1.0.0** (`10.13026/5d4a-j060`, CC BY 4.0).
- All Siena scripts, raw EDFs, metadata, processed NPZ arrays, quality audits, splits, and reports are stored separately from CHB-MIT under `AI-ML/datasets/siena/`, `AI-ML/preprocessing/siena/`, `AI-ML/reports/siena/`, and `Documentation/dataset-preparation/siena/`.
- Existing CHB-MIT files under `AI-ML/src/` and `AI-ML/datasets/processed/` remain unmodified.

## 2. Pipeline Stages & Data Flow
1. **Collection & Provenance (`download_siena.py`)**: Resumable HTTP Range downloads from `https://physionet.org/files/siena-scalp-eeg/1.0.0/` preserving original directory hierarchy and verifying SHA-256 against official `SHA256SUMS.txt`.
2. **Integrity Verification (`verify_siena.py`)**: Full post-download SHA-256 verification of all expected files into `siena_checksum_verification.csv`.
3. **Inventory (`build_inventory.py`)**: Header-only EDF inspection (`preload=False`) recording duration, sampling frequency, channel count/labels, sample counts, and EDF start date/time.
4. **Annotation Extraction & Validation (`extract_annotations.py`)**: Parses `Seizures-list-PNxx.txt` using strict `HH.MM.SS` clock parsing (never decimal hours), handles midnight rollovers, validates onset < offset and bounds against EDF duration, flags ambiguous/malformed/missing entries into `siena_annotation_review.csv`, and never assigns negative labels without verified annotation coverage.
5. **Channel Audit & Harmonization (`audit_channels.py`)**: Audits raw EDF headers directly, classifies EEG vs ECG vs physiological vs auxiliary channels, documents 10-20 vs 10-10 nomenclature (`T3/T4/T5/T6` vs `T7/T8/P7/P8`) and unipolar vs bipolar reference mismatch against CHB-MIT, and derives the canonical common Siena scalp EEG channel list without interpolation or fabrication.
6. **Signal Preprocessing (`eeg_preprocessor.py`, `preprocessing_config.yaml`)**:
   - Channel-by-channel processing in `float64` (stored as `float32`) to stay well within limited RAM (~3.8 GiB available).
   - Conditional 50 Hz IIR notch (`iirnotch` → SOS, `sosfiltfilt`, bandwidth 2 Hz) triggered when median PSD ratio in `[49, 51]` Hz vs flanking bands exceeds configured threshold (`3.0`).
   - Butterworth order-4 zero-phase SOS bandpass filter (`0.5–40.0 Hz`, `sosfiltfilt`).
   - Anti-aliased rational resampling via `scipy.signal.resample_poly` (`512 Hz → 256 Hz`, `up=1, down=2`).
7. **Windowing & Labeling (`window_generator.py`, `annotation_labeler.py`)**:
   - Non-overlapping 5-second windows (`1280` samples/channel at `256 Hz`), shape `(N, C, 1280)`.
   - Stable globally unique window IDs: `siena:<patient>:<recording>:s<start_sample>:<config_version>`.
   - Labels: `1 = SEIZURE` (fully contained), `0 = NON_SEIZURE` (verified annotation coverage, outside all seizures), `-1 = UNCERTAIN_BOUNDARY` (partial overlap), `-2 = HELD_UNVERIFIED` (missing/ambiguous/malformed annotation — excluded from automatic negative training sets).
8. **Quality Auditing (`signal_quality.py`)**: Non-destructive flagging (`PASS`, `WARNING`, `MANUAL_REVIEW`, `INVALID`) for non-finite values, flatline/constant channels, high/extreme amplitude, peak-to-peak excursions, excessive variance, high-frequency noise, and raw discontinuities.
9. **Pilot Validation (`pilot_validation.py`)**: Representative multi-patient pilot check + onset/offset waveform plots before full batch run.
10. **Batch Preprocessing (`batch_preprocessor.py`)**: Sequential, resumable, duplicate-safe processing with immediate post-write NPZ verification and per-recording CSV checkpointing.
11. **Final Integrity Audit (`validate_outputs.py`)**: Re-opens every saved NPZ on disk to verify shapes, sampling rate, channel order, finiteness, label values, global window uniqueness, and metadata CSV parity.
12. **Patient-Independent Splitting (`create_patient_splits.py`)**: Deterministic seed-42 patient-level 70/15/15 split with zero leakage and explicit small-cohort (`14` patients) feasibility documentation recommending LOPO-CV / grouped k-fold CV for Stage 2.

## 3. Filter Edge Handling & Notes
- `scipy.signal.sosfiltfilt` uses odd-extension padding of length `3 * (2 * n_sections + 1 - min((b==0).sum(), (a==0).sum()))` per channel across the full continuous recording prior to segmentation, avoiding inter-window boundary ringing.
- `resample_poly(up=1, down=2)` uses a Kaiser-windowed FIR anti-aliasing lowpass filter prior to decimation by 2.
- Trailing samples shorter than one full 5-second window are dropped and logged in `trailing_samples_dropped`.
