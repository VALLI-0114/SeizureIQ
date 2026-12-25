"""Build finalized Task 1 recording disposition manifest, window-level quality
manifest, and unified data-quality policy directly from the actual saved NPZs.

Does NOT modify any raw EDF, annotation, or processed NPZ file.
"""

from __future__ import annotations

import collections
import csv
import json
import sys
from pathlib import Path

import numpy as np

SIENA_SRC = Path(__file__).resolve().parent
if str(SIENA_SRC) not in sys.path:
    sys.path.insert(0, str(SIENA_SRC))

from eeg_preprocessor import load_config
from signal_quality import QualityThresholds, audit_windows

REPO_ROOT = Path(__file__).resolve().parents[3]
META_DIR = REPO_ROOT / "AI-ML" / "datasets" / "siena" / "metadata"
PROC_DIR = REPO_ROOT / "AI-ML" / "datasets" / "siena" / "processed"
QUALITY_DIR = REPO_ROOT / "AI-ML" / "datasets" / "siena" / "quality_reports"
REPORT_DIR = REPO_ROOT / "AI-ML" / "reports" / "siena"
DOC_DIR = REPO_ROOT / "Documentation" / "dataset-preparation" / "siena"

INVENTORY_CSV = META_DIR / "siena_recording_inventory.csv"
BATCH_LOG_CSV = QUALITY_DIR / "siena_batch_preprocessing_log.csv"
RESOLUTION_CSV = QUALITY_DIR / "siena_needs_review_resolution.csv"
COMMON_JSON = META_DIR / "siena_common_channels.json"

OUT_REC_DISP = QUALITY_DIR / "siena_recording_disposition.csv"
OUT_WIN_MANIFEST = QUALITY_DIR / "siena_window_quality_manifest.csv"
OUT_POLICY_MD = REPORT_DIR / "siena_window_quality_policy.md"

ALL_ZERO_STD_THRESH_V = 1e-12  # < 1e-6 uV (filter ringing of dead-zero EDF dropout)


def main() -> int:
    cfg = load_config()
    thresh = QualityThresholds.from_config(cfg["quality"])
    common = json.loads(COMMON_JSON.read_text(encoding="utf-8"))["common_all_recordings_normalized"]

    inv_rows = list(csv.DictReader(open(INVENTORY_CSV, encoding="utf-8")))
    batch_by_fn = {r["filename"]: r for r in csv.DictReader(open(BATCH_LOG_CSV, encoding="utf-8"))}
    res_by_fn = {}
    if RESOLUTION_CSV.exists():
        res_by_fn = {r["filename"]: r for r in csv.DictReader(open(RESOLUTION_CSV, encoding="utf-8"))}

    # 1. Recording disposition manifest (ALL 41 source EDFs)
    disp_rows = []
    for inv in sorted(inv_rows, key=lambda r: (r["patient_id"], r["filename"])):
        fn = inv["filename"]
        br = batch_by_fn.get(fn, {})
        rr = res_by_fn.get(fn, {})
        if br.get("status") == "PROCESSED":
            final_disp = "VERIFIED"
            note = rr.get("resolution_basis") or "Verified annotation & checksum; passed full preprocessing and NPZ QA."
        else:
            final_disp = br.get("status", "EXCLUDED_WITH_JUSTIFICATION")
            note = rr.get("resolution_basis") or br.get("reason", "")

        disp_rows.append({
            "patient_id": inv["patient_id"],
            "recording_id": inv["recording_id"],
            "filename": fn,
            "checksum_status": inv["checksum_status"],
            "duration_sec": inv["duration_sec"],
            "orig_sfreq_hz": inv["sampling_frequency_hz"],
            "initial_annotation_status": inv["annotation_parse_status"],
            "final_disposition": final_disp,
            "processed_npz_path": br.get("npz_path", ""),
            "total_windows": br.get("total_windows", 0),
            "seizure_windows": br.get("seizure_windows", 0),
            "non_seizure_windows": br.get("non_seizure_windows", 0),
            "boundary_windows": br.get("boundary_windows", 0),
            "notch_50hz_applied": br.get("notch_50hz_applied", ""),
            "recording_quality_flag": br.get("quality_flag", ""),
            "disposition_reason": note,
        })

    with open(OUT_REC_DISP, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(disp_rows[0].keys()))
        w.writeheader()
        w.writerows(disp_rows)

    # 2. Window-level quality & disposition manifest (ALL processed windows)
    disp_counts = collections.Counter()
    lbl_by_disp = collections.Counter()
    flag_counts = collections.Counter()
    all_zero_count = 0
    total_win = 0
    sz_by_disp = collections.Counter()

    win_fields = [
        "window_id", "patient_id", "recording_id", "start_sec", "end_sec",
        "label", "quality_flag", "is_all_zero_dropout", "flag_reasons",
        "model_ready_disposition", "include_strict", "include_standard",
    ]
    with open(OUT_WIN_MANIFEST, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=win_fields)
        w.writeheader()

        for p in sorted(PROC_DIR.rglob("*.npz")):
            with np.load(p, allow_pickle=True) as d:
                X = d["X"]
                y = d["y"]
                wids = [str(x) for x in d["window_ids"]]
                ssec = d["starts_sec"]
                esec = d["ends_sec"]
                sf = float(d["sfreq"])
                pid = str(d["patient_id"])
                rid = str(d["recording_id"])

            qa = audit_windows(X, common, sf, thresh)
            qf = qa["window_flags"]
            # Vectorized per-window std check for dead-zero acquisition dropouts
            w_stds = X.std(axis=(1, 2))

            for i in range(len(y)):
                total_win += 1
                lbl = int(y[i])
                flag = str(qf[i])
                flag_counts[flag] += 1
                is_zero = bool(w_stds[i] < ALL_ZERO_STD_THRESH_V)
                if is_zero:
                    all_zero_count += 1

                reasons = []
                if is_zero:
                    reasons.append("ALL_ZERO_DROPOUT")
                if qa["window_flatline"][i]:
                    reasons.append("FLATLINE")
                if qa["window_extreme_amp"][i]:
                    reasons.append("EXTREME_AMP")
                if qa["window_high_ptp"][i]:
                    reasons.append("HIGH_PTP")
                if qa["window_high_amp"][i]:
                    reasons.append("HIGH_AMP")
                if qa["window_excess_var"][i]:
                    reasons.append("EXCESS_VAR")
                if qa["window_noisy"][i]:
                    reasons.append("NOISY")

                if is_zero:
                    mr_disp = "EXCLUDE_ALL_ZERO_DROPOUT"
                    inc_strict = False
                    inc_std = False
                elif lbl == -1:
                    mr_disp = "EXCLUDE_BOUNDARY_AMBIGUOUS"
                    inc_strict = False
                    inc_std = False
                elif lbl not in (0, 1):
                    mr_disp = "EXCLUDE_INVALID_LABEL"
                    inc_strict = False
                    inc_std = False
                elif flag == "PASS":
                    mr_disp = "INCLUDE_CLEAN"
                    inc_strict = True
                    inc_std = True
                elif flag == "WARNING":
                    mr_disp = "INCLUDE_WITH_WARNING"
                    inc_strict = True
                    inc_std = True
                elif flag == "MANUAL_REVIEW":
                    mr_disp = "INCLUDE_REVIEW_FLAGGED"
                    inc_strict = False
                    inc_std = True
                else:
                    mr_disp = "EXCLUDE_INVALID"
                    inc_strict = False
                    inc_std = False

                disp_counts[mr_disp] += 1
                lbl_by_disp[(mr_disp, lbl)] += 1
                if lbl == 1:
                    sz_by_disp[mr_disp] += 1

                w.writerow({
                    "window_id": wids[i],
                    "patient_id": pid,
                    "recording_id": rid,
                    "start_sec": round(float(ssec[i]), 3),
                    "end_sec": round(float(esec[i]), 3),
                    "label": lbl,
                    "quality_flag": flag,
                    "is_all_zero_dropout": is_zero,
                    "flag_reasons": "+".join(reasons) if reasons else "NONE",
                    "model_ready_disposition": mr_disp,
                    "include_strict": inc_strict,
                    "include_standard": inc_std,
                })

    n_inc_std = disp_counts["INCLUDE_CLEAN"] + disp_counts["INCLUDE_WITH_WARNING"] + disp_counts["INCLUDE_REVIEW_FLAGGED"]
    n_inc_strict = disp_counts["INCLUDE_CLEAN"] + disp_counts["INCLUDE_WITH_WARNING"]
    sz_std = sz_by_disp["INCLUDE_CLEAN"] + sz_by_disp["INCLUDE_WITH_WARNING"] + sz_by_disp["INCLUDE_REVIEW_FLAGGED"]
    sz_strict = sz_by_disp["INCLUDE_CLEAN"] + sz_by_disp["INCLUDE_WITH_WARNING"]

    policy_md = f"""# Siena Scalp EEG — Final Window Data-Quality & Disposition Policy

## 1. Policy Summary (Actual Measured Counts Across All {total_win} Processed Windows)
Categories below are **mutually exclusive** in `model_ready_disposition` inside `siena_window_quality_manifest.csv`:

| Disposition | Count | % of Total | Seizure Win | `include_standard` | `include_strict` | Rationale |
|---|---:|---:|---:|---|---|---|
| `INCLUDE_CLEAN` | {disp_counts['INCLUDE_CLEAN']} | {disp_counts['INCLUDE_CLEAN']/total_win*100:.2f}% | {sz_by_disp['INCLUDE_CLEAN']} | True | True | Verified label (`0`/`1`), quality `PASS` |
| `INCLUDE_WITH_WARNING` | {disp_counts['INCLUDE_WITH_WARNING']} | {disp_counts['INCLUDE_WITH_WARNING']/total_win*100:.2f}% | {sz_by_disp['INCLUDE_WITH_WARNING']} | True | True | Verified label (`0`/`1`), mild amplitude (`500–1500 µV`) or HF ratio warning; physiologically valid |
| `INCLUDE_REVIEW_FLAGGED` | {disp_counts['INCLUDE_REVIEW_FLAGGED']} | {disp_counts['INCLUDE_REVIEW_FLAGGED']/total_win*100:.2f}% | {sz_by_disp['INCLUDE_REVIEW_FLAGGED']} | True | False | Verified label (`0`/`1`), non-dropout `MANUAL_REVIEW` (often genuine high-amplitude ictal discharges/muscle — **retained in standard set to avoid losing ~21% of seizure windows**) |
| `EXCLUDE_BOUNDARY_AMBIGUOUS` | {disp_counts['EXCLUDE_BOUNDARY_AMBIGUOUS']} | {disp_counts['EXCLUDE_BOUNDARY_AMBIGUOUS']/total_win*100:.2f}% | {sz_by_disp['EXCLUDE_BOUNDARY_AMBIGUOUS']} | False | False | Partial overlap with seizure onset/offset or disputed annotation interval (`PN10-2` `opure` tail, `PN10-3` pre-electric overlap); excluded from supervised training |
| `EXCLUDE_ALL_ZERO_DROPOUT` | {disp_counts['EXCLUDE_ALL_ZERO_DROPOUT']} | {disp_counts['EXCLUDE_ALL_ZERO_DROPOUT']/total_win*100:.2f}% | {sz_by_disp['EXCLUDE_ALL_ZERO_DROPOUT']} | False | False | Dead-zero acquisition dropout (`std < 1e-12 V`, contiguous 80 s gap in `PN10-7.8.9.edf`, `450–530 s`; 8 exact-zero windows + 8 near-zero filter-ringing windows); permanently excluded from model-ready data |

## 2. Model-Ready Totals
- **`include_standard = True` (recommended baseline):** **{n_inc_std}** windows ({sz_std} seizure / {n_inc_std - sz_std} non-seizure, seizure rate **{sz_std/max(1,n_inc_std)*100:.4f}%**)
- **`include_strict = True` (artifact-sensitivity ablation):** **{n_inc_strict}** windows ({sz_strict} seizure / {n_inc_strict - sz_strict} non-seizure, seizure rate **{sz_strict/max(1,n_inc_strict)*100:.4f}%**)
- **Class imbalance policy:** Master NPZ arrays are **never** artificially oversampled or duplicated. Stage 2 must apply class weighting, focal loss, or patient-level balanced batching inside training folds only.

## 3. Overlap Explanation
- **Raw quality flag counts** (`PASS={flag_counts['PASS']}`, `WARNING={flag_counts['WARNING']}`, `MANUAL_REVIEW={flag_counts['MANUAL_REVIEW']}`) **overlap** with `label == -1` (`UNCERTAIN_BOUNDARY`) and `is_all_zero_dropout == True` (`{all_zero_count}` windows).
- **`model_ready_disposition`** resolves all overlaps cleanly by priority: `EXCLUDE_ALL_ZERO_DROPOUT` > `EXCLUDE_BOUNDARY_AMBIGUOUS` > `INCLUDE_CLEAN` / `INCLUDE_WITH_WARNING` / `INCLUDE_REVIEW_FLAGGED`.
"""
    OUT_POLICY_MD.write_text(policy_md, encoding="utf-8")
    (DOC_DIR / "signal_quality_policy.md").write_text(policy_md, encoding="utf-8")

    print("=== FINAL MANIFESTS GENERATED ===")
    print(f"Recording dispositions: {len(disp_rows)} -> {collections.Counter(r['final_disposition'] for r in disp_rows)}")
    print(f"Window dispositions ({total_win} total): {dict(disp_counts)}")
    print(f"include_standard={n_inc_std} (sz={sz_std}) | include_strict={n_inc_strict} (sz={sz_strict})")
    print(f"Written: {OUT_REC_DISP}, {OUT_WIN_MANIFEST}, {OUT_POLICY_MD}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
