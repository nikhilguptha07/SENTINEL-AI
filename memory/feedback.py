"""Engineer feedback formatting and retention scaffold (Member 3 on feature/memory)."""

from __future__ import annotations

from memory.client import HindsightMemoryClient
from memory.retain import retain_incident_memory
from memory.schemas import FeedbackMemoryPayload, RetainRequest, RetainResult


def format_feedback_narrative(payload: FeedbackMemoryPayload) -> str:
    """Build a structured, fact-grounded memory narrative from verified feedback."""
    parts = [
        f"Incident {payload.incident_id} on service '{payload.service_name}' ({payload.environment}).",
        f"Observed symptoms: {payload.symptoms}",
        f"Resolution outcome: {payload.outcome}",
    ]
    if payload.confirmed_root_cause:
        parts.append(f"[VERIFIED ROOT CAUSE] {payload.confirmed_root_cause}")
    if payload.successful_fix:
        parts.append(f"[SUCCESSFUL FIX] {payload.successful_fix}")
    for failed in payload.failed_fixes:
        parts.append(f"[FAILED FIX - AVOID] {failed}")
    if payload.engineer_notes:
        parts.append(f"Engineer notes: {payload.engineer_notes}")
    return "\n".join(parts)


def retain_verified_feedback(
    payload: FeedbackMemoryPayload,
    client: HindsightMemoryClient | None = None,
) -> RetainResult:
    """Format verified engineer feedback and pass it to ``retain_incident_memory``."""
    narrative = format_feedback_narrative(payload)
    request = RetainRequest(
        organization_id=payload.organization_id,
        incident_id=payload.incident_id,
        service_name=payload.service_name,
        environment=payload.environment,
        content=narrative,
        context="verified_engineer_feedback",
        verified=True,
        tags=[
            f"service:{payload.service_name}",
            f"env:{payload.environment}",
            f"outcome:{payload.outcome}",
            "verified:true",
        ],
        metadata={
            "incident_id": payload.incident_id,
            "organization_id": payload.organization_id,
            "outcome": payload.outcome,
            "verified": True,
        },
        timestamp=payload.verified_at,
    )
    return retain_incident_memory(request, client=client)
