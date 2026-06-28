import json
from datetime import datetime, timedelta

import pytest

from app.agents.conversation_agent import ConversationAgent
from app.repositories.appointments import AppointmentRepository
from app.repositories.calls import CallRepository
from app.tools.appointment_tools import book_appointment


def test_collects_slash_date_then_time_followup(db_session):
    agent = ConversationAgent(db_session)
    call = CallRepository(db_session).create("field-test")

    agent._collect_fields(call, "My name is Aksha for dental cleaning on 06/30/2026.")
    call = CallRepository(db_session).get(call.id)

    assert call is not None
    assert call.collected_name == "Aksha"
    assert call.collected_reason == "dental cleaning"
    assert call.collected_preferred_datetime == "06/30/2026"
    assert not agent._ready_to_book(call)
    assert agent._next_prompt(call) == (
        "I captured what I could. Please share the preferred time, "
        "your contact number in one sentence."
    )

    agent._collect_fields(call, "3 PM")
    call = CallRepository(db_session).get(call.id)

    assert call is not None
    assert call.collected_preferred_datetime == "06/30/2026 at 3 PM"
    assert agent._parse_preferred_datetime(call.collected_preferred_datetime) == datetime(
        2026, 6, 30, 15, 0
    )


def test_collects_spoken_contact_number(db_session):
    agent = ConversationAgent(db_session)
    call = CallRepository(db_session).create("phone-test")

    agent._collect_fields(
        call,
        "My contact number is nine eight seven six five four three two one zero.",
    )
    call = CallRepository(db_session).get(call.id)

    assert call is not None
    assert call.collected_contact_number == "9876543210"


def test_collects_weekday_time_without_polluting_reason(db_session):
    agent = ConversationAgent(db_session)
    call = CallRepository(db_session).create("weekday-test")

    agent._collect_fields(
        call,
        "My name is Aksha for eye checkup Monday at 3 PM and my phone number is 9876543210.",
    )
    call = CallRepository(db_session).get(call.id)

    assert call is not None
    assert call.collected_reason == "eye checkup"
    assert call.collected_preferred_datetime == "Monday at 3 PM"
    assert call.collected_contact_number == "9876543210"


def test_collects_all_booking_details_from_one_sentence(db_session):
    agent = ConversationAgent(db_session)
    call = CallRepository(db_session).create("one-shot-test")

    agent._collect_fields(
        call,
        "My name is Akshansh and preferred date is 30 June 2026 at 5pm "
        "and reason is eye checkup and contact number is 9876543210.",
    )
    call = CallRepository(db_session).get(call.id)

    assert call is not None
    assert call.collected_name == "Akshansh"
    assert call.collected_reason == "eye checkup"
    assert call.collected_preferred_datetime == "30 June 2026 at 5pm"
    assert call.collected_contact_number == "9876543210"
    assert agent._ready_to_book(call)
    assert agent._parse_preferred_datetime(call.collected_preferred_datetime) == datetime(
        2026, 6, 30, 17, 0
    )


def test_prompt_asks_for_one_sentence_then_only_missing_fields(db_session):
    agent = ConversationAgent(db_session)
    call = CallRepository(db_session).create("prompt-test")

    assert agent._next_prompt(call) == (
        "I can help with that. Please say the booking details in one sentence: "
        "your name, the reason for the visit, your preferred date and time, "
        "and your contact number."
    )

    agent._collect_fields(
        call,
        "My name is Akshansh and preferred date is 30 June 2026 at 5pm "
        "and reason is eye checkup.",
    )
    call = CallRepository(db_session).get(call.id)

    assert call is not None
    assert call.collected_name == "Akshansh"
    assert call.collected_reason == "eye checkup"
    assert call.collected_preferred_datetime == "30 June 2026 at 5pm"
    assert call.collected_contact_number is None
    assert agent._next_prompt(call) == (
        "I captured the other details. Please share your contact number."
    )


def _next_valid_slot() -> datetime:
    slot = (datetime.utcnow() + timedelta(days=1)).replace(
        hour=10, minute=0, second=0, microsecond=0
    )
    while slot.weekday() >= 6:
        slot += timedelta(days=1)
    return slot


@pytest.mark.asyncio
async def test_booking_flow_checks_availability_and_reads_short_code(db_session):
    agent = ConversationAgent(db_session)
    call = CallRepository(db_session).create("booking-flow-test")
    slot = _next_valid_slot()
    call.collected_name = "Aksha"
    call.collected_reason = "eye checkup"
    call.collected_contact_number = "9876543210"
    call.collected_preferred_datetime = slot.strftime("%Y-%m-%d %H:%M")

    await agent._book_from_memory(call)

    updated = CallRepository(db_session).get(call.id)
    appointment = AppointmentRepository(db_session).list()[0]
    events = CallRepository(db_session).events(call.id)
    payloads = [json.loads(event.payload_json) for event in events]

    assert updated is not None
    assert updated.active_tool == "appointment_booked"
    assert appointment.booking_code.startswith("BK-")
    assert any(
        payload.get("action") == "checking_existing_appointment_database"
        for payload in payloads
    )
    assert any(payload.get("booking_code") == appointment.booking_code for payload in payloads)
    assert any(appointment.booking_code in line.text for line in updated.transcripts)
    assert not any(appointment.id in line.text for line in updated.transcripts)

    await agent._book_from_memory(updated)
    refreshed = CallRepository(db_session).get(call.id)

    assert refreshed is not None
    assert refreshed.active_tool == "appointment_booked"
    assert len(AppointmentRepository(db_session).list()) == 1
    assert "already booked" in refreshed.transcripts[-1].text
    assert appointment.booking_code in refreshed.transcripts[-1].text


@pytest.mark.asyncio
async def test_handle_caller_text_books_one_sentence_without_field_prompts(db_session):
    agent = ConversationAgent(db_session)
    call = CallRepository(db_session).create("one-shot-handle-test")
    slot = _next_valid_slot()
    spoken_slot = slot.strftime("%d %B %Y at %I:%M %p")

    await agent.handle_caller_text(
        call.id,
        "I want to book an appointment. My name is Akshansh and "
        f"preferred date is {spoken_slot} and reason is eye checkup "
        "and contact number is 9876543210.",
    )

    updated = CallRepository(db_session).get(call.id)

    assert updated is not None
    assert updated.collected_name == "Akshansh"
    assert updated.collected_reason == "eye checkup"
    assert updated.collected_contact_number == "9876543210"
    assert updated.active_tool == "appointment_booked"
    assert not any("Please share your name" in line.text for line in updated.transcripts)
    assert any("Your booking code is BK-" in line.text for line in updated.transcripts)


@pytest.mark.asyncio
async def test_no_after_booking_ends_call_and_generates_summary(db_session):
    agent = ConversationAgent(db_session)

    async def fake_summary(transcript, metadata):
        booking = metadata.get("booking_code") or "none"
        return (
            "Customer booked an eye checkup appointment. "
            f"Booking code: {booking}. No further help was needed."
        )

    agent.llm.summarize = fake_summary
    call = CallRepository(db_session).create("booking-end-test")
    slot = _next_valid_slot()
    spoken_slot = slot.strftime("%d %B %Y at %I:%M %p")

    booked = await agent.handle_caller_text(
        call.id,
        "I want to book an appointment. My name is Akshansh and "
        f"preferred date is {spoken_slot} and reason is eye checkup "
        "and contact number is 9876543210.",
    )

    assert booked.status == "connected"
    assert booked.active_tool == "appointment_booked"
    assert "Do you need anything else before I end the call?" in booked.transcripts[-1].text

    ended = await agent.handle_caller_text(call.id, "No thanks.")
    events = CallRepository(db_session).events(call.id)
    event_types = [event.type for event in events]

    assert ended.status == "ended"
    assert ended.agent_state == "ended"
    assert ended.summary is not None
    assert "Booking code: BK-" in ended.summary.summary
    assert "Thanks. I will end the call now" in ended.transcripts[-1].text
    assert "CallEnded" in event_types
    assert "SummaryGenerated" in event_types


@pytest.mark.asyncio
async def test_end_call_uses_real_detail_fallback_when_summary_provider_fails(db_session):
    agent = ConversationAgent(db_session)

    async def broken_summary(transcript, metadata):
        raise RuntimeError("summary provider unavailable")

    agent.llm.summarize = broken_summary
    call = CallRepository(db_session).create("summary-fallback-test")
    slot = _next_valid_slot()
    call.collected_name = "Akshansh"
    call.collected_reason = "eye checkup"
    call.collected_contact_number = "9876543210"
    call.collected_preferred_datetime = slot.strftime("%Y-%m-%d %H:%M")

    await agent._book_from_memory(call)
    ended = await agent.handle_caller_text(call.id, "no")

    assert ended.status == "ended"
    assert ended.summary is not None
    assert "Appointment booked: Akshansh for eye checkup" in ended.summary.summary
    assert "Booking code: BK-" in ended.summary.summary


@pytest.mark.asyncio
async def test_unavailable_slot_keeps_details_and_replaces_only_slot(db_session):
    agent = ConversationAgent(db_session)
    call = CallRepository(db_session).create("replacement-slot-test")
    unavailable = _next_valid_slot()
    replacement = unavailable + timedelta(days=1)
    while replacement.weekday() >= 6:
        replacement += timedelta(days=1)
    book_appointment(
        db_session,
        call_id=None,
        customer_name="Existing Patient",
        contact_number="+919876543211",
        reason="Existing booking",
        starts_at=unavailable,
    )
    call.collected_name = "Akshansh"
    call.collected_reason = "eye checkup"
    call.collected_contact_number = "9876543210"
    call.collected_preferred_datetime = unavailable.strftime("%Y-%m-%d %H:%M")

    await agent._book_from_memory(call)
    failed = CallRepository(db_session).get(call.id)

    assert failed is not None
    assert failed.active_tool == "availability_failed"
    assert len(AppointmentRepository(db_session).list()) == 1

    await agent.handle_caller_text(call.id, f"Please try {replacement:%Y-%m-%d %H:%M}.")
    updated = CallRepository(db_session).get(call.id)
    appointments = AppointmentRepository(db_session).list()

    assert updated is not None
    assert updated.collected_name == "Akshansh"
    assert updated.collected_reason == "eye checkup"
    assert updated.collected_contact_number == "9876543210"
    assert updated.collected_preferred_datetime == replacement.strftime("%Y-%m-%d at %H:%M")
    assert updated.active_tool == "appointment_booked"
    assert len(appointments) == 2
    assert any(item.call_id == call.id for item in appointments)
