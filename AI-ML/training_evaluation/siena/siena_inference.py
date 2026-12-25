"""Stage 2, Task 9: Reusable config-driven inference module for Siena Scalp EEG.

Supports both the selected best Siena model (DL `.pt` or ML `.pkl`) seamlessly from
AI-ML/models/siena/siena_model_config.json. Validates shape, channel count, sampling
frequency, and finiteness; applies exact training-time normalization.
"""

from __future__ import annotations

import importlib.util
import json
import pickle
from pathlib import Path
from typing import Callable

import joblib
import numpy as np
import torch

REPO_ROOT = Path(__file__).resolve().parents[3]
SIENA_STAGE2_DIR = Path(__file__).resolve().parent
if str(SIENA_STAGE2_DIR) not in __import__("sys").path:
    __import__("sys").path.insert(0, str(SIENA_STAGE2_DIR))
from siena_dl_training import CNN1D, CNNLSTM, LightCNN1D


def _load_extract_batch_features() -> Callable[[np.ndarray], np.ndarray]:
    """Load extract_batch_features from AI-ML/src/phase3_features.py cleanly."""
    mod_path = REPO_ROOT / "AI-ML" / "src" / "phase3_features.py"
    spec = importlib.util.spec_from_file_location("phase3_features", mod_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Could not load {mod_path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.extract_batch_features


extract_batch_features = _load_extract_batch_features()

DEFAULT_CONFIG = REPO_ROOT / "AI-ML" / "models" / "siena" / "siena_model_config.json"


class SienaSeizurePredictor:
    def __init__(self, config_path: Path = DEFAULT_CONFIG) -> None:
        if not config_path.is_file():
            raise FileNotFoundError(f"Missing config: {config_path}")
        self.config = json.loads(config_path.read_text(encoding="utf-8"))
        self.channels = int(self.config["channels"])
        self.sfreq_hz = float(self.config["sfreq_hz"])
        self.samples_per_window = int(self.config["samples_per_window"])
        self.threshold = float(self.config["threshold"])
        self.smoothing_windows = int(self.config.get("smoothing_windows", 3))
        self.model_type = str(self.config["model_type"])
        self.model_name = str(self.config["model_name"])
        self.channel_names = list(self.config.get("channel_names", []))

        ckpt = REPO_ROOT / self.config["checkpoint_path"]
        if not ckpt.is_file():
            raise FileNotFoundError(f"Missing checkpoint: {ckpt}")

        if self.model_type == "dl":
            ctor = {"CNN1D": CNN1D, "CNNLSTM": CNNLSTM, "LightCNN1D": LightCNN1D}[self.model_name]
            self.model = ctor(in_channels=self.channels)
            self.model.load_state_dict(torch.load(ckpt, map_location="cpu"))
            self.model.eval()
            self.scaler = None
            self.selector = None
        else:
            with open(ckpt, "rb") as f:
                self.model = pickle.load(f)
            feat_dir = REPO_ROOT / "AI-ML" / "datasets" / "siena" / "features"
            self.scaler = joblib.load(feat_dir / "scaler.joblib")
            self.selector = joblib.load(feat_dir / "selector.joblib")

    def _validate(self, arr: np.ndarray, expected_ndim: int, sfreq_hz: float | None = None) -> None:
        if arr.ndim != expected_ndim:
            raise ValueError(f"Expected {expected_ndim}D input, got {arr.ndim}D ({arr.shape})")
        ch, ns = arr.shape[-2], arr.shape[-1]
        if ch != self.channels or ns != self.samples_per_window:
            raise ValueError(f"Expected (*, {self.channels}, {self.samples_per_window}), got {arr.shape}")
        if sfreq_hz is not None and abs(float(sfreq_hz) - self.sfreq_hz) > 1e-3:
            raise ValueError(f"Expected sfreq={self.sfreq_hz} Hz, got {sfreq_hz} Hz")
        if not np.isfinite(arr).all():
            raise ValueError("Input contains NaN or Inf values.")

    @staticmethod
    def _zscore(windows: np.ndarray) -> np.ndarray:
        mean = windows.mean(axis=2, keepdims=True)
        std = windows.std(axis=2, keepdims=True) + 1e-6
        return ((windows - mean) / std).astype(np.float32)

    def predict_batch(self, windows: np.ndarray, sfreq_hz: float | None = None) -> np.ndarray:
        self._validate(windows, expected_ndim=3, sfreq_hz=sfreq_hz)
        if self.model_type == "dl":
            x = torch.from_numpy(self._zscore(windows))
            with torch.no_grad():
                return torch.sigmoid(self.model(x)).numpy()
        xf = self.selector.transform(self.scaler.transform(extract_batch_features(windows)))
        return self.model.predict_proba(xf)[:, 1]

    def predict_window(self, window: np.ndarray, sfreq_hz: float | None = None) -> dict:
        self._validate(window, expected_ndim=2, sfreq_hz=sfreq_hz)
        prob = float(self.predict_batch(window[np.newaxis, ...], sfreq_hz=sfreq_hz)[0])
        return {
            "model": self.model_name,
            "seizure_probability": round(prob, 4),
            "is_seizure": prob >= self.threshold,
            "prediction": "SEIZURE" if prob >= self.threshold else "NON_SEIZURE",
        }


def run_real_smoke_test() -> None:
    pred = SienaSeizurePredictor()
    # Test on real verified seizure & non-seizure windows from held-out test recording PN06-1.npz
    with np.load(REPO_ROOT / "AI-ML/datasets/siena/processed/PN06/PN06-1.npz", allow_pickle=True) as d:
        X = d["X"]
        y = d["y"]
    sz_idx = int(np.where(y == 1)[0][len(np.where(y == 1)[0]) // 2])
    nsz_idx = int(np.where(y == 0)[0][100])
    print(f"Loaded model: {pred.model_name} ({pred.model_type}) | {pred.channels} ch @ {pred.sfreq_hz} Hz")
    print("Real SEIZURE window test   :", pred.predict_window(X[sz_idx], sfreq_hz=256.0))
    print("Real NON-SEIZURE window test:", pred.predict_window(X[nsz_idx], sfreq_hz=256.0))


if __name__ == "__main__":
    run_real_smoke_test()
