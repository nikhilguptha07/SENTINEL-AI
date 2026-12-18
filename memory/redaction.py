"""Secret, credential, and PII redaction plus untrusted-memory sanitization helpers."""

from __future__ import annotations

import ipaddress
import re
from collections.abc import Callable
from typing import Any

_SENSITIVE_SUBSTRING_MARKERS = (
    "secret",
    "password",
    "passwd",
    "pwd",
    "token",
    "api_key",
    "apikey",
    "private_key",
    "service_role",
    "credential",
    "connection_string",
    "dsn",
    "phone",
    "mobile",
    "ssn",
    "card_number",
    "authorization",
)
_SENSITIVE_TOKEN_KEY_RE = re.compile(
    r"(?:^|_)(?:ip|ips|ip_address|client_ip|remote_ip|user_ip|src_ip|dst_ip|auth|pin|cvv)(?:$|_)"
)


def is_sensitive_metadata_key(key: str) -> bool:
    """Return True when ``key`` names a secret, credential, or PII field (case/hyphen insensitive)."""
    normalized = re.sub(r"[-\s]+", "_", str(key).strip().lower())
    if not normalized:
        return False
    return any(marker in normalized for marker in _SENSITIVE_SUBSTRING_MARKERS) or bool(
        _SENSITIVE_TOKEN_KEY_RE.search(normalized)
    )


_CARD_CANDIDATE_RE = re.compile(
    r"(?<![\d-])(?:\d{4}[ -]?){3}\d{1,7}(?![\d-])|(?<!\d)\d{13,19}(?!\d)"
)
_CARD_CONTEXT_RE = re.compile(r"(?i)\b(?:card|cc|pan|card[_-]?number)\s*[:=]\s*$")
_TELEMETRY_CONTEXT_RE = re.compile(
    r"(?i)\b(?:span[_-]?id|trace[_-]?id|request[_-]?id|req[_-]?id|commit|sha|timestamp|epoch|ts)\s*[:=]\s*$"
)
_IPV4_CANDIDATE_RE = re.compile(
    r"(?<![\d.])(?:(?:25[0-5]|2[0-4]\d|1?\d?\d)\.){3}(?:25[0-5]|2[0-4]\d|1?\d?\d)(?![\d.])"
)
_IPV6_CANDIDATE_RE = re.compile(
    r"(?<![A-Fa-f0-9:])"
    r"(?:"
    r"(?:[0-9A-Fa-f]{1,4}:){7}[0-9A-Fa-f]{1,4}"
    r"|(?:[0-9A-Fa-f]{1,4}:){1,7}:"
    r"|(?:[0-9A-Fa-f]{1,4}:){1,6}:[0-9A-Fa-f]{1,4}"
    r"|(?:[0-9A-Fa-f]{1,4}:){1,5}(?::[0-9A-Fa-f]{1,4}){1,2}"
    r"|(?:[0-9A-Fa-f]{1,4}:){1,4}(?::[0-9A-Fa-f]{1,4}){1,3}"
    r"|(?:[0-9A-Fa-f]{1,4}:){1,3}(?::[0-9A-Fa-f]{1,4}){1,4}"
    r"|(?:[0-9A-Fa-f]{1,4}:){1,2}(?::[0-9A-Fa-f]{1,4}){1,5}"
    r"|[0-9A-Fa-f]{1,4}:(?::[0-9A-Fa-f]{1,4}){1,6}"
    r"|:(?::[0-9A-Fa-f]{1,4}){1,7}"
    r")"
    r"(?![A-Fa-f0-9:])"
)
_VERSION_PREFIX_RE = re.compile(
    r"(?i)(?:\b(?:version|ver|release|rel|postgresql|postgres|mysql|nginx|redis|java|python|node|go|kernel|build|error[_-]?code|err[_-]?code|status[_-]?code|code)\s*[:=#]?\s*|(?<![A-Za-z0-9])v)$"
)
_CIDR_SUFFIX_RE = re.compile(r"^/\d{1,3}(?!\d)")


def _luhn_valid(digits: str) -> bool:
    if not digits.isdigit() or not (13 <= len(digits) <= 19):
        return False
    if len(set(digits)) == 1:
        return False
    total = 0
    parity = len(digits) % 2
    for idx, ch in enumerate(digits):
        n = int(ch)
        if idx % 2 == parity:
            n *= 2
            if n > 9:
                n -= 9
        total += n
    return total % 10 == 0


def _redact_card_matches(text: str, replacement: str) -> str:
    def _replace(match: re.Match[str]) -> str:
        raw = match.group(0)
        prefix = match.string[max(0, match.start() - 28) : match.start()]
        if _TELEMETRY_CONTEXT_RE.search(prefix):
            return raw
        digits = re.sub(r"[ -]", "", raw)
        if _CARD_CONTEXT_RE.search(prefix) or _luhn_valid(digits):
            return replacement
        return raw

    return _CARD_CANDIDATE_RE.sub(_replace, text)


def _redact_ip_matches(text: str) -> str:
    def _replace_v4(match: re.Match[str]) -> str:
        ip_str = match.group(0)
        prefix = match.string[max(0, match.start() - 28) : match.start()]
        suffix = match.string[match.end() : match.end() + 5]
        if _CIDR_SUFFIX_RE.match(suffix):
            return ip_str
        if _VERSION_PREFIX_RE.search(prefix):
            return ip_str
        try:
            addr = ipaddress.IPv4Address(ip_str)
        except ValueError:
            return ip_str
        if addr.is_loopback or addr.is_unspecified or addr.is_link_local:
            return ip_str
        return "[REDACTED_IP]"

    def _replace_v6(match: re.Match[str]) -> str:
        ip_str = match.group(0)
        suffix = match.string[match.end() : match.end() + 5]
        if _CIDR_SUFFIX_RE.match(suffix):
            return ip_str
        try:
            addr = ipaddress.IPv6Address(ip_str)
        except ValueError:
            return ip_str
        if addr.is_loopback or addr.is_unspecified:
            return ip_str
        return "[REDACTED_IP]"

    redacted = _IPV4_CANDIDATE_RE.sub(_replace_v4, text)
    return _IPV6_CANDIDATE_RE.sub(_replace_v6, redacted)


def _kv_redaction_replacer(replacement: str) -> Callable[[re.Match[str]], str]:
    def _replace(match: re.Match[str]) -> str:
        prefix, sep, raw_val = match.group(1), match.group(2), match.group(3)
        if raw_val.startswith('"') and raw_val.endswith('"'):
            return f'{prefix}{sep}"{replacement}"'
        if raw_val.startswith("'") and raw_val.endswith("'"):
            return f"{prefix}{sep}'{replacement}'"
        return f"{prefix}{sep}{replacement}"

    return _replace


_TEXT_REDACTION_RULES: list[tuple[re.Pattern[str], str | Callable[[re.Match[str]], str]]] = [
    # Complete private key blocks
    (
        re.compile(
            r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z0-9 ]*PRIVATE KEY-----",
            re.IGNORECASE,
        ),
        "[REDACTED_PRIVATE_KEY]",
    ),
    # Truncated private key blocks (missing END marker) — strip PEM headers/base64 safely without eating logs or key=value lines
    (
        re.compile(
            r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----"
            r"(?:"
            r"(?:[ \t]+(?![A-Za-z0-9_-]+\s*[:=]\s*[^\s=])"
            r"(?:(?-i:[A-Za-z0-9+/]*[A-Z0-9+/])[A-Za-z0-9+/]{3,}|[A-Za-z0-9+/]{16,})={0,2}"
            r"(?=[ \t]*(?:\\(?:r\\)?n|\r?\n|$|[ \t\"',}\])])))"
            r"|"
            r"(?:(?:[ \t]*(?:\\(?:r\\)?n|\r?\n))+"
            r"(?:"
            r"(?:Proc-Type|DEK-Info|Comment):[^\r\n\\\"']*"
            r"|"
            r"(?!\d{4}-\d{2}-\d{2}[T ]|(?:ERROR|WARN(?:ING)?|INFO|DEBUG|FATAL|CRITICAL)\b|[A-Za-z0-9_-]+\s*[:=])"
            r"[A-Za-z0-9+/]{4,}={0,2}(?=[ \t]*(?:\\(?:r\\)?n|\r?\n|$|[\"',}\])]))"
            r"))"
            r")+",
            re.IGNORECASE,
        ),
        "[REDACTED_PRIVATE_KEY]",
    ),
    # Bare truncated PEM header with no inline/following body
    (
        re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----", re.IGNORECASE),
        "[REDACTED_PRIVATE_KEY]",
    ),
    # Provider tokens and API keys
    (re.compile(r"gsk_[A-Za-z0-9]{16,}\b"), "[REDACTED_GROQ_KEY]"),
    (re.compile(r"hsk_[A-Za-z0-9_-]{12,}\b"), "[REDACTED_HINDSIGHT_KEY]"),
    (re.compile(r"sb_secret_[A-Za-z0-9_-]{8,}\b"), "[REDACTED_SUPABASE_SECRET]"),
    (re.compile(r"gh[pousr]_[A-Za-z0-9_]{16,}\b"), "[REDACTED_GITHUB_TOKEN]"),
    (re.compile(r"github_pat_[A-Za-z0-9_]{16,}\b"), "[REDACTED_GITHUB_TOKEN]"),
    (re.compile(r"AKIA[0-9A-Z]{16}\b"), "[REDACTED_AWS_KEY]"),
    (re.compile(r"sk-[A-Za-z0-9_-]{20,}\b"), "[REDACTED_API_KEY]"),
    # JWTs
    (
        re.compile(r"eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b"),
        "[REDACTED_JWT]",
    ),
    # Authorization headers / Bearer or Basic tokens
    (
        re.compile(
            r"(?i)\b(authorization[\"']?\s*[:=]\s*[\"']?(?:bearer|basic)\s+(?:\\?[\"'])?)"
            r"(?!\[REDACTED)"
            r"(?:[^\s,;\"')\]}&\\]|\\(?![\"']))+"
        ),
        r"\1[REDACTED]",
    ),
    (
        re.compile(r"(?i)\b(Bearer|Basic)\s+(?!\[REDACTED)[A-Za-z0-9._~+/=-]{8,}"),
        r"\1 [REDACTED_TOKEN]",
    ),
    # Database / service URLs containing embedded credentials (supports empty username, '@' inside passwords, and angle brackets)
    (
        re.compile(r"([a-zA-Z][a-zA-Z0-9+.-]*://)([^:/\s@]*):([^\s/,;)\"'>]+)@"),
        r"\1[REDACTED_USER]:[REDACTED_PASSWORD]@",
    ),
    # Key=value or Key: value credential / PII assignments (prefixed, hyphenated, escaped-quote, query, or bare; JSON-safe)
    (
        re.compile(
            r"(?i)(?<![A-Za-z0-9])"
            r"((?:[A-Za-z0-9-]*[_-])?(?:password|passwd|pwd|secret|api[_-]?key|apikey|access[_-]?token|refresh[_-]?token|auth[_-]?token|token|client[_-]?secret|service[_-]?role(?:[_-]?key)?|private[_-]?key|authorization|credential|connection[_-]?string|dsn|phone|phone[_-]?number|mobile|ssn)|auth)"
            r"([\"']?\s*[:=]\s*)"
            r"(?![\"']?\[REDACTED|[\"']?(?:Bearer|Basic)\s+(?:\\?[\"'])?\[REDACTED)"
            r"(\"(?:\\.|[^\"\\])*\"|'(?:\\.|[^'\\])*'|[^\s,;\"')\]}&]+)"
        ),
        _kv_redaction_replacer("[REDACTED_SECRET]"),
    ),
    # Email addresses (PII)
    (
        re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
        "[REDACTED_EMAIL]",
    ),
    # Phone numbers (PII): international +country formats, delimited national/toll-free, and contextual numbers
    (
        re.compile(
            r"(?<!\w)\+(?:\d{1,3}[-.\s](?:\(\d{2,4}\)[-.\s]?|\d{2,5}[-.\s]){1,3}\d{3,5}|\d{9,15})\b"
        ),
        "[REDACTED_PHONE]",
    ),
    (
        re.compile(
            r"(?<![\d.-])(?:\(\d{3}\)[-.\s]?|(?:0\d{3}|[2-9]\d{2}|1?8(?:00|33|44|55|66|77|88))[-.\s])\d{3}[-.\s]\d{4}\b(?![-\d])"
        ),
        "[REDACTED_PHONE]",
    ),
    (
        re.compile(
            r"(?i)(\b(?:tel|call|caller|phone|sms|mobile|contact|hotline|fax)(?:\s+number)?\s*[:=]?\s*)(?:\+?1?[-.\s]?)?(?:\d{5}\s\d{5}|\d{9,15})\b"
        ),
        r"\1[REDACTED_PHONE]",
    ),
]

_CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def redact_secrets_only(text: str) -> str:
    """Strip secrets, credentials, truncated PEM keys, emails, phones, and cards while keeping network forensics."""
    if not text:
        return ""
    redacted = _CONTROL_CHARS_RE.sub("", text)
    for pattern, replacement in _TEXT_REDACTION_RULES:
        redacted = pattern.sub(replacement, redacted)
    return _redact_card_matches(redacted, "[REDACTED_CARD]")


def redact_sensitive_text(text: str) -> str:
    """Strip secrets, credentials, PII, and non-forensic public/client IPs before retention or external egress."""
    if not text:
        return ""
    return _redact_ip_matches(redact_secrets_only(text))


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


def _redact_nested_value(key: str, value: Any) -> Any:
    if is_sensitive_metadata_key(key):
        return "[REDACTED]"
    if value is None:
        return None
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return value
    if isinstance(value, str):
        return redact_sensitive_text(value)
    if isinstance(value, dict):
        return {str(k): _redact_nested_value(str(k), v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_redact_nested_value(key, item) for item in value]
    if isinstance(value, (set, frozenset)):
        return sorted((str(_redact_nested_value(key, item)) for item in value))
    return redact_sensitive_text(str(value))


def redact_metadata(metadata: dict[str, Any] | None) -> dict[str, str]:
    """Convert metadata to string-valued dictionary with recursive secret/PII redaction."""
    if not metadata:
        return {}
    sanitized: dict[str, str] = {}
    for raw_key, raw_val in metadata.items():
        key = str(raw_key).strip()
        if not key or raw_val is None:
            continue
        cleaned = _redact_nested_value(key, raw_val)
        if cleaned is None:
            continue
        sanitized[key] = cleaned if isinstance(cleaned, str) else str(cleaned)
    return sanitized
