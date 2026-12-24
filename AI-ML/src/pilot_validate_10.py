"""Task 1: Validate EEG preprocessing on 10 representative CHB-MIT recordings.

Selects 10 recordings from different patients (mix of seizure and non-seizure,
varying seizure durations), verifies 18-channel mappings, runs filtering +
5-second windowing + boundary-exclusion labeling, and measures time & memory.
"""

from __future__ import annotations

import time
import tracemalloc
from pathlib import Path

import mne
import numpy as np
import pandas as pd

ROOT = Path("AI-ML/datasets")
RAW = ROOT / "raw"
PROCESSED = ROOT / "processed"

WINDOW_SEC = 5
TARGET_SFREQ = 256.0
SAMPLES_PER_WINDOW = int(WINDOW_SEC * TARGET_SFREQ)  # 1280


def parse_channel_positions(pos_str: str) -> list[tuple[str, int]]:
    """Parse 'FP1-F7:1;F7-T7:2;...' into [(name, 0-based-idx), ...]."""
    mapping: list[tuple[str, int]] = []
    for item in str(pos_str).split(";"):
        if ":" in item:
            name, pos = item.rsplit(":", 1)
            mapping.append((name.strip(), int(pos) - 1))
    return mapping


def select_10_recordings(manifest: pd.DataFrame, annotations: pd.DataFrame) -> pd.DataFrame:
    """Select 10 representative recordings from 10 different patients."""
    eligible = manifest[
        (manifest["eligible_for_standard_18ch"] == True)
        & (manifest["annotation_available"] == True)
    ].copy()

    # Compute total seizure duration per recording from annotations
    sz_anns = annotations[annotations["seizure_duration_seconds"].notna()]
    if not sz_anns.empty:
        ann_dur = (
            sz_anns.groupby(["patient_id", "filename"], as_index=False)["seizure_duration_seconds"]
            .sum()
            .rename(columns={"seizure_duration_seconds": "dur"})
        )
        eligible = eligible.merge(ann_dur, on=["patient_id", "filename"], how="left")
        eligible["dur"] = eligible["dur"].fillna(0.0)
    else:
        eligible["dur"] = 0.0

    seizure_df = eligible[eligible["has_seizure"] == True].sort_values("dur")
    non_seizure_df = eligible[eligible["has_seizure"] == False].sort_values(["patient_id", "filename"])

    selected_rows = []
    used_patients: set[str] = set()

    # Pick 5 seizure recordings with varying durations (short -> long) from distinct patients
    if len(seizure_df) >= 5:
        indices = np.linspace(0, len(seizure_df) - 1, num=min(len(seizure_df), 15), dtype=int)
        for idx in indices:
            row = seizure_df.iloc[idx]
            if row["patient_id"] not in used_patients:
                selected_rows.append(row)
                used_patients.add(row["patient_id"])
            if len(selected_rows) == 5:
                break

    # Pick 5 non-seizure recordings from 5 other distinct patients
    for _, row in non_seizure_df.iterrows():
        if row["patient_id"] not in used_patients:
            selected_rows.append(row)
            used_patients.add(row["patient_id"])
        if len(selected_rows) == 10:
            break

    return pd.DataFrame(selected_rows)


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
            # Fully inside seizure
            if w_start >= s_start and w_end <= s_end:
                labels[w_idx] = 1
                break
            # Partial overlap -> boundary exclusion
            if max(w_start, s_start) < min(w_end, s_end):
                labels[w_idx] = -1
                boundary_discarded += 1
                break

    return labels, boundary_discarded


def main() -> int:
    manifest = pd.read_csv(PROCESSED / "chbmit_dataset_manifest.csv")
    annotations = pd.read_csv(PROCESSED / "chbmit_annotations.csv")

    pilot_df = select_10_recordings(manifest, annotations)
    print(f"Selected {len(pilot_df)} pilot recordings from {pilot_df['patient_id'].nunique()} patients.")

    results = []
    for _, row in pilot_df.iterrows():
        edf_path = RAW / row["dataset_relative_path"]
        mapping = parse_channel_positions(row["channel_positions"])
        assert len(mapping) == 18, f"Expected 18 channels, got {len(mapping)}"

        # Get seizure intervals for this file
        file_anns = annotations[
            (annotations["patient_id"] == row["patient_id"])
            & (annotations["filename"] == row["filename"])
            & (annotations["seizure_start_seconds"].notna())
        ]
        seizure_intervals = list(
            zip(file_anns["seizure_start_seconds"], file_anns["seizure_end_seconds"])
        )

        tracemalloc.start()
        t0 = time.perf_counter()

        raw = mne.io.read_raw_edf(str(edf_path), preload=False, verbose="ERROR")
        sfreq = float(raw.info["sfreq"])
        assert sfreq == TARGET_SFREQ, f"Expected {TARGET_SFREQ} Hz, got {sfreq}"

        pick_indices = [pos for _, pos in mapping]
        pick_names = [raw.ch_names[pos] for pos in pick_indices]
        data = raw.get_data(picks=pick_indices)  # shape: (18, n_samples)
        raw.close()

        # Bandpass 0.5-40 Hz + 60 Hz notch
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
        valid_windows = windows[valid_mask]
        valid_labels = labels[valid_mask]

        max_amp_uv = float(np.max(np.abs(valid_windows)) * 1e6) if len(valid_windows) else 0.0
        has_nan = bool(np.isnan(valid_windows).any() or np.isinf(valid_windows).any())

        elapsed = time.perf_counter() - t0
        _, peak_mem_bytes = tracemalloc.get_traced_memory()
        tracemalloc.stop()

        results.append(
            {
                "patient_id": row["patient_id"],
                "filename": row["filename"],
                "has_seizure": bool(row["has_seizure"]),
                "seizure_events": len(seizure_intervals),
                "total_seizure_sec": round(sum(e - s for s, e in seizure_intervals), 2),
                "channels_verified": len(pick_names),
                "sfreq_hz": sfreq,
                "total_windows": n_windows,
                "seizure_windows": int((valid_labels == 1).sum()),
                "non_seizure_windows": int((valid_labels == 0).sum()),
                "boundary_discarded": boundary_discarded,
                "max_amp_uv": round(max_amp_uv, 2),
                "non_finite": has_nan,
                "time_sec": round(elapsed, 3),
                "peak_mem_mb": round(peak_mem_bytes / (1024 ** 2), 2),
            }
        )
        print(
            f"[OK] {row['filename']} | sz_win={results[-1]['seizure_windows']} "
            f"non_sz={results[-1]['non_seizure_windows']} disc={boundary_discarded} "
            f"| {elapsed:.2f}s | {results[-1]['peak_mem_mb']} MB"
        )

    res_df = pd.DataFrame(results)
    res_df.to_csv(PROCESSED / "pilot_10_validation.csv", index=False)

    report_path = PROCESSED / "pilot_10_validation_report.md"
    lines = [
        "# Task 1: 10-Recording Pilot Validation Report\n",
        f"- **Recordings tested:** {len(res_df)} (from {res_df['patient_id'].nunique()} distinct patients)",
        f"- **Seizure recordings:** {int(res_df['has_seizure'].sum())} | **Non-seizure recordings:** {int((~res_df['has_seizure']).sum())}",
        f"- **All 18 channels verified:** {'Yes' if (res_df['channels_verified'] == 18).all() else 'No'}",
        f"- **Sampling rate:** 256 Hz across all recordings",
        f"- **Non-finite values:** {int(res_df['non_finite'].sum())}",
        f"- **Total valid windows:** {int(res_df['seizure_windows'].sum() + res_df['non_seizure_windows'].sum())} "
        f"(Seizure: {int(res_df['seizure_windows'].sum())}, Non-seizure: {int(res_df['non_seizure_windows'].sum())}, "
        f"Boundary discarded: {int(res_df['boundary_discarded'].sum())})",
        f"- **Avg processing time:** {res_df['time_sec'].mean():.2f} s/recording | **Max peak memory:** {res_df['peak_mem_mb'].max():.2f} MB\n",
        "## Per-Recording Results\n",
        res_df.to_string(index=False),
    ]
    report_path.write_text("\n".join(lines), encoding="utf-8")
    print(f"\nSaved {report_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
