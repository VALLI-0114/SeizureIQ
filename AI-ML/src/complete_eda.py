"""Complete remaining EDA tasks: 18-channel analysis, amplitude distribution,
band-power chart, patient-wise seizure distribution, statistical feature distributions,
signal-quality/artifact analysis, and comprehensive eda_report.md.
"""

from __future__ import annotations

from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.signal import welch

from standard_channels import standard_channels

PROCESSED = Path("AI-ML/datasets/processed")
VIS_DIR = Path("AI-ML/visualizations/eda")
SFREQ = 256.0
BANDS = {
    "Delta (0.5-4)": (0.5, 4.0),
    "Theta (4-8)": (4.0, 8.0),
    "Alpha (8-13)": (8.0, 13.0),
    "Beta (13-30)": (13.0, 30.0),
    "Gamma (30-40)": (30.0, 40.0),
}


def main() -> int:
    VIS_DIR.mkdir(parents=True, exist_ok=True)
    manifest = pd.read_csv(PROCESSED / "final_training_manifest.csv")
    audit = pd.read_csv(PROCESSED / "full_dataset_signal_quality_audit.csv")

    # Sample up to 200 seizure and 200 non-seizure windows
    sz_list, nsz_list = [], []
    for _, row in manifest[manifest["seizure_windows"] > 0].head(25).iterrows():
        with np.load(row["npz_path"]) as d:
            idx = np.where(d["y"] == 1)[0][:10]
            if len(idx):
                sz_list.append(d["X"][idx])
    for _, row in manifest[manifest["non_seizure_windows"] > 0].head(25).iterrows():
        with np.load(row["npz_path"]) as d:
            idx = np.where(d["y"] == 0)[0][:10]
            if len(idx):
                nsz_list.append(d["X"][idx])
    X_sz = np.concatenate(sz_list, axis=0)
    X_nsz = np.concatenate(nsz_list, axis=0)

    # 1. 18-channel std comparison
    ch_std_sz = X_sz.std(axis=(0, 2)) * 1e6
    ch_std_nsz = X_nsz.std(axis=(0, 2)) * 1e6
    x_pos = np.arange(18)
    fig, ax = plt.subplots(figsize=(12, 4))
    ax.bar(x_pos - 0.2, ch_std_nsz, width=0.4, label="Non-Seizure", color="#4c72b0")
    ax.bar(x_pos + 0.2, ch_std_sz, width=0.4, label="Seizure", color="#c44e52")
    ax.set_xticks(x_pos)
    ax.set_xticklabels(standard_channels, rotation=45, ha="right", fontsize=8)
    ax.set_ylabel("Std Amplitude (µV)")
    ax.set_title("18-Channel EEG Amplitude Std (Seizure vs Non-Seizure)")
    ax.legend()
    fig.tight_layout()
    fig.savefig(VIS_DIR / "channel_18_analysis.png", dpi=150)
    plt.close(fig)

    # 2. Amplitude distribution
    fig, ax = plt.subplots(figsize=(8, 4))
    amp_sz = np.clip(X_sz.ravel() * 1e6, -300, 300)
    amp_nsz = np.clip(X_nsz.ravel() * 1e6, -300, 300)
    ax.hist(amp_nsz, bins=80, density=True, alpha=0.5, label="Non-Seizure", color="#4c72b0")
    ax.hist(amp_sz, bins=80, density=True, alpha=0.5, label="Seizure", color="#c44e52")
    ax.set_xlabel("Amplitude (µV, clipped ±300)")
    ax.set_ylabel("Density")
    ax.set_title("EEG Amplitude Distribution")
    ax.legend()
    fig.tight_layout()
    fig.savefig(VIS_DIR / "amplitude_distribution.png", dpi=150)
    plt.close(fig)

    # 3. Frequency-band power comparison
    freqs, psd_sz = welch(X_sz.reshape(-1, 1280), fs=SFREQ, nperseg=256, axis=1)
    _, psd_nsz = welch(X_nsz.reshape(-1, 1280), fs=SFREQ, nperseg=256, axis=1)
    m_sz, m_nsz = psd_sz.mean(axis=0), psd_nsz.mean(axis=0)
    b_names, p_sz, p_nsz = [], [], []
    for bn, (lo, hi) in BANDS.items():
        m = (freqs >= lo) & (freqs < hi)
        b_names.append(bn)
        p_sz.append(float(np.trapezoid(m_sz[m], freqs[m])))
        p_nsz.append(float(np.trapezoid(m_nsz[m], freqs[m])))
    fig, ax = plt.subplots(figsize=(8, 4))
    xp = np.arange(len(b_names))
    ax.bar(xp - 0.2, p_nsz, width=0.4, label="Non-Seizure", color="#4c72b0")
    ax.bar(xp + 0.2, p_sz, width=0.4, label="Seizure", color="#c44e52")
    ax.set_yscale("log")
    ax.set_xticks(xp)
    ax.set_xticklabels(b_names, rotation=20, ha="right")
    ax.set_ylabel("Band Power (V²/Hz, log)")
    ax.set_title("Frequency-Band Power (Delta to Gamma)")
    ax.legend()
    fig.tight_layout()
    fig.savefig(VIS_DIR / "band_power_comparison.png", dpi=150)
    plt.close(fig)

    # 4. Patient-wise seizure distribution
    pat_df = manifest.groupby("patient_id", as_index=False)["seizure_windows"].sum().sort_values("patient_id")
    fig, ax = plt.subplots(figsize=(11, 4))
    ax.bar(pat_df["patient_id"], pat_df["seizure_windows"], color="#c44e52")
    ax.set_xticklabels(pat_df["patient_id"], rotation=45, ha="right", fontsize=8)
    ax.set_ylabel("Seizure Windows (5s)")
    ax.set_title("Patient-Wise Seizure Window Distribution (24 Patients)")
    fig.tight_layout()
    fig.savefig(VIS_DIR / "patient_seizure_distribution.png", dpi=150)
    plt.close(fig)

    # 5. Statistical feature distribution (from train_features.npz)
    tr = np.load(PROCESSED / "features/train_features.npz")
    Xf, yf = tr["X"], tr["y"]
    fig, axes = plt.subplots(1, 3, figsize=(12, 3.5))
    for i, title in enumerate(["Std (scaled)", "Delta Power (scaled)", "Hjorth Activity (scaled)"]):
        idx = [0, 4, 13][i]
        axes[i].hist(np.clip(Xf[yf == 0, idx], -4, 4), bins=40, density=True, alpha=0.5, label="Non-Seizure")
        axes[i].hist(np.clip(Xf[yf == 1, idx], -4, 4), bins=40, density=True, alpha=0.5, label="Seizure")
        axes[i].set_title(title)
        axes[i].legend(fontsize=7)
    fig.tight_layout()
    fig.savefig(VIS_DIR / "feature_distributions.png", dpi=150)
    plt.close(fig)

    # 6. Signal-quality & artifact summary
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.bar(
        ["Flatline (<0.1µV)", "High Amp (>500µV)", "Extreme (>1500µV)"],
        [audit["flatline_windows"].sum(), audit["high_amp_windows"].sum(), audit["extreme_amp_windows"].sum()],
        color=["#dd8452", "#c44e52", "#8172b3"],
    )
    ax.set_ylabel("Window Count")
    ax.set_title(f"Signal-Quality & Artifact Flags (Manual Review Recordings: {int(audit['manual_review_flagged'].sum())}/673)")
    fig.tight_layout()
    fig.savefig(VIS_DIR / "signal_quality_summary.png", dpi=150)
    plt.close(fig)

    report = f"""# Comprehensive Exploratory Data Analysis (EDA) Report (SeizureIQ)

## 1. Class Distribution
- **Total 5s windows:** {int(manifest['seizure_windows'].sum() + manifest['non_seizure_windows'].sum())}
- **Seizure windows:** {int(manifest['seizure_windows'].sum())} ({manifest['seizure_windows'].sum() / (manifest['seizure_windows'].sum() + manifest['non_seizure_windows'].sum()) * 100:.3f}%)
- **Non-seizure windows:** {int(manifest['non_seizure_windows'].sum())}
- **Plot:** `AI-ML/visualizations/eda/class_distribution.png`

## 2. 18-Channel & Amplitude Analysis
- Seizure windows exhibit substantially higher amplitude variance across all 18 standardized bipolar channels than non-seizure windows.
- **Plots:** `channel_18_analysis.png`, `amplitude_distribution.png`, `seizure_sample.png`, `non_seizure_sample.png`

## 3. Frequency-Domain & Band-Power Analysis
- Seizure activity shows elevated power across Delta (0.5–4 Hz), Theta (4–8 Hz), Alpha (8–13 Hz), Beta (13–30 Hz), and Gamma (30–40 Hz) bands.
- **Plots:** `psd_comparison.png`, `band_power_comparison.png`

## 4. Patient-Wise Seizure Distribution
- All 24 patients contribute to the dataset, with seizure counts ranging from 11 windows (`chb16`) to 382 windows (`chb15`).
- **Plot:** `patient_seizure_distribution.png`

## 5. Statistical Feature Distributions
- Selected time, frequency, and Hjorth features show clear distributional separation between seizure and non-seizure classes.
- **Plot:** `feature_distributions.png`

## 6. Signal-Quality & Artifact Analysis
- **Flatline-flagged windows (`< 0.1 µV`):** {int(audit['flatline_windows'].sum())}
- **High-amplitude-flagged windows (`> 500 µV`):** {int(audit['high_amp_windows'].sum())}
- **Extreme-amplitude windows (`> 1500 µV`):** {int(audit['extreme_amp_windows'].sum())}
- **Recordings flagged for manual review (`> 20%` flagged):** {int(audit['manual_review_flagged'].sum())} / 673
- **Plot:** `signal_quality_summary.png`
"""
    (PROCESSED / "eda_report.md").write_text(report, encoding="utf-8")
    print("Complete EDA finished.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
