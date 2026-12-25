# SeizureIQ — Stage 1 Completion Report: Siena Scalp EEG Dataset Preparation

See the full canonical report at [siena_completion_report.md](../../../AI-ML/reports/siena/siena_completion_report.md).

## Key Verified Outcomes
- **Download & SHA-256 verification:** `58 / 58 PASS` (`20.30 GiB`, `0` missing, `0` corrupt)
- **Inventory:** `41 / 41` EDFs (`141.02 hours`, `512.0 Hz`)
- **Annotations:** `47 / 47` parsed (`37` verified recordings, `4` held in blocking `NEEDS_REVIEW`)
- **Channel montage:** `19` core 10-20 scalp EEG channels connected on all `14 / 14` patients (`PN10`'s 10 unconnected extended pins excluded)
- **Pilot validation:** `5 / 5 PASS` (onset waveforms visually verified)
- **Batch preprocessing:** `37 / 37` eligible processed (`8.09 GiB`, `0` failed, `12` recordings notch-filtered at 50 Hz)
- **Integrity audit:** `PASS` (`89,168` windows: `495` seizure, `88,600` non-seizure, `73` boundary, `0` errors, `0` duplicates)
- **Patient-independent splits (seed `42`):** `train=10` pts, `val=2` pts, `test=2` pts (`0` overlap; `PROVISIONAL_VALID_WITH_SMALL_COHORT_LIMITATION`)
