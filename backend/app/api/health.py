"""Health endpoint for readiness and scaffold verification."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter

from backend.app.core.config import get_settings
from backend.app.schemas.health import HealthChecks, HealthResponse

router = APIRouter(tags=["health"])


def _can_import_memory() -> bool:
    """Verify the shared Hindsight memory package is importable."""
    try:
        import memory  # noqa: F401
    except ImportError:
        return False
    return True


@router.get("/health", response_model=HealthResponse)
def health_check() -> HealthResponse:
    """Return application liveness and safe non-secret configuration readiness."""
    settings = get_settings()
    return HealthResponse(
        status="ok",
        service=settings.app_name,
        version=settings.app_version,
        environment=settings.app_env,
        timestamp=datetime.now(timezone.utc),
        checks=HealthChecks(
            memory_module_importable=_can_import_memory(),
            groq_configured=settings.groq_configured,
            hindsight_configured=settings.hindsight_configured,
            supabase_configured=settings.supabase_configured,
        ),
    )
