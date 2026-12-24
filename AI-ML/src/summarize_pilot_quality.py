import pandas as pd
from pathlib import Path

path = Path("AI-ML/datasets/processed/pilot_signal_quality_audit.csv")
df = pd.read_csv(path)

print("\n========== HIGH-AMPLITUDE SUMMARY ==========")

print("\nBy recording and label:")
print(
    df.groupby(["filename", "label"]).agg(
        channel_windows=("channel", "count"),
        high_amplitude_flags=("high_amplitude_flag", "sum"),
        flatline_flags=("flatline_flag", "sum"),
        median_max_abs_uv=("max_abs_uv", "median"),
        maximum_abs_uv=("max_abs_uv", "max")
    ).round(2).to_string()
)

window_summary = (
    df.groupby(["filename", "window_index", "label"])
    .agg(
        flagged_channels=("high_amplitude_flag", "sum"),
        maximum_amplitude_uv=("max_abs_uv", "max"),
        median_rms_uv=("rms_uv", "median")
    )
    .reset_index()
)

print("\nTop 15 windows with most flagged channels:")
print(
    window_summary.sort_values(
        ["flagged_channels", "maximum_amplitude_uv"],
        ascending=False
    ).head(15).to_string(index=False)
)

print("\nWindows with at least 3 flagged channels:")
print(
    window_summary[
        window_summary["flagged_channels"] >= 3
    ].to_string(index=False)
)

print("\nAMPLITUDE DISTRIBUTION ANALYSIS COMPLETED")
