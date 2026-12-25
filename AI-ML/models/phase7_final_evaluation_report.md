# Phase 7: Final Test-Set Evaluation & Model Comparison

             model  accuracy  precision  recall  specificity     f1  roc_auc  fa_per_hr   tn  fp  fn  tp
      RandomForest    0.7210     0.2128  0.6686       0.7268 0.3229   0.7941     177.14 1112 418  56 113
LogisticRegression    0.6780     0.2009  0.7515       0.6699 0.3171   0.7890     214.01 1025 505  42 127
           CNNLSTM    0.7439     0.4279  0.5444       0.7990 0.4792   0.6945     113.39  489 123  77  92
               SVM    0.7198     0.0907  0.2012       0.7771 0.1250   0.6744     144.51 1189 341 135  34
             CNN1D    0.7618     0.4497  0.4497       0.8480 0.4497   0.6651      85.74  519  93  93  76
        LightCNN1D    0.6735     0.3307  0.4970       0.7222 0.3972   0.5711     156.72  442 170  85  84

**Best Model:** RandomForest