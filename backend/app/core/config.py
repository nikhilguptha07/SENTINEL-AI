"""Application settings loaded safely from environment variables."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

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
    groq_fallback_model: str = Field(default="qwen/qwen3-32b", alias="GROQ_FALLBACK_MODEL")
    groq_timeout_seconds: float = Field(default=30.0, alias="GROQ_TIMEOUT_SECONDS", ge=1.0, le=120.0)
    groq_max_retries: int = Field(default=2, alias="GROQ_MAX_RETRIES", ge=0, le=5)

    hindsight_api_key: str = Field(default="", alias="HINDSIGHT_API_KEY")
    hindsight_base_url: str = Field(
        default="https://api.hindsight.vectorize.io",
        alias="HINDSIGHT_BASE_URL",
    )
    hindsight_bank_id: str = Field(default="sentinel-default-org", alias="HINDSIGHT_BANK_ID")
    memory_adapter_mode: Literal["hindsight", "mock"] = Field(
        default="hindsight",
        alias="MEMORY_ADAPTER_MODE",
    )

    supabase_url: str = Field(default="", alias="SUPABASE_URL")
    supabase_anon_key: str = Field(default="", alias="SUPABASE_ANON_KEY")
    supabase_service_role_key: str = Field(default="", alias="SUPABASE_SERVICE_ROLE_KEY")
    storage_backend_mode: Literal["auto", "supabase", "memory"] = Field(
        default="auto",
        alias="STORAGE_BACKEND_MODE",
    )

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
    def supabase_auth_configured(self) -> bool:
        """Return True when Supabase URL and public anon/publishable key are configured."""
        has_url = bool(self.supabase_url and "your-project-ref" not in self.supabase_url)
        has_anon = bool(
            self.supabase_anon_key and "your_supabase_anon_key" not in self.supabase_anon_key
        )
        return has_url and has_anon

    @property
    def supabase_configured(self) -> bool:
        """Return True when Supabase URL and service-role key are configured for backend DB access."""
        has_url = bool(self.supabase_url and "your-project-ref" not in self.supabase_url)
        has_service = bool(
            self.supabase_service_role_key
            and "your_supabase_service_role_key" not in self.supabase_service_role_key
        )
        return has_url and has_service


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
