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

WEEKDAYS = {
    "monday": 0,
    "tuesday": 1,
    "wednesday": 2,
    "thursday": 3,
    "friday": 4,
    "saturday": 5,
    "sunday": 6,
}
MONTHS = {
    "january": 1,
    "jan": 1,
    "february": 2,
    "feb": 2,
    "march": 3,
    "mar": 3,
    "april": 4,
    "apr": 4,
    "may": 5,
    "june": 6,
    "jun": 6,
    "july": 7,
    "jul": 7,
    "august": 8,
    "aug": 8,
    "september": 9,
    "sep": 9,
    "sept": 9,
    "october": 10,
    "oct": 10,
    "november": 11,
    "nov": 11,
    "december": 12,
    "dec": 12,
}
DIGIT_WORDS = {
    "zero": "0",
    "oh": "0",
    "o": "0",
    "one": "1",
    "two": "2",
    "three": "3",
    "four": "4",
    "five": "5",
    "six": "6",
    "seven": "7",
    "eight": "8",
    "nine": "9",
}
DATE_PATTERN = (
    r"\b(?:\d{4}-\d{1,2}-\d{1,2}|\d{1,2}/\d{1,2}/\d{2,4}|"
    r"\d{1,2}\s+(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|"
    r"jul(?:y)?|aug(?:ust)?|sep(?:t|tember)?|oct(?:ober)?|nov(?:ember)?|"
    r"dec(?:ember)?)(?:,?\s+\d{4})?|"
    r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|"
    r"aug(?:ust)?|sep(?:t|tember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
    r"\.?\s+\d{1,2}(?:,?\s+\d{4})?|"
    r"today|tomorrow|monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b"
)
TIME_PATTERN = (
    r"\b(?:at\s+)?(?:[01]?\d|2[0-3])(?::[0-5]\d)?\s*(?:am|pm)\b|"
    r"\b(?:[01]?\d|2[0-3]):[0-5]\d\b"
)
TRANSFER_DECLINED_CALLER_MESSAGE = (
    "The team isn't available right now. I can keep helping here or capture a callback request."
)


class ConversationAgent:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.calls = CallRepository(db)
        self.llm = LLMService()
        self.transfer = TwilioTransferService()

    async def start_call(self, caller_identity: str) -> CallSession:
        call = self.calls.create(caller_identity)
        greeting = (
            "Hi, this is Asha. I can help book appointments or connect you with a person. "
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
        slot_update_supplied = bool(self._extract_date_part(text) or self._extract_time_part(text))

        if call.active_tool == "appointment_booked" and self._is_negative_reply(text):
            await self._end_after_booking(call)
        elif intent in {Intent.HUMAN_TRANSFER, Intent.BILLING, Intent.COMPLAINT}:
            await self.start_transfer(call.id)
        elif intent == Intent.EMERGENCY:
            await self._speak(
                call,
                "This sounds urgent. Please call your local emergency number immediately. "
                "I can still connect you to a person if you want.",
            )
        elif intent == Intent.GOODBYE:
            await self.end_call(call.id)
        elif call.active_tool == "appointment_booked":
            await self._speak(
                call,
                "Sure. Please tell me what else you need help with.",
            )
        elif self._ready_to_book(call):
            if call.active_tool == "availability_failed" and not slot_update_supplied:
                await self._speak(
                    call,
                    "That slot is unavailable. Please suggest another date and time.",
                )
            else:
                await self._book_from_memory(call)
        else:
            await self._speak(call, self._next_prompt(call))

        refreshed = self._require_call(call.id)
        if refreshed.status == "connected" and not refreshed.takeover_active:
            await self._set_state(refreshed, "listening", {"intent": refreshed.detected_intent})
        return self._require_call(call.id)

    async def _end_after_booking(self, call: CallSession) -> None:
        await self._speak(
            call,
            "Thanks. I will end the call now and show the call summary.",
        )
        await self.end_call(call.id)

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
            "I'm going to brief a human teammate and see if they can take over the call.",
        )
        await self._record_event(
            saved,
            "ToolFinished",
            {"tool": "warm_transfer", "state": result.state, "message": result.message},
        )
        return self._require_call(call.id)

    async def accept_transfer(self, call_id: str, generate_summary: bool = True) -> CallSession:
        call = self._require_call(call_id)
        call.status = "transferred"
        call.agent_state = "exited"
        call.transfer_state = "accepted"
        if call.ended_at is None:
            call.ended_at = datetime.utcnow()
        saved = self.calls.save(call)
        await self._record_event(saved, "TransferAccepted", {"summary": call.transfer_summary})
        if generate_summary:
            await self.end_call(call.id, transferred=True)
        else:
            await self._record_event(saved, "CallEnded", {"status": saved.status})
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
            TRANSFER_DECLINED_CALLER_MESSAGE,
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
            r"(?:my name is|name is|i am|i'm)\s+([a-zA-Z][a-zA-Z .'-]{1,60}?)"
            r"(?=\s+(?:for|on|and|preferred|preferr?ed|date|time|reason|reson|"
            r"my phone|phone|contact|number)\b|[.,]|$)",
            text,
            re.I,
        )
        reason_match = re.search(
            r"(?:for|because|reason is|reson is|reason for (?:the )?visit is|"
            r"visit is|about)\s+([a-zA-Z][a-zA-Z0-9 ,.'-]{2,100}?)"
            r"(?=\s+(?:on|at|and my phone|and phone|and contact|and preferred|"
            r"my phone|phone|contact|number|preferred|"
            r"today|tomorrow|monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b|"
            r"\s+\d{4}-|\s+\d{1,2}/\d{1,2}/\d{2,4}|$)",
            text,
            re.I,
        )
        if name_match and not call.collected_name:
            call.collected_name = name_match.group(1).strip().rstrip(".")
        if not call.collected_contact_number:
            call.collected_contact_number = self._extract_contact_number(text)
        if reason_match and not call.collected_reason:
            call.collected_reason = reason_match.group(1).strip().rstrip(".")
        slot_update = call.active_tool in {"availability_failed", "booking_failed"}
        if slot_update or not self._preferred_datetime_complete(call.collected_preferred_datetime):
            call.collected_preferred_datetime = self._merge_preferred_datetime(
                call.collected_preferred_datetime,
                text,
            )
        self.calls.save(call)

    def _ready_to_book(self, call: CallSession) -> bool:
        return all(
            [
                call.collected_name,
                call.collected_contact_number,
                call.collected_reason,
                self._preferred_datetime_complete(call.collected_preferred_datetime),
            ]
        )

    def _missing_booking_fields(self, call: CallSession) -> list[str]:
        missing = []
        if not call.collected_name:
            missing.append("your name")
        if not call.collected_reason:
            missing.append("the reason for the visit")
        if not call.collected_preferred_datetime:
            missing.append("your preferred date and time")
        elif not self._extract_date_part(call.collected_preferred_datetime):
            missing.append("the preferred date")
        elif not self._extract_time_part(call.collected_preferred_datetime):
            missing.append("the preferred time")
        if not call.collected_contact_number:
            missing.append("your contact number")
        return missing

    def _merge_preferred_datetime(self, current: str | None, text: str) -> str | None:
        date_part = self._extract_date_part(text)
        time_part = self._extract_time_part(text)
        current_date = self._extract_date_part(current or "")
        current_time = self._extract_time_part(current or "")
        if date_part and time_part:
            return f"{date_part} at {time_part}"
        if date_part and current_time:
            return f"{date_part} at {current_time}"
        if current_date and time_part:
            return f"{current_date} at {time_part}"
        return date_part or time_part or current

    def _preferred_datetime_complete(self, raw: str | None) -> bool:
        if not raw:
            return False
        return bool(self._extract_date_part(raw) and self._extract_time_part(raw))

    def _extract_date_part(self, text: str) -> str | None:
        match = re.search(DATE_PATTERN, text, re.I)
        return match.group(0).strip().rstrip(".") if match else None

    def _extract_time_part(self, text: str) -> str | None:
        match = re.search(TIME_PATTERN, text, re.I)
        if not match:
            return None
        return re.sub(r"^at\s+", "", match.group(0).strip(), flags=re.I)

    def _extract_contact_number(self, text: str) -> str | None:
        phone_matches = list(phonenumbers.PhoneNumberMatcher(text, "IN"))
        if phone_matches:
            return phone_matches[-1].raw_string.strip()

        contact_context = re.search(
            r"(?:phone|contact|number)(?:\s+number)?(?:\s+is)?\s+(.{6,120})",
            text,
            re.I,
        )
        if contact_context:
            candidate = contact_context.group(1)
        elif re.fullmatch(r"[\s+\d().-]+", text.strip()) or re.fullmatch(
            r"[\s.,+-]*(?:(?:zero|oh|o|one|two|three|four|five|six|seven|eight|nine)\b[\s.,+-]*){7,15}",
            text.strip(),
            re.I,
        ):
            candidate = text
        else:
            return None
        digits = self._digits_from_speech(candidate)
        if 7 <= len(digits.lstrip("+")) <= 15:
            return digits
        return None

    def _digits_from_speech(self, text: str) -> str:
        parts: list[str] = []
        for token in re.findall(r"\+|\d+|[a-zA-Z]+", text.lower()):
            if token == "+" or token == "plus":
                if not parts:
                    parts.append("+")
            elif token.isdigit():
                parts.append(token)
            elif token in DIGIT_WORDS:
                parts.append(DIGIT_WORDS[token])
        return "".join(parts)

    def _is_negative_reply(self, text: str) -> bool:
        normalized = re.sub(r"[^a-z0-9\s]", " ", text.lower()).strip()
        normalized = re.sub(r"\s+", " ", normalized)
        negative_phrases = {
            "no",
            "no thanks",
            "no thank you",
            "nothing",
            "nothing else",
            "thats all",
            "that is all",
            "all good",
            "done",
            "end",
            "end call",
            "bye",
            "goodbye",
        }
        return normalized in negative_phrases or normalized.startswith("no ")

    def _parse_preferred_datetime(self, raw: str) -> datetime:
        normalized = raw.lower()
        if normalized.startswith("tomorrow"):
            return self._parse_relative_time(raw, days=1)
        if normalized.startswith("today"):
            return self._parse_relative_time(raw, days=0)
        for day_name, weekday in WEEKDAYS.items():
            if normalized.startswith(day_name):
                now = datetime.utcnow()
                days = (weekday - now.weekday()) % 7
                parsed = self._parse_relative_time(raw, days=days)
                if parsed <= now:
                    parsed = self._parse_relative_time(raw, days=days + 7)
                return parsed
        date_part = self._extract_date_part(raw)
        time_part = self._extract_time_part(raw)
        if not date_part or not time_part:
            raise ValueError("Missing date or time")
        date_value = self._parse_date_part(date_part)
        hour, minute = self._parse_time_part(time_part)
        return date_value.replace(hour=hour, minute=minute, second=0, microsecond=0)

    def _parse_date_part(self, raw: str) -> datetime:
        normalized = raw.lower().strip().rstrip(".")
        if re.fullmatch(r"\d{4}-\d{1,2}-\d{1,2}", normalized):
            return datetime.fromisoformat(normalized)
        slash_match = re.fullmatch(r"(\d{1,2})/(\d{1,2})/(\d{2,4})", normalized)
        if slash_match:
            first = int(slash_match.group(1))
            second = int(slash_match.group(2))
            year = int(slash_match.group(3))
            if year < 100:
                year += 2000
            month, day = (first, second) if first <= 12 else (second, first)
            return datetime(year, month, day)
        month_match = re.fullmatch(
            r"([a-z]+)\.?\s+(\d{1,2})(?:,?\s+(\d{4}))?",
            normalized,
        )
        if month_match:
            month = MONTHS[month_match.group(1)]
            day = int(month_match.group(2))
            now = datetime.utcnow()
            year = int(month_match.group(3) or now.year)
            parsed = datetime(year, month, day)
            if not month_match.group(3) and parsed.date() < now.date():
                parsed = datetime(year + 1, month, day)
            return parsed
        day_month_match = re.fullmatch(
            r"(\d{1,2})\s+([a-z]+)\.?(?:,?\s+(\d{4}))?",
            normalized,
        )
        if day_month_match:
            day = int(day_month_match.group(1))
            month = MONTHS[day_month_match.group(2)]
            now = datetime.utcnow()
            year = int(day_month_match.group(3) or now.year)
            parsed = datetime(year, month, day)
            if not day_month_match.group(3) and parsed.date() < now.date():
                parsed = datetime(year + 1, month, day)
            return parsed
        raise ValueError("Missing date")

    def _parse_time_part(self, raw: str) -> tuple[int, int]:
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
        return hour, minute

    def _parse_relative_time(self, raw: str, days: int) -> datetime:
        time_part = self._extract_time_part(raw)
        if not time_part:
            raise ValueError("Missing time")
        hour, minute = self._parse_time_part(time_part)
        target = datetime.utcnow().replace(hour=hour, minute=minute, second=0, microsecond=0)
        return target + timedelta(days=days)

    async def _book_from_memory(self, call: CallSession) -> None:
        assert call.collected_name
        assert call.collected_contact_number
        assert call.collected_reason
        assert call.collected_preferred_datetime
        try:
            existing = AppointmentRepository(self.db).get_for_call(call.id)
            if existing:
                call.active_tool = "appointment_booked"
                self.calls.save(call)
                existing_time = existing.starts_at.strftime("%A, %d %B at %I:%M %p")
                await self._speak(
                    call,
                    f"You're already booked for {existing_time}. "
                    f"Your booking code is {existing.booking_code}.",
                )
                return
            starts_at = self._parse_preferred_datetime(call.collected_preferred_datetime)
            call.active_tool = "check_availability"
            self.calls.save(call)
            await self._record_event(
                call,
                "ToolStarted",
                {
                    "tool": "check_availability",
                    "action": "checking_existing_appointment_database",
                    "message": "Checking the existing appointment database for this slot.",
                },
            )
            availability = check_availability(self.db, starts_at)
            await self._record_event(
                call,
                "ToolFinished",
                {
                    "tool": "check_availability",
                    "action": "existing_appointment_database_checked",
                    **availability,
                },
            )
            if not availability["available"]:
                call.active_tool = "availability_failed"
                self.calls.save(call)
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
            call.active_tool = "appointment_booked"
            self.calls.save(call)
            await self._record_event(
                call,
                "ToolFinished",
                {
                    "tool": "book_appointment",
                    "appointment_id": appointment.id,
                    "booking_code": appointment.booking_code,
                },
            )
            await self._speak(
                call,
                f"You're booked for {appointment.starts_at.strftime('%A, %d %B at %I:%M %p')}. "
                f"Reason: {appointment.reason}. Contact number: {appointment.contact_number}. "
                f"Your booking code is {appointment.booking_code}. "
                "Do you need anything else before I end the call?",
            )
        except (AppointmentToolError, ValueError) as exc:
            call.active_tool = "booking_failed"
            self.calls.save(call)
            await self._speak(call, f"I could not complete the booking: {exc}")

    def _next_prompt(self, call: CallSession) -> str:
        missing = self._missing_booking_fields(call)
        if missing:
            if len(missing) == 4:
                return (
                    "I can help with that. Please say the booking details in one sentence: "
                    "your name, the reason for the visit, your preferred date and time, "
                    "and your contact number."
                )
            if len(missing) == 1:
                return f"I captured the other details. Please share {missing[0]}."
            return (
                "I captured what I could. Please share "
                + ", ".join(missing)
                + " in one sentence."
            )
        return "I'm listening. Would you like to book, change, cancel, or speak with a person?"

    def _warm_transfer_summary(self, call: CallSession) -> str:
        last_caller_line = next(
            (
                item.text
                for item in sorted(call.transcripts, key=lambda item: item.sequence, reverse=True)
                if item.speaker == "caller"
            ),
            None,
        )
        bits = [f"The caller needs help with {call.detected_intent.replace('_', ' ')}."]
        if call.collected_name:
            bits.append(f"Caller name: {call.collected_name}.")
        if call.collected_reason:
            bits.append(f"Reason: {call.collected_reason}.")
        if call.collected_preferred_datetime:
            bits.append(f"Preferred time: {call.collected_preferred_datetime}.")
        if call.collected_contact_number:
            bits.append(f"Contact number: {call.collected_contact_number}.")
        if last_caller_line:
            bits.append(f"Most recent caller message: {last_caller_line}.")
        bits.append("Ask whether you can take over this call now.")
        return " ".join(bits)

    async def _generate_summary(self, call: CallSession) -> CallSummary:
        existing = call.summary
        if existing:
            return existing
        transcripts = [
            (item.speaker, item.text) for item in sorted(call.transcripts, key=lambda t: t.sequence)
        ]
        appointment_for_call = AppointmentRepository(self.db).get_for_call(call.id)
        duration = int(((call.ended_at or datetime.utcnow()) - call.started_at).total_seconds())
        metadata = {
            "intent": call.detected_intent,
            "appointment_id": appointment_for_call.id if appointment_for_call else None,
            "booking_code": appointment_for_call.booking_code if appointment_for_call else None,
            "transfer_occurred": call.transfer_state == "accepted",
        }
        try:
            text = await self.llm.summarize(transcripts, metadata)
        except Exception:
            text = self._fallback_summary(call, appointment_for_call)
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

    def _fallback_summary(self, call: CallSession, appointment) -> str:
        lines = [
            f"Customer need: {call.detected_intent.replace('_', ' ')}.",
            "Outcome: Call ended after assistance.",
        ]
        if appointment:
            lines.append(
                "Appointment booked: "
                f"{appointment.customer_name} for {appointment.reason} on "
                f"{appointment.starts_at.strftime('%A, %d %B at %I:%M %p')}."
            )
            lines.append(f"Booking code: {appointment.booking_code}.")
        if call.transfer_state == "accepted":
            lines.append("Transfer outcome: caller was transferred to a human agent.")
        elif call.transfer_state == "declined":
            lines.append("Transfer outcome: human agent declined or was unavailable.")
        else:
            lines.append("Transfer outcome: no transfer occurred.")
        lines.append("Sentiment: neutral.")
        lines.append("Follow-up actions: none requested.")
        return "\n".join(lines)
