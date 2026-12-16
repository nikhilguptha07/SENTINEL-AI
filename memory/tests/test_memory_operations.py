"""Offline unit tests for retain, recall, reflect, feedback, and Incident A -> B demo flow."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from memory import (
    FeedbackMemoryPayload,
    HindsightMemoryClient,
    IncidentMemoryRecord,
    MemoryOperationStatus,
    RecallQuery,
    ReflectQuery,
    RetainRequest,
    aprocess_engineer_feedback,
    arecall_similar_incidents,
    areflect_incident_patterns,
    aretain_incident_memory,
    process_engineer_feedback,
    recall_similar_incidents,
    reflect_incident_patterns,
    retain_incident_memory,
    retain_structured_incident,
)

REPO_ROOT = Path(__file__).resolve().parents[2]


class _InMemoryFakeHindsightSDK:
    """Stateful in-memory Hindsight SDK stand-in to verify bank isolation & restart persistence."""

    def __init__(self, backing_store: dict[str, list[dict]]) -> None:
        self._store = backing_store

    def retain(self, **kwargs):
        bank_id = kwargs["bank_id"]
        records = self._store.setdefault(bank_id, [])
        doc_id = kwargs.get("document_id")
        # Simulate upsert when update_mode == 'replace' and document_id matches
        if doc_id and kwargs.get("update_mode") == "replace":
            records[:] = [r for r in records if r.get("document_id") != doc_id]
        records.append(
            {
                "id": f"mem-{len(records) + 1}",
                "text": kwargs["content"],
                "metadata": kwargs.get("metadata") or {},
                "tags": kwargs.get("tags") or [],
                "document_id": doc_id,
                "occurred_start": kwargs["timestamp"].isoformat()
                if hasattr(kwargs.get("timestamp"), "isoformat")
                else kwargs.get("timestamp"),
            }
        )
        return SimpleNamespace(success=True, bank_id=bank_id, items_count=1, operation_id=None)

    def recall(self, **kwargs):
        bank_id = kwargs["bank_id"]
        query_lower = kwargs["query"].lower()
        filter_tags = set(kwargs.get("tags") or [])
        tags_match = kwargs.get("tags_match", "any")
        records = self._store.get(bank_id, [])

        matched = []
        for rec in records:
            rec_tags = set(rec.get("tags") or [])
            if filter_tags:
                if tags_match == "all_strict" and not filter_tags.issubset(rec_tags):
                    continue
                if tags_match == "any_strict" and not (filter_tags & rec_tags):
                    continue
            text_lower = rec["text"].lower()
            overlap = sum(1 for tok in query_lower.split() if len(tok) > 2 and tok in text_lower)
            score = min(0.99, 0.4 + 0.1 * overlap)
            matched.append(
                SimpleNamespace(
                    id=rec["id"],
                    text=rec["text"],
                    metadata=rec["metadata"],
                    tags=rec["tags"],
                    document_id=rec["document_id"],
                    occurred_start=rec["occurred_start"],
                    scores=SimpleNamespace(final=score, semantic=score, reranker=score, keyword=0.5),
                )
            )
        return SimpleNamespace(results=matched)

    def reflect(self, **kwargs):
        bank_id = kwargs["bank_id"]
        records = self._store.get(bank_id, [])
        if not records:
            return SimpleNamespace(text="")
        summary = " | ".join(r["text"].splitlines()[0] for r in records[:3])
        return SimpleNamespace(
            text=f"Historical insight from {len(records)} memory record(s): {summary}"
        )


def _make_configured_client(mock_sdk: object) -> HindsightMemoryClient:
    client = HindsightMemoryClient(api_key="hsk_" + "dummy_test_key_1234567890")
    client._client = mock_sdk
    return client


def test_retain_redacts_secrets_and_enforces_hypothesis_tags() -> None:
    mock_sdk = MagicMock()
    mock_sdk.retain.return_value = SimpleNamespace(
        success=True, bank_id="sentinel-org-org-1", items_count=1, operation_id="op-123"
    )
    client = _make_configured_client(mock_sdk)
    fake_groq = "gsk_" + "1234567890abcdefghij"

    result = retain_incident_memory(
        RetainRequest(
            organization_id="org-1",
            incident_id="inc-42",
            service_name="payment-service",
            content=f"Error with DB postgres://user:topsecret@db:5432/app and {fake_groq}",
            verified=False,
            tags=["verified:true", "severity:high"],
            metadata={"api_key": "raw-secret", "region": "ap-south-1"},
        ),
        client=client,
    )

    assert result.status == MemoryOperationStatus.SUCCESS
    assert result.document_id == "op-123"
    sent = mock_sdk.retain.call_args.kwargs
    assert "topsecret" not in sent["content"]
    assert "gsk_1234567890" not in sent["content"]
    assert sent["metadata"]["api_key"] == "[REDACTED]"
    assert sent["metadata"]["verified"] == "false"
    assert "verified:false" in sent["tags"]
    assert "epistemic:hypothesis" in sent["tags"]
    assert "verified:true" not in sent["tags"]


def test_structured_incident_distinguishes_verified_from_unverified() -> None:
    mock_sdk = MagicMock()
    mock_sdk.retain.return_value = SimpleNamespace(success=True, operation_id=None)
    client = _make_configured_client(mock_sdk)

    unverified_record = IncidentMemoryRecord(
        organization_id="org-1",
        incident_id="inc-unv",
        service_name="payment-service",
        symptoms="HTTP 503 timeout",
        confirmed_root_cause="Should not be labeled verified",
        successful_remediation="Should not be labeled successful",
        verified=False,
        outcome="investigating",
    )
    retain_structured_incident(unverified_record, client=client)
    sent_content = mock_sdk.retain.call_args.kwargs["content"]
    assert "[VERIFIED ROOT CAUSE]" not in sent_content
    assert "[UNVERIFIED HYPOTHESIS - NOT CONFIRMED]" in sent_content
    assert "[SUCCESSFUL FIX]" not in sent_content


def test_recall_maps_records_clamps_scores_and_sanitizes_text() -> None:
    mock_sdk = MagicMock()
    mock_sdk.recall.return_value = SimpleNamespace(
        results=[
            SimpleNamespace(
                id="mem-low",
                text="Other service issue",
                metadata={"incident_id": "inc-0", "service_name": "auth-service", "verified": "false"},
                tags=["service:auth-service", "verified:false"],
                occurred_start="2026-12-01T00:00:00Z",
                scores=SimpleNamespace(final=0.95),
            ),
            SimpleNamespace(
                id="mem-best",
                text="\x00Verified fix for payment-service with Bearer "
                + ".".join(["eyJhbGciOiJIUzI1NiJ9", "abc1234567890", "sig1234567890"]),
                metadata={
                    "incident_id": "inc-a",
                    "service_name": "payment-service",
                    "outcome": "resolved",
                    "verified": "true",
                },
                tags=["service:payment-service", "verified:true"],
                occurred_start="2026-12-10T10:14:22Z",
                scores=SimpleNamespace(final=1.42),
            ),
        ]
    )
    client = _make_configured_client(mock_sdk)

    res = recall_similar_incidents(
        RecallQuery(
            organization_id="org-1",
            query="HTTP 503 HikariPool timeout",
            service_name="payment-service",
            max_results=1,
            memory_enabled=True,
        ),
        client=client,
    )

    assert res.status == MemoryOperationStatus.SUCCESS
    assert len(res.memories) == 1
    top = res.memories[0]
    assert top.memory_id == "mem-best"
    assert top.incident_ref == "inc-a"
    assert top.verified is True
    assert top.relevance_score == 1.0
    assert "\x00" not in top.text
    assert "eyJhbGciOiJIUzI1NiJ9" not in top.text


def test_reflect_handles_success_empty_and_provider_failure() -> None:
    mock_sdk = MagicMock()
    mock_sdk.reflect.return_value = SimpleNamespace(
        text="Pod restarts failed in Incident A; inspect connection leaks first."
    )
    client = _make_configured_client(mock_sdk)

    ok_res = reflect_incident_patterns(
        ReflectQuery(
            organization_id="org-1",
            query="Recurring 503 on checkout",
            service_name="payment-service",
            memory_enabled=True,
        ),
        client=client,
    )
    assert ok_res.status == MemoryOperationStatus.SUCCESS
    assert "Incident A" in (ok_res.insight_text or "")

    mock_sdk.reflect.return_value = SimpleNamespace(text="   ")
    empty_res = reflect_incident_patterns(
        ReflectQuery(organization_id="org-1", query="Any pattern?", memory_enabled=True),
        client=client,
    )
    assert empty_res.status == MemoryOperationStatus.SUCCESS
    assert empty_res.insight_text is None
    assert empty_res.warnings

    fake_key = "hsk_" + "dummy_test_key_1234567890"
    mock_sdk.reflect.side_effect = RuntimeError(f"503 from Hindsight using {fake_key}")
    err_res = reflect_incident_patterns(
        ReflectQuery(organization_id="org-1", query="Any pattern?", memory_enabled=True),
        client=client,
    )
    assert err_res.status == MemoryOperationStatus.UNAVAILABLE
    assert err_res.insight_text is None
    assert fake_key not in " ".join(err_res.warnings)


def test_feedback_rejects_unverified_ai_suggestion_and_respects_retain_flag() -> None:
    mock_sdk = MagicMock()
    client = _make_configured_client(mock_sdk)

    payload = FeedbackMemoryPayload(
        organization_id="org-1",
        incident_id="inc-ai-1",
        service_name="payment-service",
        symptoms="HTTP 503",
        outcome="resolved",
        confirmed_root_cause="AI guessed DNS timeout",
        successful_fix="Restart DNS",
    )

    skipped = process_engineer_feedback(payload, client=client, retain_in_memory=False)
    assert skipped.status == MemoryOperationStatus.SKIPPED_DISABLED
    mock_sdk.retain.assert_not_called()

    rejected = process_engineer_feedback(
        payload, client=client, retain_in_memory=True, is_unverified_ai_suggestion=True
    )
    assert rejected.status == MemoryOperationStatus.FAILED
    mock_sdk.retain.assert_not_called()

    unresolved = process_engineer_feedback(
        FeedbackMemoryPayload(
            organization_id="org-1",
            incident_id="inc-fail-only",
            service_name="payment-service",
            symptoms="HTTP 503",
            outcome="unresolved",
            failed_fixes=["Restarting pods only worked for 4 minutes"],
        ),
        client=client,
    )
    assert unresolved.status == MemoryOperationStatus.SUCCESS
    sent = mock_sdk.retain.call_args.kwargs
    assert sent["metadata"]["verified"] == "false"
    assert "[FAILED FIX - AVOID]" in sent["content"]


def test_demo_incident_a_to_b_persistence_and_org_isolation() -> None:
    demo_path = REPO_ROOT / "datasets" / "synthetic_incidents" / "payment_service_demo.json"
    demo = json.loads(demo_path.read_text(encoding="utf-8"))
    inc_a = demo["incident_a"]
    inc_b = demo["incident_b"]

    shared_backing_store: dict[str, list[dict]] = {}

    # Session 1: Retain Incident A verified outcome
    session1_client = _make_configured_client(_InMemoryFakeHindsightSDK(shared_backing_store))
    feedback_a = inc_a["verified_feedback"]
    retain_res = process_engineer_feedback(
        FeedbackMemoryPayload(
            organization_id="demo-org-1",
            incident_id="incident-a",
            service_name=inc_a["service_name"],
            environment=inc_a["environment"],
            symptoms=f"{inc_a['title']} — {inc_a['description']}\n{inc_a['error_logs']}",
            outcome=feedback_a["outcome"],
            confirmed_root_cause=feedback_a["confirmed_root_cause"],
            successful_fix=feedback_a["successful_fix"],
            failed_fixes=feedback_a["failed_fixes"],
            engineer_notes=feedback_a["engineer_notes"],
            verified_at=datetime(2026, 12, 10, 11, 15, tzinfo=timezone.utc),
        ),
        client=session1_client,
    )
    assert retain_res.status == MemoryOperationStatus.SUCCESS

    # Session 2 (new client instance): Incident B arrives
    session2_client = _make_configured_client(_InMemoryFakeHindsightSDK(shared_backing_store))

    # Memory OFF must return empty without hitting store
    off_recall = recall_similar_incidents(
        RecallQuery(
            organization_id="demo-org-1",
            query=f"{inc_b['title']} {inc_b['error_logs']}",
            service_name=inc_b["service_name"],
            memory_enabled=False,
        ),
        client=session2_client,
    )
    assert off_recall.status == MemoryOperationStatus.SKIPPED_DISABLED
    assert off_recall.memories == []

    # Memory ON recalls Incident A across session restart
    on_recall = recall_similar_incidents(
        RecallQuery(
            organization_id="demo-org-1",
            query=f"{inc_b['title']} {inc_b['error_logs']}",
            service_name=inc_b["service_name"],
            memory_enabled=True,
        ),
        client=session2_client,
        verified_only=True,
    )
    assert on_recall.status == MemoryOperationStatus.SUCCESS
    assert len(on_recall.memories) == 1
    recalled = on_recall.memories[0]
    assert recalled.incident_ref == "incident-a"
    assert recalled.verified is True
    assert "[VERIFIED ROOT CAUSE]" in recalled.text
    assert "[FAILED FIX - AVOID]" in recalled.text

    on_reflect = reflect_incident_patterns(
        ReflectQuery(
            organization_id="demo-org-1",
            query="What caused prior payment-service 503 outages and what failed?",
            service_name="payment-service",
            memory_enabled=True,
        ),
        client=session2_client,
    )
    assert on_reflect.status == MemoryOperationStatus.SUCCESS
    assert "incident-a" in (on_reflect.insight_text or "")

    # Cross-org isolation: org-2 sees nothing from org-1
    other_org_recall = recall_similar_incidents(
        RecallQuery(
            organization_id="demo-org-2",
            query=inc_b["title"],
            service_name="payment-service",
            memory_enabled=True,
        ),
        client=session2_client,
    )
    assert other_org_recall.status == MemoryOperationStatus.SUCCESS
    assert other_org_recall.memories == []


@pytest.mark.asyncio
async def test_async_wrappers_retain_recall_reflect_feedback() -> None:
    mock_sdk = MagicMock()
    mock_sdk.aretain = AsyncMock(return_value=SimpleNamespace(success=True, operation_id="op-async"))
    mock_sdk.arecall = AsyncMock(
        return_value=SimpleNamespace(
            results=[
                SimpleNamespace(
                    id="mem-async-1",
                    text="Verified fix: increased pool size.",
                    metadata={"incident_id": "inc-a", "service_name": "payment-service", "verified": "true"},
                    tags=["service:payment-service", "verified:true"],
                    occurred_start="2026-12-10T11:15:00Z",
                    scores=SimpleNamespace(final=0.88),
                )
            ]
        )
    )
    mock_sdk.areflect = AsyncMock(
        return_value=SimpleNamespace(text="Async reflection: check DB connection pool leaks.")
    )
    client = _make_configured_client(mock_sdk)

    ret = await aretain_incident_memory(
        RetainRequest(
            organization_id="org-1",
            incident_id="inc-a",
            service_name="payment-service",
            content="Verified outcome",
            verified=True,
        ),
        client=client,
    )
    assert ret.status == MemoryOperationStatus.SUCCESS

    fb = await aprocess_engineer_feedback(
        FeedbackMemoryPayload(
            organization_id="org-1",
            incident_id="inc-a",
            service_name="payment-service",
            symptoms="503",
            outcome="resolved",
            confirmed_root_cause="Pool leak",
        ),
        client=client,
    )
    assert fb.status == MemoryOperationStatus.SUCCESS

    rec = await arecall_similar_incidents(
        RecallQuery(organization_id="org-1", query="503", memory_enabled=True),
        client=client,
    )
    assert rec.status == MemoryOperationStatus.SUCCESS
    assert len(rec.memories) == 1

    ref = await areflect_incident_patterns(
        ReflectQuery(organization_id="org-1", query="patterns", memory_enabled=True),
        client=client,
    )
    assert ref.status == MemoryOperationStatus.SUCCESS
    assert "Async reflection" in (ref.insight_text or "")
