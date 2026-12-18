"""Engineer feedback formatting, epistemic verification, and retention interfaces."""

from __future__ import annotations

from datetime import timezone

from memory.client import HindsightMemoryClient, build_org_bank_id
from memory.redaction import redact_sensitive_text
from memory.retain import aretain_incident_memory, retain_incident_memory
from memory.schemas import (
    FeedbackMemoryPayload,
    MemoryOperationStatus,
    RetainRequest,
    RetainResult,
)

_VERIFIED_OUTCOMES = {"resolved"}


def is_verified_resolution(payload: FeedbackMemoryPayload) -> bool:
    """Return True only when FeedbackOutcome is ``resolved`` with confirmed root cause or fix evidence."""
    outcome = payload.outcome.strip().lower()
    has_confirmed_evidence = bool(
        (payload.confirmed_root_cause and payload.confirmed_root_cause.strip())
        or (payload.successful_fix and payload.successful_fix.strip())
    )
    return outcome in _VERIFIED_OUTCOMES and has_confirmed_evidence


_is_verified_resolution = is_verified_resolution


def resolve_feedback_document_id(
    payload: FeedbackMemoryPayload,
    document_id: str | None = None,
) -> str:
    """Resolve deterministic Hindsight document_id, preferring explicit/feedback-scoped IDs."""
    if document_id and document_id.strip():
        return document_id.strip()
    if payload.feedback_id and payload.feedback_id.strip():
        return f"sentinel-fb-{payload.feedback_id.strip()}"
    return f"sentinel-feedback-{payload.incident_id}"


def format_feedback_narrative(
    payload: FeedbackMemoryPayload,
    *,
    is_unverified_ai_suggestion: bool = False,
) -> str:
    """Build a structured, redacted, fact-grounded memory narrative from engineer feedback."""
    verified_resolution = _is_verified_resolution(payload) and not is_unverified_ai_suggestion
    verified_timestamp = payload.verified_at.astimezone(timezone.utc).isoformat()
    parts = [
        f"Incident {payload.incident_id} on service '{payload.service_name}' ({payload.environment}).",
        f"Verified timestamp: {verified_timestamp}",
        f"Observed symptoms: {redact_sensitive_text(payload.symptoms)}",
        f"Resolution outcome: {payload.outcome} (verification_status={'VERIFIED' if verified_resolution else 'UNVERIFIED'})",
    ]
    if payload.confirmed_root_cause:
        cleaned_cause = redact_sensitive_text(payload.confirmed_root_cause)
        if verified_resolution:
            parts.append(f"[VERIFIED ROOT CAUSE] {cleaned_cause}")
        else:
            parts.append(f"[UNVERIFIED HYPOTHESIS - NOT CONFIRMED] {cleaned_cause}")

    if payload.successful_fix:
        cleaned_fix = redact_sensitive_text(payload.successful_fix)
        if verified_resolution:
            parts.append(f"[SUCCESSFUL FIX] {cleaned_fix}")
        else:
            parts.append(f"[UNVERIFIED FIX - NOT CONFIRMED] {cleaned_fix}")

    for failed in payload.failed_fixes:
        cleaned_failed = redact_sensitive_text(failed)
        if cleaned_failed:
            parts.append(f"[FAILED FIX - AVOID] {cleaned_failed}")

    if payload.engineer_notes:
        parts.append(f"Engineer notes: {redact_sensitive_text(payload.engineer_notes)}")
    return "\n".join(parts)


def _feedback_to_retain_request(
    payload: FeedbackMemoryPayload,
    *,
    is_unverified_ai_suggestion: bool = False,
) -> RetainRequest:
    """Convert ``FeedbackMemoryPayload`` into a guarded ``RetainRequest``."""
    verified_resolution = _is_verified_resolution(payload) and not is_unverified_ai_suggestion
    narrative = format_feedback_narrative(
        payload, is_unverified_ai_suggestion=is_unverified_ai_suggestion
    )
    metadata = {
        "incident_id": payload.incident_id,
        "organization_id": payload.organization_id,
        "outcome": payload.outcome,
        "verified": verified_resolution,
        "has_failed_fixes": bool(payload.failed_fixes),
    }
    if payload.feedback_id and payload.feedback_id.strip():
        metadata["feedback_id"] = payload.feedback_id.strip()
    return RetainRequest(
        organization_id=payload.organization_id,
        incident_id=payload.incident_id,
        service_name=payload.service_name,
        environment=payload.environment,
        content=narrative,
        context="verified_engineer_feedback" if verified_resolution else "engineer_feedback_observation",
        verified=verified_resolution,
        tags=[
            f"service:{payload.service_name}",
            f"env:{payload.environment}",
            f"outcome:{payload.outcome}",
        ],
        metadata=metadata,
        timestamp=payload.verified_at,
    )


def retain_verified_feedback(
    payload: FeedbackMemoryPayload,
    client: HindsightMemoryClient | None = None,
    *,
    document_id: str | None = None,
) -> RetainResult:
    """Format verified engineer feedback and pass it to ``retain_incident_memory``."""
    return process_engineer_feedback(
        payload,
        client=client,
        retain_in_memory=True,
        document_id=document_id,
    )


async def aretain_verified_feedback(
    payload: FeedbackMemoryPayload,
    client: HindsightMemoryClient | None = None,
    *,
    document_id: str | None = None,
) -> RetainResult:
    """Async counterpart of ``retain_verified_feedback``."""
    return await aprocess_engineer_feedback(
        payload,
        client=client,
        retain_in_memory=True,
        document_id=document_id,
    )


def process_engineer_feedback(
    payload: FeedbackMemoryPayload,
    client: HindsightMemoryClient | None = None,
    *,
    retain_in_memory: bool = True,
    is_unverified_ai_suggestion: bool = False,
    document_id: str | None = None,
) -> RetainResult:
    """Process engineer feedback with epistemic guardrails before retaining to Hindsight."""
    bank_id = build_org_bank_id(payload.organization_id)
    if not retain_in_memory:
        return RetainResult(
            status=MemoryOperationStatus.SKIPPED_DISABLED,
            bank_id=bank_id,
            warnings=["Feedback retention skipped because retain_in_memory is False."],
        )

    if is_unverified_ai_suggestion:
        return RetainResult(
            status=MemoryOperationStatus.FAILED,
            bank_id=bank_id,
            warnings=[
                "Unverified AI recommendations cannot be retained as verified engineer resolutions."
            ],
        )

    request = _feedback_to_retain_request(payload, is_unverified_ai_suggestion=False)
    doc_id = resolve_feedback_document_id(payload, document_id=document_id)
    return retain_incident_memory(request, client=client, document_id=doc_id, update_mode="replace")


async def aprocess_engineer_feedback(
    payload: FeedbackMemoryPayload,
    client: HindsightMemoryClient | None = None,
    *,
    retain_in_memory: bool = True,
    is_unverified_ai_suggestion: bool = False,
    document_id: str | None = None,
) -> RetainResult:
    """Async counterpart of ``process_engineer_feedback`` for FastAPI routes."""
    bank_id = build_org_bank_id(payload.organization_id)
    if not retain_in_memory:
        return RetainResult(
            status=MemoryOperationStatus.SKIPPED_DISABLED,
            bank_id=bank_id,
            warnings=["Feedback retention skipped because retain_in_memory is False."],
        )

    if is_unverified_ai_suggestion:
        return RetainResult(
            status=MemoryOperationStatus.FAILED,
            bank_id=bank_id,
            warnings=[
                "Unverified AI recommendations cannot be retained as verified engineer resolutions."
            ],
        )

    request = _feedback_to_retain_request(payload, is_unverified_ai_suggestion=False)
    doc_id = resolve_feedback_document_id(payload, document_id=document_id)
    return await aretain_incident_memory(
        request, client=client, document_id=doc_id, update_mode="replace"
    )
