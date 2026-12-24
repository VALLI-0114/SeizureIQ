import pandas as pd
import numpy as np
import mne

from pathlib import Path
from scipy.signal import butter, sosfiltfilt

ROOT = Path("AI-ML/datasets")
RAW_DIR = ROOT / "raw" / "chbmit-1.0.0"
PROCESSED_DIR = ROOT / "processed"
OUTPUT_DIR = PROCESSED_DIR / "pilot"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

SFREQ_EXPECTED = 256
WINDOW_SECONDS = 5
WINDOW_SAMPLES = SFREQ_EXPECTED * WINDOW_SECONDS

LOW_CUT = 0.5
HIGH_CUT = 40.0

STANDARD_CHANNELS = [
    "FP1-F7", "F7-T7", "T7-P7", "P7-O1",
    "FP1-F3", "F3-C3", "C3-P3", "P3-O1",
    "FP2-F4", "F4-C4", "C4-P4", "P4-O2",
    "FP2-F8", "F8-T8", "T8-P8", "P8-O2",
    "FZ-CZ", "CZ-PZ"
]

manifest = pd.read_csv(
    PROCESSED_DIR / "chbmit_dataset_manifest.csv"
)

annotations = pd.read_csv(
    PROCESSED_DIR / "chbmit_annotations.csv"
)

pilot_files = [
    ("chb01", "chb01_01.edf"),
    ("chb01", "chb01_03.edf")
]

# Fourth-order Butterworth bandpass.
sos = butter(
    4,
    [LOW_CUT, HIGH_CUT],
    btype="bandpass",
    fs=SFREQ_EXPECTED,
    output="sos"
)

for patient_id, filename in pilot_files:

    print("\n" + "=" * 65)
    print("PREPROCESSING:", filename)

    row = manifest[
        (manifest["patient_id"] == patient_id) &
        (manifest["filename"] == filename)
    ]

    if len(row) != 1:
        raise ValueError(f"Expected one manifest row for {filename}")

    row = row.iloc[0]

    if not row["eligible_for_standard_18ch"]:
        raise ValueError(f"{filename} is not eligible")

    edf_path = ROOT / "raw" / row["dataset_relative_path"]

    if not edf_path.exists():
        raise FileNotFoundError(edf_path)

    # Recover the audited 1-based EDF positions.
    mapping = {}

    for item in str(row["channel_positions"]).split(";"):
        if ":" in item:
            name, position = item.rsplit(":", 1)
            mapping[name] = int(position) - 1

    if list(mapping.keys()) != STANDARD_CHANNELS:
        raise ValueError(
            f"Unexpected channel order in {filename}: {list(mapping.keys())}"
        )

    picks = [mapping[channel] for channel in STANDARD_CHANNELS]

    raw = mne.io.read_raw_edf(
        str(edf_path),
        preload=False,
        verbose="ERROR"
    )

    sfreq = raw.info["sfreq"]

    if sfreq != SFREQ_EXPECTED:
        raw.close()
        raise ValueError(f"Unexpected sampling rate: {sfreq}")

    duration = raw.n_times / sfreq

    # Extract the audited channels in the fixed standard order.
    data = raw.get_data(picks=picks)
    raw.close()

    if data.shape[0] != 18:
        raise ValueError("Expected exactly 18 EEG channels")

    if not np.isfinite(data).all():
        raise ValueError("Input EEG contains non-finite values")

    # Filter the continuous recording, not individual windows.
    filtered = sosfiltfilt(sos, data, axis=-1)

    if not np.isfinite(filtered).all():
        raise ValueError("Filtered EEG contains non-finite values")

    # Obtain verified seizure intervals for this EDF.
    file_annotations = annotations[
        (annotations["patient_id"] == patient_id) &
        (annotations["filename"] == filename)
    ].copy()

    file_annotations["seizure_number"] = pd.to_numeric(
        file_annotations["seizure_number"],
        errors="coerce"
    )

    events = file_annotations[
        file_annotations["seizure_number"] > 0
    ]

    intervals = [
        (
            float(event["seizure_start_seconds"]),
            float(event["seizure_end_seconds"])
        )
        for _, event in events.iterrows()
    ]

    X = []
    y = []
    metadata = []

    total_windows = len(filtered[0]) // WINDOW_SAMPLES
    discarded_boundary_windows = 0

    for window_index in range(total_windows):

        start_sample = window_index * WINDOW_SAMPLES
        end_sample = start_sample + WINDOW_SAMPLES

        start_time = start_sample / sfreq
        end_time = end_sample / sfreq

        overlaps = []
        fully_inside = []

        for seizure_start, seizure_end in intervals:

            overlap = max(
                0.0,
                min(end_time, seizure_end) -
                max(start_time, seizure_start)
            )

            if overlap > 0:
                overlaps.append(overlap)

            if (
                start_time >= seizure_start and
                end_time <= seizure_end
            ):
                fully_inside.append(True)

        if overlaps and not fully_inside:
            discarded_boundary_windows += 1
            continue

        label = 1 if fully_inside else 0

        window = filtered[:, start_sample:end_sample]

        if window.shape != (18, WINDOW_SAMPLES):
            raise ValueError("Unexpected window shape")

        X.append(window.astype(np.float32))
        y.append(label)

        metadata.append({
            "patient_id": patient_id,
            "filename": filename,
            "window_index": window_index,
            "start_seconds": start_time,
            "end_seconds": end_time,
            "label": label,
            "seizure_overlap_seconds": max(overlaps, default=0.0)
        })

    X = np.stack(X)
    y = np.asarray(y, dtype=np.int8)

    metadata_df = pd.DataFrame(metadata)

    if not np.isfinite(X).all():
        raise ValueError("Output windows contain non-finite values")

    if X.shape[1:] != (18, WINDOW_SAMPLES):
        raise ValueError(f"Unexpected final shape: {X.shape}")

    output_file = OUTPUT_DIR / f"{filename.replace('.edf', '')}_windows.npz"
    metadata_file = OUTPUT_DIR / f"{filename.replace('.edf', '')}_metadata.csv"

    np.savez_compressed(
        output_file,
        X=X,
        y=y,
        channels=np.asarray(STANDARD_CHANNELS),
        sfreq=sfreq
    )

    metadata_df.to_csv(metadata_file, index=False)

    print("Sampling rate:", sfreq)
    print("Original duration:", duration, "seconds")
    print("Original windows:", total_windows)
    print("Saved windows:", len(X))
    print("Positive windows:", int((y == 1).sum()))
    print("Negative windows:", int((y == 0).sum()))
    print("Discarded boundary windows:", discarded_boundary_windows)
    print("Final array shape:", X.shape)
    print("All values finite:", np.isfinite(X).all())
    print("Saved:", output_file)
    print("Saved:", metadata_file)

print("\nPILOT PREPROCESSING COMPLETED")
