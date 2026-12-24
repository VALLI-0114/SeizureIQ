from pathlib import Path
import mne

folder = Path(r"D:\SeizureIQ\AI-ML\datasets\raw\chbmit-1.0.0\chb24")

unlisted = [
    "chb24_02.edf", "chb24_05.edf", "chb24_08.edf",
    "chb24_10.edf", "chb24_12.edf", "chb24_16.edf",
    "chb24_18.edf", "chb24_19.edf", "chb24_20.edf",
    "chb24_22.edf"
]

for name in unlisted:
    path = folder / name
    try:
        raw = mne.io.read_raw_edf(
            str(path), preload=False, verbose="ERROR"
        )
        duration = raw.n_times / raw.info["sfreq"]
        annotation = path.with_name(path.name + ".seizures")

        print(
            f"{name} | "
            f"Size: {path.stat().st_size / (1024**2):.2f} MB | "
            f"Sampling: {raw.info['sfreq']} Hz | "
            f"Channels: {len(raw.ch_names)} | "
            f"Duration: {duration / 3600:.2f} hours | "
            f".seizures file: {annotation.exists()}"
        )
        raw.close()

    except Exception as e:
        print(f"{name} | ERROR: {e}")
