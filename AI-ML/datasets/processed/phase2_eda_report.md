# Phase 2: Exploratory Data Analysis (EDA) Report

## 1. Class Distribution
- **Total 5s windows:** 698535
- **Seizure windows:** 2081 (0.298%)
- **Non-seizure windows:** 696454 (99.702%)

## 2. Amplitude Statistics (Sampled Windows, in µV)
- **Seizure:** mean=-0.047, median=0.213, std=127.33, var=16213.92
- **Non-Seizure:** mean=-0.088, median=-0.124, std=44.53, var=1982.60

## 3. Frequency-Band Power (Welch PSD)
            band  seizure_power  non_seizure_power
Delta (0.5-4 Hz)   4.097907e-09       7.831335e-10
  Theta (4-8 Hz)   3.486335e-09       1.998643e-10
 Alpha (8-13 Hz)   1.766141e-09       5.684728e-11
 Beta (13-30 Hz)   1.802921e-09       9.650418e-11
Gamma (30-40 Hz)   6.109390e-10       5.631837e-11

## 4. Patient-Wise Window Distribution
patient_id  seizure_windows  non_seizure_windows
     chb01               83                29104
     chb02               32                25354
     chb03               73                27275
     chb04               72               112280
     chb05              107                27966
     chb06               23                48009
     chb07               64                48209
     chb08              180                14215
     chb09               52                48806
     chb10               82                35919
     chb11              160                24886
     chb12              178                14677
     chb13               97                23641
     chb14               26                18680
     chb15              382                28393
     chb16               11                13656
     chb17               56                15064
     chb18               57                25588
     chb19               46                21497
     chb20               53                19805
     chb21               36                23594
     chb22               39                22279
     chb23               82                19031
     chb24               90                 8526

## 5. Visualizations Saved
- `AI-ML/visualizations/eda/class_distribution.png`
- `AI-ML/visualizations/eda/seizure_sample.png`
- `AI-ML/visualizations/eda/non_seizure_sample.png`
- `AI-ML/visualizations/eda/psd_comparison.png`