from app.config.settings import get_settings


class LLMService:
    def __init__(self) -> None:
        self.settings = get_settings()

    async def assistant_reply(self, prompt: str) -> str:
        provider = self.settings.llm_provider.lower()
        if provider == "local" or not self.settings.openai_api_key:
            return prompt
        return prompt

    async def summarize(self, transcript: list[tuple[str, str]], metadata: dict) -> str:
        lines = " ".join(f"{speaker}: {text}" for speaker, text in transcript[-12:])
        if not lines:
            return "No substantive conversation was captured."
        booking = metadata.get("appointment_id")
        transfer = " Transfer occurred." if metadata.get("transfer_occurred") else ""
        return (
            f"Caller discussed {metadata.get('intent', 'general support')}. "
            f"{lines}{transfer} Appointment: {booking or 'none'}."
        )
