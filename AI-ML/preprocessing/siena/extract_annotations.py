"""Phase 2, Task 2.2: Parse and validate official Siena Seizures-list-PNxx.txt files.

Handles documented real-world quirks in PhysioNet Siena Scalp EEG v1.0.0 WITHOUT
fabricating or silently discarding annotations:
    - `PN00-3.edf`: seizure end `19.29.29` beyond reg end `18.57.13` -> MANUAL_REVIEW
    - `PN01`: `PN01.edf` mapped transparently to `PN01-1.edf` (flagged TYPO_FILENAME_ALIAS)
    - `PN06`: `PNO6-1/2/4.edf` (letter O vs digit 0) mapped transparently (flagged)
    - `PN10-2.edf`: `11.41.04 opure 11.40.43` -> AMBIGUOUS / MANUAL_REVIEW
    - `PN10-3.edf`: clinical vs electric dual onset -> AMBIGUOUS / MANUAL_REVIEW
    - `PN10-7.8.9.edf`: `Registration start time:1 6.49.25` -> whitespace normalized
    - `PN11-1.edf`: `PN11-.edf` mapped transparently to `PN11-1.edf` (flagged)
    - `PN12-1.2.edf`: Seizure 2 inherits registration start/end from Seizure 1 block
    - `PN12-4.edf`: present in RECORDS/SHA256SUMS, ABSENT from Seizures-list-PN12.txt ->
      explicitly marked `ANNOTATION_MISSING_FOR_RECORDING` (NEVER seizure-free!)
    - Midnight rollovers (PN01, PN03, PN06-2, PN07, PN14-3, PN16-2)

Outputs:
    AI-ML/datasets/siena/metadata/siena_annotations.csv
    AI-ML/datasets/siena/metadata/siena_annotation_review.csv
    AI-ML/reports/siena/siena_annotation_validation_report.md
    Documentation/dataset-preparation/siena/annotation_policy.md
"""

from __future__ import annotations

import csv
import re
from collections import defaultdict
from pathlib import Path

from annotation_labeler import (
    clock_offset_from_start,
    compute_recording_duration_from_clock,
    parse_hms_timestamp,
)

REPO_ROOT = Path(__file__).resolve().parents[3]
RAW_DIR = REPO_ROOT / "AI-ML" / "datasets" / "siena" / "raw"
META_DIR = REPO_ROOT / "AI-ML" / "datasets" / "siena" / "metadata"
REPORT_DIR = REPO_ROOT / "AI-ML" / "reports" / "siena"
DOC_DIR = REPO_ROOT / "Documentation" / "dataset-preparation" / "siena"

INVENTORY_CSV = META_DIR / "siena_recording_inventory.csv"
OUT_ANNS_CSV = META_DIR / "siena_annotations.csv"
OUT_REVIEW_CSV = META_DIR / "siena_annotation_review.csv"
OUT_REPORT_MD = REPORT_DIR / "siena_annotation_validation_report.md"


def _resolve_filename(raw_fn: str, patient_id: str, patient_edfs: list[str]) -> tuple[str, str]:
    """Resolve annotation filename against actual EDF files on disk.

    Returns (resolved_filename, note). Never silently guesses across ambiguous files.
    """
    fn = raw_fn.strip()
    if fn in patient_edfs:
        return fn, ""

    # Normalize letter 'O' -> digit '0' in PN06 (`PNO6-1.edf` -> `PN06-1.edf`)
    fixed_o = re.sub(r"^PNO(\d)", r"PN0\1", fn, flags=re.IGNORECASE)
    if fixed_o in patient_edfs:
        return fixed_o, f"FILENAME_TYPO_O_VS_0: '{fn}' -> '{fixed_o}'"

    # Single-EDF patient alias: e.g., PN01.edf -> PN01-1.edf, PN11-.edf -> PN11-1.edf
    if len(patient_edfs) == 1:
        only = patient_edfs[0]
        if fn.lower() in (f"{patient_id.lower()}.edf", f"{patient_id.lower()}-.edf"):
            return only, f"FILENAME_ALIAS_SINGLE_EDF: '{fn}' -> '{only}'"

    return fn, f"UNRESOLVED_FILENAME: '{fn}' not in {patient_edfs}"


def parse_seizures_list(txt_path: Path, patient_id: str, patient_edfs: list[str]) -> tuple[list[dict], list[str]]:
    """Parse one `Seizures-list-PNxx.txt` file into raw seizure event dicts."""
    text = txt_path.read_text(encoding="utf-8", errors="replace")
    lines = [ln.strip() for ln in text.splitlines()]

    events: list[dict] = []
    channels_declared: list[str] = []

    current_file_raw = ""
    current_reg_start = ""
    current_reg_end = ""
    file_reg_times: dict[str, tuple[str, str]] = {}

    cur: dict | None = None

    def flush_cur():
        nonlocal cur
        if cur is not None:
            events.append(cur)
            cur = None

    for ln in lines:
        if not ln:
            continue

        # Channel declarations
        m_ch = re.match(r"^Channel\s+(\d+)\s*:\s*(.+)$", ln, re.IGNORECASE)
        if m_ch:
            channels_declared.append(f"{m_ch.group(1)}:{m_ch.group(2).strip()}")
            continue

        # File-level header (used by PN01 where File name + Registration appear BEFORE Seizure n 1)
        m_fn = re.match(r"^File\s*name\s*:\s*(.+)$", ln, re.IGNORECASE)
        if m_fn:
            fn_val = m_fn.group(1).strip()
            if cur is not None and cur.get("raw_filename"):
                # Unexpected second filename inside same block
                pass
            if cur is not None:
                cur["raw_filename"] = fn_val
            current_file_raw = fn_val
            continue

        m_rs = re.match(r"^Registration\s+start\s+time\s*:\s*(.+)$", ln, re.IGNORECASE)
        if m_rs:
            val = m_rs.group(1).strip()
            if cur is not None:
                cur["reg_start_raw"] = val
            current_reg_start = val
            if current_file_raw:
                prev_e = file_reg_times.get(current_file_raw, ("", ""))[1]
                file_reg_times[current_file_raw] = (val, prev_e)
            continue

        m_re = re.match(r"^Registration\s+end\s+time\s*:\s*(.+)$", ln, re.IGNORECASE)
        if m_re:
            val = m_re.group(1).strip()
            if cur is not None:
                cur["reg_end_raw"] = val
            current_reg_end = val
            if current_file_raw:
                prev_s = file_reg_times.get(current_file_raw, ("", ""))[0]
                file_reg_times[current_file_raw] = (prev_s, val)
            continue

        # Seizure block start ("Seizure n 1", "Seizure n1", "Seizure n 3 (seizure B2):")
        m_sz = re.match(r"^Seizure\s+n\s*(\d+)(.*)$", ln, re.IGNORECASE)
        if m_sz:
            flush_cur()
            sz_num = int(m_sz.group(1))
            sz_label = m_sz.group(2).strip(" :")
            cur = {
                "patient_id": patient_id,
                "annotation_source": txt_path.resolve().relative_to(RAW_DIR.resolve()).as_posix(),
                "seizure_id": f"{patient_id}_SZ{sz_num}",
                "seizure_number": sz_num,
                "seizure_label_note": sz_label,
                "raw_filename": current_file_raw if patient_id == "PN01" else "",
                "reg_start_raw": current_reg_start if patient_id == "PN01" else "",
                "reg_end_raw": current_reg_end if patient_id == "PN01" else "",
                "sz_start_raw": "",
                "sz_end_raw": "",
                "extra_notes": "",
            }
            continue

        # Seizure start / end times
        m_ss = re.match(r"^(?:Seizure\s+)?start\s+time\s*:\s*(.+)$", ln, re.IGNORECASE)
        if m_ss and cur is not None:
            cur["sz_start_raw"] = m_ss.group(1).strip()
            continue

        m_se = re.match(r"^(?:Seizure\s+)?end\s+time\s*:\s*(.+)$", ln, re.IGNORECASE)
        if m_se and cur is not None:
            cur["sz_end_raw"] = m_se.group(1).strip()
            continue

        # Optional electrode metadata line
        if cur is not None and ln.lower().startswith("electrodes"):
            cur["extra_notes"] = (cur["extra_notes"] + " | " + ln).strip(" |")

    flush_cur()

    # Backfill inherited registration times (e.g., PN12-1.2.edf Seizure 2) and resolve filenames
    for ev in events:
        raw_fn = ev["raw_filename"]
        if raw_fn and (not ev["reg_start_raw"] or not ev["reg_end_raw"]):
            rs, re_ = file_reg_times.get(raw_fn, ("", ""))
            if not ev["reg_start_raw"] and rs:
                ev["reg_start_raw"] = rs
                ev["extra_notes"] = (ev["extra_notes"] + " | INHERITED_REG_START").strip(" |")
            if not ev["reg_end_raw"] and re_:
                ev["reg_end_raw"] = re_
                ev["extra_notes"] = (ev["extra_notes"] + " | INHERITED_REG_END").strip(" |")
        elif ev["reg_start_raw"] and ev["reg_end_raw"] and raw_fn:
            file_reg_times[raw_fn] = (ev["reg_start_raw"], ev["reg_end_raw"])

        resolved, fn_note = _resolve_filename(raw_fn, patient_id, patient_edfs)
        ev["recording_filename"] = resolved
        if fn_note:
            ev["extra_notes"] = (ev["extra_notes"] + " | " + fn_note).strip(" |")

    return events, channels_declared


def main() -> int:
    if not INVENTORY_CSV.exists():
        print(f"ERROR: Missing inventory {INVENTORY_CSV}. Run build_inventory.py first.")
        return 1

    META_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    DOC_DIR.mkdir(parents=True, exist_ok=True)

    # Load inventory
    inv_rows: list[dict] = []
    by_patient_edfs: dict[str, list[str]] = defaultdict(list)
    inv_lookup: dict[tuple[str, str], dict] = {}
    with open(INVENTORY_CSV, "r", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            inv_rows.append(r)
            by_patient_edfs[r["patient_id"]].append(r["filename"])
            inv_lookup[(r["patient_id"], r["filename"])] = r

    # Parse all patient annotation files
    all_events: list[dict] = []
    ann_files_found: set[str] = set()
    for pid in sorted(by_patient_edfs.keys()):
        txt_path = RAW_DIR / pid / f"Seizures-list-{pid}.txt"
        if not txt_path.is_file():
            continue
        ann_files_found.add(pid)
        evs, _ = parse_seizures_list(txt_path, pid, sorted(by_patient_edfs[pid]))
        all_events.extend(evs)

    # Validate each event against EDF duration & timeline
    out_rows: list[dict] = []
    review_rows: list[dict] = []
    events_by_rec: dict[tuple[str, str], list[dict]] = defaultdict(list)

    for ev in all_events:
        pid = ev["patient_id"]
        fn = ev["recording_filename"]
        inv = inv_lookup.get((pid, fn))
        edf_dur = float(inv["duration_sec"]) if (inv and inv["duration_sec"] != "") else None
        edf_start_time = inv["edf_start_time"] if inv else ""

        p_rs = parse_hms_timestamp(ev["reg_start_raw"])
        p_re = parse_hms_timestamp(ev["reg_end_raw"])
        p_ss = parse_hms_timestamp(ev["sz_start_raw"])
        p_se = parse_hms_timestamp(ev["sz_end_raw"])

        issues: list[str] = []
        if "UNRESOLVED_FILENAME" in ev["extra_notes"]:
            issues.append("UNRESOLVED_FILENAME")
        if inv is None:
            issues.append("EDF_NOT_IN_INVENTORY")

        if p_rs.status == "MALFORMED" or p_rs.status == "AMBIGUOUS":
            issues.append(f"REG_START_{p_rs.status}")
        if p_re.status == "MALFORMED" or p_re.status == "AMBIGUOUS":
            issues.append(f"REG_END_{p_re.status}")
        if p_ss.status == "MALFORMED" or p_ss.status == "AMBIGUOUS":
            issues.append(f"SZ_START_{p_ss.status}")
        if p_se.status == "MALFORMED" or p_se.status == "AMBIGUOUS":
            issues.append(f"SZ_END_{p_se.status}")

        crosses_midnight = False
        clock_dur = None
        onset_sec = None
        offset_sec = None
        sz_dur_sec = None
        reg_vs_edf_diff = None
        hdr_vs_ann_start_diff = None

        if p_rs.seconds_of_day is not None and p_re.seconds_of_day is not None:
            clock_dur, crosses_midnight = compute_recording_duration_from_clock(
                p_rs.seconds_of_day, p_re.seconds_of_day
            )
            if edf_dur is not None:
                reg_vs_edf_diff = round(clock_dur - edf_dur, 2)
                if abs(reg_vs_edf_diff) > 10.0:
                    issues.append(f"DURATION_MISMATCH({reg_vs_edf_diff}s)")

        # Compare annotation reg start vs EDF header start time
        if p_rs.seconds_of_day is not None and edf_start_time:
            p_edf_st = parse_hms_timestamp(edf_start_time)
            if p_edf_st.seconds_of_day is not None:
                diff = p_rs.seconds_of_day - p_edf_st.seconds_of_day
                # Wrap across midnight for shortest difference
                if diff > 43200:
                    diff -= 86400
                elif diff < -43200:
                    diff += 86400
                hdr_vs_ann_start_diff = round(diff, 2)
                if abs(diff) > 5.0:
                    issues.append(f"START_TIME_MISMATCH_VS_EDF_HDR({diff:.1f}s)")

        # Convert seizure onset/offset to seconds from recording start
        if p_rs.seconds_of_day is not None:
            if p_ss.seconds_of_day is not None:
                onset_sec = clock_offset_from_start(p_ss.seconds_of_day, p_rs.seconds_of_day, crosses_midnight)
            if p_se.seconds_of_day is not None:
                offset_sec = clock_offset_from_start(p_se.seconds_of_day, p_rs.seconds_of_day, crosses_midnight)

        if onset_sec is not None and offset_sec is not None:
            sz_dur_sec = offset_sec - onset_sec
            if onset_sec >= offset_sec:
                issues.append(f"ONSET_NOT_BEFORE_OFFSET({onset_sec:.1f}>={offset_sec:.1f})")
            if onset_sec < 0:
                issues.append(f"ONSET_BEFORE_RECORDING_START({onset_sec:.1f}s)")
            if edf_dur is not None and offset_sec > edf_dur:
                issues.append(f"OFFSET_EXCEEDS_EDF_DURATION({offset_sec:.1f}>{edf_dur:.1f}s)")
            if clock_dur is not None and offset_sec > clock_dur:
                issues.append(f"OFFSET_EXCEEDS_REG_DURATION({offset_sec:.1f}>{clock_dur:.1f}s)")

        # Determine parse/validation status
        large_time_diff = (
            (reg_vs_edf_diff is not None and abs(reg_vs_edf_diff) > 60.0)
            or (hdr_vs_ann_start_diff is not None and abs(hdr_vs_ann_start_diff) > 60.0)
        )
        blocking = [
            x for x in issues
            if any(k in x for k in (
                "AMBIGUOUS", "MALFORMED", "UNRESOLVED", "NOT_IN_INVENTORY",
                "ONSET_NOT_BEFORE_OFFSET", "ONSET_BEFORE", "OFFSET_EXCEEDS",
            ))
        ]
        if large_time_diff:
            blocking.append("LARGE_HEADER_VS_ANNOTATION_TIMING_MISMATCH(>60s)")
        if blocking:
            parse_status = "MANUAL_REVIEW"
            rec_category = "ANNOTATION_REQUIRES_MANUAL_REVIEW"
        elif issues:
            parse_status = "VALID_WITH_WARNING"
            rec_category = "VERIFIED_SEIZURE_CONTAINING"
        else:
            parse_status = "VERIFIED"
            rec_category = "VERIFIED_SEIZURE_CONTAINING"

        row = {
            "patient_id": pid,
            "recording_filename": fn,
            "raw_annotation_filename": ev["raw_filename"],
            "seizure_id": ev["seizure_id"],
            "seizure_number": ev["seizure_number"],
            "seizure_label_note": ev["seizure_label_note"],
            "reg_start_raw": ev["reg_start_raw"],
            "reg_end_raw": ev["reg_end_raw"],
            "edf_header_start_time": edf_start_time,
            "start_time_diff_sec": hdr_vs_ann_start_diff if hdr_vs_ann_start_diff is not None else "",
            "clock_duration_sec": round(clock_dur, 2) if clock_dur is not None else "",
            "edf_duration_sec": round(edf_dur, 2) if edf_dur is not None else "",
            "duration_diff_sec": reg_vs_edf_diff if reg_vs_edf_diff is not None else "",
            "crosses_midnight": crosses_midnight,
            "seizure_onset_raw": ev["sz_start_raw"],
            "seizure_offset_raw": ev["sz_end_raw"],
            "seizure_onset_sec": round(onset_sec, 3) if onset_sec is not None else "",
            "seizure_offset_sec": round(offset_sec, 3) if offset_sec is not None else "",
            "seizure_duration_sec": round(sz_dur_sec, 3) if sz_dur_sec is not None else "",
            "onset_parse_status": p_ss.status,
            "offset_parse_status": p_se.status,
            "annotation_source": ev["annotation_source"],
            "parse_status": parse_status,
            "recording_category": rec_category,
            "validation_issues": ";".join(issues),
            "notes": ev["extra_notes"],
        }
        out_rows.append(row)
        events_by_rec[(pid, fn)].append(row)

        if issues or "TYPO" in ev["extra_notes"] or "ALIAS" in ev["extra_notes"] or p_ss.status == "TYPO_NORMALIZED" or p_se.status == "TYPO_NORMALIZED":
            review_rows.append({
                "patient_id": pid,
                "recording_filename": fn,
                "seizure_id": ev["seizure_id"],
                "severity": "BLOCKING_MANUAL_REVIEW" if blocking else "INFO_OR_WARNING",
                "issues": ";".join(issues) if issues else "NORMALIZED_TYPO_OR_ALIAS",
                "raw_onset": ev["sz_start_raw"],
                "raw_offset": ev["sz_end_raw"],
                "raw_reg_start": ev["reg_start_raw"],
                "raw_reg_end": ev["reg_end_raw"],
                "notes": ev["extra_notes"],
                "recommended_action": (
                    "Hold recording from automatic labeling until clinician/author verifies exact timestamp"
                    if blocking else "Confirm normalized alias/timestamp matches EDF header"
                ),
            })

    # Detect duplicate / overlapping seizure intervals within the same recording
    for (pid, fn), rec_evs in events_by_rec.items():
        valid_ivs = [
            (r["seizure_id"], float(r["seizure_onset_sec"]), float(r["seizure_offset_sec"]))
            for r in rec_evs
            if r["seizure_onset_sec"] != "" and r["seizure_offset_sec"] != ""
        ]
        valid_ivs.sort(key=lambda x: x[1])
        for i in range(len(valid_ivs) - 1):
            id1, s1, e1 = valid_ivs[i]
            id2, s2, e2 = valid_ivs[i + 1]
            if s1 == s2 and e1 == e2:
                issue = f"DUPLICATE_INTERVAL({id1},{id2})"
                review_rows.append({
                    "patient_id": pid, "recording_filename": fn, "seizure_id": f"{id1}/{id2}",
                    "severity": "BLOCKING_MANUAL_REVIEW", "issues": issue,
                    "raw_onset": "", "raw_offset": "", "raw_reg_start": "", "raw_reg_end": "",
                    "notes": "Identical seizure start/end times", "recommended_action": "Deduplicate after manual check",
                })
            elif s2 < e1:
                issue = f"OVERLAPPING_INTERVAL({id1}[{s1},{e1}],{id2}[{s2},{e2}])"
                review_rows.append({
                    "patient_id": pid, "recording_filename": fn, "seizure_id": f"{id1}/{id2}",
                    "severity": "BLOCKING_MANUAL_REVIEW", "issues": issue,
                    "raw_onset": "", "raw_offset": "", "raw_reg_start": "", "raw_reg_end": "",
                    "notes": "Overlapping seizure intervals", "recommended_action": "Verify interval boundaries manually",
                })

    # Account for EVERY inventoried EDF — especially those with NO annotation entry (e.g., PN12-4.edf!)
    unannotated_recordings = []
    for inv in inv_rows:
        pid = inv["patient_id"]
        fn = inv["filename"]
        if (pid, fn) not in events_by_rec:
            cat = "ANNOTATION_MISSING" if pid not in ann_files_found else "NO_VERIFIED_SEIZURE_ANNOTATION"
            unannotated_recordings.append((pid, fn, cat))
            review_rows.append({
                "patient_id": pid,
                "recording_filename": fn,
                "seizure_id": "",
                "severity": "BLOCKING_MANUAL_REVIEW",
                "issues": cat,
                "raw_onset": "",
                "raw_offset": "",
                "raw_reg_start": "",
                "raw_reg_end": "",
                "notes": (
                    f"EDF exists in inventory but has NO entry in Seizures-list-{pid}.txt. "
                    "Per Rule B.10, NEVER mark as seizure-free automatically."
                ),
                "recommended_action": "HOLD recording (do not assign negative labels without verified annotation)",
            })
            inv["annotation_parse_status"] = cat
        else:
            statuses = {r["parse_status"] for r in events_by_rec[(pid, fn)]}
            if "MANUAL_REVIEW" in statuses:
                inv["annotation_parse_status"] = "MANUAL_REVIEW"
            elif "VALID_WITH_WARNING" in statuses:
                inv["annotation_parse_status"] = "VALID_WITH_WARNING"
            else:
                inv["annotation_parse_status"] = "VERIFIED"

    # Update inventory with annotation_parse_status
    if inv_rows:
        with open(INVENTORY_CSV, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=list(inv_rows[0].keys()))
            writer.writeheader()
            writer.writerows(inv_rows)

    # Write siena_annotations.csv
    ann_fields = list(out_rows[0].keys()) if out_rows else []
    with open(OUT_ANNS_CSV, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=ann_fields)
        writer.writeheader()
        writer.writerows(out_rows)

    # Write siena_annotation_review.csv
    rev_fields = [
        "patient_id", "recording_filename", "seizure_id", "severity",
        "issues", "raw_onset", "raw_offset", "raw_reg_start", "raw_reg_end",
        "notes", "recommended_action",
    ]
    with open(OUT_REVIEW_CSV, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=rev_fields)
        writer.writeheader()
        writer.writerows(review_rows)

    # Read subject_info.csv expected totals
    expected_sz_total = 0
    subj_info_path = RAW_DIR / "subject_info.csv"
    subj_compare_lines = []
    if subj_info_path.exists():
        with open(subj_info_path, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for raw_srow in reader:
                srow = {k.strip(): (v.strip() if v is not None else "") for k, v in raw_srow.items() if k is not None}
                pid = srow["patient_id"]
                exp_n = int(srow["number_seizures"])
                expected_sz_total += exp_n
                got_n = sum(1 for r in out_rows if r["patient_id"] == pid)
                flag = "OK" if got_n == exp_n else "MISMATCH"
                subj_compare_lines.append(f"| {pid} | {exp_n} | {got_n} | {flag} |")

    n_verified = sum(1 for r in out_rows if r["parse_status"] == "VERIFIED")
    n_warn = sum(1 for r in out_rows if r["parse_status"] == "VALID_WITH_WARNING")
    n_rev = sum(1 for r in out_rows if r["parse_status"] == "MANUAL_REVIEW")
    n_rec_verified = sum(1 for inv in inv_rows if inv["annotation_parse_status"] in ("VERIFIED", "VALID_WITH_WARNING"))
    n_rec_rev = sum(1 for inv in inv_rows if inv["annotation_parse_status"] == "MANUAL_REVIEW")
    n_rec_noann = sum(1 for inv in inv_rows if inv["annotation_parse_status"] in ("NO_VERIFIED_SEIZURE_ANNOTATION", "ANNOTATION_MISSING"))

    blocking_items = [r for r in review_rows if r["severity"] == "BLOCKING_MANUAL_REVIEW"]
    blocking_md = "\n".join(
        f"- **`{r['patient_id']} / {r['recording_filename']}`** (`{r['seizure_id'] or 'NO_SZ_ENTRY'}`): `{r['issues']}` — raw onset `{r['raw_onset']}`, offset `{r['raw_offset']}`"
        for r in blocking_items
    ) or "- None"

    report_md = f"""# Siena Scalp EEG — Annotation Extraction & Validation Report

## 1. Summary Counts (Actual Measured Values)
- **Total inventoried EDF recordings:** {len(inv_rows)}
- **Total seizures documented in `subject_info.csv`:** {expected_sz_total}
- **Total seizure blocks parsed from `Seizures-list-PNxx.txt`:** {len(out_rows)}
- **Verified seizure events (`VERIFIED`):** {n_verified}
- **Verified with non-blocking warning (`VALID_WITH_WARNING`):** {n_warn}
- **Held for manual review (`MANUAL_REVIEW`):** {n_rev}
- **Recordings with verified annotation coverage:** {n_rec_verified}
- **Recordings held due to annotation review:** {n_rec_rev}
- **Recordings with NO annotation entry (NEVER labeled seizure-free):** {n_rec_noann}

## 2. Per-Patient Seizure Count Reconciliation (`subject_info.csv` vs Parsed)
| Patient | Expected (`subject_info.csv`) | Parsed (`Seizures-list`) | Status |
|---|---|---|---|
{chr(10).join(subj_compare_lines)}

## 3. Blocking Manual-Review Queue
{blocking_md}

## 4. Documented Source-File Quirks Handled Transparently
- `PN01`: annotation references `PN01.edf` (single-EDF patient alias for `PN01-1.edf`), mixed `:` / `.` timestamps.
- `PN06`: annotation uses letter `O` instead of digit `0` (`PNO6-1.edf`, `PNO6-2.edf`, `PNO6-4.edf`).
- `PN10-7.8.9.edf`: stray space in `Registration start time:1 6.49.25`.
- `PN11-1.edf`: annotation references `PN11-.edf` (single-EDF alias).
- `PN12-1.2.edf`: Seizure 2 inherits registration start/end from Seizure 1; Seizure 1 mixes `:` and `.` (`16:13.23`).
- Midnight rollovers handled cleanly whenever `reg_end < reg_start` (adds `+86400s` elapsed offset).

## 5. Labeling Safety Policy
1. Recordings in the blocking manual-review queue or lacking verified annotation entries are **HELD** (`label = -2`) and are **never** assigned automatic negative (`NON_SEIZURE`) labels.
2. Only recordings with `VERIFIED` or `VALID_WITH_WARNING` annotation coverage produce `SEIZURE (1)`, `NON_SEIZURE (0)`, and `UNCERTAIN_BOUNDARY (-1)` windows.
"""
    OUT_REPORT_MD.write_text(report_md, encoding="utf-8")
    (DOC_DIR / "annotation_policy.md").write_text(report_md, encoding="utf-8")

    print("=== SIENA ANNOTATION EXTRACTION & VALIDATION ===")
    print(f"Expected (subject_info): {expected_sz_total} | Parsed: {len(out_rows)}")
    print(f"VERIFIED: {n_verified} | VALID_WITH_WARNING: {n_warn} | MANUAL_REVIEW: {n_rev}")
    print(f"Recordings -> VERIFIED/WARN: {n_rec_verified} | MANUAL_REVIEW: {n_rec_rev} | NO_ANNOTATION: {n_rec_noann}")
    print(f"Blocking review items: {len(blocking_items)}")
    print(f"Written: {OUT_ANNS_CSV}, {OUT_REVIEW_CSV}, {OUT_REPORT_MD}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
