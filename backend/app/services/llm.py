from app.config.settings import get_settings
from app.services.provider_config import ProviderConfigurationError

OPENAI_CHAT_COMPLETIONS_URL = "https://api.openai.com/v1/chat/completions"
GROQ_CHAT_COMPLETIONS_URL = "https://api.groq.com/openai/v1/chat/completions"
OPENROUTER_CHAT_COMPLETIONS_URL = "https://openrouter.ai/api/v1/chat/completions"


class LLMService:
    def __init__(self) -> None:
        self.settings = get_settings()

    async def assistant_reply(self, prompt: str) -> str:
        return await self._complete(
            [
                {
                    "role": "system",
                    "content": "You are Asha, a concise and helpful voice appointment agent.",
                },
                {"role": "user", "content": prompt},
            ],
            temperature=0.4,
        )

    async def summarize(self, transcript: list[tuple[str, str]], metadata: dict) -> str:
        lines = " ".join(f"{speaker}: {text}" for speaker, text in transcript[-12:])
        if not lines:
            raise ProviderConfigurationError("Cannot summarize an empty call transcript.")
        booking = metadata.get("booking_code") or metadata.get("appointment_id")
        transfer = " Transfer occurred." if metadata.get("transfer_occurred") else ""
        return await self._complete(
            [
                {
                    "role": "system",
                    "content": (
                        "Generate a concise post-call summary for a voice-agent call. Include "
                        "customer need, outcome, booking ID if present, transfer outcome, "
                        "sentiment, and follow-up actions. Do not invent external actions. "
                        "Only say a confirmation, message, email, SMS, callback, or transfer "
                        "happened if it is explicitly present in the transcript or metadata."
                    ),
                },
                {
                    "role": "user",
                    "content": (
                        f"Primary intent: {metadata.get('intent', 'unknown')}\n"
                        f"Appointment ID: {booking or 'none'}\n"
                        f"Transfer: {transfer or 'none'}\n"
                        f"Transcript: {lines}"
                    ),
                },
            ],
            temperature=0.2,
        )

    async def _complete(self, messages: list[dict[str, str]], temperature: float) -> str:
        import httpx

        provider = self.settings.llm_provider.lower()
        url, api_key, model, extra_headers = self._provider_config(provider)
        payload = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
        }
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            **extra_headers,
        }
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.post(url, json=payload, headers=headers)
            response.raise_for_status()
            data = response.json()
        return data["choices"][0]["message"]["content"].strip()

    def _provider_config(self, provider: str) -> tuple[str, str, str, dict[str, str]]:
        if provider == "openai":
            if not self.settings.openai_api_key:
                raise ProviderConfigurationError("OpenAI is not configured. Set OPENAI_API_KEY.")
            return (
                OPENAI_CHAT_COMPLETIONS_URL,
                self.settings.openai_api_key,
                self.settings.llm_model or self.settings.openai_model,
                {},
            )
        if provider == "groq":
            if not self.settings.groq_api_key:
                raise ProviderConfigurationError("Groq is not configured. Set GROQ_API_KEY.")
            return (
                GROQ_CHAT_COMPLETIONS_URL,
                self.settings.groq_api_key,
                self.settings.llm_model,
                {},
            )
        if provider == "openrouter":
            if not self.settings.openrouter_api_key:
                raise ProviderConfigurationError(
                    "OpenRouter is not configured. Set OPENROUTER_API_KEY."
                )
            return (
                OPENROUTER_CHAT_COMPLETIONS_URL,
                self.settings.openrouter_api_key,
                self.settings.llm_model,
                {
                    "HTTP-Referer": self.settings.public_base_url,
                    "X-Title": self.settings.app_name,
                },
            )
        raise ProviderConfigurationError(
            "LLM_PROVIDER must be one of: openai, groq, or openrouter."
        )
