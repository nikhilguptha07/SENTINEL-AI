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



def test_redaction_masks_supabase_secret_private_keys_phones_and_ipv4() -> None:
    sb_secret = "sb_secret_" + "testTokenValue1234567890"
    priv_header = "-----BEGIN " + "RSA PRIVATE KEY-----"
    sample = (
        f"2026-12-18T10:15:30Z release v2.14.3 on 127.0.0.1 / 0.0.0.0 failed: "
        f"key={sb_secret} header={priv_header} "
        f"caller=+1-415-555-0199 alt=(415) 555-0199 src_ip=203.0.113.42 internal=192.168.1.50"
    )
    redacted = redact_sensitive_text(sample)

    assert sb_secret not in redacted
    assert "[REDACTED_SUPABASE_SECRET]" in redacted
    assert priv_header not in redacted
    assert "[REDACTED_PRIVATE_KEY]" in redacted
    assert "415-555-0199" not in redacted
    assert "555-0199" not in redacted
    assert "[REDACTED_PHONE]" in redacted
    assert "203.0.113.42" not in redacted
    assert "192.168.1.50" not in redacted
    assert "[REDACTED_IP]" in redacted
    assert "2026-12-18T10:15:30Z" in redacted
    assert "v2.14.3" in redacted
    assert "127.0.0.1" in redacted
    assert "0.0.0.0" in redacted


def test_redact_dict_masks_sensitive_contact_and_secret_keys() -> None:
    from memory.redaction import redact_metadata

    sb_secret = "sb_secret_" + "nestedSecret123456789012"
    payload = {
        "service_role_key": "raw-role-value",
        "phone": "+91 98765 43210",
        "client_ip": "10.24.8.15",
        "nested": {
            "token": sb_secret,
            "notes": ["contact 415-555-0199", "host 198.51.100.24"],
        },
        "service": "auth-gateway",
    }
    sanitized = redact_metadata(payload)

    assert sanitized["service_role_key"] == "[REDACTED]"
    assert sanitized["phone"] == "[REDACTED]"
    assert sanitized["client_ip"] == "[REDACTED]"
    assert sb_secret not in str(sanitized)
    assert "555-0199" not in str(sanitized)
    assert "198.51.100.24" not in str(sanitized)
    assert sanitized["service"] == "auth-gateway"


def test_truncated_pem_quoted_prefixed_secrets_recursive_metadata_and_forensics() -> None:
    trunc_pem = "-----BEGIN " + "PRIVATE KEY-----\nMIIEvQIBADANBgkqhkiG9w0BAQE\ntruncated"
    text = (
        f'{trunc_pem}\n'
        '2026-12-18T10:00:00Z ERROR PostgreSQL 15.4.1.0 subnet 10.0.0.0/24 imds=169.254.169.254 '
        'span_id=1234567890123 commit=1234567890123456 request_id=1234-5678-9012-3456 '
        'error_code=1.2.3.4 '
        'password="my super secret pass" db_password=mysecretval '
        "api_key='secret with spaces' authorization: raw-token-no-scheme "
        'dsn=postgres://user:p@ssword@db:5432/app '
        'ip_10.0.0.15 host-203.0.113.42 v6=2001:db8::1 '
        'err_415-555-0199 call 4155550199 sb_secret_' + 'short123 '
        'luhn=4111-1111-1111-1111'
    )
    redacted = redact_sensitive_text(text)

    for leaked in (
        "MIIEvQIBADANBgkqhkiG9w0BAQE",
        "truncated",
        "my super secret pass",
        "mysecretval",
        "secret with spaces",
        "raw-token-no-scheme",
        "p@ssword",
        "@ssword",
        "10.0.0.15",
        "203.0.113.42",
        "2001:db8::1",
        "415-555-0199",
        "4155550199",
        "sb_secret_" + "short123",
        "4111-1111-1111-1111",
    ):
        assert leaked not in redacted

    for preserved in (
        "2026-12-18T10:00:00Z",
        "PostgreSQL 15.4.1.0",
        "10.0.0.0/24",
        "169.254.169.254",
        "span_id=1234567890123",
        "commit=1234567890123456",
        "request_id=1234-5678-9012-3456",
        "error_code=1.2.3.4",
    ):
        assert preserved in redacted

    nested = redact_metadata(
        {
            "safe": {"password": "raw_no_prefix_value", "secret_key": "unredacted_secret"},
            "items": [{"user_password": "pw1", "api-key": "k1"}],
            "tags": ({"authorization": "rawauth"}, {"client_ip": "203.0.113.42"}),
            "author": "alice",
            "pipeline": "payments-ci",
        }
    )
    for leaked in ("raw_no_prefix_value", "unredacted_secret", "pw1", "k1", "rawauth", "203.0.113.42"):
        assert leaked not in str(nested)
    assert nested["author"] == "alice"
    assert nested["pipeline"] == "payments-ci"


def test_encrypted_pem_escaped_quotes_urls_and_query_redaction_parity() -> None:
    import json
    from memory.recall import _build_recall_kwargs
    from memory.redaction import redact_secrets_only
    from memory.reflect import _build_reflect_kwargs
    from memory.schemas import RecallQuery, ReflectQuery

    pem_prefix = "-----BEGIN "
    sb_token = "sb_secret_" + "ABCDEFGH123456"

    proc_pem = (
        f"{pem_prefix}RSA PRIVATE KEY-----\n"
        "Proc-Type: 4,ENCRYPTED\n"
        "DEK-Info: AES-128-CBC,ABC123\n\n"
        "MIIEowIBAAKCAQEA0Z3VS5JJcds3xfn/ygWyF8"
    )
    comment_pem = (
        f"{pem_prefix}PRIVATE KEY-----\n"
        "Comment: sensitive-user-comment\n"
        "MIIEvgIBADANBgkqhkiG9w0BAQEFAASCBK"
    )
    json_pem = '{"k":"' + f"{pem_prefix}PRIVATE KEY-----\\nMIIEvgIBADANBgkqhkiG9w0BAQEFAASCBK" + '"}'
    inline_pem = f"{pem_prefix}EC PRIVATE KEY----- MIIEowIBAA next=ok\n2026-12-18T10:00:00Z ERROR boom\npassword=\"secret\""

    for raw, forbidden in (
        (proc_pem, ("Proc-Type", "AES-128-CBC", "MIIEow")),
        (comment_pem, ("sensitive-user-comment", "MIIEvg")),
        (json_pem, ("MIIEvg",)),
        (inline_pem, ("MIIEow", "secret")),
    ):
        red = redact_sensitive_text(raw)
        for token in forbidden:
            assert token not in red
    assert json.loads(redact_sensitive_text(json_pem))["k"] == "[REDACTED_PRIVATE_KEY]"
    inline_red = redact_sensitive_text(inline_pem)
    assert "next=ok" in inline_red
    assert "2026-12-18T10:00:00Z" in inline_red
    assert 'password="[REDACTED_SECRET]"' in inline_red

    for raw, leaked in (
        ('password="foo\\"bar baz secret123"', "secret123"),
        ("password='foo\\'bar baz secret123'", "secret123"),
        ("service_role=raw_role_secret", "raw_role_secret"),
        ("db_dsn=raw_dsn_secret", "raw_dsn_secret"),
        ("connection_string=raw_conn_secret", "raw_conn_secret"),
        ("token=raw_bare_token_99", "raw_bare_token_99"),
        ("https://api.example.com/hook?token=raw_q_tok&env=prod", "raw_q_tok"),
        ("redis://:redispass123@localhost:6379/0", "redispass123"),
        ("Authorization: Bearer abc123", "abc123"),
        ("Authorization: Basic abcd", "abcd"),
        ("prefix_" + sb_token, sb_token),
    ):
        assert leaked not in redact_sensitive_text(raw)
    assert "&env=prod" in redact_sensitive_text("https://api.example.com/hook?token=raw_q_tok&env=prod")
    assert redact_sensitive_text("tokenizer=bpe tokens=1500 token_count=42") == "tokenizer=bpe tokens=1500 token_count=42"
    assert "\x07" not in redact_secrets_only("hello\x07world")

    recall_kw = _build_recall_kwargs(
        RecallQuery(
            organization_id="org-1",
            query="timeout",
            service_name=f"svc-203.0.113.42-{sb_token}",
            tags=[f"k:{sb_token}", "ip:203.0.113.42"],
        ),
        bank_id="bank-1",
    )
    reflect_kw = _build_reflect_kwargs(
        ReflectQuery(
            organization_id="org-1",
            query="timeout",
            service_name=f"svc-203.0.113.42-{sb_token}",
        ),
        bank_id="bank-1",
        tags=[f"k:{sb_token}", "ip:203.0.113.42"],
    )
    for kw in (recall_kw, reflect_kw):
        blob = json.dumps(kw)
        assert "203.0.113.42" not in blob
        assert sb_token not in blob


def test_quoted_authorization_tokens_and_concatenated_provider_prefixes() -> None:
    import json

    assert redact_sensitive_text('Authorization: Bearer "abc123"') == 'Authorization: Bearer "[REDACTED]"'
    assert redact_sensitive_text("Authorization: Basic 'abcd'") == "Authorization: Basic '[REDACTED]'"
    assert redact_sensitive_text("Authorization: Bearer abc123") == "Authorization: Bearer [REDACTED]"
    assert redact_sensitive_text("Authorization: Basic abcd") == "Authorization: Basic [REDACTED]"
    assert (
        redact_sensitive_text('Authorization: Bearer "abc123" status=ok')
        == 'Authorization: Bearer "[REDACTED]" status=ok'
    )
    for already_redacted in (
        'Authorization: Bearer "[REDACTED]"',
        "Authorization: Basic '[REDACTED]'",
        "Authorization: Bearer [REDACTED_TOKEN]",
        'Authorization: "Bearer [REDACTED_TOKEN]"',
    ):
        assert redact_sensitive_text(already_redacted) == already_redacted

    json_payload = '{"authorization": "Bearer \\"abc123\\"", "ok": true}'
    assert json.loads(redact_sensitive_text(json_payload)) == {
        "authorization": 'Bearer "[REDACTED]"',
        "ok": True,
    }
    json_plain = '{"authorization": "Bearer abc123", "ok": true}'
    assert json.loads(redact_sensitive_text(json_plain)) == {
        "authorization": "Bearer [REDACTED]",
        "ok": True,
    }

    ghp_tok = "ghp_" + "12345678901234567890"
    akia_tok = "AKIA" + "IOSFODNN7EXAMPLE"
    sk_tok = "sk-" + "12345678901234567890"
    jwt_tok = "eyJ" + "hbGciOiJIUzI1NiJ9.abcdefghijkl.xyz987654321"
    for label, tok, marker in (
        ("ghp", ghp_tok, "ghp_"),
        ("akia", akia_tok, "AKIA"),
        ("sk", sk_tok, "sk-"),
        ("jwt", jwt_tok, "eyJ"),
    ):
        red = redact_sensitive_text(f"prefix_{tok}")
        assert marker not in red, f"{label} leaked in {red!r}"
