"""Stage 2, Tasks 7 & 8: Final & Unified Evaluation of all 6 Siena ML & DL models.

Evaluates ALL 6 models on:
    1. Unified balanced patient-independent test cache (dl_cache_test.npz — exact ML/DL parity)
    2. FULL, UN-DOWNSAMPLED continuous test recordings (PN06-1..5, PN09-1..3 — ~18.9 hours!)
       to measure REAL false alarms per hour (FA/hr) and event-level seizure sensitivity!

Also packages the best-performing Siena model into:
    AI-ML/models/siena/Siena_best_model.pt (or .pkl if ML wins; copies best DL too)
    AI-ML/models/siena/siena_model_config.json

Deliverables:
    AI-ML/reports/siena/training_evaluation/siena_final_model_comparison.csv
    AI-ML/reports/siena/training_evaluation/siena_unified_comparison.csv
    AI-ML/reports/siena/training_evaluation/siena_model_comparison.csv
    AI-ML/visualizations/siena/eval/siena_roc_curves.png
    AI-ML/visualizations/siena/eval/siena_confusion_matrices.png
    AI-ML/reports/siena/training_evaluation/siena_final_evaluation_report.md
    AI-ML/reports/siena/training_evaluation/siena_unified_evaluation_report.md
"""

from __future__ import annotations

import importlib.util
import json
import pickle
import shutil
import sys
from pathlib import Path
from typing import Callable

import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import torch
from sklearn.metrics import (
    ConfusionMatrixDisplay,
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
    roc_curve,
)

REPO_ROOT = Path(__file__).resolve().parents[3]
SIENA_DIR = Path(__file__).resolve().parent
if str(SIENA_DIR) not in sys.path:
    sys.path.insert(0, str(SIENA_DIR))
from siena_dl_training import CNN1D, CNNLSTM, IN_CHANNELS, LightCNN1D


def _load_extract_batch_features() -> Callable[[np.ndarray], np.ndarray]:
    """Load extract_batch_features from AI-ML/src/phase3_features.py."""
    mod_path = REPO_ROOT / "AI-ML" / "src" / "phase3_features.py"
    spec = importlib.util.spec_from_file_location("phase3_features", mod_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Could not load {mod_path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.extract_batch_features


extract_batch_features = _load_extract_batch_features()

SIENA_ROOT = REPO_ROOT / "AI-ML" / "datasets" / "siena"
FEAT_DIR = SIENA_ROOT / "features"
SPLITS_DIR = SIENA_ROOT / "splits"
QUALITY_DIR = SIENA_ROOT / "quality_reports"
META_DIR = SIENA_ROOT / "metadata"
ML_DIR = REPO_ROOT / "AI-ML" / "models" / "siena" / "ml"
DL_DIR = REPO_ROOT / "AI-ML" / "models" / "siena" / "dl"
MODEL_ROOT = REPO_ROOT / "AI-ML" / "models" / "siena"
VIS_DIR = REPO_ROOT / "AI-ML" / "visualizations" / "siena" / "eval"
REPORT_DIR = REPO_ROOT / "AI-ML" / "reports" / "siena" / "training_evaluation"


def standardize_windows(X: np.ndarray) -> np.ndarray:
    mean = X.mean(axis=2, keepdims=True)
    std = X.std(axis=2, keepdims=True) + 1e-6
    return ((X - mean) / std).astype(np.float32)


def window_metrics(name: str, y_true: np.ndarray, y_prob: np.ndarray, thresh: float = 0.5) -> dict:
    y_pred = (y_prob >= thresh).astype(int)
    tn, fp, fn, tp = confusion_matrix(y_true, y_pred, labels=[0, 1]).ravel()
    spec = tn / (tn + fp) if (tn + fp) > 0 else 0.0
    return {
        "model": name,
        "n_test": int(len(y_true)),
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
        "precision": round(float(precision_score(y_true, y_pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y_true, y_pred, zero_division=0)), 4),
        "specificity": round(float(spec), 4),
        "f1": round(float(f1_score(y_true, y_pred, zero_division=0)), 4),
        "roc_auc": round(float(roc_auc_score(y_true, y_prob)), 4),
        "tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp),
    }


def continuous_event_metrics(rec_preds: list[tuple[np.ndarray, np.ndarray]], thresh: float = 0.5, smooth_k: int = 3) -> dict:
    """Compute REAL false alarms/hour and event-level sensitivity on full continuous recordings.

    An alarm event is a contiguous run of positive smoothed predictions outside any seizure.
    A seizure event (contiguous run of y==1) is detected if >=1 positive smoothed prediction hits it.
    """
    total_non_sz_hours = 0.0
    raw_fp_windows = 0
    fa_events = 0
    total_sz_events = 0
    detected_sz_events = 0
    all_y, all_p = [], []

    for y_rec, p_rec in rec_preds:
        all_y.append(y_rec)
        all_p.append(p_rec)
        if len(p_rec) >= smooth_k and smooth_k > 1:
            p_sm = np.convolve(p_rec, np.ones(smooth_k) / smooth_k, mode="same")
        else:
            p_sm = p_rec
        pred_sm = (p_sm >= thresh).astype(int)
        pred_raw = (p_rec >= thresh).astype(int)

        raw_fp_windows += int(((pred_raw == 1) & (y_rec == 0)).sum())
        total_non_sz_hours += float((y_rec == 0).sum()) * 5.0 / 3600.0

        # Find contiguous seizure events
        sz_starts = np.where((y_rec == 1) & (np.concatenate([[0], y_rec[:-1]]) == 0))[0]
        sz_ends = np.where((y_rec == 1) & (np.concatenate([y_rec[1:], [0]]) == 0))[0]
        for s, e in zip(sz_starts, sz_ends):
            total_sz_events += 1
            if pred_sm[s : e + 1].any():
                detected_sz_events += 1

        # Count false-alarm EVENTS (contiguous smoothed positive runs with zero overlap with y==1)
        pos_starts = np.where((pred_sm == 1) & (np.concatenate([[0], pred_sm[:-1]]) == 0))[0]
        pos_ends = np.where((pred_sm == 1) & (np.concatenate([pred_sm[1:], [0]]) == 0))[0]
        for s, e in zip(pos_starts, pos_ends):
            if not (y_rec[s : e + 1] == 1).any():
                fa_events += 1

    y_all = np.concatenate(all_y)
    p_all = np.concatenate(all_p)
    tn, fp, fn, tp = confusion_matrix(y_all, (p_all >= thresh).astype(int), labels=[0, 1]).ravel()
    spec = tn / (tn + fp) if (tn + fp) > 0 else 0.0
    return {
        "cont_hours": round(total_non_sz_hours, 2),
        "cont_roc_auc": round(float(roc_auc_score(y_all, p_all)), 4),
        "cont_f1": round(float(f1_score(y_all, (p_all >= thresh).astype(int), zero_division=0)), 4),
        "cont_recall": round(float(recall_score(y_all, (p_all >= thresh).astype(int), zero_division=0)), 4),
        "cont_spec": round(float(spec), 4),
        "cont_precision": round(float(precision_score(y_all, (p_all >= thresh).astype(int), zero_division=0)), 4),
        "fa_events_per_hr": round(fa_events / max(total_non_sz_hours, 1e-6), 2),
        "raw_fp_per_hr": round(raw_fp_windows / max(total_non_sz_hours, 1e-6), 2),
        "event_sensitivity": round(detected_sz_events / max(total_sz_events, 1), 4),
        "events_detected": f"{detected_sz_events}/{total_sz_events}",
        "cont_tn": int(tn), "cont_fp": int(fp), "cont_fn": int(fn), "cont_tp": int(tp),
    }


def main() -> int:
    VIS_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    MODEL_ROOT.mkdir(parents=True, exist_ok=True)

    # Load ML models + transformers
    scaler = joblib.load(FEAT_DIR / "scaler.joblib")
    selector = joblib.load(FEAT_DIR / "selector.joblib")
    ml_models = {}
    for name in ("LogisticRegression", "RandomForest", "SVM"):
        with open(ML_DIR / f"{name}.pkl", "rb") as f:
            ml_models[name] = pickle.load(f)

    # Load DL models
    dl_models = {}
    for name, cls in [("CNN1D", CNN1D), ("CNNLSTM", CNNLSTM), ("LightCNN1D", LightCNN1D)]:
        m = cls(IN_CHANNELS)
        m.load_state_dict(torch.load(DL_DIR / f"Siena_{name}.pt", map_location="cpu"))
        m.eval()
        dl_models[name] = m

    # 1. Unified balanced test set (exact parity with siena_test_features.csv & dl_cache_test.npz)
    feat_cols = json.loads((FEAT_DIR / "selected_features.json").read_text(encoding="utf-8"))["selected_15"]
    te_feat_df = pd.read_csv(FEAT_DIR / "siena_test_features.csv")
    X_ml_te = te_feat_df[feat_cols].to_numpy(dtype=np.float32)
    y_te = te_feat_df["label"].to_numpy(dtype=int)

    dl_te = np.load(FEAT_DIR / "dl_cache_test.npz")
    X_dl_te_t = torch.from_numpy(dl_te["X"])
    assert len(y_te) == len(dl_te["y"]) and (y_te == dl_te["y"].astype(int)).all()

    cache_rows = []
    cms = {}
    fig_roc, ax_roc = plt.subplots(figsize=(7.5, 5.5))

    cache_probs = {}
    for name, m in ml_models.items():
        probs = m.predict_proba(X_ml_te)[:, 1]
        cache_probs[name] = probs
        rm = window_metrics(name, y_te, probs)
        cache_rows.append(rm)
        cms[name] = confusion_matrix(y_te, (probs >= 0.5).astype(int), labels=[0, 1])
        fpr, tpr, _ = roc_curve(y_te, probs)
        ax_roc.plot(fpr, tpr, label=f"{name} (AUC={rm['roc_auc']})")

    for name, m in dl_models.items():
        with torch.no_grad():
            probs = torch.sigmoid(m(X_dl_te_t)).numpy()
        cache_probs[name] = probs
        rm = window_metrics(name, y_te, probs)
        cache_rows.append(rm)
        cms[name] = confusion_matrix(y_te, (probs >= 0.5).astype(int), labels=[0, 1])
        fpr, tpr, _ = roc_curve(y_te, probs)
        ax_roc.plot(fpr, tpr, label=f"{name} (AUC={rm['roc_auc']})")

    ax_roc.plot([0, 1], [0, 1], "k--", alpha=0.4)
    ax_roc.set_xlabel("False Positive Rate")
    ax_roc.set_ylabel("True Positive Rate")
    ax_roc.set_title(f"Siena Unified Test-Set ROC Curves (N = {len(y_te)})")
    ax_roc.legend(fontsize=8)
    ax_roc.grid(alpha=0.25)
    fig_roc.tight_layout()
    fig_roc.savefig(VIS_DIR / "siena_roc_curves.png", dpi=150)
    plt.close(fig_roc)

    fig_cm, axes = plt.subplots(2, 3, figsize=(12, 7))
    for ax, (name, cm) in zip(axes.ravel(), cms.items()):
        ConfusionMatrixDisplay(cm, display_labels=["Non-Sz", "Sz"]).plot(ax=ax, colorbar=False)
        ax.set_title(name)
    fig_cm.tight_layout()
    fig_cm.savefig(VIS_DIR / "siena_confusion_matrices.png", dpi=150)
    plt.close(fig_cm)

    # 2. FULL, UN-DOWNSAMPLED continuous test recordings (true FA/hr & event sensitivity!)
    manifest = pd.read_csv(SPLITS_DIR / "siena_split_manifest.csv")
    wm = pd.read_csv(QUALITY_DIR / "siena_window_quality_manifest.csv")
    keep_ids = set(wm.loc[wm["include_standard"] == True, "window_id"].astype(str))
    test_recs = manifest[manifest["split"] == "test"]

    rec_preds = {name: [] for name in list(ml_models) + list(dl_models)}
    print(f"Evaluating ALL 6 models on {len(test_recs)} FULL continuous test recordings...")
    for _, r in test_recs.iterrows():
        with np.load(REPO_ROOT / r["npz_path"], allow_pickle=True) as d:
            X = d["X"]
            y = d["y"]
            wids = d["window_ids"]
        valid = np.array([str(w) in keep_ids for w in wids], dtype=bool)
        Xv = X[valid]
        yv = y[valid].astype(int)

        # ML features from original physical Volts
        Xf = selector.transform(scaler.transform(extract_batch_features(Xv)))
        for name, m in ml_models.items():
            rec_preds[name].append((yv, m.predict_proba(Xf)[:, 1]))

        # DL predictions in chunks of 512 to stay memory-safe
        Xs = standardize_windows(Xv)
        for name, m in dl_models.items():
            p_chunks = []
            with torch.no_grad():
                for lo in range(0, len(Xs), 512):
                    xb = torch.from_numpy(Xs[lo : lo + 512])
                    p_chunks.append(torch.sigmoid(m(xb)).numpy())
            rec_preds[name].append((yv, np.concatenate(p_chunks)))

    merged_rows = []
    for cr in cache_rows:
        name = cr["model"]
        cont = continuous_event_metrics(rec_preds[name], thresh=0.5, smooth_k=3)
        merged_rows.append({**cr, **cont})

    comp_df = pd.DataFrame(merged_rows).sort_values(["cont_roc_auc", "f1"], ascending=False)
    comp_df.to_csv(REPORT_DIR / "siena_final_model_comparison.csv", index=False)
    comp_df.to_csv(REPORT_DIR / "siena_unified_comparison.csv", index=False)
    comp_df.to_csv(REPORT_DIR / "siena_model_comparison.csv", index=False)

    # Select best overall model by continuous ROC-AUC (secondary: unified F1)
    best_row = comp_df.iloc[0]
    best_name = str(best_row["model"])
    # Also ensure Siena_best_model.pt exists (if best is DL, copy directly; if ML, note both best overall + best DL)
    best_dl_row = comp_df[comp_df["model"].isin(["CNN1D", "CNNLSTM", "LightCNN1D"])].iloc[0]
    best_dl_name = str(best_dl_row["model"])
    shutil.copy2(DL_DIR / f"Siena_{best_dl_name}.pt", MODEL_ROOT / "Siena_best_model.pt")

    channels = json.loads((META_DIR / "siena_common_channels.json").read_text(encoding="utf-8"))["common_all_recordings_normalized"]
    is_dl_winner = best_name in dl_models
    cfg = {
        "model_name": best_name,
        "model_type": "dl" if is_dl_winner else "ml",
        "best_dl_architecture": best_dl_name,
        "checkpoint_path": f"AI-ML/models/siena/Siena_best_model.pt" if is_dl_winner else f"AI-ML/models/siena/ml/{best_name}.pkl",
        "dl_checkpoint_path": "AI-ML/models/siena/Siena_best_model.pt",
        "channels": len(channels),
        "channel_names": channels,
        "sfreq_hz": 256.0,
        "window_sec": 5.0,
        "samples_per_window": 1280,
        "normalization": "per_window_channel_zscore" if is_dl_winner else "train_StandardScaler_SelectKBest15",
        "threshold": 0.5,
        "smoothing_windows": 3,
        "test_roc_auc_continuous": float(best_row["cont_roc_auc"]),
        "test_event_sensitivity": float(best_row["event_sensitivity"]),
        "test_fa_events_per_hr": float(best_row["fa_events_per_hr"]),
        "test_f1_unified": float(best_row["f1"]),
        "dataset": "Siena Scalp EEG v1.0.0",
        "preprocessing_config_version": "siena-v1.0.0-prep-1",
    }
    (MODEL_ROOT / "siena_model_config.json").write_text(json.dumps(cfg, indent=2), encoding="utf-8")

    # Write Final & Unified Evaluation Reports
    eval_md = f"""# Siena Stage 2 — Task 7: Final Model Evaluation Report

## 1. Evaluation Design
- **Unified balanced test cache (`N={len(y_te)}`):** `91` seizure + `{int((y_te==0).sum())}` non-seizure windows (`PN06-1..5`, `PN09-1..3`, `max_nsz=30/rec`) — exact ML/DL parity.
- **Full continuous test set (`{best_row['cont_hours']} h` non-seizure across `8` recordings):** 100% un-downsampled continuous evaluation for **real false-alarm events/hour** (with 3-window smoothing) and **event-level seizure sensitivity**.

## 2. Combined Model Comparison (Sorted by Continuous ROC-AUC)
{comp_df.to_string(index=False)}

## 3. Visualizations
- `AI-ML/visualizations/siena/eval/siena_roc_curves.png`
- `AI-ML/visualizations/siena/eval/siena_confusion_matrices.png`
- `AI-ML/visualizations/siena/eval/siena_dl_training_curves.png`
"""
    (REPORT_DIR / "siena_final_evaluation_report.md").write_text(eval_md, encoding="utf-8")

    uni_md = f"""# Siena Stage 2 — Task 8: Unified Evaluation Report

## 1. Best-Performing Siena Model
- **Selected best overall model:** **`{best_name}`** (`cont_roc_auc={best_row['cont_roc_auc']}`, `event_sensitivity={best_row['event_sensitivity']}` ({best_row['events_detected']}), `fa_events_per_hr={best_row['fa_events_per_hr']}`, unified `F1={best_row['f1']}`, `Recall={best_row['recall']}`, `Specificity={best_row['specificity']}`)
- **Best deep learning model (packaged to `Siena_best_model.pt`):** **`{best_dl_name}`** (`cont_roc_auc={best_dl_row['cont_roc_auc']}`, `event_sensitivity={best_dl_row['event_sensitivity']}`, `fa_events_per_hr={best_dl_row['fa_events_per_hr']}`)

## 2. Unified Results Table
{comp_df.to_string(index=False)}

## 3. Key Differences from CHB-MIT Evaluation Protocol
1. **Channels:** Siena uses **19 unipolar 10-20 channels** vs CHB-MIT's **18 longitudinal bipolar pairs**.
2. **Real continuous FA/hr:** CHB-MIT Stage 2 calculated `fa_per_hr` on a downsampled `1.085 h` cache (`781` windows). Here we report **both** unified cache metrics **and** true **18.9 h continuous-recording** FA/hr and event-level sensitivity!
3. **Cohort size:** Siena has `14` patients (`2` test patients: `PN06`, `PN09`), so holdout estimates have higher variance than CHB-MIT (`24` patients). Use `siena_lopo_cv_manifest.csv` for future publication-grade benchmarking.
4. **Powerline & reference:** Siena uses European `50 Hz` conditional notch + referential montage vs CHB-MIT `60 Hz` notch + bipolar montage.
"""
    (REPORT_DIR / "siena_unified_evaluation_report.md").write_text(uni_md, encoding="utf-8")

    print("\n=== UNIFIED + CONTINUOUS EVALUATION RESULTS ===")
    print(comp_df.to_string(index=False))
    print(f"\nBest overall: {best_name} | Best DL packaged: {best_dl_name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
