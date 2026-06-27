from fastapi import APIRouter

from app.api.routes import appointments, calls, twilio

api_router = APIRouter(prefix="/api")
api_router.include_router(calls.router)
api_router.include_router(appointments.router)
api_router.include_router(twilio.router)
