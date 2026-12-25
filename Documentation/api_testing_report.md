# SeizureIQ API Testing Report

**Server:** `uvicorn Backend.main:app --host 127.0.0.1 --port 8000`

| Test Case | Endpoint | Expected | Actual Result | Status |
|---|---|---|---|---|
| Root | `GET /` | `200` | `200 {"message":"SeizureIQ API is running","status":"online"}` | PASS |
| Health | `GET /health` | `200` | `200 {"status":"healthy","service":"SeizureIQ"}` | PASS |
| Valid `(18, 1280)` | `POST /api/v1/eeg/predict-window` | `200` | `200 {"seizure_probability": ..., "is_seizure": false}` | PASS |
| Invalid shape `(10, 1280)` | `POST /api/v1/eeg/predict-window` | `400` | `400 {"detail":"Expected shape (18, 1280), got (10, 1280)"}` | PASS |
| `NaN` input | `POST /api/v1/eeg/predict-window` | `400` | `400 {"detail":"Input contains NaN or Inf values."}` | PASS |
| `Inf` input | `POST /api/v1/eeg/predict-window` | `400` | `400 {"detail":"Input contains NaN or Inf values."}` | PASS |
| Real seizure window | `POST /api/v1/eeg/predict-window` | `200` | `200 {"seizure_probability": 0.8778, "is_seizure": true}` | PASS |
| Real non-seizure window | `POST /api/v1/eeg/predict-window` | `200` | `200 {"seizure_probability": 0.191, "is_seizure": false}` | PASS |
