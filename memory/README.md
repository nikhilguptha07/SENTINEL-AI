# SENTINEL AI — Shared Hindsight Memory Module

**Owner:** Member 3 — Nagarjuna Manda (`@mnagarjuna303-ops`, Team Leader & Hindsight Memory Engineer)  
**Branch:** `feature/memory`

## Purpose

Encapsulates all interactions with **Hindsight Cloud** (`https://api.hindsight.vectorize.io`) via `hindsight-client` (`retain`, `recall`, `reflect`, plus `aretain`, `arecall`, `areflect` for async FastAPI handlers) with:
- Organization-scoped `bank_id` isolation (`sentinel-org-<org_id>`).
- Typed Pydantic contracts (`memory/schemas.py`) shared with `backend/`.
- Strict separation between verified root causes (`[VERIFIED ROOT CAUSE]`, `[SUCCESSFUL FIX]`), failed attempts (`[FAILED FIX - AVOID]`), and unverified hypotheses (`[UNVERIFIED HYPOTHESIS]`).
- Secret, credential, and PII redaction prior to `retain` and untrusted-text sanitization on `recall` / `reflect`.
- Graceful fallback (`MemoryOperationStatus.UNAVAILABLE` or `SKIPPED_DISABLED`) when Hindsight is disabled or temporarily unreachable.

## Backend Integration Interfaces

Import directly from `memory`:
- **Initialization:** `initialize_memory_client(api_key=..., base_url=...)` / `HindsightMemoryClient`
- **Health Checking:** `check_memory_health(...)` / `acheck_memory_health(...)` -> `MemoryHealthStatus`
- **Incident Retention:** `retain_incident_memory(...)` / `aretain_incident_memory(...)` and `retain_structured_incident(...)` / `aretain_structured_incident(...)`
- **Historical Recall:** `recall_similar_incidents(...)` / `arecall_similar_incidents(...)` -> `RecallResult`
- **Pattern Reflection:** `reflect_incident_patterns(...)` / `areflect_incident_patterns(...)` -> `ReflectResult`
- **Feedback Processing:** `process_engineer_feedback(...)` / `aprocess_engineer_feedback(...)` and `retain_verified_feedback(...)` / `aretain_verified_feedback(...)`
- **Bank Isolation:** `build_org_bank_id(organization_id)` and `build_test_bank_id(suite_name)`

## Running Memory Tests

From repository root:
```bash
pip install -e .
pytest memory/tests -m "not live"
```

Live Hindsight Cloud integration tests (requires `HINDSIGHT_API_KEY` and `RUN_LIVE_HINDSIGHT_TESTS=1`):
```bash
pytest memory/tests -m live
```
