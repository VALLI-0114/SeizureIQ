from pathlib import Path
import mne

root = Path(r"D:\SeizureIQ\AI-ML\datasets\raw\chbmit-1.0.0")

samples = [
    ("chb01", "chb01_01.edf"),
    ("chb12", "chb12_32.edf"),
    ("chb15", "chb15_02.edf"),
]

for patient, filename in samples:
    path = root / patient / filename

    print("\n==========", filename, "==========")

    raw = mne.io.read_raw_edf(
        str(path), preload=False, verbose="ERROR"
    )

    for i, name in enumerate(raw.ch_names):
        if name.startswith("T8-P8"):
            print("Position:", i + 1)
            print("Channel:", name)
            print("Sampling frequency:", raw.info["sfreq"])
            print("Calibration:", raw._orig_units.get(name, "Unavailable"))

    raw.close()
