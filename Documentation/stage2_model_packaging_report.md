# Stage 2 Model Packaging Report (SeizureIQ)

## 1. Selected Model & Artifacts
- **Model:** `CNNLSTM` (`AI-ML/models/dl/CNNLSTM.pt`)
- **Config:** `AI-ML/models/model_config.json` (18 channels, 256 Hz, 5s = 1,280 samples, 0.5–40 Hz bandpass + 60 Hz notch, threshold `0.5`, smoothing `3`)
- **Inference Pipeline:** `AI-ML/src/inference.py` (`SeizurePredictor`)
- **FastAPI Router:** `AI-ML/src/fastapi_inference.py` (`POST /api/v1/eeg/predict-window`)
- **Backend App:** `Backend/main.py` & `Backend/requirements.txt`

## 2. Preprocessing Consistency
- Inference applies per-window, per-channel z-score standardization `(x - mean) / (std + 1e-6)`, matching `phase5_dl.py` training.

## 3. Limitations
- Academic research prototype only; not clinically validated.
- Callers must provide 18-channel, 256 Hz, 5-second (1,280-sample) EEG windows.
