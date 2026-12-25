"""Phase 2, Task 2.1: Build memory-efficient recording inventory for Siena Scalp EEG.

Enumerates every EDF file under AI-ML/datasets/siena/raw/ using MNE header-only
loading (`preload=False`). Never loads full signals into memory.

Outputs:
    AI-ML/datasets/siena/metadata/siena_recording_inventory.csv
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

import mne

REPO_ROOT = Path(__file__).resolve().parents[3]
RAW_DIR = REPO_ROOT / "AI-ML" / "datasets" / "siena" / "raw"
META_DIR = REPO_ROOT / "AI-ML" / "datasets" / "siena" / "metadata"
OUT_CSV = META_DIR / "siena_recording_inventory.csv"


def _parse_edf_header_extras(edf_path: Path) -> dict:
    """Read raw EDF fixed header (first 256 bytes) + per-signal headers for exact metadata."""
    with open(edf_path, "rb") as f:
        hdr = f.read(256)
        if len(hdr) < 256:
            raise ValueError("Truncated EDF fixed header (<256 bytes)")
        start_date = hdr[168:176].decode("ascii", errors="replace").strip()
        start_time = hdr[176:184].decode("ascii", errors="replace").strip()
        n_records = int(hdr[236:244].decode("ascii", errors="replace").strip() or 0)
        rec_duration = float(hdr[244:252].decode("ascii", errors="replace").strip() or 0.0)
        n_signals = int(hdr[252:256].decode("ascii", errors="replace").strip() or 0)

        sig_bytes = f.read(n_signals * 256)
        if len(sig_bytes) < n_signals * 256:
            raise ValueError("Truncated EDF signal headers")

        def slice_field(offset: int, width: int) -> list[str]:
            base = offset * n_signals
            return [
                sig_bytes[base + i * width : base + (i + 1) * width].decode("ascii", errors="replace").strip()
                for i in range(n_signals)
            ]

        labels = slice_field(0, 16)
        transducers = slice_field(16, 80)
        phys_dims = slice_field(96, 8)
        phys_mins = slice_field(104, 8)
        phys_maxs = slice_field(112, 8)
        dig_mins = slice_field(120, 8)
        dig_maxs = slice_field(128, 8)
        prefilterings = slice_field(136, 80)
        ns_per_rec = [int(x) for x in slice_field(216, 8)]

    sfreqs = [round(n / rec_duration, 6) if rec_duration > 0 else 0.0 for n in ns_per_rec]
    return {
        "edf_start_date": start_date,
        "edf_start_time": start_time,
        "n_data_records": n_records,
        "data_record_duration_sec": rec_duration,
        "n_signals": n_signals,
        "labels": labels,
        "transducers": transducers,
        "phys_dims": phys_dims,
        "phys_mins": phys_mins,
        "phys_maxs": phys_maxs,
        "dig_mins": dig_mins,
        "dig_maxs": dig_maxs,
        "prefilterings": prefilterings,
        "samples_per_record": ns_per_rec,
        "channel_sfreqs": sfreqs,
    }


def load_checksum_map() -> dict[str, str]:
    cs_csv = META_DIR / "siena_checksum_verification.csv"
    res: dict[str, str] = {}
    if cs_csv.exists():
        with open(cs_csv, "r", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                res[row["relative_path"]] = row.get("verification_result", "")
    return res


def main() -> int:
    META_DIR.mkdir(parents=True, exist_ok=True)
    edf_files = sorted(RAW_DIR.rglob("*.edf"))
    if not edf_files:
        print(f"ERROR: No EDF files found under {RAW_DIR}")
        return 1

    checksums = load_checksum_map()
    rows: list[dict] = []

    for edf_path in edf_files:
        rel_path = edf_path.relative_to(RAW_DIR).as_posix()
        patient_id = edf_path.parent.name
        recording_id = edf_path.stem
        filename = edf_path.name
        file_size = edf_path.stat().st_size

        ann_path = edf_path.parent / f"Seizures-list-{patient_id}.txt"
        ann_available = ann_path.is_file()
        ann_filename = ann_path.relative_to(RAW_DIR).as_posix() if ann_available else ""

        cs_status = checksums.get(rel_path, "UNVERIFIED")
        row = {
            "patient_id": patient_id,
            "recording_id": recording_id,
            "filename": filename,
            "relative_path": rel_path,
            "file_size_bytes": file_size,
            "checksum_status": cs_status,
            "duration_sec": "",
            "sampling_frequency_hz": "",
            "all_channels_same_sfreq": "",
            "n_channels": "",
            "n_samples": "",
            "channel_names": "",
            "edf_start_date": "",
            "edf_start_time": "",
            "meas_date_utc": "",
            "annotation_filename": ann_filename,
            "annotation_available": ann_available,
            "annotation_parse_status": "PENDING",
            "header_read_status": "OK",
            "header_error": "",
        }

        try:
            hdr = _parse_edf_header_extras(edf_path)
            raw = mne.io.read_raw_edf(str(edf_path), preload=False, verbose="ERROR")
            try:
                sfreq = float(raw.info["sfreq"])
                n_times = int(raw.n_times)
                duration = float(n_times / sfreq) if sfreq > 0 else 0.0
                ch_names = list(raw.ch_names)
                meas_date = raw.info.get("meas_date")
                meas_str = meas_date.isoformat() if meas_date is not None else ""
            finally:
                raw.close()

            unique_sfreqs = sorted(set(hdr["channel_sfreqs"]))
            row.update({
                "duration_sec": round(duration, 3),
                "sampling_frequency_hz": sfreq,
                "all_channels_same_sfreq": len(unique_sfreqs) == 1,
                "n_channels": len(ch_names),
                "n_samples": n_times,
                "channel_names": json.dumps(ch_names),
                "edf_start_date": hdr["edf_start_date"],
                "edf_start_time": hdr["edf_start_time"],
                "meas_date_utc": meas_str,
            })
        except Exception as exc:
            row["header_read_status"] = "ERROR"
            row["header_error"] = f"{type(exc).__name__}: {exc}"

        rows.append(row)

    # Also record expected EDFs from RECORDS that are missing on disk
    records_file = RAW_DIR / "RECORDS"
    present_rels = {r["relative_path"] for r in rows}
    if records_file.exists():
        for line in records_file.read_text(encoding="utf-8", errors="ignore").splitlines():
            rel = line.strip()
            if rel and rel not in present_rels:
                p = Path(rel)
                rows.append({
                    "patient_id": p.parent.name,
                    "recording_id": p.stem,
                    "filename": p.name,
                    "relative_path": rel,
                    "file_size_bytes": 0,
                    "checksum_status": checksums.get(rel, "MISSING"),
                    "duration_sec": "",
                    "sampling_frequency_hz": "",
                    "all_channels_same_sfreq": "",
                    "n_channels": "",
                    "n_samples": "",
                    "channel_names": "",
                    "edf_start_date": "",
                    "edf_start_time": "",
                    "meas_date_utc": "",
                    "annotation_filename": "",
                    "annotation_available": False,
                    "annotation_parse_status": "MISSING_EDF",
                    "header_read_status": "MISSING_FILE",
                    "header_error": "Listed in RECORDS but absent on disk",
                })

    fieldnames = list(rows[0].keys())
    with open(OUT_CSV, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(sorted(rows, key=lambda r: (r["patient_id"], r["filename"])))

    ok = sum(1 for r in rows if r["header_read_status"] == "OK")
    missing = sum(1 for r in rows if r["header_read_status"] == "MISSING_FILE")
    err = sum(1 for r in rows if r["header_read_status"] == "ERROR")
    total_hours = sum(float(r["duration_sec"]) for r in rows if r["duration_sec"] != "") / 3600.0
    print("=== SIENA RECORDING INVENTORY ===")
    print(f"Total entries: {len(rows)} | Header OK: {ok} | Errors: {err} | Missing: {missing}")
    print(f"Total recording duration: {total_hours:.2f} hours ({total_hours * 60:.1f} min)")
    print(f"Written: {OUT_CSV}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
