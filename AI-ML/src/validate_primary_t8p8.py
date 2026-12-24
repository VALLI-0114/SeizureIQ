from pathlib import Path
import re
import mne

root = Path(r"D:\SeizureIQ\AI-ML\datasets\raw\chbmit-1.0.0")

total = 0
found = 0
single = 0
multiple = 0
missing = []

for summary in root.glob("**/*-summary.txt"):
    content = summary.read_text(encoding="latin-1")
    files = re.findall(r"File Name:\s*(\S+\.edf)", content)

    for filename in files:
        path = summary.parent / filename

        if not path.exists():
            continue

        raw = mne.io.read_raw_edf(
            str(path), preload=False, verbose="ERROR"
        )

        matches = [
            (i + 1, ch)
            for i, ch in enumerate(raw.ch_names)
            if ch == "T8-P8" or ch.startswith("T8-P8-")
        ]

        total += 1

        if matches:
            found += 1
            if len(matches) == 1:
                single += 1
            else:
                multiple += 1
        else:
            missing.append(filename)

        raw.close()

print("\nPRIMARY T8-P8 CHANNEL AUDIT")
print("Recordings inspected:", total)
print("Recordings containing T8-P8:", found)
print("Single occurrence:", single)
print("Multiple occurrences:", multiple)
print("Missing:", len(missing))
print("Missing examples:", missing[:15])
