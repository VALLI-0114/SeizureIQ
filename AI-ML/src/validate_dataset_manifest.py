import pandas as pd
from pathlib import Path

base = Path("AI-ML/datasets/processed")

m = pd.read_csv(base / "chbmit_dataset_manifest.csv")
a = pd.read_csv(base / "chbmit_annotations.csv")

print("\n========== MANIFEST VALIDATION ==========")

print("Rows:", len(m))
print("Unique recordings:", m[["patient_id", "filename"]].drop_duplicates().shape[0])
print("Duplicate rows:", m.duplicated(["patient_id", "filename"]).sum())

eligible = m[m["eligible_for_standard_18ch"]]

print("\nEligible recordings:", len(eligible))
print("Eligible with complete channels:",
      eligible["complete_18_channels"].sum())
print("Eligible with verified mapping:",
      (eligible["t8p8_mapping_status"] == "MATCH").sum())
print("Eligible with annotations:",
      eligible["annotation_available"].sum())

held = m[~m["eligible_for_standard_18ch"]]

print("\nHeld recordings:", len(held))
print(held["eligibility_reason"].value_counts().to_string())

print("\n========== CHB12 EVENT PRESERVATION ==========")

special = m[m["filename"].isin([
    "chb12_27.edf", "chb12_28.edf", "chb12_29.edf"
])]

print(special[[
    "filename", "seizure_event_count",
    "eligible_for_standard_18ch", "eligibility_reason"
]].to_string(index=False))

print("\n========== INTEGRITY CHECKS ==========")

assert len(m) == 686
assert m[["patient_id", "filename"]].duplicated().sum() == 0
assert len(eligible) == 673
assert len(held) == 13
assert eligible["t8p8_mapping_status"].eq("MATCH").all()
assert eligible["annotation_available"].all()
assert special["seizure_event_count"].sum() == 13

source_events = (pd.to_numeric(
    a["seizure_number"], errors="coerce"
).fillna(0) > 0).sum()

assert m["seizure_event_count"].sum() == source_events == 198

print("ALL INTEGRITY CHECKS PASSED")
