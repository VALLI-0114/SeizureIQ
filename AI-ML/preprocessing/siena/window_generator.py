"""Deterministic 5-second EEG window generator with discontinuity protection and stable IDs."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass
class WindowBatch:
    data: np.ndarray            # shape (N, C, samples_per_window)
    starts_sample: np.ndarray   # int64 sample indices at target sfreq
    ends_sample: np.ndarray     # int64 exclusive sample indices at target sfreq
    starts_sec: np.ndarray      # float64 seconds from recording start
    ends_sec: np.ndarray        # float64 seconds from recording start
    window_ids: list[str]
    dropped_discontinuity_windows: int
    trailing_samples_dropped: int


def make_window_id(
    dataset: str,
    patient_id: str,
    recording_id: str,
    start_sample: int,
    config_version: str,
) -> str:
    """Create a deterministic, globally unique identifier for a window."""
    return f"{dataset}:{patient_id}:{recording_id}:s{int(start_sample)}:{config_version}"


def generate_windows(
    signal: np.ndarray,
    sfreq: float,
    window_seconds: float,
    overlap_seconds: float,
    dataset: str,
    patient_id: str,
    recording_id: str,
    config_version: str,
    discontinuity_mask: np.ndarray | None = None,
    dtype: np.dtype = np.float32,
) -> WindowBatch:
    """Segment continuous multichannel EEG (C, T) into deterministic windows (N, C, W).

    Args:
        signal: array of shape (n_channels, n_samples)
        sfreq: sampling frequency in Hz (e.g., 256.0)
        window_seconds: duration of each window in seconds (e.g., 5.0)
        overlap_seconds: overlap between consecutive windows (e.g., 0.0)
        discontinuity_mask: optional boolean array of length n_samples where True indicates
            an invalid gap / discontinuity sample. Windows touching any True sample are skipped.
    """
    if signal.ndim != 2:
        raise ValueError(f"Expected 2D signal (C, T), got shape {signal.shape}")
    if window_seconds <= 0:
        raise ValueError("window_seconds must be positive")
    if not (0 <= overlap_seconds < window_seconds):
        raise ValueError("overlap_seconds must satisfy 0 <= overlap_seconds < window_seconds")

    n_channels, n_samples = signal.shape
    win_samples = int(round(window_seconds * sfreq))
    step_samples = int(round((window_seconds - overlap_seconds) * sfreq))
    if win_samples <= 0 or step_samples <= 0:
        raise ValueError(f"Invalid window/step samples: {win_samples}, {step_samples}")

    if n_samples < win_samples:
        return WindowBatch(
            data=np.empty((0, n_channels, win_samples), dtype=dtype),
            starts_sample=np.empty(0, dtype=np.int64),
            ends_sample=np.empty(0, dtype=np.int64),
            starts_sec=np.empty(0, dtype=np.float64),
            ends_sec=np.empty(0, dtype=np.float64),
            window_ids=[],
            dropped_discontinuity_windows=0,
            trailing_samples_dropped=n_samples,
        )

    all_starts = np.arange(0, n_samples - win_samples + 1, step_samples, dtype=np.int64)
    trailing = int(n_samples - (all_starts[-1] + win_samples))

    valid_starts = []
    dropped_disc = 0
    for s in all_starts:
        e = s + win_samples
        if discontinuity_mask is not None and bool(discontinuity_mask[s:e].any()):
            dropped_disc += 1
            continue
        valid_starts.append(int(s))

    starts_arr = np.asarray(valid_starts, dtype=np.int64)
    ends_arr = starts_arr + win_samples
    starts_sec = starts_arr.astype(np.float64) / float(sfreq)
    ends_sec = ends_arr.astype(np.float64) / float(sfreq)

    # Fast zero-copy path for non-overlapping, discontinuity-free full signal
    if overlap_seconds == 0 and dropped_disc == 0:
        n_win = len(starts_arr)
        trimmed = signal[:, : n_win * win_samples]
        data = trimmed.reshape(n_channels, n_win, win_samples).transpose(1, 0, 2).astype(dtype, copy=True)
    else:
        data = np.empty((len(starts_arr), n_channels, win_samples), dtype=dtype)
        for i, s in enumerate(starts_arr):
            data[i] = signal[:, s : s + win_samples]

    ids = [
        make_window_id(dataset, patient_id, recording_id, int(s), config_version)
        for s in starts_arr
    ]
    return WindowBatch(
        data=data,
        starts_sample=starts_arr,
        ends_sample=ends_arr,
        starts_sec=starts_sec,
        ends_sec=ends_sec,
        window_ids=ids,
        dropped_discontinuity_windows=dropped_disc,
        trailing_samples_dropped=trailing,
    )
