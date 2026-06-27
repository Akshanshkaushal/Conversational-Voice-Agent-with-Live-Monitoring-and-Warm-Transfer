import httpx
from fastapi import UploadFile

from app.config.settings import get_settings
from app.services.provider_config import ProviderConfigurationError


class SpeechService:
    def __init__(self) -> None:
        self.settings = get_settings()

    def _require_deepgram(self) -> str:
        if not self.settings.deepgram_api_key:
            raise ProviderConfigurationError("Deepgram is not configured. Set DEEPGRAM_API_KEY.")
        return self.settings.deepgram_api_key

    async def transcribe(self, file: UploadFile) -> str:
        api_key = self._require_deepgram()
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
            response.raise_for_status()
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
        api_key = self._require_deepgram()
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
            response.raise_for_status()
        return response.content, "audio/mpeg"
