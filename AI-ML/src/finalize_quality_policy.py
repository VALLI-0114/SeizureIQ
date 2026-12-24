"""Task 2: Finalize artifact handling and signal-quality rules."""

from pathlib import Path

PROCESSED = Path("AI-ML/datasets/processed")

POLICY_TEXT = """# Signal-Quality and Artifact-Handling Policy (CHB-MIT)

## 1. Filtering Configuration (Baseline Artifact Mitigation)
- **Bandpass Filter:** 0.5 Hz – 40.0 Hz (zero-phase FIR, `mne.filter.filter_data`)
  - Removes DC drift / slow baseline wander (< 0.5 Hz) and high-frequency EMG/muscle noise (> 40 Hz).
- **Notch Filter:** 60.0 Hz (`mne.filter.notch_filter`)
  - Removes US powerline interference present in CHB-MIT recordings.

## 2. Window-Level Signal-Quality Flags
Each 5-second window (18 channels × 1,280 samples at 256 Hz) is evaluated for:
1. **`non_finite` (REJECT):** Any `NaN` or `Inf` value in the window. Window is discarded.
2. **`flatline_channel` (FLAG):** Any channel with standard deviation `< 0.1 µV` (`1e-7 V`) over the 5-second window (indicates disconnected/dead electrode).
3. **`high_amplitude` (FLAG):** Peak absolute amplitude `> 500 µV` (`5e-4 V`) on any channel (indicates severe movement, electrode pop, or high-amplitude muscle/eye artifact).
4. **`extreme_amplitude` (REJECT/REVIEW):** Peak absolute amplitude `> 1500 µV` (`1.5e-3 V`).

## 3. Recording-Level Manual Review Criteria
A recording is flagged for **manual review** if:
- More than **20%** of its windows trigger `flatline_channel` or `high_amplitude`.
- Any channel is flatline for the entire recording.

## 4. Boundary Exclusion Rule
- Any 5-second window that partially overlaps a seizure onset or offset boundary is **discarded** (`label = -1`) so that all retained windows have pure seizure (`1`) or non-seizure (`0`) labels.
"""

def main() -> int:
    PROCESSED.mkdir(parents=True, exist_ok=True)
    out_path = PROCESSED / "signal_quality_and_artifact_policy.md"
    out_path.write_text(POLICY_TEXT, encoding="utf-8")
    print(f"Saved {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
