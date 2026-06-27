import re
from datetime import datetime, timedelta

import phonenumbers
from sqlalchemy.orm import Session

from app.events.event_bus import event_bus
from app.models.call import CallSession, CallSummary
from app.repositories.appointments import AppointmentRepository
from app.repositories.calls import CallRepository
from app.services.intent import Intent, detect_intent
from app.services.llm import LLMService
from app.services.provider_config import ProviderConfigurationError
from app.services.transfer import TwilioTransferService
from app.tools.appointment_tools import AppointmentToolError, book_appointment, check_availability


class ConversationAgent:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.calls = CallRepository(db)
        self.llm = LLMService()
        self.transfer = TwilioTransferService()

    async def start_call(self, caller_identity: str) -> CallSession:
        call = self.calls.create(caller_identity)
        greeting = (
            "Hi, this is Agent A. I can help book appointments or connect you with a person. "
            "How can I help today?"
        )
        self.calls.add_transcript(call.id, "agent", greeting)
        await self._record_event(call, "CallStarted", {"room_name": call.room_name})
        await self._record_event(call, "TranscriptReceived", {"speaker": "agent", "text": greeting})
        return call

    async def handle_caller_text(self, call_id: str, text: str) -> CallSession:
        call = self._require_call(call_id)
        self.calls.add_transcript(call.id, "caller", text)
        await self._record_event(call, "TranscriptReceived", {"speaker": "caller", "text": text})
        if call.takeover_active:
            await self._record_event(call, "AgentPaused", {"reason": "watcher_takeover"})
            return self.calls.save(call)

        intent = detect_intent(text)
        if intent != Intent.UNKNOWN:
            call.detected_intent = intent.value
        await self._set_state(call, "thinking", {"intent": call.detected_intent})
        self._collect_fields(call, text)

        if intent in {Intent.HUMAN_TRANSFER, Intent.BILLING, Intent.COMPLAINT}:
            await self.start_transfer(call.id)
        elif intent == Intent.EMERGENCY:
            await self._speak(
                call,
                "This sounds urgent. Please call your local emergency number immediately. "
                "I can still connect you to a person if you want.",
            )
        elif intent == Intent.GOODBYE:
            await self.end_call(call.id)
        elif self._ready_to_book(call):
            await self._book_from_memory(call)
        else:
            await self._speak(call, self._next_prompt(call))

        await self._set_state(call, "listening", {"intent": call.detected_intent})
        return self._require_call(call.id)

    async def watcher_say(self, call_id: str, watcher_name: str, text: str) -> CallSession:
        call = self._require_call(call_id)
        transcript = self.calls.add_transcript(call.id, watcher_name, text)
        await self._record_event(
            call,
            "TranscriptReceived",
            {"speaker": watcher_name, "text": text, "sequence": transcript.sequence},
        )
        return call

    async def take_over(self, call_id: str) -> CallSession:
        call = self._require_call(call_id)
        call.takeover_active = True
        call.agent_state = "paused"
        saved = self.calls.save(call)
        await self._record_event(saved, "TakeoverStarted", {"agent_state": "paused"})
        return saved

    async def return_control(self, call_id: str) -> CallSession:
        call = self._require_call(call_id)
        call.takeover_active = False
        call.agent_state = "listening"
        saved = self.calls.save(call)
        await self._record_event(saved, "TakeoverEnded", {"agent_state": "listening"})
        await self._speak(saved, "I'm back on the line and ready to continue helping.")
        refreshed = self._require_call(call.id)
        await self._set_state(refreshed, "listening", {"intent": refreshed.detected_intent})
        return self._require_call(call.id)

    async def start_transfer(self, call_id: str, human_number: str | None = None) -> CallSession:
        call = self._require_call(call_id)
        call.status = "transferring"
        call.transfer_state = "summarizing"
        call.active_tool = "warm_transfer"
        summary = self._warm_transfer_summary(call)
        call.transfer_summary = summary
        self.calls.save(call)
        await self._record_event(call, "TransferStarted", {"summary": summary})
        try:
            result = self.transfer.start_transfer(call.id, summary, human_number)
        except ProviderConfigurationError:
            call.status = "connected"
            call.transfer_state = "failed"
            call.active_tool = None
            failed = self.calls.save(call)
            await self._record_event(failed, "TransferFailed", {"summary": summary})
            raise
        call.transfer_state = result.state
        call.active_tool = None
        saved = self.calls.save(call)
        await self._speak(
            saved,
            "I’m going to brief a human teammate and see if they can take over the call.",
        )
        await self._record_event(
            saved,
            "ToolFinished",
            {"tool": "warm_transfer", "state": result.state, "message": result.message},
        )
        return saved

    async def accept_transfer(self, call_id: str) -> CallSession:
        call = self._require_call(call_id)
        call.status = "transferred"
        call.agent_state = "exited"
        call.transfer_state = "accepted"
        saved = self.calls.save(call)
        await self._record_event(saved, "TransferAccepted", {"summary": call.transfer_summary})
        await self.end_call(call.id, transferred=True)
        return self._require_call(call.id)

    async def decline_transfer(self, call_id: str) -> CallSession:
        call = self._require_call(call_id)
        call.status = "connected"
        call.agent_state = "speaking"
        call.transfer_state = "declined"
        saved = self.calls.save(call)
        await self._record_event(saved, "TransferDeclined", {"summary": call.transfer_summary})
        await self._speak(
            saved,
            "The team is not available right now. "
            "I can keep helping here or capture a callback request.",
        )
        return self._require_call(call.id)

    async def end_call(self, call_id: str, transferred: bool = False) -> CallSession:
        call = self._require_call(call_id)
        if call.ended_at is None:
            call.ended_at = datetime.utcnow()
        call.status = "ended" if not transferred else "transferred"
        call.agent_state = "ended"
        saved = self.calls.save(call)
        summary = await self._generate_summary(saved)
        await self._record_event(saved, "CallEnded", {"status": saved.status})
        await self._record_event(saved, "SummaryGenerated", {"summary": summary.summary})
        return self._require_call(call.id)

    def _require_call(self, call_id: str) -> CallSession:
        call = self.calls.get(call_id)
        if call is None:
            raise LookupError("Call not found")
        return call

    async def _set_state(self, call: CallSession, state: str, payload: dict) -> None:
        call.agent_state = state
        self.calls.save(call)
        await self._record_event(call, "AgentStateChanged", {"state": state, **payload})

    async def _speak(self, call: CallSession, text: str) -> None:
        call.agent_state = "speaking"
        self.calls.save(call)
        transcript = self.calls.add_transcript(call.id, "agent", text)
        await self._record_event(
            call,
            "TranscriptReceived",
            {"speaker": "agent", "text": text, "sequence": transcript.sequence},
        )

    async def _record_event(self, call: CallSession, event_type: str, payload: dict) -> None:
        self.calls.add_event(call.id, event_type, payload)
        await event_bus.publish(call.id, event_type, payload)

    def _collect_fields(self, call: CallSession, text: str) -> None:
        name_match = re.search(
            r"(?:my name is|i am|i'm)\s+([a-zA-Z][a-zA-Z .'-]{1,60}?)"
            r"(?=\s+(?:for|on|and|my phone|phone|contact|number)\b|[.,]|$)",
            text,
            re.I,
        )
        phone_matches = list(phonenumbers.PhoneNumberMatcher(text, "IN"))
        reason_match = re.search(
            r"(?:for|because|reason is|about)\s+([a-zA-Z][a-zA-Z0-9 ,.'-]{2,100}?)"
            r"(?=\s+(?:on|at|and my phone|my phone|phone|contact|number)\b|\d{4}-|$)",
            text,
            re.I,
        )
        date_match = re.search(
            r"(\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}|"
            r"(?:today|tomorrow)\s+at\s+\d{1,2}(?::\d{2})?\s*(?:am|pm)?)",
            text,
            re.I,
        )
        if name_match and not call.collected_name:
            call.collected_name = name_match.group(1).strip().rstrip(".")
        if phone_matches and not call.collected_contact_number:
            call.collected_contact_number = phone_matches[-1].raw_string.strip()
        if reason_match and not call.collected_reason:
            call.collected_reason = reason_match.group(1).strip().rstrip(".")
        if date_match and not call.collected_preferred_datetime:
            call.collected_preferred_datetime = date_match.group(1).strip()
        self.calls.save(call)

    def _ready_to_book(self, call: CallSession) -> bool:
        return all(
            [
                call.collected_name,
                call.collected_contact_number,
                call.collected_reason,
                call.collected_preferred_datetime,
            ]
        )

    def _parse_preferred_datetime(self, raw: str) -> datetime:
        if raw.lower().startswith("tomorrow"):
            return self._parse_relative_time(raw, days=1)
        if raw.lower().startswith("today"):
            return self._parse_relative_time(raw, days=0)
        return datetime.fromisoformat(raw.replace(" ", "T"))

    def _parse_relative_time(self, raw: str, days: int) -> datetime:
        match = re.search(r"(\d{1,2})(?::(\d{2}))?\s*(am|pm)?", raw, re.I)
        if not match:
            raise ValueError("Missing time")
        hour = int(match.group(1))
        minute = int(match.group(2) or 0)
        suffix = (match.group(3) or "").lower()
        if suffix == "pm" and hour < 12:
            hour += 12
        if suffix == "am" and hour == 12:
            hour = 0
        target = datetime.utcnow().replace(hour=hour, minute=minute, second=0, microsecond=0)
        return target + timedelta(days=days)

    async def _book_from_memory(self, call: CallSession) -> None:
        assert call.collected_name
        assert call.collected_contact_number
        assert call.collected_reason
        assert call.collected_preferred_datetime
        try:
            starts_at = self._parse_preferred_datetime(call.collected_preferred_datetime)
            call.active_tool = "check_availability"
            self.calls.save(call)
            await self._record_event(call, "ToolStarted", {"tool": "check_availability"})
            availability = check_availability(self.db, starts_at)
            await self._record_event(
                call, "ToolFinished", {"tool": "check_availability", **availability}
            )
            if not availability["available"]:
                await self._speak(call, f"{availability['reason']} Please suggest another time.")
                return
            call.active_tool = "book_appointment"
            self.calls.save(call)
            await self._record_event(call, "ToolStarted", {"tool": "book_appointment"})
            appointment = book_appointment(
                self.db,
                call_id=call.id,
                customer_name=call.collected_name,
                contact_number=call.collected_contact_number,
                reason=call.collected_reason,
                starts_at=starts_at,
            )
            call.active_tool = None
            self.calls.save(call)
            await self._record_event(
                call,
                "ToolFinished",
                {"tool": "book_appointment", "appointment_id": appointment.id},
            )
            await self._speak(
                call,
                f"You're booked for {appointment.starts_at.strftime('%A, %d %B at %I:%M %p')}. "
                f"The appointment ID is {appointment.id}.",
            )
        except (AppointmentToolError, ValueError) as exc:
            call.active_tool = None
            self.calls.save(call)
            await self._speak(call, f"I could not complete the booking: {exc}")

    def _next_prompt(self, call: CallSession) -> str:
        missing = []
        if not call.collected_name:
            missing.append("your name")
        if not call.collected_reason:
            missing.append("the reason for the visit")
        if not call.collected_preferred_datetime:
            missing.append("your preferred date and time")
        if not call.collected_contact_number:
            missing.append("your contact number")
        if missing:
            return "I can help with that. Please share " + ", ".join(missing) + "."
        return "I’m listening. Would you like to book, change, cancel, or speak with a person?"

    def _warm_transfer_summary(self, call: CallSession) -> str:
        bits = [
            f"Intent: {call.detected_intent}.",
            f"Name: {call.collected_name or 'not captured'}.",
            f"Reason: {call.collected_reason or 'not captured'}.",
        ]
        return " ".join(bits)

    async def _generate_summary(self, call: CallSession) -> CallSummary:
        existing = call.summary
        if existing:
            return existing
        transcripts = [
            (item.speaker, item.text) for item in sorted(call.transcripts, key=lambda t: t.sequence)
        ]
        appointment = AppointmentRepository(self.db).list()
        appointment_for_call = next((item for item in appointment if item.call_id == call.id), None)
        duration = int(((call.ended_at or datetime.utcnow()) - call.started_at).total_seconds())
        text = await self.llm.summarize(
            transcripts,
            {
                "intent": call.detected_intent,
                "appointment_id": appointment_for_call.id if appointment_for_call else None,
                "transfer_occurred": call.transfer_state == "accepted",
            },
        )
        summary = CallSummary(
            call_id=call.id,
            summary=text,
            customer_name=call.collected_name,
            primary_intent=call.detected_intent,
            sentiment="negative" if call.detected_intent in {"complaint", "billing"} else "neutral",
            appointment_id=appointment_for_call.id if appointment_for_call else None,
            transfer_occurred=call.transfer_state == "accepted",
            duration_seconds=duration,
        )
        saved_summary = self.calls.save_summary(summary)
        call.summary = saved_summary
        return saved_summary
