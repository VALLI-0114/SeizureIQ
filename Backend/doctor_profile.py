"""FastAPI router for Doctor Profile with strict self-ownership enforcement."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Optional

from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, Field

router = APIRouter(prefix="/api/v1/doctor", tags=["Doctor Profile"])

STORE_PATH = Path(__file__).resolve().parent / "doctor_profiles.json"

DEFAULT_PROFILES: Dict[str, dict] = {
    "doc-001": {
        "doctor_id": "doc-001",
        "hospital_name": "NeuroCare Clinical Research Center",
        "days_available": ["Monday", "Wednesday", "Friday"],
        "timings": {
            "Monday": {"start": "09:00", "end": "13:00"},
            "Wednesday": {"start": "09:00", "end": "13:00"},
            "Friday": {"start": "14:00", "end": "17:00"},
        },
        "completed": True,
    }
}


class DayTiming(BaseModel):
    start: str = Field(..., min_length=1)
    end: str = Field(..., min_length=1)


class DoctorProfilePayload(BaseModel):
    hospital_name: str = Field(..., min_length=1)
    days_available: List[str] = Field(..., min_length=1)
    timings: Dict[str, DayTiming]


def _load_store() -> Dict[str, dict]:
    if not STORE_PATH.exists():
        return dict(DEFAULT_PROFILES)
    try:
        data = json.loads(STORE_PATH.read_text(encoding="utf-8"))
        return {**DEFAULT_PROFILES, **data}
    except Exception:
        return dict(DEFAULT_PROFILES)


def _save_store(store: Dict[str, dict]) -> None:
    STORE_PATH.write_text(json.dumps(store, indent=2), encoding="utf-8")


def _enforce_self(doctor_id: str, x_doctor_id: Optional[str]) -> None:
    if not x_doctor_id or x_doctor_id != doctor_id:
        raise HTTPException(
            status_code=403,
            detail="Forbidden: a doctor can view and edit only their own profile.",
        )


@router.get("/profile/{doctor_id}")
def get_doctor_profile(
    doctor_id: str,
    x_doctor_id: Optional[str] = Header(default=None),
) -> dict:
    _enforce_self(doctor_id, x_doctor_id)
    store = _load_store()
    profile = store.get(doctor_id)
    if not profile:
        return {
            "doctor_id": doctor_id,
            "hospital_name": "",
            "days_available": [],
            "timings": {},
            "completed": False,
        }
    return profile


@router.put("/profile/{doctor_id}")
def update_doctor_profile(
    doctor_id: str,
    payload: DoctorProfilePayload,
    x_doctor_id: Optional[str] = Header(default=None),
) -> dict:
    _enforce_self(doctor_id, x_doctor_id)

    hospital = payload.hospital_name.strip()
    if not hospital:
        raise HTTPException(status_code=400, detail="Hospital name is required.")
    if not payload.days_available:
        raise HTTPException(
            status_code=400, detail="Select at least one available day."
        )

    for day in payload.days_available:
        timing = payload.timings.get(day)
        if not timing or not timing.start or not timing.end:
            raise HTTPException(
                status_code=400,
                detail=f"Start and end time are required for {day}.",
            )
        if timing.end <= timing.start:
            raise HTTPException(
                status_code=400,
                detail=f"End time must be later than start time for {day}.",
            )

    record = {
        "doctor_id": doctor_id,
        "hospital_name": hospital,
        "days_available": payload.days_available,
        "timings": {
            day: {
                "start": payload.timings[day].start,
                "end": payload.timings[day].end,
            }
            for day in payload.days_available
        },
        "completed": True,
    }

    store = _load_store()
    store[doctor_id] = record
    _save_store(store)
    return record
