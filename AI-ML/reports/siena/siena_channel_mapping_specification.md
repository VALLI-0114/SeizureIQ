# Siena Scalp EEG — Channel Audit & Mapping Specification

## 1. Dataset-Level Channel Findings (Measured from 41 EDF Headers)
- **Distinct raw channel labels observed:** 52
- **Distinct channel layouts / orderings:** 5
- **Patients with internal layout inconsistency:** None
- **Channel types observed (by unique label):** {'UNKNOWN_AUXILIARY_NUMERIC': 2, 'UNKNOWN': 13, 'SCALP_EEG': 33, 'ECG': 1, 'OTHER_PHYSIO': 2, 'AUXILIARY_ANNOTATION': 1}
- **Normalized SCALP_EEG channels common to ALL 41 recordings (29):**
  `['C3', 'C4', 'CP1', 'CP2', 'CP5', 'CP6', 'CZ', 'F10', 'F3', 'F4', 'F7', 'F8', 'F9', 'FC1', 'FC2', 'FC5', 'FC6', 'FP1', 'FP2', 'FZ', 'O1', 'O2', 'P3', 'P4', 'PZ', 'T3', 'T4', 'T5', 'T6']`
- **Normalized SCALP_EEG channels common to the 13 non-PN10 patients (29):**
  `['C3', 'C4', 'CP1', 'CP2', 'CP5', 'CP6', 'CZ', 'F10', 'F3', 'F4', 'F7', 'F8', 'F9', 'FC1', 'FC2', 'FC5', 'FC6', 'FP1', 'FP2', 'FZ', 'O1', 'O2', 'P3', 'P4', 'PZ', 'T3', 'T4', 'T5', 'T6']`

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
   - **CHB-MIT (SeizureIQ):** 18 longitudinal bipolar pairs (`FP1-F7, F7-T7, T7-P7, P7-O1, FP1-F3, F3-C3, C3-P3, P3-O1, FP2-F4, F4-C4, C4-P4, P4-O2, FP2-F8, F8-T8, T8-P8, P8-O2, FZ-CZ, CZ-PZ`).
   - **Strategy:** Retain a **dataset-specific common Siena 19-electrode 10-20 montage** (`FP1, FP2, F3, F4, C3, C4, P3, P4, O1, O2, F7, F8, T3, T4, T5, T6, FZ, CZ, PZ`) verified across ALL 14 patients (41/41 EDFs) with zero fabricated or interpolated channels.
   - **Critical signal-level finding on `PN10`:** Although all 41 EDF headers list 29 EEG labels, inspecting `PN10-1.edf` revealed that its 10 extended electrodes (`FC1, FC5, CP1, CP5, F9, FC2, FC6, CP2, CP6, F10`) exhibit ~109–116 µV std open-circuit mains pickup (identical to disconnected pins `P9, P10, 61, 62, 63, 64`), whereas the 19 standard 10-20 electrodes carry clean physiological EEG (~4–20 µV std; `Pz` ~49 µV). This directly matches `Seizures-list-PN10.txt`, which omits those 10 extended channels. Excluding them prevents floating-pin noise from corrupting all 14-patient modeling!
   - For future cross-dataset transfer learning with CHB-MIT (Stage 2+), bipolar re-referencing (`FP1-F7`, `F7-T7`, etc.) can be derived explicitly from the common unipolar Siena electrodes (subject to verifying reference sign/polarity convention).

## 3. Channel Order Diversity Across Recordings
- **Layout 1** (6 recordings, 35 channels, e.g. `PN00-1.edf`): `['EEG Fp1', 'EEG F3', 'EEG C3', 'EEG P3', 'EEG O1', 'EEG F7', 'EEG T3', 'EEG T5', 'EEG Fc1', 'EEG Fc5', 'EEG Cp1', 'EEG Cp5', 'EEG F9', 'EEG Fz', 'EEG Cz', 'EEG Pz', 'EEG Fp2', 'EEG F4', 'EEG C4', 'EEG P4', 'EEG O2', 'EEG F8', 'EEG T4', 'EEG T6', 'EEG Fc2', 'EEG Fc6', 'EEG Cp2', 'EEG Cp6', 'EEG F10', 'EKG EKG', 'SPO2', 'HR', '1', '2', 'MK']`
- **Layout 2** (2 recordings, 35 channels, e.g. `PN03-1.edf`): `['EEG Fp1', 'EEG F3', 'EEG C3', 'EEG P3', 'EEG O1', 'EEG F7', 'EEG T3', 'EEG T5', 'EEG Fc1', 'EEG Fc5', 'EEG Cp1', 'EEG Cp5', 'EEG F9', 'EEG Fz', 'EEG Cz', 'EEG Pz', 'EEG F4', 'EEG C4', 'EEG P4', 'EEG O2', 'EEG F8', 'EEG T4', 'EEG T6', 'EEG Fc2', 'EEG Fc6', 'EEG Cp2', 'EEG Cp6', 'EEG F10', 'EKG EKG', 'SPO2', 'HR', '1', '2', 'EEG FP2', 'MK']`
- **Layout 3** (8 recordings, 37 channels, e.g. `PN05-2.edf`): `['EEG Fp1', 'EEG F3', 'EEG C3', 'EEG P3', 'EEG O1', 'EEG F7', 'EEG T3', 'EEG T5', 'EEG Fc1', 'EEG Fc5', 'EEG Cp1', 'EEG Cp5', 'EEG F9', 'EEG Fz', 'EEG Cz', 'EEG Pz', 'EEG F4', 'EEG C4', 'EEG P4', 'EEG O2', 'EEG F8', 'EEG T4', 'EEG T6', 'EEG Fc2', 'EEG Fc6', 'EEG Cp2', 'EEG Cp6', 'EEG F10', 'EKG EKG', 'SPO2', 'HR', '1', '2', 'EEG FP2', 'EEG P9', 'EEG P10', 'MK']`
- **Layout 4** (17 recordings, 45 channels, e.g. `PN07-1.edf`): `['EEG Fp1', 'EEG F3', 'EEG C3', 'EEG P3', 'EEG O1', 'EEG F7', 'EEG T3', 'EEG T5', 'EEG Fc1', 'EEG Fc5', 'EEG Cp1', 'EEG Cp5', 'EEG F9', 'EEG Fz', 'EEG Cz', 'EEG Pz', 'EEG F4', 'EEG C4', 'EEG P4', 'EEG O2', 'EEG F8', 'EEG T4', 'EEG T6', 'EEG Fc2', 'EEG Fc6', 'EEG Cp2', 'EEG Cp6', 'EEG F10', 'EKG EKG', 'SPO2', 'HR', '1', '2', 'EEG FP2', 'EEG P9', 'EEG P10', 'B', 'C', 'D', 'PLET', '61', '62', '63', '64', 'MK']`
- **Layout 5** (8 recordings, 49 channels, e.g. `PN14-1.edf`): `['EEG Fp1', 'EEG F3', 'EEG C3', 'EEG P3', 'EEG O1', 'EEG F7', 'EEG T5', 'EEG Fc1', 'EEG Fc5', 'EEG Cp1', 'EEG Cp5', 'EEG F9', 'EEG Fz', 'EEG Pz', 'EEG F4', 'EEG C4', 'EEG P4', 'EEG O2', 'EEG F8', 'EEG T4', 'EEG T6', 'EEG Fc2', 'EEG Fc6', 'EEG Cp2', 'EEG Cp6', 'EEG F10', 'SPO2', 'HR', '1', '2', 'EEG FP2', 'EEG P9', 'EEG P10', 'PLET', '61', '62', '63', '64', 'EEG T3', 'EEG CZ', '3', '23', '33', '31', 'A', 'B', 'C', 'D', 'MK']`
