
from fastapi import APIRouter
from pydantic import BaseModel

router = APIRouter(
    prefix="/notifications",
    tags=["Notifications"]
)


class NotificationRequest(BaseModel):
    caregiver_id: str
    message: str


@router.get("/health")
def health_check():
    return {
        "status": "success",
        "message": "Notification module is running"
    }


@router.post("/send")
def send_notification(data: NotificationRequest):
    return {
        "status": "simulated",
        "caregiver_id": data.caregiver_id,
        "message": data.message
    }
