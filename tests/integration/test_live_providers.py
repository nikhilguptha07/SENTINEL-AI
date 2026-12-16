"""Opt-in live provider integration smoke checks (@pytest.mark.live).

Run explicitly with ``pytest -m live`` when authorized test credentials exist
in local ``.env`` files or CI secrets. Never logs or prints secret values.
"""

from __future__ import annotations

import os
from pathlib import Path

import httpx
import pytest

from memory import MemoryOperationStatus, RecallQuery, build_org_bank_id, recall_similar_incidents
from scripts.verify_supabase import _is_placeholder, _load_env_file, check_supabase

REPO_ROOT = Path(__file__).resolve().parents[2]


def _ensure_env_loaded() -> None:
    _load_env_file(REPO_ROOT / "backend" / ".env")
    _load_env_file(REPO_ROOT / ".env")


@pytest.mark.live
def test_live_supabase_connectivity_and_rls() -> None:
    _ensure_env_loaded()
    url = os.environ.get("SUPABASE_URL", "").strip()
    key = os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "").strip() or os.environ.get("SUPABASE_ANON_KEY", "").strip()
    if _is_placeholder(url, ("your-project-ref", "example.com")) or _is_placeholder(
        key, ("your_supabase_anon_key", "your_supabase_service_role_key")
    ):
        pytest.skip("Supabase live credentials are not configured.")

    exit_code = check_supabase(require_live=True)
    assert exit_code == 0


@pytest.mark.live
def test_live_hindsight_bank_isolation_and_memory_toggle() -> None:
    _ensure_env_loaded()
    api_key = os.environ.get("HINDSIGHT_API_KEY", "").strip()
    if _is_placeholder(api_key, ("your_hindsight_api_key",)):
        pytest.skip("Hindsight live API key is not configured.")

    demo_org_id = "550e8400-e29b-41d4-a716-446655440000"
    assert build_org_bank_id(demo_org_id) == f"sentinel-org-{demo_org_id}"

    skipped = recall_similar_incidents(
        RecallQuery(organization_id=demo_org_id, query="HikariPool timeout", memory_enabled=False)
    )
    assert skipped.status == MemoryOperationStatus.SKIPPED_DISABLED
    assert skipped.memories == []

    recalled = recall_similar_incidents(
        RecallQuery(organization_id=demo_org_id, query="HikariPool timeout", memory_enabled=True)
    )
    assert recalled.bank_id == f"sentinel-org-{demo_org_id}"
    assert recalled.status in {MemoryOperationStatus.SUCCESS, MemoryOperationStatus.UNAVAILABLE}


@pytest.mark.live
def test_live_groq_models_endpoint_connectivity() -> None:
    _ensure_env_loaded()
    api_key = os.environ.get("GROQ_API_KEY", "").strip()
    if _is_placeholder(api_key, ("your_groq_api_key",)):
        pytest.skip("Groq live API key is not configured.")

    with httpx.Client(timeout=15.0) as client:
        resp = client.get(
            "https://api.groq.com/openai/v1/models",
            headers={"Authorization": f"Bearer {api_key}"},
        )
    assert resp.status_code == 200
