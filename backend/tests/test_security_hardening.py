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
