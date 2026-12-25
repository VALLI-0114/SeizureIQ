"""Phase 8: Configuration-driven EEG Seizure Inference Pipeline."""

from __future__ import annotations

import json
from pathlib import Path
import numpy as np
import torch

from phase5_dl import CNNLSTM

CONFIG_PATH = Path("AI-ML/models/model_config.json")
REQUIRED_KEYS = {
    "model_name",
    "checkpoint_path",
    "channels",
    "sfreq_hz",
    "window_sec",
    "samples_per_window",
    "threshold",
    "smoothing_windows",
}


class SeizurePredictor:
    """Loads CNN-LSTM checkpoint and settings from model_config.json."""

    def __init__(self, config_path: Path = CONFIG_PATH) -> None:
        if not config_path.exists():
            raise FileNotFoundError(f"Model config not found: {config_path}")

        self.config = json.loads(config_path.read_text(encoding="utf-8"))
        missing = REQUIRED_KEYS - set(self.config.keys())
        if missing:
            raise ValueError(f"Missing required config keys: {sorted(missing)}")

        self.channels = int(self.config["channels"])
        self.samples_per_window = int(self.config["samples_per_window"])
        self.threshold = float(self.config["threshold"])
        self.smoothing_windows = int(self.config["smoothing_windows"])

        if self.channels <= 0 or self.samples_per_window <= 0:
            raise ValueError("channels and samples_per_window must be positive.")
        if not (0.0 <= self.threshold <= 1.0):
            raise ValueError("threshold must be between 0.0 and 1.0.")

        ckpt_path = Path(self.config["checkpoint_path"])
        if not ckpt_path.exists():
            raise FileNotFoundError(f"Checkpoint not found: {ckpt_path}")

        self.model = CNNLSTM()
        self.model.load_state_dict(torch.load(ckpt_path, map_location="cpu"))
        self.model.eval()

    @staticmethod
    def _standardize(windows: np.ndarray) -> np.ndarray:
        mean = windows.mean(axis=2, keepdims=True)
        std = windows.std(axis=2, keepdims=True) + 1e-6
        return ((windows - mean) / std).astype(np.float32)

    def predict_window(self, window: np.ndarray) -> dict:
        """Predict seizure probability for a single (channels, samples_per_window) EEG window."""
        if window.shape != (self.channels, self.samples_per_window):
            raise ValueError(
                f"Expected shape ({self.channels}, {self.samples_per_window}), got {window.shape}"
            )
        if not np.isfinite(window).all():
            raise ValueError("Input contains NaN or Inf values.")

        x = self._standardize(window[np.newaxis, ...])
        with torch.no_grad():
            prob = float(torch.sigmoid(self.model(torch.from_numpy(x))).item())
        return {
            "seizure_probability": round(prob, 4),
            "is_seizure": prob >= self.threshold,
        }

    def predict_recording(self, windows: np.ndarray, smooth_k: int | None = None) -> dict:
        """Predict probabilities across (N, channels, samples_per_window) windows."""
        k = self.smoothing_windows if smooth_k is None else smooth_k
        x = self._standardize(windows)
        with torch.no_grad():
            probs = torch.sigmoid(self.model(torch.from_numpy(x))).numpy()
        raw_preds = (probs >= self.threshold).astype(int)
        if len(probs) >= k and k > 1:
            kernel = np.ones(k) / k
            smoothed = np.convolve(probs, kernel, mode="same")
            smooth_preds = (smoothed >= self.threshold).astype(int)
        else:
            smooth_preds = raw_preds
        return {
            "probabilities": probs.tolist(),
            "raw_predictions": raw_preds.tolist(),
            "smoothed_predictions": smooth_preds.tolist(),
        }


if __name__ == "__main__":
    predictor = SeizurePredictor()
    dummy = np.random.randn(predictor.channels, predictor.samples_per_window).astype(np.float32)
    print("Config loaded:", predictor.config["model_name"], "| Smoke test:", predictor.predict_window(dummy))
