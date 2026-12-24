import pandas as pd
import numpy as np
import mne
from pathlib import Path

ROOT = Path("AI-ML/datasets")
RAW = ROOT / "raw" / "chbmit-1.0.0"
PROCESSED = ROOT / "processed"

manifest = pd.read_csv(PROCESSED / "chbmit_dataset_manifest.csv")
annotations = pd.read_csv(PROCESSED / "chbmit_annotations.csv")

files = ["chb01_01.edf", "chb01_03.edf"]

for filename in files:
    row = manifest[manifest["filename"] == filename].iloc[0]
    edf_path = ROOT / "raw" / row["dataset_relative_path"]

    print("\n" + "=" * 65)
    print("FILE:", filename)

    events = annotations[
        (annotations["patient_id"] == "chb01") &
        (annotations["filename"] == filename) &
        (pd.to_numeric(annotations["seizure_number"], errors="coerce").fillna(0) > 0)
    ]

    if events.empty:
        print("Seizure annotation: NONE")
    else:
        print("Seizure annotations:")
        print(events[[
            "seizure_number",
            "seizure_start_seconds",
            "seizure_end_seconds",
            "seizure_duration_seconds"
        ]].to_string(index=False))

    mapping = {}
    for item in str(row["channel_positions"]).split(";"):
        if ":" in item:
            name, position = item.rsplit(":", 1)
            mapping[name] = int(position) - 1

    channel_names = list(mapping.keys())
    channel_positions = list(mapping.values())

    raw = mne.io.read_raw_edf(
        str(edf_path),
        preload=False,
        verbose="ERROR"
    )

    # Inspect a 5-second baseline sample.
    sfreq = int(raw.info["sfreq"])
    data = raw.get_data(
        picks=channel_positions,
        start=0,
        stop=5 * sfreq
    )

    print("\nBaseline sample:")
    print("Shape:", data.shape)
    print("Expected:", (18, 5 * sfreq))
    print("All finite:", np.isfinite(data).all())

    print("\nChannel signal statistics (Volts):")
    for name, signal in zip(channel_names, data):
        print(
            f"{name:10} "
            f"min={signal.min():.3e} "
            f"max={signal.max():.3e} "
            f"std={signal.std():.3e}"
        )

    # Inspect a short sample at the seizure onset.
    if not events.empty:
        onset = float(events.iloc[0]["seizure_start_seconds"])
        start = max(0, int((onset - 2) * sfreq))
        stop = int((onset + 3) * sfreq)

        event_data = raw.get_data(
            picks=channel_positions,
            start=start,
            stop=stop
        )

        print("\nSeizure-onset sample:")
        print("Annotation onset:", onset, "seconds")
        print("Sample shape:", event_data.shape)
        print("All finite:", np.isfinite(event_data).all())

    raw.close()

print("\nPILOT ANNOTATION AND SIGNAL INSPECTION COMPLETE")
