"""Validate and idempotently seed SENTINEL AI synthetic incident datasets.

Supports safe offline validation (``--dry-run``) as well as repeatable Supabase
PostgreSQL seeding (``--seed-supabase``) and opt-in Hindsight Cloud seeding
(``--seed-hindsight``). Never writes secrets or fabricates provider results.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any
from uuid import UUID

import httpx

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

CATALOG_PATH = REPO_ROOT / "datasets" / "synthetic_incidents" / "incident_catalog.json"
DEMO_PAIR_PATH = REPO_ROOT / "datasets" / "synthetic_incidents" / "payment_service_demo.json"

REQUIRED_CATEGORIES = {
    "database_connection_exhaustion",
    "api_timeout",
    "memory_exhaustion",
    "authentication_failure",
    "deployment_regression",
    "service_unavailability",
    "configuration_error",
    "recurring_production_incident",
}
VALID_ENVIRONMENTS = {"production", "staging", "development"}
VALID_SEVERITIES = {"critical", "high", "medium", "low"}
VALID_STATUSES = {"open", "investigating", "resolved"}


def _load_env_file(path: Path) -> None:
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


def load_catalog(path: Path = CATALOG_PATH) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def validate_datasets(
    catalog_path: Path = CATALOG_PATH,
    demo_pair_path: Path = DEMO_PAIR_PATH,
) -> dict[str, Any]:
    """Validate synthetic datasets against API contract, schema, and isolation invariants."""
    catalog = load_catalog(catalog_path)
    demo_pair = json.loads(demo_pair_path.read_text(encoding="utf-8"))

    assert catalog.get("synthetic") is True, "Catalog must explicitly mark synthetic=true"
    orgs = catalog.get("organizations", [])
    incidents = catalog.get("incidents", [])
    assert len(orgs) >= 2, "Expected at least 2 organizations for multi-tenant isolation coverage"

    org_ids: set[str] = set()
    for org in orgs:
        org_uuid = str(UUID(org["id"]))
        org_ids.add(org_uuid)
        expected_bank = f"sentinel-org-{org_uuid}"
        assert org["hindsight_bank_id"] == expected_bank, (
            f"Organization {org_uuid} bank_id mismatch: {org['hindsight_bank_id']}"
        )

    seen_incident_ids: set[str] = set()
    seen_categories: set[str] = set()
    verified_count = 0
    failed_fix_count = 0

    for inc in incidents:
        inc_id = str(UUID(inc["incident_id"]))
        assert inc_id not in seen_incident_ids, f"Duplicate incident_id: {inc_id}"
        seen_incident_ids.add(inc_id)

        org_id = str(UUID(inc["organization_id"]))
        assert org_id in org_ids, f"Incident {inc_id} references unknown org {org_id}"

        title = inc["title"]
        assert 3 <= len(title) <= 200, f"Title length out of contract bounds: {inc_id}"
        assert 1 <= len(inc["service_name"]) <= 100
        assert inc["environment"] in VALID_ENVIRONMENTS
        assert 10 <= len(inc["description"]) <= 5000
        assert 1 <= len(inc["error_logs"]) <= 20000
        assert inc["reported_severity"] in VALID_SEVERITIES
        assert inc["status"] in VALID_STATUSES
        assert inc.get("metadata", {}).get("synthetic") is True

        category = inc["category"]
        seen_categories.add(category)

        parent_id = inc.get("is_recurring_pair_with")
        if parent_id is not None:
            assert parent_id in seen_incident_ids, (
                f"Recurring incident {inc_id} references unknown or later parent {parent_id}"
            )

        analysis = inc.get("analysis")
        if analysis:
            UUID(analysis["analysis_id"])
            assert analysis["severity"] in VALID_SEVERITIES
            for hyp in analysis.get("root_cause_hypotheses", []):
                assert hyp["is_verified"] is False, (
                    f"AI hypothesis in {inc_id} must start with is_verified=false"
                )

        fb = inc.get("verified_feedback")
        if fb:
            UUID(fb["feedback_id"])
            assert fb["outcome"] in {"resolved", "partially_resolved", "unresolved"}
            assert fb.get("confirmed_root_cause"), f"Missing confirmed_root_cause in {inc_id}"
            assert fb.get("successful_fix"), f"Missing successful_fix in {inc_id}"
            failed_fixes = fb.get("failed_fixes") or []
            assert len(failed_fixes) >= 1, f"Expected at least 1 failed_fix warning in {inc_id}"
            verified_count += 1
            failed_fix_count += len(failed_fixes)

        mem_ref = inc.get("memory_reference")
        if mem_ref:
            UUID(mem_ref["memory_reference_id"])
            assert mem_ref["operation"] in {"retain", "recall", "reflect"}

    missing_categories = REQUIRED_CATEGORIES - seen_categories
    assert not missing_categories, f"Missing required incident categories: {sorted(missing_categories)}"

    assert demo_pair["incident_a"]["service_name"] == "payment-service"
    assert demo_pair["incident_b"]["service_name"] == "payment-service"
    assert demo_pair["incident_a"]["verified_feedback"]["failed_fixes"]

    return {
        "organizations": len(orgs),
        "incidents": len(incidents),
        "categories": sorted(seen_categories),
        "verified_resolutions": verified_count,
        "failed_fixes": failed_fix_count,
    }


def _postgrest_upsert(
    client: httpx.Client,
    base_url: str,
    service_key: str,
    table: str,
    rows: list[dict[str, Any]],
) -> None:
    if not rows:
        return
    resp = client.post(
        f"{base_url}/rest/v1/{table}?on_conflict=id",
        headers={
            "apikey": service_key,
            "Authorization": f"Bearer {service_key}",
            "Content-Type": "application/json",
            "Prefer": "resolution=merge-duplicates,return=minimal",
        },
        json=rows,
    )
    if resp.status_code not in (200, 201, 204):
        raise RuntimeError(f"Supabase upsert failed for '{table}': HTTP {resp.status_code} {resp.text[:200]}")


def seed_supabase(catalog: dict[str, Any]) -> None:
    url = os.environ.get("SUPABASE_URL", "").strip().rstrip("/")
    service_key = os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "").strip()
    if not url or "your-project-ref" in url or not service_key or "your_supabase" in service_key:
        raise RuntimeError("Valid SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY are required for --seed-supabase.")

    org_rows = [
        {
            "id": org["id"],
            "name": org["name"],
            "slug": org["slug"],
            "hindsight_bank_id": org["hindsight_bank_id"],
            "is_demo": bool(org.get("is_demo", False)),
        }
        for org in catalog["organizations"]
    ]

    incident_rows: list[dict[str, Any]] = []
    analysis_rows: list[dict[str, Any]] = []
    feedback_rows: list[dict[str, Any]] = []
    memory_ref_rows: list[dict[str, Any]] = []

    for inc in catalog["incidents"]:
        incident_rows.append(
            {
                "id": inc["incident_id"],
                "organization_id": inc["organization_id"],
                "title": inc["title"],
                "service_name": inc["service_name"],
                "environment": inc["environment"],
                "description": inc["description"],
                "error_logs": inc["error_logs"],
                "reported_severity": inc["reported_severity"],
                "classified_severity": inc.get("classified_severity"),
                "status": inc["status"],
                "metadata": inc.get("metadata", {}),
            }
        )
        analysis = inc.get("analysis")
        if analysis:
            analysis_rows.append(
                {
                    "id": analysis["analysis_id"],
                    "incident_id": inc["incident_id"],
                    "organization_id": inc["organization_id"],
                    "severity": analysis["severity"],
                    "summary": analysis["summary"],
                    "root_cause_hypotheses": analysis["root_cause_hypotheses"],
                    "recommended_actions": analysis["recommended_actions"],
                    "recalled_memories": analysis.get("recalled_memories", []),
                    "evidence_references": analysis.get("evidence_references", []),
                    "memory_enabled": analysis.get("memory_enabled", True),
                    "analysis_status": analysis.get("analysis_status", "completed"),
                    "warnings": analysis.get("warnings", []),
                    "model_used": analysis.get("model_used"),
                }
            )
        fb = inc.get("verified_feedback")
        if fb:
            feedback_rows.append(
                {
                    "id": fb["feedback_id"],
                    "incident_id": inc["incident_id"],
                    "analysis_id": analysis["analysis_id"] if analysis else None,
                    "organization_id": inc["organization_id"],
                    "outcome": fb["outcome"],
                    "confirmed_root_cause": fb.get("confirmed_root_cause"),
                    "successful_fix": fb.get("successful_fix"),
                    "failed_fixes": fb.get("failed_fixes", []),
                    "recommendation_helpful": fb.get("recommendation_helpful"),
                    "engineer_notes": fb.get("engineer_notes"),
                    "retained_in_memory": bool(fb.get("retained_in_memory", True)),
                }
            )
        mem_ref = inc.get("memory_reference")
        if mem_ref:
            memory_ref_rows.append(
                {
                    "id": mem_ref["memory_reference_id"],
                    "organization_id": inc["organization_id"],
                    "incident_id": inc["incident_id"],
                    "feedback_id": fb["feedback_id"] if fb else None,
                    "bank_id": f"sentinel-org-{inc['organization_id']}",
                    "operation": mem_ref["operation"],
                    "hindsight_document_id": mem_ref.get("hindsight_document_id"),
                    "verified": bool(mem_ref.get("verified", True)),
                    "summary": mem_ref.get("summary"),
                    "metadata": {"synthetic": True, "category": inc["category"]},
                }
            )

    with httpx.Client(timeout=20.0) as client:
        _postgrest_upsert(client, url, service_key, "organizations", org_rows)
        _postgrest_upsert(client, url, service_key, "incidents", incident_rows)
        _postgrest_upsert(client, url, service_key, "incident_analyses", analysis_rows)
        _postgrest_upsert(client, url, service_key, "incident_feedback", feedback_rows)
        _postgrest_upsert(client, url, service_key, "memory_references", memory_ref_rows)

    print(
        f"Seeded Supabase idempotently: {len(org_rows)} orgs, {len(incident_rows)} incidents, "
        f"{len(analysis_rows)} analyses, {len(feedback_rows)} feedback records, {len(memory_ref_rows)} memory refs."
    )


def seed_hindsight(catalog: dict[str, Any]) -> None:
    api_key = os.environ.get("HINDSIGHT_API_KEY", "").strip()
    if not api_key or "your_hindsight" in api_key:
        raise RuntimeError("Valid HINDSIGHT_API_KEY is required for --seed-hindsight.")

    from memory import FeedbackMemoryPayload, MemoryOperationStatus, retain_verified_feedback

    retained = 0
    for inc in catalog["incidents"]:
        fb = inc.get("verified_feedback")
        if not fb or not fb.get("retained_in_memory"):
            continue
        payload = FeedbackMemoryPayload(
            organization_id=inc["organization_id"],
            incident_id=inc["incident_id"],
            service_name=inc["service_name"],
            environment=inc["environment"],
            symptoms=f"{inc['title']} — {inc['description']}",
            outcome=fb["outcome"],
            confirmed_root_cause=fb.get("confirmed_root_cause"),
            successful_fix=fb.get("successful_fix"),
            failed_fixes=fb.get("failed_fixes", []),
            engineer_notes=fb.get("engineer_notes"),
        )
        res = retain_verified_feedback(payload)
        if res.status == MemoryOperationStatus.SUCCESS:
            retained += 1
        else:
            print(f"Warning: Hindsight retain returned {res.status} for {inc['incident_id']}: {res.warnings}")

    print(f"Retained {retained} verified synthetic resolutions into Hindsight Cloud.")


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate and seed synthetic SENTINEL AI incident data.")
    parser.add_argument("--dry-run", action="store_true", help="Validate dataset only (default if no seed flag).")
    parser.add_argument("--seed-supabase", action="store_true", help="Idempotently upsert data into Supabase.")
    parser.add_argument("--seed-hindsight", action="store_true", help="Retain verified fixes into Hindsight Cloud.")
    args = parser.parse_args()

    _load_env_file(REPO_ROOT / "backend" / ".env")
    _load_env_file(REPO_ROOT / ".env")

    summary = validate_datasets()
    print(
        "Synthetic Dataset Validation Passed: "
        f"{summary['organizations']} orgs, {summary['incidents']} incidents, "
        f"{len(summary['categories'])} categories, "
        f"{summary['verified_resolutions']} verified resolutions, "
        f"{summary['failed_fixes']} failed-fix warnings."
    )

    if args.dry_run or (not args.seed_supabase and not args.seed_hindsight):
        return 0

    catalog = load_catalog()
    if args.seed_supabase:
        seed_supabase(catalog)
    if args.seed_hindsight:
        seed_hindsight(catalog)
    return 0


if __name__ == "__main__":
    sys.exit(main())
