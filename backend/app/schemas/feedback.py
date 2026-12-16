"""Engineer feedback schemas matching docs/API_CONTRACT.md."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import Field, field_validator

from backend.app.schemas.common import ContractModel, FeedbackOutcome, RetentionJobStatus


class FeedbackCreateRequest(ContractModel):
    """Request body for ``POST /api/v1/incidents/{incident_id}/feedback``."""

    analysis_id: UUID | None = None
    outcome: FeedbackOutcome
    confirmed_root_cause: str | None = Field(default=None, max_length=2000)
    successful_fix: str | None = Field(default=None, max_length=2000)
    failed_fixes: list[str] = Field(default_factory=list)
    recommendation_helpful: bool | None = None
    engineer_notes: str | None = Field(default=None, max_length=4000)
    retain_in_memory: bool = True

    @field_validator("failed_fixes")
    @classmethod
    def clean_failed_fixes(cls, items: list[str]) -> list[str]:
        cleaned = [item.strip() for item in items if item and item.strip()]
        return cleaned[:20]


class FeedbackResponse(ContractModel):
    """Response payload for ``POST /api/v1/incidents/{incident_id}/feedback``."""

    feedback_id: UUID
    incident_id: UUID
    outcome: FeedbackOutcome
    memory_retained: bool
    memory_reference_id: str | None = None
    warnings: list[str] = Field(default_factory=list)
    created_at: datetime


class FeedbackRecordItem(ContractModel):
    """Persisted feedback entry returned in incident detail history."""

    feedback_id: UUID
    analysis_id: UUID | None = None
    outcome: FeedbackOutcome
    confirmed_root_cause: str | None = None
    successful_fix: str | None = None
    failed_fixes: list[str] = Field(default_factory=list)
    recommendation_helpful: bool | None = None
    engineer_notes: str | None = None
    retained_in_memory: bool = False
    created_at: datetime


class FeedbackRetentionJob(ContractModel):
    """Database-backed retention job tracking leases, fencing tokens, and idempotency."""

    job_id: UUID
    organization_id: UUID
    incident_id: UUID
    feedback_id: UUID
    idempotency_key: str
    hindsight_document_id: str
    status: RetentionJobStatus
    claim_token: str | None = None
    claimed_by_worker: str | None = None
    lease_expires_at: datetime | None = None
    attempt_count: int = Field(default=0, ge=0)
    last_error: str | None = None
    memory_reference_id: str | None = None
    created_at: datetime
    updated_at: datetime
