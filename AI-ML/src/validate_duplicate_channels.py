from pathlib import Path
import mne
import numpy as np

root = Path(r"D:\SeizureIQ\AI-ML\datasets\raw\chbmit-1.0.0")

checked = 0
identical = 0
different = 0

for summary in root.glob("**/*-summary.txt"):
    import re
    content = summary.read_text(encoding="latin-1")
    files = re.findall(r"File Name:\s*(\S+\.edf)", content)

    for filename in files:
        path = summary.parent / filename
        if not path.exists():
            continue

        raw = mne.io.read_raw_edf(str(path), preload=False, verbose="ERROR")
        matches = [ch for ch in raw.ch_names if ch.startswith("T8-P8")]
        raw.close()

        if len(matches) < 2:
            continue

        raw = mne.io.read_raw_edf(str(path), preload=True, verbose="ERROR")
        a = raw.get_data(picks=[matches[0]])[0]
        b = raw.get_data(picks=[matches[1]])[0]

        checked += 1

        if np.array_equal(a, b):
            identical += 1
        else:
            different += 1
            print("DIFFERENT:", filename, matches)

        raw.close()

print("\nDUPLICATE CHANNEL AUDIT")
print("Duplicate pairs checked:", checked)
print("Identical pairs:", identical)
print("Different pairs:", different)
