"""Verify Supabase connectivity, schema, migration status, and RLS enforcement safely.

Read-only checks only:
- Never applies migrations automatically.
- Never prints or logs secret values.
- Reports exact missing environment variables when unconfigured.
- Generates a manual Migration Execution Checklist when migrations are pending or unverified.
"""

from __future__ import annotations

import argparse
import os
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable

from urllib.parse import urlparse

import httpx

REPO_ROOT = Path(__file__).resolve().parents[1]

TABLE_COLUMN_SPEC: dict[str, str] = {
    "profiles": "id,email,full_name,avatar_url,created_at,updated_at",
    "organizations": "id,name,slug,hindsight_bank_id,created_by,created_at,updated_at",
    "organization_members": "id,organization_id,user_id,role,created_at",
    "incidents": (
        "id,organization_id,created_by,title,service_name,environment,"
        "description,error_logs,reported_severity,classified_severity,status,metadata,created_at,updated_at"
    ),
    "incident_analyses": (
        "id,incident_id,organization_id,severity,summary,root_cause_hypotheses,"
        "recommended_actions,recalled_memories,evidence_references,memory_enabled,"
        "analysis_status,warnings,model_used,created_at"
    ),
    "incident_feedback": (
        "id,incident_id,analysis_id,organization_id,submitted_by,outcome,"
        "confirmed_root_cause,successful_fix,failed_fixes,recommendation_helpful,"
        "engineer_notes,retained_in_memory,created_at"
    ),
    "memory_references": (
        "id,organization_id,incident_id,feedback_id,bank_id,operation,"
        "hindsight_document_id,verified,summary,metadata,created_at"
    ),
}
REQUIRED_TABLES = tuple(TABLE_COLUMN_SPEC.keys())

MIGRATION_CHECKLIST = [
    ("database/migrations/0001_initial_schema.sql", "Core relational tables & base indexes"),
    (
        "database/migrations/0002_auth_triggers_constraints_and_indexes.sql",
        "is_demo flag, updated_at triggers, cross-org guard, on_auth_user_created, indexes",
    ),
    (
        "database/migrations/0003_feedback_retention_jobs.sql",
        "Durable feedback retention jobs table, indexes & consistency trigger",
    ),
    (
        "database/policies/0002_rls_hardening.sql",
        "Enable RLS on all 7 core tables, pin search_path, revoke anon, harden policies (supersedes 0001_rls_policies.sql)",
    ),
    (
        "database/policies/0003_feedback_retention_jobs_rls.sql",
        "Enable RLS & service_role/authenticated grants on feedback_retention_jobs",
    ),
    ("database/seed/0001_demo_org_and_synthetic_incidents.sql", "Optional idempotent synthetic demo seed"),
]


@dataclass
class SupabaseVerificationReport:
    missing_env_vars: list[str] = field(default_factory=list)
    project_host: str = ""
    url_reachable: bool = False
    anon_auth_accepted: bool = False
    service_auth_accepted: bool = False
    tables_verified: list[str] = field(default_factory=list)
    missing_or_incomplete_tables: list[str] = field(default_factory=list)
    migration_0002_present: bool = False
    rls_verified_tables: list[str] = field(default_factory=list)
    rls_failed_tables: list[str] = field(default_factory=list)
    failures: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def _load_env_file(path: Path) -> None:
    """Populate missing os.environ entries from a local .env file without overwriting."""
    if not path.is_file():
        return
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def _is_placeholder(value: str, markers: Iterable[str]) -> bool:
    lowered = value.strip().lower()
    if not lowered:
        return True
    return any(marker in lowered for marker in markers)


def print_migration_checklist(pending_reason: str) -> None:
    print("\nManual Migration Execution Checklist (requires explicit approval):")
    print(f"  Reason: {pending_reason}")
    for idx, (rel_path, desc) in enumerate(MIGRATION_CHECKLIST, start=1):
        print(f"  [ ] Step {idx}: Run {rel_path} ({desc})")


def verify_supabase_live(timeout: float = 10.0) -> SupabaseVerificationReport:
    """Run safe, read-only Supabase connectivity, schema, and RLS checks."""
    _load_env_file(REPO_ROOT / "backend" / ".env")
    _load_env_file(REPO_ROOT / ".env")

    report = SupabaseVerificationReport()
    url = os.environ.get("SUPABASE_URL", "").strip().rstrip("/")
    anon_key = os.environ.get("SUPABASE_ANON_KEY", "").strip()
    service_key = os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "").strip()

    url_ok = not _is_placeholder(url, ("your-project-ref", "example.com"))
    anon_ok = not _is_placeholder(anon_key, ("your_supabase_anon_key",))
    service_ok = not _is_placeholder(service_key, ("your_supabase_service_role_key",))

    if not url_ok:
        report.missing_env_vars.append("SUPABASE_URL")
    if not anon_ok:
        report.missing_env_vars.append("SUPABASE_ANON_KEY")
    if not service_ok:
        report.missing_env_vars.append("SUPABASE_SERVICE_ROLE_KEY")

    if not url_ok or not (anon_ok or service_ok):
        return report

    report.project_host = urlparse(url).hostname or ""

    with httpx.Client(timeout=timeout) as client:
        # 1. Reachability + Auth health
        auth_apikey = anon_key if anon_ok else service_key
        try:
            health_resp = client.get(f"{url}/auth/v1/health", headers={"apikey": auth_apikey})
            if health_resp.status_code < 400:
                report.url_reachable = True
            else:
                report.failures.append(f"Auth health endpoint returned HTTP {health_resp.status_code}")
        except httpx.HTTPError as exc:
            report.failures.append(f"Supabase URL unreachable: {type(exc).__name__}")
            return report

        # 2. Verify ANON key acceptance via /auth/v1/settings
        if anon_ok:
            try:
                settings_resp = client.get(
                    f"{url}/auth/v1/settings",
                    headers={"apikey": anon_key, "Authorization": f"Bearer {anon_key}"},
                )
                if settings_resp.status_code == 200:
                    report.anon_auth_accepted = True
                else:
                    report.failures.append(
                        f"SUPABASE_ANON_KEY rejected by /auth/v1/settings (HTTP {settings_resp.status_code})"
                    )
            except httpx.HTTPError as exc:
                report.failures.append(f"Anon auth check failed: {type(exc).__name__}")

        # 3. Verify SERVICE_ROLE key acceptance + PostgREST PostgreSQL schema
        if service_ok:
            svc_headers = {
                "apikey": service_key,
                "Authorization": f"Bearer {service_key}",
            }
            try:
                admin_resp = client.get(
                    f"{url}/auth/v1/admin/users?per_page=1",
                    headers=svc_headers,
                )
                if admin_resp.status_code == 200:
                    report.service_auth_accepted = True
                else:
                    report.failures.append(
                        f"SUPABASE_SERVICE_ROLE_KEY rejected by /auth/v1/admin/users (HTTP {admin_resp.status_code})"
                    )
            except httpx.HTTPError as exc:
                report.failures.append(f"Service-role auth check failed: {type(exc).__name__}")

            for table, cols in TABLE_COLUMN_SPEC.items():
                try:
                    resp = client.get(
                        f"{url}/rest/v1/{table}?select={cols}&limit=0",
                        headers=svc_headers,
                    )
                    if resp.status_code == 200:
                        report.tables_verified.append(table)
                    else:
                        report.missing_or_incomplete_tables.append(table)
                        detail = ""
                        try:
                            payload = resp.json()
                            if isinstance(payload, dict) and (payload.get("code") or payload.get("message")):
                                code = str(payload.get("code") or "").strip()
                                msg = str(payload.get("message") or "").strip()
                                detail = f" ({code}: {msg})" if code else f" ({msg})"
                        except ValueError:
                            detail = ""
                        report.failures.append(
                            f"Table/columns check for '{table}' returned HTTP {resp.status_code}{detail}"
                        )
                except httpx.HTTPError as exc:
                    report.missing_or_incomplete_tables.append(table)
                    report.failures.append(f"Table '{table}' request failed: {type(exc).__name__}")

            # Check 0002 migration column `is_demo` on organizations
            try:
                m2_resp = client.get(
                    f"{url}/rest/v1/organizations?select=id,is_demo,hindsight_bank_id&limit=5",
                    headers=svc_headers,
                )
                if m2_resp.status_code == 200:
                    report.migration_0002_present = True
                    for org_row in m2_resp.json():
                        expected = f"sentinel-org-{org_row['id']}"
                        if org_row.get("hindsight_bank_id") != expected:
                            report.warnings.append(
                                f"Organization {org_row['id']} has non-standard hindsight_bank_id"
                            )
                else:
                    report.migration_0002_present = False
                    report.warnings.append(
                        f"Migration 0002 marker (organizations.is_demo) not present (HTTP {m2_resp.status_code})."
                    )
            except httpx.HTTPError as exc:
                report.warnings.append(f"Migration 0002 check failed: {type(exc).__name__}")

        # 4. Read-only RLS check across ALL 7 tenant-sensitive tables using unauthenticated anon key
        if anon_ok:
            anon_headers = {
                "apikey": anon_key,
                "Authorization": f"Bearer {anon_key}",
            }
            for table in REQUIRED_TABLES:
                try:
                    rls_resp = client.get(
                        f"{url}/rest/v1/{table}?select=id&limit=1",
                        headers=anon_headers,
                    )
                    if rls_resp.status_code in (401, 403):
                        report.rls_verified_tables.append(table)
                    elif rls_resp.status_code == 200 and rls_resp.json() == []:
                        report.rls_verified_tables.append(table)
                    else:
                        report.rls_failed_tables.append(table)
                        report.failures.append(
                            f"RLS check failed on '{table}': anon received HTTP {rls_resp.status_code} with rows"
                        )
                except httpx.HTTPError as exc:
                    report.rls_failed_tables.append(table)
                    report.failures.append(f"RLS check on '{table}' failed: {type(exc).__name__}")

    return report


def check_supabase(require_live: bool = False, timeout: float = 10.0) -> int:
    report = verify_supabase_live(timeout=timeout)

    print("Supabase Configuration Check:")
    for var_name in ("SUPABASE_URL", "SUPABASE_ANON_KEY", "SUPABASE_SERVICE_ROLE_KEY"):
        status = "MISSING / PLACEHOLDER" if var_name in report.missing_env_vars else "configured (redacted)"
        print(f"  {var_name:<26} {status}")

    if report.missing_env_vars and (
        "SUPABASE_URL" in report.missing_env_vars
        or (
            "SUPABASE_ANON_KEY" in report.missing_env_vars
            and "SUPABASE_SERVICE_ROLE_KEY" in report.missing_env_vars
        )
    ):
        print(
            "BLOCKED: Missing required Supabase credentials: "
            + ", ".join(report.missing_env_vars)
        )
        print_migration_checklist("Live Supabase database has not been verified yet.")
        return 1 if require_live else 0

    print(f"  URL Reachable (/auth/v1/health): {'PASS' if report.url_reachable else 'FAIL'}")
    if report.project_host:
        print(f"  Target Project Host:             {report.project_host}")
    if "SUPABASE_ANON_KEY" not in report.missing_env_vars:
        print(f"  Anon Auth (/auth/v1/settings):   {'PASS' if report.anon_auth_accepted else 'FAIL'}")
    if "SUPABASE_SERVICE_ROLE_KEY" not in report.missing_env_vars:
        print(f"  Service Role Auth (/admin/users): {'PASS' if report.service_auth_accepted else 'FAIL'}")
        print(f"  Tables verified (0001):          {len(report.tables_verified)}/{len(REQUIRED_TABLES)}")
        print(f"  Migration 0002 (is_demo):        {'PASS' if report.migration_0002_present else 'PENDING'}")
    if "SUPABASE_ANON_KEY" not in report.missing_env_vars:
        print(f"  RLS anon isolation verified:     {len(report.rls_verified_tables)}/{len(REQUIRED_TABLES)} tables")

    for warning in report.warnings:
        print(f"  WARNING: {warning}")

    if report.missing_or_incomplete_tables or not report.migration_0002_present:
        print_migration_checklist("One or more schema migrations/columns are pending.")

    if report.failures:
        print("Supabase verification FAILED:")
        for item in report.failures:
            print(f"  - {item}")
        return 1

    if report.missing_env_vars:
        print(
            "Partial verification completed; missing optional/required env vars: "
            + ", ".join(report.missing_env_vars)
        )
        return 1 if require_live else 0

    print("Supabase connectivity, schema, and RLS verification PASSED.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify Supabase connectivity, schema, and RLS status.")
    parser.add_argument(
        "--require-live",
        action="store_true",
        help="Exit non-zero if Supabase credentials are missing, unreachable, or verification fails.",
    )
    args = parser.parse_args()
    return check_supabase(require_live=args.require_live)


if __name__ == "__main__":
    sys.exit(main())
