"""FastAPI-compatible EEG seizure inference endpoint (configuration-driven)."""

from __future__ import annotations

from typing import List
import numpy as np
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from inference import SeizurePredictor

router = APIRouter(prefix="/api/v1/eeg", tags=["EEG Inference"])
_predictor: SeizurePredictor | None = None


def get_predictor() -> SeizurePredictor:
    global _predictor
    if _predictor is None:
        _predictor = SeizurePredictor()
    return _predictor


class EEGWindowRequest(BaseModel):
    eeg_window: List[List[float]] = Field(
        ...,
        description="2D array matching configured (channels, samples_per_window), default (18, 1280).",
    )


class EEGWindowResponse(BaseModel):
    seizure_probability: float
    is_seizure: bool


@router.post("/predict-window", response_model=EEGWindowResponse)
def predict_window_endpoint(payload: EEGWindowRequest) -> EEGWindowResponse:
    predictor = get_predictor()
    try:
        arr = np.asarray(payload.eeg_window, dtype=np.float32)
    except (TypeError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=f"Invalid numeric array: {exc}") from exc

    expected_shape = (predictor.channels, predictor.samples_per_window)
    if arr.shape != expected_shape:
        raise HTTPException(
            status_code=400,
            detail=f"Expected shape {expected_shape}, got {arr.shape}",
        )
    if not np.isfinite(arr).all():
        raise HTTPException(status_code=400, detail="Input contains NaN or Inf values.")

    try:
        result = predictor.predict_window(arr)
        return EEGWindowResponse(**result)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Inference error: {exc}") from exc
