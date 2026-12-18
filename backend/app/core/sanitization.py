"""Secret/PII redaction, forensic evidence representation, untrusted fencing, and log signatures."""

from __future__ import annotations

import hashlib
import ipaddress
import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timezone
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


def _redact_card_matches(text: str, replacement: str = "[REDACTED_NUMBER]") -> str:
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


_SECRET_PATTERNS: list[tuple[re.Pattern[str], str | Callable[[re.Match[str]], str]]] = [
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
    (re.compile(r"gsk_[A-Za-z0-9]{16,}\b"), "[REDACTED_GROQ_KEY]"),
    (re.compile(r"hsk_[A-Za-z0-9_-]{12,}\b"), "[REDACTED_HINDSIGHT_KEY]"),
    (re.compile(r"sb_secret_[A-Za-z0-9_-]{8,}\b"), "[REDACTED_SUPABASE_SECRET]"),
    (re.compile(r"gh[pousr]_[A-Za-z0-9_]{16,}\b"), "[REDACTED_GITHUB_TOKEN]"),
    (re.compile(r"github_pat_[A-Za-z0-9_]{16,}\b"), "[REDACTED_GITHUB_TOKEN]"),
    (re.compile(r"AKIA[0-9A-Z]{16}\b"), "[REDACTED_AWS_KEY]"),
    (re.compile(r"sk-[A-Za-z0-9_-]{20,}\b"), "[REDACTED_API_KEY]"),
    (
        re.compile(r"eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b"),
        "[REDACTED_JWT]",
    ),
    (
        re.compile(
            r"(?i)\b(authorization[\"']?\s*[:=]\s*[\"']?(?:bearer|basic)\s+(?:\\?[\"'])?)"
            r"(?!\[REDACTED)"
            r"(?:[^\s,;\"')\]}&\\]|\\(?![\"']))+"
        ),
        r"\1[REDACTED]",
    ),
    (
        re.compile(r"(?i)\b(bearer|basic)\s+(?!\[REDACTED)[A-Za-z0-9._~+/=-]{8,}"),
        r"\1 [REDACTED_TOKEN]",
    ),
    # URLs with embedded credentials (supports empty username, '@' inside passwords, and angle brackets)
    (
        re.compile(r"(?i)([a-z][a-z0-9+.-]*://)([^:/\s@]*):([^\s/,;)\"'>]+)@"),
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
        _kv_redaction_replacer("[REDACTED]"),
    ),
    (
        re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
        "[REDACTED_EMAIL]",
    ),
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

_SIGNATURE_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("db_pool_timeout", re.compile(r"(?i)(hikaripool|connection\s+is\s+not\s+available|pool\s+exhausted|too\s+many\s+connections)")),
    ("http_5xx", re.compile(r"\b50[0-4]\b|Service Unavailable|Bad Gateway|Internal Server Error")),
    ("timeout", re.compile(r"(?i)(timed?\s*out|deadline\s+exceeded|sockettimeout)")),
    ("oom_or_memory", re.compile(r"(?i)(outofmemory|oomkilled|memory\s+limit|heap\s+space)")),
    ("auth_error", re.compile(r"(?i)(unauthorized|forbidden|invalid\s+token|401|403)")),
    ("rate_limit", re.compile(r"(?i)(rate\s*limit|too\s+many\s+requests|\b429\b)")),
]


@dataclass(frozen=True, slots=True)
class ForensicEvidenceRepresentation:
    """Separates secret-free restricted forensic evidence from redacted external/display text.

    Database schema remains unchanged until a dedicated restricted table migration is approved:
    ``incidents.error_logs`` stores ``canonical_forensic`` (all secrets/credentials/PEM/emails/
    phones/cards removed while versions, subnets, IMDS/loopback, and telemetry IDs are preserved).
    Ordinary members, AI prompts, logs, and Hindsight memory receive ``redacted_display``.
    """

    canonical_forensic: str
    redacted_display: str
    sha256_digest: str
    redaction_applied: bool


def redact_secrets(text: str) -> str:
    """Strip secrets, credentials, truncated PEM keys, emails, phones, and cards (forensic-preserving)."""
    if not text:
        return ""
    sanitized = _CONTROL_CHARS_RE.sub("", text)
    for pattern, replacement in _SECRET_PATTERNS:
        sanitized = pattern.sub(replacement, sanitized)
    return _redact_card_matches(sanitized, "[REDACTED_NUMBER]")


def redact_for_external(text: str) -> str:
    """Strip secrets, PII, and non-forensic public/client IPs for AI prompts, logs, memory, and display."""
    if not text:
        return ""
    return _redact_ip_matches(redact_secrets(text))


def build_forensic_evidence(raw_error_logs: str) -> ForensicEvidenceRepresentation:
    """Build restricted forensic-preserving and redacted-display representations without storing raw secrets."""
    canonical = redact_secrets(raw_error_logs)
    display = redact_for_external(canonical)
    digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    return ForensicEvidenceRepresentation(
        canonical_forensic=canonical,
        redacted_display=display,
        sha256_digest=digest,
        redaction_applied=(canonical != display),
    )


def redact_metadata_value(key: str, value: Any) -> Any:
    """Recursively redact sensitive keys, secrets, PII, and client IPs in JSON metadata payloads."""
    if is_sensitive_metadata_key(key):
        return "[REDACTED]"
    if value is None or isinstance(value, (bool, int, float)):
        return value
    if isinstance(value, str):
        return redact_for_external(value)
    if isinstance(value, dict):
        return {str(k): redact_metadata_value(str(k), v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [redact_metadata_value(key, item) for item in value]
    if isinstance(value, (set, frozenset)):
        cleaned = [redact_metadata_value(key, item) for item in value]
        return sorted(cleaned, key=str)
    return redact_for_external(str(value))


def redact_metadata_dict(metadata: dict[str, Any] | None) -> dict[str, Any]:
    """Return a JSON-safe copy of metadata with all secrets, PII, and client IPs redacted."""
    if not metadata:
        return {}
    return {str(k): redact_metadata_value(str(k), v) for k, v in metadata.items()}


def sanitize_incident_create_request(payload: Any) -> Any:
    """Sanitize incident fields before DB storage while preserving forensic network indicators in error_logs."""
    evidence = build_forensic_evidence(payload.error_logs)
    return payload.model_copy(
        update={
            "title": redact_for_external(payload.title),
            "service_name": redact_for_external(payload.service_name),
            "description": redact_secrets(payload.description),
            "error_logs": evidence.canonical_forensic,
            "metadata": redact_metadata_dict(payload.metadata),
        }
    )


def sanitize_incident_for_role(incident: Any, role: str | None) -> Any:
    """Expose forensic network indicators only to org owners/admins; redact display for members."""
    if role in ("owner", "admin"):
        return incident
    return incident.model_copy(
        update={
            "title": redact_for_external(incident.title),
            "service_name": redact_for_external(incident.service_name),
            "description": redact_for_external(incident.description),
            "error_logs": redact_for_external(incident.error_logs),
            "metadata": redact_metadata_dict(incident.metadata),
        }
    )


def sanitize_feedback_create_request(payload: Any) -> Any:
    """Sanitize engineer feedback fields before DB persistence and Hindsight retention."""
    return payload.model_copy(
        update={
            "confirmed_root_cause": (
                redact_for_external(payload.confirmed_root_cause)
                if payload.confirmed_root_cause is not None
                else None
            ),
            "successful_fix": (
                redact_for_external(payload.successful_fix)
                if payload.successful_fix is not None
                else None
            ),
            "failed_fixes": [redact_for_external(item) for item in payload.failed_fixes],
            "engineer_notes": (
                redact_for_external(payload.engineer_notes)
                if payload.engineer_notes is not None
                else None
            ),
        }
    )


def sanitize_analysis_response(analysis: Any) -> Any:
    """Defense-in-depth sanitization of every field on an AnalysisResponse before persistence."""
    return analysis.model_copy(
        update={
            "summary": redact_for_external(analysis.summary),
            "root_cause_hypotheses": [
                item.model_copy(
                    update={
                        "hypothesis": redact_for_external(item.hypothesis),
                        "rationale": redact_for_external(item.rationale),
                        "is_verified": False,
                    }
                )
                for item in analysis.root_cause_hypotheses
            ],
            "recommended_actions": [
                item.model_copy(update={"action": redact_for_external(item.action)})
                for item in analysis.recommended_actions
            ],
            "recalled_memories": [
                item.model_copy(
                    update={
                        "service_name": (
                            redact_for_external(item.service_name)
                            if item.service_name is not None
                            else None
                        ),
                        "summary": redact_for_external(item.summary),
                    }
                )
                for item in analysis.recalled_memories
            ],
            "evidence_references": [
                item.model_copy(update={"excerpt": redact_for_external(item.excerpt)})
                for item in analysis.evidence_references
            ],
            "warnings": [redact_for_external(w) for w in analysis.warnings],
            "model_used": (
                redact_secrets(analysis.model_used) if analysis.model_used is not None else None
            ),
        }
    )


def fence_untrusted_text(label: str, text: str, max_chars: int = 12000) -> str:
    """Neutralize tag breakouts and wrap sanitized untrusted log/memory text in XML-style delimiters."""
    cleaned = redact_for_external(text).strip()
    if len(cleaned) > max_chars:
        cleaned = cleaned[:max_chars] + "\n...[truncated]"
    safe_tag = re.sub(r"[^a-zA-Z0-9_]", "_", label.lower()).strip("_") or "untrusted_data"
    cleaned = cleaned.replace(f"</{safe_tag}>", f"</{safe_tag}_escaped>")
    return f"<{safe_tag}>\n{cleaned}\n</{safe_tag}>"


def extract_log_signatures(error_logs: str, max_items: int = 5) -> list[dict[str, str]]:
    """Extract deterministic log signatures from forensic logs, redacting public/client IPs in excerpts."""
    if not error_logs:
        return []
    signatures: list[dict[str, str]] = []
    lines = [line.strip() for line in error_logs.splitlines() if line.strip()]
    for idx, line in enumerate(lines, start=1):
        for sig_name, pattern in _SIGNATURE_PATTERNS:
            if pattern.search(line):
                signatures.append(
                    {
                        "reference_id": f"log_line_{idx}_{sig_name}",
                        "excerpt": redact_for_external(line)[:280],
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
                "excerpt": redact_for_external(lines[0])[:280],
                "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            }
        )
    return signatures
