"""Offline integration checks for database schema, RLS security, datasets, and frontend safety."""

from __future__ import annotations

import re
from pathlib import Path

from memory import build_org_bank_id
from scripts.secret_scan import scan_repository
from scripts.seed_synthetic_data import load_catalog, validate_datasets

REPO_ROOT = Path(__file__).resolve().parents[2]
REQUIRED_TABLES = (
    "profiles",
    "organizations",
    "organization_members",
    "incidents",
    "incident_analyses",
    "incident_feedback",
    "memory_references",
)


def test_migrations_define_all_core_tables_triggers_and_no_pgvector() -> None:
    m1 = (REPO_ROOT / "database" / "migrations" / "0001_initial_schema.sql").read_text(encoding="utf-8").lower()
    m2 = (
        REPO_ROOT / "database" / "migrations" / "0002_auth_triggers_constraints_and_indexes.sql"
    ).read_text(encoding="utf-8").lower()
    combined = f"{m1}\n{m2}"

    for table in REQUIRED_TABLES:
        assert f"create table if not exists public.{table}" in m1, f"Missing table {table} in 0001"

    # Must use Hindsight Cloud for AI memory, never pgvector
    non_comment_sql = "\n".join(
        line for line in combined.splitlines() if not line.lstrip().startswith("--")
    )
    assert re.search(r"create\s+extension\b[^;]*\bvector\b", non_comment_sql) is None
    assert re.search(r"\bvector\s*\(", non_comment_sql) is None

    # Auth provisioning, timestamp triggers, and cross-org parent consistency guards
    assert "on_auth_user_created" in m2
    assert "public.handle_new_user" in m2
    assert "and o.is_demo = true" in m2
    assert "public.set_updated_at" in m2
    assert "public.enforce_incident_org_consistency" in m2
    assert "public.build_hindsight_bank_id" in m2


def test_rls_policies_cover_every_table_and_have_no_permissive_bypass() -> None:
    p1 = (REPO_ROOT / "database" / "policies" / "0001_rls_policies.sql").read_text(encoding="utf-8").lower()
    p2 = (REPO_ROOT / "database" / "policies" / "0002_rls_hardening.sql").read_text(encoding="utf-8").lower()
    combined = f"{p1}\n{p2}"

    for table in REQUIRED_TABLES:
        assert f"alter table public.{table} enable row level security" in p1
        assert f"revoke all on table public.{table} from anon" in p2

    assert "set search_path = public, pg_temp" in p2
    assert "public.is_org_member" in p2
    assert "public.is_org_admin" in p2

    # Never allow blanket permissive RLS policies
    assert "using (true)" not in combined
    assert "with check (true)" not in combined


def test_seed_sql_and_synthetic_catalog_match_hindsight_bank_ids() -> None:
    summary = validate_datasets()
    assert summary["organizations"] >= 2
    assert summary["incidents"] >= 10
    assert len(summary["categories"]) == 8

    catalog = load_catalog()
    seed_sql = (
        REPO_ROOT / "database" / "seed" / "0001_demo_org_and_synthetic_incidents.sql"
    ).read_text(encoding="utf-8")

    for org in catalog["organizations"]:
        assert org["hindsight_bank_id"] == build_org_bank_id(org["id"])
        assert org["id"] in seed_sql
        assert org["hindsight_bank_id"] in seed_sql

    for inc in catalog["incidents"]:
        assert inc["incident_id"] in seed_sql


def test_no_privileged_keys_exposed_in_frontend_and_secret_scan_clean() -> None:
    assert scan_repository() == []

    frontend_code_roots = [
        REPO_ROOT / "frontend" / "src",
        REPO_ROOT / "frontend" / "public",
        REPO_ROOT / "frontend" / "index.html",
        REPO_ROOT / "frontend" / ".env.example",
    ]
    forbidden_env_names = (
        "SUPABASE_SERVICE_ROLE_KEY",
        "GROQ_API_KEY",
        "HINDSIGHT_API_KEY",
    )
    for root in frontend_code_roots:
        if not root.exists():
            continue
        paths = [root] if root.is_file() else list(root.rglob("*"))
        for path in paths:
            if not path.is_file():
                continue
            try:
                content = path.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                continue
            lines_to_check = (
                [line for line in content.splitlines() if not line.lstrip().startswith("#")]
                if path.name == ".env.example"
                else content.splitlines()
            )
            cleaned = "\n".join(lines_to_check)
            for key_name in forbidden_env_names:
                assert key_name not in cleaned, f"Forbidden server key reference {key_name} found in {path}"
