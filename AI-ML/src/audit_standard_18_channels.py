from pathlib import Path
from collections import Counter
import re
import csv
import mne

root = Path(r"D:\SeizureIQ\AI-ML\datasets\raw\chbmit-1.0.0")
output = Path(r"D:\SeizureIQ\AI-ML\datasets\processed\standard_channel_audit.csv")

standard_channels = [
    "FP1-F7", "F7-T7", "T7-P7", "P7-O1",
    "FP1-F3", "F3-C3", "C3-P3", "P3-O1",
    "FP2-F4", "F4-C4", "C4-P4", "P4-O2",
    "FP2-F8", "F8-T8", "T8-P8", "P8-O2",
    "FZ-CZ", "CZ-PZ"
]

rows = []
missing_counts = Counter()
complete = 0
incomplete = 0
duplicates = 0
inspected = 0

for summary in sorted(root.glob("**/*-summary.txt")):
    content = summary.read_text(encoding="latin-1")
    files = re.findall(r"File Name:\s*(\S+\.edf)", content)

    for filename in files:
        path = summary.parent / filename

        if not path.exists():
            continue

        raw = mne.io.read_raw_edf(
            str(path), preload=False, verbose="ERROR"
        )

        names = raw.ch_names

        selected = {}
        missing = []
        duplicate_channels = []

        for channel in standard_channels:
            matches = [
                (i + 1, name)
                for i, name in enumerate(names)
                if name == channel or
                re.fullmatch(re.escape(channel) + r"-\d+", name)
            ]

            if not matches:
                missing.append(channel)
                missing_counts[channel] += 1
            else:
                selected[channel] = matches[0][0]

                if len(matches) > 1:
                    duplicate_channels.append(channel)

        inspected += 1

        if not missing:
            complete += 1
        else:
            incomplete += 1

        if duplicate_channels:
            duplicates += 1

        rows.append({
            "patient": summary.parent.name,
            "filename": filename,
            "complete_18_channels": not missing,
            "missing_channels": ";".join(missing),
            "duplicate_channels": ";".join(duplicate_channels),
            "channel_positions": ";".join(
                f"{channel}:{position}"
                for channel, position in selected.items()
            )
        })

        raw.close()

output.parent.mkdir(parents=True, exist_ok=True)

with output.open("w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=rows[0].keys())
    writer.writeheader()
    writer.writerows(rows)

print("\n========== 18-CHANNEL AUDIT ==========")
print("Recordings inspected:", inspected)
print("Complete 18-channel recordings:", complete)
print("Incomplete recordings:", incomplete)
print("Recordings with duplicate channels:", duplicates)

print("\nMissing channel frequency:")
for channel, count in missing_counts.most_common():
    print(f"{channel}: {count}")

print("\nAudit CSV:", output)
