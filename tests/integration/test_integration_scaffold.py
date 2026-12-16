"""Offline integration scaffold test plus marked live-provider placeholder checks."""

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.app.main import app
from memory import MemoryOperationStatus, RecallQuery, recall_similar_incidents

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_backend_health_and_demo_dataset_fixture() -> None:
    client = TestClient(app)
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["checks"]["memory_module_importable"] is True

    demo_file = REPO_ROOT / "datasets" / "synthetic_incidents" / "payment_service_demo.json"
    data = json.loads(demo_file.read_text(encoding="utf-8"))
    assert data["incident_a"]["service_name"] == "payment-service"
    assert data["incident_b"]["service_name"] == "payment-service"

    # Memory OFF must bypass Hindsight cleanly
    recall_off = recall_similar_incidents(
        RecallQuery(organization_id="demo-org", query="503 pool", memory_enabled=False)
    )
    assert recall_off.status == MemoryOperationStatus.SKIPPED_DISABLED


@pytest.mark.live
def test_live_provider_connectivity_placeholder() -> None:
    """Member 4 implements live Groq, Hindsight Cloud, and Supabase smoke checks here."""
    pytest.skip("Live provider integration tests require configured .env credentials.")
