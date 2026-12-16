"""Offline tests for Memory ON/OFF isolation, Hindsight degradation, and agent behavior."""

from __future__ import annotations

from uuid import UUID

import httpx

from backend.app.core.config import Settings
from backend.app.repositories.memory_repo import InMemoryIncidentRepository
from backend.app.schemas.analysis import AnalyzeIncidentRequest
from backend.app.schemas.common import AnalysisStatus, Environment, FeedbackOutcome, Severity
from backend.app.schemas.feedback import FeedbackCreateRequest
from backend.app.schemas.incidents import IncidentCreateRequest
from backend.app.services.groq_service import GroqIncidentAnalyzer
from backend.app.services.incident_agent import IncidentAgentService
from backend.app.services.memory_adapter import HindsightMemoryAdapter, MockMemoryAdapter
from backend.tests.conftest import FakeGroqSDKClient
from groq import APIConnectionError
from memory import FeedbackMemoryPayload, RecallQuery, RecallResult, ReflectQuery, ReflectResult, RetainResult


class SpyMemoryAdapter:
    """Spy wrapper recording whether recall/reflect/retain were ever called."""

    def __init__(self, inner: MockMemoryAdapter) -> None:
        self._inner = inner
        self.recall_calls = 0
        self.reflect_calls = 0
        self.retain_calls = 0

    def bank_id_for_org(self, organization_id: str) -> str:
        return self._inner.bank_id_for_org(organization_id)

    def recall(self, query: RecallQuery) -> RecallResult:
        self.recall_calls += 1
        return self._inner.recall(query)

    def reflect(self, query: ReflectQuery) -> ReflectResult:
        self.reflect_calls += 1
        return self._inner.reflect(query)

    def retain_feedback(self, payload: FeedbackMemoryPayload) -> RetainResult:
        self.retain_calls += 1
        return self._inner.retain_feedback(payload)


def _create_sample_incident(repo: InMemoryIncidentRepository, user_id: UUID, org_id: UUID):
    return repo.create_incident(
        user_id,
        IncidentCreateRequest(
            organization_id=org_id,
            title="Payment service returning HTTP 503 on checkout",
            service_name="payment-service",
            environment=Environment.PRODUCTION,
            description="Checkout requests failing intermittently with 503 after traffic surge.",
            error_logs="2026-12-16T05:21:10Z ERROR HikariPool-1 - Connection is not available, request timed out after 30000ms.",
            reported_severity=Severity.HIGH,
            metadata={"region": "ap-south-1"},
        ),
    )


def test_memory_disabled_strictly_bypasses_hindsight_calls(
    test_settings: Settings,
    memory_repo: InMemoryIncidentRepository,
    user_id: UUID,
    org_id: UUID,
) -> None:
    spy_memory = SpyMemoryAdapter(MockMemoryAdapter())
    # Seed a memory directly so we prove memory_enabled=False ignores even populated banks.
    spy_memory._inner.retain_feedback(
        FeedbackMemoryPayload(
            organization_id=str(org_id),
            incident_id="inc-prev",
            service_name="payment-service",
            symptoms="HTTP 503 HikariPool timeout",
            outcome="resolved",
            confirmed_root_cause="Unclosed checkout DB session",
            successful_fix="Closed transaction context",
        )
    )
    agent = IncidentAgentService(
        repository=memory_repo,
        memory_adapter=spy_memory,
        groq_analyzer=GroqIncidentAnalyzer(settings=test_settings, client=FakeGroqSDKClient()),  # type: ignore[arg-type]
    )
    incident = _create_sample_incident(memory_repo, user_id, org_id)

    result = agent.analyze_incident(
        incident,
        AnalyzeIncidentRequest(memory_enabled=False, include_reflect=True),
        user_id=user_id,
    )

    assert spy_memory.recall_calls == 0
    assert spy_memory.reflect_calls == 0
    assert result.memory_enabled is False
    assert result.recalled_memories == []
    assert result.analysis_status == AnalysisStatus.COMPLETED
    assert all(h.is_verified is False for h in result.root_cause_hypotheses)


def test_memory_enabled_recalls_and_reflects_within_org_only(
    test_settings: Settings,
    memory_repo: InMemoryIncidentRepository,
    user_id: UUID,
    org_id: UUID,
    other_org_id: UUID,
) -> None:
    mock_mem = MockMemoryAdapter()
    agent = IncidentAgentService(
        repository=memory_repo,
        memory_adapter=mock_mem,
        groq_analyzer=GroqIncidentAnalyzer(settings=test_settings, client=FakeGroqSDKClient()),  # type: ignore[arg-type]
    )

    inc_a = _create_sample_incident(memory_repo, user_id, org_id)
    fb_resp = agent.process_feedback(
        inc_a,
        user_id,
        FeedbackCreateRequest(
            outcome=FeedbackOutcome.RESOLVED,
            confirmed_root_cause="Unclosed DB session in checkout retry path.",
            successful_fix="Released transaction context and tuned pool max_size to 25.",
            failed_fixes=["Restarting pods only restored service for 4 minutes."],
            recommendation_helpful=True,
            retain_in_memory=True,
        ),
    )
    assert fb_resp.memory_retained is True
    assert fb_resp.memory_reference_id is not None

    # Same org Incident B recalls Incident A
    inc_b = _create_sample_incident(memory_repo, user_id, org_id)
    res_b = agent.analyze_incident(
        inc_b,
        AnalyzeIncidentRequest(memory_enabled=True, include_reflect=True),
        user_id=user_id,
    )
    assert res_b.analysis_status == AnalysisStatus.COMPLETED
    assert len(res_b.recalled_memories) == 1
    assert any(ref.type == "hindsight_recall" for ref in res_b.evidence_references)
    assert any(ref.type == "hindsight_reflect" for ref in res_b.evidence_references)

    # Other org cannot recall org A's memories
    memory_repo.add_membership(user_id, other_org_id)
    inc_other = _create_sample_incident(memory_repo, user_id, other_org_id)
    res_other = agent.analyze_incident(
        inc_other,
        AnalyzeIncidentRequest(memory_enabled=True, include_reflect=True),
        user_id=user_id,
    )
    assert res_other.recalled_memories == []


def test_hindsight_unavailable_degrades_gracefully_and_groq_failure_marks_failed(
    memory_repo: InMemoryIncidentRepository,
    user_id: UUID,
    org_id: UUID,
) -> None:
    unconfigured_settings = Settings(
        GROQ_API_KEY="dummy-groq-test-key",
        HINDSIGHT_API_KEY="",
        MEMORY_ADAPTER_MODE="hindsight",
        STORAGE_BACKEND_MODE="memory",
    )
    hindsight_adapter = HindsightMemoryAdapter(settings=unconfigured_settings)
    agent = IncidentAgentService(
        repository=memory_repo,
        memory_adapter=hindsight_adapter,
        groq_analyzer=GroqIncidentAnalyzer(
            settings=unconfigured_settings,
            client=FakeGroqSDKClient(),  # type: ignore[arg-type]
        ),
    )
    incident = _create_sample_incident(memory_repo, user_id, org_id)
    degraded = agent.analyze_incident(
        incident,
        AnalyzeIncidentRequest(memory_enabled=True, include_reflect=True),
        user_id=user_id,
    )
    assert degraded.analysis_status == AnalysisStatus.DEGRADED_NO_MEMORY
    assert degraded.recalled_memories == []
    assert degraded.warnings

    # Now simulate Groq failure as well
    req = httpx.Request("POST", "https://api.groq.com/openai/v1/chat/completions")
    failing_groq = FakeGroqSDKClient(
        responses=[APIConnectionError(request=req), APIConnectionError(request=req)]
    )
    failing_agent = IncidentAgentService(
        repository=memory_repo,
        memory_adapter=MockMemoryAdapter(),
        groq_analyzer=GroqIncidentAnalyzer(
            settings=unconfigured_settings,
            client=failing_groq,  # type: ignore[arg-type]
        ),
    )
    failed = failing_agent.analyze_incident(
        incident,
        AnalyzeIncidentRequest(memory_enabled=False, include_reflect=False),
        user_id=user_id,
    )
    assert failed.analysis_status == AnalysisStatus.FAILED
    assert failed.root_cause_hypotheses == []
    assert any(ref.type == "log_signature" for ref in failed.evidence_references)
    assert failed.warnings
