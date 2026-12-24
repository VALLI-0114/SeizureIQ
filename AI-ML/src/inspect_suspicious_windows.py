from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

ROOT = Path("AI-ML/datasets/processed/pilot")
OUT = Path("AI-ML/visualizations")
OUT.mkdir(parents=True, exist_ok=True)

cases = [
    ("chb01_01", 484, 0),
    ("chb01_01", 397, 0),
    ("chb01_03", 604, 1),
]

for recording, index, expected_label in cases:
    data = np.load(ROOT / f"{recording}_windows.npz")
    metadata = pd.read_csv(ROOT / f"{recording}_metadata.csv")

    signal = data["X"][index] * 1e6
    channels = data["channels"]
    sfreq = float(data["sfreq"])
    row = metadata.iloc[index]

    assert int(row["label"]) == expected_label

    times = np.arange(signal.shape[1]) / sfreq

    fig, ax = plt.subplots(figsize=(15, 10))
    spacing = 300

    for ch, name in enumerate(channels):
        offset = (len(channels) - 1 - ch) * spacing
        ax.plot(times, signal[ch] + offset, linewidth=0.7)
        ax.text(-0.1, offset, name, ha="right",
                va="center", fontsize=8)

    ax.set_title(
        f"{recording} | Window {index} | "
        f"Label {expected_label} | "
        f"{row['start_seconds']}-{row['end_seconds']} seconds"
    )
    ax.set_xlabel("Time (seconds)")
    ax.set_ylabel("EEG channels (offset, µV)")
    ax.set_xlim(0, 5)
    ax.set_yticks([])
    ax.grid(axis="x", alpha=0.3)

    filename = f"{recording}_window_{index}.png"
    plt.tight_layout()
    plt.savefig(OUT / filename, dpi=160, bbox_inches="tight")
    plt.close()

    print("Saved:", OUT / filename)
    print("Maximum amplitude:", round(float(np.max(np.abs(signal))), 2), "µV")

print("\nSUSPICIOUS WINDOW VISUALIZATION COMPLETED")
