"""Secret/PII redaction, untrusted log fencing, and deterministic log signature helpers."""

from __future__ import annotations

import re
from datetime import datetime, timezone

_SECRET_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"\bgsk_[A-Za-z0-9]{16,}\b"), "[REDACTED_GROQ_KEY]"),
    (re.compile(r"\bhsk_[A-Za-z0-9_-]{12,}\b"), "[REDACTED_HINDSIGHT_KEY]"),
    (re.compile(r"\bgh[pousr]_[A-Za-z0-9_]{16,}\b"), "[REDACTED_GITHUB_TOKEN]"),
    (re.compile(r"\bgithub_pat_[A-Za-z0-9_]{16,}\b"), "[REDACTED_GITHUB_TOKEN]"),
    (re.compile(r"\bAKIA[0-9A-Z]{16}\b"), "[REDACTED_AWS_KEY]"),
    (
        re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b"),
        "[REDACTED_JWT]",
    ),
    (
        re.compile(r"(?i)\b(bearer\s+)[A-Za-z0-9._~+/=-]{12,}"),
        r"\1[REDACTED_TOKEN]",
    ),
    (
        re.compile(r"(?i)([a-z][a-z0-9+.-]*://[^:\s/@]+:)([^@\s]+)(@)"),
        r"\1[REDACTED_PASSWORD]\3",
    ),
    (
        re.compile(
            r"(?i)\b(password|passwd|pwd|secret|api_key|apikey|access_token|refresh_token)\s*([:=])\s*([^\s,;'\"]+)"
        ),
        r"\1\2[REDACTED]",
    ),
    (
        re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
        "[REDACTED_EMAIL]",
    ),
    (
        re.compile(r"\b(?:\d[ -]*?){13,19}\b"),
        "[REDACTED_NUMBER]",
    ),
]

_CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")

_SIGNATURE_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("db_pool_timeout", re.compile(r"(?i)(hikaripool|connection\s+is\s+not\s+available|pool\s+exhausted|too\s+many\s+connections)")),
    ("http_5xx", re.compile(r"\b50[0-4]\b|Service Unavailable|Bad Gateway|Internal Server Error")),
    ("timeout", re.compile(r"(?i)(timed?\s*out|deadline\s+exceeded|sockettimeout)")),
    ("oom_or_memory", re.compile(r"(?i)(outofmemory|oomkilled|memory\s+limit|heap\s+space)")),
    ("auth_error", re.compile(r"(?i)(unauthorized|forbidden|invalid\s+token|401|403)")),
    ("rate_limit", re.compile(r"(?i)(rate\s*limit|too\s+many\s+requests|\b429\b)")),
]


def redact_secrets(text: str) -> str:
    """Strip common API keys, tokens, credentials, and PII from text."""
    if not text:
        return ""
    sanitized = _CONTROL_CHARS_RE.sub("", text)
    for pattern, replacement in _SECRET_PATTERNS:
        sanitized = pattern.sub(replacement, sanitized)
    return sanitized


def fence_untrusted_text(label: str, text: str, max_chars: int = 12000) -> str:
    """Neutralize tag breakouts and wrap untrusted log/memory text in XML-style delimiters."""
    cleaned = redact_secrets(text).strip()
    if len(cleaned) > max_chars:
        cleaned = cleaned[:max_chars] + "\n...[truncated]"
    safe_tag = re.sub(r"[^a-zA-Z0-9_]", "_", label.lower()).strip("_") or "untrusted_data"
    cleaned = cleaned.replace(f"</{safe_tag}>", f"</{safe_tag}_escaped>")
    return f"<{safe_tag}>\n{cleaned}\n</{safe_tag}>"


def extract_log_signatures(error_logs: str, max_items: int = 5) -> list[dict[str, str]]:
    """Extract deterministic, non-AI log evidence signatures from raw error logs."""
    if not error_logs:
        return []
    signatures: list[dict[str, str]] = []
    seen_lines: set[int] = set()
    lines = [line.strip() for line in error_logs.splitlines() if line.strip()]
    for idx, line in enumerate(lines, start=1):
        for sig_name, pattern in _SIGNATURE_PATTERNS:
            if pattern.search(line):
                seen_lines.add(idx)
                signatures.append(
                    {
                        "reference_id": f"log_line_{idx}_{sig_name}",
                        "excerpt": redact_secrets(line)[:280],
                        "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
                    }
                )
                break
        if len(signatures) >= max_items:
            break

    if not signatures and lines:
        signatures.append(
            {
                "reference_id": "log_line_1_excerpt",
                "excerpt": redact_secrets(lines[0])[:280],
                "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            }
        )
    return signatures
