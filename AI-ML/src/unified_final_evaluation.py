"""Unified Final Model Comparison: Evaluate all 6 ML & DL models on the exact same
patient-independent test set (781 windows: 169 seizure, 612 non-seizure).
"""

from __future__ import annotations

from pathlib import Path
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

from phase3_features import extract_batch_features
from phase5_dl import CNN1D, CNNLSTM, LightCNN1D

PROCESSED = Path("AI-ML/datasets/processed")
FEAT_DIR = PROCESSED / "features"
ML_DIR = Path("AI-ML/models/ml")
DL_DIR = Path("AI-ML/models/dl")
VIS_DIR = Path("AI-ML/visualizations/eval")


def compute_metrics(name: str, y_true: np.ndarray, y_prob: np.ndarray, thresh: float = 0.5) -> dict:
    y_pred = (y_prob >= thresh).astype(int)
    tn, fp, fn, tp = confusion_matrix(y_true, y_pred, labels=[0, 1]).ravel()
    spec = tn / (tn + fp) if (tn + fp) > 0 else 0.0
    total_hours = len(y_true) * 5.0 / 3600.0
    fa_per_hr = fp / total_hours if total_hours > 0 else 0.0
    return {
        "model": name,
        "n_test": len(y_true),
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
        "precision": round(float(precision_score(y_true, y_pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y_true, y_pred, zero_division=0)), 4),
        "specificity": round(float(spec), 4),
        "f1": round(float(f1_score(y_true, y_pred, zero_division=0)), 4),
        "roc_auc": round(float(roc_auc_score(y_true, y_prob)), 4),
        "fa_per_hr": round(float(fa_per_hr), 2),
        "tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp),
    }


def main() -> int:
    VIS_DIR.mkdir(parents=True, exist_ok=True)

    # Load the exact same patient-independent test set (dl_cache_test.npz: 781 windows)
    d = np.load(PROCESSED / "dl_cache_test.npz")
    X_dl, y_test = d["X"], d["y"].astype(int)

    # Extract identical features for ML models using train-fitted scaler & selector
    scaler = joblib.load(FEAT_DIR / "scaler.joblib")
    selector = joblib.load(FEAT_DIR / "selector.joblib")
    X_ml = selector.transform(scaler.transform(extract_batch_features(X_dl)))

    X_dl_t = torch.from_numpy(X_dl)

    rows = []
    cms = {}
    fig_roc, ax_roc = plt.subplots(figsize=(7, 5))

    for name in ["LogisticRegression", "RandomForest", "SVM"]:
        m = joblib.load(ML_DIR / f"{name}.joblib")
        probs = m.predict_proba(X_ml)[:, 1]
        rows.append(compute_metrics(name, y_test, probs))
        cms[name] = confusion_matrix(y_test, (probs >= 0.5).astype(int), labels=[0, 1])
        fpr, tpr, _ = roc_curve(y_test, probs)
        ax_roc.plot(fpr, tpr, label=f"{name} (AUC={rows[-1]['roc_auc']})")

    for name, cls in [("CNN1D", CNN1D), ("CNNLSTM", CNNLSTM), ("LightCNN1D", LightCNN1D)]:
        model = cls()
        model.load_state_dict(torch.load(DL_DIR / f"{name}.pt", map_location="cpu"))
        model.eval()
        with torch.no_grad():
            probs = torch.sigmoid(model(X_dl_t)).numpy()
        rows.append(compute_metrics(name, y_test, probs))
        cms[name] = confusion_matrix(y_test, (probs >= 0.5).astype(int), labels=[0, 1])
        fpr, tpr, _ = roc_curve(y_test, probs)
        ax_roc.plot(fpr, tpr, label=f"{name} (AUC={rows[-1]['roc_auc']})")

    ax_roc.plot([0, 1], [0, 1], "k--", alpha=0.4)
    ax_roc.set_xlabel("False Positive Rate")
    ax_roc.set_ylabel("True Positive Rate")
    ax_roc.set_title("Unified Test-Set ROC Curves (N = 781)")
    ax_roc.legend(fontsize=8)
    fig_roc.tight_layout()
    fig_roc.savefig(VIS_DIR / "unified_roc_curves.png", dpi=150)
    plt.close(fig_roc)

    fig_cm, axes = plt.subplots(2, 3, figsize=(12, 7))
    for ax, (name, cm) in zip(axes.ravel(), cms.items()):
        ConfusionMatrixDisplay(cm, display_labels=["Non-Sz", "Sz"]).plot(ax=ax, colorbar=False)
        ax.set_title(name)
    fig_cm.tight_layout()
    fig_cm.savefig(VIS_DIR / "unified_confusion_matrices.png", dpi=150)
    plt.close(fig_cm)

    res_df = pd.DataFrame(rows).sort_values("f1", ascending=False)
    res_df.to_csv("AI-ML/models/unified_final_comparison.csv", index=False)

    report = f"""# Final Model Comparison Report (Unified Test Set, N = {len(y_test)})

## 1. Resolution of Test-Set Mismatch
- Previously, ML models were evaluated on 1,699 windows (`max_nsz=30`) while DL models were evaluated on 781 windows (`max_nsz=12`).
- All 6 models are now evaluated on the **exact same 781 patient-independent test windows** (169 seizure, 612 non-seizure; 1.085 hours).

## 2. Unified Test-Set Results
{res_df.to_string(index=False)}

## 3. Final Model Selection
- **Selected Model:** `{res_df.iloc[0]['model']}` (highest F1 = {res_df.iloc[0]['f1']}, Accuracy = {res_df.iloc[0]['accuracy']}, Specificity = {res_df.iloc[0]['specificity']}).
- **Plots:** `AI-ML/visualizations/eval/unified_roc_curves.png`, `AI-ML/visualizations/eval/unified_confusion_matrices.png`
"""
    Path("AI-ML/models/final_model_comparison_report.md").write_text(report, encoding="utf-8")
    print(res_df.to_string(index=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
