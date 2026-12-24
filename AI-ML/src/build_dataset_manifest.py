from pathlib import Path
import pandas as pd

BASE = Path("AI-ML/datasets/processed")

inventory = pd.read_csv(BASE / "chbmit_recording_inventory.csv")
annotations = pd.read_csv(BASE / "chbmit_annotations.csv")
channels = pd.read_csv(BASE / "standard_channel_audit.csv")
mapping = pd.read_csv(BASE / "t8p8_mapping_audit.csv")

# Aggregate seizure events without duplicating recordings.
annotations["seizure_number"] = pd.to_numeric(
    annotations["seizure_number"], errors="coerce"
).fillna(0)

annotations["is_seizure_recording"] = (
    annotations["is_seizure_recording"].fillna(False).astype(bool)
)

annotation_summary = (
    annotations.groupby(["patient_id", "filename"])
    .agg(
        seizure_event_count=(
            "seizure_number",
            lambda values: int((values > 0).sum())
        ),
        has_seizure=("is_seizure_recording", "max"),
    )
    .reset_index()
)

# Prepare channel audit.
channels = channels.rename(columns={"patient": "patient_id"})

# Prepare T8-P8 mapping audit.
mapping = mapping.rename(columns={
    "patient": "patient_id",
    "file": "filename",
    "status": "t8p8_mapping_status",
})

mapping = mapping[
    ["patient_id", "filename", "summary_positions",
     "edf_positions", "first_standard_position",
     "t8p8_mapping_status"]
]

# Merge into one row per EDF recording.
manifest = inventory.merge(
    annotation_summary,
    on=["patient_id", "filename"],
    how="left",
    validate="one_to_one"
)

manifest = manifest.merge(
    channels,
    on=["patient_id", "filename"],
    how="left",
    validate="one_to_one"
)

manifest = manifest.merge(
    mapping,
    on=["patient_id", "filename"],
    how="left",
    validate="one_to_one"
)

# Missing annotations are not interpreted as seizure-free.
manifest["annotation_available"] = (
    manifest["seizure_event_count"].notna()
)

manifest["seizure_event_count"] = (
    manifest["seizure_event_count"].fillna(0).astype(int)
)

manifest["has_seizure"] = (
    manifest["has_seizure"].fillna(False).astype(bool)
)

manifest["complete_18_channels"] = (
    manifest["complete_18_channels"].fillna(False).astype(bool)
)

# Determine initial standardized pipeline eligibility.
manifest["eligible_for_standard_18ch"] = (
    manifest["in_summary"].fillna(False).astype(bool)
    & manifest["annotation_available"]
    & manifest["complete_18_channels"]
    & (manifest["t8p8_mapping_status"] == "MATCH")
)

def exclusion_reason(row):
    reasons = []

    if not row["in_summary"]:
        reasons.append("not_in_summary_unverified")

    if not row["annotation_available"]:
        reasons.append("annotation_unavailable")

    if not row["complete_18_channels"]:
        reasons.append("incomplete_standard_18_channels")

    if row["t8p8_mapping_status"] != "MATCH":
        reasons.append("t8p8_mapping_not_verified")

    return "eligible" if not reasons else ";".join(reasons)

manifest["eligibility_reason"] = manifest.apply(
    exclusion_reason, axis=1
)

# Use portable relative paths, not a teammate's D: drive path.
manifest["dataset_relative_path"] = (
    "chbmit-1.0.0/"
    + manifest["patient_id"].astype(str)
    + "/"
    + manifest["filename"].astype(str)
)

# Preserve useful fields.
columns = [
    "patient_id",
    "filename",
    "dataset_relative_path",
    "in_summary",
    "annotation_status",
    "annotation_available",
    "seizure_event_count",
    "has_seizure",
    "complete_18_channels",
    "duplicate_channels",
    "channel_positions",
    "summary_positions",
    "edf_positions",
    "first_standard_position",
    "t8p8_mapping_status",
    "eligible_for_standard_18ch",
    "eligibility_reason",
]

manifest = manifest[columns]

output = BASE / "chbmit_dataset_manifest.csv"
manifest.to_csv(output, index=False)

print("\n========== MASTER DATASET MANIFEST ==========")
print("Total recordings:", len(manifest))
print("Eligible standard 18-channel:", manifest[
    "eligible_for_standard_18ch"
].sum())
print("Held separately:", (~manifest[
    "eligible_for_standard_18ch"
]).sum())
print("Seizure recordings:", manifest["has_seizure"].sum())
print("Total seizure events:", manifest["seizure_event_count"].sum())
print("\nEligibility reasons:")
print(manifest["eligibility_reason"].value_counts().to_string())

print("\nSpecial recordings:")
print(manifest[
    manifest["eligibility_reason"] != "eligible"
][[
    "patient_id", "filename",
    "seizure_event_count", "eligibility_reason"
]].to_string(index=False))

print("\nSaved:", output)

# Basic integrity checks.
assert len(manifest) == 686, "Unexpected recording count"
assert manifest["seizure_event_count"].sum() == 198, (
    "Seizure event count does not match the annotation source"
)
assert manifest["eligible_for_standard_18ch"].sum() == 673, (
    "Unexpected standard-channel eligibility count"
)
