"""Task 3 & 4: Memory-efficient, resumable batch preprocessing pipeline for CHB-MIT.

Processes all eligible 18-channel recordings sequentially, applies 0.5-40 Hz bandpass
+ 60 Hz notch filtering, segments into 5-second (1280-sample) windows at 256 Hz,
applies boundary-exclusion labeling, computes signal-quality flags, and saves
compressed NPZ arrays + CSV metadata.
"""

from __future__ import annotations

import gc
import logging
import sys
import time
from pathlib import Path

import mne
import numpy as np
import pandas as pd

ROOT = Path("AI-ML/datasets")
RAW = ROOT / "raw"
PROCESSED = ROOT / "processed"
WINDOWS_DIR = PROCESSED / "windows"
LOG_CSV = PROCESSED / "batch_preprocessing_log.csv"
EXCLUDED_CSV = PROCESSED / "excluded_recordings.csv"
LOG_FILE = PROCESSED / "batch_preprocessing.log"

WINDOW_SEC = 5
TARGET_SFREQ = 256.0
SAMPLES_PER_WINDOW = int(WINDOW_SEC * TARGET_SFREQ)  # 1280


def setup_logging() -> logging.Logger:
    PROCESSED.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("batch_preprocess")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()
    fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s")
    fh = logging.FileHandler(LOG_FILE, encoding="utf-8")
    fh.setFormatter(fmt)
    sh = logging.StreamHandler(sys.stdout)
    sh.setFormatter(fmt)
    logger.addHandler(fh)
    logger.addHandler(sh)
    return logger


def parse_channel_positions(pos_str: str) -> list[int]:
    """Parse 'FP1-F7:1;F7-T7:2;...' into 0-based channel indices."""
    indices: list[int] = []
    for item in str(pos_str).split(";"):
        if ":" in item:
            _, pos = item.rsplit(":", 1)
            indices.append(int(pos) - 1)
    return indices


def label_windows(
    n_windows: int,
    seizure_intervals: list[tuple[float, float]],
    window_sec: int = WINDOW_SEC,
) -> tuple[np.ndarray, int]:
    """Label 5s windows: 1=seizure, 0=non-seizure, -1=boundary-excluded."""
    labels = np.zeros(n_windows, dtype=np.int8)
    boundary_discarded = 0
    for w_idx in range(n_windows):
        w_start = w_idx * window_sec
        w_end = w_start + window_sec
        for s_start, s_end in seizure_intervals:
            if w_start >= s_start and w_end <= s_end:
                labels[w_idx] = 1
                break
            if max(w_start, s_start) < min(w_end, s_end):
                labels[w_idx] = -1
                boundary_discarded += 1
                break
    return labels, boundary_discarded


def main() -> int:
    logger = setup_logging()
    WINDOWS_DIR.mkdir(parents=True, exist_ok=True)

    manifest = pd.read_csv(PROCESSED / "chbmit_dataset_manifest.csv")
    annotations = pd.read_csv(PROCESSED / "chbmit_annotations.csv")

    eligible_mask = (
        (manifest["eligible_for_standard_18ch"] == True)
        & (manifest["annotation_available"] == True)
    )
    eligible = manifest[eligible_mask].copy()
    excluded = manifest[~eligible_mask].copy()
    excluded.to_csv(EXCLUDED_CSV, index=False)
    logger.info(f"Eligible recordings: {len(eligible)} | Excluded/held: {len(excluded)}")

    # Resume support
    completed_files: set[str] = set()
    existing_rows: list[dict] = []
    if LOG_CSV.exists():
        prev_df = pd.read_csv(LOG_CSV)
        for _, r in prev_df.iterrows():
            if r.get("status") == "success" and Path(str(r.get("npz_path", ""))).exists():
                completed_files.add(str(r["filename"]))
                existing_rows.append(r.to_dict())
        logger.info(f"Resuming: {len(completed_files)} recordings already completed.")

    results = list(existing_rows)
    total = len(eligible)

    for idx, (_, row) in enumerate(eligible.iterrows(), start=1):
        fname = str(row["filename"])
        patient_id = str(row["patient_id"])
        if fname in completed_files:
            continue

        t0 = time.perf_counter()
        edf_path = RAW / str(row["dataset_relative_path"])
        out_dir = WINDOWS_DIR / patient_id
        out_dir.mkdir(parents=True, exist_ok=True)
        npz_path = out_dir / f"{Path(fname).stem}.npz"

        try:
            pick_indices = parse_channel_positions(row["channel_positions"])
            if len(pick_indices) != 18:
                raise ValueError(f"Expected 18 channels, got {len(pick_indices)}")

            file_anns = annotations[
                (annotations["patient_id"] == patient_id)
                & (annotations["filename"] == fname)
                & (annotations["seizure_start_seconds"].notna())
            ]
            seizure_intervals = list(
                zip(file_anns["seizure_start_seconds"], file_anns["seizure_end_seconds"])
            )

            raw = mne.io.read_raw_edf(str(edf_path), preload=False, verbose="ERROR")
            sfreq = float(raw.info["sfreq"])
            if sfreq != TARGET_SFREQ:
                raw.close()
                raise ValueError(f"Unexpected sfreq {sfreq} Hz")

            data = raw.get_data(picks=pick_indices)
            raw.close()

            data = mne.filter.filter_data(
                data, sfreq=sfreq, l_freq=0.5, h_freq=40.0, verbose="ERROR"
            )
            data = mne.filter.notch_filter(
                data, Fs=sfreq, freqs=60.0, verbose="ERROR"
            )

            n_windows = data.shape[1] // SAMPLES_PER_WINDOW
            trimmed = data[:, : n_windows * SAMPLES_PER_WINDOW]
            windows = trimmed.reshape(18, n_windows, SAMPLES_PER_WINDOW).transpose(1, 0, 2)

            labels, boundary_discarded = label_windows(n_windows, seizure_intervals)
            valid_mask = labels != -1
            X = windows[valid_mask].astype(np.float32)
            y = labels[valid_mask].astype(np.int8)

            # Signal-quality checks
            non_finite_mask = np.isnan(X).any(axis=(1, 2)) | np.isinf(X).any(axis=(1, 2))
            non_finite_count = int(non_finite_mask.sum())
            if non_finite_count > 0:
                X = X[~non_finite_mask]
                y = y[~non_finite_mask]

            flatline_count = int((X.std(axis=2) < 1e-7).any(axis=1).sum()) if len(X) else 0
            high_amp_count = int((np.abs(X).max(axis=(1, 2)) > 5e-4).sum()) if len(X) else 0

            np.savez_compressed(npz_path, X=X, y=y)

            elapsed = time.perf_counter() - t0
            results.append(
                {
                    "patient_id": patient_id,
                    "filename": fname,
                    "status": "success",
                    "sfreq_hz": sfreq,
                    "total_windows": n_windows,
                    "seizure_windows": int((y == 1).sum()),
                    "non_seizure_windows": int((y == 0).sum()),
                    "boundary_discarded": boundary_discarded,
                    "non_finite_dropped": non_finite_count,
                    "flatline_flagged": flatline_count,
                    "high_amp_flagged": high_amp_count,
                    "npz_path": str(npz_path),
                    "time_sec": round(elapsed, 2),
                    "error": "",
                }
            )

            del data, trimmed, windows, X, y
            gc.collect()

        except Exception as exc:
            elapsed = time.perf_counter() - t0
            logger.error(f"Failed {fname}: {exc}")
            results.append(
                {
                    "patient_id": patient_id,
                    "filename": fname,
                    "status": "failed",
                    "sfreq_hz": 0.0,
                    "total_windows": 0,
                    "seizure_windows": 0,
                    "non_seizure_windows": 0,
                    "boundary_discarded": 0,
                    "non_finite_dropped": 0,
                    "flatline_flagged": 0,
                    "high_amp_flagged": 0,
                    "npz_path": "",
                    "time_sec": round(elapsed, 2),
                    "error": str(exc),
                }
            )

        if len(results) % 25 == 0 or idx == total:
            pd.DataFrame(results).to_csv(LOG_CSV, index=False)
            logger.info(f"Processed {len(results)}/{total} recordings.")

    pd.DataFrame(results).to_csv(LOG_CSV, index=False)
    logger.info("Batch preprocessing complete.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
