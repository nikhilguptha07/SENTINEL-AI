"""Lightweight Git-aware secret scanner run locally and in CI before pushes/merges."""

from __future__ import annotations

import os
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

BINARY_SUFFIXES = {
    ".png", ".jpg", ".jpeg", ".gif", ".pdf",
    ".ico", ".woff", ".woff2",
}

SECRET_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("Groq API Key", re.compile(r"\bgsk_[A-Za-z0-9]{20,}\b")),
    ("Hindsight API Key", re.compile(r"\bhsk_[A-Za-z0-9_-]{16,}\b")),
    ("Supabase Secret Key", re.compile(r"\bsb_secret_[A-Za-z0-9_-]{16,}\b")),
    ("GitHub Classic PAT", re.compile(r"\bghp_[A-Za-z0-9]{20,}\b")),
    ("GitHub Fine-Grained PAT", re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b")),
    ("Private Key Header", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    (
        "JWT Token",
        re.compile(
            r"\beyJ[A-Za-z0-9_-]{10,}\."
            r"[A-Za-z0-9_-]{10,}\."
            r"[A-Za-z0-9_-]{10,}\b"
        ),
    ),
    ("AWS Access Key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
]

FORBIDDEN_FRONTEND_KEYS = (
    "SUPABASE_SERVICE_ROLE_KEY",
    "GROQ_API_KEY",
    "HINDSIGHT_API_KEY",
)


def _get_git_tracked_files(root: Path) -> set[str] | None:
    """Return POSIX relative paths tracked in Git index, or None if Git is unavailable."""
    try:
        inside = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "--is-inside-work-tree"],
            capture_output=True,
            text=True,
            timeout=10,
        )
        if inside.returncode != 0 or inside.stdout.strip().lower() != "true":
            return None

        ls_res = subprocess.run(
            ["git", "-C", str(root), "ls-files", "-z"],
            capture_output=True,
            timeout=10,
        )
        if ls_res.returncode != 0:
            return None

        raw = ls_res.stdout.decode("utf-8", errors="replace")
        return {
            PurePosixPath(entry.replace("\\", "/")).as_posix()
            for entry in raw.split("\0")
            if entry
        }

    except (OSError, subprocess.SubprocessError):
        return None


def _is_git_ignored(root: Path, rel_posix: str) -> bool | None:
    """Return True if Git confirms the path is ignored, False if not, None on Git error."""
    try:
        res = subprocess.run(
            ["git", "-C", str(root), "check-ignore", "-q", "--", rel_posix],
            capture_output=True,
            timeout=10,
        )

        if res.returncode == 0:
            return True
        if res.returncode == 1:
            return False
        return None

    except (OSError, subprocess.SubprocessError):
        return None


def _check_env_file_policy(
    root: Path,
    rel: str,
    tracked_files: set[str] | None,
) -> str | None:
    """Validate non-example .env files against Git tracking and ignore status.

    Fails safely whenever Git is unavailable or cannot confirm the file
    is both untracked and ignored.
    Never allows tracked .env files even if they are in .gitignore.
    """
    if tracked_files is None:
        return (
            "Forbidden environment file present "
            f"(Git unavailable to verify ignore status): {rel}"
        )

    is_tracked = (
        rel.casefold() in {entry.casefold() for entry in tracked_files}
        if os.name == "nt"
        else rel in tracked_files
    )

    if is_tracked:
        return f"Tracked environment file must not be committed to Git: {rel}"

    ignored = _is_git_ignored(root, rel)

    if ignored is None:
        return (
            "Forbidden environment file present "
            f"(Git unavailable to verify ignore status): {rel}"
        )

    if not ignored:
        return f"Forbidden unignored environment file present in workspace/repo: {rel}"

    return None


class SecretScanError(RuntimeError):
    """Raised when Git candidate enumeration fails so scanning fails closed."""


def _run_git_ls_files(root: Path, *extra_args: str) -> list[str]:
    """Run git ls-files -z and return normalized POSIX-style relative paths."""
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
        raise SecretScanError(
            f"Git executable unavailable during secret scan: {exc}"
        ) from exc

    except subprocess.SubprocessError as exc:
        raise SecretScanError(
            f"Git candidate enumeration failed: {exc}"
        ) from exc

    if proc.returncode != 0:
        err_text = proc.stderr.decode(
            "utf-8", errors="replace"
        ).strip()

        detail = f": {err_text}" if err_text else ""

        raise SecretScanError(
            f"Git candidate enumeration exited with status "
            f"{proc.returncode}{detail}"
        )

    raw_stdout = proc.stdout.decode(
        "utf-8", errors="surrogateescape"
    )

    entries = [
        entry for entry in raw_stdout.split("\0") if entry
    ]

    return [
        PurePosixPath(entry.replace("\\", "/")).as_posix()
        for entry in entries
    ]


def list_scan_candidates(root: Path = REPO_ROOT) -> list[str]:
    """Return deduplicated tracked plus untracked non-ignored relative POSIX paths."""
    tracked = _run_git_ls_files(root)

    untracked_unignored = _run_git_ls_files(
        root, "--others", "--exclude-standard"
    )

    return sorted(set(tracked) | set(untracked_unignored))


def _collect_workspace_files(resolved_root: Path, candidates: list[str]) -> dict[str, Path]:
    """Collect deduplicated relative POSIX file paths in workspace and Git index."""
    files_to_scan: dict[str, Path] = {}

    for path in resolved_root.rglob("*"):
        if not path.is_file():
            continue

        rel_path = path.relative_to(resolved_root)
        if any(part in SKIP_DIR_NAMES for part in rel_path.parts):
            continue

        try:
            resolved_file = path.resolve()
            resolved_file.relative_to(resolved_root)
        except (OSError, ValueError):
            continue

        files_to_scan[rel_path.as_posix()] = resolved_file

    seen_keys = (
        {key.casefold() for key in files_to_scan}
        if os.name == "nt"
        else set(files_to_scan)
    )
    for rel in candidates:
        rel_parts = PurePosixPath(rel).parts
        if any(part in SKIP_DIR_NAMES for part in rel_parts):
            continue
        lookup_key = rel.casefold() if os.name == "nt" else rel
        if lookup_key in seen_keys:
            continue

        candidate_path = (resolved_root / Path(*rel_parts)).resolve()
        try:
            candidate_path.relative_to(resolved_root)
        except ValueError:
            continue
        if not candidate_path.is_file():
            continue

        files_to_scan[rel] = candidate_path
        seen_keys.add(lookup_key)

    return files_to_scan


def scan_repository(root: Path = REPO_ROOT) -> list[str]:
    """Return findings without ever printing raw matched secret values."""
    resolved_root = root.resolve()

    git_error: str | None = None
    try:
        candidates = list_scan_candidates(resolved_root)
    except SecretScanError as exc:
        candidates = []
        git_error = str(exc)

    files_to_scan = _collect_workspace_files(resolved_root, candidates)
    findings: list[str] = []
    tracked_files: set[str] | None = None
    git_checked = git_error is not None

    for rel in sorted(files_to_scan):
        path = files_to_scan[rel]
        is_env_file = path.name == ".env" or path.name.startswith(".env.")

        if is_env_file and rel not in ALLOWED_ENV_EXAMPLE_FILES:
            if not git_checked:
                tracked_files = _get_git_tracked_files(resolved_root)
                git_checked = True

            env_finding = _check_env_file_policy(resolved_root, rel, tracked_files)
            if env_finding is None:
                # Verified untracked and Git-ignored local .env files must not
                # trigger secret-pattern false positives.
                continue
            findings.append(env_finding)

        if path.suffix.lower() in BINARY_SUFFIXES:
            continue

        try:
            content = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue

        # Detect known secret patterns without printing secret values.
        for label, pattern in SECRET_PATTERNS:
            if pattern.search(content):
                findings.append(f"Potential {label} detected in {rel} (redacted)")

        # Prevent privileged backend keys from being referenced in frontend files.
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
                    findings.append(
                        f"Forbidden privileged key '{key_name}' referenced in frontend file {rel}"
                    )

    if git_error is not None:
        findings.append(git_error)

    return findings


def main() -> int:
    findings = scan_repository()

    if findings:
        print("SECRET SCAN FAILED:")

        for item in findings:
            print(f"  - {item}")

        return 1

    print(
        "Secret scan passed: no committed/unignored .env files "
        "or known secret patterns detected."
    )

    return 0


if __name__ == "__main__":
    sys.exit(main())