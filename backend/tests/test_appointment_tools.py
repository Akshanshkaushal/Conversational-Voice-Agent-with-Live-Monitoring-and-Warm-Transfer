from datetime import datetime, timedelta

import pytest

from app.repositories.appointments import AppointmentRepository
from app.tools.appointment_tools import AppointmentToolError, book_appointment, check_availability


def test_booking_prevents_overlap(db_session):
    starts_at = (datetime.utcnow() + timedelta(days=2)).replace(
        hour=10, minute=0, second=0, microsecond=0
    )
    appointment = book_appointment(
        db_session,
        call_id=None,
        customer_name="Asha Rao",
        contact_number="+919876543210",
        reason="Annual checkup",
        starts_at=starts_at,
    )

    availability = check_availability(db_session, starts_at)

    assert appointment.id
    assert appointment.booking_code == f"BK-{appointment.id.split('-', 1)[0].upper()}"
    assert availability["available"] is False


def test_invalid_phone_is_rejected(db_session):
    starts_at = (datetime.utcnow() + timedelta(days=2)).replace(
        hour=11, minute=0, second=0, microsecond=0
    )
    with pytest.raises(AppointmentToolError):
        book_appointment(
            db_session,
            call_id=None,
            customer_name="Asha Rao",
            contact_number="123",
            reason="Consultation",
            starts_at=starts_at,
        )


def test_repository_lists_appointments(db_session):
    assert AppointmentRepository(db_session).list() == []
