# SENTINEL AI — Shared Hindsight Memory Module

**Owner:** Member 3 — Nagarjuna Manda (`@mnagarjuna303-ops`, Team Leader & Hindsight Memory Engineer)  
**Branch:** `feature/memory`

## Purpose

Encapsulates all interactions with **Hindsight Cloud** (`https://api.hindsight.vectorize.io`) via `hindsight-client` (`retain`, `recall`, `reflect`) with:
- Organization-scoped `bank_id` isolation (`sentinel-org-<org_id>`).
- Typed Pydantic contracts (`memory/schemas.py`) shared with `backend/`.
- Strict separation between verified root causes and failed fixes.
- Secret/PII redaction prior to `retain`.
- Graceful fallback when Hindsight is disabled or temporarily unavailable.

## Running Memory Tests

From repository root:
```bash
pip install -e .
pytest memory/tests -m "not live"
```
