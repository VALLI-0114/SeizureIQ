"""Stage 2, Task 6: Deep learning training on multichannel Siena EEG windows (N, 19, 1280).

Architectures mirror CHB-MIT phase5_dl.py exactly (generalized cleanly to in_channels=19):
    1. CNN1D
    2. CNNLSTM
    3. LightCNN1D

Saves:
    AI-ML/models/siena/dl/Siena_CNN1D.pt
    AI-ML/models/siena/dl/Siena_CNNLSTM.pt
    AI-ML/models/siena/dl/Siena_LightCNN1D.pt
    AI-ML/models/siena/dl/siena_dl_training_history.csv
    AI-ML/models/siena/dl/siena_dl_results.csv
    AI-ML/visualizations/siena/eval/siena_dl_training_curves.png
"""

from __future__ import annotations

import random
import time
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import torch
import torch.nn as nn
from sklearn.metrics import accuracy_score, f1_score, precision_score, recall_score, roc_auc_score
from torch.utils.data import DataLoader, TensorDataset

REPO_ROOT = Path(__file__).resolve().parents[3]
FEAT_DIR = REPO_ROOT / "AI-ML" / "datasets" / "siena" / "features"
DL_DIR = REPO_ROOT / "AI-ML" / "models" / "siena" / "dl"
VIS_DIR = REPO_ROOT / "AI-ML" / "visualizations" / "siena" / "eval"

DEVICE = torch.device("cpu")
SEED = 42
IN_CHANNELS = 19


def set_seed(seed: int = SEED) -> None:
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)


class CNN1D(nn.Module):
    def __init__(self, in_channels: int = IN_CHANNELS, dropout: float = 0.3) -> None:
        super().__init__()
        self.net = nn.Sequential(
            nn.Conv1d(in_channels, 32, kernel_size=7, padding=3),
            nn.BatchNorm1d(32),
            nn.ReLU(),
            nn.MaxPool1d(4),
            nn.Conv1d(32, 64, kernel_size=5, padding=2),
            nn.BatchNorm1d(64),
            nn.ReLU(),
            nn.AdaptiveAvgPool1d(1),
            nn.Flatten(),
            nn.Dropout(dropout),
            nn.Linear(64, 1),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.net(x).squeeze(-1)


class CNNLSTM(nn.Module):
    def __init__(self, in_channels: int = IN_CHANNELS, dropout: float = 0.3) -> None:
        super().__init__()
        self.cnn = nn.Sequential(
            nn.Conv1d(in_channels, 32, kernel_size=7, padding=3),
            nn.ReLU(),
            nn.MaxPool1d(4),
            nn.Conv1d(32, 64, kernel_size=5, padding=2),
            nn.ReLU(),
            nn.MaxPool1d(4),
        )
        self.lstm = nn.LSTM(64, 32, batch_first=True)
        self.head = nn.Sequential(nn.Dropout(dropout), nn.Linear(32, 1))

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        z = self.cnn(x).transpose(1, 2)
        _, (h, _) = self.lstm(z)
        return self.head(h[-1]).squeeze(-1)


class LightCNN1D(nn.Module):
    def __init__(self, in_channels: int = IN_CHANNELS, dropout: float = 0.2) -> None:
        super().__init__()
        self.net = nn.Sequential(
            nn.Conv1d(in_channels, 16, kernel_size=5, padding=2),
            nn.ReLU(),
            nn.MaxPool1d(4),
            nn.AdaptiveAvgPool1d(1),
            nn.Flatten(),
            nn.Dropout(dropout),
            nn.Linear(16, 1),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.net(x).squeeze(-1)


def train_model(
    name: str,
    model: nn.Module,
    X_tr_t: torch.Tensor,
    y_tr_t: torch.Tensor,
    X_va_t: torch.Tensor,
    y_va: np.ndarray,
    pos_weight: float,
    lr: float = 1e-3,
    epochs: int = 12,
    batch_size: int = 64,
) -> tuple[dict, list[dict]]:
    set_seed(SEED)
    loader = DataLoader(TensorDataset(X_tr_t, y_tr_t), batch_size=batch_size, shuffle=True)
    model.to(DEVICE)
    criterion = nn.BCEWithLogitsLoss(pos_weight=torch.tensor([pos_weight], device=DEVICE))
    optimizer = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=1e-4)

    best_auc = -1.0
    best_metrics = {}
    history = []
    t0 = time.perf_counter()

    for epoch in range(1, epochs + 1):
        model.train()
        running_loss = 0.0
        n_batches = 0
        for xb, yb in loader:
            optimizer.zero_grad()
            logits = model(xb)
            loss = criterion(logits, yb)
            loss.backward()
            optimizer.step()
            running_loss += float(loss.item())
            n_batches += 1
        train_loss = running_loss / max(1, n_batches)

        model.eval()
        with torch.no_grad():
            val_logits = model(X_va_t)
            val_loss = float(criterion(val_logits, torch.from_numpy(y_va.astype(np.float32))).item())
            val_probs = torch.sigmoid(val_logits).numpy()

        val_preds = (val_probs >= 0.5).astype(int)
        auc = float(roc_auc_score(y_va, val_probs))
        f1 = float(f1_score(y_va, val_preds, zero_division=0))
        prec = float(precision_score(y_va, val_preds, zero_division=0))
        rec = float(recall_score(y_va, val_preds, zero_division=0))
        acc = float(accuracy_score(y_va, val_preds))

        history.append({
            "model": name,
            "epoch": epoch,
            "train_loss": round(train_loss, 4),
            "val_loss": round(val_loss, 4),
            "val_auc": round(auc, 4),
            "val_f1": round(f1, 4),
            "val_precision": round(prec, 4),
            "val_recall": round(rec, 4),
            "val_acc": round(acc, 4),
        })

        if auc > best_auc:
            best_auc = auc
            torch.save(model.state_dict(), DL_DIR / f"Siena_{name}.pt")
            best_metrics = {
                "model": name,
                "best_epoch": epoch,
                "val_auc": round(auc, 4),
                "val_f1": round(f1, 4),
                "val_precision": round(prec, 4),
                "val_recall": round(rec, 4),
                "val_acc": round(acc, 4),
            }

    best_metrics["train_time_sec"] = round(time.perf_counter() - t0, 2)
    print(f"[Siena_{name}] Best ep={best_metrics['best_epoch']} | Val AUC={best_metrics['val_auc']} | F1={best_metrics['val_f1']} | Recall={best_metrics['val_recall']} | {best_metrics['train_time_sec']}s")
    return best_metrics, history


def main() -> int:
    DL_DIR.mkdir(parents=True, exist_ok=True)
    VIS_DIR.mkdir(parents=True, exist_ok=True)
    set_seed(SEED)

    tr = np.load(FEAT_DIR / "dl_cache_train.npz")
    va = np.load(FEAT_DIR / "dl_cache_val.npz")
    X_tr, y_tr = tr["X"], tr["y"]
    X_va, y_va = va["X"], va["y"].astype(int)

    pos_weight = float((y_tr == 0).sum() / max(1, (y_tr == 1).sum()))
    print(f"Training DL models on train={X_tr.shape} (pos_weight={pos_weight:.2f}), val={X_va.shape}")

    X_tr_t = torch.from_numpy(X_tr)
    y_tr_t = torch.from_numpy(y_tr)
    X_va_t = torch.from_numpy(X_va)

    results = []
    all_hist = []
    for name, ctor in [
        ("CNN1D", lambda: CNN1D(IN_CHANNELS, dropout=0.3)),
        ("CNNLSTM", lambda: CNNLSTM(IN_CHANNELS, dropout=0.3)),
        ("LightCNN1D", lambda: LightCNN1D(IN_CHANNELS, dropout=0.2)),
    ]:
        set_seed(SEED)
        bm, hist = train_model(name, ctor(), X_tr_t, y_tr_t, X_va_t, y_va, pos_weight, lr=1e-3, epochs=12, batch_size=64)
        results.append(bm)
        all_hist.extend(hist)

    hist_df = pd.DataFrame(all_hist)
    hist_df.to_csv(DL_DIR / "siena_dl_training_history.csv", index=False)
    res_df = pd.DataFrame(results).sort_values("val_auc", ascending=False)
    res_df.to_csv(DL_DIR / "siena_dl_results.csv", index=False)

    # Training & validation curves plot
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.5))
    for name in ("CNN1D", "CNNLSTM", "LightCNN1D"):
        sub = hist_df[hist_df["model"] == name]
        axes[0].plot(sub["epoch"], sub["train_loss"], label=f"{name} train")
        axes[0].plot(sub["epoch"], sub["val_loss"], linestyle="--", label=f"{name} val")
        axes[1].plot(sub["epoch"], sub["val_auc"], marker="o", markersize=3, label=f"{name} AUC")
    axes[0].set_title("DL Training & Validation Loss")
    axes[0].set_xlabel("Epoch")
    axes[0].set_ylabel("Weighted BCE Loss")
    axes[0].legend(fontsize=7)
    axes[0].grid(alpha=0.25)
    axes[1].set_title("DL Validation ROC-AUC")
    axes[1].set_xlabel("Epoch")
    axes[1].set_ylabel("ROC-AUC")
    axes[1].legend(fontsize=8)
    axes[1].grid(alpha=0.25)
    fig.tight_layout()
    fig.savefig(VIS_DIR / "siena_dl_training_curves.png", dpi=140)
    plt.close(fig)

    print("Task 6 complete. Best DL model:", res_df.iloc[0]["model"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
