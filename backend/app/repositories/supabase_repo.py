"""Supabase PostgreSQL repository implementing ``IncidentRepository``."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from backend.app.core.config import Settings
from backend.app.core.errors import AppError
from backend.app.schemas.analysis import (
    AnalysisResponse,
    EvidenceReference,
    RecalledMemoryItem,
    RecommendedAction,
    RootCauseHypothesis,
)
from backend.app.schemas.common import IncidentStatus, MemoryOperation, Severity, utc_now
from backend.app.schemas.feedback import FeedbackCreateRequest, FeedbackRecordItem
from backend.app.schemas.incidents import IncidentCreateRequest, IncidentListItem, IncidentResponse
from backend.app.schemas.memories import MemoryReferenceItem, MetricsResponse, SeverityBreakdown


class SupabaseIncidentRepository:
    """Repository backed by Supabase PostgREST tables defined in ``database/migrations/``."""

    def __init__(self, settings: Settings, client: Any | None = None) -> None:
        self._settings = settings
        self._client = client

    def _get_client(self) -> Any:
        if self._client is not None:
            return self._client
        key = self._settings.supabase_service_role_key or self._settings.supabase_anon_key
        if not self._settings.supabase_url or not key:
            raise AppError(
                status_code=503,
                code="DATABASE_NOT_CONFIGURED",
                message="Supabase database credentials are not configured.",
            )
        from supabase import create_client

        self._client = create_client(self._settings.supabase_url, key)
        return self._client

    @staticmethod
    def _incident_from_row(row: dict[str, Any]) -> IncidentResponse:
        return IncidentResponse(
            incident_id=UUID(str(row["id"])),
            organization_id=UUID(str(row["organization_id"])),
            created_by=UUID(str(row["created_by"])) if row.get("created_by") else None,
            title=str(row["title"]),
            service_name=str(row["service_name"]),
            environment=row["environment"],
            description=str(row["description"]),
            error_logs=str(row["error_logs"]),
            reported_severity=row.get("reported_severity"),
            classified_severity=row.get("classified_severity"),
            status=row["status"],
            metadata=row.get("metadata") or {},
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    @staticmethod
    def _analysis_from_row(row: dict[str, Any]) -> AnalysisResponse:
        return AnalysisResponse(
            analysis_id=UUID(str(row["id"])),
            incident_id=UUID(str(row["incident_id"])),
            severity=row["severity"],
            summary=str(row["summary"]),
            root_cause_hypotheses=[
                RootCauseHypothesis.model_validate(item)
                for item in (row.get("root_cause_hypotheses") or [])
            ],
            recommended_actions=[
                RecommendedAction.model_validate(item)
                for item in (row.get("recommended_actions") or [])
            ],
            recalled_memories=[
                RecalledMemoryItem.model_validate(item)
                for item in (row.get("recalled_memories") or [])
            ],
            evidence_references=[
                EvidenceReference.model_validate(item)
                for item in (row.get("evidence_references") or [])
            ],
            memory_enabled=bool(row.get("memory_enabled", True)),
            analysis_status=row["analysis_status"],
            warnings=list(row.get("warnings") or []),
            model_used=row.get("model_used"),
            created_at=row["created_at"],
        )

    @staticmethod
    def _feedback_from_row(row: dict[str, Any]) -> FeedbackRecordItem:
        return FeedbackRecordItem(
            feedback_id=UUID(str(row["id"])),
            analysis_id=UUID(str(row["analysis_id"])) if row.get("analysis_id") else None,
            outcome=row["outcome"],
            confirmed_root_cause=row.get("confirmed_root_cause"),
            successful_fix=row.get("successful_fix"),
            failed_fixes=list(row.get("failed_fixes") or []),
            recommendation_helpful=row.get("recommendation_helpful"),
            engineer_notes=row.get("engineer_notes"),
            retained_in_memory=bool(row.get("retained_in_memory", False)),
            created_at=row["created_at"],
        )

    def is_org_member(self, user_id: UUID, organization_id: UUID) -> bool:
        try:
            res = (
                self._get_client()
                .table("organization_members")
                .select("id")
                .eq("user_id", str(user_id))
                .eq("organization_id", str(organization_id))
                .limit(1)
                .execute()
            )
            return bool(res.data)
        except AppError:
            raise
        except Exception as exc:
            raise AppError(503, "DATABASE_ERROR", "Failed to verify organization membership.") from exc

    def get_user_organization_ids(self, user_id: UUID) -> list[UUID]:
        try:
            res = (
                self._get_client()
                .table("organization_members")
                .select("organization_id")
                .eq("user_id", str(user_id))
                .execute()
            )
            return [UUID(str(row["organization_id"])) for row in (res.data or [])]
        except AppError:
            raise
        except Exception as exc:
            raise AppError(503, "DATABASE_ERROR", "Failed to load user organizations.") from exc

    def create_incident(self, user_id: UUID, payload: IncidentCreateRequest) -> IncidentResponse:
        insert_payload: dict[str, Any] = {
            "organization_id": str(payload.organization_id),
            "created_by": str(user_id),
            "title": payload.title,
            "service_name": payload.service_name,
            "environment": str(payload.environment),
            "description": payload.description,
            "error_logs": payload.error_logs,
            "reported_severity": str(payload.reported_severity) if payload.reported_severity else None,
            "status": IncidentStatus.OPEN.value,
            "metadata": payload.metadata,
        }
        try:
            res = self._get_client().table("incidents").insert(insert_payload).execute()
            if not res.data:
                raise AppError(503, "DATABASE_ERROR", "Incident creation returned no record.")
            return self._incident_from_row(res.data[0])
        except AppError:
            raise
        except Exception as exc:
            raise AppError(503, "DATABASE_ERROR", "Failed to persist incident.") from exc

    def get_incident(self, incident_id: UUID) -> IncidentResponse | None:
        try:
            res = (
                self._get_client()
                .table("incidents")
                .select("*")
                .eq("id", str(incident_id))
                .limit(1)
                .execute()
            )
            if not res.data:
                return None
            return self._incident_from_row(res.data[0])
        except AppError:
            raise
        except Exception as exc:
            raise AppError(503, "DATABASE_ERROR", "Failed to retrieve incident.") from exc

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
        if not organization_ids:
            return [], 0
        try:
            query = (
                self._get_client()
                .table("incidents")
                .select("*", count="exact")
                .in_("organization_id", [str(org_id) for org_id in organization_ids])
            )
            if service_name:
                query = query.eq("service_name", service_name)
            if status:
                query = query.eq("status", status)
            res = query.order("created_at", desc=True).execute()
            rows = [self._incident_from_row(row) for row in (res.data or [])]
            if severity:
                rows = [
                    inc
                    for inc in rows
                    if str(inc.classified_severity or inc.reported_severity or Severity.MEDIUM.value)
                    == severity
                ]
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
        except AppError:
            raise
        except Exception as exc:
            raise AppError(503, "DATABASE_ERROR", "Failed to list incidents.") from exc

    def update_incident_after_analysis(
        self,
        incident_id: UUID,
        *,
        classified_severity: str,
        new_status: str | None = None,
    ) -> IncidentResponse | None:
        update_data: dict[str, Any] = {
            "classified_severity": classified_severity,
            "updated_at": utc_now().isoformat(),
        }
        if new_status:
            update_data["status"] = new_status
        try:
            res = (
                self._get_client()
                .table("incidents")
                .update(update_data)
                .eq("id", str(incident_id))
                .execute()
            )
            if not res.data:
                return None
            return self._incident_from_row(res.data[0])
        except AppError:
            raise
        except Exception as exc:
            raise AppError(503, "DATABASE_ERROR", "Failed to update incident severity.") from exc

    def update_incident_status(self, incident_id: UUID, status: str) -> IncidentResponse | None:
        try:
            res = (
                self._get_client()
                .table("incidents")
                .update({"status": status, "updated_at": utc_now().isoformat()})
                .eq("id", str(incident_id))
                .execute()
            )
            if not res.data:
                return None
            return self._incident_from_row(res.data[0])
        except AppError:
            raise
        except Exception as exc:
            raise AppError(503, "DATABASE_ERROR", "Failed to update incident status.") from exc

    def save_analysis(self, organization_id: UUID, analysis: AnalysisResponse) -> AnalysisResponse:
        row_payload = {
            "id": str(analysis.analysis_id),
            "incident_id": str(analysis.incident_id),
            "organization_id": str(organization_id),
            "severity": str(analysis.severity),
            "summary": analysis.summary,
            "root_cause_hypotheses": [
                item.model_dump(mode="json") for item in analysis.root_cause_hypotheses
            ],
            "recommended_actions": [
                item.model_dump(mode="json") for item in analysis.recommended_actions
            ],
            "recalled_memories": [
                item.model_dump(mode="json") for item in analysis.recalled_memories
            ],
            "evidence_references": [
                item.model_dump(mode="json") for item in analysis.evidence_references
            ],
            "memory_enabled": analysis.memory_enabled,
            "analysis_status": str(analysis.analysis_status),
            "warnings": analysis.warnings,
            "model_used": analysis.model_used,
            "created_at": analysis.created_at.isoformat()
            if isinstance(analysis.created_at, datetime)
            else str(analysis.created_at),
        }
        try:
            res = self._get_client().table("incident_analyses").insert(row_payload).execute()
            if not res.data:
                return analysis
            return self._analysis_from_row(res.data[0])
        except AppError:
            raise
        except Exception as exc:
            raise AppError(503, "DATABASE_ERROR", "Failed to persist incident analysis.") from exc

    def get_latest_analysis(self, incident_id: UUID) -> AnalysisResponse | None:
        try:
            non_failed_res = (
                self._get_client()
                .table("incident_analyses")
                .select("*")
                .eq("incident_id", str(incident_id))
                .neq("analysis_status", "failed")
                .order("created_at", desc=True)
                .limit(1)
                .execute()
            )
            if non_failed_res.data:
                return self._analysis_from_row(non_failed_res.data[0])

            fallback_res = (
                self._get_client()
                .table("incident_analyses")
                .select("*")
                .eq("incident_id", str(incident_id))
                .order("created_at", desc=True)
                .limit(1)
                .execute()
            )
            if not fallback_res.data:
                return None
            return self._analysis_from_row(fallback_res.data[0])
        except AppError:
            raise
        except Exception as exc:
            raise AppError(503, "DATABASE_ERROR", "Failed to retrieve incident analysis.") from exc

    def get_analysis(self, analysis_id: UUID) -> AnalysisResponse | None:
        try:
            res = (
                self._get_client()
                .table("incident_analyses")
                .select("*")
                .eq("id", str(analysis_id))
                .limit(1)
                .execute()
            )
            if not res.data:
                return None
            return self._analysis_from_row(res.data[0])
        except AppError:
            raise
        except Exception as exc:
            raise AppError(503, "DATABASE_ERROR", "Failed to retrieve analysis.") from exc

    def save_feedback(
        self,
        *,
        organization_id: UUID,
        incident_id: UUID,
        user_id: UUID,
        payload: FeedbackCreateRequest,
        retained_in_memory: bool,
    ) -> FeedbackRecordItem:
        row_payload = {
            "incident_id": str(incident_id),
            "analysis_id": str(payload.analysis_id) if payload.analysis_id else None,
            "organization_id": str(organization_id),
            "submitted_by": str(user_id),
            "outcome": str(payload.outcome),
            "confirmed_root_cause": payload.confirmed_root_cause,
            "successful_fix": payload.successful_fix,
            "failed_fixes": payload.failed_fixes,
            "recommendation_helpful": payload.recommendation_helpful,
            "engineer_notes": payload.engineer_notes,
            "retained_in_memory": retained_in_memory,
        }
        try:
            res = self._get_client().table("incident_feedback").insert(row_payload).execute()
            if not res.data:
                raise AppError(503, "DATABASE_ERROR", "Feedback submission returned no record.")
            return self._feedback_from_row(res.data[0])
        except AppError:
            raise
        except Exception as exc:
            raise AppError(503, "DATABASE_ERROR", "Failed to save engineer feedback.") from exc

    def list_feedback_for_incident(self, incident_id: UUID) -> list[FeedbackRecordItem]:
        try:
            res = (
                self._get_client()
                .table("incident_feedback")
                .select("*")
                .eq("incident_id", str(incident_id))
                .order("created_at", desc=False)
                .execute()
            )
            return [self._feedback_from_row(row) for row in (res.data or [])]
        except AppError:
            raise
        except Exception as exc:
            raise AppError(503, "DATABASE_ERROR", "Failed to list feedback history.") from exc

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
        row_payload = {
            "organization_id": str(organization_id),
            "incident_id": str(incident_id),
            "feedback_id": str(feedback_id) if feedback_id else None,
            "bank_id": bank_id,
            "operation": operation,
            "hindsight_document_id": hindsight_document_id,
            "verified": verified,
            "summary": summary,
            "metadata": metadata or {},
        }
        try:
            res = self._get_client().table("memory_references").insert(row_payload).execute()
            if not res.data:
                raise AppError(503, "DATABASE_ERROR", "Memory reference write returned no record.")
            row = res.data[0]
            return MemoryReferenceItem(
                memory_reference_id=UUID(str(row["id"])),
                operation=MemoryOperation(row["operation"]),
                hindsight_document_id=row.get("hindsight_document_id"),
                verified=bool(row.get("verified", False)),
                summary=row.get("summary"),
                created_at=row["created_at"],
            )
        except AppError:
            raise
        except Exception as exc:
            raise AppError(503, "DATABASE_ERROR", "Failed to save memory reference.") from exc

    def list_memory_references(self, incident_id: UUID) -> list[MemoryReferenceItem]:
        try:
            res = (
                self._get_client()
                .table("memory_references")
                .select("*")
                .eq("incident_id", str(incident_id))
                .order("created_at", desc=False)
                .execute()
            )
            return [
                MemoryReferenceItem(
                    memory_reference_id=UUID(str(row["id"])),
                    operation=MemoryOperation(row["operation"]),
                    hindsight_document_id=row.get("hindsight_document_id"),
                    verified=bool(row.get("verified", False)),
                    summary=row.get("summary"),
                    created_at=row["created_at"],
                )
                for row in (res.data or [])
            ]
        except AppError:
            raise
        except Exception as exc:
            raise AppError(503, "DATABASE_ERROR", "Failed to list memory references.") from exc

    def get_metrics(self, organization_id: UUID) -> MetricsResponse:
        try:
            client = self._get_client()
            inc_res = (
                client.table("incidents")
                .select("status,reported_severity,classified_severity")
                .eq("organization_id", str(organization_id))
                .execute()
            )
            incidents = inc_res.data or []
            resolved_count = sum(1 for row in incidents if row.get("status") == "resolved")
            counts = {"critical": 0, "high": 0, "medium": 0, "low": 0}
            for row in incidents:
                sev = row.get("reported_severity") or row.get("classified_severity")
                if sev in counts:
                    counts[sev] += 1

            mem_res = (
                client.table("memory_references")
                .select("id")
                .eq("organization_id", str(organization_id))
                .eq("operation", "retain")
                .eq("verified", True)
                .execute()
            )
            verified_retained = len(mem_res.data or [])

            fb_res = (
                client.table("incident_feedback")
                .select("recommendation_helpful")
                .eq("organization_id", str(organization_id))
                .execute()
            )
            feedback_rows = fb_res.data or []
            helpful_count = sum(
                1 for row in feedback_rows if row.get("recommendation_helpful") is True
            )

            return MetricsResponse(
                organization_id=organization_id,
                total_incidents=len(incidents),
                resolved_incidents=resolved_count,
                verified_memories_retained=verified_retained,
                severity_breakdown=SeverityBreakdown(**counts),
                helpful_feedback_count=helpful_count,
                total_feedback_count=len(feedback_rows),
                generated_at=utc_now(),
            )
        except AppError:
            raise
        except Exception as exc:
            raise AppError(503, "DATABASE_ERROR", "Failed to compute organization metrics.") from exc
