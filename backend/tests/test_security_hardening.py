"""Security regression tests for strict tenant auth, DB retention jobs, pagination, and auth hardening."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

import httpx
import pytest

from backend.app.api.deps import require_org_role
from backend.app.core.config import Settings
from backend.app.core.errors import AppError
from backend.app.core.security import AuthenticatedUser, SupabaseAuthVerifier
from backend.app.repositories.memory_repo import InMemoryIncidentRepository
from backend.app.repositories.supabase_repo import SupabaseIncidentRepository
from backend.app.schemas.analysis import AnalysisResponse
from backend.app.schemas.common import (
    AnalysisStatus,
    Environment,
    FeedbackOutcome,
    OrgRole,
    RetentionJobStatus,
    Severity,
    utc_now,
)
from backend.app.schemas.feedback import FeedbackCreateRequest
from backend.app.schemas.incidents import IncidentCreateRequest
from backend.app.services.groq_service import GroqIncidentAnalyzer
from backend.app.services.incident_agent import (
    IncidentAgentService,
    build_feedback_document_id,
    build_feedback_idempotency_key,
)
from backend.app.services.memory_adapter import MockMemoryAdapter
from backend.tests.conftest import FakeGroqSDKClient
from backend.tests.test_supabase_and_edge_cases import FakeSupabaseClient
from memory import MemoryOperationStatus, RetainResult


def test_supabase_config_requires_service_role_for_db_and_anon_for_auth() -> None:
    anon_only = Settings(
        SUPABASE_URL="https://demo-project.supabase.co",
        SUPABASE_ANON_KEY="real-looking-anon-key",
        SUPABASE_SERVICE_ROLE_KEY="",
    )
    assert anon_only.supabase_auth_configured is True
    assert anon_only.supabase_configured is False

    repo = SupabaseIncidentRepository(settings=anon_only)
    with pytest.raises(AppError) as exc:
        repo._get_client()
    assert exc.value.status_code == 503
    assert exc.value.code == "DATABASE_NOT_CONFIGURED"

    service_only = Settings(
        SUPABASE_URL="https://demo-project.supabase.co",
        SUPABASE_ANON_KEY="",
        SUPABASE_SERVICE_ROLE_KEY="service-role-key",
    )
    assert service_only.supabase_auth_configured is False
    assert service_only.supabase_configured is True


def test_supabase_repository_blocks_missing_user_and_cross_org_direct_calls(
    org_id: UUID,
    other_org_id: UUID,
    user_id: UUID,
) -> None:
    other_user = uuid4()
    fake_supa = FakeSupabaseClient()
    fake_supa.tables["organization_members"] = [
        {"id": str(uuid4()), "organization_id": str(org_id), "user_id": str(user_id), "role": "member"},
        {"id": str(uuid4()), "organization_id": str(other_org_id), "user_id": str(other_user), "role": "member"},
    ]
    repo = SupabaseIncidentRepository(
        settings=Settings(
            SUPABASE_URL="https://demo-project.supabase.co",
            SUPABASE_SERVICE_ROLE_KEY="service-role-test",
        ),
        client=fake_supa,
    )

    inc = repo.create_incident(
        user_id,
        IncidentCreateRequest(
            organization_id=org_id,
            title="Org A checkout outage",
            service_name="payment-service",
            environment=Environment.PRODUCTION,
            description="Checkout returning 503 in Org A.",
            error_logs="ERROR HikariPool timeout",
            reported_severity=Severity.HIGH,
        ),
    )

    # Non-member cannot create incident in org_id
    with pytest.raises(AppError) as create_forbidden:
        repo.create_incident(
            other_user,
            IncidentCreateRequest(
                organization_id=org_id,
                title="Unauthorized create",
                service_name="payment-service",
                environment=Environment.PRODUCTION,
                description="Attempt to insert into Org A.",
                error_logs="ERROR",
            ),
        )
    assert create_forbidden.value.status_code == 403

    # organization_id WITHOUT verified user_id must ALWAYS be rejected (403)
    with pytest.raises(AppError) as no_user_exc:
        repo.get_incident(inc.incident_id, user_id=None, organization_id=org_id)  # type: ignore[arg-type]
    assert no_user_exc.value.status_code == 403

    with pytest.raises(AppError):
        repo.get_latest_analysis(inc.incident_id, user_id=None, organization_id=org_id)  # type: ignore[arg-type]
    with pytest.raises(AppError):
        repo.list_feedback_for_incident(inc.incident_id, user_id=None, organization_id=org_id)  # type: ignore[arg-type]
    with pytest.raises(AppError):
        repo.list_memory_references(inc.incident_id, user_id=None, organization_id=org_id)  # type: ignore[arg-type]
    with pytest.raises(AppError):
        repo.get_metrics(org_id, user_id=None)  # type: ignore[arg-type]

    # Cross-org user reads and writes are denied (403)
    with pytest.raises(AppError) as cross_get:
        repo.get_incident(inc.incident_id, user_id=other_user, organization_id=org_id)
    assert cross_get.value.status_code == 403
    assert repo.get_incident(inc.incident_id, user_id=other_user) is None

    with pytest.raises(AppError) as cross_update:
        repo.update_incident_status(
            inc.incident_id,
            "resolved",
            user_id=other_user,
            organization_id=org_id,
        )
    assert cross_update.value.status_code == 403

    with pytest.raises(AppError) as cross_save_analysis:
        repo.save_analysis(
            other_org_id,
            AnalysisResponse(
                analysis_id=uuid4(),
                incident_id=inc.incident_id,
                severity=Severity.HIGH,
                summary="Cross-org analysis attempt",
                memory_enabled=False,
                analysis_status=AnalysisStatus.COMPLETED,
                created_at=utc_now(),
            ),
            user_id=other_user,
        )
    assert cross_save_analysis.value.status_code == 404

    with pytest.raises(AppError) as cross_feedback:
        repo.save_feedback(
            organization_id=org_id,
            incident_id=inc.incident_id,
            user_id=other_user,
            payload=FeedbackCreateRequest(outcome=FeedbackOutcome.RESOLVED),
            retained_in_memory=False,
        )
    assert cross_feedback.value.status_code == 403


def test_supabase_repository_db_side_multipage_pagination_and_filters(
    org_id: UUID,
    other_org_id: UUID,
    user_id: UUID,
) -> None:
    fake_supa = FakeSupabaseClient()
    fake_supa.tables["organization_members"] = [
        {"id": str(uuid4()), "organization_id": str(org_id), "user_id": str(user_id), "role": "member"}
    ]

    # Seed 7 matching critical incidents across org_id + 1 non-matching status + 1 other_org
    incidents_rows = []
    for idx in range(1, 8):
        incidents_rows.append(
            {
                "id": str(uuid4()),
                "organization_id": str(org_id),
                "title": f"Critical incident {idx}",
                "service_name": "payment-service",
                "environment": "production",
                "description": "Database pool saturation.",
                "error_logs": "ERROR",
                "reported_severity": "high",
                "classified_severity": "critical" if idx % 2 == 1 else None,
                "status": "open",
                "metadata": {},
                "created_at": f"2026-12-16T05:0{idx}:00Z",
                "updated_at": f"2026-12-16T05:0{idx}:00Z",
            }
        )
        # Ensure even items are reported_severity=critical when classified_severity is None
        if idx % 2 == 0:
            incidents_rows[-1]["reported_severity"] = "critical"

    # Reclassified to medium (reported critical -> must NOT match severity=critical)
    incidents_rows.append(
        {
            "id": str(uuid4()),
            "organization_id": str(org_id),
            "title": "Reclassified to medium",
            "service_name": "payment-service",
            "environment": "production",
            "description": "Reported critical, reclassified medium.",
            "error_logs": "ERROR",
            "reported_severity": "critical",
            "classified_severity": "medium",
            "status": "open",
            "metadata": {},
            "created_at": "2026-12-16T05:09:00Z",
            "updated_at": "2026-12-16T05:09:00Z",
        }
    )
    # Other org row (must NEVER leak)
    incidents_rows.append(
        {
            "id": str(uuid4()),
            "organization_id": str(other_org_id),
            "title": "Other org critical",
            "service_name": "payment-service",
            "environment": "production",
            "description": "Isolated tenant row.",
            "error_logs": "ERROR",
            "reported_severity": "critical",
            "classified_severity": "critical",
            "status": "open",
            "metadata": {},
            "created_at": "2026-12-16T05:10:00Z",
            "updated_at": "2026-12-16T05:10:00Z",
        }
    )
    fake_supa.tables["incidents"] = incidents_rows

    repo = SupabaseIncidentRepository(
        settings=Settings(
            SUPABASE_URL="https://demo-project.supabase.co",
            SUPABASE_SERVICE_ROLE_KEY="service-role-test",
        ),
        client=fake_supa,
    )

    page1, total1 = repo.list_incidents(
        user_id=user_id,
        organization_ids=[org_id],
        service_name="payment-service",
        status="open",
        severity="critical",
        limit=3,
        offset=0,
    )
    page2, total2 = repo.list_incidents(
        user_id=user_id,
        organization_ids=[org_id],
        service_name="payment-service",
        status="open",
        severity="critical",
        limit=3,
        offset=3,
    )
    page3, total3 = repo.list_incidents(
        user_id=user_id,
        organization_ids=[org_id],
        service_name="payment-service",
        status="open",
        severity="critical",
        limit=3,
        offset=6,
    )
    assert total1 == total2 == total3 == 7
    assert [i.title for i in page1] == ["Critical incident 7", "Critical incident 6", "Critical incident 5"]
    assert [i.title for i in page2] == ["Critical incident 4", "Critical incident 3", "Critical incident 2"]
    assert [i.title for i in page3] == ["Critical incident 1"]

    # Out-of-range offset preserves exact total and returns empty list
    page_oom, total_oom = repo.list_incidents(
        user_id=user_id,
        organization_ids=[org_id],
        severity="critical",
        limit=10,
        offset=50,
    )
    assert total_oom == 7
    assert page_oom == []

    # Empty result filter
    empty_items, empty_total = repo.list_incidents(
        user_id=user_id,
        organization_ids=[org_id],
        severity="low",
        limit=20,
        offset=0,
    )
    assert empty_total == 0
    assert empty_items == []


def test_supabase_auth_verifier_strict_public_anon_key_and_error_handling(
    monkeypatch: pytest.MonkeyPatch,
    user_id: UUID,
) -> None:
    original_httpx_client = httpx.Client

    def _forbid_http_calls(**_kwargs):
        raise AssertionError("HTTP request must not be made when auth config is invalid.")

    # Test B — Missing/whitespace public key fails with 503 AUTH_NOT_CONFIGURED and no HTTP call
    monkeypatch.setattr(httpx, "Client", _forbid_http_calls)
    for empty_anon in ("", "   "):
        missing_anon = SupabaseAuthVerifier(
            settings=Settings(
                SUPABASE_URL="https://demo-project.supabase.co",
                SUPABASE_ANON_KEY=empty_anon,
                SUPABASE_SERVICE_ROLE_KEY="",
            )
        )
        with pytest.raises(AppError) as exc_missing:
            missing_anon.verify_token("valid-looking-token")
        assert exc_missing.value.status_code == 503
        assert exc_missing.value.code == "AUTH_NOT_CONFIGURED"

    # Test C — Service-role key alone is rejected (no fallback, no HTTP call)
    service_role_only = SupabaseAuthVerifier(
        settings=Settings(
            SUPABASE_URL="https://demo-project.supabase.co",
            SUPABASE_ANON_KEY="",
            SUPABASE_SERVICE_ROLE_KEY="super-secret-service-role-key",
        )
    )
    with pytest.raises(AppError) as exc_service_only:
        service_role_only.verify_token("valid-looking-token")
    assert exc_service_only.value.status_code == 503
    assert exc_service_only.value.code == "AUTH_NOT_CONFIGURED"
    assert "super-secret-service-role-key" not in exc_service_only.value.message

    # Test D — Placeholder public keys rejected with 503 AUTH_NOT_CONFIGURED and no HTTP call
    for placeholder_anon in ("your_supabase_anon_key", "your_supabase_anon_key_here"):
        placeholder_verifier = SupabaseAuthVerifier(
            settings=Settings(
                SUPABASE_URL="https://demo-project.supabase.co",
                SUPABASE_ANON_KEY=placeholder_anon,
                SUPABASE_SERVICE_ROLE_KEY="super-secret-service-role-key",
            )
        )
        with pytest.raises(AppError) as exc_placeholder:
            placeholder_verifier.verify_token("valid-looking-token")
        assert exc_placeholder.value.status_code == 503
        assert exc_placeholder.value.code == "AUTH_NOT_CONFIGURED"

    # Test A — Valid public anon key works and sends anon key (never service-role key) in apikey header
    captured_headers: list[dict[str, str]] = []

    def _capture_valid_handler(request: httpx.Request) -> httpx.Response:
        captured_headers.append(dict(request.headers))
        return httpx.Response(
            status_code=200,
            json={"id": str(user_id), "email": "sre@example.com"},
        )

    monkeypatch.setattr(
        httpx,
        "Client",
        lambda **_kwargs: original_httpx_client(
            transport=httpx.MockTransport(_capture_valid_handler)
        ),
    )
    valid_both_verifier = SupabaseAuthVerifier(
        settings=Settings(
            SUPABASE_URL="https://demo-project.supabase.co",
            SUPABASE_ANON_KEY="public-anon-key",
            SUPABASE_SERVICE_ROLE_KEY="super-secret-service-role-key",
        )
    )
    auth_ok = valid_both_verifier.verify_token("valid-token")
    assert auth_ok.user_id == user_id
    assert len(captured_headers) == 1
    assert captured_headers[0].get("apikey") == "public-anon-key"
    assert captured_headers[0].get("apikey") != "super-secret-service-role-key"

    # Non-HTTPS remote URL rejected
    insecure_verifier = SupabaseAuthVerifier(
        settings=Settings(
            APP_ENV="production",
            SUPABASE_URL="http://demo-project.supabase.co",
            SUPABASE_ANON_KEY="public-anon-key",
        )
    )
    with pytest.raises(AppError) as exc_https:
        insecure_verifier.verify_token("valid-looking-token")
    assert exc_https.value.status_code == 503
    assert exc_https.value.code == "AUTH_NOT_CONFIGURED"

    valid_verifier = SupabaseAuthVerifier(
        settings=Settings(
            SUPABASE_URL="https://demo-project.supabase.co",
            SUPABASE_ANON_KEY="public-anon-key",
        )
    )
    with pytest.raises(AppError) as exc_ws:
        valid_verifier.verify_token("bad\ntoken")
    assert exc_ws.value.status_code == 401

    # Invalid token (401)
    monkeypatch.setattr(
        httpx,
        "Client",
        lambda **_kwargs: original_httpx_client(
            transport=httpx.MockTransport(
                lambda _req: httpx.Response(status_code=401, json={"msg": "Invalid JWT"})
            )
        ),
    )
    with pytest.raises(AppError) as exc_401:
        valid_verifier.verify_token("invalid-token")
    assert exc_401.value.status_code == 401

    # Banned user -> 403
    future_ban = (datetime.now(timezone.utc) + timedelta(days=7)).isoformat()
    monkeypatch.setattr(
        httpx,
        "Client",
        lambda **_kwargs: original_httpx_client(
            transport=httpx.MockTransport(
                lambda _req: httpx.Response(
                    status_code=200,
                    json={"id": str(user_id), "banned_until": future_ban},
                )
            )
        ),
    )
    with pytest.raises(AppError) as exc_banned:
        valid_verifier.verify_token("valid-token")
    assert exc_banned.value.status_code == 403

    # Malformed non-JSON / non-dict response -> 503
    monkeypatch.setattr(
        httpx,
        "Client",
        lambda **_kwargs: original_httpx_client(
            transport=httpx.MockTransport(
                lambda _req: httpx.Response(status_code=200, content=b"not-json")
            )
        ),
    )
    with pytest.raises(AppError) as exc_json:
        valid_verifier.verify_token("valid-token")
    assert exc_json.value.status_code == 503

    monkeypatch.setattr(
        httpx,
        "Client",
        lambda **_kwargs: original_httpx_client(
            transport=httpx.MockTransport(
                lambda _req: httpx.Response(status_code=200, json=["unexpected-list"])
            )
        ),
    )
    with pytest.raises(AppError) as exc_list:
        valid_verifier.verify_token("valid-token")
    assert exc_list.value.status_code == 503

    # Missing user id in response -> 401
    monkeypatch.setattr(
        httpx,
        "Client",
        lambda **_kwargs: original_httpx_client(
            transport=httpx.MockTransport(
                lambda _req: httpx.Response(status_code=200, json={"email": "sre@example.com"})
            )
        ),
    )
    with pytest.raises(AppError) as exc_no_id:
        valid_verifier.verify_token("valid-token")
    assert exc_no_id.value.status_code == 401

    # Network ConnectError -> 503 without leaking credentials
    def _raise_connect(_req: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection reset", request=_req)

    monkeypatch.setattr(
        httpx,
        "Client",
        lambda **_kwargs: original_httpx_client(transport=httpx.MockTransport(_raise_connect)),
    )
    with pytest.raises(AppError) as exc_net:
        valid_verifier.verify_token("valid-token")
    assert exc_net.value.status_code == 503
    assert "public-anon-key" not in exc_net.value.message

    user_obj = AuthenticatedUser(user_id=user_id, email="sre@example.com", access_token="secret-jwt-value")
    assert "secret-jwt-value" not in repr(user_obj)


def test_feedback_retry_uses_same_document_id_and_ignores_unrelated_retain_refs(
    memory_repo: InMemoryIncidentRepository,
    user_id: UUID,
    org_id: UUID,
) -> None:
    inc = memory_repo.create_incident(
        user_id,
        IncidentCreateRequest(
            organization_id=org_id,
            title="Checkout pool saturation",
            service_name="payment-service",
            environment=Environment.PRODUCTION,
            description="Checkout returning 503 under load.",
            error_logs="ERROR HikariPool-1 timeout",
            reported_severity=Severity.HIGH,
        ),
    )

    class _TrackingMemory(MockMemoryAdapter):
        def __init__(self) -> None:
            super().__init__()
            self.doc_ids_seen: list[str | None] = []
            self.fail_next = True

        def retain_feedback(self, payload, *, document_id: str | None = None):  # type: ignore[override]
            self.doc_ids_seen.append(document_id)
            if self.fail_next:
                self.fail_next = False
                return RetainResult(
                    status=MemoryOperationStatus.UNAVAILABLE,
                    bank_id=self.bank_id_for_org(payload.organization_id),
                    document_id=None,
                    warnings=["Temporary Hindsight outage."],
                )
            return super().retain_feedback(payload, document_id=document_id)

    mem = _TrackingMemory()
    agent = IncidentAgentService(
        repository=memory_repo,
        memory_adapter=mem,
        groq_analyzer=GroqIncidentAnalyzer(
            settings=Settings(GROQ_API_KEY="dummy-key"),
            client=FakeGroqSDKClient(),  # type: ignore[arg-type]
        ),
    )

    # First feedback (#1) succeeds directly (after setting fail_next=False)
    mem.fail_next = False
    fb_1 = agent.process_feedback(
        inc,
        user_id,
        FeedbackCreateRequest(
            outcome=FeedbackOutcome.PARTIALLY_RESOLVED,
            confirmed_root_cause="Initial hypothesis feedback #1",
            retain_in_memory=True,
        ),
    )
    assert fb_1.memory_retained is True

    # Second distinct feedback (#2) fails on first retain, then succeeds on retry.
    # Unrelated RETAIN ref from feedback #1 MUST NOT satisfy feedback #2!
    mem.fail_next = True
    payload_2 = FeedbackCreateRequest(
        outcome=FeedbackOutcome.RESOLVED,
        confirmed_root_cause="Confirmed leak in checkout retry path (#2)",
        successful_fix="Closed transaction context.",
        retain_in_memory=True,
    )
    first_2 = agent.process_feedback(inc, user_id, payload_2, worker_id="worker-1")
    assert first_2.feedback_id != fb_1.feedback_id
    assert first_2.memory_retained is False
    job_after_fail = memory_repo.get_feedback_retention_job(
        organization_id=org_id,
        feedback_id=first_2.feedback_id,
        user_id=user_id,
    )
    assert job_after_fail is not None
    assert job_after_fail.status == RetentionJobStatus.RETRY_PENDING.value

    second_2 = agent.process_feedback(inc, user_id, payload_2, worker_id="worker-2")
    assert second_2.feedback_id == first_2.feedback_id
    assert second_2.memory_retained is True
    expected_doc_id = build_feedback_document_id(first_2.feedback_id)
    assert mem.doc_ids_seen[-2:] == [expected_doc_id, expected_doc_id]

    # Third duplicate submission is idempotent and does not call retain_feedback again
    calls_before = len(mem.doc_ids_seen)
    third_2 = agent.process_feedback(inc, user_id, payload_2, worker_id="worker-3")
    assert third_2.feedback_id == first_2.feedback_id
    assert third_2.memory_retained is True
    assert len(mem.doc_ids_seen) == calls_before


def test_stale_worker_completion_rejected_after_lease_expiration(
    memory_repo: InMemoryIncidentRepository,
    user_id: UUID,
    org_id: UUID,
) -> None:
    inc = memory_repo.create_incident(
        user_id,
        IncidentCreateRequest(
            organization_id=org_id,
            title="Lease fencing incident",
            service_name="payment-service",
            environment=Environment.PRODUCTION,
            description="Testing lease takeover and stale worker rejection.",
            error_logs="ERROR timeout",
            reported_severity=Severity.HIGH,
        ),
    )
    payload = FeedbackCreateRequest(
        outcome=FeedbackOutcome.RESOLVED,
        confirmed_root_cause="Pool leak",
        retain_in_memory=True,
    )
    fb = memory_repo.save_feedback(
        organization_id=org_id,
        incident_id=inc.incident_id,
        user_id=user_id,
        payload=payload,
        retained_in_memory=False,
    )
    idem_key = build_feedback_idempotency_key(org_id, inc.incident_id, payload)
    doc_id = build_feedback_document_id(fb.feedback_id)
    t0 = datetime(2026, 12, 16, 12, 0, 0, tzinfo=timezone.utc)

    # Worker 1 claims with 10s lease
    job_w1, token_w1 = memory_repo.claim_feedback_retention_job(
        organization_id=org_id,
        incident_id=inc.incident_id,
        feedback_id=fb.feedback_id,
        user_id=user_id,
        idempotency_key=idem_key,
        hindsight_document_id=doc_id,
        worker_id="worker-1",
        lease_seconds=10,
        now=t0,
    )
    assert token_w1 is not None

    # Active lease prevents Worker 2 from claiming at t0 + 5s
    _, token_w2_early = memory_repo.claim_feedback_retention_job(
        organization_id=org_id,
        incident_id=inc.incident_id,
        feedback_id=fb.feedback_id,
        user_id=user_id,
        idempotency_key=idem_key,
        hindsight_document_id=doc_id,
        worker_id="worker-2",
        lease_seconds=30,
        now=t0 + timedelta(seconds=5),
    )
    assert token_w2_early is None

    # Lease expires at t0 + 15s -> Worker 2 claims with new fencing token
    job_w2, token_w2 = memory_repo.claim_feedback_retention_job(
        organization_id=org_id,
        incident_id=inc.incident_id,
        feedback_id=fb.feedback_id,
        user_id=user_id,
        idempotency_key=idem_key,
        hindsight_document_id=doc_id,
        worker_id="worker-2",
        lease_seconds=30,
        now=t0 + timedelta(seconds=15),
    )
    assert token_w2 is not None and token_w2 != token_w1

    # Stale Worker 1 attempts completion with old token -> REJECTED (409 STALE_WORKER_CLAIM)
    with pytest.raises(AppError) as stale_exc:
        memory_repo.complete_feedback_retention_job(
            job_id=job_w1.job_id,
            organization_id=org_id,
            feedback_id=fb.feedback_id,
            user_id=user_id,
            claim_token=token_w1,
            hindsight_document_id=doc_id,
            memory_reference_id=doc_id,
            now=t0 + timedelta(seconds=16),
        )
    assert stale_exc.value.status_code == 409
    assert stale_exc.value.code == "STALE_WORKER_CLAIM"

    # Worker 2 completes cleanly
    completed = memory_repo.complete_feedback_retention_job(
        job_id=job_w2.job_id,
        organization_id=org_id,
        feedback_id=fb.feedback_id,
        user_id=user_id,
        claim_token=token_w2,
        hindsight_document_id=doc_id,
        memory_reference_id=doc_id,
        now=t0 + timedelta(seconds=17),
    )
    assert completed.status == RetentionJobStatus.COMPLETED.value


def test_hindsight_success_followed_by_supabase_failure_and_unauthorized_feedback(
    memory_repo: InMemoryIncidentRepository,
    user_id: UUID,
    org_id: UUID,
    other_org_id: UUID,
) -> None:
    inc = memory_repo.create_incident(
        user_id,
        IncidentCreateRequest(
            organization_id=org_id,
            title="Checkout pool failure",
            service_name="payment-service",
            environment=Environment.PRODUCTION,
            description="Checkout returning 503.",
            error_logs="ERROR HikariPool-1 timeout",
            reported_severity=Severity.HIGH,
        ),
    )

    # Unauthorized user/org cannot create feedback
    outsider = uuid4()
    with pytest.raises(AppError) as unauth_fb:
        memory_repo.save_feedback(
            organization_id=org_id,
            incident_id=inc.incident_id,
            user_id=outsider,
            payload=FeedbackCreateRequest(outcome=FeedbackOutcome.RESOLVED),
            retained_in_memory=False,
        )
    assert unauth_fb.value.status_code == 403

    class _CountingMemory(MockMemoryAdapter):
        def __init__(self) -> None:
            super().__init__()
            self.doc_ids: list[str | None] = []

        def retain_feedback(self, payload, *, document_id: str | None = None):  # type: ignore[override]
            self.doc_ids.append(document_id)
            return super().retain_feedback(payload, document_id=document_id)

    # Hindsight succeeds, then Supabase save_memory_reference fails -> safe warning & retry_pending
    class _FailMemoryRefOnceRepo(InMemoryIncidentRepository):
        def __init__(self) -> None:
            super().__init__()
            self.fail_ref_write = True

        def save_memory_reference(self, **kwargs):  # type: ignore[override]
            if self.fail_ref_write and kwargs.get("operation") == "retain":
                self.fail_ref_write = False
                raise AppError(503, "DATABASE_ERROR", "Supabase memory_references write failed")
            return super().save_memory_reference(**kwargs)

    flaky_db_repo = _FailMemoryRefOnceRepo()
    flaky_db_repo.add_membership(user_id, org_id)
    inc_2 = flaky_db_repo.create_incident(
        user_id,
        IncidentCreateRequest(
            organization_id=org_id,
            title="Checkout pool failure 2",
            service_name="payment-service",
            environment=Environment.PRODUCTION,
            description="Checkout returning 503.",
            error_logs="ERROR HikariPool-1 timeout",
            reported_severity=Severity.HIGH,
        ),
    )
    mem_2 = _CountingMemory()
    agent_2 = IncidentAgentService(
        repository=flaky_db_repo,
        memory_adapter=mem_2,
        groq_analyzer=GroqIncidentAnalyzer(
            settings=Settings(GROQ_API_KEY="dummy-key"),
            client=FakeGroqSDKClient(),  # type: ignore[arg-type]
        ),
    )
    payload = FeedbackCreateRequest(
        outcome=FeedbackOutcome.RESOLVED,
        confirmed_root_cause="Leaked DB transaction",
        retain_in_memory=True,
    )
    res_1 = agent_2.process_feedback(inc_2, user_id, payload, worker_id="worker-a")
    assert len(mem_2.doc_ids) == 1
    assert res_1.memory_retained is False
    assert any("audit reconciliation failed" in w.lower() for w in res_1.warnings)


def test_multiple_independent_workers_concurrent_feedback_submissions(
    memory_repo: InMemoryIncidentRepository,
    user_id: UUID,
    org_id: UUID,
) -> None:
    inc = memory_repo.create_incident(
        user_id,
        IncidentCreateRequest(
            organization_id=org_id,
            title="Concurrent feedback incident",
            service_name="payment-service",
            environment=Environment.PRODUCTION,
            description="Checkout returning 503.",
            error_logs="ERROR HikariPool-1 timeout",
            reported_severity=Severity.HIGH,
        ),
    )

    class _CountingMemory(MockMemoryAdapter):
        def __init__(self) -> None:
            super().__init__()
            self.doc_ids: list[str | None] = []

        def retain_feedback(self, payload, *, document_id: str | None = None):  # type: ignore[override]
            self.doc_ids.append(document_id)
            return super().retain_feedback(payload, document_id=document_id)

    mem = _CountingMemory()
    payload = FeedbackCreateRequest(
        outcome=FeedbackOutcome.RESOLVED,
        confirmed_root_cause="Leaked DB transaction",
        successful_fix="Closed transaction context",
        retain_in_memory=True,
    )

    def _run_independent_worker(idx: int) -> tuple[str, bool]:
        worker_agent = IncidentAgentService(
            repository=memory_repo,
            memory_adapter=mem,
            groq_analyzer=GroqIncidentAnalyzer(
                settings=Settings(GROQ_API_KEY="dummy-key"),
                client=FakeGroqSDKClient(),  # type: ignore[arg-type]
            ),
        )
        res = worker_agent.process_feedback(
            inc,
            user_id,
            payload,
            worker_id=f"independent-worker-{idx}",
        )
        return str(res.feedback_id), res.memory_retained

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(_run_independent_worker, range(4)))

    feedback_ids = {fb_id for fb_id, _ in results}
    assert len(feedback_ids) == 1
    assert len(memory_repo.list_feedback_for_incident(inc.incident_id, user_id=user_id, organization_id=org_id)) == 1
    # All retain calls used the exact same deterministic document_id (upsert semantics)
    assert len(set(mem.doc_ids)) == 1


def test_be_metrics_01_classified_severity_precedence_in_listings_and_metrics(
    org_id: UUID,
    user_id: UUID,
) -> None:
    mem_repo = InMemoryIncidentRepository()
    mem_repo.add_membership(user_id, org_id, role="member")
    inc = mem_repo.create_incident(
        user_id,
        IncidentCreateRequest(
            organization_id=org_id,
            title="Checkout outage escalated to critical",
            service_name="payment-service",
            environment=Environment.PRODUCTION,
            description="Reported high initially, AI classified critical.",
            error_logs="ERROR HikariPool-1 timeout",
            reported_severity=Severity.HIGH,
        ),
    )
    mem_repo.update_incident_after_analysis(
        inc.incident_id,
        user_id=user_id,
        organization_id=org_id,
        classified_severity="critical",
        new_status="investigating",
    )

    items, total = mem_repo.list_incidents(organization_ids=[org_id], user_id=user_id)
    assert total == 1
    assert items[0].severity == "critical"
    mem_metrics = mem_repo.get_metrics(org_id, user_id=user_id)
    assert mem_metrics.severity_breakdown.critical == 1
    assert mem_metrics.severity_breakdown.high == 0

    fake_supa = FakeSupabaseClient()
    fake_supa.tables["organization_members"] = [
        {"id": str(uuid4()), "organization_id": str(org_id), "user_id": str(user_id), "role": "admin"}
    ]
    supa_repo = SupabaseIncidentRepository(
        settings=Settings(
            SUPABASE_URL="https://demo-project.supabase.co",
            SUPABASE_SERVICE_ROLE_KEY="service-role-test",
        ),
        client=fake_supa,
    )
    supa_inc = supa_repo.create_incident(
        user_id,
        IncidentCreateRequest(
            organization_id=org_id,
            title="Checkout outage escalated to critical",
            service_name="payment-service",
            environment=Environment.PRODUCTION,
            description="Reported high initially, AI classified critical.",
            error_logs="ERROR HikariPool-1 timeout",
            reported_severity=Severity.HIGH,
        ),
    )
    supa_repo.update_incident_after_analysis(
        supa_inc.incident_id,
        user_id=user_id,
        organization_id=org_id,
        classified_severity="critical",
        new_status="investigating",
    )

    supa_items, supa_total = supa_repo.list_incidents(organization_ids=[org_id], user_id=user_id)
    assert supa_total == 1
    assert supa_items[0].severity == "critical"
    supa_metrics = supa_repo.get_metrics(org_id, user_id=user_id)
    assert supa_metrics.severity_breakdown.critical == 1
    assert supa_metrics.severity_breakdown.high == 0


def test_server_side_role_permissions_reject_unauthorized_or_invalid_roles(
    org_id: UUID,
) -> None:
    owner_id = uuid4()
    admin_id = uuid4()
    member_id = uuid4()
    outsider_id = uuid4()
    corrupted_role_user = uuid4()

    fake_supa = FakeSupabaseClient()
    fake_supa.tables["organization_members"] = [
        {"id": str(uuid4()), "organization_id": str(org_id), "user_id": str(owner_id), "role": "owner"},
        {"id": str(uuid4()), "organization_id": str(org_id), "user_id": str(admin_id), "role": "admin"},
        {"id": str(uuid4()), "organization_id": str(org_id), "user_id": str(member_id), "role": "member"},
        {"id": str(uuid4()), "organization_id": str(org_id), "user_id": str(corrupted_role_user), "role": "superadmin_invalid"},
    ]
    repo = SupabaseIncidentRepository(
        settings=Settings(
            SUPABASE_URL="https://demo-project.supabase.co",
            SUPABASE_SERVICE_ROLE_KEY="service-role-test",
        ),
        client=fake_supa,
    )

    assert (
        require_org_role(
            repo,
            AuthenticatedUser(user_id=owner_id),
            org_id,
            allowed_roles=(OrgRole.OWNER, OrgRole.ADMIN),
        )
        == "owner"
    )
    assert (
        require_org_role(
            repo,
            AuthenticatedUser(user_id=admin_id),
            org_id,
            allowed_roles=(OrgRole.OWNER, OrgRole.ADMIN),
        )
        == "admin"
    )

    with pytest.raises(AppError) as member_exc:
        require_org_role(
            repo,
            AuthenticatedUser(user_id=member_id),
            org_id,
            allowed_roles=(OrgRole.OWNER, OrgRole.ADMIN),
        )
    assert member_exc.value.status_code == 403

    with pytest.raises(AppError) as outsider_exc:
        require_org_role(repo, AuthenticatedUser(user_id=outsider_id), org_id)
    assert outsider_exc.value.status_code == 403

    with pytest.raises(AppError) as invalid_exc:
        require_org_role(repo, AuthenticatedUser(user_id=corrupted_role_user), org_id)
    assert invalid_exc.value.status_code == 403


class _HookedTableQuery:
    """Delegate PostgREST table calls to ``FakeSupabaseClient`` with an execute hook."""

    def __init__(self, inner, on_execute) -> None:
        self._inner = inner
        self._on_execute = on_execute

    def __getattr__(self, name: str):
        attr = getattr(self._inner, name)
        if not callable(attr) or name == "execute":
            return attr

        def _chained(*args, **kwargs):
            res = attr(*args, **kwargs)
            return self if res is self._inner else res

        return _chained

    def execute(self):
        self._on_execute(self._inner)
        return self._inner.execute()


class _HookedFakeSupabase:
    def __init__(self, base: FakeSupabaseClient, on_execute) -> None:
        self._base = base
        self._on_execute = on_execute

    def table(self, name: str):
        return _HookedTableQuery(self._base.table(name), self._on_execute)


def test_supabase_retention_job_lease_fencing_and_reclaim(
    org_id: UUID,
    user_id: UUID,
) -> None:
    fake_supa = FakeSupabaseClient()
    fake_supa.tables["organization_members"] = [
        {"id": str(uuid4()), "organization_id": str(org_id), "user_id": str(user_id), "role": "member"}
    ]
    recorded_update_filters: list[list[tuple[str, str, object]]] = []
    expire_before_next_update = False
    t0 = datetime(2026, 12, 16, 12, 0, 0, tzinfo=timezone.utc)

    def _on_execute(inner) -> None:
        nonlocal expire_before_next_update
        if inner._table == "feedback_retention_jobs" and inner._update_data is not None:
            recorded_update_filters.append(list(inner._filters))
            if expire_before_next_update:
                expire_before_next_update = False
                for row in fake_supa.tables.get("feedback_retention_jobs", []):
                    row["lease_expires_at"] = (t0 + timedelta(seconds=1)).isoformat()

    repo = SupabaseIncidentRepository(
        settings=Settings(
            SUPABASE_URL="https://demo-project.supabase.co",
            SUPABASE_SERVICE_ROLE_KEY="service-role-test",
        ),
        client=_HookedFakeSupabase(fake_supa, _on_execute),
    )

    inc = repo.create_incident(
        user_id,
        IncidentCreateRequest(
            organization_id=org_id,
            title="Supabase retention lease fencing",
            service_name="payment-service",
            environment=Environment.PRODUCTION,
            description="Testing DB-side lease expiration guard.",
            error_logs="ERROR HikariPool timeout",
            reported_severity=Severity.HIGH,
        ),
    )
    payload = FeedbackCreateRequest(
        outcome=FeedbackOutcome.RESOLVED,
        confirmed_root_cause="Pool leak",
        retain_in_memory=True,
    )
    fb = repo.save_feedback(
        organization_id=org_id,
        incident_id=inc.incident_id,
        user_id=user_id,
        payload=payload,
        retained_in_memory=False,
    )
    idem_key = build_feedback_idempotency_key(org_id, inc.incident_id, payload)
    doc_id = build_feedback_document_id(fb.feedback_id)

    # 1. Worker 1 claims a 10s lease at t0
    job_w1, token_w1 = repo.claim_feedback_retention_job(
        organization_id=org_id,
        incident_id=inc.incident_id,
        feedback_id=fb.feedback_id,
        user_id=user_id,
        idempotency_key=idem_key,
        hindsight_document_id=doc_id,
        worker_id="worker-1",
        lease_seconds=10,
        now=t0,
    )
    assert token_w1 is not None

    # 2. Active lease prevents Worker 2 from claiming at t0 + 5s
    active_job, token_w2_early = repo.claim_feedback_retention_job(
        organization_id=org_id,
        incident_id=inc.incident_id,
        feedback_id=fb.feedback_id,
        user_id=user_id,
        idempotency_key=idem_key,
        hindsight_document_id=doc_id,
        worker_id="worker-2",
        lease_seconds=30,
        now=t0 + timedelta(seconds=5),
    )
    assert token_w2_early is None
    assert active_job.claim_token == token_w1
    assert active_job.attempt_count == 1

    # 3. Expired lease cannot complete a job (checked directly at t0 + 11s)
    with pytest.raises(AppError) as expired_exc:
        repo.complete_feedback_retention_job(
            job_id=job_w1.job_id,
            organization_id=org_id,
            feedback_id=fb.feedback_id,
            user_id=user_id,
            claim_token=token_w1,
            hindsight_document_id=doc_id,
            memory_reference_id=doc_id,
            now=t0 + timedelta(seconds=11),
        )
    assert expired_exc.value.status_code == 409
    assert expired_exc.value.code == "STALE_WORKER_CLAIM"

    # 4. TOCTOU race: lease appears valid on SELECT at t0 + 5s, expires in DB before UPDATE executes
    expire_before_next_update = True
    t_toctou = t0 + timedelta(seconds=5)
    with pytest.raises(AppError) as toctou_exc:
        repo.complete_feedback_retention_job(
            job_id=job_w1.job_id,
            organization_id=org_id,
            feedback_id=fb.feedback_id,
            user_id=user_id,
            claim_token=token_w1,
            hindsight_document_id=doc_id,
            memory_reference_id=doc_id,
            now=t_toctou,
        )
    assert toctou_exc.value.status_code == 409
    assert toctou_exc.value.code == "STALE_WORKER_CLAIM"
    assert ("gt", "lease_expires_at", t_toctou.isoformat()) in recorded_update_filters[-1]
    assert fake_supa.tables["feedback_retention_jobs"][0]["status"] == RetentionJobStatus.CLAIMED.value

    # 5. Expired lease can be reclaimed with a new claim token at t0 + 15s
    job_w2, token_w2 = repo.claim_feedback_retention_job(
        organization_id=org_id,
        incident_id=inc.incident_id,
        feedback_id=fb.feedback_id,
        user_id=user_id,
        idempotency_key=idem_key,
        hindsight_document_id=doc_id,
        worker_id="worker-2",
        lease_seconds=30,
        now=t0 + timedelta(seconds=15),
    )
    assert token_w2 is not None and token_w2 != token_w1
    assert job_w2.attempt_count == 2
    assert job_w2.claimed_by_worker == "worker-2"

    # 6. Stale claim token (worker-1) cannot complete even while job is claimed with a valid lease
    with pytest.raises(AppError) as stale_token_exc:
        repo.complete_feedback_retention_job(
            job_id=job_w2.job_id,
            organization_id=org_id,
            feedback_id=fb.feedback_id,
            user_id=user_id,
            claim_token=token_w1,
            hindsight_document_id=doc_id,
            memory_reference_id=doc_id,
            now=t0 + timedelta(seconds=20),
        )
    assert stale_token_exc.value.status_code == 409
    assert stale_token_exc.value.code == "STALE_WORKER_CLAIM"

    # 7. Valid lease + current claim token completes cleanly and sends DB lease filter
    t_complete = t0 + timedelta(seconds=20)
    completed = repo.complete_feedback_retention_job(
        job_id=job_w2.job_id,
        organization_id=org_id,
        feedback_id=fb.feedback_id,
        user_id=user_id,
        claim_token=token_w2,
        hindsight_document_id=doc_id,
        memory_reference_id=doc_id,
        now=t_complete,
    )
    assert completed.status == RetentionJobStatus.COMPLETED.value
    assert completed.claim_token is None
    assert completed.lease_expires_at is None
    assert completed.memory_reference_id == doc_id
    assert ("gt", "lease_expires_at", t_complete.isoformat()) in recorded_update_filters[-1]
    assert ("eq", "claim_token", token_w2) in recorded_update_filters[-1]


def test_supabase_retention_job_concurrent_duplicate_insert_handling(
    org_id: UUID,
    user_id: UUID,
) -> None:
    class _FakeUniqueViolationError(Exception):
        code = "23505"

    fake_supa = FakeSupabaseClient()
    fake_supa.tables["organization_members"] = [
        {"id": str(uuid4()), "organization_id": str(org_id), "user_id": str(user_id), "role": "member"}
    ]
    t0 = datetime(2026, 12, 16, 12, 0, 0, tzinfo=timezone.utc)
    race_mode: str | None = "unique_violation"

    def _on_execute(inner) -> None:
        nonlocal race_mode
        if (
            inner._table == "feedback_retention_jobs"
            and inner._insert_rows is not None
            and race_mode is not None
        ):
            mode = race_mode
            race_mode = None
            if mode == "unique_violation":
                # Simulate concurrent Worker 1 committing right before Worker 2's INSERT
                attempted = dict(inner._insert_rows[0])
                winner_row = {
                    **attempted,
                    "id": str(uuid4()),
                    "claim_token": "claim_winner_1",
                    "claimed_by_worker": "worker-1",
                    "attempt_count": 1,
                    "created_at": t0.isoformat(),
                    "updated_at": t0.isoformat(),
                }
                fake_supa.tables.setdefault("feedback_retention_jobs", []).append(winner_row)
                raise _FakeUniqueViolationError(
                    'duplicate key value violates unique constraint "uq_feedback_retention_jobs_org_idempotency"'
                )
            if mode == "unexpected_db_error":
                raise RuntimeError("Foreign key or connection failure 00000000-0000-0000-0000-000000023505")

    repo = SupabaseIncidentRepository(
        settings=Settings(
            SUPABASE_URL="https://demo-project.supabase.co",
            SUPABASE_SERVICE_ROLE_KEY="service-role-test",
        ),
        client=_HookedFakeSupabase(fake_supa, _on_execute),
    )

    inc = repo.create_incident(
        user_id,
        IncidentCreateRequest(
            organization_id=org_id,
            title="Concurrent retention job insert race",
            service_name="payment-service",
            environment=Environment.PRODUCTION,
            description="Testing duplicate insert recovery.",
            error_logs="ERROR HikariPool timeout",
            reported_severity=Severity.HIGH,
        ),
    )
    payload = FeedbackCreateRequest(
        outcome=FeedbackOutcome.RESOLVED,
        confirmed_root_cause="Pool leak",
        retain_in_memory=True,
    )
    fb = repo.save_feedback(
        organization_id=org_id,
        incident_id=inc.incident_id,
        user_id=user_id,
        payload=payload,
        retained_in_memory=False,
    )
    idem_key = build_feedback_idempotency_key(org_id, inc.incident_id, payload)
    doc_id = build_feedback_document_id(fb.feedback_id)

    # Worker 2 loses INSERT race due to 23505 -> re-fetches Worker 1's active row without creating a duplicate
    raced_job, raced_token = repo.claim_feedback_retention_job(
        organization_id=org_id,
        incident_id=inc.incident_id,
        feedback_id=fb.feedback_id,
        user_id=user_id,
        idempotency_key=idem_key,
        hindsight_document_id=doc_id,
        worker_id="worker-2",
        lease_seconds=30,
        now=t0 + timedelta(seconds=2),
    )
    assert raced_token is None
    assert raced_job.claimed_by_worker == "worker-1"
    assert raced_job.claim_token == "claim_winner_1"
    assert len(fake_supa.tables["feedback_retention_jobs"]) == 1

    # Unexpected non-duplicate DB errors (even containing 23505 inside a UUID) must NOT be treated as duplicate-key
    fake_supa.tables["feedback_retention_jobs"].clear()
    race_mode = "unexpected_db_error"
    with pytest.raises(AppError) as db_err:
        repo.claim_feedback_retention_job(
            organization_id=org_id,
            incident_id=inc.incident_id,
            feedback_id=fb.feedback_id,
            user_id=user_id,
            idempotency_key=idem_key,
            hindsight_document_id=doc_id,
            worker_id="worker-3",
            lease_seconds=30,
            now=t0 + timedelta(seconds=3),
        )
    assert db_err.value.status_code == 503
    assert db_err.value.code == "DATABASE_ERROR"


def test_supabase_concurrent_expired_retention_job_reclaim_cas_race(
    org_id: UUID,
    user_id: UUID,
) -> None:
    fake_supa = FakeSupabaseClient()
    fake_supa.tables["organization_members"] = [
        {"id": str(uuid4()), "organization_id": str(org_id), "user_id": str(user_id), "role": "member"}
    ]
    t0 = datetime(2026, 12, 16, 12, 0, 0, tzinfo=timezone.utc)
    t_reclaim = t0 + timedelta(seconds=15)

    reclaim_race_active = False
    winner_outcome: list[tuple[object, str | None]] = []

    def _on_execute(inner) -> None:
        nonlocal reclaim_race_active
        if (
            reclaim_race_active
            and inner._table == "feedback_retention_jobs"
            and inner._update_data is not None
        ):
            reclaim_race_active = False
            # Competing worker reads the same stale job snapshot and wins the CAS update first
            winner_outcome.append(
                repo.claim_feedback_retention_job(
                    organization_id=org_id,
                    incident_id=inc.incident_id,
                    feedback_id=fb.feedback_id,
                    user_id=user_id,
                    idempotency_key=idem_key,
                    hindsight_document_id=doc_id,
                    worker_id="worker-1",
                    lease_seconds=30,
                    now=t_reclaim,
                )
            )

    repo = SupabaseIncidentRepository(
        settings=Settings(
            SUPABASE_URL="https://demo-project.supabase.co",
            SUPABASE_SERVICE_ROLE_KEY="service-role-test",
        ),
        client=_HookedFakeSupabase(fake_supa, _on_execute),
    )

    inc = repo.create_incident(
        user_id,
        IncidentCreateRequest(
            organization_id=org_id,
            title="Expired retention reclaim CAS race",
            service_name="payment-service",
            environment=Environment.PRODUCTION,
            description="Testing competing CAS reclaim on an expired lease.",
            error_logs="ERROR HikariPool timeout",
            reported_severity=Severity.HIGH,
        ),
    )
    payload = FeedbackCreateRequest(
        outcome=FeedbackOutcome.RESOLVED,
        confirmed_root_cause="Pool leak",
        retain_in_memory=True,
    )
    fb = repo.save_feedback(
        organization_id=org_id,
        incident_id=inc.incident_id,
        user_id=user_id,
        payload=payload,
        retained_in_memory=False,
    )
    idem_key = build_feedback_idempotency_key(org_id, inc.incident_id, payload)
    doc_id = build_feedback_document_id(fb.feedback_id)

    # 1. Create one retention job with an expired lease (expires at t0 + 10s) and existing claim token
    initial_job, token_old = repo.claim_feedback_retention_job(
        organization_id=org_id,
        incident_id=inc.incident_id,
        feedback_id=fb.feedback_id,
        user_id=user_id,
        idempotency_key=idem_key,
        hindsight_document_id=doc_id,
        worker_id="worker-0",
        lease_seconds=10,
        now=t0,
    )
    assert token_old is not None
    assert initial_job.attempt_count == 1
    assert initial_job.claim_token == token_old

    # 2. Simulate worker-2 and worker-1 both attempting to reclaim from the same expired snapshot
    reclaim_race_active = True
    loser_job, loser_token = repo.claim_feedback_retention_job(
        organization_id=org_id,
        incident_id=inc.incident_id,
        feedback_id=fb.feedback_id,
        user_id=user_id,
        idempotency_key=idem_key,
        hindsight_document_id=doc_id,
        worker_id="worker-2",
        lease_seconds=30,
        now=t_reclaim,
    )

    assert len(winner_outcome) == 1
    winner_job, winner_token = winner_outcome[0]

    # 3-7. Exactly one worker wins the CAS reclaim; attempt_count increments only once (1 -> 2)
    assert winner_token is not None and winner_token != token_old
    assert loser_token is None
    assert len(fake_supa.tables["feedback_retention_jobs"]) == 1

    persisted_row = fake_supa.tables["feedback_retention_jobs"][0]
    assert persisted_row["claim_token"] == winner_token
    assert persisted_row["claimed_by_worker"] == "worker-1"
    assert persisted_row["attempt_count"] == 2

    fetched_job = repo.get_feedback_retention_job(
        organization_id=org_id,
        feedback_id=fb.feedback_id,
        user_id=user_id,
    )
    assert fetched_job is not None
    assert fetched_job.claim_token == winner_token
    assert fetched_job.claimed_by_worker == "worker-1"
    assert fetched_job.attempt_count == 2
    assert winner_job.attempt_count == 2  # type: ignore[attr-defined]
    assert loser_job.claim_token == winner_token
    assert loser_job.claimed_by_worker == "worker-1"
    assert loser_job.attempt_count == 2

    # 8. Losing worker cannot overwrite the winning claim via stale token completion or re-claim
    with pytest.raises(AppError) as stale_complete:
        repo.complete_feedback_retention_job(
            job_id=initial_job.job_id,
            organization_id=org_id,
            feedback_id=fb.feedback_id,
            user_id=user_id,
            claim_token=token_old,
            hindsight_document_id=doc_id,
            memory_reference_id=doc_id,
            now=t_reclaim + timedelta(seconds=1),
        )
    assert stale_complete.value.status_code == 409
    assert stale_complete.value.code == "STALE_WORKER_CLAIM"

    retry_job, retry_token = repo.claim_feedback_retention_job(
        organization_id=org_id,
        incident_id=inc.incident_id,
        feedback_id=fb.feedback_id,
        user_id=user_id,
        idempotency_key=idem_key,
        hindsight_document_id=doc_id,
        worker_id="worker-2",
        lease_seconds=30,
        now=t_reclaim + timedelta(seconds=1),
    )
    assert retry_token is None
    assert retry_job.claim_token == winner_token
    assert retry_job.claimed_by_worker == "worker-1"
    assert retry_job.attempt_count == 2


def test_phase1_feedback_verified_flag_matches_resolution_outcome(
    memory_repo: InMemoryIncidentRepository,
    user_id: UUID,
    org_id: UUID,
) -> None:
    from app.services.memory_adapter import MockMemoryAdapter

    mem = MockMemoryAdapter()
    agent = IncidentAgentService(
        repository=memory_repo,
        memory_adapter=mem,
        groq_analyzer=GroqIncidentAnalyzer(
            settings=Settings(GROQ_API_KEY="dummy-key"),
            client=FakeGroqSDKClient(),  # type: ignore[arg-type]
        ),
    )

    def _new_incident(title: str):
        return memory_repo.create_incident(
            user_id,
            IncidentCreateRequest(
                organization_id=org_id,
                title=title,
                service_name="payment-service",
                environment=Environment.PRODUCTION,
                description="Hikari pool timeouts",
                error_logs="ERROR HikariPool-1 timeout",
                reported_severity=Severity.HIGH,
            ),
        )

    # 1. unresolved -> MUST stay verified=False in both DB memory_references and MockMemoryAdapter
    inc_unresolved = _new_incident("Unresolved outage")
    fb_unresolved = agent.process_feedback(
        inc_unresolved,
        user_id,
        FeedbackCreateRequest(
            outcome=FeedbackOutcome.UNRESOLVED,
            confirmed_root_cause="Suspected connection leak (still broken)",
            successful_fix="Attempted restart",
            retain_in_memory=True,
        ),
    )
    assert fb_unresolved.memory_retained is True
    refs_unresolved = memory_repo.list_memory_references(inc_unresolved.incident_id, user_id=user_id)
    assert len(refs_unresolved) == 1
    assert refs_unresolved[0].verified is False

    # 2. partially_resolved -> MUST stay verified=False in DB and MockMemoryAdapter
    inc_partial = _new_incident("Partially resolved outage")
    fb_partial = agent.process_feedback(
        inc_partial,
        user_id,
        FeedbackCreateRequest(
            outcome=FeedbackOutcome.PARTIALLY_RESOLVED,
            confirmed_root_cause="Pool size bumped temporarily",
            successful_fix="Increased pool max",
            retain_in_memory=True,
        ),
    )
    assert fb_partial.memory_retained is True
    refs_partial = memory_repo.list_memory_references(inc_partial.incident_id, user_id=user_id)
    assert len(refs_partial) == 1
    assert refs_partial[0].verified is False

    # 3. resolved without confirmed root cause & fix -> MUST stay verified=False
    inc_incomplete = _new_incident("Resolved without fix note")
    agent.process_feedback(
        inc_incomplete,
        user_id,
        FeedbackCreateRequest(
            outcome=FeedbackOutcome.RESOLVED,
            confirmed_root_cause="   ",
            successful_fix=None,
            engineer_notes="No root cause or remediation confirmed yet.",
            retain_in_memory=True,
        ),
    )
    refs_incomplete = memory_repo.list_memory_references(inc_incomplete.incident_id, user_id=user_id)
    assert len(refs_incomplete) == 1
    assert refs_incomplete[0].verified is False

    # 4. resolved WITH confirmed root cause AND fix -> verified=True in DB and MockMemoryAdapter
    inc_verified = _new_incident("Verified resolved outage")
    agent.process_feedback(
        inc_verified,
        user_id,
        FeedbackCreateRequest(
            outcome=FeedbackOutcome.RESOLVED,
            confirmed_root_cause="Unclosed DB transaction in checkout worker",
            successful_fix="Wrapped checkout cursor with explicit context manager",
            retain_in_memory=True,
        ),
    )
    refs_verified = memory_repo.list_memory_references(inc_verified.incident_id, user_id=user_id)
    assert len(refs_verified) == 1
    assert refs_verified[0].verified is True

    stored_by_inc = {
        entry.incident_ref: entry
        for entry in mem._banks.get(mem.bank_id_for_org(str(org_id)), [])
    }
    assert stored_by_inc[str(inc_unresolved.incident_id)].verified is False
    assert "epistemic:hypothesis" in stored_by_inc[str(inc_unresolved.incident_id)].tags
    assert "verified:false" in stored_by_inc[str(inc_unresolved.incident_id)].tags
    assert stored_by_inc[str(inc_partial.incident_id)].verified is False
    assert "epistemic:hypothesis" in stored_by_inc[str(inc_partial.incident_id)].tags
    assert stored_by_inc[str(inc_incomplete.incident_id)].verified is False
    assert stored_by_inc[str(inc_verified.incident_id)].verified is True
    assert "verified:true" in stored_by_inc[str(inc_verified.incident_id)].tags


def test_phase2_hindsight_adapter_threads_document_id_and_feedback_id(
    user_id: UUID,
    org_id: UUID,
) -> None:
    from types import SimpleNamespace
    from unittest.mock import MagicMock

    from app.services.memory_adapter import HindsightMemoryAdapter
    from memory.client import HindsightMemoryClient
    from memory.schemas import FeedbackMemoryPayload

    captured_retain: list[dict[str, object]] = []

    def _retain(**kwargs: object) -> SimpleNamespace:
        captured_retain.append(kwargs)
        return SimpleNamespace(success=True, operation_id="op-hindsight-9876")

    fake_supa = FakeSupabaseClient()
    fake_supa.tables["organization_members"] = [
        {"id": str(uuid4()), "organization_id": str(org_id), "user_id": str(user_id), "role": "admin"}
    ]
    supa_repo = SupabaseIncidentRepository(
        settings=Settings(
            SUPABASE_URL="https://demo-project.supabase.co",
            SUPABASE_SERVICE_ROLE_KEY="service-role-test",
        ),
        client=fake_supa,
    )

    mock_sdk = MagicMock()
    mock_sdk.retain.side_effect = _retain
    hindsight_client = HindsightMemoryClient(
        api_key="hsk_" + "testkey1234567890abcd",
        base_url="http://127.0.0.1:9999",
    )
    hindsight_client._client = mock_sdk
    adapter = HindsightMemoryAdapter(
        settings=Settings(HINDSIGHT_API_KEY="hsk_" + "testkey1234567890abcd"),
        client=hindsight_client,
    )
    agent = IncidentAgentService(
        repository=supa_repo,
        memory_adapter=adapter,
        groq_analyzer=GroqIncidentAnalyzer(
            settings=Settings(GROQ_API_KEY="dummy-key"),
            client=FakeGroqSDKClient(),  # type: ignore[arg-type]
        ),
    )

    inc = supa_repo.create_incident(
        user_id,
        IncidentCreateRequest(
            organization_id=org_id,
            title="Doc ID alignment outage",
            service_name="checkout-service",
            environment=Environment.PRODUCTION,
            description="Connection pool saturation under load",
            error_logs="ERROR HikariPool-1 timeout",
            reported_severity=Severity.CRITICAL,
        ),
    )
    fb = agent.process_feedback(
        inc,
        user_id,
        FeedbackCreateRequest(
            outcome=FeedbackOutcome.RESOLVED,
            confirmed_root_cause="Missing connection timeout guard",
            successful_fix="Configured statement_timeout=3000ms",
            retain_in_memory=True,
        ),
    )

    expected_doc_id = build_feedback_document_id(fb.feedback_id)
    assert captured_retain[-1]["document_id"] == expected_doc_id
    assert captured_retain[-1]["metadata"]["feedback_id"] == str(fb.feedback_id)  # type: ignore[index]

    job = supa_repo.get_feedback_retention_job(
        organization_id=org_id,
        feedback_id=fb.feedback_id,
        user_id=user_id,
    )
    assert job is not None
    assert job.hindsight_document_id == expected_doc_id

    refs = supa_repo.list_memory_references(inc.incident_id, user_id=user_id)
    assert len(refs) == 1
    assert refs[0].hindsight_document_id == expected_doc_id
    assert refs[0].verified is True
    persisted_ref_row = fake_supa.tables["memory_references"][0]
    assert persisted_ref_row["hindsight_document_id"] == expected_doc_id
    assert persisted_ref_row["verified"] is True
    assert persisted_ref_row["metadata"]["hindsight_operation_id"] == "op-hindsight-9876"

    direct_payload = FeedbackMemoryPayload(
        organization_id=str(org_id),
        incident_id=str(inc.incident_id),
        feedback_id="direct-99",
        service_name="checkout-service",
        symptoms="Timeout",
        outcome="resolved",
        confirmed_root_cause="Lock contention",
        successful_fix="Indexed foreign key",
    )
    adapter.retain_feedback(direct_payload, document_id="sentinel-fb-explicit-42")
    assert captured_retain[-1]["document_id"] == "sentinel-fb-explicit-42"


def test_phase3_secrets_and_pii_redacted_across_logs_database_and_hindsight(
    user_id: UUID,
    org_id: UUID,
    caplog: pytest.LogCaptureFixture,
) -> None:
    import json
    import logging
    from types import SimpleNamespace
    from unittest.mock import MagicMock

    from app.core.logging import log_audit_event
    from app.services.memory_adapter import HindsightMemoryAdapter
    from memory.client import HindsightMemoryClient

    sb_token = "sb_secret_" + "testTokenValue1234567890"
    groq_token = "gsk_" + "testGroqKey1234567890abcd"
    hsk_token = "hsk_" + "testHskKey1234567890"
    bearer_token = "Bearer " + "eyJ" + "header1234567.payload1234567.sig1234567"
    phone_num = "+1-415-555-0199"
    ipv4_addr = "203.0.113.42"

    fake_supa = FakeSupabaseClient()
    fake_supa.tables["organization_members"] = [
        {"id": str(uuid4()), "organization_id": str(org_id), "user_id": str(user_id), "role": "admin"}
    ]
    supa_repo = SupabaseIncidentRepository(
        settings=Settings(
            SUPABASE_URL="https://demo-project.supabase.co",
            SUPABASE_SERVICE_ROLE_KEY="service-role-test",
        ),
        client=fake_supa,
    )

    inc = supa_repo.create_incident(
        user_id,
        IncidentCreateRequest(
            organization_id=org_id,
            title=f"Leak via {sb_token}",
            service_name="auth-gateway",
            environment=Environment.PRODUCTION,
            description=f"Caller {phone_num} hit {ipv4_addr} using {bearer_token}",
            error_logs=f"groq={groq_token} hindsight={hsk_token} supabase={sb_token}",
            reported_severity=Severity.CRITICAL,
            metadata={"api_token": sb_token, "client_ip": ipv4_addr},
        ),
    )

    persisted_incidents_blob = json.dumps(fake_supa.tables["incidents"])
    for raw_sensitive in (sb_token, groq_token, hsk_token, bearer_token, "415-555-0199"):
        assert raw_sensitive not in persisted_incidents_blob
    # metadata.client_ip is redacted in DB; forensic network indicator in description stays restricted to admins.
    assert fake_supa.tables["incidents"][0]["metadata"]["client_ip"] == "[REDACTED]"
    assert ipv4_addr in fake_supa.tables["incidents"][0]["description"]
    assert "[REDACTED_SUPABASE_SECRET]" in persisted_incidents_blob
    assert "[REDACTED_GROQ_KEY]" in persisted_incidents_blob
    assert "[REDACTED_HINDSIGHT_KEY]" in persisted_incidents_blob

    captured_hindsight: list[dict[str, object]] = []

    def _capture(**kwargs: object) -> SimpleNamespace:
        captured_hindsight.append(kwargs)
        return SimpleNamespace(success=True, operation_id="op-redact-1")

    mock_sdk = MagicMock()
    mock_sdk.retain.side_effect = _capture
    hindsight_client = HindsightMemoryClient(
        api_key="hsk_" + "testkey1234567890abcd",
        base_url="http://127.0.0.1:9999",
    )
    hindsight_client._client = mock_sdk
    adapter = HindsightMemoryAdapter(
        settings=Settings(HINDSIGHT_API_KEY="hsk_" + "testkey1234567890abcd"),
        client=hindsight_client,
    )
    agent = IncidentAgentService(
        repository=supa_repo,
        memory_adapter=adapter,
        groq_analyzer=GroqIncidentAnalyzer(
            settings=Settings(GROQ_API_KEY="dummy-key"),
            client=FakeGroqSDKClient(),  # type: ignore[arg-type]
        ),
    )
    agent.process_feedback(
        inc,
        user_id,
        FeedbackCreateRequest(
            outcome=FeedbackOutcome.RESOLVED,
            confirmed_root_cause=f"Config dumped {sb_token} to stderr for {ipv4_addr}",
            successful_fix=f"Rotations triggered by oncall {phone_num} replacing {groq_token}",
            failed_fixes=[f"Tried replaying {bearer_token}"],
            engineer_notes=f"Incident contact: {phone_num}, key={hsk_token}",
            retain_in_memory=True,
        ),
    )

    feedback_blob = json.dumps(fake_supa.tables["incident_feedback"])
    mem_ref_blob = json.dumps(fake_supa.tables["memory_references"])
    hindsight_blob = json.dumps(captured_hindsight)
    for blob in (feedback_blob, mem_ref_blob, hindsight_blob):
        for raw_sensitive in (sb_token, groq_token, hsk_token, bearer_token, "415-555-0199", ipv4_addr):
            assert raw_sensitive not in blob

    with caplog.at_level(logging.INFO, logger="sentinel.audit"):
        log_audit_event(
            "security.redaction.test",
            service_role_key=sb_token,
            phone=phone_num,
            client_ip=ipv4_addr,
            detail=f"Attempted leak {groq_token} and {hsk_token}",
        )
    for raw_sensitive in (sb_token, groq_token, hsk_token, "415-555-0199", ipv4_addr):
        assert raw_sensitive not in caplog.text


def test_security_review_high_and_medium_regressions(
    user_id: UUID,
    org_id: UUID,
) -> None:
    import json
    from unittest.mock import MagicMock

    from backend.app.api.deps import get_repository
    from backend.app.core.logging import _sanitize_audit_value
    from backend.app.core.sanitization import (
        build_forensic_evidence,
        redact_for_external,
        redact_metadata_dict,
    )
    from backend.app.core.security import AuthenticatedUser, get_current_user
    from backend.app.main import create_app
    from backend.app.schemas.analysis import (
        AnalysisResponse,
        AnalyzeIncidentRequest,
        EvidenceReference,
        RecalledMemoryItem,
        RecommendedAction,
        RootCauseHypothesis,
    )
    from backend.app.schemas.common import ActionRiskLevel, ActionSource, AnalysisStatus, EvidenceType
    from backend.app.services.memory_adapter import MockMemoryAdapter
    from fastapi.testclient import TestClient
    from memory.schemas import MemoryRecord

    sb_token = "sb_secret_" + "serviceNameLeak123456"
    trunc_pem = "-----BEGIN " + "PRIVATE KEY-----\nMIIEvQIBADANBgkqhkiG9w0BAQE\ntruncated"

    # H1 + H2 + M1: truncated PEM, quoted secrets, prefixed secrets, URL with '@' in password, IPv6, prefixed IPv4
    raw_text = (
        f'{trunc_pem}\n'
        'password="my super secret pass" password=\'single quoted secret\' '
        'api_key: "secret with spaces" service_role_key="role with spaces" '
        'db_password=mysecretval MY_API_KEY=rawval123 authorization: raw-token-no-scheme '
        'postgres://user:p@ssword@db:5432/app '
        'ip_10.0.0.15 host-203.0.113.42 v6=2001:db8::1 '
        'err_415-555-0199 call 4155550199'
    )
    ext = redact_for_external(raw_text)
    for leaked in (
        "MIIEvQIBADANBgkqhkiG9w0BAQE",
        "my super secret pass",
        "single quoted secret",
        "secret with spaces",
        "role with spaces",
        "mysecretval",
        "rawval123",
        "raw-token-no-scheme",
        "p@ssword",
        "@ssword",
        "10.0.0.15",
        "203.0.113.42",
        "2001:db8::1",
        "415-555-0199",
        "4155550199",
    ):
        assert leaked not in ext

    # JSON log string keeps valid JSON syntax after redaction
    json_log = json.dumps({"password": "my super secret pass", "note": "ok"})
    parsed_log = json.loads(redact_for_external(json_log))
    assert parsed_log["password"] == "[REDACTED]"

    # H3: tuple, set, auth/authorization/api-key markers, and nested audit-log keys
    meta = redact_metadata_dict(
        {
            "notes": ({"api_key": "raw123"}, {"client_ip": "203.0.113.42"}),
            "tags": {"authorization: raw-auth-val", "clean"},
            "auth": "myrawauth",
            "authorization": "rawauthval",
            "x_api-key": "rawkey123",
            "headers": {"Authorization": "raw-header-token"},
            "author": "elena",
            "pipeline": "core-api",
        }
    )
    for leaked in ("raw123", "203.0.113.42", "raw-auth-val", "myrawauth", "rawauthval", "rawkey123", "raw-header-token"):
        assert leaked not in json.dumps(meta)
    assert meta["author"] == "elena"
    assert meta["pipeline"] == "core-api"

    audit_nested = _sanitize_audit_value(
        "details",
        {"nested_api_key": "raw123", "x_authorization": "raw", "service_role": "raw", "user_password": "raw"},
    )
    assert audit_nested == {
        "nested_api_key": "[REDACTED]",
        "x_authorization": "[REDACTED]",
        "service_role": "[REDACTED]",
        "user_password": "[REDACTED]",
    }

    # H4: forensic evidence representation preserves versions, CIDR, IMDS, telemetry IDs
    forensic = build_forensic_evidence(
        "PostgreSQL 15.4.1.0 subnet 10.0.0.0/24 imds=169.254.169.254 "
        "span_id=1234567890123 commit=1234567890123456 request_id=1234-5678-9012-3456 "
        "error_code=1.2.3.4 peer=203.0.113.42 key=" + sb_token
    )
    assert sb_token not in forensic.canonical_forensic
    assert "203.0.113.42" in forensic.canonical_forensic
    assert "203.0.113.42" not in forensic.redacted_display
    assert forensic.redaction_applied is True
    for preserved in (
        "PostgreSQL 15.4.1.0",
        "10.0.0.0/24",
        "169.254.169.254",
        "span_id=1234567890123",
        "commit=1234567890123456",
        "request_id=1234-5678-9012-3456",
        "error_code=1.2.3.4",
    ):
        assert preserved in forensic.canonical_forensic
        assert preserved in forensic.redacted_display

    # H5: service_name and save_analysis() defense-in-depth sanitization
    mem_repo = InMemoryIncidentRepository()
    admin_id = uuid4()
    member_id = uuid4()
    mem_repo.add_membership(admin_id, org_id, role="admin")
    mem_repo.add_membership(member_id, org_id, role="member")

    inc = mem_repo.create_incident(
        admin_id,
        IncidentCreateRequest(
            organization_id=org_id,
            title="Forensic test outage",
            service_name=f"svc-{sb_token}",
            environment=Environment.PRODUCTION,
            description="Client hit 203.0.113.42 during deploy",
            error_logs="ERROR timeout peer=203.0.113.42 key=" + sb_token,
            reported_severity=Severity.HIGH,
        ),
    )
    assert sb_token not in inc.service_name
    assert sb_token not in inc.error_logs
    assert "203.0.113.42" in inc.error_logs

    # Role-gated forensic visibility via API: admin sees peer IP, member gets redacted_display
    app = create_app()
    active_user = {"user": AuthenticatedUser(user_id=admin_id)}
    app.dependency_overrides[get_repository] = lambda: mem_repo
    app.dependency_overrides[get_current_user] = lambda: active_user["user"]
    client = TestClient(app)

    admin_detail = client.get(f"/api/v1/incidents/{inc.incident_id}")
    assert admin_detail.status_code == 200
    assert "203.0.113.42" in admin_detail.json()["error_logs"]

    active_user["user"] = AuthenticatedUser(user_id=member_id)
    member_detail = client.get(f"/api/v1/incidents/{inc.incident_id}")
    assert member_detail.status_code == 200
    assert "203.0.113.42" not in member_detail.json()["error_logs"]
    assert "[REDACTED_IP]" in member_detail.json()["error_logs"]

    saved_analysis = mem_repo.save_analysis(
        org_id,
        AnalysisResponse(
            analysis_id=uuid4(),
            incident_id=inc.incident_id,
            severity=Severity.HIGH,
            summary=f"Leak {sb_token} from 203.0.113.42",
            root_cause_hypotheses=[
                RootCauseHypothesis(
                    hypothesis=f"Hyp {sb_token}",
                    confidence=0.5,
                    is_verified=False,
                    rationale=f"Rat 203.0.113.42",
                )
            ],
            recommended_actions=[
                RecommendedAction(
                    step=1,
                    action=f"Rotate {sb_token}",
                    risk_level=ActionRiskLevel.REQUIRES_ENGINEER_APPROVAL,
                    source=ActionSource.GROQ_REASONING,
                )
            ],
            recalled_memories=[
                RecalledMemoryItem(
                    memory_id="mem-1",
                    service_name=f"svc-{sb_token}",
                    summary=f"Mem 203.0.113.42 {sb_token}",
                    verified=False,
                )
            ],
            evidence_references=[
                EvidenceReference(
                    type=EvidenceType.LOG_SIGNATURE,
                    reference_id="log_1",
                    excerpt=f"Exc {sb_token} 203.0.113.42",
                    timestamp=inc.created_at,
                )
            ],
            memory_enabled=True,
            analysis_status=AnalysisStatus.COMPLETED,
            warnings=[f"Warn {sb_token} 203.0.113.42"],
            model_used="openai/gpt-oss-120b",
            created_at=inc.created_at,
        ),
        user_id=admin_id,
    )
    analysis_blob = saved_analysis.model_dump_json()
    assert sb_token not in analysis_blob
    assert "203.0.113.42" not in analysis_blob

    # M4: mixed RECALL batch is verified=False and never stores memory_id in hindsight_document_id
    mem_adapter = MockMemoryAdapter()
    bank = mem_adapter.bank_id_for_org(str(org_id))
    mem_adapter._banks[bank] = [
        MemoryRecord(
            memory_id="mem-verified-1",
            incident_ref="inc-v",
            service_name=inc.service_name,
            text="timeout verified fix",
            verified=True,
            tags=["verified:true", "epistemic:verified"],
        ),
        MemoryRecord(
            memory_id="mem-unverified-2",
            incident_ref="inc-u",
            service_name=inc.service_name,
            text="timeout unverified note",
            verified=False,
            tags=["verified:false", "epistemic:hypothesis"],
        ),
    ]
    agent = IncidentAgentService(
        repository=mem_repo,
        memory_adapter=mem_adapter,
        groq_analyzer=GroqIncidentAnalyzer(
            settings=Settings(GROQ_API_KEY="dummy-key"),
            client=FakeGroqSDKClient(),  # type: ignore[arg-type]
        ),
    )
    agent.analyze_incident(
        inc,
        AnalyzeIncidentRequest(memory_enabled=True, include_reflect=False),
        user_id=admin_id,
        persist=True,
    )
    recall_refs = [
        r for r in mem_repo.list_memory_references(inc.incident_id, user_id=admin_id) if r.operation == "recall"
    ]
    assert len(recall_refs) == 1
    assert recall_refs[0].verified is False
    assert recall_refs[0].hindsight_document_id is None

    # M4: resolved feedback without root cause/fix must NOT auto-close incident
    agent.process_feedback(
        inc,
        admin_id,
        FeedbackCreateRequest(
            outcome=FeedbackOutcome.RESOLVED,
            confirmed_root_cause=None,
            successful_fix=None,
            engineer_notes="Checking later",
            retain_in_memory=False,
        ),
    )
    refreshed_inc = mem_repo.get_incident(inc.incident_id, user_id=admin_id)
    assert refreshed_inc is not None and refreshed_inc.status != "resolved"

    # M6: distinct secret-bearing feedback submissions do NOT collide on idempotency key
    fb_a = agent.process_feedback(
        inc,
        admin_id,
        FeedbackCreateRequest(
            outcome=FeedbackOutcome.RESOLVED,
            confirmed_root_cause="Rotated key=" + "sb_secret_" + "firstSecret123456",
            successful_fix="Done",
            retain_in_memory=True,
        ),
    )
    fb_b = agent.process_feedback(
        inc,
        admin_id,
        FeedbackCreateRequest(
            outcome=FeedbackOutcome.RESOLVED,
            confirmed_root_cause="Rotated key=" + "sb_secret_" + "secondSecret98765",
            successful_fix="Done",
            retain_in_memory=True,
        ),
    )
    assert fb_a.feedback_id != fb_b.feedback_id
    job_a = mem_repo.get_feedback_retention_job(organization_id=org_id, feedback_id=fb_a.feedback_id, user_id=admin_id)
    job_b = mem_repo.get_feedback_retention_job(organization_id=org_id, feedback_id=fb_b.feedback_id, user_id=admin_id)
    assert job_a is not None and job_b is not None
    assert job_a.idempotency_key != job_b.idempotency_key

    # M6: AppError sanitizes str(exc) and nested details; Supabase repo breaks raw exception chains
    err = AppError(500, "TEST", f"Leak {sb_token}", details={"api_key": sb_token, "nested": {"client_ip": "203.0.113.42"}})
    assert sb_token not in str(err)
    assert sb_token not in json.dumps(err.details)
    assert "203.0.113.42" not in json.dumps(err.details)

    broken_client = MagicMock()
    broken_client.table.side_effect = RuntimeError(f"PostgREST failed with {sb_token}")
    broken_supa = SupabaseIncidentRepository(
        settings=Settings(
            SUPABASE_URL="https://demo-project.supabase.co",
            SUPABASE_SERVICE_ROLE_KEY="service-role-test",
        ),
        client=broken_client,
    )
    with pytest.raises(AppError) as db_exc:
        broken_supa.get_user_organization_ids(admin_id)
    assert db_exc.value.__cause__ is None
    assert db_exc.value.__suppress_context__ is True
    assert sb_token not in str(db_exc.value)


def test_final_review_defect_regressions_role_pem_redaction_audit_and_chaining(
    org_id: UUID,
) -> None:
    import json
    import logging
    from io import StringIO
    from unittest.mock import MagicMock

    import httpx
    from backend.app.api.deps import get_repository
    from backend.app.core.logging import get_audit_logger, log_audit_event
    from backend.app.core.sanitization import redact_for_external
    from backend.app.core.security import AuthenticatedUser, SupabaseAuthVerifier, get_current_user
    from backend.app.main import create_app
    from backend.app.schemas.common import Environment, Severity
    from backend.app.schemas.incidents import IncidentCreateRequest
    from backend.app.services.incident_agent import IncidentAgentService
    from backend.app.services.memory_adapter import MemoryAdapter
    from fastapi.testclient import TestClient

    # 1. POST /api/v1/incidents returns canonical forensic indicators to owner/admin and redacted to member
    repo = InMemoryIncidentRepository()
    owner_id, admin_id, member_id, other_org_id = uuid4(), uuid4(), uuid4(), uuid4()
    repo.add_membership(owner_id, org_id, role="owner")
    repo.add_membership(admin_id, org_id, role="admin")
    repo.add_membership(member_id, org_id, role="member")
    repo.add_membership(owner_id, other_org_id, role="member")

    app = create_app()
    active_user = {"user": AuthenticatedUser(user_id=owner_id)}
    app.dependency_overrides[get_repository] = lambda: repo
    app.dependency_overrides[get_current_user] = lambda: active_user["user"]
    client = TestClient(app)

    sb_token = "sb_secret_" + "postCreateLeak12345"
    create_body = {
        "organization_id": str(org_id),
        "title": "Edge outage 203.0.113.42",
        "service_name": "edge-gw-203.0.113.42",
        "environment": "production",
        "description": "Traffic spike from 203.0.113.42 during rollout",
        "error_logs": f"ERROR peer=203.0.113.42 PostgreSQL 15.4.1.0 key={sb_token}",
        "reported_severity": "high",
    }

    # Owner receives canonical forensic IP in error_logs/description, never raw secret, and external-redacted service_name
    owner_res = client.post("/api/v1/incidents", json=create_body)
    assert owner_res.status_code == 201
    owner_json = owner_res.json()
    assert "203.0.113.42" in owner_json["error_logs"]
    assert "203.0.113.42" in owner_json["description"]
    assert "PostgreSQL 15.4.1.0" in owner_json["error_logs"]
    assert sb_token not in owner_json["error_logs"]
    assert "203.0.113.42" not in owner_json["service_name"]
    assert "203.0.113.42" not in owner_json["title"]

    # Admin receives canonical forensic indicators
    active_user["user"] = AuthenticatedUser(user_id=admin_id)
    admin_res = client.post("/api/v1/incidents", json=create_body)
    assert admin_res.status_code == 201
    assert "203.0.113.42" in admin_res.json()["error_logs"]
    assert "203.0.113.42" in admin_res.json()["description"]

    # Ordinary member receives redacted indicators
    active_user["user"] = AuthenticatedUser(user_id=member_id)
    member_res = client.post("/api/v1/incidents", json=create_body)
    assert member_res.status_code == 201
    member_json = member_res.json()
    assert "203.0.113.42" not in member_json["error_logs"]
    assert "[REDACTED_IP]" in member_json["error_logs"]
    assert "203.0.113.42" not in member_json["description"]
    assert "203.0.113.42" not in member_json["service_name"]

    # Legacy stored row with IP in service_name is redacted on GET /api/v1/incidents for member and mixed-role multi-org
    inc_id = UUID(owner_json["incident_id"])
    with repo._lock:
        repo._incidents[inc_id] = repo._incidents[inc_id].model_copy(
            update={"service_name": "legacy-203.0.113.42", "title": "Legacy 203.0.113.42"}
        )

    member_list = client.get("/api/v1/incidents", params={"organization_id": str(org_id)})
    assert member_list.status_code == 200
    assert "203.0.113.42" not in json.dumps(member_list.json()["items"])

    # Owner in org_id gets unredacted list item when scoped to org_id, redacted when mixed with other_org_id (member)
    active_user["user"] = AuthenticatedUser(user_id=owner_id)
    owner_scoped_list = client.get("/api/v1/incidents", params={"organization_id": str(org_id)})
    assert owner_scoped_list.status_code == 200
    assert any(item["service_name"] == "legacy-203.0.113.42" for item in owner_scoped_list.json()["items"])

    mixed_list = client.get("/api/v1/incidents")
    assert mixed_list.status_code == 200
    assert "203.0.113.42" not in json.dumps(mixed_list.json()["items"])

    # 2. Truncated encrypted PEM, JSON-escaped PEM, and short inline base64
    pem_prefix = "-----BEGIN "
    proc_pem = (
        f"{pem_prefix}RSA PRIVATE KEY-----\n"
        "Proc-Type: 4,ENCRYPTED\n"
        "DEK-Info: AES-128-CBC,ABC123\n\n"
        "MIIEowIBAAKCAQEA0Z3VS5JJcds3xfn/ygWyF8"
    )
    comment_pem = (
        f"{pem_prefix}PRIVATE KEY-----\n"
        "Comment: sensitive-user-comment\n"
        "MIIEvgIBADANBgkqhkiG9w0BAQEFAASCBK"
    )
    json_pem = '{"k":"' + f"{pem_prefix}PRIVATE KEY-----\\nMIIEvgIBADANBgkqhkiG9w0BAQEFAASCBK" + '"}'
    inline_pem = f"{pem_prefix}EC PRIVATE KEY----- MIIEowIBAA next=ok\n2026-12-18T10:00:00Z ERROR boom\npassword=\"secret\""

    for raw, forbidden in (
        (proc_pem, ("Proc-Type", "AES-128-CBC", "MIIEow")),
        (comment_pem, ("sensitive-user-comment", "MIIEvg")),
        (json_pem, ("MIIEvg",)),
        (inline_pem, ("MIIEow", "secret")),
    ):
        red = redact_for_external(raw)
        for token in forbidden:
            assert token not in red
    assert json.loads(redact_for_external(json_pem))["k"] == "[REDACTED_PRIVATE_KEY]"
    inline_red = redact_for_external(inline_pem)
    assert "next=ok" in inline_red
    assert "2026-12-18T10:00:00Z" in inline_red
    assert 'password="[REDACTED]"' in inline_red

    # 3. Escaped quotes, new KV names, query ?token=, empty-user URL, short Bearer/Basic, no false positives
    cases = (
        ('password="foo\\"bar baz secret123"', "secret123"),
        ("password='foo\\'bar baz secret123'", "secret123"),
        ("service_role=raw_role_secret", "raw_role_secret"),
        ("db_dsn=raw_dsn_secret", "raw_dsn_secret"),
        ("connection_string=raw_conn_secret", "raw_conn_secret"),
        ("token=raw_bare_token_99", "raw_bare_token_99"),
        ("https://api.example.com/hook?token=raw_q_tok&env=prod", "raw_q_tok"),
        ("redis://:redispass123@localhost:6379/0", "redispass123"),
        ("Authorization: Bearer abc123", "abc123"),
        ("Authorization: Basic abcd", "abcd"),
        ("prefix_" + sb_token, sb_token),
    )
    for raw, leaked in cases:
        assert leaked not in redact_for_external(raw)
    assert "&env=prod" in redact_for_external("https://api.example.com/hook?token=raw_q_tok&env=prod")
    assert redact_for_external("tokenizer=bpe tokens=1500 token_count=42") == "tokenizer=bpe tokens=1500 token_count=42"

    # 4. Central audit log redact-before-truncate across index 300 + Supabase repo passes full str(exc)
    gsk_token = "gsk_" + "12345678901234567890"
    buf = StringIO()
    logger = get_audit_logger()
    handler = logging.StreamHandler(buf)
    logger.addHandler(handler)
    try:
        log_audit_event("database.error", operation="concat", error=("x" * 288) + sb_token)
        log_audit_event("database.error", operation="spaced", error=("x " * 142) + gsk_token)

        broken_client = MagicMock()
        broken_client.table.side_effect = RuntimeError(("e " * 144) + sb_token)
        broken_supa = SupabaseIncidentRepository(
            settings=Settings(
                SUPABASE_URL="https://demo-project.supabase.co",
                SUPABASE_SERVICE_ROLE_KEY="service-role-test",
            ),
            client=broken_client,
        )
        with pytest.raises(AppError):
            broken_supa.get_user_organization_ids(owner_id)
    finally:
        logger.removeHandler(handler)
    logged = buf.getvalue()
    assert "sb_secret_" not in logged
    assert "gsk_" not in logged
    for line in logged.strip().splitlines():
        assert len(json.loads(line)["error"]) <= 300

    # 5. IncidentAgentService passes redacted service_name into RecallQuery and ReflectQuery
    captured: list[tuple[str, str | None]] = []

    class CapturingMemoryAdapter:
        def bank_id_for_org(self, organization_id: str) -> str:
            return f"sentinel-{organization_id}"

        def recall(self, query: Any) -> Any:
            captured.append(("recall", query.service_name))
            from memory.schemas import MemoryOperationStatus, RecallResult
            return RecallResult(status=MemoryOperationStatus.SUCCESS, bank_id="b", memories=[])

        def reflect(self, query: Any) -> Any:
            captured.append(("reflect", query.service_name))
            from memory.schemas import MemoryOperationStatus, ReflectResult
            return ReflectResult(status=MemoryOperationStatus.SUCCESS, bank_id="b", insight_text=None)

        def retain_feedback(self, payload: Any, *, document_id: str | None = None) -> Any:
            raise NotImplementedError

    raw_legacy_inc = repo.create_incident(
        owner_id,
        IncidentCreateRequest(
            organization_id=org_id,
            title="Legacy service check",
            service_name="svc-ok",
            environment=Environment.PRODUCTION,
            description="Checking recall and reflect redaction",
            error_logs="ERROR timeout",
            reported_severity=Severity.MEDIUM,
        ),
    ).model_copy(update={"service_name": f"svc-203.0.113.42-{sb_token}"})
    cap_adapter: MemoryAdapter = CapturingMemoryAdapter()  # type: ignore[assignment]
    agent = IncidentAgentService(
        repository=repo,
        memory_adapter=cap_adapter,
        groq_analyzer=GroqIncidentAnalyzer(
            settings=Settings(GROQ_API_KEY="dummy-key"),
            client=FakeGroqSDKClient(),  # type: ignore[arg-type]
        ),
    )
    agent.get_incident_memories(raw_legacy_inc, user_id=owner_id, refresh=True)
    assert len(captured) == 2
    for _, svc in captured:
        assert svc is not None
        assert "203.0.113.42" not in svc
        assert sb_token not in svc

    # 7. SupabaseAuthVerifier breaks raw exception chains on HTTP, JSON, banned_until, and UUID errors
    verifier = SupabaseAuthVerifier(
        settings=Settings(
            SUPABASE_URL="https://demo-project.supabase.co",
            SUPABASE_ANON_KEY="anon-key-for-unit-test",
        )
    )
    for exc_factory, expected_code in (
        (lambda: httpx.ConnectError("http://internal?token=raw-secret"), "AUTH_UNAVAILABLE"),
        (lambda: None, "AUTH_UNAVAILABLE"),
        (lambda: "bad-ban", "FORBIDDEN"),
        (lambda: "bad-uuid", "INVALID_TOKEN"),
    ):
        fake_resp = MagicMock()
        fake_resp.status_code = 200
        mode = exc_factory()
        if isinstance(mode, Exception):
            fake_client = MagicMock()
            fake_client.__enter__.return_value.get.side_effect = mode
        else:
            fake_client = MagicMock()
            fake_client.__enter__.return_value.get.return_value = fake_resp
            if mode is None:
                fake_resp.json.side_effect = ValueError("raw-secret-json")
            elif mode == "bad-ban":
                fake_resp.json.return_value = {"id": str(owner_id), "banned_until": "not-a-date"}
            else:
                fake_resp.json.return_value = {"id": "not-a-uuid"}
        with pytest.MonkeyPatch.context() as mp:
            mp.setattr(httpx, "Client", lambda *a, **kw: fake_client)
            with pytest.raises(AppError) as auth_exc:
                verifier.verify_token("dummy-jwt")
        assert auth_exc.value.code == expected_code
        assert auth_exc.value.__cause__ is None
        assert auth_exc.value.__suppress_context__ is True


def test_quoted_authorization_tokens_and_concatenated_provider_prefixes() -> None:
    import json
    import logging
    from io import StringIO

    from backend.app.core.logging import get_audit_logger, log_audit_event
    from backend.app.core.sanitization import redact_for_external

    # Fix 1: quoted and unquoted Authorization Bearer/Basic tokens, idempotency, and JSON safety
    assert redact_for_external('Authorization: Bearer "abc123"') == 'Authorization: Bearer "[REDACTED]"'
    assert redact_for_external("Authorization: Basic 'abcd'") == "Authorization: Basic '[REDACTED]'"
    assert redact_for_external("Authorization: Bearer abc123") == "Authorization: Bearer [REDACTED]"
    assert redact_for_external("Authorization: Basic abcd") == "Authorization: Basic [REDACTED]"
    assert (
        redact_for_external('Authorization: Bearer "abc123" status=ok')
        == 'Authorization: Bearer "[REDACTED]" status=ok'
    )
    for already_redacted in (
        'Authorization: Bearer "[REDACTED]"',
        "Authorization: Basic '[REDACTED]'",
        "Authorization: Bearer [REDACTED_TOKEN]",
        'Authorization: "Bearer [REDACTED_TOKEN]"',
    ):
        assert redact_for_external(already_redacted) == already_redacted

    json_payload = '{"authorization": "Bearer \\"abc123\\"", "ok": true}'
    parsed = json.loads(redact_for_external(json_payload))
    assert parsed == {"authorization": 'Bearer "[REDACTED]"', "ok": True}

    json_plain = '{"authorization": "Bearer abc123", "ok": true}'
    assert json.loads(redact_for_external(json_plain)) == {
        "authorization": "Bearer [REDACTED]",
        "ok": True,
    }

    # Fix 2: concatenated provider prefixes (ghp_, AKIA, sk-, eyJ) and audit-log boundary >300 chars
    ghp_tok = "ghp_" + "12345678901234567890"
    akia_tok = "AKIA" + "IOSFODNN7EXAMPLE"
    sk_tok = "sk-" + "12345678901234567890"
    jwt_tok = "eyJ" + "hbGciOiJIUzI1NiJ9.abcdefghijkl.xyz987654321"
    for label, tok, marker in (
        ("ghp", ghp_tok, "ghp_"),
        ("akia", akia_tok, "AKIA"),
        ("sk", sk_tok, "sk-"),
        ("jwt", jwt_tok, "eyJ"),
    ):
        red = redact_for_external(f"prefix_{tok}")
        assert marker not in red, f"{label} leaked in {red!r}"

    buf = StringIO()
    logger = get_audit_logger()
    handler = logging.StreamHandler(buf)
    logger.addHandler(handler)
    try:
        for op, pad, tok in (
            ("ghp_after_300", 305, ghp_tok),
            ("akia_after_300", 305, akia_tok),
            ("sk_after_300", 305, sk_tok),
            ("jwt_after_300", 305, jwt_tok),
            ("ghp_span_300", 290, ghp_tok),
            ("akia_span_300", 290, akia_tok),
            ("sk_span_300", 290, sk_tok),
            ("jwt_span_300", 290, jwt_tok),
        ):
            log_audit_event("database.error", operation=op, error=("x" * pad) + tok)
    finally:
        logger.removeHandler(handler)
    lines = buf.getvalue().strip().splitlines()
    assert len(lines) == 8
    for line in lines:
        error_val = json.loads(line)["error"]
        assert len(error_val) <= 300
        for marker in ("ghp_", "AKIA", "sk-", "eyJ"):
            assert marker not in error_val
