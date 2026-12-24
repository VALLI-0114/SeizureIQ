from pathlib import Path
from collections import Counter
import re
import mne

root = Path(r"D:\SeizureIQ\AI-ML\datasets\raw\chbmit-1.0.0")

patterns = Counter()
examples = {}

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

        positions = tuple(
            i + 1
            for i, ch in enumerate(raw.ch_names)
            if ch == "T8-P8" or ch.startswith("T8-P8-")
        )

        patterns[positions] += 1
        examples.setdefault(positions, filename)

        raw.close()

print("\nT8-P8 POSITION DISTRIBUTION")
for positions, count in patterns.most_common():
    print(
        f"Positions: {positions or 'MISSING'}"
        f" | Recordings: {count}"
        f" | Example: {examples[positions]}"
    )
