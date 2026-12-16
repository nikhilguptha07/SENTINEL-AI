"""Authentication and organization access control helpers."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol
from uuid import UUID

import httpx
from fastapi import Depends, Header

from backend.app.core.config import Settings, get_settings
from backend.app.core.errors import AppError


@dataclass(frozen=True, slots=True)
class AuthenticatedUser:
    """Verified caller identity extracted from a Supabase Auth JWT."""

    user_id: UUID
    email: str | None = None
    access_token: str = ""


class AuthVerifier(Protocol):
    """Protocol for verifying Supabase Bearer JWTs."""

    def verify_token(self, token: str) -> AuthenticatedUser:
        """Validate ``token`` and return the authenticated user or raise ``AppError(401)``."""


class SupabaseAuthVerifier:
    """Verify Supabase Auth JWTs via Supabase's ``/auth/v1/user`` endpoint."""

    def __init__(self, settings: Settings, timeout: float = 10.0) -> None:
        self._settings = settings
        self._timeout = timeout

    def verify_token(self, token: str) -> AuthenticatedUser:
        if not self._settings.supabase_url or "your-project-ref" in self._settings.supabase_url:
            raise AppError(
                status_code=503,
                code="AUTH_NOT_CONFIGURED",
                message="Authentication provider is not configured.",
            )
        api_key = self._settings.supabase_anon_key or self._settings.supabase_service_role_key
        if not api_key:
            raise AppError(
                status_code=503,
                code="AUTH_NOT_CONFIGURED",
                message="Authentication provider key is not configured.",
            )

        url = f"{self._settings.supabase_url.rstrip('/')}/auth/v1/user"
        headers = {
            "Authorization": f"Bearer {token}",
            "apikey": api_key,
        }
        try:
            with httpx.Client(timeout=self._timeout) as client:
                response = client.get(url, headers=headers)
        except httpx.HTTPError as exc:
            raise AppError(
                status_code=503,
                code="AUTH_UNAVAILABLE",
                message="Unable to reach authentication provider.",
            ) from exc

        if response.status_code in (401, 403):
            raise AppError(
                status_code=401,
                code="INVALID_TOKEN",
                message="Invalid or expired authentication token.",
            )
        if response.status_code >= 400:
            raise AppError(
                status_code=503,
                code="AUTH_UNAVAILABLE",
                message="Authentication provider returned an unexpected error.",
            )

        data = response.json()
        raw_id = data.get("id")
        try:
            user_id = UUID(str(raw_id))
        except (ValueError, TypeError) as exc:
            raise AppError(
                status_code=401,
                code="INVALID_TOKEN",
                message="Authentication token did not contain a valid user identifier.",
            ) from exc

        return AuthenticatedUser(
            user_id=user_id,
            email=data.get("email"),
            access_token=token,
        )


def get_auth_verifier(settings: Settings = Depends(get_settings)) -> AuthVerifier:
    """Provide the default Supabase JWT verifier."""
    return SupabaseAuthVerifier(settings=settings)


def extract_bearer_token(authorization: str | None) -> str:
    """Extract and validate the Bearer token from the Authorization header."""
    if not authorization:
        raise AppError(
            status_code=401,
            code="UNAUTHORIZED",
            message="Missing Authorization Bearer token.",
        )
    parts = authorization.strip().split(" ", 1)
    if len(parts) != 2 or parts[0].lower() != "bearer" or not parts[1].strip():
        raise AppError(
            status_code=401,
            code="INVALID_TOKEN",
            message="Authorization header must use Bearer token format.",
        )
    return parts[1].strip()


def get_current_user(
    authorization: str | None = Header(default=None, alias="Authorization"),
    verifier: AuthVerifier = Depends(get_auth_verifier),
) -> AuthenticatedUser:
    """FastAPI dependency enforcing valid Supabase Auth JWT on ``/api/v1/*`` routes."""
    token = extract_bearer_token(authorization)
    return verifier.verify_token(token)
