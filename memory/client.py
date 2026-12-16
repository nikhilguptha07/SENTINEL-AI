"""Hindsight Cloud client configuration and organization-scoped bank helper."""

from __future__ import annotations

import os
import re
from typing import Any

DEFAULT_HINDSIGHT_BASE_URL = "https://api.hindsight.vectorize.io"
_BANK_SEGMENT_RE = re.compile(r"[^a-zA-Z0-9_-]+")


def build_org_bank_id(organization_id: str) -> str:
    """Return a deterministic, sanitized Hindsight bank_id scoped to one organization."""
    cleaned = _BANK_SEGMENT_RE.sub("-", organization_id.strip()).strip("-")
    if not cleaned:
        raise ValueError("organization_id must contain at least one alphanumeric character")
    return f"sentinel-org-{cleaned}"


class HindsightMemoryClient:
    """Thin wrapper around the official ``hindsight-client`` SDK.

    Uses lazy SDK imports so offline scaffold tests and environments without live
    Hindsight credentials can import ``memory`` cleanly.
    """

    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        timeout: float = 30.0,
    ) -> None:
        self.api_key = api_key if api_key is not None else os.getenv("HINDSIGHT_API_KEY", "")
        self.base_url = (
            base_url
            if base_url is not None
            else os.getenv("HINDSIGHT_BASE_URL", DEFAULT_HINDSIGHT_BASE_URL)
        )
        self.timeout = timeout
        self._client: Any | None = None

    @property
    def is_configured(self) -> bool:
        """Return True when a non-empty Hindsight API key and base URL are present."""
        return bool(self.api_key and self.base_url)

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
        )
        return self._client
