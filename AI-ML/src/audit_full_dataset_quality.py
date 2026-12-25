from pathlib import Path
import numpy as np
import pandas as pd

PROCESSED = Path("AI-ML/datasets/processed")
LOG_CSV = PROCESSED / "batch_preprocessing_log.csv"
OUTPUT_CSV = PROCESSED / "full_dataset_signal_quality_audit.csv"
OUTPUT_MD = PROCESSED / "full_dataset_signal_quality_report.md"

FLATLINE_THRESHOLD_V = 1e-7
HIGH_AMPLITUDE_THRESHOLD_V = 5e-4
EXTREME_AMPLITUDE_THRESHOLD_V = 1.5e-3
MANUAL_REVIEW_PERCENT = 20.0


def main():
    log = pd.read_csv(LOG_CSV)
    successful = log[log["status"] == "success"].copy()

    results = []

    for index, row in enumerate(successful.itertuples(index=False), start=1):
        npz_path = Path(row.npz_path)

        if not npz_path.is_absolute() and not npz_path.exists():
            npz_path = Path.cwd() / npz_path

        if not npz_path.exists():
            npz_path = (
                PROCESSED / "windows" / str(row.patient_id)
                / (Path(str(row.filename)).stem + ".npz")
            )

        if not npz_path.exists():
            raise FileNotFoundError(f"Missing NPZ: {npz_path}")

        with np.load(npz_path) as saved:
            X = saved["X"]
            y = saved["y"]

            if X.ndim != 3 or X.shape[1:] != (18, 1280):
                raise ValueError(
                    f"Unexpected shape in {npz_path}: {X.shape}"
                )

            if len(X) != len(y):
                raise ValueError(f"X/y length mismatch: {npz_path}")

            nonfinite_mask = ~np.isfinite(X).all(axis=(1, 2))
            nonfinite_windows = int(nonfinite_mask.sum())

            if nonfinite_windows:
                raise ValueError(
                    f"Non-finite windows remain in {npz_path}: "
                    f"{nonfinite_windows}"
                )

            channel_std = X.std(axis=2)

            flatline_by_window = (
                channel_std < FLATLINE_THRESHOLD_V
            ).any(axis=1)

            high_amp_by_window = (
                np.abs(X).max(axis=(1, 2))
                > HIGH_AMPLITUDE_THRESHOLD_V
            )

            extreme_by_window = (
                np.abs(X).max(axis=(1, 2))
                > EXTREME_AMPLITUDE_THRESHOLD_V
            )

            review_by_window = (
                flatline_by_window | high_amp_by_window
            )

            flatline_channels_entire_recording = (
                channel_std < FLATLINE_THRESHOLD_V
            ).all(axis=0)

            total = len(X)
            review_count = int(review_by_window.sum())

            review_percent = (
                review_count / total * 100 if total else 0.0
            )

            results.append({
                "patient_id": row.patient_id,
                "filename": row.filename,
                "total_saved_windows": total,
                "seizure_windows": int((y == 1).sum()),
                "non_seizure_windows": int((y == 0).sum()),
                "flatline_flagged_windows": int(flatline_by_window.sum()),
                "high_amplitude_flagged_windows": int(high_amp_by_window.sum()),
                "extreme_amplitude_windows": int(extreme_by_window.sum()),
                "combined_review_windows": review_count,
                "combined_review_percent": round(review_percent, 4),
                "manual_review_required": (
                    review_percent > MANUAL_REVIEW_PERCENT
                ),
                "flatline_channels_entire_recording": int(
                    flatline_channels_entire_recording.sum()
                ),
                "nonfinite_windows_remaining": nonfinite_windows,
                "max_absolute_amplitude_uV": round(
                    float(np.abs(X).max()) * 1e6, 3
                ) if total else 0.0,
                "npz_path": str(npz_path),
            })

        if index % 25 == 0 or index == len(successful):
            print(f"Audited {index}/{len(successful)} recordings")

    audit = pd.DataFrame(results)
    audit.to_csv(OUTPUT_CSV, index=False)

    total_windows = int(audit["total_saved_windows"].sum())
    total_extreme = int(audit["extreme_amplitude_windows"].sum())
    review_recordings = int(audit["manual_review_required"].sum())
    flatline_recordings = int(
        (audit["flatline_channels_entire_recording"] > 0).sum()
    )

    report = f"""# Full-Dataset Signal-Quality Audit

- Successful recordings audited: {len(audit)}
- Total saved windows: {total_windows}
- Windows exceeding 1500 uV: {total_extreme}
- Recordings exceeding the 20% manual-review threshold: {review_recordings}
- Recordings with at least one channel flatline throughout: {flatline_recordings}

## Thresholds

- Flatline: channel standard deviation < 0.1 uV
- High amplitude: peak absolute amplitude > 500 uV
- Extreme amplitude: peak absolute amplitude > 1500 uV
- Manual review: more than 20% of saved windows flagged by flatline or high amplitude.

## Important

These are signal-quality screening flags, not clinical artifact diagnoses.
Flagged windows have not been removed from the existing training dataset.
The audit uses saved windows after boundary exclusion and non-finite removal.
"""

    OUTPUT_MD.write_text(report, encoding="utf-8")

    print("\n========== FULL DATASET QUALITY AUDIT ==========")
    print("Recordings audited:", len(audit))
    print("Total saved windows:", total_windows)
    print("Extreme-amplitude windows:", total_extreme)
    print("Manual-review recordings:", review_recordings)
    print("Recordings with persistent flatline channels:", flatline_recordings)
    print("\nSaved:", OUTPUT_CSV)
    print("Saved:", OUTPUT_MD)


if __name__ == "__main__":
    main()
