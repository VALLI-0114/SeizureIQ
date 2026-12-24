"""Tasks 5, 6, 7: Validate standardized EEG windows, create patient-independent splits,
and generate final dataset statistics & documentation.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

PROCESSED = Path("AI-ML/datasets/processed")
LOG_CSV = PROCESSED / "batch_preprocessing_log.csv"
EXCLUDED_CSV = PROCESSED / "excluded_recordings.csv"
ANNOTATIONS_CSV = PROCESSED / "chbmit_annotations.csv"


def validate_npz_files(df: pd.DataFrame) -> dict:
    """Validate shape (N, 18, 1280), dtype, finite values, and label consistency."""
    bad_shape = 0
    non_finite = 0
    label_mismatch = 0
    total_windows = 0

    for _, row in df[df["status"] == "success"].iterrows():
        npz_path = Path(str(row["npz_path"]))
        with np.load(npz_path) as data:
            X = data["X"]
            y = data["y"]

        if X.ndim != 3 or X.shape[1] != 18 or X.shape[2] != 1280 or len(X) != len(y):
            bad_shape += 1
        if np.isnan(X).any() or np.isinf(X).any():
            non_finite += 1
        if int((y == 1).sum()) != int(row["seizure_windows"]) or int((y == 0).sum()) != int(row["non_seizure_windows"]):
            label_mismatch += 1
        total_windows += len(y)

    return {
        "checked_files": int((df["status"] == "success").sum()),
        "bad_shape": bad_shape,
        "non_finite": non_finite,
        "label_mismatch": label_mismatch,
        "total_windows": total_windows,
    }


def create_patient_splits(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Create leakage-controlled train/val/test splits keeping chb01 and chb21 together."""
    ok = df[df["status"] == "success"].copy()
    ok["split_group"] = ok["patient_id"].replace({"chb21": "chb01_chb21", "chb01": "chb01_chb21"})

    group_stats = (
        ok.groupby("split_group", as_index=False)
        .agg(
            seizure_windows=("seizure_windows", "sum"),
            non_seizure_windows=("non_seizure_windows", "sum"),
            recordings=("filename", "count"),
        )
        .sort_values(["seizure_windows", "non_seizure_windows"], ascending=False)
        .reset_index(drop=True)
    )

    # Deterministic greedy assignment to ~70% train / ~15% val / ~15% test
    train_groups, val_groups, test_groups = set(), set(), set()
    # Keep chb01_chb21 in train
    train_groups.add("chb01_chb21")

    remaining = group_stats[group_stats["split_group"] != "chb01_chb21"]["split_group"].tolist()
    for idx, grp in enumerate(remaining):
        mod = idx % 7
        if mod == 5:
            val_groups.add(grp)
        elif mod == 6:
            test_groups.add(grp)
        else:
            train_groups.add(grp)

    train_df = ok[ok["split_group"].isin(train_groups)].copy()
    val_df = ok[ok["split_group"].isin(val_groups)].copy()
    test_df = ok[ok["split_group"].isin(test_groups)].copy()

    # Verify zero patient overlap
    assert set(train_df["patient_id"]).isdisjoint(set(val_df["patient_id"]))
    assert set(train_df["patient_id"]).isdisjoint(set(test_df["patient_id"]))
    assert set(val_df["patient_id"]).isdisjoint(set(test_df["patient_id"]))

    train_df.to_csv(PROCESSED / "split_train.csv", index=False)
    val_df.to_csv(PROCESSED / "split_val.csv", index=False)
    test_df.to_csv(PROCESSED / "split_test.csv", index=False)
    return train_df, val_df, test_df


def main() -> int:
    df = pd.read_csv(LOG_CSV)
    excluded = pd.read_csv(EXCLUDED_CSV) if EXCLUDED_CSV.exists() else pd.DataFrame()
    annotations = pd.read_csv(ANNOTATIONS_CSV) if ANNOTATIONS_CSV.exists() else pd.DataFrame()

    val_stats = validate_npz_files(df)
    train_df, val_df, test_df = create_patient_splits(df)

    # Task 5: Dataset Integrity Report
    integrity_lines = [
        "# Task 5: Dataset Integrity and Validation Report\n",
        f"- **Files validated:** {val_stats['checked_files']}",
        f"- **Shape errors (expected `(N, 18, 1280)` at 256 Hz):** {val_stats['bad_shape']}",
        f"- **Non-finite (`NaN`/`Inf`) files:** {val_stats['non_finite']}",
        f"- **Label-metadata mismatches:** {val_stats['label_mismatch']}",
        f"- **Total validated windows:** {val_stats['total_windows']}",
        f"- **Seizure windows:** {int(df['seizure_windows'].sum())} | **Non-seizure windows:** {int(df['non_seizure_windows'].sum())}",
        f"- **Boundary windows discarded:** {int(df['boundary_discarded'].sum())}",
    ]
    (PROCESSED / "dataset_integrity_report.md").write_text("\n".join(integrity_lines), encoding="utf-8")

    # Task 7: Comprehensive Final Dataset Report
    seizure_events = int(annotations["seizure_duration_seconds"].notna().sum()) if not annotations.empty else 0
    split_summary = pd.DataFrame([
        {
            "split": "train",
            "patients": train_df["patient_id"].nunique(),
            "recordings": len(train_df),
            "seizure_windows": int(train_df["seizure_windows"].sum()),
            "non_seizure_windows": int(train_df["non_seizure_windows"].sum()),
        },
        {
            "split": "val",
            "patients": val_df["patient_id"].nunique(),
            "recordings": len(val_df),
            "seizure_windows": int(val_df["seizure_windows"].sum()),
            "non_seizure_windows": int(val_df["non_seizure_windows"].sum()),
        },
        {
            "split": "test",
            "patients": test_df["patient_id"].nunique(),
            "recordings": len(test_df),
            "seizure_windows": int(test_df["seizure_windows"].sum()),
            "non_seizure_windows": int(test_df["non_seizure_windows"].sum()),
        },
    ])

    report_lines = [
        "# Comprehensive CHB-MIT Dataset Report (SeizureIQ)\n",
        "## 1. Overall Processing Summary",
        f"- **Total eligible recordings processed:** {int((df['status'] == 'success').sum())} / {len(df)}",
        f"- **Failed recordings:** {int((df['status'] == 'failed').sum())}",
        f"- **Excluded/held recordings:** {len(excluded)} (see `excluded_recordings.csv`)",
        f"- **Total annotated seizure events:** {seizure_events}",
        f"- **Total seizure windows (5s):** {int(df['seizure_windows'].sum())}",
        f"- **Total non-seizure windows (5s):** {int(df['non_seizure_windows'].sum())}",
        f"- **Boundary windows discarded:** {int(df['boundary_discarded'].sum())}\n",
        "## 2. Signal-Quality Summary",
        f"- **Non-finite windows dropped:** {int(df['non_finite_dropped'].sum())}",
        f"- **Flatline-flagged windows (`std < 0.1 µV`):** {int(df['flatline_flagged'].sum())}",
        f"- **High-amplitude-flagged windows (`> 500 µV`):** {int(df['high_amp_flagged'].sum())}\n",
        "## 3. Patient-Independent Split Distribution (`chb01` & `chb21` grouped)",
        split_summary.to_string(index=False),
        "\n## 4. Final Preprocessing Configuration",
        "- **Channels:** 18 standardized bipolar channels",
        "- **Sampling Rate:** 256 Hz",
        "- **Filtering:** 0.5–40.0 Hz bandpass + 60.0 Hz notch",
        "- **Windowing:** 5-second non-overlapping windows (1,280 samples/channel), boundary-overlapping windows discarded",
    ]
    (PROCESSED / "chbmit_final_dataset_report.md").write_text("\n".join(report_lines), encoding="utf-8")
    print("Tasks 5, 6, 7 complete.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
