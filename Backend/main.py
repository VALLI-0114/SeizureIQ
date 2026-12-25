"""SeizureIQ Main FastAPI Application."""

import sys
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

ROOT_DIR = Path(__file__).resolve().parent.parent
AI_SRC_DIR = ROOT_DIR / "AI-ML" / "src"

if str(AI_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(AI_SRC_DIR))

from fastapi_inference import router as eeg_router

app = FastAPI(
    title="SeizureIQ API",
    description="AI-based EEG seizure detection research prototype.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(eeg_router)


@app.get("/")
def root():
    return {
        "message": "SeizureIQ API is running",
        "status": "online",
    }


@app.get("/health")
def health():
    return {
        "status": "healthy",
        "service": "SeizureIQ",
    }
