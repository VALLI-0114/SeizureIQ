import pandas as pd

base = "AI-ML/datasets/processed/"

inventory = pd.read_csv(base + "chbmit_recording_inventory.csv")
annotations = pd.read_csv(base + "chbmit_annotations.csv")
channels = pd.read_csv(base + "standard_channel_audit.csv")
mapping = pd.read_csv(base + "t8p8_mapping_audit.csv")

print("\n========== INVENTORY ==========")
print("Total EDFs:", len(inventory))
print("In summary:", inventory["in_summary"].sum())
print("Not in summary:", (~inventory["in_summary"]).sum())
print(inventory["annotation_status"].value_counts(dropna=False))

print("\n========== ANNOTATIONS ==========")
print("Annotation rows:", len(annotations))
print("Unique recordings:", annotations["filename"].nunique())
print("Total seizure events:", annotations["seizure_number"].gt(0).sum())
print("Seizure recordings:", annotations.loc[
    annotations["is_seizure_recording"], "filename"
].nunique())

print("\n========== CHANNEL AUDIT ==========")
print("Recordings:", len(channels))
print("Complete 18 channels:", channels["complete_18_channels"].sum())
print("Incomplete:", (~channels["complete_18_channels"]).sum())
print("Duplicate channel counts:")
print(channels["duplicate_channels"].value_counts(dropna=False).head(10))

print("\n========== T8-P8 MAPPING ==========")
print(mapping["status"].value_counts(dropna=False))

print("\n========== CHB12 SPECIAL RECORDINGS ==========")
print(channels[channels["filename"].isin([
    "chb12_27.edf", "chb12_28.edf", "chb12_29.edf"
])].to_string(index=False))

print("\n========== UNLISTED RECORDINGS ==========")
print(inventory[~inventory["in_summary"]].to_string(index=False))
