from pathlib import Path
import mne

root = Path(r"D:\SeizureIQ\AI-ML\datasets\raw\chbmit-1.0.0")

samples = [
    "chb01/chb01_01.edf",
    "chb11/chb11_02.edf",
    "chb13/chb13_05.edf",
    "chb12/chb12_28.edf",
    "chb12/chb12_27.edf",
    "chb15/chb15_02.edf",
]

for relative in samples:
    path = root / relative
    raw = mne.io.read_raw_edf(
        str(path), preload=False, verbose="ERROR"
    )

    print(f"\n{'='*60}")
    print("FILE:", relative)

    for name, channel_type in zip(
        raw.ch_names, raw.get_channel_types()
    ):
        print(f"{name:15} | {channel_type}")

    raw.close()
