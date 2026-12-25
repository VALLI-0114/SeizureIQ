"""Automated READ-ONLY final validation suite for SeizureIQ Task 1 (Siena Scalp EEG).

Checks every required Task 1 acceptance gate without modifying any source or output file.
Prints clear PASS/FAIL per category, saves structured JSON evidence, and returns a
non-zero exit code if ANY critical check fails.
"""

from __future__ import annotations

import collections
import csv
import json
from pathlib import Path

import mne
import numpy as np
import yaml

REPO_ROOT = Path(__file__).resolve().parents[3]
SIENA_ROOT = REPO_ROOT / "AI-ML" / "datasets" / "siena"
RAW_DIR = SIENA_ROOT / "raw"
META_DIR = SIENA_ROOT / "metadata"
PROC_DIR = SIENA_ROOT / "processed"
QUALITY_DIR = SIENA_ROOT / "quality_reports"
SPLITS_DIR = SIENA_ROOT / "splits"
CFG_PATH = Path(__file__).resolve().parent / "preprocessing_config.yaml"
OUT_JSON = QUALITY_DIR / "siena_final_validation_results.json"


def main() -> int:
    cfg = yaml.safe_load(CFG_PATH.read_text(encoding="utf-8"))
    expected_sfreq = float(cfg["dataset"]["target_sampling_frequency"])
    expected_w_samples = int(round(cfg["windowing"]["window_seconds"] * expected_sfreq))
    expected_cfg_ver = str(cfg["config_version"])
    common_chs = json.loads((META_DIR / "siena_common_channels.json").read_text(encoding="utf-8"))["common_all_recordings_normalized"]

    checks: list[dict] = []

    def record(name: str, passed: bool, detail: str, critical: bool = True):
        checks.append({"check": name, "status": "PASS" if passed else "FAIL", "critical": critical, "detail": detail})
        print(f"[{'PASS' if passed else 'FAIL'}] {name}: {detail}")

    # 1. Source recording inventory & EDF readability
    inv_rows = list(csv.DictReader(open(META_DIR / "siena_recording_inventory.csv", encoding="utf-8")))
    unreadable = []
    for r in inv_rows:
        p = RAW_DIR / r["relative_path"]
        if not p.is_file():
            unreadable.append((r["filename"], "MISSING"))
            continue
        try:
            raw = mne.io.read_raw_edf(str(p), preload=False, verbose="ERROR")
            raw.close()
        except Exception as e:
            unreadable.append((r["filename"], str(e)))
    record(
        "source_inventory_and_edf_readability",
        len(inv_rows) == 41 and len(unreadable) == 0,
        f"{len(inv_rows)} inventoried EDFs, {len(unreadable)} unreadable/missing",
    )

    # 2. Recording disposition manifest covers 100% of source EDFs
    disp_rows = list(csv.DictReader(open(QUALITY_DIR / "siena_recording_disposition.csv", encoding="utf-8")))
    disp_counts = dict(collections.Counter(r["final_disposition"] for r in disp_rows))
    unresolved = [r["filename"] for r in disp_rows if r["final_disposition"] not in ("VERIFIED", "EXCLUDED_WITH_JUSTIFICATION")]
    record(
        "recording_disposition_completeness",
        len(disp_rows) == len(inv_rows) and len(unresolved) == 0,
        f"counts={disp_counts}, unresolved={unresolved}",
    )

    # 3. Checksum verification
    cs_rows = list(csv.DictReader(open(META_DIR / "siena_checksum_verification.csv", encoding="utf-8")))
    cs_fail = [r["relative_path"] for r in cs_rows if r["verification_result"] != "PASS"]
    record("sha256_checksum_verification", len(cs_rows) == 58 and len(cs_fail) == 0, f"{len(cs_rows)-len(cs_fail)}/{len(cs_rows)} PASS")

    # 4. Processed NPZ readability, shape, sfreq, channel order, finite, labels, cfg_version, duplicates
    verified_recs = {r["recording_id"] for r in disp_rows if r["final_disposition"] == "VERIFIED"}
    npz_files = sorted(PROC_DIR.rglob("*.npz"))
    npz_rids = set()
    global_wids = set()
    dup_wids = 0
    bad_load = []
    bad_shape = []
    bad_sfreq = []
    bad_ch = []
    bad_finite = []
    bad_lbl = []
    bad_cfg = []
    empty_npz = []
    tot_win = 0
    lbl_counts = collections.Counter()
    patients_seen = set()

    for p in npz_files:
        try:
            with np.load(p, allow_pickle=True) as d:
                X = d["X"]
                y = d["y"]
                wids = [str(x) for x in d["window_ids"]]
                chs = [str(x) for x in d["channel_names"]]
                sf = float(d["sfreq"])
                cv = str(d["config_version"])
                pid = str(d["patient_id"])
                rid = str(d["recording_id"])
        except Exception as e:
            bad_load.append((p.name, str(e)))
            continue

        npz_rids.add(rid)
        patients_seen.add(pid)
        if len(X) == 0:
            empty_npz.append(rid)
        if X.ndim != 3 or X.shape[1] != len(common_chs) or X.shape[2] != expected_w_samples or len(X) != len(y) or len(y) != len(wids):
            bad_shape.append((rid, tuple(X.shape)))
        if abs(sf - expected_sfreq) > 1e-6:
            bad_sfreq.append((rid, sf))
        if chs != common_chs:
            bad_ch.append(rid)
        if not np.isfinite(X).all():
            bad_finite.append(rid)
        if not set(int(v) for v in np.unique(y)).issubset({-1, 0, 1}):
            bad_lbl.append(rid)
        if cv != expected_cfg_ver:
            bad_cfg.append((rid, cv))
        for wid in wids:
            if wid in global_wids:
                dup_wids += 1
            global_wids.add(wid)
        tot_win += len(y)
        for k, v in zip(*np.unique(y, return_counts=True)):
            lbl_counts[int(k)] += int(v)

    missing_npz = sorted(verified_recs - npz_rids)
    extra_npz = sorted(npz_rids - verified_recs)
    record("processed_inventory_parity", not missing_npz and not extra_npz, f"{len(npz_rids)} NPZs vs {len(verified_recs)} VERIFIED recs (missing={missing_npz}, extra={extra_npz})")
    record("npz_readability_and_nonempty", not bad_load and not empty_npz, f"bad_load={bad_load}, empty={empty_npz}")
    record("signal_dimensions_and_sfreq", not bad_shape and not bad_sfreq and not bad_ch, f"bad_shape={bad_shape}, bad_sfreq={bad_sfreq}, bad_ch={bad_ch}")
    record("finite_values", not bad_finite, f"nonfinite_files={bad_finite}")
    record("label_validity_and_cfg_version", not bad_lbl and not bad_cfg, f"bad_lbl={bad_lbl}, bad_cfg={bad_cfg}, labels={dict(sorted(lbl_counts.items()))}")
    record("unique_global_window_ids", dup_wids == 0, f"{len(global_wids)} unique IDs, {dup_wids} duplicates")
    record("patient_representation", len(patients_seen) == 14, f"{len(patients_seen)}/14 patients represented")

    # 5. Window quality manifest parity & zero all-zero windows inside model-ready flags
    wm_rows = list(csv.DictReader(open(QUALITY_DIR / "siena_window_quality_manifest.csv", encoding="utf-8")))
    leaked_zero = [r["window_id"] for r in wm_rows if r["is_all_zero_dropout"] == "True" and (r["include_standard"] == "True" or r["include_strict"] == "True")]
    leaked_bnd = [r["window_id"] for r in wm_rows if int(r["label"]) == -1 and (r["include_standard"] == "True" or r["include_strict"] == "True")]
    record(
        "window_quality_manifest_and_exclusions",
        len(wm_rows) == tot_win and not leaked_zero and not leaked_bnd,
        f"manifest_rows={len(wm_rows)}/{tot_win}, leaked_all_zero={len(leaked_zero)}, leaked_boundary={len(leaked_bnd)}",
    )

    # 6. Metadata consistency (channel mapping stale label check + config finalized)
    ch_map = list(csv.DictReader(open(META_DIR / "siena_channel_mapping.csv", encoding="utf-8")))
    stale_ext = [r["siena_original_label"] for r in ch_map if r["normalized_electrode_name"] in {"FC1","FC5","CP1","CP5","F9","FC2","FC6","CP2","CP6","F10"} and r["compatibility_status"] != "EXCLUDED_PN10_UNCONNECTED"]
    cfg_raw_text = CFG_PATH.read_text(encoding="utf-8")
    provisional_comment = "Status: PROVISIONAL" in cfg_raw_text
    record(
        "metadata_and_config_finalization",
        len(stale_ext) == 0 and not provisional_comment,
        f"stale_extended_channel_tags={len(stale_ext)}, provisional_config_comment={provisional_comment}",
    )

    # 7. Patient-level holdout split leakage check
    sp_pts = {}
    sp_recs = {}
    for s in ("train", "val", "test"):
        rows = list(csv.DictReader(open(SPLITS_DIR / f"siena_split_{s}.csv", encoding="utf-8")))
        sp_pts[s] = {r["patient_id"] for r in rows}
        sp_recs[s] = {r["recording_id"] for r in rows}
    pt_overlap = (
        len(sp_pts["train"] & sp_pts["val"])
        + len(sp_pts["train"] & sp_pts["test"])
        + len(sp_pts["val"] & sp_pts["test"])
    )
    rec_overlap = (
        len(sp_recs["train"] & sp_recs["val"])
        + len(sp_recs["train"] & sp_recs["test"])
        + len(sp_recs["val"] & sp_recs["test"])
    )
    union_recs = sp_recs["train"] | sp_recs["val"] | sp_recs["test"]
    record(
        "patient_holdout_split_integrity",
        pt_overlap == 0 and rec_overlap == 0 and union_recs == verified_recs,
        f"pt_overlap={pt_overlap}, rec_overlap={rec_overlap}, coverage={len(union_recs)}/{len(verified_recs)}",
    )

    # 8. LOPO-CV manifest integrity
    lopo_rows = list(csv.DictReader(open(SPLITS_DIR / "siena_lopo_cv_manifest.csv", encoding="utf-8")))
    folds = sorted({int(r["fold"]) for r in lopo_rows})
    lopo_leak = 0
    for f_id in folds:
        frows = [r for r in lopo_rows if int(r["fold"]) == f_id]
        te_p = {r["patient_id"] for r in frows if r["role"] == "test"}
        tr_p = {r["patient_id"] for r in frows if r["role"] == "train_pool"}
        if len(te_p) != 1 or not te_p.isdisjoint(tr_p):
            lopo_leak += 1
    record("lopo_cv_manifest_integrity", len(folds) == 14 and lopo_leak == 0, f"folds={len(folds)}, leaky_folds={lopo_leak}")

    # Save JSON evidence
    all_pass = all(c["status"] == "PASS" for c in checks if c["critical"])
    summary = {
        "overall_status": "PASS" if all_pass else "FAIL",
        "total_checks": len(checks),
        "passed": sum(1 for c in checks if c["status"] == "PASS"),
        "failed": sum(1 for c in checks if c["status"] == "FAIL"),
        "checks": checks,
    }
    OUT_JSON.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"\n=== FINAL VALIDATION: {summary['overall_status']} ({summary['passed']}/{summary['total_checks']} PASS) ===")
    print(f"Saved evidence: {OUT_JSON}")
    return 0 if all_pass else 1


if __name__ == "__main__":
    raise SystemExit(main())
