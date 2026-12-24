from pathlib import Path
import pandas as pd

root = Path(r"D:\SeizureIQ\AI-ML\datasets\raw\chbmit-1.0.0")
output = Path(r"D:\SeizureIQ\AI-ML\datasets\processed")

annotations = pd.read_csv(output / "chbmit_annotations.csv")

rows = []

for edf in sorted(root.rglob("*.edf")):
    rows.append({
        "patient_id": edf.parent.name,
        "filename": edf.name,
        "edf_path": str(edf),
        "in_summary": edf.name in set(
            annotations.loc[
                annotations["patient_id"] == edf.parent.name,
                "filename"
            ]
        ),
        "annotation_status": (
            "verified_from_summary"
            if edf.name in set(
                annotations.loc[
                    annotations["patient_id"] == edf.parent.name,
                    "filename"
                ]
            )
            else "unverified"
        )
    })

inventory = pd.DataFrame(rows)
inventory.to_csv(output / "chbmit_recording_inventory.csv", index=False)

print("Total EDF recordings:", len(inventory))
print("Verified from summary:", (inventory["annotation_status"] == "verified_from_summary").sum())
print("Unverified:", (inventory["annotation_status"] == "unverified").sum())
print("Inventory saved:", output / "chbmit_recording_inventory.csv")
