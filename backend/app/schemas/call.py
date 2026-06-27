from datetime import datetime

from pydantic import BaseModel, ConfigDict


class CallCreate(BaseModel):
    caller_identity: str = "browser-caller"


class CallerUtterance(BaseModel):
    text: str


class WatcherUtterance(BaseModel):
    text: str
    watcher_name: str = "Watcher"


class TransferRequest(BaseModel):
    human_number: str | None = None


class LiveKitTokenRequest(BaseModel):
    identity: str
    room_name: str
    name: str | None = None


class LiveKitTokenResponse(BaseModel):
    token: str
    url: str
    room_name: str


class TranscriptOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    speaker: str
    text: str
    sequence: int
    created_at: datetime


class EventOut(BaseModel):
    id: str
    type: str
    payload: dict
    created_at: datetime


class CallSummaryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    call_id: str
    summary: str
    customer_name: str | None
    primary_intent: str
    sentiment: str
    appointment_id: str | None
    transfer_occurred: bool
    duration_seconds: int
    created_at: datetime


class CallSessionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    room_name: str
    caller_identity: str
    status: str
    agent_state: str
    detected_intent: str
    active_tool: str | None
    collected_name: str | None
    collected_contact_number: str | None
    collected_reason: str | None
    collected_preferred_datetime: str | None
    takeover_active: bool
    transfer_state: str
    transfer_summary: str | None
    started_at: datetime
    ended_at: datetime | None
    transcripts: list[TranscriptOut] = []
    summary: CallSummaryOut | None = None
