"""Hindsight reflect operations for synthesizing cross-incident operational insights."""

from __future__ import annotations

import logging
from typing import Any

from memory.client import (
    HindsightMemoryClient,
    build_org_bank_id,
    ensure_sync_event_loop,
    sanitize_provider_error,
)
from memory.redaction import redact_sensitive_text, sanitize_untrusted_text
from memory.schemas import MemoryOperationStatus, ReflectQuery, ReflectResult

logger = logging.getLogger("sentinel.memory")

_DEFAULT_REFLECT_CONTEXT = (
    "You are analyzing historical production incidents for an SRE team. "
    "Summarize recurring root causes, verified successful fixes, and failed remediation "
    "attempts to avoid. Clearly distinguish confirmed verified facts from unverified hypotheses."
)


def _build_reflect_kwargs(
    query: ReflectQuery,
    bank_id: str,
    *,
    budget: str = "low",
    context: str | None = None,
    tags: list[str] | None = None,
) -> dict[str, Any]:
    """Construct redacted SDK arguments for Hindsight ``reflect`` / ``areflect``."""
    cleaned_query = redact_sensitive_text(query.query).strip()
    cleaned_service = redact_sensitive_text(query.service_name).strip() if query.service_name else ""
    if cleaned_service and cleaned_service.lower() not in cleaned_query.lower():
        effective_query = f"For service '{cleaned_service}': {cleaned_query}"
    else:
        effective_query = cleaned_query

    effective_context = (
        redact_sensitive_text(context).strip() if context else _DEFAULT_REFLECT_CONTEXT
    )

    kwargs: dict[str, Any] = {
        "bank_id": bank_id,
        "query": effective_query,
        "budget": budget,
        "context": effective_context,
    }
    cleaned_tags = [
        cleaned_tag
        for t in (tags or [])
        if (cleaned_tag := redact_sensitive_text(t).strip())
    ]
    if cleaned_tags:
        kwargs["tags"] = cleaned_tags
        kwargs["tags_match"] = "any_strict"
    return kwargs


def _map_reflect_response(response: Any, bank_id: str) -> ReflectResult:
    """Sanitize and map an SDK ``ReflectResponse`` into ``ReflectResult``."""
    raw_text = getattr(response, "text", None)
    insight = sanitize_untrusted_text(str(raw_text)) if raw_text is not None else ""
    if not insight:
        return ReflectResult(
            status=MemoryOperationStatus.SUCCESS,
            bank_id=bank_id,
            insight_text=None,
            warnings=["Hindsight reflect returned no historical insight for this query."],
        )
    return ReflectResult(
        status=MemoryOperationStatus.SUCCESS,
        bank_id=bank_id,
        insight_text=insight,
    )


def reflect_incident_patterns(
    query: ReflectQuery,
    client: HindsightMemoryClient | None = None,
    *,
    budget: str = "low",
    context: str | None = None,
    tags: list[str] | None = None,
) -> ReflectResult:
    """Synthesize cross-incident operational patterns using Hindsight ``reflect``.

    Strictly skips Hindsight when ``memory_enabled`` is False.
    """
    bank_id = build_org_bank_id(query.organization_id)
    if not query.memory_enabled:
        return ReflectResult(
            status=MemoryOperationStatus.SKIPPED_DISABLED,
            bank_id=bank_id,
            insight_text=None,
        )

    owns_client = client is None
    memory_client = client or HindsightMemoryClient()
    try:
        if not memory_client.is_configured:
            return ReflectResult(
                status=MemoryOperationStatus.UNAVAILABLE,
                bank_id=bank_id,
                insight_text=None,
                warnings=["Hindsight reflect skipped: HINDSIGHT_API_KEY is not configured."],
            )

        kwargs = _build_reflect_kwargs(
            query, bank_id=bank_id, budget=budget, context=context, tags=tags
        )
        try:
            ensure_sync_event_loop()
            sdk = memory_client.get_sdk_client()
            response = sdk.reflect(**kwargs)
            return _map_reflect_response(response, bank_id=bank_id)
        except Exception as exc:
            err = sanitize_provider_error(exc, memory_client.api_key)
            logger.warning("Hindsight reflect failed (bank_id=%s): %s", bank_id, err)
            return ReflectResult(
                status=MemoryOperationStatus.UNAVAILABLE,
                bank_id=bank_id,
                insight_text=None,
                warnings=[f"Hindsight reflect failed gracefully: {err}"],
            )
    finally:
        if owns_client:
            memory_client.close()


async def areflect_incident_patterns(
    query: ReflectQuery,
    client: HindsightMemoryClient | None = None,
    *,
    budget: str = "low",
    context: str | None = None,
    tags: list[str] | None = None,
) -> ReflectResult:
    """Async counterpart of ``reflect_incident_patterns`` for FastAPI routes."""
    bank_id = build_org_bank_id(query.organization_id)
    if not query.memory_enabled:
        return ReflectResult(
            status=MemoryOperationStatus.SKIPPED_DISABLED,
            bank_id=bank_id,
            insight_text=None,
        )

    owns_client = client is None
    memory_client = client or HindsightMemoryClient()
    try:
        if not memory_client.is_configured:
            return ReflectResult(
                status=MemoryOperationStatus.UNAVAILABLE,
                bank_id=bank_id,
                insight_text=None,
                warnings=["Hindsight reflect skipped: HINDSIGHT_API_KEY is not configured."],
            )

        kwargs = _build_reflect_kwargs(
            query, bank_id=bank_id, budget=budget, context=context, tags=tags
        )
        try:
            sdk = memory_client.get_sdk_client()
            response = await sdk.areflect(**kwargs)
            return _map_reflect_response(response, bank_id=bank_id)
        except Exception as exc:
            err = sanitize_provider_error(exc, memory_client.api_key)
            logger.warning("Hindsight async reflect failed (bank_id=%s): %s", bank_id, err)
            return ReflectResult(
                status=MemoryOperationStatus.UNAVAILABLE,
                bank_id=bank_id,
                insight_text=None,
                warnings=[f"Hindsight reflect failed gracefully: {err}"],
            )
    finally:
        if owns_client:
            await memory_client.aclose()
