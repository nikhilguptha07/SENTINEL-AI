"""Offline tests verifying FastAPI health endpoint and shared memory package imports."""

from fastapi.testclient import TestClient

from backend.app.main import app


def test_health_endpoint_and_memory_import() -> None:
    client = TestClient(app)
    response = client.get("/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["service"] == "sentinel-ai-backend"
    assert payload["checks"]["memory_module_importable"] is True
