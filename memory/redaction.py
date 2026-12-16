"""Secret, credential, and PII redaction plus untrusted-memory sanitization helpers."""

from __future__ import annotations

import re
from typing import Any

_SENSITIVE_METADATA_KEYS = {
    "password",
    "passwd",
    "pwd",
    "secret",
    "api_key",
    "apikey",
    "token",
    "access_token",
    "refresh_token",
    "authorization",
    "auth",
    "credential",
    "credentials",
    "private_key",
    "service_role_key",
    "connection_string",
    "dsn",
}

_TEXT_REDACTION_RULES: list[tuple[re.Pattern[str], str]] = [
    # Private key blocks
    (
        re.compile(
            r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z0-9 ]*PRIVATE KEY-----",
            re.IGNORECASE,
        ),
        "[REDACTED_PRIVATE_KEY]",
    ),
    # Provider tokens and API keys
    (re.compile(r"\bgsk_[A-Za-z0-9]{16,}\b"), "[REDACTED_GROQ_KEY]"),
    (re.compile(r"\bhsk_[A-Za-z0-9_-]{12,}\b"), "[REDACTED_HINDSIGHT_KEY]"),
    (re.compile(r"\bghp_[A-Za-z0-9]{20,}\b"), "[REDACTED_GITHUB_TOKEN]"),
    (re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b"), "[REDACTED_GITHUB_TOKEN]"),
    (re.compile(r"\bAKIA[0-9A-Z]{16}\b"), "[REDACTED_AWS_KEY]"),
    (re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b"), "[REDACTED_API_KEY]"),
    # JWTs
    (
        re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b"),
        "[REDACTED_JWT]",
    ),
    # Authorization headers / Bearer tokens
    (
        re.compile(r"(?i)\b(Bearer|Basic)\s+[A-Za-z0-9._~+/=-]{8,}"),
        r"\1 [REDACTED_TOKEN]",
    ),
    # Database / service URLs containing embedded credentials: scheme://user:pass@host
    (
        re.compile(r"([a-zA-Z][a-zA-Z0-9+.-]*://)([^:/\s@]+):([^@\s]+)@"),
        r"\1[REDACTED_USER]:[REDACTED_PASSWORD]@",
    ),
    # Key=value or Key: value credential assignments in logs
    (
        re.compile(
            r"(?i)\b(password|passwd|pwd|secret|api[_-]?key|access[_-]?token|refresh[_-]?token|auth[_-]?token|client[_-]?secret|service[_-]?role[_-]?key)\b(\s*[:=]\s*)([^\s,;\"']+|\"[^\"]*\"|'[^']*')"
        ),
        r"\1\2[REDACTED_SECRET]",
    ),
    # Email addresses (PII)
    (
        re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
        "[REDACTED_EMAIL]",
    ),
    # Payment card numbers (13-19 digits with optional spaces or hyphens; avoids UUIDs/timestamps)
    (
        re.compile(r"(?<!\d)(?:\d{4}[ -]?){3}\d{1,7}(?!\d)"),
        "[REDACTED_CARD]",
    ),
]

_CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def redact_sensitive_text(text: str) -> str:
    """Strip secrets, credentials, connection passwords, and PII from text before retention."""
    if not text:
        return ""
    redacted = text
    for pattern, replacement in _TEXT_REDACTION_RULES:
        redacted = pattern.sub(replacement, redacted)
    return redacted


def sanitize_untrusted_text(text: str, max_length: int = 4000) -> str:
    """Sanitize text retrieved from external memory before returning to callers or LLMs.

    Treats retrieved memory text as untrusted data: strips control characters,
    applies secret/PII redaction defensively, and bounds output length.
    """
    if not text:
        return ""
    cleaned = _CONTROL_CHARS_RE.sub("", text)
    cleaned = redact_sensitive_text(cleaned).strip()
    if max_length > 0 and len(cleaned) > max_length:
        return cleaned[: max_length - 3].rstrip() + "..."
    return cleaned


def redact_metadata(metadata: dict[str, Any] | None) -> dict[str, str]:
    """Convert metadata to string-valued dictionary with sensitive keys and values redacted."""
    if not metadata:
        return {}
    sanitized: dict[str, str] = {}
    for raw_key, raw_val in metadata.items():
        key = str(raw_key).strip()
        if not key:
            continue
        lower_key = key.lower()
        if lower_key in _SENSITIVE_METADATA_KEYS or any(
            marker in lower_key for marker in ("secret", "password", "passwd", "token", "api_key", "private_key")
        ):
            sanitized[key] = "[REDACTED]"
            continue
        if isinstance(raw_val, bool):
            sanitized[key] = "true" if raw_val else "false"
        elif raw_val is None:
            continue
        else:
            sanitized[key] = redact_sensitive_text(str(raw_val))
    return sanitized
