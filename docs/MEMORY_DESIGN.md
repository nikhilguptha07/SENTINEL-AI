# Hindsight Memory Design — SENTINEL AI

**Owner:** Member 3 — Nagarjuna Manda (`@mnagarjuna303-ops`, Team Leader & Hindsight Memory Engineer) | Branch: `feature/memory` | Directory: `memory/`

---

## 1. Official Hindsight Resources

- **Documentation:** https://hindsight.vectorize.io/
- **Official GitHub:** https://github.com/vectorize-io/hindsight
- **Hindsight Cloud Console:** https://ui.hindsight.vectorize.io/
- **Hindsight Cloud API Base URL:** `https://api.hindsight.vectorize.io`
- **Python SDK:** `hindsight-client` (`from hindsight_client import Hindsight`)

---

## 2. Core Operations Used

SENTINEL AI uses Hindsight's three core primitives (both sync and async equivalents in `hindsight_client`):

1. **`retain` / `aretain` (Learn & Store)**
   - Called ONLY after meaningful incident events, primarily **verified engineer feedback** (`POST /api/v1/incidents/{id}/feedback`).
   - Persists structured, redacted narratives covering:
     - Incident reference ID & timestamp
     - Affected service & environment
     - Observed symptoms & error log signatures
     - **Confirmed root cause** (clearly marked `[VERIFIED ROOT CAUSE]` vs unverified hypotheses)
     - **Successful remediation steps** (`[SUCCESSFUL FIX]`)
     - **Failed remediation attempts** (`[FAILED FIX - AVOID]`)
     - Engineer verification notes
   - Uses `tags` (e.g., `["service:payment-service", "env:production", "verified:true", "outcome:resolved"]`) and `metadata` (`incident_id`, `organization_id`, `outcome`, `severity`).

2. **`recall` / `arecall` (Retrieve Historical Evidence)**
   - Called during incident analysis (`POST /api/v1/incidents/{id}/analyze`) when `memory_enabled=true`.
   - Queries the organization's isolated memory bank using service name + symptom summary + log excerpt.
   - Returns structured `MemoryRecord` items with `memory_id`, `text`, `tags`, `metadata`, `relevance_score`, and timestamps so the UI and backend cite **traceable memory evidence**.

3. **`reflect` / `areflect` (Synthesize Operational Wisdom)**
   - Called when recalled incidents exist (or `include_reflect=true` and `memory_enabled=true`).
   - Synthesizes cross-incident patterns (e.g., *"Across 2 past payment-service 503 incidents, restarting pods gave temporary relief while fixing leaked DB transactions resolved the outage."*).

---

## 3. Organization Isolation Strategy

To strictly prevent cross-organization memory leakage:
- Every organization maps deterministically to its own Hindsight `bank_id`:
  ```python
  bank_id = f"sentinel-org-{organization_id}"
  ```
- Never query or retain into a shared global bank when operating on tenant incidents.
- The `memory/` layer enforces `organization_id` validation before calling Hindsight.

---

## 4. Security, Privacy & Epistemic Integrity

1. **Secret & PII Redaction:** Before calling `retain`, strip API keys, Bearer tokens, passwords, connection strings with credentials, email addresses, and payment card numbers.
2. **Verified Facts vs Hypotheses:**
   - Unverified Groq diagnoses MUST NOT be retained as confirmed root causes.
   - Only engineer-verified resolutions (or explicitly tagged engineer-confirmed failed attempts) are retained with `verified=True`.
3. **Memory OFF Isolation:** When `memory_enabled=false`, the backend must NOT invoke `retain`, `recall`, or `reflect`. No synthetic or cached memories may be returned.
4. **No Fabricated Evidence:** Never invent memory IDs, excerpts, or scores if Hindsight returns zero results or raises an error.
5. **Graceful Degradation:** If Hindsight Cloud times out, rate-limits, or returns an HTTP error, catch the exception in `memory/`, return an empty memory result plus a descriptive warning (`analysis_status="degraded_no_memory"`), and allow the Groq + Supabase flow to proceed safely.
