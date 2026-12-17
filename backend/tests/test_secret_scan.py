"""Regression tests for scripts/secret_scan.py Git-aware secret scanning."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from scripts import secret_scan


def _git(repo: Path, *args: str) -> None:
    proc = subprocess.run(
        ["git", *args],
        cwd=str(repo),
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        raise AssertionError(f"git {' '.join(args)} failed: {proc.stderr}")


def _init_git_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init")
    _git(repo, "config", "user.email", "tester@example.com")
    _git(repo, "config", "user.name", "Tester")
    (repo / ".gitignore").write_text(".env\n.env.*\n!.env.example\n", encoding="utf-8")
    _git(repo, "add", ".gitignore")
    _git(repo, "commit", "-m", "init")
    return repo


def test_ignored_backend_env_does_not_fail_scan(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path)
    (repo / "backend").mkdir()
    dummy_groq = "gsk_" + "A1b2C3d4E5f6G7h8I9j0K1l2"
    (repo / "backend" / ".env").write_text(f"GROQ_API_KEY={dummy_groq}\n", encoding="utf-8")
    (repo / "backend" / ".env.example").write_text(
        "GROQ_API_KEY=your_groq_api_key_here\n",
        encoding="utf-8",
    )
    _git(repo, "add", "backend/.env.example")

    findings = secret_scan.scan_repository(repo)
    assert findings == []


def test_tracked_env_file_fails_scan(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path)
    (repo / "backend").mkdir()
    env_file = repo / "backend" / ".env"
    env_file.write_text("APP_ENV=development\n", encoding="utf-8")
    _git(repo, "add", "-f", "backend/.env")

    findings = secret_scan.scan_repository(repo)
    assert any("backend/.env" in f for f in findings)


def test_unignored_untracked_env_file_fails_scan(tmp_path: Path) -> None:
    repo = tmp_path / "repo_no_ignore"
    repo.mkdir()
    _git(repo, "init")
    (repo / "backend").mkdir()
    (repo / "backend" / ".env").write_text("APP_ENV=development\n", encoding="utf-8")

    findings = secret_scan.scan_repository(repo)
    assert any("backend/.env" in f for f in findings)


def test_tracked_env_example_with_real_secret_fails_scan(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path)
    (repo / "backend").mkdir()
    dummy_groq = "gsk_" + "Z9y8X7w6V5u4T3s2R1q0P9o8"
    (repo / "backend" / ".env.example").write_text(
        f"GROQ_API_KEY={dummy_groq}\n",
        encoding="utf-8",
    )
    _git(repo, "add", "backend/.env.example")

    findings = secret_scan.scan_repository(repo)
    assert any("Groq API Key" in f and "backend/.env.example" in f for f in findings)
    assert all(dummy_groq not in f for f in findings)


def test_placeholder_env_example_passes_scan(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path)
    (repo / "backend").mkdir()
    (repo / "frontend").mkdir()
    (repo / ".env.example").write_text("GROQ_API_KEY=your_groq_api_key_here\n", encoding="utf-8")
    (repo / "backend" / ".env.example").write_text("HINDSIGHT_API_KEY=your_hindsight_api_key_here\n", encoding="utf-8")
    (repo / "frontend" / ".env.example").write_text("VITE_SUPABASE_ANON_KEY=your_supabase_anon_key_here\n", encoding="utf-8")
    _git(repo, "add", ".env.example", "backend/.env.example", "frontend/.env.example")

    assert secret_scan.scan_repository(repo) == []


def test_known_secret_in_tracked_python_file_detected(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path)
    (repo / "backend").mkdir()
    dummy_hindsight = "hsk_" + "AbCdEfGhIjKlMnOpQrSt"
    (repo / "backend" / "leak.py").write_text(
        f'KEY = "{dummy_hindsight}"\n',
        encoding="utf-8",
    )
    _git(repo, "add", "backend/leak.py")

    findings = secret_scan.scan_repository(repo)
    assert any("Hindsight API Key" in f and "backend/leak.py" in f for f in findings)
    assert all(dummy_hindsight not in f for f in findings)


def test_git_unavailable_or_enumeration_failure_fails_closed(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # 1. Non-git directory -> git ls-files returns non-zero -> scan fails closed
    non_git = tmp_path / "not_a_git_repo"
    non_git.mkdir()
    findings_non_git = secret_scan.scan_repository(non_git)
    assert len(findings_non_git) == 1
    assert "exited with status" in findings_non_git[0]

    # 2. git binary missing -> OSError -> fail closed + main() returns 1
    def _raise_not_found(*_args, **_kwargs):
        raise FileNotFoundError("git executable not found")

    monkeypatch.setattr(subprocess, "run", _raise_not_found)
    findings_missing = secret_scan.scan_repository(tmp_path)
    assert len(findings_missing) == 1
    assert "Git executable unavailable" in findings_missing[0]

    monkeypatch.setattr(secret_scan, "REPO_ROOT", tmp_path)
    assert secret_scan.main() == 1
