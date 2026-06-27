from dataclasses import dataclass

from twilio.rest import Client

from app.config.settings import get_settings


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
            return TransferResult(
                state="awaiting_acceptance",
                summary=summary,
                message="No human number configured; using dashboard accept or decline controls.",
            )
        if not self.configured():
            return TransferResult(
                state="awaiting_acceptance",
                summary=summary,
                message="Twilio credentials are not configured; using simulated warm transfer.",
            )

        client = Client(self.settings.twilio_account_sid, self.settings.twilio_auth_token)
        callback = f"{self.settings.public_base_url}/api/twilio/voice/{call_id}"
        call = client.calls.create(to=target, from_=self.settings.twilio_from_number, url=callback)
        return TransferResult(
            state="dialing_human",
            summary=summary,
            provider_call_sid=call.sid,
            message="Dialing human agent via Twilio.",
        )
