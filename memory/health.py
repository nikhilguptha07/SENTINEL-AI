"""Health checking interfaces for the Hindsight memory subsystem."""

from __future__ import annotations

from datetime import datetime, timezone

from pydantic import BaseModel, Field

from memory.client import HindsightMemoryClient, sanitize_provider_error
from memory.schemas import MemoryOperationStatus


class MemoryHealthStatus(BaseModel):
    """Non-secret health and connectivity status for Hindsight memory."""

    healthy: bool
    configured: bool
    reachable: bool
    status: MemoryOperationStatus
    base_url: str
    api_version: str | None = None
    message: str
    warnings: list[str] = Field(default_factory=list)
    checked_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


def check_memory_health(
    client: HindsightMemoryClient | None = None,
    verify_connectivity: bool = True,
) -> MemoryHealthStatus:
    """Check Hindsight configuration and optionally verify live API connectivity."""
    memory_client = client or HindsightMemoryClient()
    if not memory_client.is_configured:
        return MemoryHealthStatus(
            healthy=False,
            configured=False,
            reachable=False,
            status=MemoryOperationStatus.UNAVAILABLE,
            base_url=memory_client.base_url,
            message="Hindsight memory is not configured (HINDSIGHT_API_KEY missing or placeholder).",
            warnings=["HINDSIGHT_API_KEY is not configured."],
        )

    if not verify_connectivity:
        return MemoryHealthStatus(
            healthy=True,
            configured=True,
            reachable=False,
            status=MemoryOperationStatus.SUCCESS,
            base_url=memory_client.base_url,
            message="Hindsight memory credentials are configured (live connectivity probe skipped).",
        )

    try:
        sdk = memory_client.get_sdk_client()
        version_resp = sdk.get_version()
        api_version = getattr(version_resp, "api_version", None)
        return MemoryHealthStatus(
            healthy=True,
            configured=True,
            reachable=True,
            status=MemoryOperationStatus.SUCCESS,
            base_url=memory_client.base_url,
            api_version=str(api_version) if api_version is not None else None,
            message="Hindsight memory is configured and reachable.",
        )
    except Exception as exc:
        err = sanitize_provider_error(exc, memory_client.api_key)
        return MemoryHealthStatus(
            healthy=False,
            configured=True,
            reachable=False,
            status=MemoryOperationStatus.UNAVAILABLE,
            base_url=memory_client.base_url,
            message="Hindsight memory is configured but connectivity check failed.",
            warnings=[f"Hindsight health check failed: {err}"],
        )


async def acheck_memory_health(
    client: HindsightMemoryClient | None = None,
    verify_connectivity: bool = True,
) -> MemoryHealthStatus:
    """Async health check for FastAPI routes and async services."""
    memory_client = client or HindsightMemoryClient()
    if not memory_client.is_configured:
        return MemoryHealthStatus(
            healthy=False,
            configured=False,
            reachable=False,
            status=MemoryOperationStatus.UNAVAILABLE,
            base_url=memory_client.base_url,
            message="Hindsight memory is not configured (HINDSIGHT_API_KEY missing or placeholder).",
            warnings=["HINDSIGHT_API_KEY is not configured."],
        )

    if not verify_connectivity:
        return MemoryHealthStatus(
            healthy=True,
            configured=True,
            reachable=False,
            status=MemoryOperationStatus.SUCCESS,
            base_url=memory_client.base_url,
            message="Hindsight memory credentials are configured (live connectivity probe skipped).",
        )

    try:
        sdk = memory_client.get_sdk_client()
        version_resp = await sdk.aget_version()
        api_version = getattr(version_resp, "api_version", None)
        return MemoryHealthStatus(
            healthy=True,
            configured=True,
            reachable=True,
            status=MemoryOperationStatus.SUCCESS,
            base_url=memory_client.base_url,
            api_version=str(api_version) if api_version is not None else None,
            message="Hindsight memory is configured and reachable.",
        )
    except Exception as exc:
        err = sanitize_provider_error(exc, memory_client.api_key)
        return MemoryHealthStatus(
            healthy=False,
            configured=True,
            reachable=False,
            status=MemoryOperationStatus.UNAVAILABLE,
            base_url=memory_client.base_url,
            message="Hindsight memory is configured but connectivity check failed.",
            warnings=[f"Hindsight health check failed: {err}"],
        )
