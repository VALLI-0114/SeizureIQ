"""Stage 2, Task 5: Traditional ML training on extracted 15 Siena EEG features.

Models (matching CHB-MIT phase4_ml.py exactly):
    1. Logistic Regression (C in [0.1, 1.0, 10.0], class_weight='balanced')
    2. Random Forest (n_estimators, max_depth in [(100,10), (200,15), (200,None)], class_weight='balanced')
    3. Support Vector Machine (RBF kernel, C in [0.5, 1.0, 5.0], probability=True, class_weight='balanced')

Saves:
    AI-ML/models/siena/ml/LogisticRegression.pkl
    AI-ML/models/siena/ml/RandomForest.pkl
    AI-ML/models/siena/ml/SVM.pkl
    AI-ML/models/siena/ml/siena_ml_comparison.csv
"""

from __future__ import annotations

import json
import pickle
from pathlib import Path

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

REPO_ROOT = Path(__file__).resolve().parents[3]
FEAT_DIR = REPO_ROOT / "AI-ML" / "datasets" / "siena" / "features"
OUT_DIR = REPO_ROOT / "AI-ML" / "models" / "siena" / "ml"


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
    feat_cols = json.loads((FEAT_DIR / "selected_features.json").read_text(encoding="utf-8"))["selected_15"]
    tr_df = pd.read_csv(FEAT_DIR / "siena_train_features.csv")
    va_df = pd.read_csv(FEAT_DIR / "siena_val_features.csv")

    X_tr = tr_df[feat_cols].to_numpy(dtype=np.float32)
    y_tr = tr_df["label"].to_numpy(dtype=int)
    X_va = va_df[feat_cols].to_numpy(dtype=np.float32)
    y_va = va_df["label"].to_numpy(dtype=int)

    candidates = {
        "LogisticRegression": [
            ("C=0.1", LogisticRegression(C=0.1, class_weight="balanced", max_iter=1000, random_state=42)),
            ("C=1.0", LogisticRegression(C=1.0, class_weight="balanced", max_iter=1000, random_state=42)),
            ("C=10.0", LogisticRegression(C=10.0, class_weight="balanced", max_iter=1000, random_state=42)),
        ],
        "RandomForest": [
            ("n=100,d=10", RandomForestClassifier(n_estimators=100, max_depth=10, class_weight="balanced", n_jobs=-1, random_state=42)),
            ("n=200,d=15", RandomForestClassifier(n_estimators=200, max_depth=15, class_weight="balanced", n_jobs=-1, random_state=42)),
            ("n=200,d=None", RandomForestClassifier(n_estimators=200, max_depth=None, class_weight="balanced", n_jobs=-1, random_state=42)),
        ],
        "SVM": [
            ("C=0.5,rbf", SVC(C=0.5, kernel="rbf", probability=True, class_weight="balanced", random_state=42)),
            ("C=1.0,rbf", SVC(C=1.0, kernel="rbf", probability=True, class_weight="balanced", random_state=42)),
            ("C=5.0,rbf", SVC(C=5.0, kernel="rbf", probability=True, class_weight="balanced", random_state=42)),
        ],
    }

    best_rows = []
    tuning_rows = []
    for name, items in candidates.items():
        best_score = -1.0
        best_model = None
        best_cfg = ""
        best_m = None
        for cfg_lbl, model in items:
            model.fit(X_tr, y_tr)
            y_prob = model.predict_proba(X_va)[:, 1]
            y_pred = (y_prob >= 0.5).astype(int)
            m = eval_metrics(y_va, y_pred, y_prob)
            tuning_rows.append({"model": name, "params": cfg_lbl, **m})
            # Select by validation F1 (tie-break ROC-AUC), matching CHB-MIT phase4_ml.py
            score = m["f1"] + 1e-4 * m["roc_auc"]
            if score > best_score:
                best_score = score
                best_model = model
                best_cfg = cfg_lbl
                best_m = m

        with open(OUT_DIR / f"{name}.pkl", "wb") as f:
            pickle.dump(best_model, f)
        best_rows.append({"model": name, "best_params": best_cfg, **best_m})
        print(f"[{name}] best={best_cfg} | Val F1={best_m['f1']} | Recall={best_m['recall']} | Spec={best_m['specificity']} | AUC={best_m['roc_auc']}")

    res_df = pd.DataFrame(best_rows).sort_values("f1", ascending=False)
    res_df.to_csv(OUT_DIR / "siena_ml_comparison.csv", index=False)
    pd.DataFrame(tuning_rows).to_csv(OUT_DIR / "siena_ml_tuning_log.csv", index=False)
    print("Task 5 complete. Best ML model:", res_df.iloc[0]["model"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
