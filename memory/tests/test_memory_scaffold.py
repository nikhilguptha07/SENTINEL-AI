"""Offline scaffold tests verifying the memory package imports and isolation helpers."""

from memory import (
    FeedbackMemoryPayload,
    HindsightMemoryClient,
    MemoryOperationStatus,
    RecallQuery,
    ReflectQuery,
    build_org_bank_id,
    recall_similar_incidents,
    reflect_incident_patterns,
)
from memory.feedback import format_feedback_narrative


def test_org_bank_id_isolation() -> None:
    org_a = build_org_bank_id("org-alpha-123")
    org_b = build_org_bank_id("org-beta-456")
    assert org_a == "sentinel-org-org-alpha-123"
    assert org_b == "sentinel-org-org-beta-456"
    assert org_a != org_b


def test_recall_and_reflect_bypass_when_memory_disabled() -> None:
    recall_res = recall_similar_incidents(
        RecallQuery(organization_id="org-1", query="503 timeout", memory_enabled=False)
    )
    reflect_res = reflect_incident_patterns(
        ReflectQuery(organization_id="org-1", query="recurring 503", memory_enabled=False)
    )
    assert recall_res.status == MemoryOperationStatus.SKIPPED_DISABLED
    assert recall_res.memories == []
    assert reflect_res.status == MemoryOperationStatus.SKIPPED_DISABLED
    assert reflect_res.insight_text is None


def test_client_unconfigured_degrades_gracefully() -> None:
    client = HindsightMemoryClient(api_key="")
    assert client.is_configured is False
    recall_res = recall_similar_incidents(
        RecallQuery(organization_id="org-1", query="503 timeout", memory_enabled=True),
        client=client,
    )
    assert recall_res.status == MemoryOperationStatus.UNAVAILABLE
    assert recall_res.warnings


def test_feedback_narrative_marks_verified_and_failed_fixes() -> None:
    narrative = format_feedback_narrative(
        FeedbackMemoryPayload(
            organization_id="org-1",
            incident_id="inc-a",
            service_name="payment-service",
            symptoms="HTTP 503 HikariPool timeout",
            outcome="resolved",
            confirmed_root_cause="Leaked checkout transaction",
            successful_fix="Closed transaction context and tuned pool size",
            failed_fixes=["Pod restart only fixed issue for 4 minutes"],
        )
    )
    assert "[VERIFIED ROOT CAUSE]" in narrative
    assert "[SUCCESSFUL FIX]" in narrative
    assert "[FAILED FIX - AVOID]" in narrative
