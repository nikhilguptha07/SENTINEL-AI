"""Tests for Git-aware environment file and secret pattern detection in scripts/secret_scan.py."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from scripts import secret_scan


def _init_git_repo(repo: Path) -> None:
    subprocess.run(["git", "init"], cwd=repo, check=True, capture_output=True)
    subprocess.run(["git", "config", "user.name", "Test User"], cwd=repo, check=True, capture_output=True)
    subprocess.run(
        ["git", "config", "user.email", "test@example.com"],
        cwd=repo,
        check=True,
        capture_output=True,
    )


def test_tracked_env_file_is_detected_even_when_in_gitignore(tmp_path: Path) -> None:
    _init_git_repo(tmp_path)
    (tmp_path / ".gitignore").write_text(".env\nbackend/.env\n", encoding="utf-8")
    (tmp_path / "backend").mkdir()
    groq_tok = "gsk_" + "TrackedSecret1234567890"
    env_file = tmp_path / "backend" / ".env"
    env_file.write_text(f"APP_ENV=development\nGROQ_API_KEY={groq_tok}\n", encoding="utf-8")

    # Force-add a .env file that is also listed in .gitignore
    subprocess.run(["git", "add", ".gitignore"], cwd=tmp_path, check=True, capture_output=True)
    subprocess.run(["git", "add", "-f", "backend/.env"], cwd=tmp_path, check=True, capture_output=True)

    findings = secret_scan.scan_repository(tmp_path)
    joined = "\n".join(findings)
    assert "Tracked environment file must not be committed to Git: backend/.env" in joined
    assert "Potential Groq API Key detected in backend/.env (redacted)" in joined
    assert groq_tok not in joined


def test_ignored_local_env_with_valid_credentials_is_allowed(tmp_path: Path) -> None:
    _init_git_repo(tmp_path)
    (tmp_path / ".gitignore").write_text(".env\nbackend/.env\n", encoding="utf-8")
    (tmp_path / "backend").mkdir()

    groq_tok = "gsk_" + "AbCdEf1234567890" * 2
    hindsight_tok = "hsk_" + "XyZ9876543210abcd"
    supa_tok = "sb_secret_" + "SupaTestToken123456"
    jwt_tok = "eyJ" + "header123456" + "." + "payload123456" + "." + "sig1234567890"

    (tmp_path / "backend" / ".env").write_text(
        "\n".join(
            [
                "APP_ENV=development",
                f"GROQ_API_KEY={groq_tok}",
                f"HINDSIGHT_API_KEY={hindsight_tok}",
                f"SUPABASE_SERVICE_ROLE_KEY={supa_tok}",
                f"SUPABASE_ANON_KEY={jwt_tok}",
            ]
        ),
        encoding="utf-8",
    )
    subprocess.run(["git", "add", ".gitignore"], cwd=tmp_path, check=True, capture_output=True)

    assert secret_scan.scan_repository(tmp_path) == []


def test_unignored_env_file_is_flagged(tmp_path: Path) -> None:
    _init_git_repo(tmp_path)
    (tmp_path / ".gitignore").write_text("*.log\n", encoding="utf-8")
    (tmp_path / ".env.local").write_text("APP_ENV=development\n", encoding="utf-8")
    subprocess.run(["git", "add", ".gitignore"], cwd=tmp_path, check=True, capture_output=True)

    findings = secret_scan.scan_repository(tmp_path)
    assert any("Forbidden unignored environment file" in f and ".env.local" in f for f in findings)


def test_allowed_env_example_files_pass_when_clean_and_fail_on_secret(tmp_path: Path) -> None:
    _init_git_repo(tmp_path)
    (tmp_path / ".env.example").write_text("GROQ_API_KEY=your_groq_api_key_here\n", encoding="utf-8")
    (tmp_path / "backend").mkdir()
    (tmp_path / "backend" / ".env.example").write_text("SUPABASE_URL=https://your-project-ref.supabase.co\n", encoding="utf-8")
    (tmp_path / "frontend").mkdir()
    (tmp_path / "frontend" / ".env.example").write_text(
        "# Never put SUPABASE_SERVICE_ROLE_KEY here\nVITE_SUPABASE_URL=https://your-project-ref.supabase.co\n",
        encoding="utf-8",
    )

    assert secret_scan.scan_repository(tmp_path) == []

    leaked_tok = "gsk_" + "ExampleLeakToken1234567890"
    (tmp_path / "backend" / ".env.example").write_text(f"GROQ_API_KEY={leaked_tok}\n", encoding="utf-8")
    findings = secret_scan.scan_repository(tmp_path)
    joined = "\n".join(findings)
    assert "Potential Groq API Key detected in backend/.env.example (redacted)" in joined
    assert leaked_tok not in joined


def test_non_env_files_still_detect_all_secret_patterns_without_printing_values(tmp_path: Path) -> None:
    _init_git_repo(tmp_path)
    (tmp_path / ".gitignore").write_text("notes.txt\n", encoding="utf-8")
    (tmp_path / "src").mkdir()

    # Construct synthetic test secret shapes dynamically so this test file stays scan-clean
    groq_tok = "gsk_" + "AbCdEf1234567890" * 2
    hindsight_tok = "hsk_" + "XyZ9876543210abcd"
    supa_tok = "sb_secret_" + "SupaTestToken123456"
    gh_tok = "ghp_" + "GitHubTestToken123456789"
    jwt_tok = "eyJ" + "header123456" + "." + "payload123456" + "." + "sig1234567890"
    aws_tok = "AKIA" + "1234567890ABCDEF"
    priv_hdr = "-----BEGIN " + "RSA PRIVATE KEY-----"

    (tmp_path / "src" / "config.py").write_text(
        "\n".join(
            [
                f"GROQ = '{groq_tok}'",
                f"HINDSIGHT = '{hindsight_tok}'",
                f"SUPA = '{supa_tok}'",
                f"GH = '{gh_tok}'",
            ]
        ),
        encoding="utf-8",
    )
    (tmp_path / "notes.txt").write_text(
        f"JWT={jwt_tok}\nAWS={aws_tok}\n{priv_hdr}\n",
        encoding="utf-8",
    )
    subprocess.run(["git", "add", ".gitignore", "src/config.py"], cwd=tmp_path, check=True, capture_output=True)

    findings = secret_scan.scan_repository(tmp_path)
    joined = "\n".join(findings)

    for expected_label in (
        "Groq API Key",
        "Hindsight API Key",
        "Supabase Secret Key",
        "GitHub Classic PAT",
        "JWT Token",
        "AWS Access Key",
        "Private Key Header",
    ):
        assert expected_label in joined

    for raw_secret in (groq_tok, hindsight_tok, supa_tok, gh_tok, jwt_tok, aws_tok):
        assert raw_secret not in joined


def test_git_unavailable_fails_safely_for_env_files(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Even without a .git directory or when git binary fails, .env must fail safely
    (tmp_path / ".env").write_text("APP_ENV=development\n", encoding="utf-8")

    findings_no_git_dir = secret_scan.scan_repository(tmp_path)
    assert any("Git unavailable" in f and ".env" in f for f in findings_no_git_dir)

    _init_git_repo(tmp_path)
    (tmp_path / ".gitignore").write_text(".env\n", encoding="utf-8")

    def _raise_os_error(*_args: object, **_kwargs: object) -> object:
        raise FileNotFoundError("git binary missing")

    monkeypatch.setattr(secret_scan.subprocess, "run", _raise_os_error)
    findings_missing_git_bin = secret_scan.scan_repository(tmp_path)
    assert any("Git unavailable" in f and ".env" in f for f in findings_missing_git_bin)


def test_skip_dir_names_only_checks_relative_path_parts(tmp_path: Path) -> None:
    # Ancestor directory named 'build' above repo root must not cause repo files to be skipped
    repo = tmp_path / "build" / "sentinel-repo"
    repo.mkdir(parents=True)
    _init_git_repo(repo)
    (repo / "src").mkdir()
    leaked_tok = "gsk_" + "AncestorBuildDirLeak123456"
    (repo / "src" / "app.py").write_text(f"KEY = '{leaked_tok}'\n", encoding="utf-8")
    subprocess.run(["git", "add", "src/app.py"], cwd=repo, check=True, capture_output=True)

    findings = secret_scan.scan_repository(repo)
    assert any("Potential Groq API Key detected in src/app.py (redacted)" in f for f in findings)
