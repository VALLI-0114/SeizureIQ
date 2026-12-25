"""Phase 7: Final Model Comparison & Test-Set Evaluation (ML vs DL)."""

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
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_recall_curve,
    precision_score,
    recall_score,
    roc_auc_score,
    roc_curve,
)

from phase5_dl import CNN1D, CNNLSTM, LightCNN1D, load_or_build_cache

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
    manifest = pd.read_csv(PROCESSED / "final_training_manifest.csv")

    # Test sets
    te_ml = np.load(FEAT_DIR / "test_features.npz")
    X_te_ml, y_te_ml = te_ml["X"], te_ml["y"]
    X_te_dl, y_te_dl = load_or_build_cache(manifest, "test", max_nsz=12)
    X_te_dl_t = torch.from_numpy(X_te_dl)

    rows = []
    fig, (ax_roc, ax_pr) = plt.subplots(1, 2, figsize=(12, 5))

    for name in ["LogisticRegression", "RandomForest", "SVM"]:
        m = joblib.load(ML_DIR / f"{name}.joblib")
        probs = m.predict_proba(X_te_ml)[:, 1]
        rows.append(compute_metrics(name, y_te_ml, probs))
        fpr, tpr, _ = roc_curve(y_te_ml, probs)
        prec, rec, _ = precision_recall_curve(y_te_ml, probs)
        ax_roc.plot(fpr, tpr, label=f"{name} (AUC={rows[-1]['roc_auc']})")
        ax_pr.plot(rec, prec, label=name)

    for name, cls in [("CNN1D", CNN1D), ("CNNLSTM", CNNLSTM), ("LightCNN1D", LightCNN1D)]:
        model = cls()
        model.load_state_dict(torch.load(DL_DIR / f"{name}.pt", map_location="cpu"))
        model.eval()
        with torch.no_grad():
            probs = torch.sigmoid(model(X_te_dl_t)).numpy()
        rows.append(compute_metrics(name, y_te_dl, probs))
        fpr, tpr, _ = roc_curve(y_te_dl, probs)
        prec, rec, _ = precision_recall_curve(y_te_dl, probs)
        ax_roc.plot(fpr, tpr, label=f"{name} (AUC={rows[-1]['roc_auc']})")
        ax_pr.plot(rec, prec, label=name)

    ax_roc.plot([0, 1], [0, 1], "k--", alpha=0.4)
    ax_roc.set_xlabel("False Positive Rate")
    ax_roc.set_ylabel("True Positive Rate")
    ax_roc.set_title("Test Set ROC Curves")
    ax_roc.legend(fontsize=8)

    ax_pr.set_xlabel("Recall")
    ax_pr.set_ylabel("Precision")
    ax_pr.set_title("Test Set Precision-Recall Curves")
    ax_pr.legend(fontsize=8)

    fig.tight_layout()
    fig.savefig(VIS_DIR / "roc_pr_curves.png", dpi=150)
    plt.close(fig)

    res_df = pd.DataFrame(rows).sort_values("roc_auc", ascending=False)
    res_df.to_csv("AI-ML/models/phase7_final_comparison.csv", index=False)
    Path("AI-ML/models/phase7_final_evaluation_report.md").write_text(
        "# Phase 7: Final Test-Set Evaluation & Model Comparison\n\n"
        + res_df.to_string(index=False)
        + "\n\n**Best Model:** "
        + str(res_df.iloc[0]["model"]),
        encoding="utf-8",
    )
    print(res_df.to_string(index=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
