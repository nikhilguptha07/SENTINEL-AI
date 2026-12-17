"""Incident CRUD and detail schemas matching docs/API_CONTRACT.md."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import Field, field_validator

from backend.app.schemas.analysis import AnalysisResponse
from backend.app.schemas.common import ContractModel, Environment, IncidentStatus, Severity
from backend.app.schemas.feedback import FeedbackRecordItem


def _require_non_blank(value: str, field_name: str) -> str:
    stripped = value.strip()
    if not stripped:
        raise ValueError(f"{field_name} must not be blank")
    return stripped


class IncidentCreateRequest(ContractModel):
    """Request body for ``POST /api/v1/incidents``."""

    organization_id: UUID
    title: str = Field(min_length=3, max_length=200)
    service_name: str = Field(min_length=1, max_length=100)
    environment: Environment = Environment.PRODUCTION
    description: str = Field(min_length=10, max_length=5000)
    error_logs: str = Field(min_length=1, max_length=20000)
    reported_severity: Severity | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)

    @field_validator("title")
    @classmethod
    def validate_title(cls, value: str) -> str:
        cleaned = _require_non_blank(value, "title")
        if len(cleaned) < 3:
            raise ValueError("title must be at least 3 non-whitespace characters")
        return cleaned

    @field_validator("service_name")
    @classmethod
    def validate_service_name(cls, value: str) -> str:
        return _require_non_blank(value, "service_name")

    @field_validator("description")
    @classmethod
    def validate_description(cls, value: str) -> str:
        cleaned = _require_non_blank(value, "description")
        if len(cleaned) < 10:
            raise ValueError("description must be at least 10 non-whitespace characters")
        return cleaned

    @field_validator("error_logs")
    @classmethod
    def validate_error_logs(cls, value: str) -> str:
        return _require_non_blank(value, "error_logs")


class IncidentResponse(ContractModel):
    """Full incident record returned by ``POST /api/v1/incidents``."""

    incident_id: UUID
    organization_id: UUID
    created_by: UUID | None = None
    title: str
    service_name: str
    environment: Environment
    description: str
    error_logs: str
    reported_severity: Severity | None = None
    classified_severity: Severity | None = None
    status: IncidentStatus
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime
    updated_at: datetime


class IncidentListItem(ContractModel):
    """Summary incident row returned by ``GET /api/v1/incidents``."""

    incident_id: UUID
    title: str
    service_name: str
    environment: Environment
    severity: Severity
    status: IncidentStatus
    created_at: datetime
    updated_at: datetime


class IncidentListResponse(ContractModel):
    """Paginated incident listing response."""

    items: list[IncidentListItem]
    total: int = Field(ge=0)
    limit: int = Field(ge=1, le=100)
    offset: int = Field(ge=0)


class IncidentDetailResponse(IncidentResponse):
    """Detailed incident record including latest analysis and feedback history."""

    latest_analysis: AnalysisResponse | None = None
    feedback_history: list[FeedbackRecordItem] = Field(default_factory=list)
