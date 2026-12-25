# Siena Scalp EEG — Annotation Extraction & Validation Report

## 1. Summary Counts (Actual Measured Values)
- **Total inventoried EDF recordings:** 41
- **Total seizures documented in `subject_info.csv`:** 47
- **Total seizure blocks parsed from `Seizures-list-PNxx.txt`:** 47
- **Verified seizure events (`VERIFIED`):** 25
- **Verified with non-blocking warning (`VALID_WITH_WARNING`):** 18
- **Held for manual review (`MANUAL_REVIEW`):** 4
- **Recordings with verified annotation coverage:** 37
- **Recordings held due to annotation review:** 4
- **Recordings with NO annotation entry (NEVER labeled seizure-free):** 0

## 2. Per-Patient Seizure Count Reconciliation (`subject_info.csv` vs Parsed)
| Patient | Expected (`subject_info.csv`) | Parsed (`Seizures-list`) | Status |
|---|---|---|---|
| PN00 | 5 | 5 | OK |
| PN01 | 2 | 2 | OK |
| PN03 | 2 | 2 | OK |
| PN05 | 3 | 3 | OK |
| PN06 | 5 | 5 | OK |
| PN07 | 1 | 1 | OK |
| PN09 | 3 | 3 | OK |
| PN10 | 10 | 10 | OK |
| PN11 | 1 | 1 | OK |
| PN12 | 4 | 4 | OK |
| PN13 | 3 | 3 | OK |
| PN14 | 4 | 4 | OK |
| PN16 | 2 | 2 | OK |
| PN17 | 2 | 2 | OK |

## 3. Blocking Manual-Review Queue
- **`PN00 / PN00-3.edf`** (`PN00_SZ3`): `DURATION_MISMATCH(-20.0s);OFFSET_EXCEEDS_EDF_DURATION(4425.0>2509.0s);OFFSET_EXCEEDS_REG_DURATION(4425.0>2489.0s)` — raw onset `18.28.29`, offset `19.29.29`
- **`PN10 / PN10-2.edf`** (`PN10_SZ2`): `SZ_END_AMBIGUOUS;DURATION_MISMATCH(-20.0s)` — raw onset `11.40.13`, offset `11.41.04 opure 11.40.43`
- **`PN10 / PN10-3.edf`** (`PN10_SZ3`): `SZ_START_AMBIGUOUS` — raw onset `15.43.53 (CLINICAL ONSET); 15.43.59 (ELECTRIC ONSET)`, offset `15.45.02`
- **`PN14 / PN14-3.edf`** (`PN14_SZ3`): `DURATION_MISMATCH(10800.0s);START_TIME_MISMATCH_VS_EDF_HDR(-10800.0s)` — raw onset `21.10.05`, offset `21.10.46`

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
