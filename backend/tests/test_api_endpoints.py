"""End-to-end mocked FastAPI endpoint tests verifying docs/API_CONTRACT.md compliance."""

from __future__ import annotations

from uuid import UUID

from fastapi.testclient import TestClient


def test_full_incident_lifecycle_compare_memories_and_metrics(
    api_client: TestClient,
    org_id: UUID,
) -> None:
    # 1. Create Incident A
    create_a = api_client.post(
        "/api/v1/incidents",
        json={
            "organization_id": str(org_id),
            "title": "Payment service returning HTTP 503 during checkout",
            "service_name": "payment-service",
            "environment": "production",
            "description": "Checkout API failing with 503 Service Unavailable after promo traffic.",
            "error_logs": "2026-12-10T10:14:22Z ERROR HikariPool-1 - Connection is not available, request timed out after 30000ms.",
            "reported_severity": "critical",
            "metadata": {"region": "ap-south-1", "release": "v2.12.0"},
        },
    )
    assert create_a.status_code == 201
    inc_a = create_a.json()
    inc_a_id = inc_a["incident_id"]
    assert inc_a["status"] == "open"

    # 2. Analyze Incident A
    analyze_a = api_client.post(
        f"/api/v1/incidents/{inc_a_id}/analyze",
        json={"memory_enabled": True, "include_reflect": True, "max_recalled_memories": 5},
    )
    assert analyze_a.status_code == 200
    analysis_a = analyze_a.json()
    assert analysis_a["analysis_status"] == "completed"
    assert analysis_a["root_cause_hypotheses"][0]["is_verified"] is False
    assert analysis_a["recalled_memories"] == []

    # 3. Submit Engineer Feedback (retains verified learning in memory)
    fb_resp = api_client.post(
        f"/api/v1/incidents/{inc_a_id}/feedback",
        json={
            "analysis_id": analysis_a["analysis_id"],
            "outcome": "resolved",
            "confirmed_root_cause": "Unclosed DB session in payment retry handler.",
            "successful_fix": "Released transaction context and raised pool size to 25.",
            "failed_fixes": ["Restarting pods only restored traffic for 4 minutes."],
            "recommendation_helpful": True,
            "engineer_notes": "Verified under load test.",
            "retain_in_memory": True,
        },
    )
    assert fb_resp.status_code == 201
    fb_data = fb_resp.json()
    assert fb_data["memory_retained"] is True
    assert fb_data["memory_reference_id"] is not None

    # 4. Get Incident A details (resolved + latest analysis + feedback history)
    detail_a = api_client.get(f"/api/v1/incidents/{inc_a_id}")
    assert detail_a.status_code == 200
    detail_json = detail_a.json()
    assert detail_json["status"] == "resolved"
    assert detail_json["latest_analysis"]["analysis_id"] == analysis_a["analysis_id"]
    assert len(detail_json["feedback_history"]) == 1

    # 5. Create Incident B and run Memory ON/OFF Comparison
    create_b = api_client.post(
        "/api/v1/incidents",
        json={
            "organization_id": str(org_id),
            "title": "Checkout requests timing out with HTTP 503 after deploy",
            "service_name": "payment-service",
            "environment": "production",
            "description": "Post-deploy traffic seeing HTTP 503 responses and HikariPool timeouts.",
            "error_logs": "2026-12-16T05:21:10Z ERROR HikariPool-1 - Connection is not available, request timed out after 30000ms.",
            "reported_severity": "high",
            "metadata": {"region": "ap-south-1", "release": "v2.14.3"},
        },
    )
    assert create_b.status_code == 201
    inc_b_id = create_b.json()["incident_id"]

    compare_resp = api_client.post(
        "/api/v1/demo/compare",
        json={"incident_id": inc_b_id, "include_reflect": True},
    )
    assert compare_resp.status_code == 200
    compare_data = compare_resp.json()
    assert compare_data["without_memory"]["memory_enabled"] is False
    assert compare_data["without_memory"]["recalled_memories"] == []
    assert compare_data["with_memory"]["memory_enabled"] is True
    assert len(compare_data["with_memory"]["recalled_memories"]) == 1
    assert compare_data["observable_differences"]["recalled_memory_count"] == 1
    assert compare_data["observable_differences"]["had_reflection_insight"] is True

    # 6. Check memories endpoint with refresh=true
    mem_resp = api_client.get(f"/api/v1/incidents/{inc_b_id}/memories?refresh=true")
    assert mem_resp.status_code == 200
    mem_data = mem_resp.json()
    assert mem_data["bank_id"] == f"sentinel-org-{org_id}"
    assert len(mem_data["live_recall"]) == 1
    assert mem_data["live_reflect"] is not None

    # 7. List incidents with filters
    list_resp = api_client.get(
        f"/api/v1/incidents?organization_id={org_id}&service_name=payment-service&status=resolved"
    )
    assert list_resp.status_code == 200
    list_data = list_resp.json()
    assert list_data["total"] == 1
    assert list_data["items"][0]["incident_id"] == inc_a_id

    # 8. Dashboard metrics reflect exact DB counts
    metrics_resp = api_client.get(f"/api/v1/metrics?organization_id={org_id}")
    assert metrics_resp.status_code == 200
    metrics = metrics_resp.json()
    assert metrics["organization_id"] == str(org_id)
    assert metrics["total_incidents"] == 2
    assert metrics["resolved_incidents"] == 1
    assert metrics["verified_memories_retained"] == 1
    assert metrics["helpful_feedback_count"] == 1
    assert metrics["total_feedback_count"] == 1
    # Incident A was classified as "high" (overriding reported "critical"); Incident B was reported "high".
    assert metrics["severity_breakdown"]["critical"] == 0
    assert metrics["severity_breakdown"]["high"] == 2
