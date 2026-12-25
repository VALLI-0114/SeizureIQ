"""Task 1 Final Resolution: Evidence-based recovery of PN10-2, PN10-3, and PN14-3
plus formal documented exclusion of PN00-3.

Does NOT modify any original raw EDF or Seizures-list-PNxx.txt file.
Does NOT touch or reprocess any of the existing 37 verified NPZ files.
Reuses the exact existing eeg_preprocessor.process_recording() and preprocessing_config.yaml.
"""

from __future__ import annotations

import csv
import gc
import json
import sys
import time
from pathlib import Path

import numpy as np

SIENA_SRC = Path(__file__).resolve().parent
if str(SIENA_SRC) not in sys.path:
    sys.path.insert(0, str(SIENA_SRC))

from annotation_labeler import LABEL_UNCERTAIN_BOUNDARY, STATE_NAMES
from batch_preprocessor import validate_saved_npz
from eeg_preprocessor import load_config, normalize_siena_channel_label, process_recording

REPO_ROOT = Path(__file__).resolve().parents[3]
RAW_DIR = REPO_ROOT / "AI-ML" / "datasets" / "siena" / "raw"
META_DIR = REPO_ROOT / "AI-ML" / "datasets" / "siena" / "metadata"
WIN_META_DIR = META_DIR / "windows"
PROC_DIR = REPO_ROOT / "AI-ML" / "datasets" / "siena" / "processed"
QUALITY_DIR = REPO_ROOT / "AI-ML" / "datasets" / "siena" / "quality_reports"

INVENTORY_CSV = META_DIR / "siena_recording_inventory.csv"
COMMON_JSON = META_DIR / "siena_common_channels.json"
BATCH_LOG_CSV = QUALITY_DIR / "siena_batch_preprocessing_log.csv"
QA_AUDIT_CSV = QUALITY_DIR / "siena_signal_quality_audit.csv"
CH_QA_CSV = QUALITY_DIR / "siena_channel_quality_audit.csv"
EXCLUDED_CSV = QUALITY_DIR / "siena_excluded_recordings.csv"
RESOLUTION_CSV = QUALITY_DIR / "siena_needs_review_resolution.csv"

# Evidence-backed dispositions from header verification + visual EEG waveform inspection
RECOVERIES = [
    {
        "patient_id": "PN10",
        "recording_id": "PN10-2",
        "filename": "PN10-2.edf",
        "seizure_intervals_sec": [(7798.0, 7828.0)],          # 11.40.13 -> 11.40.43 (conservative end)
        "uncertain_intervals_sec": [(7828.0, 7849.0)],        # disputed 'opure' tail 11.40.43 -> 11.41.04
        "resolution_basis": (
            "Onset 11.40.13 (7798s) unambiguous on EEG (PN10-2_check.png). "
            "Annotation lists '11.41.04 opure 11.40.43'. Conservatively labeled [7798,7828]s SEIZURE (1) "
            "and disputed tail [7828,7849]s UNCERTAIN_BOUNDARY (-1) — zero unverified positive/negative assumption."
        ),
        "evidence_plot": "AI-ML/datasets/siena/quality_reports/needs_review_plots/PN10-2_check.png",
    },
    {
        "patient_id": "PN10",
        "recording_id": "PN10-3",
        "filename": "PN10-3.edf",
        "seizure_intervals_sec": [(7841.0, 7904.0)],          # 15.43.59 (ELECTRIC ONSET) -> 15.45.02
        "uncertain_intervals_sec": [(7835.0, 7841.0)],        # pre-electric clinical onset 15.43.53 -> 15.43.59
        "resolution_basis": (
            "EEG waveform (PN10-3_check.png) shows sharp electrographic spike/burst onset precisely at "
            "15.43.59 (7841s, ELECTRIC ONSET) ending at 15.45.02 (7904s). Labeled [7841,7904]s SEIZURE (1) "
            "and pre-electric clinical window [7835,7841]s UNCERTAIN_BOUNDARY (-1)."
        ),
        "evidence_plot": "AI-ML/datasets/siena/quality_reports/needs_review_plots/PN10-3_check.png",
    },
    {
        "patient_id": "PN14",
        "recording_id": "PN14-3",
        "filename": "PN14-3.edf",
        "seizure_intervals_sec": [(6740.0, 6781.0)],          # 21.10.05..21.10.46 relative to EDF hdr 19.17.45
        "uncertain_intervals_sec": [],
        "resolution_basis": (
            "EDF header start 19.17.45 gives exact midnight-crossing duration 06.57.40 - 19.17.45 = 41,995.0s "
            "(matching EDF duration 41,995.0s exactly), proving text '16.17.45' is a 3-hour typo. "
            "Waveform at 6740-6781s (PN14-3_hdr_check.png) confirms massive ictal burst ending precisely at 6781s, "
            "while 17540-17581s (PN14-3_txt_check.png) is resting background EEG."
        ),
        "evidence_plot": "AI-ML/datasets/siena/quality_reports/needs_review_plots/PN14-3_hdr_check.png",
    },
]

EXCLUSIONS = [
    {
        "patient_id": "PN00",
        "recording_id": "PN00-3",
        "filename": "PN00-3.edf",
        "final_disposition": "EXCLUDED_WITH_JUSTIFICATION",
        "resolution_basis": (
            "Annotation lists impossible offset '19.29.29' (4425s > EDF duration 2509s). "
            "Extended EEG plot (PN00-3_extended.png) shows ongoing high-amplitude rhythmic ictal activity "
            "past the hypothesized typo '18.29.29' (825s) with gradual attenuation through ~885-925s and "
            "no corroborated clinician endpoint. Excluded rather than fabricating an unverified offset."
        ),
        "evidence_plot": "AI-ML/datasets/siena/quality_reports/needs_review_plots/PN00-3_extended.png",
    }
]


def apply_uncertain_overrides(npz_path: Path, uncertain_intervals: list[tuple[float, float]]) -> tuple[np.ndarray, list[str]]:
    """Mark any window overlapping an explicit uncertain/disputed interval as -1 (UNCERTAIN_BOUNDARY)."""
    if not uncertain_intervals:
        with np.load(npz_path, allow_pickle=True) as d:
            y = d["y"]
            return y, [""] * len(y)

    with np.load(npz_path, allow_pickle=True) as d:
        data = {k: d[k] for k in d.files}

    y = data["y"].copy()
    starts = data["starts_sec"]
    ends = data["ends_sec"]
    notes = [""] * len(y)

    for i in range(len(y)):
        ws, we = float(starts[i]), float(ends[i])
        for us, ue in uncertain_intervals:
            if max(ws, us) < min(we, ue) and y[i] != LABEL_UNCERTAIN_BOUNDARY:
                y[i] = LABEL_UNCERTAIN_BOUNDARY
                notes[i] = f"DISPUTED_INTERVAL_OVERRIDE[{us:.1f},{ue:.1f}]"

    data["y"] = y
    np.savez(npz_path, **data)
    return y, notes


def main() -> int:
    cfg = load_config()
    cfg_ver = cfg["config_version"]
    win_samples = int(round(cfg["windowing"]["window_seconds"] * cfg["dataset"]["target_sampling_frequency"]))
    canonical_channels = json.loads(COMMON_JSON.read_text(encoding="utf-8"))["common_all_recordings_normalized"]
    n_ch = len(canonical_channels)

    inv_map = {r["filename"]: r for r in csv.DictReader(open(INVENTORY_CSV, encoding="utf-8"))}
    batch_rows = list(csv.DictReader(open(BATCH_LOG_CSV, encoding="utf-8")))
    qa_rows = list(csv.DictReader(open(QA_AUDIT_CSV, encoding="utf-8")))
    ch_qa_rows = list(csv.DictReader(open(CH_QA_CSV, encoding="utf-8")))

    batch_by_fn = {r["filename"]: r for r in batch_rows}
    qa_by_rid = {r["recording_id"]: r for r in qa_rows}
    # Remove any prior rows for recovered recordings from ch_qa before appending fresh
    recovered_rids = {r["recording_id"] for r in RECOVERIES}
    ch_qa_rows = [r for r in ch_qa_rows if r["recording_id"] not in recovered_rids]

    resolution_log = []

    for rec in RECOVERIES:
        pid = rec["patient_id"]
        rid = rec["recording_id"]
        fn = rec["filename"]
        inv = inv_map[fn]
        edf_path = RAW_DIR / inv["relative_path"]
        raw_chs = json.loads(inv["channel_names"])
        norm_to_raw = {normalize_siena_channel_label(c): c for c in raw_chs}
        selected_raw = [norm_to_raw[nm] for nm in canonical_channels]

        out_npz = PROC_DIR / pid / f"{rid}.npz"
        win_csv = WIN_META_DIR / f"{rid}_windows.csv"
        t0 = time.perf_counter()

        print(f"[RESOLVE] Processing {fn} (intervals={rec['seizure_intervals_sec']}, uncertain={rec['uncertain_intervals_sec']})...")
        res = process_recording(
            edf_path=edf_path,
            patient_id=pid,
            recording_id=rid,
            selected_raw_channels=selected_raw,
            canonical_channel_names=canonical_channels,
            seizure_intervals_sec=rec["seizure_intervals_sec"],
            annotation_verified=True,
            cfg=cfg,
            out_npz_path=out_npz,
        )

        # Apply explicit disputed-interval overrides (zero unverified positive/negative assumption)
        y_final, override_notes = apply_uncertain_overrides(out_npz, rec["uncertain_intervals_sec"])

        ok, v_err = validate_saved_npz(out_npz, n_ch, win_samples, cfg_ver)
        if not ok:
            out_npz.unlink(missing_ok=True)
            raise RuntimeError(f"Validation failed on recovered {fn}: {v_err}")

        wm = res["window_meta"]
        with open(win_csv, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["window_id", "patient_id", "recording_id", "start_sec", "end_sec", "label", "state", "relation", "quality_flag"])
            for i in range(len(y_final)):
                lbl = int(y_final[i])
                rel_note = override_notes[i] if override_notes[i] else wm["relations"][i]
                w.writerow([
                    wm["window_ids"][i], pid, rid,
                    round(float(wm["starts_sec"][i]), 3),
                    round(float(wm["ends_sec"][i]), 3),
                    lbl,
                    STATE_NAMES.get(lbl, "UNKNOWN"),
                    rel_note,
                    str(wm["quality_flags"][i]),
                ])

        elapsed = time.perf_counter() - t0
        n_sz = int((y_final == 1).sum())
        n_non = int((y_final == 0).sum())
        n_bnd = int((y_final == -1).sum())
        qs = res["quality_summary"]
        notch_50 = res["filter_meta"]["notch"].get("50", {})

        batch_by_fn[fn] = {
            "patient_id": pid,
            "recording_id": rid,
            "filename": fn,
            "relative_path": inv["relative_path"],
            "status": "PROCESSED",
            "resume_action": "RECOVERED_EVIDENCE_BASED",
            "config_version": cfg_ver,
            "orig_sfreq_hz": res["orig_sfreq"],
            "out_sfreq_hz": res["out_sfreq"],
            "n_channels": res["n_channels"],
            "total_windows": len(y_final),
            "seizure_windows": n_sz,
            "non_seizure_windows": n_non,
            "boundary_windows": n_bnd,
            "held_windows": 0,
            "trailing_samples_dropped": res["trailing_samples_dropped"],
            "notch_50hz_ratio": notch_50.get("psd_ratio", ""),
            "notch_50hz_applied": notch_50.get("applied", False),
            "quality_flag": qs["recording_flag"],
            "npz_path": out_npz.relative_to(REPO_ROOT).as_posix(),
            "npz_size_mb": round(out_npz.stat().st_size / (1024 ** 2), 2),
            "elapsed_sec": round(elapsed, 2),
            "reason": "RECOVERED_FROM_NEEDS_REVIEW",
        }
        qa_by_rid[rid] = {"patient_id": pid, "recording_id": rid, "filename": fn, **qs}
        for cr in res["channel_quality"]:
            ch_qa_rows.append({"patient_id": pid, "recording_id": rid, "filename": fn, **cr})

        resolution_log.append({
            "patient_id": pid,
            "recording_id": rid,
            "filename": fn,
            "previous_status": "NEEDS_REVIEW",
            "final_disposition": "VERIFIED",
            "seizure_windows": n_sz,
            "non_seizure_windows": n_non,
            "boundary_windows": n_bnd,
            "elapsed_sec": round(elapsed, 2),
            "evidence_plot": rec["evidence_plot"],
            "resolution_basis": rec["resolution_basis"],
        })
        print(f"  [OK] {fn}: win={len(y_final)} (sz={n_sz}, non={n_non}, bnd={n_bnd}) notch={notch_50.get('applied')} flag={qs['recording_flag']} {elapsed:.1f}s")
        del res, wm
        gc.collect()

    # Formally update PN00-3.edf to EXCLUDED_WITH_JUSTIFICATION
    for ex in EXCLUSIONS:
        fn = ex["filename"]
        batch_by_fn[fn]["status"] = "EXCLUDED_WITH_JUSTIFICATION"
        batch_by_fn[fn]["reason"] = "IMPOSSIBLE_OFFSET_19.29.29_NO_CORROBORATED_ENDPOINT"
        resolution_log.append({
            "patient_id": ex["patient_id"],
            "recording_id": ex["recording_id"],
            "filename": fn,
            "previous_status": "NEEDS_REVIEW",
            "final_disposition": ex["final_disposition"],
            "seizure_windows": 0,
            "non_seizure_windows": 0,
            "boundary_windows": 0,
            "elapsed_sec": 0.0,
            "evidence_plot": ex["evidence_plot"],
            "resolution_basis": ex["resolution_basis"],
        })

    # Write updated logs in deterministic order
    def write_csv(path: Path, rows: list[dict]):
        with open(path, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)

    write_csv(BATCH_LOG_CSV, sorted(batch_by_fn.values(), key=lambda r: (r["patient_id"], r["filename"])))
    write_csv(QA_AUDIT_CSV, sorted(qa_by_rid.values(), key=lambda r: (r["patient_id"], r["filename"])))
    write_csv(CH_QA_CSV, sorted(ch_qa_rows, key=lambda r: (r["patient_id"], r["filename"], r["channel"])))
    write_csv(
        EXCLUDED_CSV,
        [
            {
                "patient_id": ex["patient_id"],
                "recording_id": ex["recording_id"],
                "filename": ex["filename"],
                "status": ex["final_disposition"],
                "reason": ex["resolution_basis"],
            }
            for ex in EXCLUSIONS
        ],
    )
    write_csv(RESOLUTION_CSV, resolution_log)

    # Update quality review CSV
    qr_rows = [r for r in sorted(qa_by_rid.values(), key=lambda r: (r["patient_id"], r["filename"])) if r.get("recording_flag") in ("MANUAL_REVIEW", "INVALID")]
    write_csv(QUALITY_DIR / "siena_quality_review.csv", qr_rows)

    print("=== NEEDS_REVIEW RESOLUTION COMPLETE ===")
    print(f"Recovered (VERIFIED): {len(RECOVERIES)} | Excluded with justification: {len(EXCLUSIONS)}")
    print(f"Saved resolution log: {RESOLUTION_CSV}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
