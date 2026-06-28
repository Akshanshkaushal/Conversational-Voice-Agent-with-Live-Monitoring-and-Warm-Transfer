from dataclasses import dataclass
from urllib.parse import urlparse
from xml.sax.saxutils import escape

import httpx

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

        public_base_url = self._public_base_url()
        if not public_base_url:
            raise ProviderConfigurationError(
                "Twilio keypad transfer requires PUBLIC_BASE_URL to be a public HTTPS URL. "
                "Run `ngrok http 8000` and set PUBLIC_BASE_URL to the ngrok HTTPS URL, "
                "or keep ngrok running so the app can detect it automatically."
            )
        request_data = {
            "To": target,
            "From": self.settings.twilio_from_number,
            "Url": self._warm_transfer_url(call_id, public_base_url),
            "Method": "POST",
        }
        url = (
            "https://api.twilio.com/2010-04-01/Accounts/"
            f"{self.settings.twilio_account_sid}/Calls.json"
        )
        try:
            response = httpx.post(
                url,
                data=request_data,
                auth=(self.settings.twilio_account_sid, self.settings.twilio_auth_token),
                timeout=30,
            )
            response.raise_for_status()
        except httpx.HTTPStatusError as exc:
            raise ProviderConfigurationError(
                f"Twilio call creation failed: {self._twilio_error_message(exc.response)}"
            ) from exc
        except httpx.HTTPError as exc:
            raise ProviderConfigurationError(f"Twilio request failed: {exc}") from exc
        payload = response.json()
        return TransferResult(
            state="dialing_human",
            summary=summary,
            provider_call_sid=payload.get("sid"),
            message="Dialing human agent via Twilio.",
        )

    @staticmethod
    def _twilio_error_message(response: httpx.Response) -> str:
        try:
            payload = response.json()
        except ValueError:
            return response.text or f"HTTP {response.status_code}"
        message = payload.get("message") or payload.get("detail") or response.text
        code = payload.get("code")
        return f"{message} (code {code})" if code else str(message)

    def _build_warm_transfer_twiml(
        self, summary: str, call_id: str, public_base_url: str | None = None
    ) -> str:
        decision_url = self._transfer_decision_url(call_id, public_base_url)
        briefing = escape(
            "Hello, this is Asha with a warm transfer. "
            "Here is the caller summary. "
            f"{summary} "
            "Press 1 if you can take this caller now. Press 2 if you are unavailable."
        )
        repeat = escape("No response was received. Please review the dashboard for this call.")
        return (
            '<?xml version="1.0" encoding="UTF-8"?>'
            "<Response>"
            '<Gather input="dtmf" numDigits="1" timeout="10" '
            f'action="{escape(decision_url)}" method="POST">'
            f'<Say voice="alice">{briefing}</Say>'
            "</Gather>"
            f'<Say voice="alice">{repeat}</Say>'
            "</Response>"
        )

    def _warm_transfer_url(self, call_id: str, public_base_url: str | None = None) -> str:
        base = public_base_url or self._public_base_url() or self.settings.public_base_url
        base_url = base.rstrip("/")
        return f"{base_url}/api/twilio/warm-transfer/{call_id}"

    def _transfer_decision_url(self, call_id: str, public_base_url: str | None = None) -> str:
        base = public_base_url or self._public_base_url() or self.settings.public_base_url
        base_url = base.rstrip("/")
        return f"{base_url}/api/twilio/transfer-decision/{call_id}"

    def _public_base_url(self) -> str | None:
        configured = self.settings.public_base_url.rstrip("/")
        if self._is_public_url(configured):
            return configured
        return self._detect_ngrok_public_url()

    @staticmethod
    def _is_public_url(url: str) -> bool:
        parsed = urlparse(url)
        host = (parsed.hostname or "").lower()
        return parsed.scheme in {"http", "https"} and host not in {
            "",
            "localhost",
            "127.0.0.1",
            "0.0.0.0",
            "::1",
        }

    @staticmethod
    def _detect_ngrok_public_url() -> str | None:
        try:
            response = httpx.get("http://127.0.0.1:4040/api/tunnels", timeout=2)
            response.raise_for_status()
            tunnels = response.json().get("tunnels", [])
        except (httpx.HTTPError, ValueError, TypeError):
            return None

        https_urls = [
            tunnel.get("public_url", "").rstrip("/")
            for tunnel in tunnels
            if str(tunnel.get("public_url", "")).startswith("https://")
        ]
        return https_urls[0] if https_urls else None
