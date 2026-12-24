# Stage 1 Completion & Sign-Off Report (SeizureIQ)

## 1. Preprocessing Configuration
- **Dataset:** CHB-MIT Scalp EEG Database v1.0.0 (PhysioNet, 42.62 GB, 856 files, SHA256-verified)
- **Standardization:** 18 bipolar channels, 256 Hz, 0.5–40 Hz bandpass + 60 Hz notch, 5-second windows (`1,280` samples/channel), boundary-overlapping windows discarded.

## 2. Dataset & Exclusion Summary
- **Eligible recordings processed:** 673 / 673 (0 failed)
- **Excluded/held recordings:** 13 (non-standard channel layouts or missing annotations; preserved in `excluded_recordings.csv`)
- **Total 5-second windows:** 698535 (Seizure: 2081, Non-seizure: 696454)
- **Boundary windows discarded:** 291

## 3. Signal-Quality Audit Summary (`full_dataset_signal_quality_audit.csv`)
- **Flatline-flagged windows (`< 0.1 µV`):** 456
- **High-amplitude-flagged windows (`> 500 µV`):** 148464
- **Extreme-amplitude windows (`> 1500 µV`):** 6389
- **Recordings flagged for manual review (`> 20%` flagged):** 256

## 4. Patient-Independent Splits
- **Train:** 18 patients, 527 recordings, 1732 seizure / 556946 non-seizure windows
- **Validation:** 3 patients, 95 recordings, 180 seizure / 67909 non-seizure windows
- **Test:** 3 patients, 51 recordings, 169 seizure / 71599 non-seizure windows

## 5. Limitations & Sign-Off
- Strong class imbalance (~0.30% seizure windows) requires class weighting or focal loss in Stage 2 model training.
- Flagged high-amplitude/flatline windows are retained in NPZ arrays and tracked in `full_dataset_signal_quality_audit.csv` for optional filtering during training.
- **Stage 1 Status:** **COMPLETE & VERIFIED** — Ready for Stage 2 (Model Training).
