# Final Model Comparison Report (Unified Test Set, N = 781)

## 1. Resolution of Test-Set Mismatch
- Previously, ML models were evaluated on 1,699 windows (`max_nsz=30`) while DL models were evaluated on 781 windows (`max_nsz=12`).
- All 6 models are now evaluated on the **exact same 781 patient-independent test windows** (169 seizure, 612 non-seizure; 1.085 hours).

## 2. Unified Test-Set Results
             model  n_test  accuracy  precision  recall  specificity     f1  roc_auc  fa_per_hr  tn  fp  fn  tp
           CNNLSTM     781    0.7439     0.4279  0.5444       0.7990 0.4792   0.6945     113.39 489 123  77  92
             CNN1D     781    0.7618     0.4497  0.4497       0.8480 0.4497   0.6651      85.74 519  93  93  76
        LightCNN1D     781    0.6735     0.3307  0.4970       0.7222 0.3972   0.5711     156.72 442 170  85  84
LogisticRegression     781    0.7836     0.0000  0.0000       1.0000 0.0000   0.4935       0.00 612   0 169   0
      RandomForest     781    0.7836     0.0000  0.0000       1.0000 0.0000   0.5212       0.00 612   0 169   0
               SVM     781    0.7836     0.0000  0.0000       1.0000 0.0000   0.5065       0.00 612   0 169   0

## 3. Final Model Selection
- **Selected Model:** `CNNLSTM` (highest F1 = 0.4792, Accuracy = 0.7439, Specificity = 0.799).
- **Plots:** `AI-ML/visualizations/eval/unified_roc_curves.png`, `AI-ML/visualizations/eval/unified_confusion_matrices.png`
