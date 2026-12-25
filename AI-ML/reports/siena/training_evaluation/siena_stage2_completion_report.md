# SeizureIQ — Stage 2 Completion Report: Siena Scalp EEG ML/DL Training & Evaluation

## 1. Executive Summary
All 10 Stage 2 tasks reproducing the CHB-MIT ML/DL pipeline on the verified **Siena Scalp EEG v1.0.0** dataset (`40` recordings, `14` patients, `100,920` model-ready 5s windows) are complete.

- **Best overall model:** **`RandomForest`** (`cont_roc_auc=0.9081`, unified `F1=0.5931`, `Acc=0.8218`, `Spec=0.9568`, event sensitivity `75.0%` (`6/8`), `5.59` FA events/hr over **`18.77 h`** continuous unseen EEG)
- **Best deep learning model:** **`CNNLSTM`** (`cont_roc_auc=0.7962`, unified `F1=0.5563`, highest event sensitivity **`87.5%` (`7/8`)**, `11.24` FA events/hr)

## 2. Dataset Statistics (Task 1 & Task 4)
- **Source:** Verified Stage 1 Siena NPZs (`AI-ML/datasets/siena/processed/`, `40/41` EDFs; `PN00-3.edf` excluded with justification in Stage 1).
- **Shape & sampling rate:** `(N, 19, 1280)` (`19` core 10-20 unipolar scalp electrodes, `256.0 Hz`, `5.0 s`).
- **Channel difference vs CHB-MIT:** CHB-MIT uses `18` longitudinal bipolar pairs (`(N, 18, 1280)`); Siena uses `19` verified unipolar 10-20 channels (`(N, 19, 1280)`). Zero channels were fabricated or dropped.
- **Total / model-ready windows:** `101,019` total (`83` boundary + `16` all-zero dropout excluded) → **`100,920` model-ready** (`519` seizure / `100,401` non-seizure).
- **Integrity:** `0` corrupted, `0` non-finite, `0` duplicate window IDs, `0` cross-split patient overlap (`seed=42`).
- **Patient-independent splits:**
  - `train`: `10` pts (`PN00, PN01, PN03, PN05, PN07, PN10, PN11, PN13, PN14, PN16`), `27` recs, `344` sz / `78,913` non-sz
  - `val`: `2` pts (`PN12, PN17`), `5` recs, `84` sz / `7,987` non-sz
  - `test`: `2` pts (`PN06, PN09`), `8` recs, `91` sz / `13,517` non-sz (`18.77 h` continuous non-seizure EEG)

## 3. EDA Findings (Task 2 — `eda_report.md`, `11` PNGs)
- **Seizure vs Non-Seizure mean RMS:** **`56.15 µV`** vs **`14.90 µV`** (`3.77×` higher)
- **Band power ratios (Seizure / Non-Seizure):** Delta `19.55×`, Theta `46.47×`, Alpha `50.58×`, Beta `34.76×`, Gamma `24.30×`
- Strong ipsilateral electrode correlation during ictal epochs (`channel_correlation_heatmap.png`).
- Severe class imbalance (`0.5143%` seizure windows).

## 4. Feature Extraction (Task 3 — `siena_feature_extraction_report.md`)
- Reused exact `21` base features from CHB-MIT `phase3_features.py` (averaged across 19 channels).
- Fit `StandardScaler` + `SelectKBest(f_classif, k=15)` on **training split only** (`0` NaN/Inf).
- **Selected 15 features:** `['std', 'var', 'rms', 'delta_pow', 'theta_pow', 'alpha_pow', 'beta_pow', 'gamma_pow', 'rel_delta', 'rel_theta', 'rel_alpha', 'rel_gamma', 'dominant_freq', 'hjorth_activity', 'hjorth_mobility']`.
- Balanced split cache (`max_nsz=30/rec`, all seizure windows kept): `train=1,154 (344 sz)`, `val=234 (84 sz)`, `test=331 (91 sz)`.

## 5. ML & DL Training Configurations (Tasks 5 & 6)
- **Traditional ML (`siena_ml_training.py`, `class_weight='balanced'`, tuned on val F1):**
  - `LogisticRegression` (`C=0.1`): Val F1=`0.8444`, Recall=`0.9048`, Spec=`0.8667`, AUC=`0.9587`
  - `RandomForest` (`n_estimators=100, max_depth=10`): Val F1=`0.7730`, Recall=`0.7500`, Spec=`0.8933`, AUC=`0.9344`
  - `SVM` (`C=5.0, rbf`): Val F1=`0.8079`, Recall=`0.7262`, Spec=`0.9600`, AUC=`0.9512`
- **Deep Learning (`siena_dl_training.py`, `in_channels=19`, per-window z-score, `BCEWithLogitsLoss(pos_weight=2.35)`, `AdamW(lr=1e-3, wd=1e-4)`, `epochs=12`, `batch=64`, `seed=42`):**
  - `Siena_CNN1D` (best ep `6`): Val AUC=`0.9386`, F1=`0.8344`, Recall=`0.7500` (`7.91 s`)
  - `Siena_CNNLSTM` (best ep `9`): Val AUC=`0.9378`, F1=`0.8090`, Recall=`0.8571` (`8.31 s`)
  - `Siena_LightCNN1D` (best ep `12`): Val AUC=`0.8781`, F1=`0.7226`, Recall=`0.6667` (`2.45 s`)

## 6. Final Unified & Full Continuous Test Evaluation (Tasks 7 & 8)
| Model | Cache Acc | Cache Prec | Cache Rec | Cache Spec | Cache F1 | Cache AUC | Cont. AUC (18.77h) | Cont. Spec | Event Sens | FA events/hr |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **`RandomForest`** | **0.8218** | **0.7963** | **0.4725** | **0.9542** | **0.5931** | **0.8999** | **0.9081** | **0.9568** | 0.750 (6/8) | **5.59** |
| `LogisticRegression` | 0.7613 | 0.5833 | 0.4615 | 0.8750 | 0.5153 | 0.8276 | 0.8083 | 0.8698 | 0.750 (6/8) | 20.13 |
| `CNNLSTM` | 0.7976 | 0.7000 | 0.4615 | 0.9250 | 0.5563 | 0.8026 | 0.7962 | 0.9207 | **0.875 (7/8)** | 11.24 |
| `SVM` | 0.7613 | 0.6765 | 0.2527 | 0.9542 | 0.3680 | 0.8185 | 0.7915 | 0.9295 | 0.625 (5/8) | 8.31 |
| `CNN1D` | 0.7523 | 0.6000 | 0.2967 | 0.9250 | 0.3971 | 0.7585 | 0.7659 | 0.9557 | 0.625 (5/8) | 7.24 |
| `LightCNN1D` | 0.7069 | 0.4250 | 0.1868 | 0.9042 | 0.2595 | 0.6052 | 0.6182 | 0.9110 | 0.375 (3/8) | 11.03 |

*Key insight:* While `LogisticRegression` scored highest on the small 2-patient validation set (`AUC=0.9587`), **`RandomForest` generalized dramatically better on the full 18.77 h unseen continuous test recordings** (`AUC=0.9081`, `5.59` FA/hr vs `20.13` FA/hr).

## 7. Model Packaging & Real Inference Testing (Task 9)
- Packaged: `AI-ML/models/siena/siena_model_config.json`, `AI-ML/models/siena/ml/RandomForest.pkl`, `AI-ML/models/siena/Siena_best_model.pt` (`CNNLSTM`), `AI-ML/training_evaluation/siena/siena_inference.py`, `AI-ML/models/siena/siena_model_usage.md`.
- Smoke tests on real held-out `PN06-1.npz` windows:
  - `SEIZURE` window → `prob=0.7957`, `is_seizure=True`, `prediction='SEIZURE'`
  - `NON_SEIZURE` window → `prob=0.1706`, `is_seizure=False`, `prediction='NON_SEIZURE'`

## 8. Limitations & Next Steps
1. **High false-alarm rate under extreme continuous imbalance (`0.67%`):** Post-processing calibration (threshold tuning on validation, longer persistence smoothing, patient-adaptive baseline normalization) should reduce `5.59` FA/hr below clinical target `<1–2` FA/hr.
2. **2-patient holdout test set (`PN06`, `PN09`):** Re-evaluate top architectures using the prepared **14-fold LOPO-CV manifest** (`siena_lopo_cv_manifest.csv`) for publication-grade variance estimates.
3. **Training cache size (`1,154` windows):** DL models (`CNNLSTM` already caught `7/8` events!) will benefit strongly from larger hard-negative sampling and data augmentation in future tuning iterations.
4. **Research disclaimer:** Academic research prototype, not a clinically validated diagnostic device.

## 9. Complete Deliverables Index
- **Scripts (`AI-ML/training_evaluation/siena/`):** `siena_dataset_validation.py`, `complete_siena_eda.py`, `siena_feature_extraction.py`, `siena_ml_training.py`, `siena_dl_training.py`, `siena_unified_final_evaluation.py`, `siena_inference.py`
- **Features & splits:** `AI-ML/datasets/siena/features/siena_{train,val,test}_features.csv`, `scaler.joblib`, `selector.joblib`, `selected_features.json`, `AI-ML/datasets/siena/splits/siena_split_manifest.csv`
- **Models:** `AI-ML/models/siena/ml/{LogisticRegression,RandomForest,SVM}.pkl`, `siena_ml_comparison.csv`, `AI-ML/models/siena/dl/{Siena_CNN1D,Siena_CNNLSTM,Siena_LightCNN1D}.pt`, `siena_dl_training_history.csv`, `AI-ML/models/siena/{Siena_best_model.pt,siena_model_config.json,siena_model_usage.md}`
- **Visualizations:** `11` EDA PNGs (`AI-ML/visualizations/siena/eda/`), `3` Eval PNGs (`AI-ML/visualizations/siena/eval/`)
- **Reports (`AI-ML/reports/siena/training_evaluation/`):** `siena_dataset_validation_report.md`, `siena_split_audit_report.md`, `eda_report.md`, `siena_feature_extraction_report.md`, `siena_final_model_comparison.csv`, `siena_unified_comparison.csv`, `siena_model_comparison.csv`, `siena_final_evaluation_report.md`, `siena_unified_evaluation_report.md`, `siena_stage2_completion_report.md`
