from pathlib import Path
import pandas as pd
import mne

csv_path = Path(r"D:\SeizureIQ\AI-ML\datasets\processed\chbmit_annotations.csv")
df = pd.read_csv(csv_path)

recordings = df.drop_duplicates("edf_path")

checked = 0
missing = []
invalid_events = []
sampling_rates = {}
channel_counts = {}

for _, row in recordings.iterrows():
    path = Path(row["edf_path"])

    if not path.exists():
        missing.append(str(path))
        continue

    try:
        raw = mne.io.read_raw_edf(
            str(path), preload=False, verbose="ERROR"
        )

        duration = raw.n_times / raw.info["sfreq"]
        sfreq = raw.info["sfreq"]
        channels = len(raw.ch_names)

        sampling_rates[sfreq] = sampling_rates.get(sfreq, 0) + 1
        channel_counts[channels] = channel_counts.get(channels, 0) + 1

        events = df[df["edf_path"] == str(path)]
        events = events[events["seizure_number"] != 0]

        for _, event in events.iterrows():
            start = event["seizure_start_seconds"]
            end = event["seizure_end_seconds"]

            if start < 0 or end <= start or end > duration:
                invalid_events.append(
                    f"{path.name}: start={start}, end={end}, duration={duration:.2f}"
                )

        raw.close()
        checked += 1

    except Exception as e:
        print(f"READ ERROR: {path.name}: {e}")

print("\nVALIDATION RESULTS")
print("Recordings checked:", checked)
print("Missing files:", len(missing))
print("Invalid seizure intervals:", len(invalid_events))
print("Sampling frequencies:", sampling_rates)
print("Channel counts:", channel_counts)

if missing:
    print("\nMissing files:")
    print("\n".join(missing[:10]))

if invalid_events:
    print("\nInvalid events:")
    print("\n".join(invalid_events[:20]))
