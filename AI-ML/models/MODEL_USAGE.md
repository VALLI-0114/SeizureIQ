# SeizureIQ Model Usage & FastAPI Integration

## Selected Model
- **Architecture:** `CNNLSTM` (`AI-ML/models/dl/CNNLSTM.pt`)
- **Configuration:** `AI-ML/models/model_config.json` (18 channels, 256 Hz, 5s window = 1,280 samples, 0.5–40 Hz bandpass + 60 Hz notch, threshold = `0.5`, smoothing = `3` windows)

## API Startup Instructions
```powershell
.venv\Scripts\python.exe -m uvicorn Backend.main:app --host 127.0.0.1 --port 8000
```

## Request & Response Format (`POST /api/v1/eeg/predict-window`)
- **Request JSON:** `{"eeg_window": [[...1280 floats...], ... (18 channels)]}`
- **Response JSON:** `{"seizure_probability": 0.8778, "is_seizure": true}`

## Disclaimer
This is an academic research prototype, not a clinically validated diagnostic or medical device.
