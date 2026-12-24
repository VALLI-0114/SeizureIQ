import re
import csv
from pathlib import Path

DATASET = Path(r"D:\SeizureIQ\AI-ML\datasets\raw\chbmit-1.0.0")
OUTPUT = Path(r"D:\SeizureIQ\AI-ML\datasets\processed")

OUTPUT.mkdir(parents=True, exist_ok=True)

records = []
summary_files = sorted(DATASET.glob("**/*-summary.txt"))

for summary in summary_files:
    patient_id = summary.parent.name
    content = summary.read_text(encoding="latin-1")
    blocks = re.split(r"(?=File Name:)", content)

    for block in blocks:
        file_match = re.search(r"File Name:\s*(\S+\.edf)", block)
        if not file_match:
            continue

        filename = file_match.group(1)

        count_match = re.search(
            r"Number of Seizures in File:\s*(\d+)", block
        )

        if not count_match:
            raise ValueError(f"Missing seizure count: {filename}")

        seizure_count = int(count_match.group(1))

        # Supports both "Seizure Start Time" and
        # "Seizure 1 Start Time" annotation formats.
        starts = [
            int(x) for x in re.findall(
                r"Seizure(?:\s+\d+)?\s+Start Time:\s*(\d+)", block
            )
        ]

        ends = [
            int(x) for x in re.findall(
                r"Seizure(?:\s+\d+)?\s+End Time:\s*(\d+)", block
            )
        ]

        if len(starts) != len(ends):
            raise ValueError(f"Start/end mismatch: {filename}")

        if len(starts) != seizure_count:
            raise ValueError(
                f"Seizure count mismatch: {filename} "
                f"Expected {seizure_count}, found {len(starts)}"
            )

        edf_path = summary.parent / filename

        if not edf_path.exists():
            raise FileNotFoundError(f"EDF file missing: {edf_path}")

        for index, (start, end) in enumerate(zip(starts, ends), 1):
            if start >= end:
                raise ValueError(f"Invalid seizure interval: {filename}")

            records.append({
                "patient_id": patient_id,
                "filename": filename,
                "edf_path": str(edf_path),
                "seizure_count": seizure_count,
                "seizure_number": index,
                "seizure_start_seconds": start,
                "seizure_end_seconds": end,
                "seizure_duration_seconds": end - start,
                "is_seizure_recording": True
            })

        if seizure_count == 0:
            records.append({
                "patient_id": patient_id,
                "filename": filename,
                "edf_path": str(edf_path),
                "seizure_count": 0,
                "seizure_number": 0,
                "seizure_start_seconds": "",
                "seizure_end_seconds": "",
                "seizure_duration_seconds": "",
                "is_seizure_recording": False
            })

if not records:
    raise ValueError("No annotation records were extracted.")

output_file = OUTPUT / "chbmit_annotations.csv"

fieldnames = [
    "patient_id",
    "filename",
    "edf_path",
    "seizure_count",
    "seizure_number",
    "seizure_start_seconds",
    "seizure_end_seconds",
    "seizure_duration_seconds",
    "is_seizure_recording"
]

with output_file.open("w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=fieldnames)
    writer.writeheader()
    writer.writerows(records)

print("Annotation extraction completed successfully.")
print("Summary files:", len(summary_files))
print("Annotation rows:", len(records))
print("Seizure events:", sum(r["seizure_number"] != 0 for r in records))
print("Unique EDF recordings:", len(set(r["filename"] for r in records)))
print("Patients:", len(set(r["patient_id"] for r in records)))
print("Output:", output_file)
