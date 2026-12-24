import pandas as pd
import mne
from pathlib import Path

ROOT = Path("AI-ML/datasets")
RAW = ROOT / "raw" / "chbmit-1.0.0"
PROCESSED = ROOT / "processed"

manifest = pd.read_csv(PROCESSED / "chbmit_dataset_manifest.csv")

eligible = manifest[
    (manifest["eligible_for_standard_18ch"] == True) &
    (manifest["annotation_available"] == True)
].copy()

# Find patients who have both verified recording types.
pairs = []

for patient, group in eligible.groupby("patient_id"):
    seizure = group[group["has_seizure"] == True]
    non_seizure = group[group["has_seizure"] == False]

    if not seizure.empty and not non_seizure.empty:
        pairs.append({
            "patient_id": patient,
            "seizure_file": sorted(seizure["filename"])[0],
            "non_seizure_file": sorted(non_seizure["filename"])[0]
        })

if not pairs:
    raise RuntimeError("No patient with both recording types was found.")

# Deterministic selection.
pairs.sort(key=lambda x: x["patient_id"])
selected = pairs[0]

print("\n========== PILOT RECORDING SELECTION ==========")
print("Patient:", selected["patient_id"])
print("Seizure recording:", selected["seizure_file"])
print("Non-seizure recording:", selected["non_seizure_file"])

selected_rows = eligible[
    (eligible["patient_id"] == selected["patient_id"]) &
    (eligible["filename"].isin([
        selected["seizure_file"],
        selected["non_seizure_file"]
    ]))
]

for _, row in selected_rows.iterrows():
    edf_path = ROOT / "raw" / row["dataset_relative_path"]

    print("\n==============================================")
    print("File:", row["filename"])
    print("Label:", "SEIZURE" if row["has_seizure"] else "NON-SEIZURE")
    print("Annotated seizure events:", int(row["seizure_event_count"]))
    print("EDF exists:", edf_path.exists())

    if not edf_path.exists():
        raise FileNotFoundError(edf_path)

    raw = mne.io.read_raw_edf(
        str(edf_path),
        preload=False,
        verbose="ERROR"
    )

    print("Sampling frequency:", raw.info["sfreq"], "Hz")
    print("Duration:", round(raw.n_times / raw.info["sfreq"], 2), "seconds")
    print("Total EDF channels:", len(raw.ch_names))

    # The audit stores channel positions as 1-based EDF positions.
    mapping = {}

    for item in str(row["channel_positions"]).split(";"):
        if ":" in item:
            name, position = item.rsplit(":", 1)
            mapping[name] = int(position) - 1

    print("\nStandard 18-channel extraction mapping:")

    for name, position in mapping.items():
        if 0 <= position < len(raw.ch_names):
            print(f"{name:12} -> EDF position {position + 1:02} "
                  f"-> {raw.ch_names[position]}")
        else:
            raise ValueError(f"Invalid EDF position for {name}: {position}")

    raw.close()

print("\nPILOT SELECTION AND EDF HEADER INSPECTION COMPLETE")
