"""Offline tests for secret/PII redaction, client initialization, and health checking."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from memory import (
    HindsightMemoryClient,
    MemoryOperationStatus,
    acheck_memory_health,
    build_org_bank_id,
    build_test_bank_id,
    check_memory_health,
    initialize_memory_client,
    redact_metadata,
    redact_sensitive_text,
    sanitize_untrusted_text,
)
from memory.client import sanitize_provider_error


def test_redact_sensitive_text_strips_secrets_and_pii_but_keeps_incident_details() -> None:
    fake_groq = "gsk_" + "1234567890abcdef" * 2
    fake_hindsight = "hsk_" + "test_1234567890abcdef1234"
    fake_jwt = ".".join(["eyJhbGciOiJIUzI1NiJ9", "eyJzdWIiOiIxMjMifQ", "sig1234567890"])
    raw = (
        "2026-12-16T05:21:10Z ERROR HikariPool-1 timeout HTTP 503 on /api/payments/charge\n"
        "dsn=postgresql://admin:Sup3rSecretPass!@db.internal:5432/payments\n"
        f"Authorization: Bearer {fake_jwt}\n"
        f"GROQ_API_KEY={fake_groq}\n"
        f"HINDSIGHT_API_KEY={fake_hindsight}\n"
        "user=alice.smith@example.com card=4111-1111-1111-1234"
    )
    redacted = redact_sensitive_text(raw)

    assert "HikariPool-1 timeout HTTP 503" in redacted
    assert "2026-12-16T05:21:10Z" in redacted
    assert "Sup3rSecretPass!" not in redacted
    assert "eyJhbGciOiJIUzI1NiJ9" not in redacted
    assert "gsk_1234567890" not in redacted
    assert "hsk_test_1234567890" not in redacted
    assert "alice.smith@example.com" not in redacted
    assert "4111-1111-1111-1234" not in redacted


def test_sanitize_untrusted_text_cleans_control_chars_and_bounds_length() -> None:
    dirty = "  \x00\x07Previous fix worked\x1f with password=mysecretpass  "
    cleaned = sanitize_untrusted_text(dirty, max_length=40)
    assert "\x00" not in cleaned
    assert "\x07" not in cleaned
    assert "mysecretpass" not in cleaned
    assert len(cleaned) <= 40


def test_redact_metadata_handles_sensitive_keys_and_types() -> None:
    result = redact_metadata(
        {
            "incident_id": "inc-101",
            "verified": True,
            "api_key": "secret-value",
            "db_password": "pw",
            "note": "contact ops@example.com",
            "empty": None,
        }
    )
    assert result["incident_id"] == "inc-101"
    assert result["verified"] == "true"
    assert result["api_key"] == "[REDACTED]"
    assert result["db_password"] == "[REDACTED]"
    assert "ops@example.com" not in result["note"]
    assert "empty" not in result


def test_client_placeholder_detection_and_bank_helpers() -> None:
    placeholder = initialize_memory_client(api_key="your_hindsight_api_key_here")
    assert placeholder.is_configured is False

    valid = initialize_memory_client(
        api_key="hsk_" + "dummy_non_real_key_12345678",
        base_url="https://api.hindsight.vectorize.io/",
    )
    assert valid.is_configured is True
    assert valid.base_url == "https://api.hindsight.vectorize.io"

    assert build_org_bank_id("  org alpha/1 ") == "sentinel-org-org-alpha-1"
    assert build_test_bank_id("smoke suite") == "sentinel-test-smoke-suite"

    with pytest.raises(ValueError):
        build_org_bank_id("!!!")


def test_sanitize_provider_error_never_leaks_api_key() -> None:
    fake_key = "hsk_" + "secret_token_9999999999999999"
    msg = sanitize_provider_error(RuntimeError(f"Auth failed with {fake_key}"), api_key=fake_key)
    assert fake_key not in msg
    assert "[REDACTED_HINDSIGHT_KEY]" in msg


def test_health_check_offline_and_mocked_reachable() -> None:
    unconfigured = HindsightMemoryClient(api_key="")
    res_unconf = check_memory_health(unconfigured)
    assert res_unconf.healthy is False
    assert res_unconf.configured is False
    assert res_unconf.status == MemoryOperationStatus.UNAVAILABLE

    fake_key = "hsk_" + "dummy_key_for_unit_test_1234"
    configured = HindsightMemoryClient(api_key=fake_key)
    res_skip_probe = check_memory_health(configured, verify_connectivity=False)
    assert res_skip_probe.healthy is True
    assert res_skip_probe.configured is True
    assert res_skip_probe.reachable is False

    mock_sdk = MagicMock()
    mock_sdk.get_version.return_value = SimpleNamespace(api_version="1.3.2")
    configured._client = mock_sdk
    res_live_ok = check_memory_health(configured, verify_connectivity=True)
    assert res_live_ok.healthy is True
    assert res_live_ok.reachable is True
    assert res_live_ok.api_version == "1.3.2"

    mock_sdk.get_version.side_effect = TimeoutError(f"upstream timeout with {fake_key}")
    res_live_fail = check_memory_health(configured, verify_connectivity=True)
    assert res_live_fail.healthy is False
    assert res_live_fail.reachable is False
    assert fake_key not in " ".join(res_live_fail.warnings)


@pytest.mark.asyncio
async def test_async_health_check_mocked() -> None:
    configured = HindsightMemoryClient(api_key="hsk_" + "dummy_key_for_unit_test_1234")
    mock_sdk = MagicMock()
    mock_sdk.aget_version = AsyncMock(return_value=SimpleNamespace(api_version="1.3.2"))
    configured._client = mock_sdk

    res = await acheck_memory_health(configured, verify_connectivity=True)
    assert res.healthy is True
    assert res.reachable is True
    assert res.api_version == "1.3.2"


def test_sanitize_provider_error_formats_api_exception_without_headers_and_empty_timeout() -> None:
    fake_key = "hsk_" + "secret_token_9999999999999999"

    class FakeApiError(Exception):
        def __init__(self) -> None:
            self.status = 403
            self.reason = "Forbidden"
            self.body = f'{{"detail": "Invalid key {fake_key}"}}'
            self.headers = {"Authorization": f"Bearer {fake_key}"}

    formatted = sanitize_provider_error(FakeApiError(), api_key=fake_key)
    assert "FakeApiError" in formatted
    assert "status=403" in formatted
    assert "Forbidden" in formatted
    assert fake_key not in formatted
    assert "Authorization" not in formatted

    assert sanitize_provider_error(TimeoutError()) == "TimeoutError"


def test_ensure_sync_event_loop_recovers_from_closed_loop_and_stale_session() -> None:
    import asyncio
    from memory.client import ensure_sync_event_loop

    closed_loop = asyncio.new_event_loop()
    asyncio.set_event_loop(closed_loop)
    closed_loop.close()

    ensure_sync_event_loop()
    current_loop = asyncio.get_event_loop()
    assert not current_loop.is_closed()

    client = HindsightMemoryClient(api_key="hsk_" + "dummy_key_for_unit_test_1234")
    client._client = SimpleNamespace(
        _api_client=SimpleNamespace(
            rest_client=SimpleNamespace(
                _pool_manager=SimpleNamespace(_loop=closed_loop)
            )
        )
    )
    assert client._has_stale_loop_session() is True
    fresh_sdk = client.get_sdk_client()
    assert fresh_sdk is not client._client or hasattr(fresh_sdk, "retain")
    client.close()
    current_loop.close()
    asyncio.set_event_loop(None)

