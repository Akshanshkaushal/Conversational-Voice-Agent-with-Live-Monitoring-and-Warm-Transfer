from livekit import api

from app.config.settings import get_settings
from app.services.provider_config import ProviderConfigurationError


class LiveKitService:
    def __init__(self) -> None:
        self.settings = get_settings()

    def create_token(
        self, *, identity: str, room_name: str, name: str | None = None
    ) -> tuple[str, str]:
        livekit_ready = all(
            [
                self.settings.livekit_url,
                self.settings.livekit_api_key,
                self.settings.livekit_api_secret,
            ]
        )
        if not livekit_ready:
            raise ProviderConfigurationError(
                "LiveKit is not configured. Set LIVEKIT_URL, LIVEKIT_API_KEY, "
                "and LIVEKIT_API_SECRET."
            )
        grant = api.VideoGrants(
            room_join=True, room=room_name, can_publish=True, can_subscribe=True
        )
        access_token = (
            api.AccessToken(self.settings.livekit_api_key, self.settings.livekit_api_secret)
            .with_identity(identity)
            .with_name(name or identity)
            .with_grants(grant)
        )
        return access_token.to_jwt(), self.settings.livekit_url
