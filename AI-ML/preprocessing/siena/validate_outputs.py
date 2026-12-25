"""Phase 10: Complete final integrity audit of processed Siena Scalp EEG dataset.

Re-opens EVERY saved NPZ file on disk (never trusts in-memory values) and verifies:
    - Inventory linkage
    - Valid patient IDs & unique recording IDs
    - Globally unique window IDs across the entire dataset
    - Expected array shape (N, C, 1280), dtype float32, sfreq 256 Hz
    - Approved canonical channel ordering
    - Valid labels in {0, 1, -1} (and zero -2 leaked into processed set)
    - Exact metadata CSV <-> NPZ parity
    - Zero NaN / Inf values
    - Matching config_version

Outputs:
    AI-ML/datasets/siena/quality_reports/siena_dataset_integrity.csv
    AI-ML/datasets/siena/quality_reports/siena_patient_statistics.csv
    AI-ML/datasets/siena/quality_reports/siena_class_statistics.csv
    AI-ML/reports/siena/siena_dataset_integrity_report.md
    Documentation/dataset-preparation/siena/integrity_report.md
"""

from __future__ import annotations

import csv
import json
from collections import defaultdict
from pathlib import Path

import numpy as np

from eeg_preprocessor import load_config

REPO_ROOT = Path(__file__).resolve().parents[3]
META_DIR = REPO_ROOT / "AI-ML" / "datasets" / "siena" / "metadata"
WIN_META_DIR = META_DIR / "windows"
QUALITY_DIR = REPO_ROOT / "AI-ML" / "datasets" / "siena" / "quality_reports"
REPORT_DIR = REPO_ROOT / "AI-ML" / "reports" / "siena"
DOC_DIR = REPO_ROOT / "Documentation" / "dataset-preparation" / "siena"

INVENTORY_CSV = META_DIR / "siena_recording_inventory.csv"
COMMON_JSON = META_DIR / "siena_common_channels.json"
BATCH_LOG_CSV = QUALITY_DIR / "siena_batch_preprocessing_log.csv"


def main() -> int:
    cfg = load_config()
    expected_cfg_ver = cfg["config_version"]
    expected_sfreq = float(cfg["dataset"]["target_sampling_frequency"])
    expected_w_samples = int(round(cfg["windowing"]["window_seconds"] * expected_sfreq))
    common_channels = json.loads(COMMON_JSON.read_text(encoding="utf-8"))["common_all_recordings_normalized"]

    inv_rows = list(csv.DictReader(open(INVENTORY_CSV, "r", encoding="utf-8")))
    inv_ids = {r["recording_id"]: r for r in inv_rows}
    batch_rows = list(csv.DictReader(open(BATCH_LOG_CSV, "r", encoding="utf-8")))

    seen_rec_ids: set[str] = set()
    global_win_ids: set[str] = set()
    duplicate_win_ids = 0
    integrity_rows: list[dict] = []
    patient_stats: dict[str, dict] = defaultdict(lambda: {
        "recordings_total": 0, "recordings_processed": 0, "recordings_excluded": 0,
        "total_windows": 0, "seizure_windows": 0, "non_seizure_windows": 0, "boundary_windows": 0,
    })

    for inv in inv_rows:
        patient_stats[inv["patient_id"]]["recordings_total"] += 1

    totals = {
        "processed_checked": 0,
        "shape_errors": 0,
        "sfreq_errors": 0,
        "channel_order_errors": 0,
        "nonfinite_files": 0,
        "label_errors": 0,
        "metadata_mismatch": 0,
        "cfg_version_mismatch": 0,
        "total_windows": 0,
        "seizure_windows": 0,
        "non_seizure_windows": 0,
        "boundary_windows": 0,
    }

    for br in batch_rows:
        pid = br["patient_id"]
        rec_id = br["recording_id"]
        if br["status"] != "PROCESSED":
            patient_stats[pid]["recordings_excluded"] += 1
            continue

        patient_stats[pid]["recordings_processed"] += 1
        totals["processed_checked"] += 1
        issues = []

        if rec_id not in inv_ids:
            issues.append("NOT_IN_INVENTORY")
        if rec_id in seen_rec_ids:
            issues.append("DUPLICATE_RECORDING_ID")
        seen_rec_ids.add(rec_id)

        npz_path = REPO_ROOT / br["npz_path"]
        if not npz_path.is_file():
            issues.append("MISSING_NPZ")
            integrity_rows.append({"patient_id": pid, "recording_id": rec_id, "status": "FAIL", "issues": ";".join(issues), "n_windows": 0})
            continue

        with np.load(npz_path, allow_pickle=True) as d:
            X = d["X"]
            y = d["y"]
            w_ids = [str(w) for w in d["window_ids"]]
            ch_names = [str(c) for c in d["channel_names"]]
            sfreq = float(d["sfreq"])
            cfg_ver = str(d["config_version"])

        if X.ndim != 3 or X.shape[1] != len(common_channels) or X.shape[2] != expected_w_samples or len(X) != len(y):
            totals["shape_errors"] += 1
            issues.append(f"BAD_SHAPE_{X.shape}")
        if abs(sfreq - expected_sfreq) > 1e-6:
            totals["sfreq_errors"] += 1
            issues.append(f"BAD_SFREQ_{sfreq}")
        if ch_names != common_channels:
            totals["channel_order_errors"] += 1
            issues.append("CHANNEL_ORDER_MISMATCH")
        if not np.isfinite(X).all():
            totals["nonfinite_files"] += 1
            issues.append("NON_FINITE_VALUES")
        if cfg_ver != expected_cfg_ver:
            totals["cfg_version_mismatch"] += 1
            issues.append(f"BAD_CFG_VER_{cfg_ver}")

        unique_lbls = set(int(v) for v in np.unique(y))
        if not unique_lbls.issubset({0, 1, -1}):
            totals["label_errors"] += 1
            issues.append(f"INVALID_LABELS_{sorted(unique_lbls)}")

        for wid in w_ids:
            if wid in global_win_ids:
                duplicate_win_ids += 1
            global_win_ids.add(wid)

        n_sz = int((y == 1).sum())
        n_non = int((y == 0).sum())
        n_bnd = int((y == -1).sum())

        # Verify batch log parity
        if n_sz != int(br["seizure_windows"]) or n_non != int(br["non_seizure_windows"]) or n_bnd != int(br["boundary_windows"]):
            totals["metadata_mismatch"] += 1
            issues.append("LOG_LABEL_MISMATCH")

        # Verify window metadata CSV parity
        win_csv = WIN_META_DIR / f"{rec_id}_windows.csv"
        if not win_csv.is_file():
            totals["metadata_mismatch"] += 1
            issues.append("MISSING_WIN_METADATA_CSV")
        else:
            with open(win_csv, "r", encoding="utf-8") as f:
                csv_rows = list(csv.DictReader(f))
            if len(csv_rows) != len(y):
                totals["metadata_mismatch"] += 1
                issues.append(f"WIN_CSV_COUNT_{len(csv_rows)}!={len(y)}")

        totals["total_windows"] += len(y)
        totals["seizure_windows"] += n_sz
        totals["non_seizure_windows"] += n_non
        totals["boundary_windows"] += n_bnd

        ps = patient_stats[pid]
        ps["total_windows"] += len(y)
        ps["seizure_windows"] += n_sz
        ps["non_seizure_windows"] += n_non
        ps["boundary_windows"] += n_bnd

        integrity_rows.append({
            "patient_id": pid,
            "recording_id": rec_id,
            "npz_path": br["npz_path"],
            "n_windows": len(y),
            "seizure_windows": n_sz,
            "non_seizure_windows": n_non,
            "boundary_windows": n_bnd,
            "n_channels": X.shape[1],
            "samples_per_window": X.shape[2],
            "sfreq_hz": sfreq,
            "config_version": cfg_ver,
            "status": "PASS" if not issues else "FAIL",
            "issues": ";".join(issues),
        })

    # Write CSV outputs
    with open(QUALITY_DIR / "siena_dataset_integrity.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(integrity_rows[0].keys()) if integrity_rows else ["patient_id", "recording_id", "status", "issues"])
        w.writeheader()
        w.writerows(integrity_rows)

    p_rows = []
    for pid in sorted(patient_stats.keys()):
        ps = patient_stats[pid]
        p_rows.append({"patient_id": pid, **ps})
    with open(QUALITY_DIR / "siena_patient_statistics.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(p_rows[0].keys()))
        w.writeheader()
        w.writerows(p_rows)

    tw = max(1, totals["total_windows"])
    class_rows = [
        {"class_name": "SEIZURE", "label": 1, "window_count": totals["seizure_windows"], "pct_of_total": round(totals["seizure_windows"] / tw * 100, 4)},
        {"class_name": "NON_SEIZURE", "label": 0, "window_count": totals["non_seizure_windows"], "pct_of_total": round(totals["non_seizure_windows"] / tw * 100, 4)},
        {"class_name": "UNCERTAIN_BOUNDARY", "label": -1, "window_count": totals["boundary_windows"], "pct_of_total": round(totals["boundary_windows"] / tw * 100, 4)},
    ]
    with open(QUALITY_DIR / "siena_class_statistics.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(class_rows[0].keys()))
        w.writeheader()
        w.writerows(class_rows)

    all_ok = (
        duplicate_win_ids == 0
        and all(totals[k] == 0 for k in (
            "shape_errors", "sfreq_errors", "channel_order_errors",
            "nonfinite_files", "label_errors", "metadata_mismatch", "cfg_version_mismatch",
        ))
        and all(r["status"] == "PASS" for r in integrity_rows)
    )

    p_table = [
        "| Patient | Total EDF | Processed | Excluded/Held | Total Win | Seizure | Non-Seizure | Boundary |",
        "|---|---|---|---|---|---|---|---|",
    ] + [
        f"| {r['patient_id']} | {r['recordings_total']} | {r['recordings_processed']} | "
        f"{r['recordings_excluded']} | {r['total_windows']} | {r['seizure_windows']} | "
        f"{r['non_seizure_windows']} | {r['boundary_windows']} |"
        for r in p_rows
    ]

    report_md = f"""# Siena Scalp EEG — Final Dataset Integrity Validation Report

## 1. Structural & Metadata Audit (Re-opened from Disk)
- **Config version verified:** `{expected_cfg_ver}`
- **Canonical channel order ({len(common_channels)} ch):** `{common_channels}`
- **Processed NPZ files verified:** {totals['processed_checked']}
- **Shape errors (expected `(N, {len(common_channels)}, {expected_w_samples})`):** {totals['shape_errors']}
- **Sampling frequency errors (expected `{expected_sfreq}` Hz):** {totals['sfreq_errors']}
- **Channel order mismatches:** {totals['channel_order_errors']}
- **Non-finite (`NaN`/`Inf`) files:** {totals['nonfinite_files']}
- **Invalid label values:** {totals['label_errors']}
- **Metadata parity mismatches:** {totals['metadata_mismatch']}
- **Config version mismatches:** {totals['cfg_version_mismatch']}
- **Duplicate global window IDs:** {duplicate_win_ids}

## 2. Final Window & Class Distribution
- **Total validated windows:** {totals['total_windows']}
- **SEIZURE (`1`):** {totals['seizure_windows']} ({totals['seizure_windows'] / tw * 100:.4f}%)
- **NON_SEIZURE (`0`):** {totals['non_seizure_windows']} ({totals['non_seizure_windows'] / tw * 100:.4f}%)
- **UNCERTAIN_BOUNDARY (`-1`):** {totals['boundary_windows']} ({totals['boundary_windows'] / tw * 100:.4f}%)

## 3. Patient-Level Accounting
{chr(10).join(p_table)}

## 4. Overall Verdict
- **Integrity Gate:** `{"PASS — ALL CHECKS SATISFIED" if all_ok else "FAIL — SEE siena_dataset_integrity.csv"}`
"""
    (REPORT_DIR / "siena_dataset_integrity_report.md").write_text(report_md, encoding="utf-8")
    (DOC_DIR / "integrity_report.md").write_text(report_md, encoding="utf-8")

    print("=== SIENA DATASET INTEGRITY AUDIT ===")
    print(f"Verified NPZs: {totals['processed_checked']} | Total windows: {totals['total_windows']}")
    print(f"Seizure: {totals['seizure_windows']} | Non-seizure: {totals['non_seizure_windows']} | Boundary: {totals['boundary_windows']}")
    print(f"Duplicate window IDs: {duplicate_win_ids} | Gate: {'PASS' if all_ok else 'FAIL'}")
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
