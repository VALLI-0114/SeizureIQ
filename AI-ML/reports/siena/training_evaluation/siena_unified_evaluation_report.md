# Siena Stage 2 — Task 8: Unified Evaluation Report

## 1. Best-Performing Siena Model
- **Selected best overall model:** **`RandomForest`** (`cont_roc_auc=0.9081`, `event_sensitivity=0.75` (6/8), `fa_events_per_hr=5.59`, unified `F1=0.5931`, `Recall=0.4725`, `Specificity=0.9542`)
- **Best deep learning model (packaged to `Siena_best_model.pt`):** **`CNNLSTM`** (`cont_roc_auc=0.7962`, `event_sensitivity=0.875`, `fa_events_per_hr=11.24`)

## 2. Unified Results Table
             model  n_test  accuracy  precision  recall  specificity     f1  roc_auc  tn  fp  fn  tp  cont_hours  cont_roc_auc  cont_f1  cont_recall  cont_spec  cont_precision  fa_events_per_hr  raw_fp_per_hr  event_sensitivity events_detected  cont_tn  cont_fp  cont_fn  cont_tp
      RandomForest     331    0.8218     0.7963  0.4725       0.9542 0.5931   0.8999 229  11  48  43       18.77        0.9081   0.1198       0.4725     0.9568          0.0686              5.59          31.11              0.750             6/8    12933      584       48       43
LogisticRegression     331    0.7613     0.5833  0.4615       0.8750 0.5153   0.8276 210  30  49  42       18.77        0.8083   0.0444       0.4615     0.8698          0.0233             20.13          93.75              0.750             6/8    11757     1760       49       42
           CNNLSTM     331    0.7976     0.7000  0.4615       0.9250 0.5563   0.8026 222  18  49  42       18.77        0.7962   0.0697       0.4615     0.9207          0.0377             11.24          57.10              0.875             7/8    12445     1072       49       42
               SVM     331    0.7613     0.6765  0.2527       0.9542 0.3680   0.8185 229  11  68  23       18.77        0.7915   0.0431       0.2527     0.9295          0.0236              8.31          50.76              0.625             5/8    12564      953       68       23
             CNN1D     331    0.7523     0.6000  0.2967       0.9250 0.3971   0.7585 222  18  64  27       18.77        0.7659   0.0753       0.2967     0.9557          0.0431              7.24          31.91              0.625             5/8    12918      599       64       27
        LightCNN1D     331    0.7069     0.4250  0.1868       0.9042 0.2595   0.6052 217  23  74  17       18.77        0.6182   0.0259       0.1868     0.9110          0.0139             11.03          64.08              0.375             3/8    12314     1203       74       17

## 3. Key Differences from CHB-MIT Evaluation Protocol
1. **Channels:** Siena uses **19 unipolar 10-20 channels** vs CHB-MIT's **18 longitudinal bipolar pairs**.
2. **Real continuous FA/hr:** CHB-MIT Stage 2 calculated `fa_per_hr` on a downsampled `1.085 h` cache (`781` windows). Here we report **both** unified cache metrics **and** true **18.9 h continuous-recording** FA/hr and event-level sensitivity!
3. **Cohort size:** Siena has `14` patients (`2` test patients: `PN06`, `PN09`), so holdout estimates have higher variance than CHB-MIT (`24` patients). Use `siena_lopo_cv_manifest.csv` for future publication-grade benchmarking.
4. **Powerline & reference:** Siena uses European `50 Hz` conditional notch + referential montage vs CHB-MIT `60 Hz` notch + bipolar montage.
