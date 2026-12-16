# Hackathon Demo Plan — SENTINEL AI

**Demo Coordinator:** Nagarjuna Manda (`@mnagarjuna303-ops`, Team Leader)  
**Goal:** Show judges within 60 seconds why stateless AI incident tools repeat mistakes, and how **SENTINEL AI + Hindsight** visibly improves across sessions from verified engineer feedback.

---

## Core Narrative: Incident A -> Verified Feedback -> Incident B

Synthetic payload fixtures live in `datasets/synthetic_incidents/payment_service_demo.json`.

### Step 1 — Incident A (First Occurrence)
- **Service:** `payment-service` (`production`)
- **Symptoms:** Checkout endpoints return `HTTP 503 Service Unavailable`. Logs report `HikariPool-1 - Connection is not available, request timed out after 30000ms`.
- **Agent Behavior (Empty Memory):**
  - Hindsight `recall` returns 0 prior incidents.
  - Groq (`openai/gpt-oss-120b`) generates general hypotheses (database overload, network latency, connection pool exhaustion, upstream lock contention) without organization-specific history.
- **Engineer Verification & Feedback:**
  - Engineer tests remediation: pod restart temporarily helps for 4 minutes then fails again (**failed fix**).
  - Engineer finds unclosed checkout retry transaction exhausting the PostgreSQL connection pool, patches the transaction leak, and tunes pool size (**confirmed root cause + successful fix**).
  - Engineer submits verified feedback (`POST /api/v1/incidents/{id}/feedback`).
  - Supabase saves the feedback; **Hindsight `retain`** persists symptoms, confirmed root cause, successful fix, and failed fix warning into `sentinel-org-<org_id>`.

### Step 2 — Incident B (Later Session / New Occurrence)
- **Service:** `payment-service` (`production`, new deployment/session)
- **Symptoms:** Similar checkout latency spike and `HTTP 503` errors with `Connection is not available` timeout logs.
- **Side-by-Side Comparison (`POST /api/v1/demo/compare`):**
  1. **Hindsight Memory OFF (`memory_enabled=false`):**
     - Hindsight is NOT called (`recalled_memories: []`).
     - Agent returns generic checklist hypotheses and even suggests restarting pods as a top generic triage step.
  2. **Hindsight Memory ON (`memory_enabled=true`):**
     - Hindsight **`recall`** retrieves Incident A (`mem_...`) with exact timestamp and similarity context.
     - Hindsight **`reflect`** summarizes the historical pattern: *"Pod restarts failed in Incident A; inspect leaked checkout transactions and pool exhaustion first."*
     - Groq produces targeted, evidence-backed hypotheses and remediation steps while still clearly marking the new hypothesis as **unverified** until confirmed by the engineer.

---

## Live Judge Presentation Flow (3–4 Minutes)

1. **Hook (30s):** Explain why SRE teams waste hours re-diagnosing repeat outages.
2. **Submit / Select Incident B (30s):** Show real-looking error logs for `payment-service`.
3. **Run Memory OFF vs Memory ON Comparison (60s):** Show the dashboard split view—generic advice when OFF vs traceable Incident A memory evidence, failed-fix warning, and targeted diagnosis when ON.
4. **Show Persistence Across Restart & Feedback Loop (60s):** Inspect Memory Evidence Timeline and Hindsight Cloud bank (`https://ui.hindsight.vectorize.io/`), then show how new verified feedback feeds back into `retain`.
5. **Architecture & Real-World Impact (30s):** Highlight org isolation (`bank_id` + Supabase RLS), hypothesis vs fact guardrails, and non-destructive command safety.

---

## Measurement Integrity Rule

- Only report **observable differences** measured during the live demo run (e.g., `recalled_memory_count`, `evidence_reference_count`, presence of historical failed-fix warning, specific citation of Incident A).
- Never fabricate MTTR percentages or unmeasured benchmark numbers.
