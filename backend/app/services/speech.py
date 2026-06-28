import httpx
from fastapi import UploadFile

from app.config.settings import get_settings
from app.services.provider_config import ProviderConfigurationError


class SpeechService:
    def __init__(self) -> None:
        self.settings = get_settings()

    def _require_deepgram(self, purpose: str) -> str:
        if purpose == "stt":
            api_key = self.settings.deepgram_stt_api_key or self.settings.deepgram_api_key
            env_name = "DEEPGRAM_STT_API_KEY"
        else:
            api_key = self.settings.deepgram_tts_api_key or self.settings.deepgram_api_key
            env_name = "DEEPGRAM_TTS_API_KEY"
        if not api_key:
            raise ProviderConfigurationError(
                f"Deepgram {purpose.upper()} is not configured. Set {env_name}."
            )
        return api_key

    @staticmethod
    def _provider_error(exc: httpx.HTTPStatusError, purpose: str) -> ProviderConfigurationError:
        status = exc.response.status_code
        if status in {401, 403}:
            return ProviderConfigurationError(
                f"Deepgram {purpose.upper()} request was rejected ({status}). "
                f"Check the DEEPGRAM_{purpose.upper()}_API_KEY permissions."
            )
        return ProviderConfigurationError(
            f"Deepgram {purpose.upper()} request failed ({status}). "
            "Try again or check provider status."
        )

    async def transcribe(self, file: UploadFile) -> str:
        api_key = self._require_deepgram("stt")
        audio = await file.read()
        if not audio:
            raise ValueError("No audio was recorded.")
        content_type = file.content_type or "audio/webm"
        params = {
            "model": self.settings.stt_model,
            "smart_format": "true",
        }
        headers = {
            "Authorization": f"Token {api_key}",
            "Content-Type": content_type,
        }
        async with httpx.AsyncClient(timeout=45) as client:
            response = await client.post(
                "https://api.deepgram.com/v1/listen",
                params=params,
                content=audio,
                headers=headers,
            )
            try:
                response.raise_for_status()
            except httpx.HTTPStatusError as exc:
                raise self._provider_error(exc, "stt") from exc
            data = response.json()
        transcript = (
            data.get("results", {})
            .get("channels", [{}])[0]
            .get("alternatives", [{}])[0]
            .get("transcript", "")
            .strip()
        )
        if not transcript:
            raise ValueError("Deepgram did not detect speech in the recording.")
        return transcript

    async def synthesize(self, text: str) -> tuple[bytes, str]:
        api_key = self._require_deepgram("tts")
        if not text.strip():
            raise ValueError("Text is required for speech synthesis.")
        headers = {
            "Authorization": f"Token {api_key}",
            "Accept": "audio/mpeg",
            "Content-Type": "application/json",
        }
        async with httpx.AsyncClient(timeout=45) as client:
            response = await client.post(
                "https://api.deepgram.com/v1/speak",
                params={"model": self.settings.tts_model},
                json={"text": text},
                headers=headers,
            )
            try:
                response.raise_for_status()
            except httpx.HTTPStatusError as exc:
                raise self._provider_error(exc, "tts") from exc
        return response.content, "audio/mpeg"
