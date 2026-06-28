import httpx
import pytest
from fastapi import BackgroundTasks
from starlette.requests import Request

from app.agents.conversation_agent import ConversationAgent
from app.api.routes.twilio import (
    TRANSFER_ACCEPTED_HUMAN_MESSAGE,
    TRANSFER_DECLINED_HUMAN_MESSAGE,
    transfer_decision,
    twilio_warm_transfer,
)
from app.repositories.calls import CallRepository
from app.services.provider_config import ProviderConfigurationError
from app.services.transfer import TransferResult, TwilioTransferService


def make_request(base_url: str) -> Request:
    parsed = httpx.URL(base_url)
    return Request(
        {
            "type": "http",
            "method": "POST",
            "path": "/api/twilio/warm-transfer/call-1",
            "headers": [(b"host", parsed.host.encode())],
            "scheme": parsed.scheme,
            "server": (parsed.host, parsed.port or (443 if parsed.scheme == "https" else 80)),
        }
    )


def test_transfer_rejects_localhost_keypad_callback(monkeypatch):
    service = TwilioTransferService()
    service.settings.twilio_account_sid = "AC123"
    service.settings.twilio_auth_token = "token"
    service.settings.twilio_from_number = "+15550000001"
    service.settings.human_agent_number = "+15550000002"
    service.settings.public_base_url = "http://localhost:8000"
    monkeypatch.setattr(service, "_detect_ngrok_public_url", lambda: None)

    with pytest.raises(ProviderConfigurationError, match="PUBLIC_BASE_URL"):
        service.start_transfer("call-1", "Intent: billing.")


def test_transfer_uses_detected_ngrok_webhook(monkeypatch):
    service = TwilioTransferService()
    service.settings.twilio_account_sid = "AC123"
    service.settings.twilio_auth_token = "token"
    service.settings.twilio_from_number = "+15550000001"
    service.settings.human_agent_number = "+15550000002"
    service.settings.public_base_url = "http://localhost:8000"
    monkeypatch.setattr(
        service, "_detect_ngrok_public_url", lambda: "https://auto-demo.ngrok-free.app"
    )
    request = httpx.Request("POST", "https://api.twilio.com/test")
    captured = {}

    def fake_post(url, data, auth, timeout):
        captured.update({"url": url, "data": data, "auth": auth, "timeout": timeout})
        return httpx.Response(201, json={"sid": "CA123"}, request=request)

    monkeypatch.setattr("app.services.transfer.httpx.post", fake_post)

    result = service.start_transfer("call-1", "Intent: billing.")

    assert result.provider_call_sid == "CA123"
    assert result.state == "dialing_human"
    assert captured["url"] == "https://api.twilio.com/2010-04-01/Accounts/AC123/Calls.json"
    assert captured["auth"] == ("AC123", "token")
    assert captured["data"]["To"] == "+15550000002"
    assert captured["data"]["From"] == "+15550000001"
    assert captured["data"]["Url"] == "https://auto-demo.ngrok-free.app/api/twilio/warm-transfer/call-1"
    assert "Twiml" not in captured["data"]


def test_transfer_uses_public_warm_transfer_webhook_when_available(monkeypatch):
    service = TwilioTransferService()
    service.settings.twilio_account_sid = "AC123"
    service.settings.twilio_auth_token = "token"
    service.settings.twilio_from_number = "+15550000001"
    service.settings.human_agent_number = "+15550000002"
    service.settings.public_base_url = "https://voice-demo.example.com"
    captured = {}
    request = httpx.Request("POST", "https://api.twilio.com/test")

    def fake_post(url, data, auth, timeout):
        captured.update({"url": url, "data": data, "auth": auth, "timeout": timeout})
        return httpx.Response(201, json={"sid": "CA123"}, request=request)

    monkeypatch.setattr("app.services.transfer.httpx.post", fake_post)

    service.start_transfer("call-1", "Intent: billing.")

    assert captured["data"]["Url"] == (
        "https://voice-demo.example.com/api/twilio/warm-transfer/call-1"
    )
    assert captured["data"]["Method"] == "POST"
    assert "Twiml" not in captured["data"]


@pytest.mark.asyncio
async def test_agent_transfer_returns_briefing_transcript(db_session):
    agent = ConversationAgent(db_session)
    call = await agent.start_call("transfer-agent-test")

    class FakeTransfer:
        def start_transfer(self, call_id, summary, human_number=None):
            return TransferResult(
                state="dialing_human",
                summary=summary,
                provider_call_sid="CA123",
                message="Dialing human agent via Twilio.",
            )

    agent.transfer = FakeTransfer()

    updated = await agent.start_transfer(call.id)

    assert updated.status == "transferring"
    assert updated.agent_state == "speaking"
    assert updated.transfer_state == "dialing_human"
    assert updated.active_tool is None
    assert any("brief a human teammate" in line.text for line in updated.transcripts)
    assert CallRepository(db_session).get(call.id).transfer_summary


@pytest.mark.asyncio
async def test_transfer_summary_includes_customer_context(db_session):
    agent = ConversationAgent(db_session)
    call = await agent.start_call("transfer-summary-test")
    call.collected_name = "Parth"
    call.collected_reason = "billing issue"
    call.collected_preferred_datetime = "30 June 2026 at 12PM"
    call.collected_contact_number = "7876726317"
    CallRepository(db_session).save(call)
    CallRepository(db_session).add_transcript(call.id, "caller", "I need help with a refund.")

    summary = agent._warm_transfer_summary(call)

    assert "Caller name: Parth." in summary
    assert "Reason: billing issue." in summary
    assert "Preferred time: 30 June 2026 at 12PM." in summary
    assert "Most recent caller message: I need help with a refund." in summary


def test_warm_transfer_webhook_speaks_saved_summary(db_session):
    call = CallRepository(db_session).create("twilio-webhook-test")
    call.transfer_summary = "Caller name: Aman. Reason: needs billing help."
    CallRepository(db_session).save(call)

    response = twilio_warm_transfer(
        call.id,
        make_request("https://voice-demo.ngrok-free.app"),
        db_session,
    )

    body = response.body.decode()
    assert "Caller name: Aman. Reason: needs billing help." in body
    assert "Press 1 if you can take this caller now" in body
    assert 'action="https://' in body
    assert "/api/twilio/transfer-decision/" in body
    assert "localhost" not in body


@pytest.mark.asyncio
async def test_twilio_accept_queues_summary_after_immediate_twiml(db_session):
    repo = CallRepository(db_session)
    call = repo.create("twilio-accept-test")
    call.status = "transferring"
    call.transfer_state = "dialing_human"
    call.transfer_summary = "Caller name: Aman. Reason: wants appointment details."
    repo.save(call)
    background_tasks = BackgroundTasks()

    response = await transfer_decision(call.id, background_tasks, db_session, digits="1")

    body = response.body.decode()
    refreshed = repo.get(call.id)
    assert TRANSFER_ACCEPTED_HUMAN_MESSAGE in body
    assert refreshed is not None
    assert refreshed.status == "transferred"
    assert refreshed.summary is None
    assert len(background_tasks.tasks) == 1


@pytest.mark.asyncio
async def test_twilio_decline_uses_exact_human_and_caller_sentences(db_session):
    repo = CallRepository(db_session)
    call = repo.create("twilio-decline-test")
    call.status = "transferring"
    call.transfer_state = "dialing_human"
    call.transfer_summary = "Caller name: Aman. Reason: wants appointment details."
    repo.save(call)

    response = await transfer_decision(call.id, BackgroundTasks(), db_session, digits="2")

    body = response.body.decode()
    refreshed = repo.get(call.id)
    assert TRANSFER_DECLINED_HUMAN_MESSAGE in body
    assert refreshed is not None
    assert refreshed.status == "connected"
    assert refreshed.transfer_state == "declined"
    assert refreshed.transcripts[-1].text == (
        "The team isn't available right now. "
        "I can keep helping here or capture a callback request."
    )
