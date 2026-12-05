"""Settings loaded from environment variables / backend/.env.

Keys live only here on the server (NFR-04); nothing in this module is ever
sent to the client.
"""

from functools import lru_cache

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    anthropic_api_key: SecretStr | None = Field(default=None, alias="ANTHROPIC_API_KEY")
    model: str = Field(default="claude-opus-5-5", alias="VENU_MODEL")
    confidence_threshold: float = Field(default=0.70, ge=0.0, le=1.0, alias="VENU_CONFIDENCE_THRESHOLD")
    retention_hours: int = Field(default=24, gt=0, alias="VENU_RETENTION_HOURS")
    # Wikimedia requires automated requests to name the app and a contact; the public repo is the contact.
    image_user_agent: str = Field(
        default="Venu/0.1 (+https://github.com/luisaM735/venu)", alias="VENU_IMAGE_USER_AGENT"
    )
    image_timeout_seconds: float = Field(default=2.0, gt=0, alias="VENU_IMAGE_TIMEOUT_SECONDS")
    # Seconds from request start by which the optional parts (translation when the name already
    # matched, photo, AI description) must be ready; past it, each uses its fallback (NFR-08: 5 s).
    response_budget_seconds: float = Field(default=4.5, gt=0, alias="VENU_RESPONSE_BUDGET_SECONDS")
    allowed_origin: str = Field(default="http://localhost:5173", alias="VENU_ALLOWED_ORIGIN")


@lru_cache
def get_settings() -> Settings:
    return Settings()
