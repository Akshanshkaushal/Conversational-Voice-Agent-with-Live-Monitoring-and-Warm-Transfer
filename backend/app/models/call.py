import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


class CallSession(Base):
    __tablename__ = "call_sessions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    room_name: Mapped[str] = mapped_column(String(120), unique=True, index=True)
    caller_identity: Mapped[str] = mapped_column(String(120), index=True)
    status: Mapped[str] = mapped_column(String(40), default="connected", index=True)
    agent_state: Mapped[str] = mapped_column(String(40), default="listening")
    detected_intent: Mapped[str] = mapped_column(String(80), default="greeting", index=True)
    active_tool: Mapped[str | None] = mapped_column(String(120), nullable=True)
    collected_name: Mapped[str | None] = mapped_column(String(160), nullable=True)
    collected_contact_number: Mapped[str | None] = mapped_column(String(40), nullable=True)
    collected_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    collected_preferred_datetime: Mapped[str | None] = mapped_column(String(120), nullable=True)
    takeover_active: Mapped[bool] = mapped_column(default=False)
    transfer_state: Mapped[str] = mapped_column(String(40), default="idle")
    transfer_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    transcripts: Mapped[list["CallTranscript"]] = relationship(cascade="all, delete-orphan")
    events: Mapped[list["CallEvent"]] = relationship(cascade="all, delete-orphan")
    summary: Mapped["CallSummary | None"] = relationship(cascade="all, delete-orphan")


class CallTranscript(Base):
    __tablename__ = "call_transcripts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    call_id: Mapped[str] = mapped_column(ForeignKey("call_sessions.id"), index=True)
    speaker: Mapped[str] = mapped_column(String(40), index=True)
    text: Mapped[str] = mapped_column(Text)
    sequence: Mapped[int] = mapped_column(Integer, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)


class CallEvent(Base):
    __tablename__ = "call_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    call_id: Mapped[str] = mapped_column(ForeignKey("call_sessions.id"), index=True)
    type: Mapped[str] = mapped_column(String(80), index=True)
    payload_json: Mapped[str] = mapped_column(Text, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)


class CallSummary(Base):
    __tablename__ = "summaries"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    call_id: Mapped[str] = mapped_column(ForeignKey("call_sessions.id"), unique=True, index=True)
    summary: Mapped[str] = mapped_column(Text)
    customer_name: Mapped[str | None] = mapped_column(String(160), nullable=True)
    primary_intent: Mapped[str] = mapped_column(String(80))
    sentiment: Mapped[str] = mapped_column(String(40), default="neutral")
    appointment_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    transfer_occurred: Mapped[bool] = mapped_column(default=False)
    duration_seconds: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)
