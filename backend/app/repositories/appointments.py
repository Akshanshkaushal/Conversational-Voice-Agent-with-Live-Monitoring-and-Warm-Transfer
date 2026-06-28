from datetime import datetime, timedelta

from sqlalchemy import and_, select
from sqlalchemy.orm import Session

from app.models.appointment import Appointment


class AppointmentRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list(self) -> list[Appointment]:
        stmt = select(Appointment).order_by(Appointment.starts_at.desc())
        return list(self.db.scalars(stmt).all())

    def get(self, appointment_id: str) -> Appointment | None:
        return self.db.get(Appointment, appointment_id)

    def get_for_call(self, call_id: str) -> Appointment | None:
        stmt = (
            select(Appointment)
            .where(Appointment.call_id == call_id, Appointment.status == "confirmed")
            .order_by(Appointment.created_at.desc())
        )
        return self.db.scalars(stmt).first()

    def find_overlap(
        self, starts_at: datetime, duration_minutes: int = 30, exclude_id: str | None = None
    ) -> Appointment | None:
        ends_at = starts_at + timedelta(minutes=duration_minutes)
        stmt = select(Appointment).where(
            Appointment.status == "confirmed",
            and_(Appointment.starts_at < ends_at, Appointment.ends_at > starts_at),
        )
        if exclude_id:
            stmt = stmt.where(Appointment.id != exclude_id)
        return self.db.scalars(stmt).first()

    def create(
        self,
        *,
        call_id: str | None,
        customer_name: str,
        contact_number: str,
        reason: str,
        starts_at: datetime,
        duration_minutes: int = 30,
    ) -> Appointment:
        appointment = Appointment(
            call_id=call_id,
            customer_name=customer_name,
            contact_number=contact_number,
            reason=reason,
            starts_at=starts_at,
            ends_at=starts_at + timedelta(minutes=duration_minutes),
        )
        self.db.add(appointment)
        self.db.commit()
        self.db.refresh(appointment)
        return appointment

    def save(self, appointment: Appointment) -> Appointment:
        self.db.add(appointment)
        self.db.commit()
        self.db.refresh(appointment)
        return appointment
