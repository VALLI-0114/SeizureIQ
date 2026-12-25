"""Signal-quality and artifact auditing module for Siena Scalp EEG.

Design rule: NEVER automatically delete high-amplitude windows because real seizure
waveforms can exhibit high amplitudes. Always preserve signals and attach structured
quality flags at window, channel, and recording levels:
    - PASS
    - WARNING
    - MANUAL_REVIEW
    - INVALID
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

FLAG_PASS = "PASS"
FLAG_WARNING = "WARNING"
FLAG_MANUAL_REVIEW = "MANUAL_REVIEW"
FLAG_INVALID = "INVALID"


@dataclass
class QualityThresholds:
    flatline_std_uv: float = 0.1
    high_amplitude_abs_uv: float = 500.0
    extreme_amplitude_abs_uv: float = 1500.0
    max_peak_to_peak_uv: float = 2000.0
    excessive_variance_uv2: float = 100000.0
    noisy_channel_hf_ratio: float = 0.35
    manual_review_flagged_pct: float = 20.0

    @classmethod
    def from_config(cls, qcfg: dict) -> "QualityThresholds":
        return cls(
            flatline_std_uv=float(qcfg.get("flatline_std_uv", 0.1)),
            high_amplitude_abs_uv=float(qcfg.get("high_amplitude_abs_uv", 500.0)),
            extreme_amplitude_abs_uv=float(qcfg.get("extreme_amplitude_abs_uv", 1500.0)),
            max_peak_to_peak_uv=float(qcfg.get("max_peak_to_peak_uv", 2000.0)),
            excessive_variance_uv2=float(qcfg.get("excessive_variance_uv2", 100000.0)),
            noisy_channel_hf_ratio=float(qcfg.get("noisy_channel_hf_ratio", 0.35)),
            manual_review_flagged_pct=float(qcfg.get("manual_review_flagged_pct", 20.0)),
        )


def _high_freq_power_ratio(windows_uv: np.ndarray, sfreq: float, hf_cutoff: float = 25.0) -> np.ndarray:
    """Compute fraction of spectral power above hf_cutoff per (window, channel)."""
    # Use rFFT across last axis; handle tiny/constant channels cleanly
    spec = np.abs(np.fft.rfft(windows_uv, axis=2)) ** 2
    freqs = np.fft.rfftfreq(windows_uv.shape[2], d=1.0 / sfreq)
    total = spec.sum(axis=2)
    hf = spec[:, :, freqs >= hf_cutoff].sum(axis=2)
    with np.errstate(divide="ignore", invalid="ignore"):
        ratio = np.where(total > 0, hf / total, 0.0)
    return ratio


def detect_discontinuities(signal_uv: np.ndarray, jump_threshold_uv: float = 2500.0) -> int:
    """Count sample-to-sample jumps exceeding jump_threshold_uv across any channel."""
    if signal_uv.shape[1] < 2:
        return 0
    jumps = np.abs(np.diff(signal_uv, axis=1)) > jump_threshold_uv
    return int(jumps.any(axis=0).sum())


def audit_windows(
    windows_volts: np.ndarray,
    channel_names: list[str],
    sfreq: float,
    thresholds: QualityThresholds,
    raw_discontinuity_count: int = 0,
) -> dict:
    """Audit window array (N, C, W) assumed in Volts (MNE convention).

    Returns a dictionary containing:
        - window_flags: list[str] of length N (PASS / WARNING / MANUAL_REVIEW / INVALID)
        - window_nonfinite: bool array (N,)
        - window_flatline: bool array (N,)
        - window_high_amp: bool array (N,)
        - window_extreme_amp: bool array (N,)
        - window_high_ptp: bool array (N,)
        - window_excess_var: bool array (N,)
        - window_noisy: bool array (N,)
        - channel_summary: list[dict] per channel
        - recording_summary: dict
    """
    n_win, n_ch, _ = windows_volts.shape
    if n_win == 0:
        return {
            "window_flags": np.empty(0, dtype="<U16"),
            "window_nonfinite": np.zeros(0, dtype=bool),
            "window_flatline": np.zeros(0, dtype=bool),
            "window_high_amp": np.zeros(0, dtype=bool),
            "window_extreme_amp": np.zeros(0, dtype=bool),
            "window_high_ptp": np.zeros(0, dtype=bool),
            "window_excess_var": np.zeros(0, dtype=bool),
            "window_noisy": np.zeros(0, dtype=bool),
            "channel_summary": [],
            "recording_summary": {
                "total_windows": 0,
                "invalid_windows": 0,
                "manual_review_windows": 0,
                "warning_windows": 0,
                "pass_windows": 0,
                "nonfinite_windows": 0,
                "flatline_windows": 0,
                "constant_channels": 0,
                "high_amp_windows": 0,
                "extreme_amp_windows": 0,
                "high_ptp_windows": 0,
                "excess_var_windows": 0,
                "noisy_windows": 0,
                "discontinuity_jumps": raw_discontinuity_count,
                "max_abs_uv": 0.0,
                "median_rms_uv": 0.0,
                "flagged_pct": 0.0,
                "recording_flag": FLAG_INVALID,
            },
        }

    # Process in memory-bounded chunks (250 windows at a time) so giant overnight
    # recordings never allocate a multi-GB float64 copy on limited-RAM machines.
    chunk_size = 250
    nonfinite_ch = np.zeros((n_win, n_ch), dtype=bool)
    flatline_ch = np.zeros((n_win, n_ch), dtype=bool)
    high_amp_ch = np.zeros((n_win, n_ch), dtype=bool)
    extreme_amp_ch = np.zeros((n_win, n_ch), dtype=bool)
    high_ptp_ch = np.zeros((n_win, n_ch), dtype=bool)
    excess_var_ch = np.zeros((n_win, n_ch), dtype=bool)
    noisy_ch = np.zeros((n_win, n_ch), dtype=bool)
    abs_max = np.zeros((n_win, n_ch), dtype=np.float32)
    ptp = np.zeros((n_win, n_ch), dtype=np.float32)
    rms = np.zeros((n_win, n_ch), dtype=np.float32)
    # Accumulate per-channel sum and sum-of-squares for exact overall_std_uv
    ch_sum = np.zeros(n_ch, dtype=np.float64)
    ch_sumsq = np.zeros(n_ch, dtype=np.float64)
    total_samples_per_ch = n_win * windows_volts.shape[2]

    for lo in range(0, n_win, chunk_size):
        hi = min(n_win, lo + chunk_size)
        x = windows_volts[lo:hi].astype(np.float64, copy=True) * 1e6

        nf = ~np.isfinite(x).all(axis=2)
        nonfinite_ch[lo:hi] = nf
        x_safe = np.where(np.isfinite(x), x, 0.0)

        ch_sum += x_safe.sum(axis=(0, 2))
        ch_sumsq += (x_safe ** 2).sum(axis=(0, 2))

        stds_c = x_safe.std(axis=2)
        vars_c = x_safe.var(axis=2)
        amax_c = np.abs(x_safe).max(axis=2)
        ptp_c = np.ptp(x_safe, axis=2)
        rms_c = np.sqrt(np.mean(x_safe ** 2, axis=2))
        hf_c = _high_freq_power_ratio(x_safe, sfreq=sfreq)

        abs_max[lo:hi] = amax_c.astype(np.float32)
        ptp[lo:hi] = ptp_c.astype(np.float32)
        rms[lo:hi] = rms_c.astype(np.float32)

        flatline_ch[lo:hi] = stds_c < thresholds.flatline_std_uv
        high_amp_ch[lo:hi] = amax_c > thresholds.high_amplitude_abs_uv
        extreme_amp_ch[lo:hi] = amax_c > thresholds.extreme_amplitude_abs_uv
        high_ptp_ch[lo:hi] = ptp_c > thresholds.max_peak_to_peak_uv
        excess_var_ch[lo:hi] = vars_c > thresholds.excessive_variance_uv2
        noisy_ch[lo:hi] = hf_c > thresholds.noisy_channel_hf_ratio

    ch_means = ch_sum / max(1, total_samples_per_ch)
    ch_vars = np.maximum(0.0, (ch_sumsq / max(1, total_samples_per_ch)) - ch_means ** 2)
    ch_stds_all = np.sqrt(ch_vars)

    # Window-level boolean masks
    w_nonfinite = nonfinite_ch.any(axis=1)
    w_flatline = flatline_ch.any(axis=1)
    w_high_amp = high_amp_ch.any(axis=1)
    w_extreme_amp = extreme_amp_ch.any(axis=1)
    w_high_ptp = high_ptp_ch.any(axis=1)
    w_excess_var = excess_var_ch.any(axis=1)
    w_noisy = noisy_ch.any(axis=1)

    w_flags = np.full(n_win, FLAG_PASS, dtype="<U16")
    # Order of severity (highest overwrites lower)
    w_warn = w_high_amp | w_noisy | w_excess_var
    w_rev = w_flatline | w_extreme_amp | w_high_ptp
    w_flags[w_warn] = FLAG_WARNING
    w_flags[w_rev] = FLAG_MANUAL_REVIEW
    w_flags[w_nonfinite] = FLAG_INVALID

    # Channel-level summary
    ch_summary = []
    constant_channels = 0
    for c_idx, ch_name in enumerate(channel_names):
        ch_std_all = float(ch_stds_all[c_idx])
        is_constant = ch_std_all < thresholds.flatline_std_uv
        if is_constant:
            constant_channels += 1
        ch_nf = int(nonfinite_ch[:, c_idx].sum())
        ch_flat = int(flatline_ch[:, c_idx].sum())
        ch_ha = int(high_amp_ch[:, c_idx].sum())
        ch_ea = int(extreme_amp_ch[:, c_idx].sum())
        ch_ptp = int(high_ptp_ch[:, c_idx].sum())
        ch_noisy = int(noisy_ch[:, c_idx].sum())
        ch_flagged_pct = float(((flatline_ch[:, c_idx] | high_amp_ch[:, c_idx] | noisy_ch[:, c_idx]).sum() / n_win) * 100.0)
        if ch_nf > 0:
            ch_flag = FLAG_INVALID
        elif is_constant or ch_ea > 0 or ch_flagged_pct > thresholds.manual_review_flagged_pct:
            ch_flag = FLAG_MANUAL_REVIEW
        elif ch_ha > 0 or ch_noisy > 0 or ch_ptp > 0:
            ch_flag = FLAG_WARNING
        else:
            ch_flag = FLAG_PASS

        ch_summary.append({
            "channel": ch_name,
            "is_constant": is_constant,
            "overall_std_uv": round(ch_std_all, 3),
            "median_rms_uv": round(float(np.median(rms[:, c_idx])), 3),
            "max_abs_uv": round(float(abs_max[:, c_idx].max()), 3),
            "max_ptp_uv": round(float(ptp[:, c_idx].max()), 3),
            "nonfinite_windows": ch_nf,
            "flatline_windows": ch_flat,
            "high_amp_windows": ch_ha,
            "extreme_amp_windows": ch_ea,
            "high_ptp_windows": ch_ptp,
            "noisy_windows": ch_noisy,
            "flagged_pct": round(ch_flagged_pct, 2),
            "channel_flag": ch_flag,
        })

    flagged_any = int((w_flags != FLAG_PASS).sum())
    flagged_pct = (flagged_any / n_win) * 100.0
    n_invalid = int((w_flags == FLAG_INVALID).sum())
    n_review = int((w_flags == FLAG_MANUAL_REVIEW).sum())
    n_warn = int((w_flags == FLAG_WARNING).sum())
    n_pass = int((w_flags == FLAG_PASS).sum())

    if n_invalid > 0:
        rec_flag = FLAG_INVALID
    elif constant_channels > 0 or flagged_pct > thresholds.manual_review_flagged_pct or raw_discontinuity_count > 10:
        rec_flag = FLAG_MANUAL_REVIEW
    elif n_review > 0 or n_warn > 0:
        rec_flag = FLAG_WARNING
    else:
        rec_flag = FLAG_PASS

    return {
        "window_flags": w_flags,
        "window_nonfinite": w_nonfinite,
        "window_flatline": w_flatline,
        "window_high_amp": w_high_amp,
        "window_extreme_amp": w_extreme_amp,
        "window_high_ptp": w_high_ptp,
        "window_excess_var": w_excess_var,
        "window_noisy": w_noisy,
        "channel_summary": ch_summary,
        "recording_summary": {
            "total_windows": n_win,
            "invalid_windows": n_invalid,
            "manual_review_windows": n_review,
            "warning_windows": n_warn,
            "pass_windows": n_pass,
            "nonfinite_windows": int(w_nonfinite.sum()),
            "flatline_windows": int(w_flatline.sum()),
            "constant_channels": constant_channels,
            "high_amp_windows": int(w_high_amp.sum()),
            "extreme_amp_windows": int(w_extreme_amp.sum()),
            "high_ptp_windows": int(w_high_ptp.sum()),
            "excess_var_windows": int(w_excess_var.sum()),
            "noisy_windows": int(w_noisy.sum()),
            "discontinuity_jumps": raw_discontinuity_count,
            "max_abs_uv": round(float(abs_max.max()), 3),
            "median_rms_uv": round(float(np.median(rms)), 3),
            "flagged_pct": round(flagged_pct, 2),
            "recording_flag": rec_flag,
        },
    }
