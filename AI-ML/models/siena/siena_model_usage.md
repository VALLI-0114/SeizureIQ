# Siena Seizure Detection Model — Usage Guide

## 1. Packaged Model Summary (`AI-ML/models/siena/siena_model_config.json`)
- **Best overall model:** `RandomForest` (`AI-ML/models/siena/ml/RandomForest.pkl`, `n_estimators=100, max_depth=10, class_weight='balanced'`)
  - Full continuous `18.77 h` test (`PN06`, `PN09`): ROC-AUC **`0.9081`**, Event Sensitivity **`75.0%` (`6/8`)**, False-alarm events/hr **`5.59`**, Specificity **`0.9568`**
  - Unified balanced test (`N=331`): Accuracy **`0.8218`**, Precision **`0.7963`**, Recall **`0.4725`**, F1 **`0.5931`**, ROC-AUC **`0.8999`**
- **Best deep learning model:** `CNNLSTM` (`AI-ML/models/siena/Siena_best_model.pt`)
  - Full continuous `18.77 h` test: ROC-AUC **`0.7962`**, Event Sensitivity **`87.5%` (`7/8`)**, False-alarm events/hr **`11.24`**

## 2. Input Contract
- **Shape (single window):** `(19, 1280)` (`float32`, Volts, 0.5–40 Hz bandpass, conditional 50 Hz notch)
- **Shape (batch):** `(N, 19, 1280)`
- **Sampling frequency:** `256.0 Hz` (`5.0 s` window)
- **Exact channel order (`19` core 10-20 unipolar electrodes):**
  `['FP1', 'FP2', 'F3', 'F4', 'C3', 'C4', 'P3', 'P4', 'O1', 'O2', 'F7', 'F8', 'T3', 'T4', 'T5', 'T6', 'FZ', 'CZ', 'PZ']`
- **Normalization (handled automatically inside `SienaSeizurePredictor`):**
  - ML (`RandomForest`): extracts 21 time/frequency/Hjorth features → applies train-fitted `StandardScaler` + `SelectKBest(k=15)` (`AI-ML/datasets/siena/features/`).
  - DL (`CNNLSTM` / `CNN1D` / `LightCNN1D`): per-window channel-wise z-score `(x - mean) / (std + 1e-6)`.

## 3. Quick Usage
```python
import numpy as np
from pathlib import Path
import sys
sys.path.insert(0, "AI-ML/training_evaluation/siena")
from siena_inference import SienaSeizurePredictor

predictor = SienaSeizurePredictor()
# window shape: (19, 1280), float32, Volts, 256 Hz
result = predictor.predict_window(window, sfreq_hz=256.0)
print(result)
# {'model': 'RandomForest', 'seizure_probability': 0.7957, 'is_seizure': True, 'prediction': 'SEIZURE'}
```

## 4. Smoke Test Command & Verified Output
```powershell
python AI-ML/training_evaluation/siena/siena_inference.py
```
- Real `SEIZURE` window (`PN06-1.npz`): `prob=0.7957`, `prediction='SEIZURE'`
- Real `NON_SEIZURE` window (`PN06-1.npz`): `prob=0.1706`, `prediction='NON_SEIZURE'`

## 5. Disclaimer
This is an academic research prototype trained on 14 patients (Siena Scalp EEG v1.0.0) and is **not** a clinically validated diagnostic device.
