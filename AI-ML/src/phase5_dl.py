"""Phase 5 & 6 (DL): CPU-friendly 1D CNN, CNN-LSTM, and Lightweight CNN with early stopping."""

from __future__ import annotations

import time
from pathlib import Path

import numpy as np
import pandas as pd
import torch
import torch.nn as nn
from sklearn.metrics import accuracy_score, f1_score, precision_score, recall_score, roc_auc_score
from torch.utils.data import DataLoader, TensorDataset

PROCESSED = Path("AI-ML/datasets/processed")
DL_DIR = Path("AI-ML/models/dl")
DEVICE = torch.device("cpu")


class CNN1D(nn.Module):
    def __init__(self, dropout: float = 0.3) -> None:
        super().__init__()
        self.net = nn.Sequential(
            nn.Conv1d(18, 32, kernel_size=7, padding=3),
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
    def __init__(self, dropout: float = 0.3) -> None:
        super().__init__()
        self.cnn = nn.Sequential(
            nn.Conv1d(18, 32, kernel_size=7, padding=3),
            nn.ReLU(),
            nn.MaxPool1d(4),
            nn.Conv1d(32, 64, kernel_size=5, padding=2),
            nn.ReLU(),
            nn.MaxPool1d(4),
        )
        self.lstm = nn.LSTM(64, 32, batch_first=True)
        self.head = nn.Sequential(nn.Dropout(dropout), nn.Linear(32, 1))

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        z = self.cnn(x).transpose(1, 2)  # (B, T', 64)
        _, (h, _) = self.lstm(z)
        return self.head(h[-1]).squeeze(-1)


class LightCNN1D(nn.Module):
    def __init__(self, dropout: float = 0.2) -> None:
        super().__init__()
        self.net = nn.Sequential(
            nn.Conv1d(18, 16, kernel_size=5, padding=2),
            nn.ReLU(),
            nn.MaxPool1d(4),
            nn.AdaptiveAvgPool1d(1),
            nn.Flatten(),
            nn.Dropout(dropout),
            nn.Linear(16, 1),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.net(x).squeeze(-1)


def load_or_build_cache(manifest: pd.DataFrame, split: str, max_nsz: int) -> tuple[np.ndarray, np.ndarray]:
    cache_path = PROCESSED / f"dl_cache_{split}.npz"
    if cache_path.exists():
        d = np.load(cache_path)
        return d["X"], d["y"]

    rng = np.random.default_rng(42)
    X_list, y_list = [], []
    for _, row in manifest[manifest["split"] == split].iterrows():
        with np.load(row["npz_path"]) as d:
            X, y = d["X"], d["y"]
        sz = np.where(y == 1)[0]
        nsz = np.where(y == 0)[0]
        if len(nsz) > max_nsz:
            nsz = rng.choice(nsz, size=max_nsz, replace=False)
        sel = np.concatenate([sz, nsz])
        if len(sel) == 0:
            continue
        Xs = X[sel]
        # Per-window channel standardization
        mean = Xs.mean(axis=2, keepdims=True)
        std = Xs.std(axis=2, keepdims=True) + 1e-6
        X_list.append(((Xs - mean) / std).astype(np.float32))
        y_list.append(y[sel].astype(np.float32))

    X_all = np.concatenate(X_list, axis=0)
    y_all = np.concatenate(y_list, axis=0)
    np.savez_compressed(cache_path, X=X_all, y=y_all)
    return X_all, y_all


def train_and_eval(
    name: str,
    model: nn.Module,
    train_loader: DataLoader,
    X_val_t: torch.Tensor,
    y_val: np.ndarray,
    pos_weight: float,
    lr: float = 1e-3,
    epochs: int = 8,
) -> dict:
    model.to(DEVICE)
    criterion = nn.BCEWithLogitsLoss(pos_weight=torch.tensor([pos_weight], device=DEVICE))
    optimizer = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=1e-4)

    best_auc = -1.0
    best_metrics = {}
    t0 = time.perf_counter()

    for epoch in range(1, epochs + 1):
        model.train()
        for xb, yb in train_loader:
            optimizer.zero_grad()
            logits = model(xb)
            loss = criterion(logits, yb)
            loss.backward()
            optimizer.step()

        model.eval()
        with torch.no_grad():
            val_probs = torch.sigmoid(model(X_val_t)).numpy()
        val_preds = (val_probs >= 0.5).astype(int)
        auc = float(roc_auc_score(y_val, val_probs))
        f1 = float(f1_score(y_val, val_preds, zero_division=0))
        if auc > best_auc:
            best_auc = auc
            torch.save(model.state_dict(), DL_DIR / f"{name}.pt")
            best_metrics = {
                "model": name,
                "val_auc": round(auc, 4),
                "val_f1": round(f1, 4),
                "val_precision": round(float(precision_score(y_val, val_preds, zero_division=0)), 4),
                "val_recall": round(float(recall_score(y_val, val_preds, zero_division=0)), 4),
                "val_acc": round(float(accuracy_score(y_val, val_preds)), 4),
            }

    best_metrics["train_time_sec"] = round(time.perf_counter() - t0, 2)
    print(f"[{name}] Val AUC={best_metrics['val_auc']} | F1={best_metrics['val_f1']} | Time={best_metrics['train_time_sec']}s")
    return best_metrics


def main() -> int:
    DL_DIR.mkdir(parents=True, exist_ok=True)
    manifest = pd.read_csv(PROCESSED / "final_training_manifest.csv")

    X_tr, y_tr = load_or_build_cache(manifest, "train", max_nsz=12)
    X_va, y_va = load_or_build_cache(manifest, "val", max_nsz=12)

    pos_weight = float((y_tr == 0).sum() / max(1, (y_tr == 1).sum()))
    train_loader = DataLoader(
        TensorDataset(torch.from_numpy(X_tr), torch.from_numpy(y_tr)),
        batch_size=64,
        shuffle=True,
    )
    X_val_t = torch.from_numpy(X_va)

    results = [
        train_and_eval("CNN1D", CNN1D(dropout=0.3), train_loader, X_val_t, y_va, pos_weight, lr=1e-3, epochs=8),
        train_and_eval("CNNLSTM", CNNLSTM(dropout=0.3), train_loader, X_val_t, y_va, pos_weight, lr=1e-3, epochs=8),
        train_and_eval("LightCNN1D", LightCNN1D(dropout=0.2), train_loader, X_val_t, y_va, pos_weight, lr=1e-3, epochs=8),
    ]

    res_df = pd.DataFrame(results).sort_values("val_auc", ascending=False)
    res_df.to_csv(DL_DIR / "phase5_dl_results.csv", index=False)
    print("Phase 5 & 6 (DL) complete.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
