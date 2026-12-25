"""Phase 6: Representative Pilot Preprocessing & Scientific Validation.

Selects representative Siena recordings spanning:
    - Different patients
    - Different channel layouts (Layout A: Fp2 at ch17, Layout B: Fp2 at ch34, PN10: 20/21-ch)
    - Short & long durations (including midnight rollover)
    - Verified seizure-containing recordings

Processes them into AI-ML/datasets/siena/pilot/, checks dimensions, timing,
non-finite values, memory consumption, PSD line noise (50 Hz), and generates
visual EEG onset/offset waveform plots.

Outputs:
    AI-ML/datasets/siena/pilot/*.npz + *_metadata.csv + plots/*.png
    AI-ML/datasets/siena/quality_reports/siena_pilot_validation.csv
    AI-ML/reports/siena/siena_pilot_validation_report.md
    Documentation/dataset-preparation/siena/pilot_validation_report.md
"""

from __future__ import annotations

import csv
import ctypes
import json
import time
from collections import defaultdict
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from eeg_preprocessor import load_config, normalize_siena_channel_label, process_recording

REPO_ROOT = Path(__file__).resolve().parents[3]
RAW_DIR = REPO_ROOT / "AI-ML" / "datasets" / "siena" / "raw"
META_DIR = REPO_ROOT / "AI-ML" / "datasets" / "siena" / "metadata"
PILOT_DIR = REPO_ROOT / "AI-ML" / "datasets" / "siena" / "pilot"
PLOT_DIR = PILOT_DIR / "plots"
QUALITY_DIR = REPO_ROOT / "AI-ML" / "datasets" / "siena" / "quality_reports"
REPORT_DIR = REPO_ROOT / "AI-ML" / "reports" / "siena"
DOC_DIR = REPO_ROOT / "Documentation" / "dataset-preparation" / "siena"

INVENTORY_CSV = META_DIR / "siena_recording_inventory.csv"
ANNS_CSV = META_DIR / "siena_annotations.csv"
COMMON_JSON = META_DIR / "siena_common_channels.json"


def get_avail_ram_mb() -> float:
    class MEMORYSTATUSEX(ctypes.Structure):
        _fields_ = [
            ("dwLength", ctypes.c_ulong),
            ("dwMemoryLoad", ctypes.c_ulong),
            ("ullTotalPhys", ctypes.c_ulonglong),
            ("ullAvailPhys", ctypes.c_ulonglong),
            ("ullTotalPageFile", ctypes.c_ulonglong),
            ("ullAvailPageFile", ctypes.c_ulonglong),
            ("ullTotalVirtual", ctypes.c_ulonglong),
            ("ullAvailVirtual", ctypes.c_ulonglong),
            ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
        ]
    ms = MEMORYSTATUSEX()
    ms.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(ms))
    return ms.ullAvailPhys / (1024 ** 2)


def select_pilot_recordings(inv_rows: list[dict], ann_by_rec: dict) -> list[dict]:
    """Select diverse verified recordings across patients, layouts, durations & seizure counts."""
    preferred = [
        "PN00-1.edf",     # Short recording, Fp2-first layout, 1 verified seizure
        "PN06-1.edf",     # Different patient, Fp2-last layout, 1 verified seizure (typo PNO6 normalized)
        "PN10-1.edf",     # Reduced-channel patient (PN10), verified seizure
        "PN12-1.2.edf",   # Multi-seizure recording (2 seizures in 1 EDF)
        "PN14-1.edf",     # Different patient, short WIAS seizure
    ]
    inv_by_fn = {r["filename"]: r for r in inv_rows}
    selected = []
    for fn in preferred:
        r = inv_by_fn.get(fn)
        if r and r["header_read_status"] == "OK" and r["annotation_parse_status"] in ("VERIFIED", "VALID_WITH_WARNING"):
            selected.append(r)

    # Fallback if any preferred recording wasn't eligible
    if len(selected) < 4:
        seen = {r["filename"] for r in selected}
        for r in inv_rows:
            if r["filename"] in seen:
                continue
            if r["header_read_status"] == "OK" and r["annotation_parse_status"] in ("VERIFIED", "VALID_WITH_WARNING"):
                selected.append(r)
                seen.add(r["filename"])
            if len(selected) >= 4:
                break
    return selected


def plot_recording_segment(
    npz_path: Path,
    seizure_intervals: list[tuple[float, float]],
    out_png: Path,
    title: str,
) -> None:
    """Plot 30s around seizure onset (or first seizure) showing up to 8 representative channels."""
    with np.load(npz_path, allow_pickle=True) as d:
        X = d["X"]                # (N, C, W) Volts
        y = d["y"]
        starts_sec = d["starts_sec"]
        ch_names = [str(c) for c in d["channel_names"]]
        sfreq = float(d["sfreq"])

    if len(X) == 0:
        return

    # Flatten contiguous chunk around first seizure onset (or middle of recording)
    n_win, n_ch, w_len = X.shape
    pick_ch = list(range(min(8, n_ch)))
    target_t = seizure_intervals[0][0] if seizure_intervals else float(starts_sec[len(starts_sec) // 2])
    center_idx = int(np.argmin(np.abs(starts_sec - target_t)))
    lo = max(0, center_idx - 3)
    hi = min(n_win, center_idx + 4)

    seg = X[lo:hi, pick_ch, :].transpose(1, 0, 2).reshape(len(pick_ch), -1) * 1e6  # µV
    t0 = float(starts_sec[lo])
    t = t0 + np.arange(seg.shape[1]) / sfreq

    # Stacked offset plot
    fig, ax = plt.subplots(figsize=(13, 6))
    step = 200.0  # µV spacing
    for i, c_idx in enumerate(pick_ch):
        ax.plot(t, seg[i] + i * step, linewidth=0.55, color="#1f4e79")
    ax.set_yticks([i * step for i in range(len(pick_ch))])
    ax.set_yticklabels([ch_names[c] for c in pick_ch])
    ax.set_xlabel("Time from recording start (s)")
    ax.set_ylabel("Channel (stacked, 200 µV spacing)")
    ax.set_title(title)

    # Mark seizure onset/offset lines if in view
    for s_st, s_en in seizure_intervals:
        if t[0] <= s_st <= t[-1]:
            ax.axvline(s_st, color="red", linestyle="--", linewidth=1.3, label="Seizure onset")
        if t[0] <= s_en <= t[-1]:
            ax.axvline(s_en, color="green", linestyle="--", linewidth=1.3, label="Seizure offset")

    handles, labels = ax.get_legend_handles_labels()
    if handles:
        by_lbl = dict(zip(labels, handles))
        ax.legend(by_lbl.values(), by_lbl.keys(), loc="upper right")

    ax.grid(alpha=0.25)
    fig.tight_layout()
    fig.savefig(out_png, dpi=130)
    plt.close(fig)


def main() -> int:
    cfg = load_config()
    PILOT_DIR.mkdir(parents=True, exist_ok=True)
    PLOT_DIR.mkdir(parents=True, exist_ok=True)
    QUALITY_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    DOC_DIR.mkdir(parents=True, exist_ok=True)

    inv_rows = list(csv.DictReader(open(INVENTORY_CSV, "r", encoding="utf-8")))
    ann_rows = list(csv.DictReader(open(ANNS_CSV, "r", encoding="utf-8")))
    common_info = json.loads(COMMON_JSON.read_text(encoding="utf-8"))
    canonical_channels: list[str] = common_info["common_all_recordings_normalized"]

    ann_by_rec: dict[tuple[str, str], list[tuple[float, float]]] = defaultdict(list)
    for ar in ann_rows:
        if ar["parse_status"] in ("VERIFIED", "VALID_WITH_WARNING") and ar["seizure_onset_sec"] != "" and ar["seizure_offset_sec"] != "":
            ann_by_rec[(ar["patient_id"], ar["recording_filename"])].append(
                (float(ar["seizure_onset_sec"]), float(ar["seizure_offset_sec"]))
            )

    selected = select_pilot_recordings(inv_rows, ann_by_rec)
    print(f"Selected {len(selected)} pilot recordings: {[r['filename'] for r in selected]}")
    print(f"Canonical common EEG channels ({len(canonical_channels)}): {canonical_channels}")

    val_rows: list[dict] = []
    for inv in selected:
        pid = inv["patient_id"]
        rec_id = inv["recording_id"]
        fn = inv["filename"]
        edf_path = RAW_DIR / inv["relative_path"]
        raw_ch_list = json.loads(inv["channel_names"])
        norm_to_raw = {normalize_siena_channel_label(ch): ch for ch in raw_ch_list}
        selected_raw = [norm_to_raw[nm] for nm in canonical_channels]
        intervals = sorted(ann_by_rec[(pid, fn)])

        out_npz = PILOT_DIR / f"{rec_id}_pilot.npz"
        ram_before = get_avail_ram_mb()
        t0 = time.perf_counter()

        res = process_recording(
            edf_path=edf_path,
            patient_id=pid,
            recording_id=rec_id,
            selected_raw_channels=selected_raw,
            canonical_channel_names=canonical_channels,
            seizure_intervals_sec=intervals,
            annotation_verified=True,
            cfg=cfg,
            out_npz_path=out_npz,
        )
        elapsed = time.perf_counter() - t0
        ram_after = get_avail_ram_mb()

        # Re-open NPZ to verify persisted output
        with np.load(out_npz, allow_pickle=True) as d:
            X = d["X"]
            y = d["y"]
            shape_ok = (X.ndim == 3 and X.shape[1] == len(canonical_channels) and X.shape[2] == 1280 and len(X) == len(y))
            nf_count = int((~np.isfinite(X).all(axis=(1, 2))).sum())
            sfreq_saved = float(d["sfreq"])

        # Save per-recording pilot metadata CSV
        meta_csv = PILOT_DIR / f"{rec_id}_metadata.csv"
        wm = res["window_meta"]
        with open(meta_csv, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["window_id", "start_sec", "end_sec", "label", "state", "relation", "quality_flag"])
            for i in range(len(wm["labels"])):
                w.writerow([
                    wm["window_ids"][i],
                    round(float(wm["starts_sec"][i]), 3),
                    round(float(wm["ends_sec"][i]), 3),
                    int(wm["labels"][i]),
                    wm["states"][i],
                    wm["relations"][i],
                    str(wm["quality_flags"][i]),
                ])

        # Generate seizure onset/offset visual plot
        out_png = PLOT_DIR / f"{rec_id}_seizure_segment.png"
        plot_recording_segment(
            out_npz, intervals, out_png,
            f"Siena Pilot: {fn} | 0.5–40 Hz BP | 256 Hz | {len(canonical_channels)} ch",
        )

        notch_50 = res["filter_meta"]["notch"].get("50", {})
        qs = res["quality_summary"]
        val_rows.append({
            "patient_id": pid,
            "recording_id": rec_id,
            "filename": fn,
            "orig_sfreq_hz": res["orig_sfreq"],
            "out_sfreq_hz": sfreq_saved,
            "n_channels": res["n_channels"],
            "n_windows": res["n_windows"],
            "seizure_windows": res["seizure_windows"],
            "non_seizure_windows": res["non_seizure_windows"],
            "boundary_windows": res["boundary_windows"],
            "shape_ok": shape_ok,
            "nonfinite_windows": nf_count,
            "notch_50hz_psd_ratio": notch_50.get("psd_ratio", ""),
            "notch_50hz_applied": notch_50.get("applied", False),
            "flatline_windows": qs["flatline_windows"],
            "high_amp_windows": qs["high_amp_windows"],
            "extreme_amp_windows": qs["extreme_amp_windows"],
            "noisy_windows": qs["noisy_windows"],
            "discontinuity_jumps": qs["discontinuity_jumps"],
            "max_abs_uv": qs["max_abs_uv"],
            "median_rms_uv": qs["median_rms_uv"],
            "recording_quality_flag": qs["recording_flag"],
            "processing_time_sec": round(elapsed, 2),
            "ram_avail_before_mb": round(ram_before, 1),
            "ram_avail_after_mb": round(ram_after, 1),
            "npz_size_mb": round(out_npz.stat().st_size / (1024 ** 2), 2),
            "status": "PASS" if (shape_ok and nf_count == 0 and res["seizure_windows"] > 0) else "CHECK",
        })
        print(
            f"[PILOT] {fn}: shape=({res['n_windows']}, {res['n_channels']}, 1280) "
            f"sz={res['seizure_windows']} non_sz={res['non_seizure_windows']} bnd={res['boundary_windows']} "
            f"50Hz_ratio={notch_50.get('psd_ratio')} notch={notch_50.get('applied')} "
            f"time={elapsed:.1f}s flag={qs['recording_flag']} status={val_rows[-1]['status']}"
        )

    out_csv = QUALITY_DIR / "siena_pilot_validation.csv"
    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(val_rows[0].keys()))
        writer.writeheader()
        writer.writerows(val_rows)

    all_pass = all(r["status"] == "PASS" for r in val_rows)
    table_lines = [
        "| Recording | Orig/Out Hz | Shape | Seizure | Non-Seizure | Boundary | 50Hz PSD Ratio | Notch | Max µV | Flag | Status |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for r in val_rows:
        table_lines.append(
            f"| {r['filename']} | {r['orig_sfreq_hz']}/{r['out_sfreq_hz']} | "
            f"({r['n_windows']}, {r['n_channels']}, 1280) | {r['seizure_windows']} | "
            f"{r['non_seizure_windows']} | {r['boundary_windows']} | "
            f"{r['notch_50hz_psd_ratio']} | {r['notch_50hz_applied']} | {r['max_abs_uv']} | "
            f"{r['recording_quality_flag']} | {r['status']} |"
        )

    report_md = f"""# Siena Scalp EEG — Pilot Preprocessing & Validation Report

## 1. Pilot Configuration
- **Config version:** `{cfg['config_version']}`
- **Channels selected:** {len(canonical_channels)} verified common scalp EEG channels (`{canonical_channels}`)
- **Filtering:** Butterworth order-{cfg['filtering']['order']} zero-phase SOS bandpass ({cfg['filtering']['highpass_hz']}–{cfg['filtering']['lowpass_hz']} Hz) + conditional 50 Hz notch (PSD ratio threshold `{cfg['notch']['psd_ratio_threshold']}`)
- **Resampling:** Anti-aliased `scipy.signal.resample_poly` ({cfg['dataset']['sampling_frequency_original']} Hz → {cfg['dataset']['target_sampling_frequency']} Hz)
- **Windowing:** {cfg['windowing']['window_seconds']} s non-overlapping (`1280` samples/channel)

## 2. Pilot Results ({len(val_rows)} Representative Recordings)
{chr(10).join(table_lines)}

## 3. Overall Pilot Gate Decision
- **All shape/finite/seizure-alignment checks passed:** `{"YES" if all_pass else "NO"}`
- **Representative onset/offset plots saved under:** `AI-ML/datasets/siena/pilot/plots/`
- **Gate status:** `{"APPROVED — Proceed to full batch preprocessing" if all_pass else "HOLD — Inspect warnings before batch run"}`
"""
    (REPORT_DIR / "siena_pilot_validation_report.md").write_text(report_md, encoding="utf-8")
    (DOC_DIR / "pilot_validation_report.md").write_text(report_md, encoding="utf-8")

    print(f"Pilot validation complete. Gate={'PASS' if all_pass else 'CHECK'}")
    print(f"Written: {out_csv}")
    return 0 if all_pass else 1


if __name__ == "__main__":
    raise SystemExit(main())
