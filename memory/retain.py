"""Hindsight retain operations for storing redacted incident knowledge and verified outcomes."""

from __future__ import annotations

import logging
import re
from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, Field

from memory.client import (
    HindsightMemoryClient,
    build_org_bank_id,
    ensure_sync_event_loop,
    sanitize_provider_error,
)
from memory.redaction import redact_metadata, redact_sensitive_text
from memory.schemas import MemoryOperationStatus, RetainRequest, RetainResult

logger = logging.getLogger("sentinel.memory")

_DOC_SLUG_RE = re.compile(r"[^a-zA-Z0-9_-]+")


class IncidentMemoryRecord(BaseModel):
    """Structured incident record capturing all fields required for persistent learning."""

    organization_id: str = Field(min_length=1)
    incident_id: str = Field(min_length=1)
    service_name: str = Field(min_length=1)
    environment: str = "production"
    symptoms: str = Field(min_length=1)
    occurred_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    resolved_at: datetime | None = None
    confirmed_root_cause: str | None = None
    unverified_hypothesis: str | None = None
    successful_remediation: str | None = None
    failed_remediations: list[str] = Field(default_factory=list)
    verified: bool = False
    engineer_feedback: str | None = None
    outcome: str = "open"
    metadata: dict[str, Any] = Field(default_factory=dict)


def format_incident_narrative(record: IncidentMemoryRecord) -> str:
    """Format a structured, redacted incident narrative distinguishing verified facts from hypotheses."""
    occurred_str = record.occurred_at.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    parts = [
        f"Incident ID: {record.incident_id}",
        f"Affected service: {record.service_name} ({record.environment})",
        f"Occurred at: {occurred_str}",
    ]
    if record.resolved_at is not None:
        parts.append(
            f"Resolved at: {record.resolved_at.astimezone(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')}"
        )

    verification_label = "VERIFIED" if record.verified else "UNVERIFIED"
    parts.append(f"Verification status: {verification_label} (outcome: {record.outcome})")
    parts.append(f"Symptoms: {redact_sensitive_text(record.symptoms)}")

    if record.verified and record.confirmed_root_cause:
        parts.append(
            f"[VERIFIED ROOT CAUSE] {redact_sensitive_text(record.confirmed_root_cause)}"
        )
    elif record.confirmed_root_cause:
        parts.append(
            f"[UNVERIFIED HYPOTHESIS - NOT CONFIRMED] {redact_sensitive_text(record.confirmed_root_cause)}"
        )

    if record.unverified_hypothesis:
        parts.append(
            f"[UNVERIFIED HYPOTHESIS] {redact_sensitive_text(record.unverified_hypothesis)}"
        )

    if record.verified and record.successful_remediation:
        parts.append(
            f"[SUCCESSFUL FIX] {redact_sensitive_text(record.successful_remediation)}"
        )
    elif record.successful_remediation:
        parts.append(
            f"[UNVERIFIED REMEDIATION - NOT CONFIRMED] {redact_sensitive_text(record.successful_remediation)}"
        )

    for failed in record.failed_remediations:
        cleaned = redact_sensitive_text(failed)
        if cleaned:
            parts.append(f"[FAILED FIX - AVOID] {cleaned}")

    if record.engineer_feedback:
        parts.append(f"Engineer feedback: {redact_sensitive_text(record.engineer_feedback)}")

    return "\n".join(parts)


def _format_utc_timestamp(ts: datetime) -> str:
    """Format a datetime as an ISO-8601 UTC string accepted by all Hindsight API versions."""
    aware = ts if ts.tzinfo is not None else ts.replace(tzinfo=timezone.utc)
    return aware.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


_CONFLICTING_EPISTEMIC_TAGS = {
    "verified:true",
    "verified:false",
    "epistemic:verified",
    "epistemic:hypothesis",
}


def _normalize_tags(request: RetainRequest) -> list[str]:
    """Build deterministic, redacted, deduplicated tags enforcing verified epistemic status."""
    safe_service = redact_sensitive_text(request.service_name).strip()
    safe_env = redact_sensitive_text(request.environment).strip()
    raw_tags = [
        f"service:{safe_service}",
        f"env:{safe_env}",
        "verified:true" if request.verified else "verified:false",
        "epistemic:verified" if request.verified else "epistemic:hypothesis",
    ]

    for tag in request.tags:
        cleaned = redact_sensitive_text(tag).strip()
        if not cleaned:
            continue
        if cleaned.lower() in _CONFLICTING_EPISTEMIC_TAGS:
            continue
        raw_tags.append(cleaned)

    seen: set[str] = set()
    ordered: list[str] = []
    for tag in raw_tags:
        if tag not in seen:
            seen.add(tag)
            ordered.append(tag)
    return ordered


def _build_retain_kwargs(
    request: RetainRequest,
    bank_id: str,
    document_id: str | None = None,
    update_mode: str | None = None,
) -> tuple[dict[str, Any], str]:
    """Prepare redacted SDK keyword arguments and deterministic document ID."""
    redacted_content = redact_sensitive_text(request.content)
    redacted_context = redact_sensitive_text(request.context)

    context_slug = _DOC_SLUG_RE.sub("-", request.context.strip()).strip("-") or "incident"
    resolved_doc_id = document_id or f"sentinel-inc-{request.incident_id}-{context_slug}"
    iso_timestamp = _format_utc_timestamp(request.timestamp)

    base_meta: dict[str, Any] = {
        "incident_id": request.incident_id,
        "organization_id": request.organization_id,
        "service_name": request.service_name,
        "environment": request.environment,
        "verified": "true" if request.verified else "false",
        "epistemic_status": "verified_fact" if request.verified else "unverified_hypothesis",
        "recorded_at": iso_timestamp,
    }
    merged_meta = {**redact_metadata(request.metadata), **redact_metadata(base_meta)}

    kwargs: dict[str, Any] = {
        "bank_id": bank_id,
        "content": redacted_content,
        "timestamp": iso_timestamp,
        "context": redacted_context,
        "document_id": resolved_doc_id,
        "metadata": merged_meta,
        "tags": _normalize_tags(request),
    }
    # 'replace' is already the server default; only pass update_mode when explicitly overridden.
    if update_mode and update_mode != "replace":
        kwargs["update_mode"] = update_mode
    return kwargs, resolved_doc_id


def _map_retain_response(
    response: Any,
    bank_id: str,
    resolved_doc_id: str,
) -> RetainResult:
    """Map an SDK ``RetainResponse`` into ``RetainResult`` keeping canonical ``document_id`` separate."""
    success = bool(getattr(response, "success", True))
    raw_op_id = getattr(response, "operation_id", None)
    op_id = str(raw_op_id) if raw_op_id else None
    if not success:
        logger.warning(
            "Hindsight retain returned success=False (bank_id=%s, document_id=%s, operation_id=%s)",
            bank_id,
            resolved_doc_id,
            op_id,
        )
        return RetainResult(
            status=MemoryOperationStatus.FAILED,
            bank_id=bank_id,
            document_id=resolved_doc_id,
            operation_id=op_id,
            warnings=["Hindsight retain reported success=False."],
        )
    return RetainResult(
        status=MemoryOperationStatus.SUCCESS,
        bank_id=bank_id,
        document_id=resolved_doc_id,
        operation_id=op_id,
    )


def retain_incident_memory(
    request: RetainRequest,
    client: HindsightMemoryClient | None = None,
    *,
    document_id: str | None = None,
    update_mode: str = "replace",
) -> RetainResult:
    """Redact secrets/PII and retain an incident record into the organization's Hindsight bank."""
    bank_id = build_org_bank_id(request.organization_id)
    owns_client = client is None
    memory_client = client or HindsightMemoryClient()
    try:
        if not memory_client.is_configured:
            return RetainResult(
                status=MemoryOperationStatus.UNAVAILABLE,
                bank_id=bank_id,
                warnings=["Hindsight retain skipped: HINDSIGHT_API_KEY is not configured."],
            )

        kwargs, resolved_doc_id = _build_retain_kwargs(
            request, bank_id=bank_id, document_id=document_id, update_mode=update_mode
        )
        try:
            ensure_sync_event_loop()
            sdk = memory_client.get_sdk_client()
            response = sdk.retain(**kwargs)
            return _map_retain_response(response, bank_id=bank_id, resolved_doc_id=resolved_doc_id)
        except Exception as exc:
            err = sanitize_provider_error(exc, memory_client.api_key)
            logger.warning(
                "Hindsight retain failed (bank_id=%s, incident_id=%s): %s",
                bank_id,
                request.incident_id,
                err,
            )
            return RetainResult(
                status=MemoryOperationStatus.UNAVAILABLE,
                bank_id=bank_id,
                warnings=[f"Hindsight retain failed gracefully: {err}"],
            )
    finally:
        if owns_client:
            memory_client.close()


async def aretain_incident_memory(
    request: RetainRequest,
    client: HindsightMemoryClient | None = None,
    *,
    document_id: str | None = None,
    update_mode: str = "replace",
) -> RetainResult:
    """Async counterpart of ``retain_incident_memory`` for FastAPI routes and async workers."""
    bank_id = build_org_bank_id(request.organization_id)
    owns_client = client is None
    memory_client = client or HindsightMemoryClient()
    try:
        if not memory_client.is_configured:
            return RetainResult(
                status=MemoryOperationStatus.UNAVAILABLE,
                bank_id=bank_id,
                warnings=["Hindsight retain skipped: HINDSIGHT_API_KEY is not configured."],
            )

        kwargs, resolved_doc_id = _build_retain_kwargs(
            request, bank_id=bank_id, document_id=document_id, update_mode=update_mode
        )
        try:
            sdk = memory_client.get_sdk_client()
            response = await sdk.aretain(**kwargs)
            return _map_retain_response(response, bank_id=bank_id, resolved_doc_id=resolved_doc_id)
        except Exception as exc:
            err = sanitize_provider_error(exc, memory_client.api_key)
            logger.warning(
                "Hindsight async retain failed (bank_id=%s, incident_id=%s): %s",
                bank_id,
                request.incident_id,
                err,
            )
            return RetainResult(
                status=MemoryOperationStatus.UNAVAILABLE,
                bank_id=bank_id,
                warnings=[f"Hindsight retain failed gracefully: {err}"],
            )
    finally:
        if owns_client:
            await memory_client.aclose()


def _incident_record_to_request(record: IncidentMemoryRecord) -> RetainRequest:
    """Convert a structured ``IncidentMemoryRecord`` into a ``RetainRequest``."""
    narrative = format_incident_narrative(record)
    extra_meta = {
        **record.metadata,
        "outcome": record.outcome,
    }
    return RetainRequest(
        organization_id=record.organization_id,
        incident_id=record.incident_id,
        service_name=record.service_name,
        environment=record.environment,
        content=narrative,
        context="verified_incident_record" if record.verified else "unverified_incident_observation",
        verified=record.verified,
        tags=[
            f"service:{record.service_name}",
            f"env:{record.environment}",
            f"outcome:{record.outcome}",
        ],
        metadata=extra_meta,
        timestamp=record.resolved_at or record.occurred_at,
    )


def retain_structured_incident(
    record: IncidentMemoryRecord,
    client: HindsightMemoryClient | None = None,
    *,
    document_id: str | None = None,
) -> RetainResult:
    """Format and retain a complete ``IncidentMemoryRecord``."""
    request = _incident_record_to_request(record)
    return retain_incident_memory(request, client=client, document_id=document_id)


async def aretain_structured_incident(
    record: IncidentMemoryRecord,
    client: HindsightMemoryClient | None = None,
    *,
    document_id: str | None = None,
) -> RetainResult:
    """Async counterpart of ``retain_structured_incident``."""
    request = _incident_record_to_request(record)
    return await aretain_incident_memory(request, client=client, document_id=document_id)
