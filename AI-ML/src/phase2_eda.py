"""Phase 2: Exploratory Data Analysis (EDA) on preprocessed CHB-MIT EEG windows."""

from __future__ import annotations

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.signal import welch

PROCESSED = Path("AI-ML/datasets/processed")
VIS_DIR = Path("AI-ML/visualizations/eda")
SFREQ = 256.0

BANDS = {
    "Delta (0.5-4 Hz)": (0.5, 4.0),
    "Theta (4-8 Hz)": (4.0, 8.0),
    "Alpha (8-13 Hz)": (8.0, 13.0),
    "Beta (13-30 Hz)": (13.0, 30.0),
    "Gamma (30-40 Hz)": (30.0, 40.0),
}


def main() -> int:
    VIS_DIR.mkdir(parents=True, exist_ok=True)
    manifest = pd.read_csv(PROCESSED / "final_training_manifest.csv")

    sz_win = int(manifest["seizure_windows"].sum())
    non_sz_win = int(manifest["non_seizure_windows"].sum())
    total_win = sz_win + non_sz_win
    sz_pct = sz_win / total_win * 100.0
    non_sz_pct = non_sz_win / total_win * 100.0

    # Sample up to 200 seizure and 200 non-seizure windows for fast CPU EDA
    sz_samples, non_sz_samples = [], []
    for _, row in manifest[manifest["seizure_windows"] > 0].head(25).iterrows():
        with np.load(row["npz_path"]) as d:
            X, y = d["X"], d["y"]
            idx = np.where(y == 1)[0][:10]
            if len(idx):
                sz_samples.append(X[idx])
    for _, row in manifest[manifest["non_seizure_windows"] > 0].head(25).iterrows():
        with np.load(row["npz_path"]) as d:
            X, y = d["X"], d["y"]
            idx = np.where(y == 0)[0][:10]
            if len(idx):
                non_sz_samples.append(X[idx])

    X_sz = np.concatenate(sz_samples, axis=0)
    X_nsz = np.concatenate(non_sz_samples, axis=0)

    # 1. Class distribution plot
    fig, ax = plt.subplots(figsize=(6, 4))
    ax.bar(["Non-Seizure", "Seizure"], [non_sz_win, sz_win], color=["#4c72b0", "#c44e52"])
    ax.set_yscale("log")
    ax.set_ylabel("Window Count (log scale)")
    ax.set_title(f"Class Distribution (Seizure: {sz_pct:.2f}% | Non-Seizure: {non_sz_pct:.2f}%)")
    fig.tight_layout()
    fig.savefig(VIS_DIR / "class_distribution.png", dpi=150)
    plt.close(fig)

    # 2. Representative Seizure vs Non-Seizure EEG (first 4 channels)
    t = np.arange(1280) / SFREQ
    for name, arr in [("seizure_sample.png", X_sz[0]), ("non_seizure_sample.png", X_nsz[0])]:
        fig, axes = plt.subplots(4, 1, figsize=(10, 6), sharex=True)
        for ch in range(4):
            axes[ch].plot(t, arr[ch] * 1e6, linewidth=0.7)
            axes[ch].set_ylabel(f"Ch {ch+1} (µV)")
        axes[-1].set_xlabel("Time (s)")
        fig.suptitle(name.replace("_", " ").replace(".png", "").title())
        fig.tight_layout()
        fig.savefig(VIS_DIR / name, dpi=150)
        plt.close(fig)

    # 3. PSD & Band Power Comparison
    freqs, psd_sz = welch(X_sz.reshape(-1, 1280), fs=SFREQ, nperseg=256, axis=1)
    _, psd_nsz = welch(X_nsz.reshape(-1, 1280), fs=SFREQ, nperseg=256, axis=1)
    mean_psd_sz = psd_sz.mean(axis=0)
    mean_psd_nsz = psd_nsz.mean(axis=0)

    fig, ax = plt.subplots(figsize=(8, 4))
    mask = freqs <= 45.0
    ax.semilogy(freqs[mask], mean_psd_sz[mask], label="Seizure", color="#c44e52")
    ax.semilogy(freqs[mask], mean_psd_nsz[mask], label="Non-Seizure", color="#4c72b0")
    ax.set_xlabel("Frequency (Hz)")
    ax.set_ylabel("PSD (V²/Hz)")
    ax.set_title("Mean Power Spectral Density (Seizure vs Non-Seizure)")
    ax.legend()
    fig.tight_layout()
    fig.savefig(VIS_DIR / "psd_comparison.png", dpi=150)
    plt.close(fig)

    band_rows = []
    for bname, (f_lo, f_hi) in BANDS.items():
        bmask = (freqs >= f_lo) & (freqs < f_hi)
        p_sz = float(np.trapezoid(mean_psd_sz[bmask], freqs[bmask]))
        p_nsz = float(np.trapezoid(mean_psd_nsz[bmask], freqs[bmask]))
        band_rows.append({"band": bname, "seizure_power": p_sz, "non_seizure_power": p_nsz})
    band_df = pd.DataFrame(band_rows)

    # Patient-wise window counts
    pat_df = (
        manifest.groupby("patient_id", as_index=False)[["seizure_windows", "non_seizure_windows"]]
        .sum()
        .sort_values("patient_id")
    )

    report = [
        "# Phase 2: Exploratory Data Analysis (EDA) Report\n",
        "## 1. Class Distribution",
        f"- **Total 5s windows:** {total_win}",
        f"- **Seizure windows:** {sz_win} ({sz_pct:.3f}%)",
        f"- **Non-seizure windows:** {non_sz_win} ({non_sz_pct:.3f}%)\n",
        "## 2. Amplitude Statistics (Sampled Windows, in µV)",
        f"- **Seizure:** mean={X_sz.mean()*1e6:.3f}, median={np.median(X_sz)*1e6:.3f}, std={X_sz.std()*1e6:.2f}, var={(X_sz*1e6).var():.2f}",
        f"- **Non-Seizure:** mean={X_nsz.mean()*1e6:.3f}, median={np.median(X_nsz)*1e6:.3f}, std={X_nsz.std()*1e6:.2f}, var={(X_nsz*1e6).var():.2f}\n",
        "## 3. Frequency-Band Power (Welch PSD)",
        band_df.to_string(index=False),
        "\n## 4. Patient-Wise Window Distribution",
        pat_df.to_string(index=False),
        "\n## 5. Visualizations Saved",
        "- `AI-ML/visualizations/eda/class_distribution.png`",
        "- `AI-ML/visualizations/eda/seizure_sample.png`",
        "- `AI-ML/visualizations/eda/non_seizure_sample.png`",
        "- `AI-ML/visualizations/eda/psd_comparison.png`",
    ]
    (PROCESSED / "phase2_eda_report.md").write_text("\n".join(report), encoding="utf-8")
    print("Phase 2 EDA complete.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
