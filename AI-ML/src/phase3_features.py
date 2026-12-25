"""Phase 3: Vectorized EEG Feature Extraction (Time, Frequency, Hjorth) + Train-Only Scaling/Selection."""

from __future__ import annotations

from pathlib import Path
import joblib
import numpy as np
import pandas as pd
from scipy.signal import welch
from scipy.stats import kurtosis, skew
from sklearn.feature_selection import SelectKBest, f_classif
from sklearn.preprocessing import StandardScaler

PROCESSED = Path("AI-ML/datasets/processed")
FEAT_DIR = PROCESSED / "features"
SFREQ = 256.0
BANDS = [(0.5, 4.0), (4.0, 8.0), (8.0, 13.0), (13.0, 30.0), (30.0, 40.0)]

FEATURE_NAMES = [
    "mean", "std", "var", "rms", "skewness", "kurtosis",
    "delta_pow", "theta_pow", "alpha_pow", "beta_pow", "gamma_pow",
    "rel_delta", "rel_theta", "rel_alpha", "rel_beta", "rel_gamma",
    "spectral_entropy", "dominant_freq",
    "hjorth_activity", "hjorth_mobility", "hjorth_complexity",
]


def extract_batch_features(X: np.ndarray) -> np.ndarray:
    """Extract 21 features per window (averaged across 18 channels). X shape: (N, 18, 1280)."""
    # Time domain: (N, 18) -> mean over axis=1 -> (N,)
    mean = X.mean(axis=2).mean(axis=1)
    std = X.std(axis=2).mean(axis=1)
    var = X.var(axis=2).mean(axis=1)
    rms = np.sqrt(np.mean(X ** 2, axis=2)).mean(axis=1)
    sk = np.nan_to_num(skew(X, axis=2)).mean(axis=1)
    ku = np.nan_to_num(kurtosis(X, axis=2)).mean(axis=1)

    # Frequency domain (Welch PSD)
    freqs, psd = welch(X, fs=SFREQ, nperseg=256, axis=2)  # (N, 18, F)
    psd_mean = psd.mean(axis=1)  # (N, F)
    total_pow = np.trapezoid(psd_mean, freqs, axis=1) + 1e-12

    band_pows = []
    rel_pows = []
    for f_lo, f_hi in BANDS:
        m = (freqs >= f_lo) & (freqs < f_hi)
        bp = np.trapezoid(psd_mean[:, m], freqs[m], axis=1)
        band_pows.append(bp)
        rel_pows.append(bp / total_pow)

    psd_norm = psd_mean / (psd_mean.sum(axis=1, keepdims=True) + 1e-12)
    spec_ent = -np.sum(psd_norm * np.log2(psd_norm + 1e-12), axis=1)
    dom_freq = freqs[np.argmax(psd_mean, axis=1)]

    # Hjorth parameters
    dx = np.diff(X, axis=2)
    ddx = np.diff(dx, axis=2)
    var_x = X.var(axis=2) + 1e-12
    var_dx = dx.var(axis=2) + 1e-12
    var_ddx = ddx.var(axis=2) + 1e-12

    activity = var_x.mean(axis=1)
    mobility = np.sqrt(var_dx / var_x).mean(axis=1)
    complexity = (np.sqrt(var_ddx / var_dx) / np.sqrt(var_dx / var_x)).mean(axis=1)

    feats = np.column_stack([
        mean, std, var, rms, sk, ku,
        *band_pows, *rel_pows, spec_ent, dom_freq,
        activity, mobility, complexity,
    ])
    return np.nan_to_num(feats, nan=0.0, posinf=0.0, neginf=0.0).astype(np.float32)


def build_split_features(manifest: pd.DataFrame, split: str, max_nsz_per_rec: int = 30) -> tuple[np.ndarray, np.ndarray]:
    rng = np.random.default_rng(42)
    sub = manifest[manifest["split"] == split]
    X_list, y_list = [], []
    for _, row in sub.iterrows():
        with np.load(row["npz_path"]) as d:
            X, y = d["X"], d["y"]
        sz_idx = np.where(y == 1)[0]
        nsz_idx = np.where(y == 0)[0]
        if len(nsz_idx) > max_nsz_per_rec:
            nsz_idx = rng.choice(nsz_idx, size=max_nsz_per_rec, replace=False)
        sel = np.concatenate([sz_idx, nsz_idx])
        if len(sel) == 0:
            continue
        X_list.append(extract_batch_features(X[sel]))
        y_list.append(y[sel])
    return np.vstack(X_list), np.concatenate(y_list)


def main() -> int:
    FEAT_DIR.mkdir(parents=True, exist_ok=True)
    manifest = pd.read_csv(PROCESSED / "final_training_manifest.csv")

    X_train, y_train = build_split_features(manifest, "train")
    X_val, y_val = build_split_features(manifest, "val")
    X_test, y_test = build_split_features(manifest, "test")

    scaler = StandardScaler()
    X_train_s = scaler.fit_transform(X_train)
    X_val_s = scaler.transform(X_val)
    X_test_s = scaler.transform(X_test)

    selector = SelectKBest(score_func=f_classif, k=15)
    X_train_sel = selector.fit_transform(X_train_s, y_train)
    X_val_sel = selector.transform(X_val_s)
    X_test_sel = selector.transform(X_test_s)

    np.savez_compressed(FEAT_DIR / "train_features.npz", X=X_train_sel, y=y_train)
    np.savez_compressed(FEAT_DIR / "val_features.npz", X=X_val_sel, y=y_val)
    np.savez_compressed(FEAT_DIR / "test_features.npz", X=X_test_sel, y=y_test)
    joblib.dump(scaler, FEAT_DIR / "scaler.joblib")
    joblib.dump(selector, FEAT_DIR / "selector.joblib")

    selected_names = [n for n, keep in zip(FEATURE_NAMES, selector.get_support()) if keep]
    print(f"Phase 3 complete: train={X_train_sel.shape}, val={X_val_sel.shape}, test={X_test_sel.shape}")
    print("Selected features:", selected_names)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
