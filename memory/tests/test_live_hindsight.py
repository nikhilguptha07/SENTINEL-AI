"""Live Hindsight Cloud integration tests (require HINDSIGHT_API_KEY and RUN_LIVE_HINDSIGHT_TESTS=1)."""

from __future__ import annotations

import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

import pytest

from memory import (
    FeedbackMemoryPayload,
    HindsightMemoryClient,
    MemoryOperationStatus,
    RecallQuery,
    ReflectQuery,
    build_test_bank_id,
    check_memory_health,
    process_engineer_feedback,
    recall_similar_incidents,
    reflect_incident_patterns,
)

REPO_ROOT = Path(__file__).resolve().parents[2]


def _require_live_client() -> HindsightMemoryClient:
    if os.getenv("RUN_LIVE_HINDSIGHT_TESTS") != "1":
        pytest.skip("Set RUN_LIVE_HINDSIGHT_TESTS=1 to execute live Hindsight Cloud tests.")
    client = HindsightMemoryClient()
    if not client.is_configured:
        pytest.skip("HINDSIGHT_API_KEY is not configured for live Hindsight tests.")
    return client


@pytest.mark.live
def test_live_hindsight_health_and_retain_recall_reflect_persistence() -> None:
    """Verify real Hindsight Cloud connectivity and Incident A -> Incident B workflow."""
    test_org_id = f"sentinel-live-test-{int(time.time())}"
    dedicated_bank = build_test_bank_id(test_org_id)
    assert dedicated_bank.startswith("sentinel-test-")

    demo_path = REPO_ROOT / "datasets" / "synthetic_incidents" / "payment_service_demo.json"
    demo = json.loads(demo_path.read_text(encoding="utf-8"))
    inc_a = demo["incident_a"]
    inc_b = demo["incident_b"]
    fb_a = inc_a["verified_feedback"]

    retained_bank_id: str | None = None

    with _require_live_client() as client:
        health = check_memory_health(client, verify_connectivity=True)
        assert health.healthy is True, f"Health check failed: {health.warnings}"
        assert health.reachable is True, f"Hindsight unreachable: {health.warnings}"

        # Session 1: Retain Incident A into an isolated test bank
        retain_res = process_engineer_feedback(
            FeedbackMemoryPayload(
                organization_id=test_org_id,
                incident_id="live-incident-a",
                service_name=inc_a["service_name"],
                environment=inc_a["environment"],
                symptoms=f"{inc_a['title']} — {inc_a['description']}\n{inc_a['error_logs']}",
                outcome=fb_a["outcome"],
                confirmed_root_cause=fb_a["confirmed_root_cause"],
                successful_fix=fb_a["successful_fix"],
                failed_fixes=fb_a["failed_fixes"],
                engineer_notes=fb_a["engineer_notes"],
                verified_at=datetime(2026, 12, 10, 11, 15, tzinfo=timezone.utc),
            ),
            client=client,
        )
        retained_bank_id = retain_res.bank_id
        assert retain_res.status == MemoryOperationStatus.SUCCESS, (
            f"Retain failed with status={retain_res.status}, warnings={retain_res.warnings}"
        )

    # Session 2: Simulate fresh client instance after restart
    with HindsightMemoryClient() as restarted_client:
        try:
            recall_res = recall_similar_incidents(
                RecallQuery(
                    organization_id=test_org_id,
                    query=f"{inc_b['title']} {inc_b['error_logs']}",
                    service_name=inc_b["service_name"],
                    memory_enabled=True,
                    max_results=5,
                ),
                client=restarted_client,
            )
            assert recall_res.status == MemoryOperationStatus.SUCCESS, (
                f"Recall failed with status={recall_res.status}, warnings={recall_res.warnings}"
            )
            assert len(recall_res.memories) >= 1

            reflect_res = reflect_incident_patterns(
                ReflectQuery(
                    organization_id=test_org_id,
                    query="What root cause and failed fix should engineers note for payment-service 503?",
                    service_name=inc_b["service_name"],
                    memory_enabled=True,
                ),
                client=restarted_client,
            )
            assert reflect_res.status == MemoryOperationStatus.SUCCESS, (
                f"Reflect failed with status={reflect_res.status}, warnings={reflect_res.warnings}"
            )
            assert reflect_res.insight_text
        finally:
            if retained_bank_id and retained_bank_id.startswith("sentinel-org-sentinel-live-test-"):
                try:
                    restarted_client.get_sdk_client().delete_bank(retained_bank_id)
                except Exception:
                    pass
