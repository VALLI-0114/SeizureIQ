from pathlib import Path
from collections import Counter, defaultdict
import mne

root = Path(r"D:\SeizureIQ\AI-ML\datasets\raw\chbmit-1.0.0")

layouts = defaultdict(list)

for edf in sorted(root.glob("**/*.edf")):
    try:
        raw = mne.io.read_raw_edf(
            str(edf), preload=False, verbose="ERROR"
        )
        channels = tuple(raw.ch_names)
        layouts[channels].append(edf.name)
        raw.close()
    except Exception as e:
        print("ERROR:", edf, e)

print("UNIQUE CHANNEL CONFIGURATIONS:", len(layouts))

for i, (channels, files) in enumerate(
    sorted(layouts.items(), key=lambda x: len(x[1]), reverse=True), 1
):
    print(f"\nConfiguration {i}")
    print("Number of recordings:", len(files))
    print("Number of channels:", len(channels))
    print("Channels:", list(channels))
    print("Example files:", files[:3])

