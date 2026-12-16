"""Abstract repository protocol matching Suvarna Raju's Supabase schema."""

from __future__ import annotations

from typing import Any, Protocol
from uuid import UUID

from backend.app.schemas.analysis import AnalysisResponse
from backend.app.schemas.feedback import FeedbackCreateRequest, FeedbackRecordItem
from backend.app.schemas.incidents import IncidentCreateRequest, IncidentListItem, IncidentResponse
from backend.app.schemas.memories import MemoryReferenceItem, MetricsResponse


class IncidentRepository(Protocol):
    """Typed persistence contract coordinating backend endpoints with Supabase."""

    def is_org_member(self, user_id: UUID, organization_id: UUID) -> bool:
        """Return True if ``user_id`` belongs to ``organization_id``."""

    def get_user_organization_ids(self, user_id: UUID) -> list[UUID]:
        """Return all organization IDs the user belongs to."""

    def create_incident(self, user_id: UUID, payload: IncidentCreateRequest) -> IncidentResponse:
        """Persist a newly reported incident."""

    def get_incident(self, incident_id: UUID) -> IncidentResponse | None:
        """Fetch an incident by ID, or None if not found."""

    def list_incidents(
        self,
        *,
        organization_ids: list[UUID],
        service_name: str | None = None,
        status: str | None = None,
        severity: str | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[IncidentListItem], int]:
        """Return paginated incidents filtered by accessible organizations and query filters."""

    def update_incident_after_analysis(
        self,
        incident_id: UUID,
        *,
        classified_severity: str,
        new_status: str | None = None,
    ) -> IncidentResponse | None:
        """Update incident severity and status following analysis."""

    def update_incident_status(self, incident_id: UUID, status: str) -> IncidentResponse | None:
        """Update incident lifecycle status."""

    def save_analysis(self, organization_id: UUID, analysis: AnalysisResponse) -> AnalysisResponse:
        """Persist an incident analysis result."""

    def get_latest_analysis(self, incident_id: UUID) -> AnalysisResponse | None:
        """Return the most recent analysis for an incident, if any."""

    def get_analysis(self, analysis_id: UUID) -> AnalysisResponse | None:
        """Return a specific analysis record by ID."""

    def save_feedback(
        self,
        *,
        organization_id: UUID,
        incident_id: UUID,
        user_id: UUID,
        payload: FeedbackCreateRequest,
        retained_in_memory: bool,
    ) -> FeedbackRecordItem:
        """Persist engineer verification feedback."""

    def list_feedback_for_incident(self, incident_id: UUID) -> list[FeedbackRecordItem]:
        """Return chronological feedback history for an incident."""

    def save_memory_reference(
        self,
        *,
        organization_id: UUID,
        incident_id: UUID,
        bank_id: str,
        operation: str,
        hindsight_document_id: str | None,
        verified: bool,
        summary: str | None,
        feedback_id: UUID | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> MemoryReferenceItem:
        """Persist an audit trail entry for a Hindsight operation."""

    def list_memory_references(self, incident_id: UUID) -> list[MemoryReferenceItem]:
        """Return stored memory references for an incident."""

    def get_metrics(self, organization_id: UUID) -> MetricsResponse:
        """Compute organization-scoped operational metrics strictly from stored records."""
