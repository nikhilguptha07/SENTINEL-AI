"""Application settings loaded safely from environment variables."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

_BACKEND_ENV_FILE = Path(__file__).resolve().parents[2] / ".env"


class Settings(BaseSettings):
    """Runtime settings for SENTINEL AI FastAPI backend."""

    app_name: str = "sentinel-ai-backend"
    app_version: str = "0.1.0"
    app_env: str = Field(default="development", alias="APP_ENV")
    cors_origins: str = Field(
        default="http://localhost:5173,http://127.0.0.1:5173",
        alias="CORS_ORIGINS",
    )

    groq_api_key: str = Field(default="", alias="GROQ_API_KEY")
    groq_model: str = Field(default="openai/gpt-oss-120b", alias="GROQ_MODEL")

    hindsight_api_key: str = Field(default="", alias="HINDSIGHT_API_KEY")
    hindsight_base_url: str = Field(
        default="https://api.hindsight.vectorize.io",
        alias="HINDSIGHT_BASE_URL",
    )
    hindsight_bank_id: str = Field(default="sentinel-default-org", alias="HINDSIGHT_BANK_ID")

    supabase_url: str = Field(default="", alias="SUPABASE_URL")
    supabase_anon_key: str = Field(default="", alias="SUPABASE_ANON_KEY")
    supabase_service_role_key: str = Field(default="", alias="SUPABASE_SERVICE_ROLE_KEY")

    model_config = SettingsConfigDict(
        env_file=str(_BACKEND_ENV_FILE),
        env_file_encoding="utf-8",
        extra="ignore",
        populate_by_name=True,
    )

    @property
    def cors_origin_list(self) -> list[str]:
        """Parse comma-separated CORS origins cleanly."""
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def groq_configured(self) -> bool:
        """Return True when a non-placeholder Groq API key is present."""
        return bool(self.groq_api_key and "your_groq_api_key" not in self.groq_api_key)

    @property
    def hindsight_configured(self) -> bool:
        """Return True when a non-placeholder Hindsight API key is present."""
        return bool(self.hindsight_api_key and "your_hindsight_api_key" not in self.hindsight_api_key)

    @property
    def supabase_configured(self) -> bool:
        """Return True when Supabase URL and anon/service keys are populated."""
        return bool(
            self.supabase_url
            and "your-project-ref" not in self.supabase_url
            and (self.supabase_service_role_key or self.supabase_anon_key)
        )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
