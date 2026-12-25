# Siena Stage 2 — Task 2: Exploratory Data Analysis (EDA) Report

## 1. Dataset Overview
- **Verified recordings:** `40` across `14` patients (`PN00–PN17`)
- **Total windows:** `101,019` (`non_seizure=100,417`, `seizure=519`, `boundary=83`)
- **Class imbalance:** **`0.5142%`** seizure (approx. **`1 : 193`** imbalance)
- **Model-ready windows (`include_standard`):** `100,920`
- **Sampled for spectral/waveform EDA:** `519` seizure windows vs `800` stratified non-seizure windows (`max 20/recording`).

## 2. Key Spectral & Statistical Findings
- **Seizure vs Non-Seizure mean RMS (µV):** `56.15` vs `14.90` (**`3.77x`** higher during ictal windows)
- **Seizure-to-Non-Seizure band power ratios:** Delta: 19.55x, Theta: 46.47x, Alpha: 50.58x, Beta: 34.76x, Gamma: 24.30x
- **40 Hz lowpass & 50 Hz notch confirmed** cleanly in `psd_comparison.png`.
- **Strong spatial coherence** across adjacent ipsilateral electrodes visible in `channel_correlation_heatmap.png`.
- **Quality distribution:** `INCLUDE_CLEAN=80,502`, `INCLUDE_WITH_WARNING=9,446`, `INCLUDE_REVIEW_FLAGGED=10,972`, `EXCLUDE_BOUNDARY_AMBIGUOUS=83`, `EXCLUDE_ALL_ZERO_DROPOUT=16`.

## 3. Generated Visualizations (`AI-ML/visualizations/siena/eda/`)
1. `class_distribution.png`
2. `patient_seizure_distribution.png`
3. `signal_quality_summary.png`
4. `seizure_sample.png`
5. `non_seizure_sample.png`
6. `channel_19_analysis.png`
7. `amplitude_distribution.png`
8. `psd_comparison.png`
9. `band_power_comparison.png`
10. `feature_distributions.png`
11. `channel_correlation_heatmap.png`
