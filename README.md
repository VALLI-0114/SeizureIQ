# SeizureIQ
AI-Based Epileptic Seizure Detection and Intelligent Patient Monitoring System

## Project Overview
SeizureIQ is a research prototype that uses EEG signal analysis and machine learning/deep learning techniques to identify seizure-related patterns and support patient monitoring.

## Objectives
- Analyze EEG recordings.
- Develop machine learning and deep learning models.
- Detect seizure-related patterns in EEG signals.
- Provide patient and caregiver dashboards.
- Maintain seizure history and monitoring reports.
- Support caregiver notifications through simulated events.
- Provide an AI assistant for educational information and report summaries.

## Technology Stack
- Python
- MNE, NumPy, SciPy, Pandas
- Scikit-learn, PyTorch
- FastAPI
- Next.js, React, TypeScript
- PostgreSQL
- LLM and RAG
- Blockchain and Smart Contracts

## Dataset
CHB-MIT Scalp EEG Database (PhysioNet).

### Dataset Download & Preprocessing
1. Download the CHB-MIT 1.0.0 dataset:
   ```powershell
   python AI-ML/src/download_chbmit.py
   ```
2. Run the batch preprocessing pipeline (18 standardized channels, 256 Hz, 0.5–40 Hz bandpass + 60 Hz notch, 5s windows):
   ```powershell
   python AI-ML/src/batch_preprocess.py
   ```
3. Validate windows and generate patient-independent train/val/test splits:
   ```powershell
   python AI-ML/src/validate_and_split.py
   ```

## Team
1. Nandini – EEG Processing and AI/ML
2. Pravallika – Backend, Database and LLM
3. Asma – Frontend and UI/UX
4. Charan Kumar – Notifications, Blockchain and Integration

## Project Structure
- AI-ML: EEG processing and model development
- Backend: FastAPI services
- Frontend: Web application
- Blockchain: Audit integrity
- LLM: AI assistant and RAG
- Database: Database scripts and schemas
- Documentation: Project documentation

## Disclaimer
This is an academic research prototype, not a clinically validated diagnostic or medical device. It must not be used to make medical decisions.
