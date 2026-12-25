# SeizureIQ — Stage 1 Completion Report: Siena Scalp EEG Dataset Preparation

## 1. Project Overview
Stage 1 prepares the **Siena Scalp EEG Database (v1.0.0)** as a traceable, standardized, quality-audited dataset for subsequent SeizureIQ seizure detection and prediction model development. All Siena code, raw data, metadata, processed arrays, reports, and documentation are isolated from existing CHB-MIT modules (`AI-ML/src/`, `AI-ML/datasets/processed/`).

## 2. Official Dataset Source
- **Landing page:** https://physionet.org/content/siena-scalp-eeg/1.0.0/
- **Download endpoint:** https://physionet.org/files/siena-scalp-eeg/1.0.0/
- **Official checksums:** https://physionet.org/files/siena-scalp-eeg/1.0.0/SHA256SUMS.txt
- **DOI:** `10.13026/5d4a-j060`

## 3. Dataset Version & Citation
- **Version:** `1.0.0`
- **Citations:**
  - Detti, P. (2020). *Siena Scalp EEG Database* (version 1.0.0). PhysioNet. https://doi.org/10.13026/5d4a-j060
  - Detti, P., Vatti, G., & Zabalo Manrique de Lara, G. (2020). EEG Synchronization Analysis for Seizure Prediction: A Study on Data of Noninvasive Recordings. *Processes*, 8(7), 846.
  - Goldberger, A., et al. (2000). PhysioBank, PhysioToolkit, and PhysioNet. *Circulation*, 101(23), e215–e220.

## 4. License & Attribution
- **License:** Creative Commons Attribution 4.0 International (**CC BY 4.0**), preserved locally at `AI-ML/datasets/siena/raw/LICENSE.txt`.

## 5. Download Verification
- **Files listed in `SHA256SUMS.txt`:** `58` (`41` EDF recordings, `14` `Seizures-list-PNxx.txt` files, `RECORDS`, `subject_info.csv`, `LICENSE.txt`)
- **Independent SHA-256 verification (`verify_siena.py --strict`):** **`PASS: 58 / 58 | MISMATCH: 0 | MISSING: 0 | INCOMPLETE_PART: 0`**
- **Verified raw size:** `20.30 GiB` (`59` files on disk including `SHA256SUMS.txt`)
- **Artifacts:** `siena_download_log.csv`, `siena_checksum_verification.csv`, `siena_dataset_provenance.md`

## 6. Dataset Inventory Statistics
- **Total inventoried EDFs:** `41` (`Header OK: 41`, `Errors: 0`, `Missing: 0`)
- **Total recording duration:** **`141.02 hours` (`8,461.2 min`)**
- **Original sampling frequency:** `512.0 Hz` across all recordings/channels
- **Artifact:** `siena_recording_inventory.csv`

## 7. Patient & Recording Statistics
- **Patients:** `14` (`PN00, PN01, PN03, PN05, PN06, PN07, PN09, PN10, PN11, PN12, PN13, PN14, PN16, PN17`)
- **Total documented seizures (`subject_info.csv`):** `47`
- **Eligible processed recordings:** **`37 / 41`** (`12` patients complete; `PN00` has `4/5`, `PN10` has `4/6`, `PN14` has `3/4`)
- **Held recordings (`NEEDS_REVIEW`):** **`4 / 41`**

## 8. Annotation Extraction Methodology
Implemented in `extract_annotations.py` + `annotation_labeler.py`:
- Strict `HH.MM.SS` clock parsing (never decimal hours).
- Handled documented real-world quirks transparently:
  - Mixed `:` / `.` separators (`PN01_SZ1`, `PN12_SZ1`)
  - Stray whitespace inside hour (`PN10-7.8.9.edf`: `1 6.49.25`)
  - Single-EDF filename aliases (`PN01.edf` → `PN01-1.edf`, `PN11-.edf` → `PN11-1.edf`)
  - Letter `O` vs digit `0` typos (`PNO6-1/2/4.edf` → `PN06-1/2/4.edf`)
  - Inherited registration start/end (`PN12-1.2.edf` Seizure 2)
  - Midnight rollovers (`reg_end < reg_start` → `+86400s`)
- Ambiguous, out-of-bounds, and large header-vs-annotation timing mismatches (`>60s`) are promoted to blocking `MANUAL_REVIEW` and **never silently fixed or converted to negative labels**.

## 9. Annotation Validation Results
- **Expected (`subject_info.csv`):** `47` | **Parsed (`Seizures-list-PNxx.txt`):** `47` (100% per-patient count reconciliation)
- **Event statuses:** `VERIFIED = 25`, `VALID_WITH_WARNING = 18` (mostly exact `-20.0s` EDF export buffer), `MANUAL_REVIEW = 4`
- **Unannotated recordings:** `0`
- **Blocking review queue (held from automatic labeling):**
  1. `PN00-3.edf` (`PN00_SZ3`): offset `19.29.29` exceeds recording end `18.57.13` (`4425s > 2509s`)
  2. `PN10-2.edf` (`PN10_SZ2`): ambiguous offset `11.41.04 opure 11.40.43`
  3. `PN10-3.edf` (`PN10_SZ3`): dual onset `15.43.53 (CLINICAL ONSET); 15.43.59 (ELECTRIC ONSET)`
  4. `PN14-3.edf` (`PN14_SZ3`): `10,800s` (3.00 h) mismatch between text `16.17.45` and EDF header `19.17.45` (where `06.57.40 - 19.17.45 = 41,995s` matches exact EDF duration)

## 10. Channel Audit Results
- **EDF headers audited:** `41 / 41` (`52` distinct raw labels, `5` distinct channel layouts)
- **Key discovery #1 (text vs EDF discrepancy):** `Seizures-list-PNxx.txt` lists `Channel 5: 1`, whereas actual EDF headers correctly contain **`EEG O1`**. Numeric channels `'1'` and `'2'` are auxiliary/EKG-named channels and excluded.
- **Key discovery #2 (`PN10` floating extended pins):** Although all 41 EDF headers contain `29` EEG labels, signal inspection of `PN10-1.edf` proved its `10` extended electrodes (`FC1, FC5, CP1, CP5, F9, FC2, FC6, CP2, CP6, F10`) exhibit ~`109–116 µV` std open-circuit 50 Hz mains pickup (matching floating pins `P9, P10, 61–64`), whereas the `19` core 10-20 electrodes carry clean physiological EEG (~`4–20 µV` std; `Pz ~49 µV`).

## 11. Channel Harmonization Strategy
- Selected the **19 standard 10-20 scalp EEG electrodes** connected on all `14/14` patients (`41/41` EDFs):
  `['FP1', 'FP2', 'F3', 'F4', 'C3', 'C4', 'P3', 'P4', 'O1', 'O2', 'F7', 'F8', 'T3', 'T4', 'T5', 'T6', 'FZ', 'CZ', 'PZ']`
- Excluded all non-EEG channels (`EKG EKG`, `SPO2`, `HR`, `PLET`, `MK`, numeric auxiliary channels) and the `10` unconnected-in-`PN10` extended channels — zero fabrication or interpolation.
- Documented 10-20 vs 10-10 nomenclature (`T3/T4/T5/T6` vs `T7/T8/P7/P8`) and unipolar (Siena) vs longitudinal bipolar (CHB-MIT) reference differences in `siena_channel_mapping_specification.md`.

## 12. Preprocessing Configuration (`preprocessing_config.yaml`, version `siena-v1.0.0-prep-1`)
- Bandpass: Butterworth order-4 zero-phase SOS, `0.5–40.0 Hz`
- Conditional notch: `50 Hz`, bandwidth `2.0 Hz`, PSD ratio threshold `3.0` (flank `4.0 Hz`)
- Resampling: `512 Hz → 256 Hz` (`scipy.signal.resample_poly`, `up=1, down=2`)
- Windowing: `5 s` non-overlapping (`1,280` samples/channel), boundary policy `uncertain`
- Output format: **uncompressed float32 `.npz`** (chosen after benchmarking `PN01-1.edf`: zlib saved only ~14% (`810 vs 945 MiB`) while stalling writes by >50×)

## 13. Resampling & Filtering Methodology
- Executed **channel-by-channel** to keep peak RAM ~1.1 GiB on a laptop with ~3.8 GiB available RAM.
- Conditional 50 Hz notch applied before bandpass; `sosfiltfilt` applied over the full continuous recording prior to segmentation to prevent inter-window edge ringing.
- `resample_poly` uses Kaiser-windowed FIR anti-aliasing prior to 2× decimation.
- Conditional 50 Hz notch triggered on **`12 / 37`** processed recordings and skipped on **`25 / 37`**.

## 14. Window Segmentation Methodology
- Shape: `(N, 19, 1280)` (`float32`, Volts).
- Globally unique deterministic ID: `siena:<patient_id>:<recording_id>:s<start_sample>:siena-v1.0.0-prep-1`.

## 15. Seizure Labeling Policy
- `1 = SEIZURE`: window fully contained within verified seizure interval.
- `0 = NON_SEIZURE`: outside all verified seizure intervals in a recording with verified annotation coverage.
- `-1 = UNCERTAIN_BOUNDARY`: partially overlaps seizure onset or offset.
- `-2 = HELD_UNVERIFIED`: reserved for unverified/missing/ambiguous recordings (never leaked into processed training arrays).

## 16. Signal-Quality Methodology
Non-destructive flagging (`PASS`, `WARNING`, `MANUAL_REVIEW`, `INVALID`) across non-finite, flatline (`std < 0.1 µV`), high-amp (`> 500 µV`), extreme-amp (`> 1500 µV`), peak-to-peak (`> 2000 µV`), excessive variance (`> 100,000 µV²`), HF noise ratio (`> 0.35`), and raw discontinuity checks. High-amplitude windows are preserved and never auto-deleted.

- **Full-dataset audit (`37` recordings, `89,168` windows):**
  - Recording flags: `PASS=0`, `WARNING=13`, `MANUAL_REVIEW=24`, `INVALID=0`
  - Window flags: `flatline=6,292`, `high_amp=8,472`, `extreme_amp=4,434`, `high_ptp=4,918`, `noisy=10,641`, `nonfinite=0`

## 17. Pilot Processing Results
`5 / 5` representative recordings passed (`PN00-1`, `PN06-1`, `PN10-1`, `PN12-1.2`, `PN14-1`) in `1m 42s`, with conditional 50 Hz notch firing cleanly on `PN06-1.edf` (`ratio=4.012`). Visual inspection of `PN00-1_seizure_segment.png` and `PN06-1_seizure_segment.png` confirmed exact ictal onset alignment with the annotation markers.

## 18. Full Batch-Processing Results
- **Total inventoried:** `41`
- **`PROCESSED`:** **`37`** (`19m 22s`, `0` failed, `0` invalid, `8.09 GiB` total)
- **`NEEDS_REVIEW`:** **`4`**
- **`HELD`:** `0`
- **`FAILED`:** `0`

## 19. Excluded & Review-Held Recordings
| Recording | Patient | Status | Reason |
|---|---|---|---|
| `PN00-3.edf` | `PN00` | `NEEDS_REVIEW` | Seizure 3 offset `19.29.29` exceeds recording end `18.57.13` |
| `PN10-2.edf` | `PN10` | `NEEDS_REVIEW` | Ambiguous Seizure 2 offset (`11.41.04 opure 11.40.43`) |
| `PN10-3.edf` | `PN10` | `NEEDS_REVIEW` | Dual onset (`15.43.53 (CLINICAL); 15.43.59 (ELECTRIC)`) |
| `PN14-3.edf` | `PN14` | `NEEDS_REVIEW` | 3-hour timing mismatch (`16.17.45` text vs `19.17.45` EDF header) |

## 20. Final Dataset Statistics
- **Total validated windows:** **`89,168`**
- **`SEIZURE (1)`:** **`495`** (`0.5551%`)
- **`NON_SEIZURE (0)`:** **`88,600`** (`99.3630%`)
- **`UNCERTAIN_BOUNDARY (-1)`:** **`73`** (`0.0819%`)
- **Disk usage (`D:\` free space remaining: `193.80 GiB`):** `raw = 20.30 GiB`, `processed = 8.09 GiB`, `pilot = 0.67 GiB`

## 21. Integrity Validation Results (`validate_outputs.py`)
Re-opened all **`37 / 37`** NPZ files from disk:
- Shape errors: `0` | sfreq errors: `0` | Channel order errors: `0`
- Non-finite files: `0` | Invalid labels: `0` | Metadata parity mismatches: `0`
- Config version mismatches: `0` | Duplicate global window IDs: `0`
- **Overall Integrity Gate:** **`PASS — ALL CHECKS SATISFIED`**

## 22. Patient-Independent Split Results (`create_patient_splits.py`, seed `42`)
| Split | Patients | Patient IDs | Recs | Seizure | Non-Seizure | Boundary | Seizure % (excl. bnd) |
|---|---|---|---|---|---|---|---|
| `train` | `10` | `PN00, PN03, PN05, PN07, PN10, PN11, PN12, PN14, PN16, PN17` | `25` | `330` | `59,217` | `51` | `0.5542%` |
| `val` | `2` | `PN01, PN06` | `6` | `77` | `18,314` | `12` | `0.4187%` |
| `test` | `2` | `PN09, PN13` | `6` | `88` | `11,069` | `10` | `0.7887%` |

- Patient & recording overlap: **`0`**
- **Status:** `PROVISIONAL_VALID_WITH_SMALL_COHORT_LIMITATION` (with only `14` patients, Stage 2 should use **Leave-One-Patient-Out CV (LOPO-CV)** or **5-/7-fold patient-grouped CV** as primary benchmark).

## 23. Package Versions & Environment
- **OS:** Windows 11 (`10.0.26300`), AMD64, 16 logical CPUs, `15.70 GiB` RAM
- **Python:** `3.13.3`
- **Packages:** `numpy 2.4.2`, `pandas 2.3.3`, `scipy 1.16.3`, `mne 1.13.2`, `matplotlib 3.10.8`, `pyyaml 6.0.3`, `scikit-learn 1.8.0`, `torch 2.9.1`, `requests 2.32.5`

## 24. Exact Reproduction Commands
Run from `d:/FINALYEAR-1/SeizureIQ/AI-ML/preprocessing/siena`:
```powershell
python download_siena.py --max-workers 8
python verify_siena.py --strict
python build_inventory.py
python extract_annotations.py
python audit_channels.py
python pilot_validation.py
python batch_preprocessor.py
python validate_outputs.py
python create_patient_splits.py
python -m unittest discover -s tests -v
```

## 25. Known Limitations & Unresolved Issues
1. **4 recordings held in `NEEDS_REVIEW`** (`PN00-3`, `PN10-2`, `PN10-3`, `PN14-3`) awaiting clinician/author verification of annotation typos/ambiguities.
2. **Severe class imbalance (`~0.56%` seizure windows)** requires class weighting, focal loss, or balanced batch sampling in Stage 2.
3. **Small cohort size (`14` patients)** makes single 70/15/15 splits high-variance; LOPO-CV or patient-grouped k-fold CV is recommended for primary Stage 2 evaluation.
4. **High flagged-window rate (`24/37` recordings `MANUAL_REVIEW`)** is driven primarily by transient movement/electrode artifacts and low-voltage flatline flags in long overnight recordings; all arrays are preserved with per-window flags in `quality_flags` so Stage 2 can evaluate filtering sensitivity ablations cleanly.
5. **Cross-dataset harmonization with CHB-MIT:** Siena EDFs are referential/unipolar (10-20 labels), whereas CHB-MIT is longitudinal bipolar (10-10 labels). Explicit bipolar derivation is deferred to Stage 2 cross-dataset experiments.
