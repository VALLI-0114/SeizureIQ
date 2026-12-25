# Siena Scalp EEG — Final Window Data-Quality & Disposition Policy

## 1. Policy Summary (Actual Measured Counts Across All 101019 Processed Windows)
Categories below are **mutually exclusive** in `model_ready_disposition` inside `siena_window_quality_manifest.csv`:

| Disposition | Count | % of Total | Seizure Win | `include_standard` | `include_strict` | Rationale |
|---|---:|---:|---:|---|---|---|
| `INCLUDE_CLEAN` | 80502 | 79.69% | 339 | True | True | Verified label (`0`/`1`), quality `PASS` |
| `INCLUDE_WITH_WARNING` | 9446 | 9.35% | 73 | True | True | Verified label (`0`/`1`), mild amplitude (`500–1500 µV`) or HF ratio warning; physiologically valid |
| `INCLUDE_REVIEW_FLAGGED` | 10972 | 10.86% | 107 | True | False | Verified label (`0`/`1`), non-dropout `MANUAL_REVIEW` (often genuine high-amplitude ictal discharges/muscle — **retained in standard set to avoid losing ~21% of seizure windows**) |
| `EXCLUDE_BOUNDARY_AMBIGUOUS` | 83 | 0.08% | 0 | False | False | Partial overlap with seizure onset/offset or disputed annotation interval (`PN10-2` `opure` tail, `PN10-3` pre-electric overlap); excluded from supervised training |
| `EXCLUDE_ALL_ZERO_DROPOUT` | 16 | 0.02% | 0 | False | False | Dead-zero acquisition dropout (`std < 1e-12 V`, contiguous 80 s gap in `PN10-7.8.9.edf`, `450–530 s`; 8 exact-zero windows + 8 near-zero filter-ringing windows); permanently excluded from model-ready data |

## 2. Model-Ready Totals
- **`include_standard = True` (recommended baseline):** **100920** windows (519 seizure / 100401 non-seizure, seizure rate **0.5143%**)
- **`include_strict = True` (artifact-sensitivity ablation):** **89948** windows (412 seizure / 89536 non-seizure, seizure rate **0.4580%**)
- **Class imbalance policy:** Master NPZ arrays are **never** artificially oversampled or duplicated. Stage 2 must apply class weighting, focal loss, or patient-level balanced batching inside training folds only.

## 3. Overlap Explanation
- **Raw quality flag counts** (`PASS=80565`, `WARNING=9457`, `MANUAL_REVIEW=10997`) **overlap** with `label == -1` (`UNCERTAIN_BOUNDARY`) and `is_all_zero_dropout == True` (`16` windows).
- **`model_ready_disposition`** resolves all overlaps cleanly by priority: `EXCLUDE_ALL_ZERO_DROPOUT` > `EXCLUDE_BOUNDARY_AMBIGUOUS` > `INCLUDE_CLEAN` / `INCLUDE_WITH_WARNING` / `INCLUDE_REVIEW_FLAGGED`.
