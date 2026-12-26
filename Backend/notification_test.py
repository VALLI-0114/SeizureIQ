
from fastapi import FastAPI
from notifications.routes import router

app = FastAPI(
    title="SeizureIQ Notification Module",
    version="1.0.0"
)

app.include_router(router)


@app.get("/")
def home():
    return {
        "project": "SeizureIQ",
        "module": "Notifications",
        "developer": "Charan Kumar",
        "status": "Running"
    }
