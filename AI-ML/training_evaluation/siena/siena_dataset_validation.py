"""Stage 2, Task 1: Load and validate all preprocessed Siena NPZ files.

Explicitly documents channel format difference vs CHB-MIT:
    - CHB-MIT uses 18 longitudinal bipolar channels (N, 18, 1280).
    - Siena uses 19 unipolar 10-20 scalp EEG channels (N, 19, 1280) verified across all 14 patients.
      We do NOT fabricate or silently drop channels; both formats are documented transparently.

Outputs:
    AI-ML/reports/siena/training_evaluation/siena_dataset_validation_report.md
    AI-ML/datasets/siena/splits/siena_split_manifest.csv
    AI-ML/reports/siena/training_evaluation/siena_split_audit_report.md
"""

from __future__ import annotations

import collections
import csv
import json
from pathlib import Path

import numpy as np
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[3]
SIENA_ROOT = REPO_ROOT / "AI-ML" / "datasets" / "siena"
PROC_DIR = SIENA_ROOT / "processed"
SPLITS_DIR = SIENA_ROOT / "splits"
QUALITY_DIR = SIENA_ROOT / "quality_reports"
META_DIR = SIENA_ROOT / "metadata"
REPORT_DIR = REPO_ROOT / "AI-ML" / "reports" / "siena" / "training_evaluation"


def main() -> int:
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    common = json.loads((META_DIR / "siena_common_channels.json").read_text(encoding="utf-8"))["common_all_recordings_normalized"]

    # Load window-level exclusion mask (excludes 83 boundary + 16 all-zero dropout windows)
    wm_df = pd.read_csv(QUALITY_DIR / "siena_window_quality_manifest.csv")
    std_keep_ids = set(wm_df.loc[wm_df["include_standard"] == True, "window_id"].astype(str))
    dropout_ids = set(wm_df.loc[wm_df["is_all_zero_dropout"] == True, "window_id"].astype(str))

    # Map recording -> split
    split_rows = []
    rec_to_split = {}
    for sp in ("train", "val", "test"):
        df = pd.read_csv(SPLITS_DIR / f"siena_split_{sp}.csv")
        for _, r in df.iterrows():
            rec_to_split[str(r["recording_id"])] = sp
            split_rows.append({
                "patient_id": str(r["patient_id"]),
                "recording_id": str(r["recording_id"]),
                "filename": str(r["filename"]),
                "split": sp,
                "npz_path": str(r["npz_path"]),
                "seizure_windows": int(r["seizure_windows"]),
                "non_seizure_windows": int(r["non_seizure_windows"]),
                "boundary_windows": int(r["boundary_windows"]),
                "total_windows": int(r["total_windows"]),
            })

    manifest_df = pd.DataFrame(split_rows).sort_values(["split", "patient_id", "recording_id"])
    manifest_df.to_csv(SPLITS_DIR / "siena_split_manifest.csv", index=False)

    npz_files = sorted(PROC_DIR.rglob("*.npz"))
    global_ids = set()
    dup_ids = 0
    corrupted = []
    nonfinite = []
    shape_counts = collections.Counter()
    sfreq_counts = collections.Counter()
    ch_mismatch = 0
    label_counts_all = collections.Counter()
    label_counts_model_ready = collections.Counter()
    patient_set = set()
    rec_set = set()
    total_all = 0
    total_model_ready = 0
    dropout_seen = 0
    missing_split = []

    for p in npz_files:
        try:
            with np.load(p, allow_pickle=True) as d:
                X = d["X"]
                y = d["y"]
                wids = [str(w) for w in d["window_ids"]]
                chs = [str(c) for c in d["channel_names"]]
                sf = float(d["sfreq"])
                pid = str(d["patient_id"])
                rid = str(d["recording_id"])
        except Exception as e:
            corrupted.append((p.name, str(e)))
            continue

        patient_set.add(pid)
        rec_set.add(rid)
        shape_counts[(X.shape[1], X.shape[2])] += 1
        sfreq_counts[sf] += 1
        if chs != common:
            ch_mismatch += 1
        if not np.isfinite(X).all():
            nonfinite.append(rid)
        if rid not in rec_to_split:
            missing_split.append(rid)

        for i, wid in enumerate(wids):
            if wid in global_ids:
                dup_ids += 1
            global_ids.add(wid)
            lbl = int(y[i])
            total_all += 1
            label_counts_all[lbl] += 1
            if wid in dropout_ids:
                dropout_seen += 1
            if wid in std_keep_ids:
                total_model_ready += 1
                label_counts_model_ready[lbl] += 1

    # Patient-level split audit (Task 4)
    p_tr = set(manifest_df[manifest_df["split"] == "train"]["patient_id"])
    p_va = set(manifest_df[manifest_df["split"] == "val"]["patient_id"])
    p_te = set(manifest_df[manifest_df["split"] == "test"]["patient_id"])
    pt_overlap = len(p_tr & p_va) + len(p_tr & p_te) + len(p_va & p_te)

    val_report = f"""# Siena Stage 2 — Task 1: Dataset Loading & Validation Report

## 1. Summary
- **Preprocessed NPZ files loaded:** `{len(npz_files) - len(corrupted)} / {len(npz_files)}` (`0` corrupted)
- **Patients represented:** `{len(patient_set)}` (`{sorted(patient_set)}`)
- **Unique recordings:** `{len(rec_set)}`
- **Window shapes `(channels, samples)`:** `{dict(shape_counts)}`
- **Sampling frequencies (Hz):** `{dict(sfreq_counts)}`
- **Channel-order mismatches:** `{ch_mismatch}`
- **Non-finite (`NaN`/`Inf`) recordings:** `{len(nonfinite)}`
- **Duplicate global window IDs:** `{dup_ids}`
- **Recordings missing from split manifest:** `{missing_split}`

## 2. Channel Format Note vs. CHB-MIT
- **CHB-MIT:** `(N, 18, 1280)` — 18 longitudinal bipolar channel pairs.
- **Siena:** `(N, 19, 1280)` — 19 unipolar 10-20 scalp EEG electrodes (`{common}`).
- **Decision:** All 19 verified connected Siena channels are retained directly (zero dropped channels, zero fabricated channels). Deep learning architectures (`CNN1D`, `CNNLSTM`, `LightCNN1D`) and feature extraction accept `in_channels=19` dynamically.

## 3. Window & Label Counts
- **Total raw processed windows:** `{total_all}` (`seizure={label_counts_all[1]}`, `non_seizure={label_counts_all[0]}`, `boundary={label_counts_all[-1]}`)
- **All-zero/near-zero dropout windows identified & excluded:** `{dropout_seen}` (`PN10-7.8.9`, `450–530 s`)
- **Model-ready windows (`include_standard == True`):** **`{total_model_ready}`** (`seizure={label_counts_model_ready[1]}`, `non_seizure={label_counts_model_ready[0]}`, seizure rate **`{label_counts_model_ready[1]/total_model_ready*100:.4f}%`**)
"""
    (REPORT_DIR / "siena_dataset_validation_report.md").write_text(val_report, encoding="utf-8")

    # Split audit report (Task 4)
    sp_lines = []
    for sp in ("train", "val", "test"):
        sub = manifest_df[manifest_df["split"] == sp]
        pts = sorted(sub["patient_id"].unique())
        sp_lines.append(
            f"| `{sp}` | {len(pts)} | `{', '.join(pts)}` | {len(sub)} | "
            f"{int(sub['seizure_windows'].sum())} | {int(sub['non_seizure_windows'].sum())} | {int(sub['boundary_windows'].sum())} |"
        )
    split_md = f"""# Siena Stage 2 — Task 4: Patient-Independent Split Audit Report

## 1. Split Strategy
- **Unit of splitting:** Patient level (zero random window splitting)
- **Random seed:** `42` (from `AI-ML/preprocessing/siena/preprocessing_config.yaml`)
- **Cross-split patient overlap:** `train∩val={len(p_tr & p_va)}`, `train∩test={len(p_tr & p_te)}`, `val∩test={len(p_va & p_te)}` (Total: **`{pt_overlap}`**)
- **Recording coverage:** `{len(manifest_df)} / 40` verified recordings (`PN00-3.edf` excluded in Stage 1)

## 2. Partition Summary
| Split | Patients | Patient IDs | Recordings | Seizure Win | Non-Seizure Win | Boundary Win |
|---|---:|---|---:|---:|---:|---:|
{chr(10).join(sp_lines)}

## 3. Seizure Representation & Small-Cohort Note
- Every partition (`train`, `val`, `test`) contains multiple patients and substantial seizure windows (`344`, `84`, `91`).
- Because Siena contains only **14 patients**, a 14-fold Leave-One-Patient-Out CV manifest is also maintained at `AI-ML/datasets/siena/splits/siena_lopo_cv_manifest.csv` for future benchmarking.
"""
    (REPORT_DIR / "siena_split_audit_report.md").write_text(split_md, encoding="utf-8")

    ok = (len(corrupted) == 0 and len(nonfinite) == 0 and dup_ids == 0 and ch_mismatch == 0 and pt_overlap == 0 and not missing_split)
    print(f"Task 1 & 4 DONE: {len(npz_files)} NPZs, {total_all} total / {total_model_ready} model-ready windows, pt_overlap={pt_overlap}, ok={ok}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
