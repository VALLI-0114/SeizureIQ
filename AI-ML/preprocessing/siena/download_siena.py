"""Resumable downloader for the official Siena Scalp EEG Database (v1.0.0).

Source:
    https://physionet.org/files/siena-scalp-eeg/1.0.0/
    DOI: 10.13026/5d4a-j060
    License: CC BY 4.0

Features:
    - Downloads official metadata first (SHA256SUMS.txt, RECORDS, subject_info.csv, LICENSE.txt).
    - Resumes incomplete .part files via HTTP Range requests.
    - Preserves original patient folder hierarchy and filenames under AI-ML/datasets/siena/raw/.
    - Verifies SHA-256 checksums before moving .part -> final filename.
    - Skips already-present files whose SHA-256 matches SHA256SUMS.txt.
    - Writes AI-ML/datasets/siena/metadata/siena_download_log.csv and siena_dataset_provenance.md.
    - Does NOT silently switch to any modified third-party source.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import csv
import hashlib
import http.client
import logging
import shutil
import ssl
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

BASE_URL = "https://physionet.org/files/siena-scalp-eeg/1.0.0/"
AWS_MIRROR_URL = "https://physionet-open.s3.amazonaws.com/siena-scalp-eeg/1.0.0/"

REPO_ROOT = Path(__file__).resolve().parents[3]
SIENA_ROOT = REPO_ROOT / "AI-ML" / "datasets" / "siena"
RAW_DIR = SIENA_ROOT / "raw"
META_DIR = SIENA_ROOT / "metadata"
DOC_DIR = REPO_ROOT / "Documentation" / "dataset-preparation" / "siena"

LOG_FILE = META_DIR / "siena_download.log"
DOWNLOAD_LOG_CSV = META_DIR / "siena_download_log.csv"

CORE_METADATA_FILES = [
    "SHA256SUMS.txt",
    "RECORDS",
    "subject_info.csv",
    "LICENSE.txt",
]

CHUNK_SIZE = 512 * 1024  # 512 KB streaming chunks
REQUIRED_FREE_GB = 35.0  # Raw ~20.3 GB + peak temp + compressed outputs


def setup_logging() -> logging.Logger:
    META_DIR.mkdir(parents=True, exist_ok=True)
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("siena_downloader")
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


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            chunk = f.read(1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest().lower()


def parse_sha256sums(sha_file: Path) -> dict[str, str]:
    manifest: dict[str, str] = {}
    for line in sha_file.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = line.strip()
        if not line:
            continue
        parts = line.split(maxsplit=1)
        if len(parts) == 2:
            digest, rel_path = parts[0].strip().lower(), parts[1].strip().lstrip("./")
            manifest[rel_path] = digest
    return manifest


def download_single(
    rel_path: str,
    expected_sha256: str | None,
    base_url: str,
    retries: int = 6,
    timeout: int = 120,
    verify_existing: bool = True,
) -> dict:
    """Download a single relative path with HTTP Range resume and SHA-256 verification."""
    url = base_url.rstrip("/") + "/" + rel_path.lstrip("/")
    dest = RAW_DIR / rel_path
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp_dest = dest.with_name(dest.name + ".part")
    started = datetime.now(timezone.utc).isoformat()
    t0 = time.perf_counter()

    # Preserve valid completed files
    if dest.exists() and dest.stat().st_size > 0:
        if expected_sha256 and verify_existing:
            actual_sha = sha256_file(dest)
            if actual_sha == expected_sha256:
                return {
                    "relative_path": rel_path,
                    "source_url": url,
                    "expected_sha256": expected_sha256,
                    "actual_sha256": actual_sha,
                    "file_size_bytes": dest.stat().st_size,
                    "download_status": "SKIPPED_VALID",
                    "verification_result": "PASS",
                    "attempts": 0,
                    "elapsed_sec": round(time.perf_counter() - t0, 2),
                    "timestamp_utc": started,
                    "failure_reason": "",
                }
            # Corrupted existing file: re-download cleanly
            dest.unlink(missing_ok=True)
        elif not expected_sha256 or not verify_existing:
            return {
                "relative_path": rel_path,
                "source_url": url,
                "expected_sha256": expected_sha256 or "",
                "actual_sha256": "" if (expected_sha256 and not verify_existing) else sha256_file(dest),
                "file_size_bytes": dest.stat().st_size,
                "download_status": "SKIPPED_PRESENT",
                "verification_result": "SKIPPED_HASH" if (expected_sha256 and not verify_existing) else "NO_EXPECTED_HASH",
                "attempts": 0,
                "elapsed_sec": round(time.perf_counter() - t0, 2),
                "timestamp_utc": started,
                "failure_reason": "",
            }

    last_err = ""
    attempts = 0
    for attempt in range(1, retries + 1):
        attempts = attempt
        try:
            existing_bytes = tmp_dest.stat().st_size if tmp_dest.exists() else 0
            headers = {"User-Agent": "SeizureIQ-Siena-Downloader/1.0"}
            if existing_bytes > 0:
                headers["Range"] = f"bytes={existing_bytes}-"

            req = urllib.request.Request(url, headers=headers)
            try:
                with urllib.request.urlopen(req, timeout=timeout) as resp:
                    status_code = getattr(resp, "status", 200)
                    mode = "ab" if (status_code == 206 and existing_bytes > 0) else "wb"
                    with open(tmp_dest, mode) as f:
                        while True:
                            chunk = resp.read(CHUNK_SIZE)
                            if not chunk:
                                break
                            f.write(chunk)
            except urllib.error.HTTPError as http_err:
                if http_err.code == 416 and tmp_dest.exists():
                    # Already downloaded completely; verify checksum below
                    pass
                else:
                    raise

            actual_sha = sha256_file(tmp_dest)
            if expected_sha256 and actual_sha != expected_sha256:
                tmp_dest.unlink(missing_ok=True)
                raise ValueError(
                    f"SHA256 mismatch: expected {expected_sha256[:12]}..., got {actual_sha[:12]}..."
                )

            tmp_dest.replace(dest)
            return {
                "relative_path": rel_path,
                "source_url": url,
                "expected_sha256": expected_sha256 or "",
                "actual_sha256": actual_sha,
                "file_size_bytes": dest.stat().st_size,
                "download_status": "DOWNLOADED",
                "verification_result": "PASS" if expected_sha256 else "NO_EXPECTED_HASH",
                "attempts": attempts,
                "elapsed_sec": round(time.perf_counter() - t0, 2),
                "timestamp_utc": started,
                "failure_reason": "",
            }

        except (
            urllib.error.URLError,
            urllib.error.HTTPError,
            http.client.HTTPException,
            ssl.SSLError,
            TimeoutError,
            OSError,
            ValueError,
        ) as exc:
            last_err = f"{type(exc).__name__}: {exc}"
            if attempt < retries:
                time.sleep(min(45, 2 ** attempt))

    return {
        "relative_path": rel_path,
        "source_url": url,
        "expected_sha256": expected_sha256 or "",
        "actual_sha256": "",
        "file_size_bytes": tmp_dest.stat().st_size if tmp_dest.exists() else 0,
        "download_status": "FAILED",
        "verification_result": "FAIL",
        "attempts": attempts,
        "elapsed_sec": round(time.perf_counter() - t0, 2),
        "timestamp_utc": started,
        "failure_reason": last_err,
    }


def write_download_log(rows: list[dict]) -> None:
    fieldnames = [
        "relative_path",
        "source_url",
        "expected_sha256",
        "actual_sha256",
        "file_size_bytes",
        "download_status",
        "verification_result",
        "attempts",
        "elapsed_sec",
        "timestamp_utc",
        "failure_reason",
    ]
    rows_sorted = sorted(rows, key=lambda r: r["relative_path"])
    with open(DOWNLOAD_LOG_CSV, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows_sorted)


def write_provenance_doc(base_url: str, rows: list[dict]) -> None:
    access_date = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    total_files = len(rows)
    ok_files = sum(1 for r in rows if r["verification_result"] in ("PASS", "NO_EXPECTED_HASH") and r["download_status"] != "FAILED")
    failed_files = sum(1 for r in rows if r["download_status"] == "FAILED")
    total_bytes = sum(int(r["file_size_bytes"] or 0) for r in rows if r["download_status"] != "FAILED")
    edf_count = sum(1 for r in rows if r["relative_path"].lower().endswith(".edf") and r["download_status"] != "FAILED")
    txt_count = sum(1 for r in rows if r["relative_path"].lower().endswith(".txt") and r["download_status"] != "FAILED")

    content = f"""# Siena Scalp EEG Database — Dataset Provenance

## 1. Official Source
- **Dataset Name:** Siena Scalp EEG Database
- **Version:** 1.0.0
- **Official Landing Page:** https://physionet.org/content/siena-scalp-eeg/1.0.0/
- **Download Endpoint Used:** {base_url}
- **Official Checksum File:** https://physionet.org/files/siena-scalp-eeg/1.0.0/SHA256SUMS.txt
- **DOI:** `10.13026/5d4a-j060`
- **License:** Creative Commons Attribution 4.0 International (CC BY 4.0)
- **Access Timestamp:** {access_date}

## 2. Official Citation
- Detti, P. (2020). *Siena Scalp EEG Database* (version 1.0.0). PhysioNet. https://doi.org/10.13026/5d4a-j060
- Detti, P., Vatti, G., & Zabalo Manrique de Lara, G. (2020). EEG Synchronization Analysis for Seizure Prediction: A Study on Data of Noninvasive Recordings. *Processes*, 8(7), 846. https://doi.org/10.3390/pr8070846
- Goldberger, A., Amaral, L., Glass, L., Hausdorff, J., Ivanov, P. C., Mark, R., ... & Stanley, H. E. (2000). PhysioBank, PhysioToolkit, and PhysioNet: Components of a new research resource for complex physiologic signals. *Circulation*, 101(23), e215–e220.

## 3. Local Download Summary
- **Local Raw Directory:** `AI-ML/datasets/siena/raw/`
- **Total Files Tracked in Run:** {total_files}
- **Successfully Present / Verified:** {ok_files}
- **Failed Downloads:** {failed_files}
- **EDF Files Present:** {edf_count}
- **TXT Files Present:** {txt_count}
- **Total Verified Size:** {total_bytes / (1024 ** 3):.2f} GiB ({total_bytes / (1000 ** 3):.2f} GB)
"""
    (META_DIR / "siena_dataset_provenance.md").write_text(content, encoding="utf-8")
    DOC_DIR.mkdir(parents=True, exist_ok=True)
    (DOC_DIR / "dataset_provenance.md").write_text(content, encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Download official Siena Scalp EEG Database v1.0.0")
    parser.add_argument("--source", choices=["physionet", "aws"], default="physionet",
                        help="Official download source (default: physionet)")
    parser.add_argument("--metadata-only", action="store_true",
                        help="Only download core metadata and Seizures-list TXT files")
    parser.add_argument("--patients", nargs="*", default=None,
                        help="Optional subset of patient folder names (e.g., PN00 PN01)")
    parser.add_argument("--max-workers", type=int, default=4,
                        help="Concurrent download workers (default: 4)")
    parser.add_argument("--skip-existing-hash", action="store_true",
                        help="Skip re-hashing already downloaded files (use verify_siena.py separately)")
    parser.add_argument("--skip-disk-check", action="store_true",
                        help="Skip minimum free disk space check")
    args = parser.parse_args()

    logger = setup_logging()
    base_url = BASE_URL if args.source == "physionet" else AWS_MIRROR_URL

    # Disk space check
    usage = shutil.disk_usage(RAW_DIR)
    free_gb = usage.free / (1024 ** 3)
    logger.info(f"Target directory: {RAW_DIR} | Free space: {free_gb:.2f} GiB")
    if not args.skip_disk_check and not args.metadata_only and free_gb < REQUIRED_FREE_GB:
        logger.error(f"Insufficient free space ({free_gb:.2f} GiB < {REQUIRED_FREE_GB:.1f} GiB). Aborting.")
        return 2

    # 1. Fetch core metadata files first
    all_rows: dict[str, dict] = {}
    for meta in CORE_METADATA_FILES:
        res = download_single(meta, expected_sha256=None, base_url=base_url, verify_existing=False)
        all_rows[meta] = res
        logger.info(f"[meta] {meta}: {res['download_status']} ({res['file_size_bytes']} bytes) {res['failure_reason']}")

    sha_file = RAW_DIR / "SHA256SUMS.txt"
    if not sha_file.exists():
        logger.error("SHA256SUMS.txt could not be downloaded; aborting.")
        write_download_log(list(all_rows.values()))
        write_provenance_doc(base_url, list(all_rows.values()))
        return 1

    manifest = parse_sha256sums(sha_file)
    logger.info(f"Official SHA256SUMS.txt lists {len(manifest)} files.")

    # Load previous log entries to preserve history for untouched files on partial runs
    if DOWNLOAD_LOG_CSV.exists():
        with open(DOWNLOAD_LOG_CSV, "r", encoding="utf-8") as f:
            for prev in csv.DictReader(f):
                rp = prev["relative_path"]
                if rp not in all_rows:
                    all_rows[rp] = prev

    # Filter targets
    targets: list[tuple[str, str]] = []
    for rel, expected in manifest.items():
        if args.metadata_only:
            if rel in CORE_METADATA_FILES or rel.lower().endswith(".txt") or rel.lower().endswith(".csv"):
                targets.append((rel, expected))
            continue
        if args.patients:
            first = rel.split("/", 1)[0]
            if "/" in rel and first not in args.patients:
                continue
        targets.append((rel, expected))

    logger.info(f"Queued {len(targets)} files from {base_url} (workers={args.max_workers}).")

    downloaded = 0
    skipped = 0
    failed = 0
    bytes_done = 0

    with concurrent.futures.ThreadPoolExecutor(max_workers=args.max_workers) as ex:
        futures = {
            ex.submit(
                download_single,
                rel,
                expected,
                base_url,
                verify_existing=not args.skip_existing_hash,
            ): rel
            for rel, expected in targets
        }
        for idx, fut in enumerate(concurrent.futures.as_completed(futures), start=1):
            res = fut.result()
            all_rows[res["relative_path"]] = res
            if res["download_status"] == "DOWNLOADED":
                downloaded += 1
                bytes_done += int(res["file_size_bytes"])
                logger.info(
                    f"[{idx}/{len(targets)}] DOWNLOADED {res['relative_path']} "
                    f"({res['file_size_bytes'] / (1024**2):.2f} MiB, {res['elapsed_sec']:.1f}s)"
                )
            elif res["download_status"].startswith("SKIPPED"):
                skipped += 1
                bytes_done += int(res["file_size_bytes"])
            else:
                failed += 1
                logger.error(f"[{idx}/{len(targets)}] FAILED {res['relative_path']}: {res['failure_reason']}")

            if idx % 5 == 0 or idx == len(targets):
                write_download_log(list(all_rows.values()))

    write_download_log(list(all_rows.values()))
    write_provenance_doc(base_url, list(all_rows.values()))

    logger.info(
        f"=== DOWNLOAD SUMMARY === total_targets={len(targets)} "
        f"downloaded={downloaded} skipped={skipped} failed={failed} "
        f"bytes_gb={bytes_done / (1024**3):.2f} GiB"
    )
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
