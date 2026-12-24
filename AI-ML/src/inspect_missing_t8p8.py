from pathlib import Path
import mne

root = Path(r"D:\SeizureIQ\AI-ML\datasets\raw\chbmit-1.0.0")
files = [
    root / "chb12" / "chb12_27.edf",
    root / "chb12" / "chb12_28.edf",
    root / "chb12" / "chb12_29.edf",
]

for path in files:
    print("\n==========", path.name, "==========")

    raw = mne.io.read_raw_edf(
        str(path), preload=False, verbose="ERROR"
    )

    for i, name in enumerate(raw.ch_names, start=1):
        print(f"Position {i:02d}: {name}")

    raw.close()
