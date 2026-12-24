from pathlib import Path
from collections import Counter
import mne

root = Path(r"D:\SeizureIQ\AI-ML\datasets\raw\chbmit-1.0.0")

standard_channels = [
    "FP1-F7", "F7-T7", "T7-P7", "P7-O1",
    "FP1-F3", "F3-C3", "C3-P3", "P3-O1",
    "FP2-F4", "F4-C4", "C4-P4", "P4-O2",
    "FP2-F8", "F8-T8", "T8-P8", "P8-O2",
    "FZ-CZ", "CZ-PZ"
]

counts = Counter()
missing_all = []
total = 0

for summary in root.glob("**/*-summary.txt"):
    import re
    content = summary.read_text(encoding="latin-1")
    files = re.findall(r"File Name:\s*(\S+\.edf)", content)

    for filename in files:
        path = summary.parent / filename

        if not path.exists():
            continue

        raw = mne.io.read_raw_edf(
            str(path), preload=False, verbose="ERROR"
        )

        available = set(raw.ch_names)
        matched = [ch for ch in standard_channels if ch in available]

        for ch in matched:
            counts[ch] += 1

        if not matched:
            missing_all.append(filename)

        total += 1
        raw.close()

print("\nSTANDARD CHANNEL AVAILABILITY")
print("Recordings inspected:", total)

for ch in standard_channels:
    print(f"{ch:12}: {counts[ch]}/{total}")

print("\nRecordings with zero exact standard channels:", len(missing_all))
print("Examples:", missing_all[:20])
