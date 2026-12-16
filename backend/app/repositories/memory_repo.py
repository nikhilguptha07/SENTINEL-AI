"""Thread-safe in-memory repository for offline tests and local development."""

from __future__ import annotations

from threading import RLock
from typing import Any
from uuid import UUID, uuid4

from backend.app.schemas.analysis import AnalysisResponse
from backend.app.schemas.common import IncidentStatus, MemoryOperation, Severity, utc_now
from backend.app.schemas.feedback import FeedbackCreateRequest, FeedbackRecordItem
from backend.app.schemas.incidents import IncidentCreateRequest, IncidentListItem, IncidentResponse
from backend.app.schemas.memories import MemoryReferenceItem, MetricsResponse, SeverityBreakdown


class InMemoryIncidentRepository:
    """In-memory implementation of ``IncidentRepository`` with strict org isolation."""

    def __init__(self) -> None:
        self._lock = RLock()
        self._memberships: dict[UUID, set[UUID]] = {}
        self._incidents: dict[UUID, IncidentResponse] = {}
        self._analyses: dict[UUID, AnalysisResponse] = {}
        self._analyses_by_incident: dict[UUID, list[UUID]] = {}
        self._feedback_by_incident: dict[UUID, list[FeedbackRecordItem]] = {}
        self._memory_refs_by_incident: dict[UUID, list[MemoryReferenceItem]] = {}
        self._memory_refs_by_org: dict[UUID, list[MemoryReferenceItem]] = {}
        self._feedback_by_org: dict[UUID, list[FeedbackRecordItem]] = {}

    def add_membership(self, user_id: UUID, organization_id: UUID) -> None:
        """Register an organization membership (used by tests and local dev fixtures)."""
        with self._lock:
            self._memberships.setdefault(user_id, set()).add(organization_id)

    def is_org_member(self, user_id: UUID, organization_id: UUID) -> bool:
        with self._lock:
            return organization_id in self._memberships.get(user_id, set())

    def get_user_organization_ids(self, user_id: UUID) -> list[UUID]:
        with self._lock:
            return sorted(self._memberships.get(user_id, set()), key=str)

    def create_incident(self, user_id: UUID, payload: IncidentCreateRequest) -> IncidentResponse:
        now = utc_now()
        incident = IncidentResponse(
            incident_id=uuid4(),
            organization_id=payload.organization_id,
            created_by=user_id,
            title=payload.title,
            service_name=payload.service_name,
            environment=payload.environment,
            description=payload.description,
            error_logs=payload.error_logs,
            reported_severity=payload.reported_severity,
            classified_severity=None,
            status=IncidentStatus.OPEN,
            metadata=dict(payload.metadata),
            created_at=now,
            updated_at=now,
        )
        with self._lock:
            self._incidents[incident.incident_id] = incident
        return incident

    def get_incident(self, incident_id: UUID) -> IncidentResponse | None:
        with self._lock:
            return self._incidents.get(incident_id)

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
        allowed_orgs = set(organization_ids)
        with self._lock:
            rows = [
                inc for inc in self._incidents.values() if inc.organization_id in allowed_orgs
            ]
            if service_name:
                rows = [inc for inc in rows if inc.service_name == service_name]
            if status:
                rows = [
                    inc
                    for inc in rows
                    if getattr(inc.status, "value", inc.status) == status
                ]
            if severity:
                rows = [
                    inc
                    for inc in rows
                    if getattr(
                        inc.classified_severity or inc.reported_severity or Severity.MEDIUM.value,
                        "value",
                        inc.classified_severity or inc.reported_severity or Severity.MEDIUM.value,
                    )
                    == severity
                ]
            rows.sort(key=lambda inc: inc.created_at, reverse=True)
            total = len(rows)
            sliced = rows[offset : offset + limit]
            items = [
                IncidentListItem(
                    incident_id=inc.incident_id,
                    title=inc.title,
                    service_name=inc.service_name,
                    environment=inc.environment,
                    severity=inc.classified_severity or inc.reported_severity or Severity.MEDIUM,
                    status=inc.status,
                    created_at=inc.created_at,
                    updated_at=inc.updated_at,
                )
                for inc in sliced
            ]
            return items, total

    def update_incident_after_analysis(
        self,
        incident_id: UUID,
        *,
        classified_severity: str,
        new_status: str | None = None,
    ) -> IncidentResponse | None:
        with self._lock:
            existing = self._incidents.get(incident_id)
            if existing is None:
                return None
            updated = existing.model_copy(
                update={
                    "classified_severity": Severity(classified_severity).value,
                    "status": IncidentStatus(new_status).value if new_status else existing.status,
                    "updated_at": utc_now(),
                }
            )
            self._incidents[incident_id] = updated
            return updated

    def update_incident_status(self, incident_id: UUID, status: str) -> IncidentResponse | None:
        with self._lock:
            existing = self._incidents.get(incident_id)
            if existing is None:
                return None
            updated = existing.model_copy(
                update={
                    "status": IncidentStatus(status).value,
                    "updated_at": utc_now(),
                }
            )
            self._incidents[incident_id] = updated
            return updated

    def save_analysis(self, organization_id: UUID, analysis: AnalysisResponse) -> AnalysisResponse:
        del organization_id
        with self._lock:
            self._analyses[analysis.analysis_id] = analysis
            self._analyses_by_incident.setdefault(analysis.incident_id, []).append(
                analysis.analysis_id
            )
        return analysis

    def get_latest_analysis(self, incident_id: UUID) -> AnalysisResponse | None:
        with self._lock:
            ids = self._analyses_by_incident.get(incident_id, [])
            if not ids:
                return None
            for analysis_id in reversed(ids):
                candidate = self._analyses.get(analysis_id)
                if (
                    candidate is not None
                    and getattr(candidate.analysis_status, "value", candidate.analysis_status)
                    != "failed"
                ):
                    return candidate
            return self._analyses.get(ids[-1])

    def get_analysis(self, analysis_id: UUID) -> AnalysisResponse | None:
        with self._lock:
            return self._analyses.get(analysis_id)

    def save_feedback(
        self,
        *,
        organization_id: UUID,
        incident_id: UUID,
        user_id: UUID,
        payload: FeedbackCreateRequest,
        retained_in_memory: bool,
    ) -> FeedbackRecordItem:
        del user_id
        record = FeedbackRecordItem(
            feedback_id=uuid4(),
            analysis_id=payload.analysis_id,
            outcome=payload.outcome,
            confirmed_root_cause=payload.confirmed_root_cause,
            successful_fix=payload.successful_fix,
            failed_fixes=list(payload.failed_fixes),
            recommendation_helpful=payload.recommendation_helpful,
            engineer_notes=payload.engineer_notes,
            retained_in_memory=retained_in_memory,
            created_at=utc_now(),
        )
        with self._lock:
            self._feedback_by_incident.setdefault(incident_id, []).append(record)
            self._feedback_by_org.setdefault(organization_id, []).append(record)
        return record

    def list_feedback_for_incident(self, incident_id: UUID) -> list[FeedbackRecordItem]:
        with self._lock:
            return list(self._feedback_by_incident.get(incident_id, []))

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
        del bank_id, feedback_id, metadata
        item = MemoryReferenceItem(
            memory_reference_id=uuid4(),
            operation=MemoryOperation(operation),
            hindsight_document_id=hindsight_document_id,
            verified=verified,
            summary=summary,
            created_at=utc_now(),
        )
        with self._lock:
            self._memory_refs_by_incident.setdefault(incident_id, []).append(item)
            self._memory_refs_by_org.setdefault(organization_id, []).append(item)
        return item

    def list_memory_references(self, incident_id: UUID) -> list[MemoryReferenceItem]:
        with self._lock:
            return list(self._memory_refs_by_incident.get(incident_id, []))

    def get_metrics(self, organization_id: UUID) -> MetricsResponse:
        with self._lock:
            org_incidents = [
                inc for inc in self._incidents.values() if inc.organization_id == organization_id
            ]
            resolved_count = sum(
                1
                for inc in org_incidents
                if getattr(inc.status, "value", inc.status) == IncidentStatus.RESOLVED.value
            )
            counts = {
                Severity.CRITICAL.value: 0,
                Severity.HIGH.value: 0,
                Severity.MEDIUM.value: 0,
                Severity.LOW.value: 0,
            }
            for inc in org_incidents:
                sev = inc.reported_severity or inc.classified_severity
                sev_val = getattr(sev, "value", sev) if sev is not None else None
                if sev_val is not None and sev_val in counts:
                    counts[sev_val] += 1

            org_refs = self._memory_refs_by_org.get(organization_id, [])
            verified_retained = sum(
                1
                for ref in org_refs
                if getattr(ref.operation, "value", ref.operation) == MemoryOperation.RETAIN.value
                and ref.verified
            )
            org_feedback = self._feedback_by_org.get(organization_id, [])
            helpful_count = sum(1 for fb in org_feedback if fb.recommendation_helpful is True)

            return MetricsResponse(
                organization_id=organization_id,
                total_incidents=len(org_incidents),
                resolved_incidents=resolved_count,
                verified_memories_retained=verified_retained,
                severity_breakdown=SeverityBreakdown(**counts),
                helpful_feedback_count=helpful_count,
                total_feedback_count=len(org_feedback),
                generated_at=utc_now(),
            )
