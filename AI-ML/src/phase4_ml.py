"""Phase 4 & 6 (ML): Train and tune Logistic Regression, Random Forest, and SVM on extracted EEG features."""

from __future__ import annotations

from pathlib import Path
import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.svm import SVC

FEAT_DIR = Path("AI-ML/datasets/processed/features")
OUT_DIR = Path("AI-ML/models/ml")


def eval_metrics(y_true: np.ndarray, y_pred: np.ndarray, y_prob: np.ndarray) -> dict:
    tn, fp, fn, tp = confusion_matrix(y_true, y_pred, labels=[0, 1]).ravel()
    spec = tn / (tn + fp) if (tn + fp) > 0 else 0.0
    return {
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
        "precision": round(float(precision_score(y_true, y_pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y_true, y_pred, zero_division=0)), 4),
        "specificity": round(float(spec), 4),
        "f1": round(float(f1_score(y_true, y_pred, zero_division=0)), 4),
        "roc_auc": round(float(roc_auc_score(y_true, y_prob)), 4),
        "tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp),
    }


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    tr = np.load(FEAT_DIR / "train_features.npz")
    va = np.load(FEAT_DIR / "val_features.npz")
    X_tr, y_tr = tr["X"], tr["y"]
    X_va, y_va = va["X"], va["y"]

    candidates = {
        "LogisticRegression": [
            LogisticRegression(C=c, class_weight="balanced", max_iter=1000, random_state=42)
            for c in [0.1, 1.0, 10.0]
        ],
        "RandomForest": [
            RandomForestClassifier(
                n_estimators=n, max_depth=d, class_weight="balanced", n_jobs=-1, random_state=42
            )
            for n, d in [(100, 10), (200, 15), (200, None)]
        ],
        "SVM": [
            SVC(C=c, kernel="rbf", probability=True, class_weight="balanced", random_state=42)
            for c in [0.5, 1.0, 5.0]
        ],
    }

    best_rows = []
    for name, models in candidates.items():
        best_f1 = -1.0
        best_model = None
        best_m = None
        for m in models:
            m.fit(X_tr, y_tr)
            y_prob = m.predict_proba(X_va)[:, 1]
            y_pred = (y_prob >= 0.5).astype(int)
            metrics = eval_metrics(y_va, y_pred, y_prob)
            if metrics["f1"] > best_f1:
                best_f1 = metrics["f1"]
                best_model = m
                best_m = metrics

        joblib.dump(best_model, OUT_DIR / f"{name}.joblib")
        best_rows.append({"model": name, **best_m})
        print(f"[{name}] Val F1={best_m['f1']} | Recall={best_m['recall']} | Spec={best_m['specificity']} | AUC={best_m['roc_auc']}")

    res_df = pd.DataFrame(best_rows).sort_values("f1", ascending=False)
    res_df.to_csv(OUT_DIR / "phase4_ml_results.csv", index=False)
    (OUT_DIR / "phase4_ml_report.md").write_text(
        "# Phase 4: Traditional ML Validation Results\n\n" + res_df.to_string(index=False),
        encoding="utf-8",
    )
    print("Phase 4 complete. Best ML model:", res_df.iloc[0]["model"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
