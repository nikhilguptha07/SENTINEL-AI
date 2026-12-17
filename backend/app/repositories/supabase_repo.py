"""Supabase PostgreSQL repository implementing ``IncidentRepository`` with strict tenant isolation."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

from backend.app.core.config import Settings
from backend.app.core.errors import AppError
from backend.app.core.sanitization import redact_secrets
from backend.app.schemas.analysis import (
    AnalysisResponse,
    EvidenceReference,
    RecalledMemoryItem,
    RecommendedAction,
    RootCauseHypothesis,
)
from backend.app.schemas.common import (
    IncidentStatus,
    MemoryOperation,
    OrgRole,
    RetentionJobStatus,
    Severity,
    utc_now,
)
from backend.app.schemas.feedback import (
    FeedbackCreateRequest,
    FeedbackRecordItem,
    FeedbackRetentionJob,
)
from backend.app.schemas.incidents import IncidentCreateRequest, IncidentListItem, IncidentResponse
from backend.app.schemas.memories import MemoryReferenceItem, MetricsResponse, SeverityBreakdown


class SupabaseIncidentRepository:
    """Repository backed by Supabase PostgREST tables defined in ``database/migrations/``.

    Every operation requires a verified ``user_id`` and validates organization membership
    server-side before executing reads or writes. Note: ``create_incident`` performs
    membership validation and INSERT as separate PostgREST HTTP requests until the
    proposed atomic ``auth.uid()`` RPC is approved and added by the database owner.
    """

    def __init__(self, settings: Settings, client: Any | None = None) -> None:
        self._settings = settings
        self._client = client

    def _get_client(self) -> Any:
        if self._client is not None:
            return self._client
        url = (self._settings.supabase_url or "").strip()
        service_key = (self._settings.supabase_service_role_key or "").strip()
        if (
            not url
            or "your-project-ref" in url
            or not service_key
            or "your_supabase_service_role_key" in service_key
        ):
            raise AppError(
                status_code=503,
                code="DATABASE_NOT_CONFIGURED",
                message=(
                    "Supabase backend persistence requires SUPABASE_URL and "
                    "SUPABASE_SERVICE_ROLE_KEY."
                ),
            )
        from supabase import create_client

        self._client = create_client(url, service_key)
        return self._client

    def _require_org_member(self, user_id: UUID | None, organization_id: UUID) -> None:
        if user_id is None or not self.is_org_member(user_id, organization_id):
            raise AppError(
                status_code=403,
                code="FORBIDDEN",
                message="You do not have access to this organization.",
            )

    def _resolve_authorized_org_ids(
        self,
        *,
        user_id: UUID | None,
        organization_id: UUID | None,
    ) -> list[str]:
        """Require verified user identity; organization_id alone never authorizes access."""
        if user_id is None:
            raise AppError(
                status_code=403,
                code="FORBIDDEN",
                message="Verified user identity is required for database operations.",
            )
        if organization_id is not None:
            self._require_org_member(user_id, organization_id)
            return [str(organization_id)]
        return [str(org_id) for org_id in self.get_user_organization_ids(user_id)]

    def _assert_incident_in_org(
        self,
        incident_id: UUID,
        organization_id: UUID,
        *,
        user_id: UUID,
    ) -> None:
        incident = self.get_incident(
            incident_id,
            user_id=user_id,
            organization_id=organization_id,
        )
        if incident is None:
            raise AppError(
                status_code=404,
                code="NOT_FOUND",
                message="Incident not found in target organization.",
            )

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

    @staticmethod
    def _retention_job_from_row(row: dict[str, Any]) -> FeedbackRetentionJob:
        return FeedbackRetentionJob(
            job_id=UUID(str(row["id"])),
            organization_id=UUID(str(row["organization_id"])),
            incident_id=UUID(str(row["incident_id"])),
            feedback_id=UUID(str(row["feedback_id"])),
            idempotency_key=str(row["idempotency_key"]),
            hindsight_document_id=str(row["hindsight_document_id"]),
            status=row["status"],
            claim_token=row.get("claim_token"),
            claimed_by_worker=row.get("claimed_by_worker"),
            lease_expires_at=row.get("lease_expires_at"),
            attempt_count=int(row.get("attempt_count", 0)),
            last_error=row.get("last_error"),
            memory_reference_id=row.get("memory_reference_id"),
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    def is_org_member(self, user_id: UUID, organization_id: UUID) -> bool:
        return self.get_org_member_role(user_id, organization_id) is not None

    def get_org_member_role(self, user_id: UUID, organization_id: UUID) -> str | None:
        if user_id is None:
            return None
        try:
            res = (
                self._get_client()
                .table("organization_members")
                .select("role")
                .eq("user_id", str(user_id))
                .eq("organization_id", str(organization_id))
                .limit(1)
                .execute()
            )
            if not res.data:
                return None
            raw_role = res.data[0].get("role")
            try:
                return OrgRole(str(raw_role)).value
            except ValueError:
                return None
        except AppError:
            raise
        except Exception as exc:
            raise AppError(503, "DATABASE_ERROR", "Failed to verify organization membership.") from exc

    def get_user_organization_ids(self, user_id: UUID) -> list[UUID]:
        if user_id is None:
            raise AppError(403, "FORBIDDEN", "Verified user identity is required.")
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
        """Verify membership and insert incident (two PostgREST requests, not atomic)."""
        self._require_org_member(user_id, payload.organization_id)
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

    def get_incident(
        self,
        incident_id: UUID,
        *,
        user_id: UUID,
        organization_id: UUID | None = None,
    ) -> IncidentResponse | None:
        org_ids = self._resolve_authorized_org_ids(
            user_id=user_id,
            organization_id=organization_id,
        )
        if not org_ids:
            return None
        try:
            res = (
                self._get_client()
                .table("incidents")
                .select("*")
                .eq("id", str(incident_id))
                .in_("organization_id", org_ids)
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

    @staticmethod
    def _build_severity_or_filter(severity: str) -> str:
        """Build PostgREST OR filter matching ``COALESCE(classified_severity, reported_severity, 'medium')``."""
        if severity not in {"critical", "high", "medium", "low"}:
            raise AppError(422, "VALIDATION_ERROR", "Invalid severity filter value.")
        if severity == Severity.MEDIUM.value:
            return (
                "classified_severity.eq.medium,"
                "and(classified_severity.is.null,reported_severity.eq.medium),"
                "and(classified_severity.is.null,reported_severity.is.null)"
            )
        return (
            f"classified_severity.eq.{severity},"
            f"and(classified_severity.is.null,reported_severity.eq.{severity})"
        )

    def list_incidents(
        self,
        *,
        user_id: UUID,
        organization_ids: list[UUID],
        service_name: str | None = None,
        status: str | None = None,
        severity: str | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[IncidentListItem], int]:
        if user_id is None:
            raise AppError(403, "FORBIDDEN", "Verified user identity is required.")
        for org_id in organization_ids:
            self._require_org_member(user_id, org_id)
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
            if severity:
                query = query.or_(self._build_severity_or_filter(severity))

            res = (
                query.order("created_at", desc=True)
                .range(offset, offset + limit - 1)
                .execute()
            )
            rows = [self._incident_from_row(row) for row in (res.data or [])]
            res_count = getattr(res, "count", None)
            total = int(res_count) if res_count is not None else len(rows)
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
                for inc in rows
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
        user_id: UUID,
        organization_id: UUID,
        classified_severity: str,
        new_status: str | None = None,
    ) -> IncidentResponse | None:
        self._require_org_member(user_id, organization_id)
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
                .eq("organization_id", str(organization_id))
                .execute()
            )
            if not res.data:
                return None
            return self._incident_from_row(res.data[0])
        except AppError:
            raise
        except Exception as exc:
            raise AppError(503, "DATABASE_ERROR", "Failed to update incident severity.") from exc

    def update_incident_status(
        self,
        incident_id: UUID,
        status: str,
        *,
        user_id: UUID,
        organization_id: UUID,
    ) -> IncidentResponse | None:
        self._require_org_member(user_id, organization_id)
        try:
            res = (
                self._get_client()
                .table("incidents")
                .update({"status": status, "updated_at": utc_now().isoformat()})
                .eq("id", str(incident_id))
                .eq("organization_id", str(organization_id))
                .execute()
            )
            if not res.data:
                return None
            return self._incident_from_row(res.data[0])
        except AppError:
            raise
        except Exception as exc:
            raise AppError(503, "DATABASE_ERROR", "Failed to update incident status.") from exc

    def save_analysis(
        self,
        organization_id: UUID,
        analysis: AnalysisResponse,
        *,
        user_id: UUID,
    ) -> AnalysisResponse:
        self._require_org_member(user_id, organization_id)
        self._assert_incident_in_org(
            analysis.incident_id,
            organization_id,
            user_id=user_id,
        )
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

    def get_latest_analysis(
        self,
        incident_id: UUID,
        *,
        user_id: UUID,
        organization_id: UUID | None = None,
    ) -> AnalysisResponse | None:
        org_ids = self._resolve_authorized_org_ids(
            user_id=user_id,
            organization_id=organization_id,
        )
        if not org_ids:
            return None
        try:
            non_failed_res = (
                self._get_client()
                .table("incident_analyses")
                .select("*")
                .eq("incident_id", str(incident_id))
                .in_("organization_id", org_ids)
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
                .in_("organization_id", org_ids)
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

    def get_analysis(
        self,
        analysis_id: UUID,
        *,
        user_id: UUID,
        organization_id: UUID | None = None,
    ) -> AnalysisResponse | None:
        org_ids = self._resolve_authorized_org_ids(
            user_id=user_id,
            organization_id=organization_id,
        )
        if not org_ids:
            return None
        try:
            res = (
                self._get_client()
                .table("incident_analyses")
                .select("*")
                .eq("id", str(analysis_id))
                .in_("organization_id", org_ids)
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
        self._require_org_member(user_id, organization_id)
        self._assert_incident_in_org(incident_id, organization_id, user_id=user_id)
        if payload.analysis_id is not None:
            linked = self.get_analysis(
                payload.analysis_id,
                user_id=user_id,
                organization_id=organization_id,
            )
            if linked is None or linked.incident_id != incident_id:
                raise AppError(
                    status_code=404,
                    code="NOT_FOUND",
                    message="Referenced analysis was not found for this incident.",
                )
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

    def mark_feedback_memory_retained(
        self,
        feedback_id: UUID,
        *,
        organization_id: UUID,
        user_id: UUID,
    ) -> FeedbackRecordItem | None:
        self._require_org_member(user_id, organization_id)
        try:
            res = (
                self._get_client()
                .table("incident_feedback")
                .update({"retained_in_memory": True})
                .eq("id", str(feedback_id))
                .eq("organization_id", str(organization_id))
                .execute()
            )
            if not res.data:
                return None
            return self._feedback_from_row(res.data[0])
        except AppError:
            raise
        except Exception as exc:
            raise AppError(
                503,
                "DATABASE_ERROR",
                "Failed to reconcile feedback memory retention status.",
            ) from exc

    def list_feedback_for_incident(
        self,
        incident_id: UUID,
        *,
        user_id: UUID,
        organization_id: UUID | None = None,
    ) -> list[FeedbackRecordItem]:
        org_ids = self._resolve_authorized_org_ids(
            user_id=user_id,
            organization_id=organization_id,
        )
        if not org_ids:
            return []
        try:
            res = (
                self._get_client()
                .table("incident_feedback")
                .select("*")
                .eq("incident_id", str(incident_id))
                .in_("organization_id", org_ids)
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
        user_id: UUID,
        feedback_id: UUID | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> MemoryReferenceItem:
        self._require_org_member(user_id, organization_id)
        self._assert_incident_in_org(incident_id, organization_id, user_id=user_id)
        if feedback_id is not None:
            fb_res = (
                self._get_client()
                .table("incident_feedback")
                .select("id")
                .eq("id", str(feedback_id))
                .eq("incident_id", str(incident_id))
                .eq("organization_id", str(organization_id))
                .limit(1)
                .execute()
            )
            if not fb_res.data:
                raise AppError(
                    status_code=404,
                    code="NOT_FOUND",
                    message="Feedback record not found in target incident/organization.",
                )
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
                feedback_id=UUID(str(row["feedback_id"])) if row.get("feedback_id") else None,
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

    def list_memory_references(
        self,
        incident_id: UUID,
        *,
        user_id: UUID,
        organization_id: UUID | None = None,
    ) -> list[MemoryReferenceItem]:
        org_ids = self._resolve_authorized_org_ids(
            user_id=user_id,
            organization_id=organization_id,
        )
        if not org_ids:
            return []
        try:
            res = (
                self._get_client()
                .table("memory_references")
                .select("*")
                .eq("incident_id", str(incident_id))
                .in_("organization_id", org_ids)
                .order("created_at", desc=False)
                .execute()
            )
            return [
                MemoryReferenceItem(
                    memory_reference_id=UUID(str(row["id"])),
                    feedback_id=UUID(str(row["feedback_id"])) if row.get("feedback_id") else None,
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

    @staticmethod
    def _is_unique_violation_error(exc: Exception) -> bool:
        """Return True only when ``exc`` indicates a PostgreSQL 23505 unique violation."""
        candidates: list[Any] = [exc]
        orig = getattr(exc, "orig", None)
        if orig is not None:
            candidates.append(orig)
        args = getattr(exc, "args", ())
        if isinstance(args, tuple) and args and isinstance(args[0], dict):
            candidates.append(args[0])

        for candidate in candidates:
            if isinstance(candidate, dict):
                code = candidate.get("code") or candidate.get("pgcode")
            else:
                code = getattr(candidate, "code", None) or getattr(candidate, "pgcode", None)
            if str(code or "").strip() == "23505":
                return True

        combined = " ".join(
            part
            for part in (
                str(exc),
                str(getattr(exc, "message", "") or ""),
                str(getattr(exc, "details", "") or ""),
            )
            if part
        ).lower()
        return (
            "duplicate key value violates unique constraint" in combined
            or "unique constraint" in combined
        )

    def _fetch_retention_job(
        self,
        *,
        client: Any,
        organization_id: UUID,
        idempotency_key: str | None = None,
        feedback_id: UUID | None = None,
    ) -> FeedbackRetentionJob | None:
        query = (
            client.table("feedback_retention_jobs")
            .select("*")
            .eq("organization_id", str(organization_id))
        )
        if idempotency_key is not None:
            query = query.eq("idempotency_key", idempotency_key)
        if feedback_id is not None:
            query = query.eq("feedback_id", str(feedback_id))
        res = query.limit(1).execute()
        if not res.data:
            return None
        return self._retention_job_from_row(res.data[0])

    def _claim_existing_retention_job(
        self,
        *,
        client: Any,
        job: FeedbackRetentionJob,
        organization_id: UUID,
        feedback_id: UUID,
        idempotency_key: str,
        worker_id: str,
        lease_until: str,
        now_iso: str,
        current_time: datetime,
    ) -> tuple[FeedbackRetentionJob, str | None]:
        if job.feedback_id != feedback_id:
            raise AppError(409, "CONFLICT", "Idempotency key belongs to a different feedback.")
        if job.idempotency_key != idempotency_key:
            raise AppError(
                409,
                "CONFLICT",
                "Feedback already has a retention job with a different idempotency key.",
            )
        if job.status == RetentionJobStatus.COMPLETED.value:
            return job, None
        if (
            job.status == RetentionJobStatus.CLAIMED.value
            and job.lease_expires_at is not None
            and job.lease_expires_at > current_time
        ):
            return job, None

        claim_token = f"claim_{uuid4().hex}"
        cas_query = (
            client.table("feedback_retention_jobs")
            .update(
                {
                    "status": RetentionJobStatus.CLAIMED.value,
                    "claim_token": claim_token,
                    "claimed_by_worker": worker_id,
                    "lease_expires_at": lease_until,
                    "attempt_count": job.attempt_count + 1,
                    "updated_at": now_iso,
                }
            )
            .eq("id", str(job.job_id))
            .eq("organization_id", str(organization_id))
            .eq("status", str(job.status))
        )
        if job.claim_token is not None:
            cas_query = cas_query.eq("claim_token", job.claim_token)
        updated_res = cas_query.execute()
        if not updated_res.data:
            latest_job = self._fetch_retention_job(
                client=client,
                organization_id=organization_id,
                idempotency_key=idempotency_key,
            )
            return (latest_job or job), None
        return self._retention_job_from_row(updated_res.data[0]), claim_token

    def claim_feedback_retention_job(
        self,
        *,
        organization_id: UUID,
        incident_id: UUID,
        feedback_id: UUID,
        user_id: UUID,
        idempotency_key: str,
        hindsight_document_id: str,
        worker_id: str,
        lease_seconds: int = 30,
        now: datetime | None = None,
    ) -> tuple[FeedbackRetentionJob, str | None]:
        """Claim or create a retention job in ``feedback_retention_jobs`` using CAS fencing."""
        self._require_org_member(user_id, organization_id)
        self._assert_incident_in_org(incident_id, organization_id, user_id=user_id)
        current_time = now or utc_now()
        lease_until = (current_time + timedelta(seconds=lease_seconds)).isoformat()
        now_iso = current_time.isoformat()
        client = self._get_client()

        try:
            fb_res = (
                client.table("incident_feedback")
                .select("id")
                .eq("id", str(feedback_id))
                .eq("incident_id", str(incident_id))
                .eq("organization_id", str(organization_id))
                .limit(1)
                .execute()
            )
            if not fb_res.data:
                raise AppError(404, "NOT_FOUND", "Feedback record not found for incident.")

            existing_job = self._fetch_retention_job(
                client=client,
                organization_id=organization_id,
                idempotency_key=idempotency_key,
            )
            if existing_job is not None:
                return self._claim_existing_retention_job(
                    client=client,
                    job=existing_job,
                    organization_id=organization_id,
                    feedback_id=feedback_id,
                    idempotency_key=idempotency_key,
                    worker_id=worker_id,
                    lease_until=lease_until,
                    now_iso=now_iso,
                    current_time=current_time,
                )

            claim_token = f"claim_{uuid4().hex}"
            try:
                insert_res = (
                    client.table("feedback_retention_jobs")
                    .insert(
                        {
                            "organization_id": str(organization_id),
                            "incident_id": str(incident_id),
                            "feedback_id": str(feedback_id),
                            "idempotency_key": idempotency_key,
                            "hindsight_document_id": hindsight_document_id,
                            "status": RetentionJobStatus.CLAIMED.value,
                            "claim_token": claim_token,
                            "claimed_by_worker": worker_id,
                            "lease_expires_at": lease_until,
                            "attempt_count": 1,
                            "created_at": now_iso,
                            "updated_at": now_iso,
                        }
                    )
                    .execute()
                )
            except Exception as insert_exc:
                if not self._is_unique_violation_error(insert_exc):
                    raise
                concurrent_job = self._fetch_retention_job(
                    client=client,
                    organization_id=organization_id,
                    idempotency_key=idempotency_key,
                )
                if concurrent_job is None:
                    concurrent_job = self._fetch_retention_job(
                        client=client,
                        organization_id=organization_id,
                        feedback_id=feedback_id,
                    )
                if concurrent_job is None:
                    raise AppError(
                        503,
                        "DATABASE_ERROR",
                        "Failed to reconcile concurrent feedback retention job.",
                    ) from insert_exc
                return self._claim_existing_retention_job(
                    client=client,
                    job=concurrent_job,
                    organization_id=organization_id,
                    feedback_id=feedback_id,
                    idempotency_key=idempotency_key,
                    worker_id=worker_id,
                    lease_until=lease_until,
                    now_iso=now_iso,
                    current_time=current_time,
                )

            if not insert_res.data:
                raise AppError(503, "DATABASE_ERROR", "Retention job insert returned no record.")
            return self._retention_job_from_row(insert_res.data[0]), claim_token
        except AppError:
            raise
        except Exception as exc:
            raise AppError(
                503,
                "DATABASE_ERROR",
                "Failed to claim feedback retention job.",
            ) from exc

    def complete_feedback_retention_job(
        self,
        *,
        job_id: UUID,
        organization_id: UUID,
        feedback_id: UUID,
        user_id: UUID,
        claim_token: str,
        hindsight_document_id: str,
        memory_reference_id: str | None,
        now: datetime | None = None,
    ) -> FeedbackRetentionJob:
        self._require_org_member(user_id, organization_id)
        current_time = now or utc_now()
        try:
            existing_res = (
                self._get_client()
                .table("feedback_retention_jobs")
                .select("*")
                .eq("id", str(job_id))
                .eq("organization_id", str(organization_id))
                .eq("feedback_id", str(feedback_id))
                .limit(1)
                .execute()
            )
            if not existing_res.data:
                raise AppError(404, "NOT_FOUND", "Retention job not found.")
            job = self._retention_job_from_row(existing_res.data[0])
            if (
                job.status != RetentionJobStatus.CLAIMED.value
                or job.claim_token != claim_token
                or job.lease_expires_at is None
                or job.lease_expires_at <= current_time
            ):
                raise AppError(
                    409,
                    "STALE_WORKER_CLAIM",
                    "Retention job lease expired or was claimed by another worker.",
                )

            res = (
                self._get_client()
                .table("feedback_retention_jobs")
                .update(
                    {
                        "status": RetentionJobStatus.COMPLETED.value,
                        "claim_token": None,
                        "lease_expires_at": None,
                        "hindsight_document_id": hindsight_document_id,
                        "memory_reference_id": memory_reference_id,
                        "last_error": None,
                        "updated_at": current_time.isoformat(),
                    }
                )
                .eq("id", str(job_id))
                .eq("organization_id", str(organization_id))
                .eq("feedback_id", str(feedback_id))
                .eq("status", RetentionJobStatus.CLAIMED.value)
                .eq("claim_token", claim_token)
                .gt("lease_expires_at", current_time.isoformat())
                .execute()
            )
            if not res.data:
                raise AppError(
                    409,
                    "STALE_WORKER_CLAIM",
                    "Retention job lease expired or was claimed by another worker.",
                )
            return self._retention_job_from_row(res.data[0])
        except AppError:
            raise
        except Exception as exc:
            raise AppError(503, "DATABASE_ERROR", "Failed to complete retention job.") from exc

    def fail_feedback_retention_job(
        self,
        *,
        job_id: UUID,
        organization_id: UUID,
        feedback_id: UUID,
        user_id: UUID,
        claim_token: str,
        error_message: str,
    ) -> FeedbackRetentionJob:
        self._require_org_member(user_id, organization_id)
        try:
            res = (
                self._get_client()
                .table("feedback_retention_jobs")
                .update(
                    {
                        "status": RetentionJobStatus.RETRY_PENDING.value,
                        "claim_token": None,
                        "lease_expires_at": None,
                        "last_error": redact_secrets(error_message)[:500],
                        "updated_at": utc_now().isoformat(),
                    }
                )
                .eq("id", str(job_id))
                .eq("organization_id", str(organization_id))
                .eq("feedback_id", str(feedback_id))
                .eq("status", RetentionJobStatus.CLAIMED.value)
                .eq("claim_token", claim_token)
                .execute()
            )
            if not res.data:
                raise AppError(
                    409,
                    "STALE_WORKER_CLAIM",
                    "Retention job claim is no longer active.",
                )
            return self._retention_job_from_row(res.data[0])
        except AppError:
            raise
        except Exception as exc:
            raise AppError(503, "DATABASE_ERROR", "Failed to record retryable job failure.") from exc

    def get_feedback_retention_job(
        self,
        *,
        organization_id: UUID,
        feedback_id: UUID,
        user_id: UUID,
    ) -> FeedbackRetentionJob | None:
        self._require_org_member(user_id, organization_id)
        try:
            res = (
                self._get_client()
                .table("feedback_retention_jobs")
                .select("*")
                .eq("organization_id", str(organization_id))
                .eq("feedback_id", str(feedback_id))
                .limit(1)
                .execute()
            )
            if not res.data:
                return None
            return self._retention_job_from_row(res.data[0])
        except AppError:
            raise
        except Exception as exc:
            raise AppError(503, "DATABASE_ERROR", "Failed to load feedback retention job.") from exc

    def get_metrics(
        self,
        organization_id: UUID,
        *,
        user_id: UUID,
    ) -> MetricsResponse:
        self._require_org_member(user_id, organization_id)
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
                sev = row.get("classified_severity") or row.get("reported_severity")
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
