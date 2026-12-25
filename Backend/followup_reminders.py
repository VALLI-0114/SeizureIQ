"""Backend follow-up check-up reminder scheduler and API."""

from __future__ import annotations

import asyncio
import json
import os
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional

import pytz
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

router = APIRouter(prefix="/api/v1/reminders/followups", tags=["Follow-Up Reminders"])

STORE_PATH = Path(__file__).resolve().parent / "followup_reminders.json"
DEFAULT_TIMEZONE = os.getenv("HOSPITAL_TIMEZONE", "Asia/Kolkata")
DEFAULT_INTERVAL_HOURS = float(os.getenv("FOLLOWUP_REMINDER_INTERVAL_HOURS", "6"))
MAX_RETRIES = 3


class FollowUpSchedulePayload(BaseModel):
    patient_id: str
    patient_name: str
    follow_up_date: Optional[str] = Field(
        default=None, description="YYYY-MM-DD in hospital timezone, or null to cancel"
    )
    doctor_name: str = "Dr. Kavya Nair"
    hospital_name: str = "NeuroCare Clinical Research Center"
    hospital_timezone: str = DEFAULT_TIMEZONE
    timing: str = "09:00 – 13:00"
    caregiver_id: Optional[str] = None
    caregiver_name: Optional[str] = None
    caregiver_active_consent: bool = False


class MarkDonePayload(BaseModel):
    marked_by: str
    role: str


def _now_in_tz(tz_name: str) -> datetime:
    try:
        tz = pytz.timezone(tz_name)
    except Exception:
        tz = pytz.timezone(DEFAULT_TIMEZONE)
    return datetime.now(tz)


def _load_store() -> dict:
    if not STORE_PATH.exists():
        return {"reminders": {}, "notifications": [], "delivery_logs": []}
    try:
        data = json.loads(STORE_PATH.read_text(encoding="utf-8"))
        data.setdefault("reminders", {})
        data.setdefault("notifications", [])
        data.setdefault("delivery_logs", [])
        return data
    except Exception:
        return {"reminders": {}, "notifications": [], "delivery_logs": []}


def _save_store(store: dict) -> None:
    STORE_PATH.write_text(json.dumps(store, indent=2), encoding="utf-8")


def _deliver_notification(
    store: dict,
    *,
    idempotency_key: str,
    recipient_role: str,
    recipient_id: str,
    patient_id: str,
    title: str,
    body: str,
    timestamp_iso: str,
) -> None:
    # Never send duplicate notifications for the same (patient, date, cycle, recipient)
    if any(n.get("idempotency_key") == idempotency_key for n in store["notifications"]):
        return

    attempts = 0
    delivered = False
    last_error = None
    while attempts < MAX_RETRIES and not delivered:
        attempts += 1
        try:
            # In-app + FCM queue record
            delivered = True
        except Exception as exc:
            last_error = str(exc)

    store["delivery_logs"].insert(
        0,
        {
            "idempotency_key": idempotency_key,
            "recipient_role": recipient_role,
            "recipient_id": recipient_id,
            "attempts": attempts,
            "status": "Delivered" if delivered else "Failed",
            "error": last_error,
            "timestamp": timestamp_iso,
        },
    )

    if delivered:
        store["notifications"].insert(
            0,
            {
                "id": f"fup-notif-{len(store['notifications']) + 1}-{int(datetime.utcnow().timestamp())}",
                "idempotency_key": idempotency_key,
                "patient_id": patient_id,
                "recipient_role": recipient_role,
                "recipient_id": recipient_id,
                "title": title,
                "body": body,
                "timestamp": timestamp_iso,
                "read": False,
            },
        )


def run_reminder_tick(interval_hours: Optional[float] = None) -> dict:
    """Evaluates all scheduled follow-ups in their hospital timezone and sends due reminders."""
    store = _load_store()
    effective_interval = (
        interval_hours if interval_hours is not None else DEFAULT_INTERVAL_HOURS
    )
    sent_count = 0

    for patient_id, rem in list(store["reminders"].items()):
        if rem.get("status") in ("Done", "Cancelled", "Expired"):
            continue

        follow_up_date = rem.get("follow_up_date")
        if not follow_up_date:
            continue

        tz_name = rem.get("hospital_timezone", DEFAULT_TIMEZONE)
        now_local = _now_in_tz(tz_name)
        today_str = now_local.strftime("%Y-%m-%d")
        tomorrow_str = (now_local + timedelta(days=1)).strftime("%Y-%m-%d")

        # Stop at the end of the follow-up date
        if today_str > follow_up_date:
            rem["status"] = "Expired"
            continue

        # Trigger window: starts when follow_up_date is tomorrow, continues through follow_up_date
        if follow_up_date not in (tomorrow_str, today_str):
            continue

        last_sent_iso = rem.get("last_sent_at")
        should_send = False
        if not last_sent_iso:
            should_send = True
        else:
            try:
                last_dt = datetime.fromisoformat(last_sent_iso)
                if last_dt.tzinfo is None:
                    last_dt = pytz.timezone(tz_name).localize(last_dt)
                elapsed_hours = (now_local - last_dt).total_seconds() / 3600.0
                if elapsed_hours >= effective_interval:
                    should_send = True
            except Exception:
                should_send = True

        if not should_send:
            continue

        cycle = int(rem.get("send_count", 0)) + 1
        now_iso = now_local.isoformat()
        details = (
            f"Date: {follow_up_date} · Doctor: {rem['doctor_name']} · "
            f"Hospital: {rem['hospital_name']} · Timing: {rem['timing']} ({tz_name})"
        )

        # Patient notification
        _deliver_notification(
            store,
            idempotency_key=f"{patient_id}:{follow_up_date}:{cycle}:patient",
            recipient_role="patient",
            recipient_id=patient_id,
            patient_id=patient_id,
            title="Tomorrow is your next check-up date",
            body=details,
            timestamp_iso=now_iso,
        )

        # Caregiver notification ONLY if active, consented link
        if rem.get("caregiver_active_consent") and rem.get("caregiver_id"):
            _deliver_notification(
                store,
                idempotency_key=f"{patient_id}:{follow_up_date}:{cycle}:caregiver",
                recipient_role="caregiver",
                recipient_id=rem["caregiver_id"],
                patient_id=patient_id,
                title=f"Tomorrow is {rem['patient_name']}'s next check-up date",
                body=details,
                timestamp_iso=now_iso,
            )

        rem["status"] = "Sent"
        rem["send_count"] = cycle
        rem["last_sent_at"] = now_iso
        sent_count += 1

    _save_store(store)
    return {"checked": len(store["reminders"]), "sent": sent_count}


async def reminder_scheduler_loop() -> None:
    """Background job running inside FastAPI lifespan so reminders work when app is closed."""
    while True:
        try:
            run_reminder_tick()
        except Exception:
            pass
        await asyncio.sleep(60)


@router.put("/{patient_id}")
def upsert_followup_reminder(patient_id: str, payload: FollowUpSchedulePayload) -> dict:
    store = _load_store()
    existing = store["reminders"].get(patient_id)

    # Cancel if follow_up_date is cleared
    if not payload.follow_up_date:
        if existing:
            existing["status"] = "Cancelled"
            existing["follow_up_date"] = None
            _save_store(store)
            return existing
        return {"patient_id": patient_id, "status": "Cancelled"}

    # If same follow-up date is already Done or Sent, do not reset/duplicate
    if (
        existing
        and existing.get("follow_up_date") == payload.follow_up_date
        and existing.get("status") in ("Scheduled", "Sent", "Done")
    ):
        existing["doctor_name"] = payload.doctor_name
        existing["hospital_name"] = payload.hospital_name
        existing["timing"] = payload.timing
        existing["caregiver_active_consent"] = payload.caregiver_active_consent
        _save_store(store)
        return existing

    # New or changed follow-up date -> new Scheduled reminder
    record = {
        "patient_id": patient_id,
        "patient_name": payload.patient_name,
        "follow_up_date": payload.follow_up_date,
        "doctor_name": payload.doctor_name,
        "hospital_name": payload.hospital_name,
        "hospital_timezone": payload.hospital_timezone,
        "timing": payload.timing,
        "caregiver_id": payload.caregiver_id,
        "caregiver_name": payload.caregiver_name,
        "caregiver_active_consent": payload.caregiver_active_consent,
        "status": "Scheduled",
        "send_count": 0,
        "last_sent_at": None,
        "done_by": None,
        "done_at": None,
    }
    store["reminders"][patient_id] = record
    _save_store(store)

    # Run immediate tick in case the newly set date is already tomorrow
    run_reminder_tick()
    return _load_store()["reminders"][patient_id]


@router.get("")
def list_followup_reminders(
    patient_id: Optional[str] = None,
    recipient_role: Optional[str] = None,
) -> dict:
    store = _load_store()
    reminders = list(store["reminders"].values())
    if patient_id:
        reminders = [r for r in reminders if r.get("patient_id") == patient_id]

    notifications = store["notifications"]
    if patient_id:
        notifications = [n for n in notifications if n.get("patient_id") == patient_id]
    if recipient_role:
        notifications = [
            n for n in notifications if n.get("recipient_role") == recipient_role
        ]

    return {
        "reminders": reminders,
        "notifications": notifications,
        "delivery_logs": store["delivery_logs"][:25],
        "interval_hours": DEFAULT_INTERVAL_HOURS,
    }


@router.post("/{patient_id}/mark-done")
def mark_followup_done(patient_id: str, payload: MarkDonePayload) -> dict:
    store = _load_store()
    rem = store["reminders"].get(patient_id)
    if not rem:
        raise HTTPException(status_code=404, detail="Follow-up reminder not found.")

    tz_name = rem.get("hospital_timezone", DEFAULT_TIMEZONE)
    now_local = _now_in_tz(tz_name)
    rem["status"] = "Done"
    rem["done_by"] = f"{payload.marked_by} ({payload.role})"
    rem["done_at"] = now_local.strftime("%Y-%m-%d %I:%M %p %Z")
    _save_store(store)
    return rem


@router.post("/tick")
def trigger_reminder_tick(interval_hours: Optional[float] = None) -> dict:
    return run_reminder_tick(interval_hours=interval_hours)
