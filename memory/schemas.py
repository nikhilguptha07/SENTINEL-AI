"""Typed Pydantic schemas for Hindsight retain, recall, reflect, and feedback operations."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class MemoryOperationStatus(str, Enum):
    """Status returned by Hindsight wrapper operations."""

    SUCCESS = "success"
    SKIPPED_DISABLED = "skipped_disabled"
    UNAVAILABLE = "unavailable"
    FAILED = "failed"


class MemoryRecord(BaseModel):
    """Single retrieved memory evidence item returned by recall."""

    memory_id: str
    incident_ref: str | None = None
    service_name: str | None = None
    text: str
    outcome: str | None = None
    relevance_score: float | None = Field(default=None, ge=0.0, le=1.0)
    verified: bool = False
    tags: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)
    recorded_at: datetime | None = None


class RetainRequest(BaseModel):
    """Payload to retain a redacted incident fact or feedback record."""

    organization_id: str = Field(min_length=1)
    incident_id: str = Field(min_length=1)
    service_name: str = Field(min_length=1)
    environment: str = "production"
    content: str = Field(min_length=1)
    context: str = "incident_response"
    verified: bool = False
    tags: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class RetainResult(BaseModel):
    """Outcome of a Hindsight retain call."""

    status: MemoryOperationStatus
    bank_id: str
    document_id: str | None = None
    operation_id: str | None = None
    warnings: list[str] = Field(default_factory=list)


class RecallQuery(BaseModel):
    """Query parameters for recalling relevant historical incidents."""

    organization_id: str = Field(min_length=1)
    query: str = Field(min_length=1)
    service_name: str | None = None
    tags: list[str] = Field(default_factory=list)
    max_results: int = Field(default=5, ge=1, le=20)
    memory_enabled: bool = True


class RecallResult(BaseModel):
    """Structured output returned by Hindsight recall."""

    status: MemoryOperationStatus
    bank_id: str
    memories: list[MemoryRecord] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class ReflectQuery(BaseModel):
    """Query parameters for synthesizing cross-incident memory insights."""

    organization_id: str = Field(min_length=1)
    query: str = Field(min_length=1)
    service_name: str | None = None
    memory_enabled: bool = True


class ReflectResult(BaseModel):
    """Synthesized insight returned by Hindsight reflect."""

    status: MemoryOperationStatus
    bank_id: str
    insight_text: str | None = None
    warnings: list[str] = Field(default_factory=list)


class FeedbackMemoryPayload(BaseModel):
    """Engineer-verified resolution payload retained after incident feedback."""

    organization_id: str = Field(min_length=1)
    incident_id: str = Field(min_length=1)
    feedback_id: str | None = None
    service_name: str = Field(min_length=1)
    environment: str = "production"
    symptoms: str = Field(min_length=1)
    outcome: str = Field(min_length=1)
    confirmed_root_cause: str | None = None
    successful_fix: str | None = None
    failed_fixes: list[str] = Field(default_factory=list)
    engineer_notes: str | None = None
    verified_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
