from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=(".env", "../.env"), extra="ignore")

    app_name: str = "Conversational Voice Agent"
    environment: str = "development"
    database_url: str = "sqlite:///./voice_agent.db"
    redis_url: str = "redis://localhost:6379/0"
    backend_cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"

    livekit_url: str = ""
    livekit_api_key: str = ""
    livekit_api_secret: str = ""

    llm_provider: str = "openai"
    llm_model: str = "gpt-5.4-mini"
    openai_api_key: str = ""
    openai_model: str = "gpt-5.4-mini"
    groq_api_key: str = ""
    openrouter_api_key: str = ""
    deepgram_api_key: str = ""
    deepgram_stt_api_key: str = ""
    deepgram_tts_api_key: str = ""
    stt_provider: str = "deepgram"
    stt_model: str = "nova-3"
    tts_provider: str = "deepgram"
    tts_model: str = "aura-2-thalia-en"

    twilio_account_sid: str = ""
    twilio_auth_token: str = ""
    twilio_from_number: str = ""
    human_agent_number: str = ""
    public_base_url: str = "http://localhost:8000"

    default_timezone: str = "Asia/Kolkata"
    human_agent_name: str = Field(default="Care Team")

    @property
    def cors_origins(self) -> list[str]:
        return [origin.strip() for origin in self.backend_cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
