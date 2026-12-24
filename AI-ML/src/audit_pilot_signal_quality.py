from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path("AI-ML/datasets/processed/pilot")
OUTPUT = Path("AI-ML/datasets/processed")

files = [
    ("chb01_01_windows.npz", "chb01_01_metadata.csv"),
    ("chb01_03_windows.npz", "chb01_03_metadata.csv"),
]

results = []

for npz_file, csv_file in files:
    data = np.load(ROOT / npz_file)
    metadata = pd.read_csv(ROOT / csv_file)

    X = data["X"] * 1e6  # Convert volts to microvolts
    channels = data["channels"]

    print(f"\nAnalyzing: {npz_file}")

    for i in range(len(X)):
        for ch in range(X.shape[1]):
            signal = X[i, ch]

            std = float(np.std(signal))
            rms = float(np.sqrt(np.mean(signal ** 2)))
            max_abs = float(np.max(np.abs(signal)))
            peak_to_peak = float(np.ptp(signal))
            percentage_above_300 = float(
                np.mean(np.abs(signal) > 300) * 100
            )

            results.append({
                "patient_id": metadata.iloc[i]["patient_id"],
                "filename": metadata.iloc[i]["filename"],
                "window_index": int(metadata.iloc[i]["window_index"]),
                "label": int(metadata.iloc[i]["label"]),
                "channel": str(channels[ch]),
                "std_uv": std,
                "rms_uv": rms,
                "max_abs_uv": max_abs,
                "peak_to_peak_uv": peak_to_peak,
                "percentage_above_300_uv": percentage_above_300,
                "flatline_flag": std < 1.0,
                "high_amplitude_flag": max_abs > 300,
            })

df = pd.DataFrame(results)

output = OUTPUT / "pilot_signal_quality_audit.csv"
df.to_csv(output, index=False)

print("\n========== SIGNAL QUALITY SUMMARY ==========")
print("Channel-window records:", len(df))
print("Flatline flags:", int(df["flatline_flag"].sum()))
print("High-amplitude flags:", int(df["high_amplitude_flag"].sum()))

print("\nMetrics by label:")
print(
    df.groupby("label")[
        ["std_uv", "rms_uv", "max_abs_uv", "peak_to_peak_uv"]
    ].median().round(2)
)

print("\nHighest amplitude channel-windows:")
print(
    df.nlargest(10, "max_abs_uv")[
        ["filename", "window_index", "label", "channel", "max_abs_uv"]
    ].to_string(index=False)
)

print("\nSaved:", output)
print("\nSIGNAL QUALITY AUDIT COMPLETED")
