from fastapi import APIRouter, HTTPException

from app.api.dependencies import DbSession
from app.repositories.appointments import AppointmentRepository
from app.schemas.appointment import (
    AppointmentCreate,
    AppointmentOut,
    AppointmentReschedule,
    AvailabilityRequest,
    AvailabilityResponse,
)
from app.tools.appointment_tools import (
    AppointmentToolError,
    book_appointment,
    cancel_appointment,
    check_availability,
    lookup_appointment,
    reschedule_appointment,
)

router = APIRouter(prefix="/appointments", tags=["appointments"])


@router.get("", response_model=list[AppointmentOut])
def list_appointments(db: DbSession) -> list:
    return AppointmentRepository(db).list()


@router.post("/availability", response_model=AvailabilityResponse)
def availability(payload: AvailabilityRequest, db: DbSession) -> dict:
    try:
        return check_availability(db, payload.starts_at, payload.duration_minutes)
    except AppointmentToolError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("", response_model=AppointmentOut, status_code=201)
def create_appointment(payload: AppointmentCreate, db: DbSession):
    try:
        return book_appointment(
            db,
            call_id=payload.call_id,
            customer_name=payload.customer_name,
            contact_number=payload.contact_number,
            reason=payload.reason,
            starts_at=payload.starts_at,
        )
    except AppointmentToolError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/{appointment_id}", response_model=AppointmentOut)
def get_appointment(appointment_id: str, db: DbSession):
    try:
        return lookup_appointment(db, appointment_id)
    except AppointmentToolError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/{appointment_id}/cancel", response_model=AppointmentOut)
def cancel(appointment_id: str, db: DbSession):
    try:
        return cancel_appointment(db, appointment_id)
    except AppointmentToolError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/{appointment_id}/reschedule", response_model=AppointmentOut)
def reschedule(appointment_id: str, payload: AppointmentReschedule, db: DbSession):
    try:
        return reschedule_appointment(db, appointment_id, payload.starts_at)
    except AppointmentToolError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
