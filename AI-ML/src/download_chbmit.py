"""Resumable downloader and SHA256 verifier for CHB-MIT Scalp EEG Database (v1.0.0).

Downloads all records and metadata files from:
https://physionet.org/files/chbmit/1.0.0/
into AI-ML/datasets/raw/chbmit-1.0.0/, preserving valid completed files,
resuming incomplete .part files via HTTP Range requests, and verifying SHA256 checksums.
"""

from __future__ import annotations

import concurrent.futures
import hashlib
import http.client
import logging
import ssl
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

BASE_URL = "https://physionet.org/files/chbmit/1.0.0/"
TARGET_DIR = Path(__file__).resolve().parents[1] / "datasets" / "raw" / "chbmit-1.0.0"
LOG_FILE = TARGET_DIR / "download.log"

METADATA_FILES = [
    "RECORDS",
    "RECORDS-WITH-SEIZURES",
    "SUBJECT-INFO",
    "SHA256SUMS.txt",
    "ANNOTATORS",
]

CHUNK_SIZE = 256 * 1024  # 256 KB streaming chunks


def setup_logging() -> logging.Logger:
    TARGET_DIR.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("chbmit_downloader")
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
    """Compute SHA256 hex digest of a file in streaming chunks."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            chunk = f.read(1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest().lower()


def download_metadata(rel_path: str, logger: logging.Logger, retries: int = 5) -> bool:
    """Download a top-level metadata file."""
    url = BASE_URL + rel_path.lstrip("/")
    dest = TARGET_DIR / rel_path
    dest.parent.mkdir(parents=True, exist_ok=True)

    for attempt in range(1, retries + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "SeizureIQ-Downloader/2.0"})
            with urllib.request.urlopen(req, timeout=60) as resp:
                tmp_dest = dest.with_suffix(dest.suffix + ".part")
                with open(tmp_dest, "wb") as f:
                    while True:
                        chunk = resp.read(CHUNK_SIZE)
                        if not chunk:
                            break
                        f.write(chunk)
                tmp_dest.replace(dest)
                return True
        except (urllib.error.URLError, http.client.HTTPException, ssl.SSLError, TimeoutError, OSError) as exc:
            if attempt == retries:
                logger.error(f"[meta] {rel_path}: failed after {retries} attempts: {exc}")
                return False
            time.sleep(min(30, 2 ** attempt))
    return False


def download_and_verify(
    rel_path: str,
    expected_sha256: str | None,
    logger: logging.Logger,
    retries: int = 6,
) -> tuple[str, str]:
    """Download a single file with HTTP Range resume and SHA256 verification."""
    url = BASE_URL + rel_path.lstrip("/")
    dest = TARGET_DIR / rel_path
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp_dest = dest.with_name(dest.name + ".part")

    # 1. Preserve already-completed valid files
    if dest.exists():
        if expected_sha256:
            if sha256_file(dest) == expected_sha256:
                return rel_path, "skipped"
            logger.warning(f"Checksum mismatch on existing {rel_path}; re-downloading.")
        else:
            return rel_path, "skipped"

    # 2. Download or resume .part file
    for attempt in range(1, retries + 1):
        try:
            existing_bytes = tmp_dest.stat().st_size if tmp_dest.exists() else 0
            headers = {"User-Agent": "SeizureIQ-Downloader/2.0"}
            if existing_bytes > 0:
                headers["Range"] = f"bytes={existing_bytes}-"

            req = urllib.request.Request(url, headers=headers)
            try:
                with urllib.request.urlopen(req, timeout=90) as resp:
                    status_code = getattr(resp, "status", 200)
                    if status_code == 206 and existing_bytes > 0:
                        mode = "ab"
                    else:
                        mode = "wb"

                    with open(tmp_dest, mode) as f:
                        while True:
                            chunk = resp.read(CHUNK_SIZE)
                            if not chunk:
                                break
                            f.write(chunk)
            except urllib.error.HTTPError as http_err:
                if http_err.code == 416 and tmp_dest.exists():
                    # Range Not Satisfiable: .part may already be complete
                    pass
                else:
                    raise

            # Verify SHA256 before renaming .part -> final
            if expected_sha256:
                actual_sha = sha256_file(tmp_dest)
                if actual_sha != expected_sha256:
                    tmp_dest.unlink(missing_ok=True)
                    raise ValueError(
                        f"SHA256 mismatch (expected {expected_sha256[:12]}..., got {actual_sha[:12]}...)"
                    )

            tmp_dest.replace(dest)
            return rel_path, "downloaded"

        except (
            urllib.error.URLError,
            urllib.error.HTTPError,
            http.client.HTTPException,
            ssl.SSLError,
            TimeoutError,
            OSError,
            ValueError,
        ) as exc:
            if attempt == retries:
                return rel_path, f"failed: {exc}"
            backoff = min(60, 2 ** attempt)
            time.sleep(backoff)

    return rel_path, "failed: unknown error"


def parse_sha256sums(sha_file: Path) -> dict[str, str]:
    """Parse SHA256SUMS.txt into {relative_path: expected_sha256_lowercase}."""
    manifest: dict[str, str] = {}
    for line in sha_file.read_text(encoding="utf-8", errors="ignore").splitlines():
        parts = line.strip().split(maxsplit=1)
        if len(parts) == 2:
            digest, rel_path = parts[0].strip().lower(), parts[1].strip()
            manifest[rel_path] = digest
    return manifest


def main() -> int:
    logger = setup_logging()
    logger.info(f"Starting/resuming CHB-MIT 1.0.0 download into {TARGET_DIR}")

    for meta in METADATA_FILES:
        dest = TARGET_DIR / meta
        if not dest.exists():
            ok = download_metadata(meta, logger)
            logger.info(f"[meta] {meta}: {'downloaded' if ok else 'failed'}")
        else:
            logger.info(f"[meta] {meta}: skipped (already present)")

    sha_file = TARGET_DIR / "SHA256SUMS.txt"
    if not sha_file.exists():
        logger.error("SHA256SUMS.txt not found; cannot enumerate dataset files.")
        return 1

    manifest = parse_sha256sums(sha_file)
    all_files = list(manifest.keys())
    logger.info(f"Manifest contains {len(all_files)} expected files.")

    downloaded = 0
    skipped = 0
    failed = 0

    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as executor:
        futures = {
            executor.submit(download_and_verify, rel, manifest[rel], logger): rel
            for rel in all_files
        }
        for idx, future in enumerate(concurrent.futures.as_completed(futures), start=1):
            rel, status = future.result()
            if status == "downloaded":
                downloaded += 1
            elif status == "skipped":
                skipped += 1
            else:
                failed += 1
                logger.error(f"{rel}: {status}")

            if idx % 25 == 0 or idx == len(all_files):
                logger.info(
                    f"Progress: {idx}/{len(all_files)} | "
                    f"downloaded={downloaded}, skipped={skipped}, failed={failed}"
                )

    # Final verification summary
    all_disk_files = [p for p in TARGET_DIR.rglob("*") if p.is_file() and p.name != "download.log"]
    edf_files = [p for p in all_disk_files if p.suffix == ".edf"]
    part_files = [p for p in all_disk_files if p.name.endswith(".part")]
    total_gb = sum(p.stat().st_size for p in all_disk_files) / (1024 ** 3)

    logger.info("=== FINAL SUMMARY ===")
    logger.info(f"Total expected files (SHA256SUMS.txt): {len(all_files)}")
    logger.info(f"Downloaded this run: {downloaded}")
    logger.info(f"Skipped (already valid): {skipped}")
    logger.info(f"Failed this run: {failed}")
    logger.info(f"Total EDF files on disk: {len(edf_files)}")
    logger.info(f"Incomplete .part files on disk: {len(part_files)}")
    logger.info(f"Total dataset size on disk: {total_gb:.2f} GB")

    return 0 if failed == 0 and len(part_files) == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
