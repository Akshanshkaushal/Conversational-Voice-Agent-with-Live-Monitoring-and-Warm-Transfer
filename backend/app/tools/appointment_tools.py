from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

import phonenumbers
from sqlalchemy.orm import Session

from app.config.settings import get_settings
from app.models.appointment import Appointment
from app.repositories.appointments import AppointmentRepository


class AppointmentToolError(ValueError):
    pass


def validate_phone_number(raw_number: str) -> str:
    try:
        parsed = phonenumbers.parse(raw_number, "IN")
    except phonenumbers.NumberParseException as exc:
        raise AppointmentToolError("Please provide a valid contact number.") from exc
    if not phonenumbers.is_possible_number(parsed) or not phonenumbers.is_valid_number(parsed):
        raise AppointmentToolError("Please provide a valid contact number.")
    return phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164)


def validate_slot(starts_at: datetime) -> datetime:
    settings = get_settings()
    zone = ZoneInfo(settings.default_timezone)
    if starts_at.tzinfo is None:
        starts_at = starts_at.replace(tzinfo=zone)
    local = starts_at.astimezone(zone)
    if local < datetime.now(zone):
        raise AppointmentToolError("The requested appointment time is in the past.")
    if local.weekday() >= 6:
        raise AppointmentToolError("Appointments are available Monday through Saturday.")
    if not (time(hour=9) <= local.time() <= time(hour=17, minute=30)):
        raise AppointmentToolError("Appointments are available between 9:00 AM and 5:30 PM.")
    minute = local.minute
    if minute not in (0, 30):
        raise AppointmentToolError("Please choose a slot on the hour or half-hour.")
    return local


def check_availability(db: Session, starts_at: datetime, duration_minutes: int = 30) -> dict:
    local = validate_slot(starts_at)
    overlap = AppointmentRepository(db).find_overlap(local, duration_minutes)
    return {
        "available": overlap is None,
        "starts_at": local,
        "ends_at": local + timedelta(minutes=duration_minutes),
        "reason": None if overlap is None else "That slot is already booked.",
    }


def book_appointment(
    db: Session,
    *,
    call_id: str | None,
    customer_name: str,
    contact_number: str,
    reason: str,
    starts_at: datetime,
) -> Appointment:
    phone = validate_phone_number(contact_number)
    local = validate_slot(starts_at)
    repo = AppointmentRepository(db)
    if repo.find_overlap(local):
        raise AppointmentToolError("That slot was just booked. Please choose another time.")
    return repo.create(
        call_id=call_id,
        customer_name=customer_name.strip(),
        contact_number=phone,
        reason=reason.strip(),
        starts_at=local,
    )


def cancel_appointment(db: Session, appointment_id: str) -> Appointment:
    repo = AppointmentRepository(db)
    appointment = repo.get(appointment_id)
    if appointment is None:
        raise AppointmentToolError("Appointment not found.")
    appointment.status = "cancelled"
    return repo.save(appointment)


def lookup_appointment(db: Session, appointment_id: str) -> Appointment:
    appointment = AppointmentRepository(db).get(appointment_id)
    if appointment is None:
        raise AppointmentToolError("Appointment not found.")
    return appointment


def reschedule_appointment(db: Session, appointment_id: str, starts_at: datetime) -> Appointment:
    repo = AppointmentRepository(db)
    appointment = repo.get(appointment_id)
    if appointment is None:
        raise AppointmentToolError("Appointment not found.")
    local = validate_slot(starts_at)
    if repo.find_overlap(local, exclude_id=appointment_id):
        raise AppointmentToolError("That slot is already booked.")
    appointment.starts_at = local
    appointment.ends_at = local + timedelta(minutes=30)
    return repo.save(appointment)
