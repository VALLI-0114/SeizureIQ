# Siena Stage 2 — Task 7: Final Model Evaluation Report

## 1. Evaluation Design
- **Unified balanced test cache (`N=331`):** `91` seizure + `240` non-seizure windows (`PN06-1..5`, `PN09-1..3`, `max_nsz=30/rec`) — exact ML/DL parity.
- **Full continuous test set (`18.77 h` non-seizure across `8` recordings):** 100% un-downsampled continuous evaluation for **real false-alarm events/hour** (with 3-window smoothing) and **event-level seizure sensitivity**.

## 2. Combined Model Comparison (Sorted by Continuous ROC-AUC)
             model  n_test  accuracy  precision  recall  specificity     f1  roc_auc  tn  fp  fn  tp  cont_hours  cont_roc_auc  cont_f1  cont_recall  cont_spec  cont_precision  fa_events_per_hr  raw_fp_per_hr  event_sensitivity events_detected  cont_tn  cont_fp  cont_fn  cont_tp
      RandomForest     331    0.8218     0.7963  0.4725       0.9542 0.5931   0.8999 229  11  48  43       18.77        0.9081   0.1198       0.4725     0.9568          0.0686              5.59          31.11              0.750             6/8    12933      584       48       43
LogisticRegression     331    0.7613     0.5833  0.4615       0.8750 0.5153   0.8276 210  30  49  42       18.77        0.8083   0.0444       0.4615     0.8698          0.0233             20.13          93.75              0.750             6/8    11757     1760       49       42
           CNNLSTM     331    0.7976     0.7000  0.4615       0.9250 0.5563   0.8026 222  18  49  42       18.77        0.7962   0.0697       0.4615     0.9207          0.0377             11.24          57.10              0.875             7/8    12445     1072       49       42
               SVM     331    0.7613     0.6765  0.2527       0.9542 0.3680   0.8185 229  11  68  23       18.77        0.7915   0.0431       0.2527     0.9295          0.0236              8.31          50.76              0.625             5/8    12564      953       68       23
             CNN1D     331    0.7523     0.6000  0.2967       0.9250 0.3971   0.7585 222  18  64  27       18.77        0.7659   0.0753       0.2967     0.9557          0.0431              7.24          31.91              0.625             5/8    12918      599       64       27
        LightCNN1D     331    0.7069     0.4250  0.1868       0.9042 0.2595   0.6052 217  23  74  17       18.77        0.6182   0.0259       0.1868     0.9110          0.0139             11.03          64.08              0.375             3/8    12314     1203       74       17

## 3. Visualizations
- `AI-ML/visualizations/siena/eval/siena_roc_curves.png`
- `AI-ML/visualizations/siena/eval/siena_confusion_matrices.png`
- `AI-ML/visualizations/siena/eval/siena_dl_training_curves.png`
