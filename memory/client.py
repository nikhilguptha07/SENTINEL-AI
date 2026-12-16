"""Hindsight Cloud client configuration, initialization, and organization-scoped bank helper."""

from __future__ import annotations

import os
import re
from typing import Any

from memory.redaction import redact_sensitive_text

DEFAULT_HINDSIGHT_BASE_URL = "https://api.hindsight.vectorize.io"
_BANK_SEGMENT_RE = re.compile(r"[^a-zA-Z0-9_-]+")
_PLACEHOLDER_MARKERS = ("your_hindsight_api_key", "changeme", "placeholder")


def build_org_bank_id(organization_id: str) -> str:
    """Return a deterministic, sanitized Hindsight bank_id scoped to one organization."""
    cleaned = _BANK_SEGMENT_RE.sub("-", organization_id.strip()).strip("-")
    if not cleaned:
        raise ValueError("organization_id must contain at least one alphanumeric character")
    return f"sentinel-org-{cleaned}"


def build_test_bank_id(suite_name: str = "live-test") -> str:
    """Return a dedicated non-production Hindsight bank_id for isolated integration testing."""
    cleaned = _BANK_SEGMENT_RE.sub("-", suite_name.strip()).strip("-")
    if not cleaned:
        cleaned = "live-test"
    return f"sentinel-test-{cleaned}"


def sanitize_provider_error(exc: Exception, api_key: str = "") -> str:
    """Format a provider exception message safely without leaking credentials."""
    raw = str(exc) or exc.__class__.__name__
    if api_key:
        raw = raw.replace(api_key, "[REDACTED_HINDSIGHT_KEY]")
    return redact_sensitive_text(raw)


class HindsightMemoryClient:
    """Thin wrapper around the official ``hindsight-client`` SDK.

    Uses lazy SDK imports so offline tests and environments without live
    Hindsight credentials can import ``memory`` cleanly.
    """

    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        timeout: float = 30.0,
        max_attempts: int = 3,
    ) -> None:
        resolved_key = api_key if api_key is not None else os.getenv("HINDSIGHT_API_KEY", "")
        resolved_url = (
            base_url
            if base_url is not None
            else os.getenv("HINDSIGHT_BASE_URL", DEFAULT_HINDSIGHT_BASE_URL)
        )
        self.api_key = resolved_key.strip()
        self.base_url = resolved_url.strip().rstrip("/")
        self.timeout = timeout
        self.max_attempts = max(1, max_attempts)
        self._client: Any | None = None

    @property
    def is_configured(self) -> bool:
        """Return True when a non-placeholder Hindsight API key and base URL are present."""
        if not self.api_key or not self.base_url:
            return False
        lowered = self.api_key.lower()
        return not any(marker in lowered for marker in _PLACEHOLDER_MARKERS)

    def get_sdk_client(self) -> Any:
        """Instantiate and cache the official ``Hindsight`` client on demand."""
        if self._client is not None:
            return self._client
        if not self.is_configured:
            raise RuntimeError(
                "Hindsight Cloud credentials are not configured (set HINDSIGHT_API_KEY)."
            )
        from hindsight_client import Hindsight

        self._client = Hindsight(
            base_url=self.base_url,
            api_key=self.api_key,
            timeout=self.timeout,
            user_agent="sentinel-ai-memory/0.1.0",
            max_attempts=self.max_attempts,
        )
        return self._client

    def close(self) -> None:
        """Close the cached Hindsight SDK client if initialized."""
        if self._client is not None and hasattr(self._client, "close"):
            self._client.close()
            self._client = None

    async def aclose(self) -> None:
        """Asynchronously close the cached Hindsight SDK client if initialized."""
        if self._client is not None and hasattr(self._client, "aclose"):
            await self._client.aclose()
            self._client = None

    def __enter__(self) -> HindsightMemoryClient:
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        self.close()


def initialize_memory_client(
    api_key: str | None = None,
    base_url: str | None = None,
    timeout: float = 30.0,
    max_attempts: int = 3,
) -> HindsightMemoryClient:
    """Factory helper for initializing ``HindsightMemoryClient`` from args or environment."""
    return HindsightMemoryClient(
        api_key=api_key,
        base_url=base_url,
        timeout=timeout,
        max_attempts=max_attempts,
    )
