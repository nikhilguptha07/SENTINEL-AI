"""Verify Supabase connectivity, schema tables, and RLS enforcement safely.

Never prints or logs secret keys. Safe to run in offline CI with ``--allow-unconfigured``.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path
from typing import Iterable

import httpx

REPO_ROOT = Path(__file__).resolve().parents[1]
REQUIRED_TABLES = (
    "profiles",
    "organizations",
    "organization_members",
    "incidents",
    "incident_analyses",
    "incident_feedback",
    "memory_references",
)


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


def check_supabase(require_live: bool = False, timeout: float = 10.0) -> int:
    _load_env_file(REPO_ROOT / "backend" / ".env")
    _load_env_file(REPO_ROOT / ".env")

    url = os.environ.get("SUPABASE_URL", "").strip().rstrip("/")
    anon_key = os.environ.get("SUPABASE_ANON_KEY", "").strip()
    service_key = os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "").strip()

    url_ok = not _is_placeholder(url, ("your-project-ref", "example.com"))
    anon_ok = not _is_placeholder(anon_key, ("your_supabase_anon_key",))
    service_ok = not _is_placeholder(service_key, ("your_supabase_service_role_key",))

    print("Supabase Configuration Check:")
    print(f"  SUPABASE_URL:              {'configured' if url_ok else 'not configured (placeholder/empty)'}")
    print(f"  SUPABASE_ANON_KEY:         {'configured (redacted)' if anon_ok else 'not configured (placeholder/empty)'}")
    print(f"  SUPABASE_SERVICE_ROLE_KEY: {'configured (redacted)' if service_ok else 'not configured (placeholder/empty)'}")

    if not (url_ok and (anon_ok or service_ok)):
        msg = "Supabase live credentials are not configured locally; skipping live connectivity probe."
        print(msg)
        return 1 if require_live else 0

    failures: list[str] = []
    with httpx.Client(timeout=timeout) as client:
        # 1. Auth health probe
        auth_apikey = anon_key if anon_ok else service_key
        try:
            auth_resp = client.get(f"{url}/auth/v1/health", headers={"apikey": auth_apikey})
            print(f"  Auth health (/auth/v1/health): HTTP {auth_resp.status_code}")
            if auth_resp.status_code >= 400:
                failures.append(f"Auth health endpoint returned HTTP {auth_resp.status_code}")
        except httpx.HTTPError as exc:
            failures.append(f"Auth health check failed: {type(exc).__name__}")

        # 2. Verify required tables exist using service role (if provided)
        if service_ok:
            headers = {
                "apikey": service_key,
                "Authorization": f"Bearer {service_key}",
            }
            for table in REQUIRED_TABLES:
                try:
                    resp = client.get(f"{url}/rest/v1/{table}?select=*&limit=1", headers=headers)
                    status_label = "OK" if resp.status_code == 200 else f"HTTP {resp.status_code}"
                    print(f"  Table '{table}': {status_label}")
                    if resp.status_code != 200:
                        failures.append(f"Table '{table}' check returned HTTP {resp.status_code}")
                except httpx.HTTPError as exc:
                    failures.append(f"Table '{table}' request failed: {type(exc).__name__}")

        # 3. Verify unauthenticated anon access cannot read private incidents
        if anon_ok:
            anon_headers = {
                "apikey": anon_key,
                "Authorization": f"Bearer {anon_key}",
            }
            try:
                rls_resp = client.get(f"{url}/rest/v1/incidents?select=id&limit=1", headers=anon_headers)
                if rls_resp.status_code in (401, 403):
                    print(f"  Anon RLS check on 'incidents': blocked (HTTP {rls_resp.status_code})")
                elif rls_resp.status_code == 200 and rls_resp.json() == []:
                    print("  Anon RLS check on 'incidents': 0 rows returned (RLS enforced)")
                else:
                    failures.append(
                        f"Anon RLS check on 'incidents' returned unexpected status {rls_resp.status_code} or non-empty data"
                    )
            except httpx.HTTPError as exc:
                failures.append(f"Anon RLS check failed: {type(exc).__name__}")

    if failures:
        print("Supabase verification FAILED:")
        for item in failures:
            print(f"  - {item}")
        return 1

    print("Supabase connectivity and schema verification passed.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify Supabase connectivity and schema status.")
    parser.add_argument(
        "--require-live",
        action="store_true",
        help="Exit non-zero if Supabase credentials are missing or unreachable.",
    )
    args = parser.parse_args()
    return check_supabase(require_live=args.require_live)


if __name__ == "__main__":
    sys.exit(main())
