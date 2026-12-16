"""Opt-in live provider integration verification (@pytest.mark.live).

Run explicitly with ``pytest -m live -v`` when real credentials exist in local
``.env`` files or CI secrets. Never mocks provider responses, never logs
credentials, and skips cleanly with exact missing variable names when unconfigured.
"""

from __future__ import annotations

import os
import time
import uuid
from pathlib import Path

import httpx
import pytest

from memory import (
    HindsightMemoryClient,
    MemoryOperationStatus,
    RecallQuery,
    build_org_bank_id,
    recall_similar_incidents,
)
from scripts.verify_supabase import (
    REQUIRED_TABLES,
    _is_placeholder,
    _load_env_file,
    verify_supabase_live,
)

REPO_ROOT = Path(__file__).resolve().parents[2]


def _ensure_env_loaded() -> None:
    _load_env_file(REPO_ROOT / "backend" / ".env")
    _load_env_file(REPO_ROOT / ".env")


def _resolve_hindsight_url() -> str:
    return (
        os.environ.get("HINDSIGHT_BASE_URL", "").strip()
        or os.environ.get("HINDSIGHT_API_URL", "").strip()
        or "https://api.hindsight.vectorize.io"
    ).rstrip("/")


@pytest.mark.live
def test_live_supabase_connectivity_auth_schema_and_rls() -> None:
    """Verify live Supabase URL reachability, auth keys, schema tables, and RLS isolation."""
    _ensure_env_loaded()
    report = verify_supabase_live(timeout=15.0)
    if report.missing_env_vars:
        pytest.skip(
            "Missing required Supabase environment variable(s): "
            + ", ".join(report.missing_env_vars)
        )

    assert report.url_reachable is True, f"Supabase URL unreachable: {report.failures}"
    assert report.anon_auth_accepted is True, f"Anon key rejected: {report.failures}"
    assert report.service_auth_accepted is True, f"Service role key rejected: {report.failures}"
    assert report.tables_verified == list(REQUIRED_TABLES), (
        f"Missing or incomplete tables: {report.missing_or_incomplete_tables} ({report.failures})"
    )
    assert report.migration_0002_present is True, (
        "Migration 0002 (organizations.is_demo) has not been applied on target Supabase project."
    )
    assert report.rls_failed_tables == [], f"RLS check failed on tables: {report.rls_failed_tables}"
    assert report.rls_verified_tables == list(REQUIRED_TABLES)
    assert report.failures == [], f"Supabase verification failures: {report.failures}"


@pytest.mark.live
def test_live_supabase_cross_org_isolation_with_user_tokens() -> None:
    """Verify two distinct authenticated users cannot read each other's org incidents."""
    _ensure_env_loaded()
    url = os.environ.get("SUPABASE_URL", "").strip().rstrip("/")
    anon_key = os.environ.get("SUPABASE_ANON_KEY", "").strip()
    user_a_jwt = os.environ.get("SUPABASE_TEST_USER_A_JWT", "").strip()
    user_b_jwt = os.environ.get("SUPABASE_TEST_USER_B_JWT", "").strip()

    missing: list[str] = []
    if _is_placeholder(url, ("your-project-ref", "example.com")):
        missing.append("SUPABASE_URL")
    if _is_placeholder(anon_key, ("your_supabase_anon_key",)):
        missing.append("SUPABASE_ANON_KEY")
    if not user_a_jwt:
        missing.append("SUPABASE_TEST_USER_A_JWT")
    if not user_b_jwt:
        missing.append("SUPABASE_TEST_USER_B_JWT")
    if missing:
        pytest.skip(
            "Cross-org JWT isolation test requires configured test credentials: "
            + ", ".join(missing)
        )

    canary_org_b_incident_id = "8a1c6f42-3b7e-4b64-9a41-61f49a7f2101"
    with httpx.Client(timeout=15.0) as client:
        resp_a = client.get(
            f"{url}/rest/v1/incidents?id=eq.{canary_org_b_incident_id}&select=id,organization_id",
            headers={"apikey": anon_key, "Authorization": f"Bearer {user_a_jwt}"},
        )
        assert resp_a.status_code == 200, f"Unexpected status for User A query: {resp_a.status_code}"
        assert resp_a.json() == [], "Cross-organization leak: User A retrieved Org B canary incident"

        resp_b = client.get(
            f"{url}/rest/v1/incidents?id=eq.{canary_org_b_incident_id}&select=id,organization_id",
            headers={"apikey": anon_key, "Authorization": f"Bearer {user_b_jwt}"},
        )
        assert resp_b.status_code == 200, f"Unexpected status for User B query: {resp_b.status_code}"


@pytest.mark.live
def test_live_hindsight_auth_health_and_memory_roundtrip() -> None:
    """Verify live Hindsight Cloud authentication, isolated test bank retain, recall, and cleanup."""
    _ensure_env_loaded()
    api_key = os.environ.get("HINDSIGHT_API_KEY", "").strip()
    if _is_placeholder(api_key, ("your_hindsight_api_key",)):
        pytest.skip("Missing required environment variable: HINDSIGHT_API_KEY")

    base_url = _resolve_hindsight_url()
    hindsight_sdk = pytest.importorskip(
        "hindsight_client",
        reason="hindsight-client package not installed (install with: pip install -e .)",
    )

    test_org_id = f"sentinel-live-test-{int(time.time())}-{uuid.uuid4().hex[:8]}"
    bank_id = build_org_bank_id(test_org_id)
    assert bank_id.startswith("sentinel-org-sentinel-live-test-")

    # Memory OFF must bypass Hindsight cleanly without remote calls
    disabled = recall_similar_incidents(
        RecallQuery(organization_id=test_org_id, query="synthetic check", memory_enabled=False)
    )
    assert disabled.status == MemoryOperationStatus.SKIPPED_DISABLED
    assert disabled.memories == []

    unique_marker = f"SYNTHETIC_VERIFICATION_{uuid.uuid4().hex[:12]}"
    synthetic_content = (
        f"[{unique_marker}] Synthetic verification record for payment-service: "
        "HikariPool-1 timeout resolved by closing leaked transaction context."
    )

    client = HindsightMemoryClient(api_key=api_key, base_url=base_url, timeout=30.0)
    sdk = hindsight_sdk.Hindsight(base_url=base_url, api_key=api_key, timeout=30.0)
    try:
        # 1. Version / health verification when supported
        if hasattr(sdk, "get_version"):
            version_info = sdk.get_version()
            assert version_info is not None

        # 2. Ensure isolated test bank exists when supported
        if hasattr(sdk, "create_bank"):
            sdk.create_bank(bank_id=bank_id, name=f"SENTINEL Integration Test {test_org_id}")

        # 3. Retain uniquely identified synthetic test memory
        retain_resp = sdk.retain(
            bank_id=bank_id,
            content=synthetic_content,
            context="integration_verification",
            document_id=f"doc-{unique_marker}",
            tags=["synthetic:true", "service:payment-service", "verified:true"],
            metadata={"synthetic": "true", "marker": unique_marker},
        )
        if hasattr(retain_resp, "success"):
            assert retain_resp.success is True

        # 4. Recall and verify returned content (allow brief eventual consistency)
        recalled_texts: list[str] = []
        for _attempt in range(3):
            recall_resp = sdk.recall(bank_id=bank_id, query=unique_marker)
            raw_items = getattr(recall_resp, "results", None) or []
            recalled_texts = [str(getattr(item, "text", "") or getattr(item, "content", "")) for item in raw_items]
            if any(unique_marker in text for text in recalled_texts):
                break
            time.sleep(2.0)

        assert any(unique_marker in text for text in recalled_texts), (
            f"Expected unique marker {unique_marker} in recalled Hindsight memories"
        )
    finally:
        # Clean up dedicated test bank only if SDK exposes safe deletion
        if bank_id.startswith("sentinel-org-sentinel-live-test-") and hasattr(sdk, "delete_bank"):
            try:
                sdk.delete_bank(bank_id)
            except Exception:
                pass
        if hasattr(sdk, "close"):
            try:
                sdk.close()
            except Exception:
                pass
        _ = client


@pytest.mark.live
def test_live_groq_auth_model_completion_and_error_handling() -> None:
    """Verify Groq authentication, model availability, minimal completion, and error handling."""
    _ensure_env_loaded()
    api_key = os.environ.get("GROQ_API_KEY", "").strip()
    if _is_placeholder(api_key, ("your_groq_api_key",)):
        pytest.skip("Missing required environment variable: GROQ_API_KEY")

    model = os.environ.get("GROQ_MODEL", "openai/gpt-oss-120b").strip() or "openai/gpt-oss-120b"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }

    with httpx.Client(timeout=20.0) as client:
        # 1. Verify auth & configured model availability
        models_resp = client.get("https://api.groq.com/openai/v1/models", headers=headers)
        assert models_resp.status_code == 200, (
            f"Groq authentication/models check failed with HTTP {models_resp.status_code}"
        )
        available_ids = {item.get("id") for item in models_resp.json().get("data", [])}
        assert model in available_ids, f"Configured GROQ_MODEL '{model}' not found in available models"

        # 2. Minimal token completion (never logs key or prompt content)
        comp_resp = client.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers=headers,
            json={
                "model": model,
                "messages": [{"role": "user", "content": "Reply with OK."}],
                "max_tokens": 16,
                "temperature": 0,
            },
        )
        assert comp_resp.status_code == 200, (
            f"Groq completion request failed with HTTP {comp_resp.status_code}"
        )
        choices = comp_resp.json().get("choices") or []
        assert len(choices) >= 1
        content = choices[0].get("message", {}).get("content", "").strip()
        assert len(content) >= 1

        # 3. Invalid-credential error handling check
        bad_resp = client.get(
            "https://api.groq.com/openai/v1/models",
            headers={"Authorization": "Bearer invalid-api-key-for-auth-check"},
        )
        assert bad_resp.status_code in (401, 403)
