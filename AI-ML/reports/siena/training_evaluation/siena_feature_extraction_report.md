# Siena Stage 2 — Task 3: Feature Extraction Report

## 1. Methodology (Reused from CHB-MIT `phase3_features.py`)
- Extracted the exact same **21 base features** (time-domain, Welch PSD band powers & relative powers, spectral entropy, dominant frequency, and Hjorth activity/mobility/complexity), averaged across Siena's 19 core 10-20 channels.
- Fit `StandardScaler()` and `SelectKBest(score_func=f_classif, k=15)` on **training split ONLY** (zero leakage).
- Strictly filtered by `include_standard == True` (`83` boundary + `16` all-zero dropout windows excluded).

## 2. Extracted Split Shapes (Unified Balanced Cache, `max_nsz=30/rec`)
| Split | Total Windows | Seizure (`1`) | Non-Seizure (`0`) | Features | NaN/Inf |
|---|---:|---:|---:|---:|---:|
| `train` | 1154 | 344 | 810 | `15` | `0` |
| `val` | 234 | 84 | 150 | `15` | `0` |
| `test` | 331 | 91 | 240 | `15` | `0` |

## 3. Selected 15 Features & ANOVA F-Scores (Train Only)
| Feature | F-Score | Selected |
|---|---:|---|
| `std` | 182.211 | YES |
| `rms` | 182.186 | YES |
| `rel_theta` | 142.738 | YES |
| `gamma_pow` | 80.608 | YES |
| `beta_pow` | 60.572 | YES |
| `var` | 59.190 | YES |
| `hjorth_activity` | 59.190 | YES |
| `delta_pow` | 56.784 | YES |
| `theta_pow` | 41.337 | YES |
| `alpha_pow` | 41.245 | YES |
| `hjorth_mobility` | 24.871 | YES |
| `dominant_freq` | 17.770 | YES |
| `rel_alpha` | 6.607 | YES |
| `rel_delta` | 4.799 | YES |
| `rel_gamma` | 4.791 | YES |
| `skewness` | 2.648 | no |
| `hjorth_complexity` | 1.070 | no |
| `kurtosis` | 0.942 | no |
| `rel_beta` | 0.734 | no |
| `mean` | 0.259 | no |
| `spectral_entropy` | 0.022 | no |

## 4. Note on Scaling
- **ML features:** Extracted from original filtered physical EEG (Volts) and scaled with train-only `StandardScaler`.
- **DL caches:** Standardized per-window per-channel `(x - mean) / (std + 1e-6)` matching CHB-MIT `phase5_dl.py`.
- **Continuous evaluation:** Task 7/8 will additionally evaluate ALL 6 models on the **100% un-downsampled continuous test recordings** (`PN06-1..5`, `PN09-1..3` ≈ `18.9 h`) for true false-alarms/hour and event-level sensitivity.
