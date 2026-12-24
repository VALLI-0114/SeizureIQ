from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

ROOT = Path("AI-ML/datasets/processed/pilot")
OUTPUT = Path("AI-ML/visualizations")
OUTPUT.mkdir(parents=True, exist_ok=True)

def plot_window(npz_name, metadata_name, window_index, title, output_name):
    data = np.load(ROOT / npz_name)
    metadata = pd.read_csv(ROOT / metadata_name)

    X = data["X"]
    channels = data["channels"]
    sfreq = float(data["sfreq"])

    row = metadata.iloc[window_index]
    signal = X[window_index] * 1e6  # Volts to microvolts

    times = np.arange(signal.shape[1]) / sfreq

    fig, ax = plt.subplots(figsize=(15, 11))

    spacing = 250

    for i, channel in enumerate(channels):
        offset = (len(channels) - 1 - i) * spacing
        ax.plot(times, signal[i] + offset, linewidth=0.65)
        ax.text(-0.15, offset, channel, ha="right",
                va="center", fontsize=8)

    ax.set_title(
        f"{title}\n"
        f"Window {window_index}: "
        f"{row['start_seconds']:.1f}–{row['end_seconds']:.1f} seconds"
    )

    ax.set_xlabel("Time (seconds)")
    ax.set_ylabel("EEG channels (offset, µV)")
    ax.set_xlim(0, times[-1])
    ax.set_yticks([])
    ax.grid(True, axis="x", alpha=0.3)

    plt.tight_layout()
    output_path = OUTPUT / output_name
    plt.savefig(output_path, dpi=160, bbox_inches="tight")
    plt.close()

    print("Saved:", output_path)
    print("Window label:", int(row["label"]))
    print("Signal range (µV):",
          round(float(signal.min()), 2),
          "to",
          round(float(signal.max()), 2))

# Normal window: chb01_01, window 100
plot_window(
    "chb01_01_windows.npz",
    "chb01_01_metadata.csv",
    100,
    "Normal-labelled EEG window",
    "pilot_normal_window.png"
)

# Seizure-labelled window: chb01_03, window 603
plot_window(
    "chb01_03_windows.npz",
    "chb01_03_metadata.csv",
    603,
    "Seizure-labelled EEG window",
    "pilot_seizure_window.png"
)

print("\nPILOT VISUALIZATION COMPLETED")
