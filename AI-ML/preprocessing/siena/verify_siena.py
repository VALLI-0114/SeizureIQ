"""Verify all downloaded Siena Scalp EEG v1.0.0 files against official SHA256SUMS.txt.

Outputs:
    AI-ML/datasets/siena/metadata/siena_checksum_verification.csv
"""

from __future__ import annotations

import argparse
import csv
import hashlib
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
RAW_DIR = REPO_ROOT / "AI-ML" / "datasets" / "siena" / "raw"
META_DIR = REPO_ROOT / "AI-ML" / "datasets" / "siena" / "metadata"
OUT_CSV = META_DIR / "siena_checksum_verification.csv"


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
            manifest[parts[1].strip().lstrip("./")] = parts[0].strip().lower()
    return manifest


def load_download_statuses() -> dict[str, str]:
    dl_log = META_DIR / "siena_download_log.csv"
    statuses: dict[str, str] = {}
    if dl_log.exists():
        with open(dl_log, "r", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                statuses[row["relative_path"]] = row.get("download_status", "")
    return statuses


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify Siena files against SHA256SUMS.txt")
    parser.add_argument("--edf-only", action="store_true", help="Verify only EDF files")
    parser.add_argument("--strict", action="store_true", help="Return non-zero if any file is missing or corrupt")
    args = parser.parse_args()

    sha_file = RAW_DIR / "SHA256SUMS.txt"
    if not sha_file.exists():
        print(f"ERROR: Missing {sha_file}")
        return 1

    manifest = parse_sha256sums(sha_file)
    dl_statuses = load_download_statuses()
    META_DIR.mkdir(parents=True, exist_ok=True)

    rows: list[dict] = []
    counts = {"PASS": 0, "MISMATCH": 0, "MISSING": 0, "INCOMPLETE_PART": 0}

    for rel, expected in sorted(manifest.items()):
        if args.edf_only and not rel.lower().endswith(".edf"):
            continue
        path = RAW_DIR / rel
        part_path = path.with_name(path.name + ".part")
        if path.is_file():
            size = path.stat().st_size
            actual = sha256_file(path)
            if actual == expected:
                status = "PASS"
                reason = ""
            else:
                status = "MISMATCH"
                reason = "SHA-256 digest mismatch (corrupted or truncated file)"
        elif part_path.is_file():
            size = part_path.stat().st_size
            actual = ""
            status = "INCOMPLETE_PART"
            reason = "Incomplete .part file present; download not finalized"
        else:
            size = 0
            actual = ""
            status = "MISSING"
            reason = "File not present locally"

        counts[status] += 1
        rows.append({
            "relative_path": rel,
            "expected_sha256": expected,
            "actual_sha256": actual,
            "file_size_bytes": size,
            "verification_result": status,
            "download_status": dl_statuses.get(rel, "UNKNOWN"),
            "failure_reason": reason,
        })

    # Also detect unexpected extra files not listed in SHA256SUMS.txt (excluding SHA256SUMS.txt itself)
    extra_files = []
    for p in sorted(RAW_DIR.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(RAW_DIR).as_posix()
        if rel == "SHA256SUMS.txt" or rel.endswith(".part"):
            continue
        if rel not in manifest:
            extra_files.append(rel)

    fieldnames = [
        "relative_path",
        "expected_sha256",
        "actual_sha256",
        "file_size_bytes",
        "verification_result",
        "download_status",
        "failure_reason",
    ]
    with open(OUT_CSV, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    total_gib = sum(r["file_size_bytes"] for r in rows if r["verification_result"] == "PASS") / (1024 ** 3)
    print("=== SIENA CHECKSUM VERIFICATION ===")
    print(f"Expected files checked: {len(rows)}")
    print(f"PASS: {counts['PASS']} | MISMATCH: {counts['MISMATCH']} | MISSING: {counts['MISSING']} | INCOMPLETE_PART: {counts['INCOMPLETE_PART']}")
    print(f"Verified size: {total_gib:.2f} GiB")
    if extra_files:
        print(f"Unlisted extra files in raw/: {extra_files}")
    print(f"Report written to: {OUT_CSV}")

    if args.strict and (counts["MISMATCH"] > 0 or counts["MISSING"] > 0 or counts["INCOMPLETE_PART"] > 0):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
