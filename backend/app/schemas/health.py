"""Health check schema."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class HealthChecks(BaseModel):
    """Non-secret configuration and module import status flags."""

    memory_module_importable: bool
    groq_configured: bool
    hindsight_configured: bool
    supabase_configured: bool


class HealthResponse(BaseModel):
    """Response payload for ``GET /health``."""

    status: str
    service: str
    version: str
    environment: str
    timestamp: datetime
    checks: HealthChecks
