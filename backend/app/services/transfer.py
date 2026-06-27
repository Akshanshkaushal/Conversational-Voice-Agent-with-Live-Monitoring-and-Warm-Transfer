from dataclasses import dataclass

from twilio.base.exceptions import TwilioRestException
from twilio.rest import Client
from twilio.twiml.voice_response import VoiceResponse

from app.config.settings import get_settings
from app.services.provider_config import ProviderConfigurationError


@dataclass
class TransferResult:
    state: str
    summary: str
    provider_call_sid: str | None = None
    message: str = ""


class TwilioTransferService:
    def __init__(self) -> None:
        self.settings = get_settings()

    def configured(self) -> bool:
        return all(
            [
                self.settings.twilio_account_sid,
                self.settings.twilio_auth_token,
                self.settings.twilio_from_number,
            ]
        )

    def start_transfer(
        self, call_id: str, summary: str, human_number: str | None = None
    ) -> TransferResult:
        target = human_number or self.settings.human_agent_number
        if not target:
            raise ProviderConfigurationError(
                "Twilio transfer target is not configured. Set HUMAN_AGENT_NUMBER."
            )
        if not self.configured():
            raise ProviderConfigurationError(
                "Twilio is not configured. Set TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, "
                "and TWILIO_FROM_NUMBER."
        )

        client = Client(self.settings.twilio_account_sid, self.settings.twilio_auth_token)
        response = VoiceResponse()
        response.say(
            f"Warm transfer from Agent A. {summary} "
            "Please review the dashboard and accept or decline the transfer there.",
            voice="alice",
        )
        response.pause(length=2)
        response.say("This call confirms the human agent line is reachable.", voice="alice")
        try:
            call = client.calls.create(
                to=target,
                from_=self.settings.twilio_from_number,
                twiml=str(response),
            )
        except TwilioRestException as exc:
            raise ProviderConfigurationError(f"Twilio call creation failed: {exc.msg}") from exc
        return TransferResult(
            state="dialing_human",
            summary=summary,
            provider_call_sid=call.sid,
            message="Dialing human agent via Twilio.",
        )
