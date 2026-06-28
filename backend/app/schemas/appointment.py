from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class AppointmentBase(BaseModel):
    customer_name: str = Field(min_length=2, max_length=160)
    contact_number: str = Field(min_length=7, max_length=40)
    reason: str = Field(min_length=2)
    starts_at: datetime


class AppointmentCreate(AppointmentBase):
    call_id: str | None = None


class AppointmentReschedule(BaseModel):
    starts_at: datetime


class AppointmentOut(AppointmentBase):
    model_config = ConfigDict(from_attributes=True)

    id: str
    booking_code: str
    call_id: str | None
    ends_at: datetime
    status: str
    created_at: datetime
    updated_at: datetime


class AvailabilityRequest(BaseModel):
    starts_at: datetime
    duration_minutes: int = Field(default=30, ge=15, le=180)


class AvailabilityResponse(BaseModel):
    available: bool
    starts_at: datetime
    ends_at: datetime
    reason: str | None = None
