from __future__ import annotations

import json
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models.call import CallEvent, CallSession, CallSummary, CallTranscript


class CallRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def create(self, caller_identity: str) -> CallSession:
        now_key = datetime.utcnow().strftime("%Y%m%d%H%M%S%f")
        call = CallSession(room_name=f"voice-agent-{now_key}", caller_identity=caller_identity)
        self.db.add(call)
        self.db.commit()
        self.db.refresh(call)
        return call

    def get(self, call_id: str) -> CallSession | None:
        stmt = (
            select(CallSession)
            .where(CallSession.id == call_id)
            .options(selectinload(CallSession.transcripts), selectinload(CallSession.summary))
        )
        return self.db.scalars(stmt).first()

    def list(self) -> list[CallSession]:
        stmt = select(CallSession).order_by(CallSession.started_at.desc()).options(
            selectinload(CallSession.summary)
        )
        return list(self.db.scalars(stmt).all())

    def add_transcript(self, call_id: str, speaker: str, text: str) -> CallTranscript:
        sequence = self.db.scalar(
            select(CallTranscript.sequence)
            .where(CallTranscript.call_id == call_id)
            .order_by(CallTranscript.sequence.desc())
        )
        transcript = CallTranscript(
            call_id=call_id,
            speaker=speaker,
            text=text,
            sequence=0 if sequence is None else sequence + 1,
        )
        self.db.add(transcript)
        self.db.commit()
        self.db.refresh(transcript)
        return transcript

    def add_event(self, call_id: str, event_type: str, payload: dict) -> CallEvent:
        event = CallEvent(
            call_id=call_id,
            type=event_type,
            payload_json=json.dumps(payload, default=str),
        )
        self.db.add(event)
        self.db.commit()
        self.db.refresh(event)
        return event

    def events(self, call_id: str) -> list[CallEvent]:
        stmt = select(CallEvent).where(CallEvent.call_id == call_id).order_by(CallEvent.created_at)
        return list(self.db.scalars(stmt).all())

    def save(self, call: CallSession) -> CallSession:
        self.db.add(call)
        self.db.commit()
        self.db.refresh(call)
        return call

    def save_summary(self, summary: CallSummary) -> CallSummary:
        self.db.add(summary)
        self.db.commit()
        self.db.refresh(summary)
        return summary
