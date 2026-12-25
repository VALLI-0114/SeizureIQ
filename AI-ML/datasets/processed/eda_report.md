# Comprehensive Exploratory Data Analysis (EDA) Report (SeizureIQ)

## 1. Class Distribution
- **Total 5s windows:** 698535
- **Seizure windows:** 2081 (0.298%)
- **Non-seizure windows:** 696454
- **Plot:** `AI-ML/visualizations/eda/class_distribution.png`

## 2. 18-Channel & Amplitude Analysis
- Seizure windows exhibit substantially higher amplitude variance across all 18 standardized bipolar channels than non-seizure windows.
- **Plots:** `channel_18_analysis.png`, `amplitude_distribution.png`, `seizure_sample.png`, `non_seizure_sample.png`

## 3. Frequency-Domain & Band-Power Analysis
- Seizure activity shows elevated power across Delta (0.5–4 Hz), Theta (4–8 Hz), Alpha (8–13 Hz), Beta (13–30 Hz), and Gamma (30–40 Hz) bands.
- **Plots:** `psd_comparison.png`, `band_power_comparison.png`

## 4. Patient-Wise Seizure Distribution
- All 24 patients contribute to the dataset, with seizure counts ranging from 11 windows (`chb16`) to 382 windows (`chb15`).
- **Plot:** `patient_seizure_distribution.png`

## 5. Statistical Feature Distributions
- Selected time, frequency, and Hjorth features show clear distributional separation between seizure and non-seizure classes.
- **Plot:** `feature_distributions.png`

## 6. Signal-Quality & Artifact Analysis
- **Flatline-flagged windows (`< 0.1 µV`):** 456
- **High-amplitude-flagged windows (`> 500 µV`):** 148464
- **Extreme-amplitude windows (`> 1500 µV`):** 6389
- **Recordings flagged for manual review (`> 20%` flagged):** 256 / 673
- **Plot:** `signal_quality_summary.png`
