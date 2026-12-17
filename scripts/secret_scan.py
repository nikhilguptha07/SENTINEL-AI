"""Lightweight Git-aware secret scanner run locally and in CI before pushes/merges."""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path, PurePosixPath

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

BINARY_SUFFIXES = {".png", ".jpg", ".jpeg", ".gif", ".pdf", ".ico", ".woff", ".woff2"}

SECRET_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("Groq API Key", re.compile(r"\bgsk_[A-Za-z0-9]{20,}\b")),
    ("Hindsight API Key", re.compile(r"\bhsk_[A-Za-z0-9_-]{16,}\b")),
    ("GitHub Classic PAT", re.compile(r"\bghp_[A-Za-z0-9]{20,}\b")),
    ("GitHub Fine-Grained PAT", re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b")),
    ("Private Key Header", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("JWT Token", re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b")),
    ("AWS Access Key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
]


class SecretScanError(RuntimeError):
    """Raised when Git candidate enumeration fails so scanning fails closed."""


def _run_git_ls_files(root: Path, *extra_args: str) -> list[str]:
    """Run ``git ls-files -z`` and return normalized POSIX-style relative paths."""
    cmd = ["git", "ls-files", "-z", *extra_args]
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(root),
            capture_output=True,
            timeout=30,
            check=False,
        )
    except OSError as exc:
        raise SecretScanError(f"Git executable unavailable during secret scan: {exc}") from exc
    except subprocess.SubprocessError as exc:
        raise SecretScanError(f"Git candidate enumeration failed: {exc}") from exc

    if proc.returncode != 0:
        err_text = proc.stderr.decode("utf-8", errors="replace").strip()
        detail = f": {err_text}" if err_text else ""
        raise SecretScanError(
            f"Git candidate enumeration exited with status {proc.returncode}{detail}"
        )

    raw_stdout = proc.stdout.decode("utf-8", errors="surrogateescape")
    entries = [entry for entry in raw_stdout.split("\0") if entry]
    return [PurePosixPath(entry.replace("\\", "/")).as_posix() for entry in entries]


def list_scan_candidates(root: Path = REPO_ROOT) -> list[str]:
    """Return deduplicated tracked plus untracked non-ignored relative POSIX paths."""
    tracked = _run_git_ls_files(root)
    untracked_unignored = _run_git_ls_files(root, "--others", "--exclude-standard")
    return sorted(set(tracked) | set(untracked_unignored))


def scan_repository(root: Path = REPO_ROOT) -> list[str]:
    """Return human-readable findings without ever printing raw matched secret values."""
    resolved_root = root.resolve()
    try:
        candidates = list_scan_candidates(resolved_root)
    except SecretScanError as exc:
        return [str(exc)]

    findings: list[str] = []
    for rel in candidates:
        rel_parts = PurePosixPath(rel).parts
        if any(part in SKIP_DIR_NAMES for part in rel_parts):
            continue

        path = (resolved_root / Path(*rel_parts)).resolve()
        try:
            path.relative_to(resolved_root)
        except ValueError:
            continue
        if not path.is_file():
            continue

        if path.name == ".env" or (
            path.name.startswith(".env.") and rel not in ALLOWED_ENV_EXAMPLE_FILES
        ):
            findings.append(f"Forbidden environment file detected in scan scope: {rel}")
            continue

        if path.suffix.lower() in BINARY_SUFFIXES:
            continue

        try:
            content = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue

        for label, pattern in SECRET_PATTERNS:
            if pattern.search(content):
                findings.append(f"Potential {label} detected in {rel} (redacted)")
    return findings


def main() -> int:
    findings = scan_repository()
    if findings:
        print("SECRET SCAN FAILED:")
        for item in findings:
            print(f"  - {item}")
        return 1
    print("Secret scan passed: no committed/unignored .env files or known secret patterns detected.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
