"""Reusable memory-efficient Siena EEG signal preprocessor.

Implements:
    - Version-controlled YAML config loading
    - Scipy Butterworth SOS zero-phase bandpass filtering (0.5–40.0 Hz, order 4)
    - Conditional 50 Hz notch filtering based on PSD line-noise peak ratio
    - Rational anti-aliased resampling via `scipy.signal.resample_poly` (512 -> 256 Hz)
    - Deterministic 5s windowing, seizure labeling, signal-quality audit, NPZ saving
    - Strict single-recording memory discipline (float32, explicit raw.close(), gc.collect())
"""

from __future__ import annotations

import gc
import math
from pathlib import Path

import mne
import numpy as np
import yaml
from scipy.signal import butter, iirnotch, resample_poly, sosfiltfilt, tf2sos, welch

from annotation_labeler import label_windows
from signal_quality import QualityThresholds, audit_windows, detect_discontinuities
from window_generator import generate_windows

DEFAULT_CONFIG_PATH = Path(__file__).resolve().parent / "preprocessing_config.yaml"


def load_config(path: Path = DEFAULT_CONFIG_PATH) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def design_bandpass_sos(low_hz: float, high_hz: float, sfreq: float, order: int = 4) -> np.ndarray:
    nyq = 0.5 * sfreq
    if not (0 < low_hz < high_hz < nyq):
        raise ValueError(f"Invalid bandpass cutoffs ({low_hz}, {high_hz}) for sfreq={sfreq} Hz")
    return butter(order, [low_hz / nyq, high_hz / nyq], btype="bandpass", output="sos")


def design_notch_sos(freq_hz: float, bandwidth_hz: float, sfreq: float) -> np.ndarray:
    if not (0 < freq_hz < 0.5 * sfreq):
        raise ValueError(f"Invalid notch freq {freq_hz} Hz for sfreq={sfreq} Hz")
    q = freq_hz / max(bandwidth_hz, 0.1)
    b, a = iirnotch(w0=freq_hz, Q=q, fs=sfreq)
    return tf2sos(b, a)


def compute_line_noise_ratio(
    data: np.ndarray,
    sfreq: float,
    freq_hz: float = 50.0,
    bandwidth_hz: float = 2.0,
    flank_hz: float = 4.0,
) -> float:
    """Measure median ratio of PSD power in [freq-bw/2, freq+bw/2] vs flanking bands across channels."""
    # Sample up to 120s from the middle for fast, representative PSD estimation
    n_samples = data.shape[1]
    max_seg = min(n_samples, int(120 * sfreq))
    start = max(0, (n_samples - max_seg) // 2)
    seg = data[:, start : start + max_seg]
    nperseg = min(int(4 * sfreq), seg.shape[1])
    if nperseg < 64:
        return 0.0

    freqs, psd = welch(seg, fs=sfreq, nperseg=nperseg, axis=1)
    half_bw = bandwidth_hz / 2.0
    in_band = (freqs >= freq_hz - half_bw) & (freqs <= freq_hz + half_bw)
    flank_low = (freqs >= freq_hz - half_bw - flank_hz) & (freqs < freq_hz - half_bw)
    flank_high = (freqs > freq_hz + half_bw) & (freqs <= freq_hz + half_bw + flank_hz)
    flank = flank_low | flank_high

    if not in_band.any() or not flank.any():
        return 0.0

    p_line = psd[:, in_band].mean(axis=1)
    p_flank = psd[:, flank].mean(axis=1)
    valid = p_flank > 0
    if not valid.any():
        return 0.0
    return float(np.median(p_line[valid] / p_flank[valid]))


def filter_and_resample(
    data: np.ndarray,
    orig_sfreq: float,
    cfg: dict,
) -> tuple[np.ndarray, float, dict]:
    """Apply configured bandpass, conditional notch, and anti-aliased resampling.

    Operates channel-by-channel to keep peak RAM low on long EDF recordings.
    """
    fcfg = cfg["filtering"]
    ncfg = cfg["notch"]
    rcfg = cfg["resampling"]
    target_sfreq = float(cfg["dataset"]["target_sampling_frequency"])

    # Work in float64 per channel inside filter, store back as float32 to halve RAM
    n_ch, n_samples = data.shape
    notch_info: dict[str, dict] = {}
    notch_sos_list: list[tuple[float, np.ndarray]] = []

    if ncfg["enabled"] in (True, "conditional"):
        for f0 in ncfg.get("frequencies", [50]):
            f0 = float(f0)
            bw = float(ncfg.get("bandwidth_hz", 2.0))
            flank = float(ncfg.get("flank_hz", 4.0))
            ratio = compute_line_noise_ratio(data, orig_sfreq, freq_hz=f0, bandwidth_hz=bw, flank_hz=flank)
            thresh = float(ncfg.get("psd_ratio_threshold", 3.0))
            applied = (ncfg["enabled"] is True) or (ratio >= thresh)
            notch_info[str(int(f0))] = {
                "psd_ratio": round(ratio, 3),
                "threshold": thresh,
                "applied": bool(applied),
            }
            if applied:
                notch_sos_list.append((f0, design_notch_sos(f0, bw, orig_sfreq)))

    bp_sos = None
    if fcfg.get("enabled", True):
        bp_sos = design_bandpass_sos(
            float(fcfg["highpass_hz"]),
            float(fcfg["lowpass_hz"]),
            orig_sfreq,
            order=int(fcfg.get("order", 4)),
        )

    need_resample = bool(rcfg.get("enabled", True)) and (abs(orig_sfreq - target_sfreq) > 1e-6)
    if need_resample:
        orig_int = int(round(orig_sfreq))
        tgt_int = int(round(target_sfreq))
        g = math.gcd(orig_int, tgt_int)
        up = tgt_int // g
        down = orig_int // g
        out_len = math.ceil(n_samples * up / down)
        out_sfreq = float(orig_sfreq * up / down)
    else:
        up, down = 1, 1
        out_len = n_samples
        out_sfreq = float(orig_sfreq)

    out_dtype = np.dtype(cfg["output"].get("dtype", "float32"))
    out = np.empty((n_ch, out_len), dtype=out_dtype)

    for c in range(n_ch):
        ch_sig = data[c].astype(np.float64, copy=True)
        # Apply conditional notch FIRST (before bandpass) to remove narrowband mains interference
        for _, n_sos in notch_sos_list:
            ch_sig = sosfiltfilt(n_sos, ch_sig)
        if bp_sos is not None:
            ch_sig = sosfiltfilt(bp_sos, ch_sig)
        if need_resample:
            ch_sig = resample_poly(ch_sig, up=up, down=down)
        # Handle any 1-sample rounding diff from resample_poly
        if len(ch_sig) >= out_len:
            out[c] = ch_sig[:out_len].astype(out_dtype, copy=False)
        else:
            out[c, : len(ch_sig)] = ch_sig.astype(out_dtype, copy=False)
            out[c, len(ch_sig) :] = ch_sig[-1]

    meta = {
        "orig_sfreq": float(orig_sfreq),
        "out_sfreq": out_sfreq,
        "resampled": need_resample,
        "resample_up": up,
        "resample_down": down,
        "notch": notch_info,
        "bandpass_applied": bp_sos is not None,
    }
    return out, out_sfreq, meta


def normalize_siena_channel_label(label: str) -> str:
    """Normalize EDF label for consistent matching (e.g. 'EEG Fp1' -> 'FP1')."""
    s = label.strip()
    if s.upper().startswith("EEG "):
        s = s[4:].strip()
    return s.upper()


def process_recording(
    edf_path: Path,
    patient_id: str,
    recording_id: str,
    selected_raw_channels: list[str],
    canonical_channel_names: list[str],
    seizure_intervals_sec: list[tuple[float, float]],
    annotation_verified: bool,
    cfg: dict,
    out_npz_path: Path | None = None,
) -> dict:
    """End-to-end single-recording Siena processing using channel-by-channel streaming.

    Peak RAM is ~1x the output float32 array (256 Hz) plus ONE raw channel (512 Hz),
    avoiding multi-GB float64 allocations on long overnight EDF recordings.
    """
    fcfg = cfg["filtering"]
    ncfg = cfg["notch"]
    rcfg = cfg["resampling"]
    wcfg = cfg["windowing"]
    lcfg = cfg["labeling"]
    target_sfreq = float(cfg["dataset"]["target_sampling_frequency"])
    out_dtype = np.dtype(cfg["output"].get("dtype", "float32"))

    raw = mne.io.read_raw_edf(str(edf_path), preload=False, verbose="ERROR")
    try:
        orig_sfreq = float(raw.info["sfreq"])
        n_samples = int(raw.n_times)
        ch_lookup = {ch: i for i, ch in enumerate(raw.ch_names)}
        picks = [ch_lookup[ch] for ch in selected_raw_channels]
        n_ch = len(picks)

        need_resample = bool(rcfg.get("enabled", True)) and (abs(orig_sfreq - target_sfreq) > 1e-6)
        if need_resample:
            orig_int = int(round(orig_sfreq))
            tgt_int = int(round(target_sfreq))
            g = math.gcd(orig_int, tgt_int)
            up, down = tgt_int // g, orig_int // g
            out_len = math.ceil(n_samples * up / down)
            out_sfreq = float(orig_sfreq * up / down)
        else:
            up, down = 1, 1
            out_len = n_samples
            out_sfreq = float(orig_sfreq)

        bp_sos = None
        if fcfg.get("enabled", True):
            bp_sos = design_bandpass_sos(
                float(fcfg["highpass_hz"]),
                float(fcfg["lowpass_hz"]),
                orig_sfreq,
                order=int(fcfg.get("order", 4)),
            )

        # Estimate conditional 50 Hz notch from a tiny middle 120s slice across channels
        notch_info: dict[str, dict] = {}
        notch_sos_list: list[tuple[float, np.ndarray]] = []
        if ncfg["enabled"] in (True, "conditional"):
            max_seg = min(n_samples, int(120 * orig_sfreq))
            mid_start = max(0, (n_samples - max_seg) // 2)
            seg_for_psd = raw.get_data(picks=picks, start=mid_start, stop=mid_start + max_seg)
            for f0 in ncfg.get("frequencies", [50]):
                f0 = float(f0)
                bw = float(ncfg.get("bandwidth_hz", 2.0))
                flank = float(ncfg.get("flank_hz", 4.0))
                ratio = compute_line_noise_ratio(seg_for_psd, orig_sfreq, freq_hz=f0, bandwidth_hz=bw, flank_hz=flank)
                thresh = float(ncfg.get("psd_ratio_threshold", 3.0))
                applied = (ncfg["enabled"] is True) or (ratio >= thresh)
                notch_info[str(int(f0))] = {
                    "psd_ratio": round(ratio, 3),
                    "threshold": thresh,
                    "applied": bool(applied),
                }
                if applied:
                    notch_sos_list.append((f0, design_notch_sos(f0, bw, orig_sfreq)))
            del seg_for_psd

        # Stream ONE channel at a time: check discontinuities, notch, bandpass, resample
        raw_disc_jumps = 0
        proc_data = np.empty((n_ch, out_len), dtype=out_dtype)
        for c_idx, raw_pick in enumerate(picks):
            ch_sig = raw.get_data(picks=[raw_pick])[0].astype(np.float64, copy=False)
            if ch_sig.size >= 2:
                raw_disc_jumps += int((np.abs(np.diff(ch_sig)) * 1e6 > 2500.0).sum())
            for _, n_sos in notch_sos_list:
                ch_sig = sosfiltfilt(n_sos, ch_sig)
            if bp_sos is not None:
                ch_sig = sosfiltfilt(bp_sos, ch_sig)
            if need_resample:
                ch_sig = resample_poly(ch_sig, up=up, down=down)
            if len(ch_sig) >= out_len:
                proc_data[c_idx] = ch_sig[:out_len].astype(out_dtype, copy=False)
            else:
                proc_data[c_idx, : len(ch_sig)] = ch_sig.astype(out_dtype, copy=False)
                proc_data[c_idx, len(ch_sig) :] = ch_sig[-1]
            del ch_sig
    finally:
        raw.close()

    filt_meta = {
        "orig_sfreq": float(orig_sfreq),
        "out_sfreq": out_sfreq,
        "resampled": need_resample,
        "resample_up": up,
        "resample_down": down,
        "notch": notch_info,
        "bandpass_applied": bp_sos is not None,
    }
    gc.collect()

    # Segment into 5s windows (zero-copy view when non-overlapping, freeing proc_data ref right after)
    win_samples = int(round(float(wcfg["window_seconds"]) * out_sfreq))
    overlap_sec = float(wcfg["overlap_seconds"])
    if overlap_sec == 0.0 and out_len >= win_samples:
        n_win = out_len // win_samples
        trailing = out_len - n_win * win_samples
        starts_arr = np.arange(0, n_win, dtype=np.int64) * win_samples
        ends_arr = starts_arr + win_samples
        starts_sec = starts_arr.astype(np.float64) / out_sfreq
        ends_sec = ends_arr.astype(np.float64) / out_sfreq
        # Reshape in place without copying full 3D array twice
        X_win = proc_data[:, : n_win * win_samples].reshape(n_ch, n_win, win_samples).transpose(1, 0, 2)
        del proc_data
        from window_generator import make_window_id
        w_ids = [make_window_id("siena", patient_id, recording_id, int(s), cfg["config_version"]) for s in starts_arr]
        class _B:
            pass
        batch = _B()
        batch.data = X_win
        batch.starts_sample = starts_arr
        batch.ends_sample = ends_arr
        batch.starts_sec = starts_sec
        batch.ends_sec = ends_sec
        batch.window_ids = w_ids
        batch.trailing_samples_dropped = trailing
    else:
        batch = generate_windows(
            signal=proc_data,
            sfreq=out_sfreq,
            window_seconds=float(wcfg["window_seconds"]),
            overlap_seconds=overlap_sec,
            dataset="siena",
            patient_id=patient_id,
            recording_id=recording_id,
            config_version=cfg["config_version"],
            dtype=out_dtype,
        )
        del proc_data
    gc.collect()

    # Assign labels
    labels, states, relations = label_windows(
        window_starts_sec=batch.starts_sec,
        window_ends_sec=batch.ends_sec,
        seizure_intervals_sec=seizure_intervals_sec,
        annotation_verified=annotation_verified,
        boundary_label=int(lcfg["boundary_label"]),
        seizure_label=int(lcfg["seizure_label"]),
        non_seizure_label=int(lcfg["non_seizure_label"]),
        held_label=int(lcfg["held_label"]),
    )

    # Quality audit
    q_thresh = QualityThresholds.from_config(cfg["quality"])
    qa = audit_windows(
        windows_volts=batch.data,
        channel_names=canonical_channel_names,
        sfreq=out_sfreq,
        thresholds=q_thresh,
        raw_discontinuity_count=raw_disc_jumps,
    )

    # Save NPZ if requested
    if out_npz_path is not None:
        out_npz_path.parent.mkdir(parents=True, exist_ok=True)
        save_fn = np.savez_compressed if cfg["output"].get("compression", True) else np.savez
        save_fn(
            out_npz_path,
            X=batch.data,
            y=labels,
            window_ids=np.asarray(batch.window_ids, dtype=object),
            starts_sec=batch.starts_sec,
            ends_sec=batch.ends_sec,
            starts_sample=batch.starts_sample,
            ends_sample=batch.ends_sample,
            channel_names=np.asarray(canonical_channel_names, dtype=object),
            quality_flags=qa["window_flags"],
            sfreq=np.float64(out_sfreq),
            config_version=np.asarray(cfg["config_version"]),
            patient_id=np.asarray(patient_id),
            recording_id=np.asarray(recording_id),
            annotation_verified=np.bool_(annotation_verified),
        )

    result = {
        "patient_id": patient_id,
        "recording_id": recording_id,
        "edf_path": str(edf_path),
        "out_npz_path": str(out_npz_path) if out_npz_path else "",
        "config_version": cfg["config_version"],
        "orig_sfreq": orig_sfreq,
        "out_sfreq": out_sfreq,
        "n_channels": len(canonical_channel_names),
        "channel_names": canonical_channel_names,
        "n_windows": len(labels),
        "trailing_samples_dropped": batch.trailing_samples_dropped,
        "seizure_windows": int((labels == 1).sum()),
        "non_seizure_windows": int((labels == 0).sum()),
        "boundary_windows": int((labels == -1).sum()),
        "held_windows": int((labels == -2).sum()),
        "annotation_verified": bool(annotation_verified),
        "filter_meta": filt_meta,
        "quality_summary": qa["recording_summary"],
        "channel_quality": qa["channel_summary"],
        "window_meta": {
            "window_ids": batch.window_ids,
            "starts_sec": batch.starts_sec,
            "ends_sec": batch.ends_sec,
            "labels": labels,
            "states": states,
            "relations": relations,
            "quality_flags": qa["window_flags"],
        },
        "X_shape": tuple(batch.data.shape),
    }
    return result
