"""Phase 11: Patient-independent train / validation / test split for Siena Scalp EEG.

Design rules:
    - Split strictly at PATIENT level (never window level).
    - Every recording from a patient stays in exactly one split.
    - Fixed random seed (`42` from preprocessing_config.yaml) for reproducibility.
    - Evaluates scientific feasibility given only 14 patients in Siena and explicitly
      documents class-representation limitations + recommended cross-validation alternative.

Outputs:
    AI-ML/datasets/siena/splits/siena_split_train.csv
    AI-ML/datasets/siena/splits/siena_split_val.csv
    AI-ML/datasets/siena/splits/siena_split_test.csv
    AI-ML/reports/siena/siena_split_validation_report.md
"""

from __future__ import annotations

import csv
import random
from collections import defaultdict
from pathlib import Path

from eeg_preprocessor import load_config

REPO_ROOT = Path(__file__).resolve().parents[3]
QUALITY_DIR = REPO_ROOT / "AI-ML" / "datasets" / "siena" / "quality_reports"
SPLITS_DIR = REPO_ROOT / "AI-ML" / "datasets" / "siena" / "splits"
REPORT_DIR = REPO_ROOT / "AI-ML" / "reports" / "siena"

BATCH_LOG_CSV = QUALITY_DIR / "siena_batch_preprocessing_log.csv"


def assign_patient_splits(
    patient_records: dict[str, list[dict]],
    train_ratio: float = 0.70,
    val_ratio: float = 0.15,
    seed: int = 42,
) -> tuple[dict[str, str], list[dict], list[dict], list[dict]]:
    """Deterministic patient-level split balancing seizure-window representation."""
    patients = sorted(patient_records.keys())
    rng = random.Random(seed)
    # Shuffle first for deterministic tie-breaking, then sort by seizure count descending
    rng.shuffle(patients)
    patients_sorted = sorted(
        patients,
        key=lambda p: (
            sum(int(r["seizure_windows"]) for r in patient_records[p]),
            sum(int(r["total_windows"]) for r in patient_records[p]),
        ),
        reverse=True,
    )

    n = len(patients_sorted)
    target_val = max(1, round(n * val_ratio))
    target_test = max(1, round(n * (1.0 - train_ratio - val_ratio)))
    target_train = n - target_val - target_test

    # Greedy assignment ensuring every split receives seizure-containing patients
    total_sz = sum(int(r["seizure_windows"]) for recs in patient_records.values() for r in recs)
    targets = {
        "train": (target_train, train_ratio * total_sz),
        "val": (target_val, val_ratio * total_sz),
        "test": (target_test, (1.0 - train_ratio - val_ratio) * total_sz),
    }

    split_patients: dict[str, list[str]] = {"train": [], "val": [], "test": []}
    split_sz: dict[str, int] = {"train": 0, "val": 0, "test": 0}

    for pid in patients_sorted:
        p_sz = sum(int(r["seizure_windows"]) for r in patient_records[pid])
        # Eligible splits still below patient count cap
        eligible = [s for s in ("train", "val", "test") if len(split_patients[s]) < targets[s][0]]
        # Choose split with largest relative deficit in seizure windows
        best = max(eligible, key=lambda s: (targets[s][1] - split_sz[s]) / max(1.0, targets[s][1]))
        split_patients[best].append(pid)
        split_sz[best] += p_sz

    pid_to_split = {}
    out = {"train": [], "val": [], "test": []}
    for s, pids in split_patients.items():
        for pid in sorted(pids):
            pid_to_split[pid] = s
            for rec in patient_records[pid]:
                out[s].append({**rec, "split": s})

    return pid_to_split, out["train"], out["val"], out["test"]


def main() -> int:
    cfg = load_config()
    scfg = cfg.get("splitting", {})
    seed = int(scfg.get("random_seed", 42))
    train_ratio = float(scfg.get("train_ratio", 0.70))
    val_ratio = float(scfg.get("val_ratio", 0.15))

    SPLITS_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)

    rows = list(csv.DictReader(open(BATCH_LOG_CSV, "r", encoding="utf-8")))
    processed = [r for r in rows if r["status"] == "PROCESSED"]
    if not processed:
        print("ERROR: No PROCESSED recordings found in batch log.")
        return 1

    by_patient: dict[str, list[dict]] = defaultdict(list)
    for r in processed:
        by_patient[r["patient_id"]].append(r)

    pid_to_split, train_rows, val_rows, test_rows = assign_patient_splits(
        by_patient, train_ratio=train_ratio, val_ratio=val_ratio, seed=seed
    )

    # Strict disjointness assertions
    p_tr = {r["patient_id"] for r in train_rows}
    p_va = {r["patient_id"] for r in val_rows}
    p_te = {r["patient_id"] for r in test_rows}
    assert p_tr.isdisjoint(p_va)
    assert p_tr.isdisjoint(p_te)
    assert p_va.isdisjoint(p_te)

    rec_tr = {r["recording_id"] for r in train_rows}
    rec_va = {r["recording_id"] for r in val_rows}
    rec_te = {r["recording_id"] for r in test_rows}
    assert rec_tr.isdisjoint(rec_va)
    assert rec_tr.isdisjoint(rec_te)
    assert rec_va.isdisjoint(rec_te)

    for name, srows in (("train", train_rows), ("val", val_rows), ("test", test_rows)):
        out_csv = SPLITS_DIR / f"siena_split_{name}.csv"
        with open(out_csv, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(srows[0].keys()))
            w.writeheader()
            w.writerows(srows)

    # Also generate Leave-One-Patient-Out CV (LOPO-CV) manifest for unbiased 14-patient benchmarking
    lopo_rows = []
    all_patients_sorted = sorted(by_patient.keys())
    for fold_idx, test_pid in enumerate(all_patients_sorted, start=1):
        for r in processed:
            role = "test" if r["patient_id"] == test_pid else "train_pool"
            lopo_rows.append({
                "fold": fold_idx,
                "held_out_patient": test_pid,
                "patient_id": r["patient_id"],
                "recording_id": r["recording_id"],
                "filename": r["filename"],
                "role": role,
                "seizure_windows": r["seizure_windows"],
                "non_seizure_windows": r["non_seizure_windows"],
                "boundary_windows": r["boundary_windows"],
                "npz_path": r["npz_path"],
            })
    lopo_csv = SPLITS_DIR / "siena_lopo_cv_manifest.csv"
    with open(lopo_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(lopo_rows[0].keys()))
        w.writeheader()
        w.writerows(lopo_rows)

    def summarize(name: str, srows: list[dict]) -> dict:
        sz = sum(int(r["seizure_windows"]) for r in srows)
        non = sum(int(r["non_seizure_windows"]) for r in srows)
        bnd = sum(int(r["boundary_windows"]) for r in srows)
        pts = sorted({r["patient_id"] for r in srows})
        return {
            "split": name,
            "patients": len(pts),
            "patient_ids": pts,
            "recordings": len(srows),
            "seizure_windows": sz,
            "non_seizure_windows": non,
            "boundary_windows": bnd,
            "seizure_pct": round(sz / max(1, sz + non) * 100, 4),
        }

    st_tr = summarize("train", train_rows)
    st_va = summarize("val", val_rows)
    st_te = summarize("test", test_rows)

    all_have_sz = all(s["seizure_windows"] > 0 for s in (st_tr, st_va, st_te))
    # Feasibility flag: small cohort (14 patients) => single holdout test set has only 2 patients
    feasibility = (
        "PROVISIONAL_VALID_WITH_SMALL_COHORT_LIMITATION"
        if all_have_sz and st_te["patients"] <= 3
        else ("VALID" if all_have_sz else "BLOCKED_MISSING_SEIZURE_CLASS")
    )

    report_md = f"""# Siena Scalp EEG — Patient-Independent Split Validation Report

## 1. Split Protocol
- **Strategy:** Strict patient-independent split (zero patient, recording, or window leakage)
- **Target proportions:** train={train_ratio:.0%}, val={val_ratio:.0%}, test={1 - train_ratio - val_ratio:.0%}
- **Random seed:** `{seed}`
- **Status:** `{feasibility}`

## 2. Partition Summary
| Split | Patients | Patient IDs | Recordings | Seizure Win | Non-Seizure Win | Boundary Win | Seizure % (excl. bnd) |
|---|---|---|---|---|---|---|---|
| train | {st_tr['patients']} | `{', '.join(st_tr['patient_ids'])}` | {st_tr['recordings']} | {st_tr['seizure_windows']} | {st_tr['non_seizure_windows']} | {st_tr['boundary_windows']} | {st_tr['seizure_pct']}% |
| val | {st_va['patients']} | `{', '.join(st_va['patient_ids'])}` | {st_va['recordings']} | {st_va['seizure_windows']} | {st_va['non_seizure_windows']} | {st_va['boundary_windows']} | {st_va['seizure_pct']}% |
| test | {st_te['patients']} | `{', '.join(st_te['patient_ids'])}` | {st_te['recordings']} | {st_te['seizure_windows']} | {st_te['non_seizure_windows']} | {st_te['boundary_windows']} | {st_te['seizure_pct']}% |

## 3. Overlap Verification
- **Patient overlap:** `train∩val={len(p_tr & p_va)}`, `train∩test={len(p_tr & p_te)}`, `val∩test={len(p_va & p_te)}`
- **Recording overlap:** `train∩val={len(rec_tr & rec_va)}`, `train∩test={len(rec_tr & rec_te)}`, `val∩test={len(rec_va & rec_te)}`

## 4. Scientific Feasibility Note (14-Patient Cohort)
- With only **{len(by_patient)} patients** total, a single 70/15/15 split places only **{st_va['patients']} patients in validation** and **{st_te['patients']} patients in test**. Variance across test estimates will be high and heavily dependent on which patients fall into test.
- **Recommended evaluation protocol for Stage 2 model development:** Use **Leave-One-Patient-Out Cross-Validation (LOPO-CV)** or **5-fold / 7-fold patient-grouped CV** as the primary benchmark, keeping this fixed 70/15/15 split only for rapid prototyping / debugging.
- **Window-level splitting was explicitly NOT used**, as it causes severe patient-signature leakage.
"""
    (REPORT_DIR / "siena_split_validation_report.md").write_text(report_md, encoding="utf-8")

    print("=== SIENA PATIENT-INDEPENDENT SPLITS ===")
    for s in (st_tr, st_va, st_te):
        print(f"  {s['split']:5s}: {s['patients']:2d} pts {s['patient_ids']} | {s['recordings']:2d} recs | sz={s['seizure_windows']} non={s['non_seizure_windows']} bnd={s['boundary_windows']} ({s['seizure_pct']}%)")
    print(f"Overlap: 0 | Status: {feasibility}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
