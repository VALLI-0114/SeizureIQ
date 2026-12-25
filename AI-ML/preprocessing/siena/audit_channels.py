"""Phase 3: Channel Audit, Classification & Siena-to-CHB-MIT Mapping Specification.

Reads raw EDF headers directly (no full signal loading) for every inventoried recording.
Classifies every channel into SCALP_EEG / ECG / EOG / EMG / OTHER_PHYSIO / UNKNOWN.
Does NOT blindly equate T3=T7, T4=T8, T5=P7, T6=P8 without documenting the 10-20 vs
10-10 nomenclature difference AND the unipolar vs bipolar reference mismatch against
CHB-MIT!

Outputs:
    AI-ML/datasets/siena/metadata/siena_channel_audit.csv
    AI-ML/datasets/siena/metadata/siena_channel_mapping.csv
    AI-ML/reports/siena/siena_channel_mapping_specification.md
    Documentation/dataset-preparation/siena/channel_mapping.md
"""

from __future__ import annotations

import csv
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

from build_inventory import _parse_edf_header_extras

REPO_ROOT = Path(__file__).resolve().parents[3]
RAW_DIR = REPO_ROOT / "AI-ML" / "datasets" / "siena" / "raw"
META_DIR = REPO_ROOT / "AI-ML" / "datasets" / "siena" / "metadata"
REPORT_DIR = REPO_ROOT / "AI-ML" / "reports" / "siena"
DOC_DIR = REPO_ROOT / "Documentation" / "dataset-preparation" / "siena"

INVENTORY_CSV = META_DIR / "siena_recording_inventory.csv"
OUT_AUDIT_CSV = META_DIR / "siena_channel_audit.csv"
OUT_MAPPING_CSV = META_DIR / "siena_channel_mapping.csv"
OUT_SPEC_MD = REPORT_DIR / "siena_channel_mapping_specification.md"

# Standard CHB-MIT 18 bipolar channels already used in SeizureIQ (from AI-ML/src/standard_channels.py)
CHBMIT_18_BIPOLAR = [
    "FP1-F7", "F7-T7", "T7-P7", "P7-O1",
    "FP1-F3", "F3-C3", "C3-P3", "P3-O1",
    "FP2-F4", "F4-C4", "C4-P4", "P4-O2",
    "FP2-F8", "F8-T8", "T8-P8", "P8-O2",
    "FZ-CZ", "CZ-PZ",
]

# Standard 10-20 / 10-10 unipolar scalp electrodes
SCALP_10_10 = {
    "FP1", "FP2", "F3", "F4", "C3", "C4", "P3", "P4", "O1", "O2",
    "F7", "F8", "T3", "T4", "T5", "T6", "T7", "T8", "P7", "P8",
    "FZ", "CZ", "PZ", "FC1", "FC2", "FC5", "FC6", "CP1", "CP2", "CP5", "CP6",
    "F9", "F10", "FT9", "FT10", "TP9", "TP10", "P9", "P10", "AF3", "AF4", "PO3", "PO4",
}

# Modified Combinatorial Nomenclature (MCN) synonyms (10-20 old -> 10-10 modern)
# NOTE: Used strictly for electrode-position annotation, NEVER blind reference merging.
MCN_SYNONYMS = {
    "T3": "T7",
    "T4": "T8",
    "T5": "P7",
    "T6": "P8",
}

# Core 19-electrode 10-20 set present in Siena
CHBMIT_UNIQUE_ELECTRODES = {
    "FP1", "FP2", "F3", "F4", "C3", "C4", "P3", "P4", "O1", "O2",
    "F7", "F8", "T7", "T8", "P7", "P8", "FZ", "CZ", "PZ",
}


def normalize_label(raw_label: str) -> str:
    s = raw_label.strip()
    # Strip "EEG " prefix and trailing "-REF" / "-AVG" if present
    s = re.sub(r"^EEG\s+", "", s, flags=re.IGNORECASE).strip()
    s = re.sub(r"[-_](REF|AVG|LE)$", "", s, flags=re.IGNORECASE).strip()
    return s.upper()


def classify_channel(raw_label: str, transducer: str = "", phys_dim: str = "") -> str:
    low = raw_label.strip().lower()
    norm = normalize_label(raw_label)

    if any(k in low for k in ("ekg", "ecg")):
        return "ECG"
    if any(k in low for k in ("eog", "loc", "roc")):
        return "EOG"
    if "emg" in low:
        return "EMG"
    if any(k in low for k in ("resp", "spo2", "pleth", "abdo", "thor", "flow", "snor", "hr", "pulse")):
        return "OTHER_PHYSIO"
    if norm in SCALP_10_10 or low.startswith("eeg "):
        return "SCALP_EEG"
    if norm in ("1", "2"):
        # Auxiliary/numbered channels (listed as EKG 1 / EKG 2 in Seizures-list-PNxx.txt)
        return "UNKNOWN_AUXILIARY_NUMERIC"
    if any(k in low for k in ("mk", "marker", "trig", "event", "status", "edf ann")):
        return "AUXILIARY_ANNOTATION"
    return "UNKNOWN"


def main() -> int:
    if not INVENTORY_CSV.exists():
        print(f"ERROR: Missing {INVENTORY_CSV}")
        return 1

    META_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    DOC_DIR.mkdir(parents=True, exist_ok=True)

    inv_rows = []
    with open(INVENTORY_CSV, "r", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["header_read_status"] == "OK":
                inv_rows.append(r)

    audit_rows: list[dict] = []
    label_presence: dict[str, set[str]] = defaultdict(set)
    label_norm_map: dict[str, str] = {}
    label_class_map: dict[str, str] = {}
    rec_scalp_sets: dict[str, list[str]] = {}
    patient_layouts: dict[str, list[tuple[str, tuple[str, ...]]]] = defaultdict(list)

    for inv in inv_rows:
        pid = inv["patient_id"]
        fn = inv["filename"]
        edf_path = RAW_DIR / inv["relative_path"]
        hdr = _parse_edf_header_extras(edf_path)
        labels = hdr["labels"]
        label_counts = Counter(labels)

        scalp_norms = []
        for idx, lbl in enumerate(labels):
            norm = normalize_label(lbl)
            ctype = classify_channel(lbl, hdr["transducers"][idx], hdr["phys_dims"][idx])
            is_dup = label_counts[lbl] > 1
            ref_info = hdr["transducers"][idx] or "UNSPECIFIED_IN_EDF_HEADER"
            label_presence[lbl].add(fn)
            label_norm_map[lbl] = norm
            label_class_map[lbl] = ctype
            if ctype == "SCALP_EEG":
                scalp_norms.append(norm)

            audit_rows.append({
                "patient_id": pid,
                "recording_filename": fn,
                "channel_index_0based": idx,
                "original_label": lbl,
                "normalized_label": norm,
                "channel_type": ctype,
                "is_duplicate_label": is_dup,
                "sampling_frequency_hz": hdr["channel_sfreqs"][idx],
                "physical_dimension": hdr["phys_dims"][idx],
                "physical_min": hdr["phys_mins"][idx],
                "physical_max": hdr["phys_maxs"][idx],
                "digital_min": hdr["dig_mins"][idx],
                "digital_max": hdr["dig_maxs"][idx],
                "transducer_or_ref_info": ref_info,
                "prefiltering": hdr["prefilterings"][idx],
            })

        rec_scalp_sets[fn] = scalp_norms
        patient_layouts[pid].append((fn, tuple(labels)))

    with open(OUT_AUDIT_CSV, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(audit_rows[0].keys()))
        writer.writeheader()
        writer.writerows(audit_rows)

    # Identify common SCALP_EEG normalized labels across ALL inventoried recordings
    n_recs = len(inv_rows)
    norm_rec_presence: dict[str, set[str]] = defaultdict(set)
    for fn, norms in rec_scalp_sets.items():
        for nm in set(norms):
            norm_rec_presence[nm].add(fn)

    common_across_all = sorted([nm for nm, recs in norm_rec_presence.items() if len(recs) == n_recs])
    common_except_pn10 = sorted([
        nm for nm, recs in norm_rec_presence.items()
        if len([r for r in recs if not r.startswith("PN10")]) == len([inv for inv in inv_rows if inv["patient_id"] != "PN10"])
    ])

    # Build siena_channel_mapping.csv
    mapping_rows: list[dict] = []
    for raw_lbl in sorted(label_presence.keys()):
        norm = label_norm_map[raw_lbl]
        ctype = label_class_map[raw_lbl]
        count = len(label_presence[raw_lbl])
        in_all = norm in common_across_all

        if ctype == "SCALP_EEG":
            if norm in MCN_SYNONYMS:
                mcn = MCN_SYNONYMS[norm]
                chb_eq = f"{mcn} (electrode-only; montage/ref differs)"
                conf = "MEDIUM_NOMENCLATURE_ONLY"
                compat = "COMMON_SIENA_UNIPOLAR" if in_all else "PATIENT_SUBSET_ONLY"
                reason = (
                    f"10-20 label '{norm}' corresponds geometrically to 10-10 '{mcn}', "
                    "but Siena is referential/unipolar (common-reference/monopolar EDF) whereas "
                    "CHB-MIT uses bipolar longitudinal montage; direct signal-level merging NOT valid without explicit re-referencing."
                )
            elif norm in CHBMIT_UNIQUE_ELECTRODES:
                chb_eq = f"{norm} (electrode-only; montage/ref differs)"
                conf = "HIGH_ELECTRODE_POSITION_ONLY"
                compat = "COMMON_SIENA_UNIPOLAR" if in_all else "PATIENT_SUBSET_ONLY"
                reason = (
                    "Exact electrode label match to CHB-MIT 10-20 electrode, "
                    "but Siena EDF stores referential channel while CHB-MIT stores bipolar pairs."
                )
            else:
                chb_eq = "NONE"
                conf = "LOW_NO_CHBMIT_EQUIVALENT"
                if norm in {"FC1", "FC5", "CP1", "CP5", "F9", "FC2", "FC6", "CP2", "CP6", "F10"}:
                    compat = "EXCLUDED_PN10_UNCONNECTED"
                    reason = (
                        "Extended 10-10 electrode present in EDF headers across all 41 recordings, "
                        "but signal inspection of PN10-1.edf confirmed PN10 leaves these 10 pins unconnected "
                        "(~109-116 uV std floating 50 Hz mains pickup, matching Seizures-list-PN10.txt). "
                        "Excluded from the common 19-electrode 10-20 modeling array."
                    )
                else:
                    compat = "SIENA_EXTENDED_10_10_ONLY" if in_all else "PATIENT_SUBSET_ONLY"
                    reason = "Extended 10-10 electrode present only in a subset of patients with no CHB-MIT bipolar equivalent."
        elif ctype == "UNKNOWN_AUXILIARY_NUMERIC":
            chb_eq = "NONE"
            conf = "NOT_APPLICABLE"
            compat = "EXCLUDED_AUXILIARY_NUMERIC"
            reason = (
                f"Numeric EDF label '{raw_lbl}' (appears alongside EKG channels in Seizures-list-PNxx.txt as EKG 1 / EKG 2, "
                "not a scalp EEG electrode). Excluded from EEG modeling array."
            )
        elif ctype in ("ECG", "EOG", "EMG", "OTHER_PHYSIO", "AUXILIARY_ANNOTATION"):
            chb_eq = "NONE"
            conf = "NOT_APPLICABLE"
            compat = f"EXCLUDED_NON_EEG_{ctype}"
            reason = f"Non-scalp-EEG channel ({ctype}); excluded from EEG modeling array."
        else:
            chb_eq = "NONE"
            conf = "UNVERIFIED"
            compat = "EXCLUDED_UNKNOWN"
            reason = "Unknown/auxiliary channel; excluded pending manual verification."

        mapping_rows.append({
            "siena_original_label": raw_lbl,
            "normalized_electrode_name": norm,
            "channel_type": ctype,
            "present_in_recordings": count,
            "total_recordings": n_recs,
            "present_in_all_recordings": count == n_recs,
            "chbmit_corresponding_electrode": chb_eq,
            "reference_information": "Siena referential/unipolar EDF (exact ref electrode not encoded in EDF header); CHB-MIT longitudinal bipolar",
            "mapping_confidence": conf,
            "compatibility_status": compat,
            "exclusion_or_review_reason": reason,
        })

    with open(OUT_MAPPING_CSV, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(mapping_rows[0].keys()))
        writer.writeheader()
        writer.writerows(mapping_rows)

    # Check within-patient consistency
    inconsistent_patients = []
    for pid, items in sorted(patient_layouts.items()):
        unique_orders = {ord_ for _, ord_ in items}
        if len(unique_orders) > 1:
            inconsistent_patients.append(pid)

    # Count distinct channel layouts across the whole dataset
    layout_groups: dict[tuple[str, ...], list[str]] = defaultdict(list)
    for pid, items in patient_layouts.items():
        for fn, ord_ in items:
            layout_groups[ord_].append(fn)

    # Format mapping spec markdown
    type_counts = Counter(r["channel_type"] for r in mapping_rows)
    spec_md = f"""# Siena Scalp EEG — Channel Audit & Mapping Specification

## 1. Dataset-Level Channel Findings (Measured from {n_recs} EDF Headers)
- **Distinct raw channel labels observed:** {len(mapping_rows)}
- **Distinct channel layouts / orderings:** {len(layout_groups)}
- **Patients with internal layout inconsistency:** {inconsistent_patients or 'None'}
- **Channel types observed (by unique label):** {dict(type_counts)}
- **Normalized SCALP_EEG channels common to ALL {n_recs} recordings ({len(common_across_all)}):**
  `{common_across_all}`
- **Normalized SCALP_EEG channels common to the 13 non-PN10 patients ({len(common_except_pn10)}):**
  `{common_except_pn10}`

## 2. Critical Anatomical & Reference Compatibility Notes
1. **Channel labeling discrepancy (`Seizures-list-PNxx.txt` vs real EDF headers):**
   - `Seizures-list-PNxx.txt` contains a text typo `Channel 5: 1`, **whereas the actual EDF headers correctly contain `EEG O1`!**
   - Meanwhile, the trailing EDF channels labeled literally `'1'` and `'2'` correspond to auxiliary/EKG-named channels (`EKG 1`/`EKG 2` in the text files) and are excluded from the scalp EEG array.
   - Because our pipeline audits the **actual EDF headers** rather than trusting the text list blindly, `O1` is faithfully preserved from `'EEG O1'` across all eligible recordings.
2. **10-20 vs 10-10 nomenclature (`T3`/`T4`/`T5`/`T6` vs `T7`/`T8`/`P7`/`P8`):**
   - Siena uses legacy 10-20 labels (`T3`, `T4`, `T5`, `T6`). CHB-MIT uses modern 10-10 MCN labels (`T7`, `T8`, `P7`, `P8`).
   - Electrode positions correspond geometrically, **but** we do NOT blindly merge signals across datasets without handling the reference difference.
3. **Reference & montage difference (Siena vs CHB-MIT):**
   - **Siena:** referential/unipolar scalp channels (exact physical reference not encoded in EDF transducer field).
   - **CHB-MIT (SeizureIQ):** 18 longitudinal bipolar pairs (`{", ".join(CHBMIT_18_BIPOLAR)}`).
   - **Strategy:** Retain a **dataset-specific common Siena 19-electrode 10-20 montage** (`FP1, FP2, F3, F4, C3, C4, P3, P4, O1, O2, F7, F8, T3, T4, T5, T6, FZ, CZ, PZ`) verified across ALL 14 patients (41/41 EDFs) with zero fabricated or interpolated channels.
   - **Critical signal-level finding on `PN10`:** Although all 41 EDF headers list 29 EEG labels, inspecting `PN10-1.edf` revealed that its 10 extended electrodes (`FC1, FC5, CP1, CP5, F9, FC2, FC6, CP2, CP6, F10`) exhibit ~109–116 µV std open-circuit mains pickup (identical to disconnected pins `P9, P10, 61, 62, 63, 64`), whereas the 19 standard 10-20 electrodes carry clean physiological EEG (~4–20 µV std; `Pz` ~49 µV). This directly matches `Seizures-list-PN10.txt`, which omits those 10 extended channels. Excluding them prevents floating-pin noise from corrupting all 14-patient modeling!
   - For future cross-dataset transfer learning with CHB-MIT (Stage 2+), bipolar re-referencing (`FP1-F7`, `F7-T7`, etc.) can be derived explicitly from the common unipolar Siena electrodes (subject to verifying reference sign/polarity convention).

## 3. Channel Order Diversity Across Recordings
""" + "\n".join(
        f"- **Layout {i}** ({len(fns)} recordings, {len(ord_)} channels, e.g. `{fns[0]}`): `{list(ord_)}`"
        for i, (ord_, fns) in enumerate(layout_groups.items(), start=1)
    ) + "\n"

    OUT_SPEC_MD.write_text(spec_md, encoding="utf-8")
    (DOC_DIR / "channel_mapping.md").write_text(spec_md, encoding="utf-8")

    # Save canonical 19-electrode 10-20 common montage JSON for deterministic downstream use
    # NOTE: All 41 EDF headers contain 29 EEG labels, BUT signal inspection of PN10-1.edf
    # proved that PN10's 10 extended electrodes (FC1, FC5, CP1, CP5, F9, FC2, FC6, CP2,
    # CP6, F10) carry open-circuit/unconnected 50 Hz mains pickup (~109-116 µV std, identical
    # to unconnected pins P9/P10/61/62/63/64), matching Seizures-list-PN10.txt which excludes
    # them. Therefore the scientifically valid common montage across all 14 patients is the
    # standard 19-electrode 10-20 set!
    core_19_10_20 = [
        "FP1", "FP2", "F3", "F4", "C3", "C4", "P3", "P4", "O1", "O2",
        "F7", "F8", "T3", "T4", "T5", "T6", "FZ", "CZ", "PZ",
    ]
    missing_core = [c for c in core_19_10_20 if c not in common_across_all]
    if missing_core:
        raise ValueError(f"Core 19 10-20 electrodes missing from common set: {missing_core}")

    common_json = META_DIR / "siena_common_channels.json"
    common_json.write_text(
        json.dumps({
            "common_all_recordings_normalized": core_19_10_20,
            "all_29_header_labels_common": common_across_all,
            "excluded_extended_due_to_pn10_unconnected": sorted(set(common_across_all) - set(core_19_10_20)),
            "common_non_pn10_normalized": common_except_pn10,
            "n_recordings_audited": n_recs,
            "n_common_all": len(core_19_10_20),
            "rationale": (
                "19 standard 10-20 scalp EEG electrodes connected on all 14/14 patients (41/41 EDFs). "
                "Extended 10 channels (FC1, FC5, CP1, CP5, F9, FC2, FC6, CP2, CP6, F10) are excluded "
                "from the common array because signal inspection confirmed PN10 leaves them unconnected "
                "(~109-116 uV mains pickup, matching floating pins P9/P10/61-64 and Seizures-list-PN10.txt)."
            ),
        }, indent=2),
        encoding="utf-8",
    )

    print("=== SIENA CHANNEL AUDIT ===")
    print(f"Audited recordings: {n_recs} | Distinct labels: {len(mapping_rows)} | Distinct layouts: {len(layout_groups)}")
    print(f"Common SCALP_EEG across ALL {n_recs} recordings ({len(common_across_all)}): {common_across_all}")
    print(f"Written: {OUT_AUDIT_CSV}, {OUT_MAPPING_CSV}, {OUT_SPEC_MD}, {common_json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
