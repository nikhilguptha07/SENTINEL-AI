"""Lightweight secret scanner run locally and in CI before pushes/merges."""

from __future__ import annotations

import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]

SKIP_DIR_NAMES = {
    ".git",
    ".venv",
    "venv",
    "node_modules",
    "__pycache__",
    ".pytest_cache",
    "dist",
    "build",
    "backups",
}

ALLOWED_ENV_EXAMPLE_FILES = {
    ".env.example",
    "backend/.env.example",
    "frontend/.env.example",
}

SECRET_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("Groq API Key", re.compile(r"\bgsk_[A-Za-z0-9]{20,}\b")),
    ("Hindsight API Key", re.compile(r"\bhsk_[A-Za-z0-9_-]{16,}\b")),
    ("Supabase Secret Key", re.compile(r"\bsb_secret_[A-Za-z0-9_-]{16,}\b")),
    ("GitHub Classic PAT", re.compile(r"\bghp_[A-Za-z0-9]{20,}\b")),
    ("GitHub Fine-Grained PAT", re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b")),
    ("Private Key Header", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("JWT Token", re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b")),
    ("AWS Access Key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
]

FORBIDDEN_FRONTEND_KEYS = (
    "SUPABASE_SERVICE_ROLE_KEY",
    "GROQ_API_KEY",
    "HINDSIGHT_API_KEY",
)


def scan_repository(root: Path = REPO_ROOT) -> list[str]:
    """Return human-readable findings without ever printing raw matched secret values."""
    findings: list[str] = []
    for path in root.rglob("*"):
        if not path.is_file():
            continue
        if any(part in SKIP_DIR_NAMES for part in path.parts):
            continue

        rel = path.relative_to(root).as_posix()
        if path.name == ".env" or (path.name.startswith(".env.") and rel not in ALLOWED_ENV_EXAMPLE_FILES):
            findings.append(f"Forbidden environment file present in workspace/repo: {rel}")
            continue

        if path.suffix.lower() in {".png", ".jpg", ".jpeg", ".gif", ".pdf", ".ico", ".woff", ".woff2"}:
            continue

        try:
            content = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue

        for label, pattern in SECRET_PATTERNS:
            if pattern.search(content):
                findings.append(f"Potential {label} detected in {rel} (redacted)")

        if rel.startswith(("frontend/src/", "frontend/public/")) or rel in {
            "frontend/index.html",
            "frontend/.env.example",
        }:
            lines_to_check = (
                [ln for ln in content.splitlines() if not ln.lstrip().startswith("#")]
                if rel == "frontend/.env.example"
                else content.splitlines()
            )
            cleaned = "\n".join(lines_to_check)
            for key_name in FORBIDDEN_FRONTEND_KEYS:
                if key_name in cleaned:
                    findings.append(f"Forbidden privileged key '{key_name}' referenced in frontend file {rel}")
    return findings


def main() -> int:
    findings = scan_repository()
    if findings:
        print("SECRET SCAN FAILED:")
        for item in findings:
            print(f"  - {item}")
        return 1
    print("Secret scan passed: no committed .env files or known secret patterns detected.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
