"""Secret-safe structured audit logging for SENTINEL AI backend."""

from __future__ import annotations

import json
import logging
from typing import Any

from backend.app.core.sanitization import is_sensitive_metadata_key, redact_for_external

_SENSITIVE_FIELD_KEYS = {
    "password",
    "passwd",
    "pwd",
    "secret",
    "api_key",
    "apikey",
    "access_token",
    "refresh_token",
    "authorization",
    "token",
    "jwt",
    "error_logs",
    "raw_logs",
    "grok_api_key",
    "groq_api_key",
    "hindsight_api_key",
    "supabase_service_role_key",
    "service_role_key",
    "private_key",
    "phone",
    "client_ip",
}


class _RedactingFormatter(logging.Formatter):
    """Formatter that also redacts formatted exception tracebacks."""

    def format(self, record: logging.LogRecord) -> str:
        rendered = super().format(record)
        return redact_for_external(rendered)


class _RedactingFilter(logging.Filter):
    """Ensure no credentials or PII accidentally appear in emitted log records."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = redact_for_external(record.msg)
        if record.args:
            if isinstance(record.args, tuple):
                record.args = tuple(
                    redact_for_external(arg) if isinstance(arg, str) else arg
                    for arg in record.args
                )
            elif isinstance(record.args, dict):
                record.args = {
                    k: redact_for_external(v) if isinstance(v, str) else v
                    for k, v in record.args.items()
                }
        if isinstance(record.exc_text, str):
            record.exc_text = redact_for_external(record.exc_text)
        return True


_MAX_AUDIT_ERROR_LENGTH = 300


def _sanitize_audit_value(key: str, value: Any) -> Any:
    if key.lower() in _SENSITIVE_FIELD_KEYS or is_sensitive_metadata_key(key):
        return "[REDACTED]"
    if value is None or isinstance(value, (bool, int, float)):
        return value
    if isinstance(value, str):
        redacted = redact_for_external(value)
        if key.lower() == "error" and len(redacted) > _MAX_AUDIT_ERROR_LENGTH:
            return redacted[:_MAX_AUDIT_ERROR_LENGTH]
        return redacted
    if isinstance(value, dict):
        return {str(k): _sanitize_audit_value(str(k), v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_sanitize_audit_value(key, item) for item in value]
    if isinstance(value, (set, frozenset)):
        return sorted((_sanitize_audit_value(key, item) for item in value), key=str)
    redacted = redact_for_external(str(value))
    if key.lower() == "error" and len(redacted) > _MAX_AUDIT_ERROR_LENGTH:
        return redacted[:_MAX_AUDIT_ERROR_LENGTH]
    return redacted


def get_audit_logger() -> logging.Logger:
    """Return a configured secret-safe audit logger."""
    logger = logging.getLogger("sentinel.audit")
    if not any(isinstance(flt, _RedactingFilter) for flt in logger.filters):
        logger.addFilter(_RedactingFilter())
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(
            _RedactingFormatter("%(asctime)s %(levelname)s %(name)s %(message)s")
        )
        logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False
    return logger


def log_audit_event(event: str, **fields: Any) -> None:
    """Emit a structured JSON audit log event safely without ever failing the caller."""
    try:
        safe_fields = {
            key: _sanitize_audit_value(key, value)
            for key, value in fields.items()
        }
        payload = {"event": redact_for_external(event), **safe_fields}
        get_audit_logger().info(json.dumps(payload, sort_keys=True, default=str))
    except Exception:
        # Audit logging failures must never break incident processing.
        return
