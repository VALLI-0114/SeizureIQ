"""Phase 8 & 9: Memory-efficient, resumable, duplicate-safe Siena batch preprocessing pipeline.

For every inventoried EDF recording:
    1. Verifies checksum status (`PASS`)
    2. Verifies annotation coverage (`VERIFIED` or `VALID_WITH_WARNING`)
       - Missing/ambiguous/malformed recordings are explicitly recorded as `HELD` / `NEEDS_REVIEW`
         (NEVER silently dropped, NEVER labeled seizure-free!)
    3. Verifies all canonical common scalp EEG channels exist
    4. Applies approved YAML config (filtering, conditional 50 Hz notch, resampling, 5s windows)
    5. Saves compressed NPZ + separate window metadata CSV + channel quality CSV
    6. Immediately re-opens and validates the saved NPZ before marking `PROCESSED`
    7. Skips already-`PROCESSED` valid recordings on rerun (safe resume, duplicate prevention)

Outputs:
    AI-ML/datasets/siena/processed/<patient>/<recording>.npz
    AI-ML/datasets/siena/metadata/windows/<recording>_windows.csv
    AI-ML/datasets/siena/quality_reports/siena_batch_preprocessing_log.csv
    AI-ML/datasets/siena/quality_reports/siena_signal_quality_audit.csv
    AI-ML/datasets/siena/quality_reports/siena_quality_review.csv
    AI-ML/datasets/siena/quality_reports/siena_channel_quality_audit.csv
    AI-ML/datasets/siena/quality_reports/siena_excluded_recordings.csv
    AI-ML/reports/siena/siena_signal_quality_policy.md
    Documentation/dataset-preparation/siena/signal_quality_policy.md
"""

from __future__ import annotations

import argparse
import csv
import gc
import json
import logging
import sys
import time
from collections import defaultdict
from pathlib import Path

import numpy as np

from eeg_preprocessor import load_config, normalize_siena_channel_label, process_recording

REPO_ROOT = Path(__file__).resolve().parents[3]
RAW_DIR = REPO_ROOT / "AI-ML" / "datasets" / "siena" / "raw"
META_DIR = REPO_ROOT / "AI-ML" / "datasets" / "siena" / "metadata"
WIN_META_DIR = META_DIR / "windows"
PROC_DIR = REPO_ROOT / "AI-ML" / "datasets" / "siena" / "processed"
QUALITY_DIR = REPO_ROOT / "AI-ML" / "datasets" / "siena" / "quality_reports"
REPORT_DIR = REPO_ROOT / "AI-ML" / "reports" / "siena"
DOC_DIR = REPO_ROOT / "Documentation" / "dataset-preparation" / "siena"

INVENTORY_CSV = META_DIR / "siena_recording_inventory.csv"
CHECKSUM_CSV = META_DIR / "siena_checksum_verification.csv"
ANNS_CSV = META_DIR / "siena_annotations.csv"
COMMON_JSON = META_DIR / "siena_common_channels.json"

LOG_FILE = QUALITY_DIR / "siena_batch_preprocessing.log"
BATCH_LOG_CSV = QUALITY_DIR / "siena_batch_preprocessing_log.csv"
QA_AUDIT_CSV = QUALITY_DIR / "siena_signal_quality_audit.csv"
QA_REVIEW_CSV = QUALITY_DIR / "siena_quality_review.csv"
CH_QA_CSV = QUALITY_DIR / "siena_channel_quality_audit.csv"
EXCLUDED_CSV = QUALITY_DIR / "siena_excluded_recordings.csv"


def setup_logging() -> logging.Logger:
    QUALITY_DIR.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("siena_batch")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()
    fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s")
    fh = logging.FileHandler(LOG_FILE, encoding="utf-8")
    fh.setFormatter(fmt)
    sh = logging.StreamHandler(sys.stdout)
    sh.setFormatter(fmt)
    logger.addHandler(fh)
    logger.addHandler(sh)
    return logger


def validate_saved_npz(npz_path: Path, expected_n_ch: int, expected_win_samples: int, expected_cfg_ver: str) -> tuple[bool, str]:
    try:
        with np.load(npz_path, allow_pickle=True) as d:
            X = d["X"]
            y = d["y"]
            w_ids = d["window_ids"]
            cfg_ver = str(d["config_version"])
            if X.ndim != 3 or X.shape[1] != expected_n_ch or X.shape[2] != expected_win_samples:
                return False, f"Bad shape {X.shape}"
            if len(X) != len(y) or len(X) != len(w_ids):
                return False, "Length mismatch between X, y, window_ids"
            if len(set(str(w) for w in w_ids)) != len(w_ids):
                return False, "Duplicate window_ids detected"
            if cfg_ver != expected_cfg_ver:
                return False, f"Config version mismatch: {cfg_ver} != {expected_cfg_ver}"
            if not np.isfinite(X).all():
                return False, "Non-finite values in saved NPZ"
        return True, ""
    except Exception as exc:
        return False, f"{type(exc).__name__}: {exc}"


def write_signal_quality_policy(cfg: dict, qa_rows: list[dict]) -> None:
    q = cfg["quality"]
    total_win = sum(int(r.get("total_windows", 0) or 0) for r in qa_rows)
    n_pass = sum(1 for r in qa_rows if r.get("recording_flag") == "PASS")
    n_warn = sum(1 for r in qa_rows if r.get("recording_flag") == "WARNING")
    n_rev = sum(1 for r in qa_rows if r.get("recording_flag") == "MANUAL_REVIEW")
    n_inv = sum(1 for r in qa_rows if r.get("recording_flag") == "INVALID")
    n_flat = sum(int(r.get("flatline_windows", 0) or 0) for r in qa_rows)
    n_ha = sum(int(r.get("high_amp_windows", 0) or 0) for r in qa_rows)
    n_ea = sum(int(r.get("extreme_amp_windows", 0) or 0) for r in qa_rows)
    n_ptp = sum(int(r.get("high_ptp_windows", 0) or 0) for r in qa_rows)
    n_noisy = sum(int(r.get("noisy_windows", 0) or 0) for r in qa_rows)

    policy_md = f"""# Siena Scalp EEG — Signal-Quality & Artifact Policy

## 1. Guiding Principle
High-amplitude windows are **never automatically deleted** because genuine ictal/seizure activity can produce elevated EEG amplitudes. Quality checks attach flags at **window**, **channel**, and **recording** levels (`PASS`, `WARNING`, `MANUAL_REVIEW`, `INVALID`).

## 2. Configured Thresholds (`{cfg['config_version']}`)
| Check | Metric | Threshold | Flag Level |
|---|---|---|---|
| Non-finite | Any `NaN` / `Inf` | Any occurrence | `INVALID` |
| Flatline / Disconnection | Channel window `std` | `< {q['flatline_std_uv']} µV` | `MANUAL_REVIEW` |
| Constant channel | Recording channel `std` | `< {q['flatline_std_uv']} µV` | `MANUAL_REVIEW` |
| High amplitude | Window peak `|x|` | `> {q['high_amplitude_abs_uv']} µV` | `WARNING` |
| Extreme amplitude | Window peak `|x|` | `> {q['extreme_amplitude_abs_uv']} µV` | `MANUAL_REVIEW` |
| Peak-to-peak | Window `max - min` | `> {q['max_peak_to_peak_uv']} µV` | `MANUAL_REVIEW` |
| Excessive variance | Window variance | `> {q['excessive_variance_uv2']} µV²` | `WARNING` |
| High-frequency noise | Power `>= 25 Hz` / total | `> {q['noisy_channel_hf_ratio']}` | `WARNING` |
| Recording review trigger | Flagged windows % | `> {q['manual_review_flagged_pct']}%` | `MANUAL_REVIEW` |

## 3. Threshold Rationale
- `0.1 µV` flatline threshold detects dead/unplugged electrodes while preserving low-voltage resting EEG.
- `500 µV` / `1500 µV` amplitude bands mirror SeizureIQ's CHB-MIT audit policy so cross-dataset comparisons stay consistent.
- High-frequency power ratio (`>= 25 Hz`) captures EMG/muscle bursts and residual line interference after 40 Hz lowpass filtering.

## 4. Actual Full-Dataset Audit Summary
- **Processed recordings audited:** {len(qa_rows)} ({total_win} windows total)
- **Recording flags:** `PASS={n_pass}`, `WARNING={n_warn}`, `MANUAL_REVIEW={n_rev}`, `INVALID={n_inv}`
- **Flagged window counts:** `flatline={n_flat}`, `high_amp={n_ha}`, `extreme_amp={n_ea}`, `high_ptp={n_ptp}`, `noisy={n_noisy}`
"""
    (REPORT_DIR / "siena_signal_quality_policy.md").write_text(policy_md, encoding="utf-8")
    (DOC_DIR / "signal_quality_policy.md").write_text(policy_md, encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Batch preprocess eligible Siena Scalp EEG recordings")
    parser.add_argument("--force", action="store_true", help="Reprocess even if valid output already exists")
    parser.add_argument("--limit", type=int, default=0, help="Optional max recordings to process (0 = all)")
    args = parser.parse_args()

    logger = setup_logging()
    cfg = load_config()
    cfg_ver = cfg["config_version"]
    win_samples = int(round(cfg["windowing"]["window_seconds"] * cfg["dataset"]["target_sampling_frequency"]))

    PROC_DIR.mkdir(parents=True, exist_ok=True)
    WIN_META_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    DOC_DIR.mkdir(parents=True, exist_ok=True)

    inv_rows = list(csv.DictReader(open(INVENTORY_CSV, "r", encoding="utf-8")))
    ann_rows = list(csv.DictReader(open(ANNS_CSV, "r", encoding="utf-8")))
    cs_map = {}
    if CHECKSUM_CSV.exists():
        for r in csv.DictReader(open(CHECKSUM_CSV, "r", encoding="utf-8")):
            cs_map[r["relative_path"]] = r["verification_result"]

    common_info = json.loads(COMMON_JSON.read_text(encoding="utf-8"))
    canonical_channels: list[str] = common_info["common_all_recordings_normalized"]
    n_ch = len(canonical_channels)

    ann_by_rec: dict[tuple[str, str], list[tuple[float, float]]] = defaultdict(list)
    for ar in ann_rows:
        if ar["parse_status"] in ("VERIFIED", "VALID_WITH_WARNING") and ar["seizure_onset_sec"] != "" and ar["seizure_offset_sec"] != "":
            ann_by_rec[(ar["patient_id"], ar["recording_filename"])].append(
                (float(ar["seizure_onset_sec"]), float(ar["seizure_offset_sec"]))
            )

    # Load previous state for safe resume
    prev_log: dict[str, dict] = {}
    if BATCH_LOG_CSV.exists() and not args.force:
        for r in csv.DictReader(open(BATCH_LOG_CSV, "r", encoding="utf-8")):
            prev_log[r["relative_path"]] = r

    prev_qa: dict[str, dict] = {}
    if QA_AUDIT_CSV.exists() and not args.force:
        for r in csv.DictReader(open(QA_AUDIT_CSV, "r", encoding="utf-8")):
            prev_qa[r["recording_id"]] = r

    prev_ch_qa: dict[str, list[dict]] = defaultdict(list)
    if CH_QA_CSV.exists() and not args.force:
        for r in csv.DictReader(open(CH_QA_CSV, "r", encoding="utf-8")):
            prev_ch_qa[r["recording_id"]].append(r)

    log_rows: list[dict] = []
    qa_rows: list[dict] = []
    ch_qa_rows: list[dict] = []
    excluded_rows: list[dict] = []
    processed_this_run = 0

    for idx, inv in enumerate(inv_rows, start=1):
        pid = inv["patient_id"]
        rec_id = inv["recording_id"]
        fn = inv["filename"]
        rel = inv["relative_path"]
        edf_path = RAW_DIR / rel
        out_npz = PROC_DIR / pid / f"{rec_id}.npz"
        win_csv = WIN_META_DIR / f"{rec_id}_windows.csv"

        # Gate 1: Header & checksum verification
        cs_status = cs_map.get(rel, inv.get("checksum_status", "UNVERIFIED"))
        if inv["header_read_status"] != "OK":
            reason = f"HEADER_ERROR: {inv.get('header_error', '')}"
            log_rows.append(_status_row(inv, "FAILED", cfg_ver, reason, ""))
            excluded_rows.append({"patient_id": pid, "recording_id": rec_id, "filename": fn, "status": "FAILED", "reason": reason})
            continue
        if cs_status != "PASS":
            reason = f"CHECKSUM_NOT_PASS: {cs_status}"
            log_rows.append(_status_row(inv, "HELD", cfg_ver, reason, ""))
            excluded_rows.append({"patient_id": pid, "recording_id": rec_id, "filename": fn, "status": "HELD", "reason": reason})
            continue

        # Gate 2: Annotation verification
        ann_status = inv["annotation_parse_status"]
        if ann_status not in ("VERIFIED", "VALID_WITH_WARNING"):
            status = "NEEDS_REVIEW" if ann_status == "MANUAL_REVIEW" else "HELD"
            reason = f"ANNOTATION_STATUS_{ann_status}"
            log_rows.append(_status_row(inv, status, cfg_ver, reason, ""))
            excluded_rows.append({"patient_id": pid, "recording_id": rec_id, "filename": fn, "status": status, "reason": reason})
            logger.warning(f"[{idx}/{len(inv_rows)}] {status} {fn}: {reason}")
            continue

        # Gate 3: Channel compatibility
        raw_ch_list = json.loads(inv["channel_names"])
        norm_to_raw = {normalize_siena_channel_label(ch): ch for ch in raw_ch_list}
        missing_ch = [nm for nm in canonical_channels if nm not in norm_to_raw]
        if missing_ch:
            reason = f"MISSING_COMMON_CHANNELS: {missing_ch}"
            log_rows.append(_status_row(inv, "HELD", cfg_ver, reason, ""))
            excluded_rows.append({"patient_id": pid, "recording_id": rec_id, "filename": fn, "status": "HELD", "reason": reason})
            continue

        # Resume check: skip if already PROCESSED with valid persisted NPZ
        if (
            not args.force
            and rel in prev_log
            and prev_log[rel].get("status") == "PROCESSED"
            and prev_log[rel].get("config_version") == cfg_ver
            and out_npz.is_file()
            and win_csv.is_file()
        ):
            ok, err = validate_saved_npz(out_npz, n_ch, win_samples, cfg_ver)
            if ok:
                row = dict(prev_log[rel])
                row["status"] = "PROCESSED"
                row["resume_action"] = "SKIPPED_ALREADY_VALID"
                log_rows.append(row)
                if rec_id in prev_qa:
                    qa_rows.append(prev_qa[rec_id])
                if rec_id in prev_ch_qa:
                    ch_qa_rows.extend(prev_ch_qa[rec_id])
                logger.info(f"[{idx}/{len(inv_rows)}] SKIPPED_VALID {fn}")
                continue

        if args.limit > 0 and processed_this_run >= args.limit:
            continue

        selected_raw = [norm_to_raw[nm] for nm in canonical_channels]
        intervals = sorted(ann_by_rec[(pid, fn)])
        t0 = time.perf_counter()

        try:
            logger.info(f"[{idx}/{len(inv_rows)}] PROCESSING {fn} ({len(intervals)} seizure interval(s))...")
            res = process_recording(
                edf_path=edf_path,
                patient_id=pid,
                recording_id=rec_id,
                selected_raw_channels=selected_raw,
                canonical_channel_names=canonical_channels,
                seizure_intervals_sec=intervals,
                annotation_verified=True,
                cfg=cfg,
                out_npz_path=out_npz,
            )

            # Immediate post-write verification
            ok, v_err = validate_saved_npz(out_npz, n_ch, win_samples, cfg_ver)
            if not ok:
                out_npz.unlink(missing_ok=True)
                raise ValueError(f"Post-write NPZ validation failed: {v_err}")

            # Write separate per-recording window metadata CSV
            wm = res["window_meta"]
            with open(win_csv, "w", newline="", encoding="utf-8") as f:
                w = csv.writer(f)
                w.writerow(["window_id", "patient_id", "recording_id", "start_sec", "end_sec", "label", "state", "relation", "quality_flag"])
                for i in range(len(wm["labels"])):
                    w.writerow([
                        wm["window_ids"][i], pid, rec_id,
                        round(float(wm["starts_sec"][i]), 3),
                        round(float(wm["ends_sec"][i]), 3),
                        int(wm["labels"][i]),
                        wm["states"][i],
                        wm["relations"][i],
                        str(wm["quality_flags"][i]),
                    ])

            elapsed = time.perf_counter() - t0
            qs = res["quality_summary"]
            notch_50 = res["filter_meta"]["notch"].get("50", {})
            log_rows.append({
                "patient_id": pid,
                "recording_id": rec_id,
                "filename": fn,
                "relative_path": rel,
                "status": "PROCESSED",
                "resume_action": "COMPUTED",
                "config_version": cfg_ver,
                "orig_sfreq_hz": res["orig_sfreq"],
                "out_sfreq_hz": res["out_sfreq"],
                "n_channels": res["n_channels"],
                "total_windows": res["n_windows"],
                "seizure_windows": res["seizure_windows"],
                "non_seizure_windows": res["non_seizure_windows"],
                "boundary_windows": res["boundary_windows"],
                "held_windows": res["held_windows"],
                "trailing_samples_dropped": res["trailing_samples_dropped"],
                "notch_50hz_ratio": notch_50.get("psd_ratio", ""),
                "notch_50hz_applied": notch_50.get("applied", False),
                "quality_flag": qs["recording_flag"],
                "npz_path": out_npz.relative_to(REPO_ROOT).as_posix(),
                "npz_size_mb": round(out_npz.stat().st_size / (1024 ** 2), 2),
                "elapsed_sec": round(elapsed, 2),
                "reason": "",
            })

            qa_row = {"patient_id": pid, "recording_id": rec_id, "filename": fn, **qs}
            qa_rows.append(qa_row)
            for cr in res["channel_quality"]:
                ch_qa_rows.append({"patient_id": pid, "recording_id": rec_id, "filename": fn, **cr})

            processed_this_run += 1
            logger.info(
                f"[{idx}/{len(inv_rows)}] DONE {fn} | win={res['n_windows']} "
                f"(sz={res['seizure_windows']}, non={res['non_seizure_windows']}, bnd={res['boundary_windows']}) "
                f"50Hz={notch_50.get('psd_ratio')} notch={notch_50.get('applied')} "
                f"flag={qs['recording_flag']} {out_npz.stat().st_size / (1024**2):.1f}MiB in {elapsed:.1f}s"
            )
            del res, wm
            gc.collect()

        except Exception as exc:
            elapsed = time.perf_counter() - t0
            reason = f"{type(exc).__name__}: {exc}"
            logger.error(f"[{idx}/{len(inv_rows)}] FAILED {fn}: {reason}")
            log_rows.append(_status_row(inv, "FAILED", cfg_ver, reason, "", elapsed=elapsed))
            excluded_rows.append({"patient_id": pid, "recording_id": rec_id, "filename": fn, "status": "FAILED", "reason": reason})

        # Checkpoint CSV logs after every recording
        _write_csv(BATCH_LOG_CSV, log_rows)
        _write_csv(QA_AUDIT_CSV, qa_rows)
        _write_csv(CH_QA_CSV, ch_qa_rows)
        _write_csv(EXCLUDED_CSV, excluded_rows, default_cols=["patient_id", "recording_id", "filename", "status", "reason"])

    _write_csv(BATCH_LOG_CSV, log_rows)
    _write_csv(QA_AUDIT_CSV, qa_rows)
    _write_csv(CH_QA_CSV, ch_qa_rows)
    _write_csv(EXCLUDED_CSV, excluded_rows, default_cols=["patient_id", "recording_id", "filename", "status", "reason"])

    # Quality review queue (recordings flagged WARNING/MANUAL_REVIEW/INVALID)
    review_rows = [r for r in qa_rows if r.get("recording_flag") in ("MANUAL_REVIEW", "INVALID")]
    _write_csv(QA_REVIEW_CSV, review_rows, default_cols=list(qa_rows[0].keys()) if qa_rows else ["patient_id", "recording_id", "recording_flag"])

    write_signal_quality_policy(cfg, qa_rows)

    n_proc = sum(1 for r in log_rows if r["status"] == "PROCESSED")
    n_held = sum(1 for r in log_rows if r["status"] == "HELD")
    n_rev = sum(1 for r in log_rows if r["status"] == "NEEDS_REVIEW")
    n_fail = sum(1 for r in log_rows if r["status"] == "FAILED")
    logger.info(
        f"=== BATCH COMPLETE === total={len(log_rows)} PROCESSED={n_proc} "
        f"HELD={n_held} NEEDS_REVIEW={n_rev} FAILED={n_fail}"
    )
    return 0 if n_fail == 0 else 1


def _status_row(inv: dict, status: str, cfg_ver: str, reason: str, npz_path: str, elapsed: float = 0.0) -> dict:
    return {
        "patient_id": inv["patient_id"],
        "recording_id": inv["recording_id"],
        "filename": inv["filename"],
        "relative_path": inv["relative_path"],
        "status": status,
        "resume_action": "NOT_PROCESSED",
        "config_version": cfg_ver,
        "orig_sfreq_hz": inv.get("sampling_frequency_hz", ""),
        "out_sfreq_hz": "",
        "n_channels": "",
        "total_windows": 0,
        "seizure_windows": 0,
        "non_seizure_windows": 0,
        "boundary_windows": 0,
        "held_windows": 0,
        "trailing_samples_dropped": 0,
        "notch_50hz_ratio": "",
        "notch_50hz_applied": "",
        "quality_flag": "",
        "npz_path": npz_path,
        "npz_size_mb": 0.0,
        "elapsed_sec": round(elapsed, 2),
        "reason": reason,
    }


def _write_csv(path: Path, rows: list[dict], default_cols: list[str] | None = None) -> None:
    if rows:
        cols = list(rows[0].keys())
    elif default_cols:
        cols = default_cols
    else:
        return
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    raise SystemExit(main())
