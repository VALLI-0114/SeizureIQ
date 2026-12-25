"""Stage 2, Task 3: Extract identical 15 EEG features (reusing CHB-MIT phase3_features.py logic).

Pipeline:
    1. Computes the exact same 21 base time/frequency/Hjorth features (averaged across Siena's 19 channels).
    2. Fits StandardScaler() and SelectKBest(f_classif, k=15) on TRAIN ONLY (zero data leakage).
    3. Saves siena_train_features.csv, siena_val_features.csv, siena_test_features.csv.
    4. Saves unified standardized DL window caches (dl_cache_train/val/test.npz) for exact parity.
    5. Filters strictly by `include_standard == True` from siena_window_quality_manifest.csv
       (excludes 83 boundary + 16 all-zero dropout windows).

Note on scaling consistency:
    Per-window z-score normalization `(x - mean) / (std + 1e-6)` is applied for DL caches
    (mirroring CHB-MIT `phase5_dl.py`). For ML features, we extract on the ORIGINAL physical
    filtered signals (Volts, preserving real amplitude/band-power separability!) and fit
    StandardScaler on train features ONLY (mirroring CHB-MIT `phase3_features.py`).
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from typing import Callable

import joblib
import numpy as np
import pandas as pd
from sklearn.feature_selection import SelectKBest, f_classif
from sklearn.preprocessing import StandardScaler

REPO_ROOT = Path(__file__).resolve().parents[3]


def _load_phase3_features() -> tuple[list[str], Callable[[np.ndarray], np.ndarray]]:
    """Load FEATURE_NAMES and extract_batch_features from AI-ML/src/phase3_features.py."""
    mod_path = REPO_ROOT / "AI-ML" / "src" / "phase3_features.py"
    spec = importlib.util.spec_from_file_location("phase3_features", mod_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Could not load {mod_path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return list(mod.FEATURE_NAMES), mod.extract_batch_features


FEATURE_NAMES, extract_batch_features = _load_phase3_features()

SIENA_ROOT = REPO_ROOT / "AI-ML" / "datasets" / "siena"
FEAT_DIR = SIENA_ROOT / "features"
SPLITS_DIR = SIENA_ROOT / "splits"
QUALITY_DIR = SIENA_ROOT / "quality_reports"
REPORT_DIR = REPO_ROOT / "AI-ML" / "reports" / "siena" / "training_evaluation"


def standardize_windows(X: np.ndarray) -> np.ndarray:
    """Exact CHB-MIT phase5_dl.py per-window channel standardization."""
    mean = X.mean(axis=2, keepdims=True)
    std = X.std(axis=2, keepdims=True) + 1e-6
    return ((X - mean) / std).astype(np.float32)


def build_split_data(
    manifest: pd.DataFrame,
    keep_ids: set[str],
    split: str,
    max_nsz_per_rec: int,
    seed: int = 42,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, pd.DataFrame]:
    rng = np.random.default_rng(seed)
    sub = manifest[manifest["split"] == split]
    X_raw_list, y_list, meta_rows = [], [], []

    for _, row in sub.iterrows():
        with np.load(REPO_ROOT / row["npz_path"], allow_pickle=True) as d:
            X = d["X"]
            y = d["y"]
            wids = d["window_ids"]
            ssec = d["starts_sec"]
        valid = np.array([str(w) in keep_ids for w in wids], dtype=bool)
        sz_idx = np.where((y == 1) & valid)[0]
        nsz_idx = np.where((y == 0) & valid)[0]
        if len(nsz_idx) > max_nsz_per_rec:
            nsz_idx = np.sort(rng.choice(nsz_idx, size=max_nsz_per_rec, replace=False))
        sel = np.concatenate([sz_idx, nsz_idx])
        if len(sel) == 0:
            continue
        X_raw_list.append(X[sel])
        y_list.append(y[sel].astype(int))
        for i in sel:
            meta_rows.append({
                "window_id": str(wids[i]),
                "patient_id": str(row["patient_id"]),
                "recording_id": str(row["recording_id"]),
                "start_sec": round(float(ssec[i]), 3),
                "label": int(y[i]),
            })

    X_raw = np.concatenate(X_raw_list, axis=0)
    y_all = np.concatenate(y_list, axis=0)
    meta_df = pd.DataFrame(meta_rows)
    feats = extract_batch_features(X_raw)
    X_dl = standardize_windows(X_raw)
    return feats, X_dl, y_all, meta_df


def main() -> int:
    FEAT_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)

    manifest = pd.read_csv(SPLITS_DIR / "siena_split_manifest.csv")
    wm = pd.read_csv(QUALITY_DIR / "siena_window_quality_manifest.csv")
    keep_ids = set(wm.loc[wm["include_standard"] == True, "window_id"].astype(str))

    # Keep ALL seizure windows + stratified 30 non-seizure/rec for balanced ML/DL training & unified cache
    X_tr_f, X_tr_dl, y_tr, m_tr = build_split_data(manifest, keep_ids, "train", max_nsz_per_rec=30, seed=42)
    X_va_f, X_va_dl, y_va, m_va = build_split_data(manifest, keep_ids, "val", max_nsz_per_rec=30, seed=42)
    X_te_f, X_te_dl, y_te, m_te = build_split_data(manifest, keep_ids, "test", max_nsz_per_rec=30, seed=42)

    # Fit scaler & SelectKBest(k=15) on TRAIN ONLY
    scaler = StandardScaler()
    X_tr_s = scaler.fit_transform(X_tr_f)
    X_va_s = scaler.transform(X_va_f)
    X_te_s = scaler.transform(X_te_f)

    selector = SelectKBest(score_func=f_classif, k=15)
    X_tr_sel = selector.fit_transform(X_tr_s, y_tr)
    X_va_sel = selector.transform(X_va_s)
    X_te_sel = selector.transform(X_te_s)

    selected_names = [n for n, keep in zip(FEATURE_NAMES, selector.get_support()) if keep]
    scores = {n: round(float(sc), 3) for n, sc in zip(FEATURE_NAMES, np.nan_to_num(selector.scores_))}

    # Validate zero NaN/Inf in extracted features
    assert np.isfinite(X_tr_sel).all() and np.isfinite(X_va_sel).all() and np.isfinite(X_te_sel).all()

    # Save CSVs (exact deliverables)
    for sp, mat, meta_df in [("train", X_tr_sel, m_tr), ("val", X_va_sel, m_va), ("test", X_te_sel, m_te)]:
        df_out = pd.concat([meta_df.reset_index(drop=True), pd.DataFrame(mat, columns=selected_names)], axis=1)
        df_out.to_csv(FEAT_DIR / f"siena_{sp}_features.csv", index=False)

    # Save transformers + DL caches + selected feature config
    joblib.dump(scaler, FEAT_DIR / "scaler.joblib")
    joblib.dump(selector, FEAT_DIR / "selector.joblib")
    (FEAT_DIR / "selected_features.json").write_text(
        json.dumps({"base_features": FEATURE_NAMES, "selected_15": selected_names, "f_scores": scores}, indent=2),
        encoding="utf-8",
    )

    np.savez_compressed(FEAT_DIR / "dl_cache_train.npz", X=X_tr_dl, y=y_tr.astype(np.float32))
    np.savez_compressed(FEAT_DIR / "dl_cache_val.npz", X=X_va_dl, y=y_va.astype(np.float32))
    np.savez_compressed(FEAT_DIR / "dl_cache_test.npz", X=X_te_dl, y=y_te.astype(np.float32))

    # Write report
    score_lines = [f"| `{n}` | {scores[n]:.3f} | {'YES' if n in selected_names else 'no'} |" for n in sorted(FEATURE_NAMES, key=lambda k: scores[k], reverse=True)]
    report = f"""# Siena Stage 2 — Task 3: Feature Extraction Report

## 1. Methodology (Reused from CHB-MIT `phase3_features.py`)
- Extracted the exact same **21 base features** (time-domain, Welch PSD band powers & relative powers, spectral entropy, dominant frequency, and Hjorth activity/mobility/complexity), averaged across Siena's 19 core 10-20 channels.
- Fit `StandardScaler()` and `SelectKBest(score_func=f_classif, k=15)` on **training split ONLY** (zero leakage).
- Strictly filtered by `include_standard == True` (`83` boundary + `16` all-zero dropout windows excluded).

## 2. Extracted Split Shapes (Unified Balanced Cache, `max_nsz=30/rec`)
| Split | Total Windows | Seizure (`1`) | Non-Seizure (`0`) | Features | NaN/Inf |
|---|---:|---:|---:|---:|---:|
| `train` | {len(y_tr)} | {int((y_tr==1).sum())} | {int((y_tr==0).sum())} | `15` | `0` |
| `val` | {len(y_va)} | {int((y_va==1).sum())} | {int((y_va==0).sum())} | `15` | `0` |
| `test` | {len(y_te)} | {int((y_te==1).sum())} | {int((y_te==0).sum())} | `15` | `0` |

## 3. Selected 15 Features & ANOVA F-Scores (Train Only)
| Feature | F-Score | Selected |
|---|---:|---|
{chr(10).join(score_lines)}

## 4. Note on Scaling
- **ML features:** Extracted from original filtered physical EEG (Volts) and scaled with train-only `StandardScaler`.
- **DL caches:** Standardized per-window per-channel `(x - mean) / (std + 1e-6)` matching CHB-MIT `phase5_dl.py`.
- **Continuous evaluation:** Task 7/8 will additionally evaluate ALL 6 models on the **100% un-downsampled continuous test recordings** (`PN06-1..5`, `PN09-1..3` ≈ `18.9 h`) for true false-alarms/hour and event-level sensitivity.
"""
    (REPORT_DIR / "siena_feature_extraction_report.md").write_text(report, encoding="utf-8")
    print(f"Task 3 DONE: train={X_tr_sel.shape} (sz={int((y_tr==1).sum())}), val={X_va_sel.shape} (sz={int((y_va==1).sum())}), test={X_te_sel.shape} (sz={int((y_te==1).sum())})")
    print("Selected 15:", selected_names)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
