"""Tests for secret-safe structured audit logging and handler failure resilience."""

from __future__ import annotations

import io
import json
import logging

from backend.app.core.logging import _RedactingFilter, _RedactingFormatter, log_audit_event


def test_audit_logging_redacts_secrets_from_fields_messages_and_exceptions() -> None:
    dummy_groq = "gsk_" + "1234567890abcdef123456"
    dummy_hindsight = "hsk_" + "abcdef1234567890"
    dummy_jwt = "eyJhbGciOi" + "JIUzI1NiJ9.eyJzdWIiOiIxMjMifQ.signature_part_xyz"

    stream = io.StringIO()
    logger = logging.getLogger("sentinel.audit")
    original_handlers = list(logger.handlers)
    try:
        handler = logging.StreamHandler(stream)
        handler.setFormatter(_RedactingFormatter("%(message)s"))
        logger.handlers = [handler]
        if not any(isinstance(flt, _RedactingFilter) for flt in logger.filters):
            logger.addFilter(_RedactingFilter())

        log_audit_event(
            "incident.test",
            incident_id="inc-123",
            password="MySecretPassword123",
            token="raw_token_should_redact",
            error_logs="raw logs should never appear",
            note=f"Bearer {dummy_jwt} {dummy_groq} {dummy_hindsight}",
        )

        # Also log an exception directly through the redacting logger
        try:
            raise RuntimeError(
                f"Connection failed postgres://user:DbPass99@db.local:5432/app {dummy_groq}"
            )
        except RuntimeError:
            logger.exception("Unhandled failure with %s", dummy_hindsight)

        output = stream.getvalue()
        assert "MySecretPassword123" not in output
        assert "raw_token_should_redact" not in output
        assert "raw logs should never appear" not in output
        assert dummy_groq not in output
        assert dummy_hindsight not in output
        assert dummy_jwt not in output
        assert "DbPass99" not in output

        first_line = output.splitlines()[0]
        parsed = json.loads(first_line)
        assert parsed["event"] == "incident.test"
        assert parsed["password"] == "[REDACTED]"
        assert parsed["token"] == "[REDACTED]"
        assert parsed["error_logs"] == "[REDACTED]"
    finally:
        logger.handlers = original_handlers


def test_audit_logging_failure_does_not_raise() -> None:
    class _BrokenHandler(logging.Handler):
        def emit(self, record: logging.LogRecord) -> None:
            raise OSError("Simulated log sink failure")

    logger = logging.getLogger("sentinel.audit")
    original_handlers = list(logger.handlers)
    try:
        logger.handlers = [_BrokenHandler()]
        log_audit_event("incident.safe", incident_id="inc-456")
    finally:
        logger.handlers = original_handlers
