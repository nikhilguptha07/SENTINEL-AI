# System Architecture — SENTINEL AI

**SENTINEL AI** (*Memory-Powered Intelligent Incident Response Agent*) combines fast structured reasoning (**Groq**), persistent biomimetic memory (**Hindsight Cloud**), and multi-tenant transactional persistence & auth (**Supabase**) behind a clean modular monorepo.

---

## High-Level Component Diagram

```mermaid
flowchart LR
    User["DevOps / SRE Engineer"] --> FE["Frontend (React + Vite + Tailwind + shadcn/ui)"]
    FE -->|"Supabase Auth JWT"| SupaAuth["Supabase Auth"]
    FE -->|"HTTPS + Bearer JWT"| API["Backend (FastAPI + Pydantic)"]
    API -->|"Verify JWT & Persist Records"| SupaDB["Supabase PostgreSQL + RLS"]
    API -->|"Reasoning (openai/gpt-oss-120b)"| Groq["Groq API"]
    API -->|"Shared Python Package (memory/)"| Mem["Hindsight Memory Layer"]
    Mem -->|"Retain / Recall / Reflect (when memory_enabled=true)"| Hindsight["Hindsight Cloud (api.hindsight.vectorize.io)"]
```

---

## Core 12-Step Application Workflow

1. **Incident Submission:** An engineer logs in via Supabase Auth and submits an incident (`service_name`, `environment`, `title`, `description`, `error_logs`, `metadata`) through the React dashboard (`POST /api/v1/incidents`).
2. **Validation & Persistence:** FastAPI validates the request with Pydantic and stores the incident under the engineer's `organization_id` in Supabase PostgreSQL.
3. **Context Extraction:** When analysis is requested (`POST /api/v1/incidents/{incident_id}/analyze`), the backend agent extracts symptoms, affected service, and log signatures.
4. **Memory Recall (if `memory_enabled=true`):** Using the organization-scoped Hindsight `bank_id`, `memory.recall` retrieves relevant past incidents, verified fixes, and failed remediation attempts.
5. **Memory Reflection (if `memory_enabled=true`):** When historical context exists, `memory.reflect` synthesizes patterns, recurring root causes, and historical fix effectiveness.
6. **LLM Synthesis (Groq):** FastAPI sends the sanitized incident context plus recalled/reflected memory evidence (or none when `memory_enabled=false`) to Groq (`openai/gpt-oss-120b`) to generate structured severity, summary, root-cause hypotheses, and recommended remediation steps.
7. **Transparent Diagnosis Display:** The dashboard renders:
   - Severity classification & summary
   - **Root-cause hypotheses** (explicitly labeled as *unverified hypotheses*, never confirmed root causes)
   - Recommended non-destructive diagnostic/remediation steps
   - Traceable **recalled memories** and **evidence references**
   - Clear warnings if any provider degraded
8. **Engineer Evaluation:** The engineer reviews recommendations, tests safe remediation actions in their environment, and observes outcomes. (SENTINEL AI never auto-executes destructive commands on real infrastructure.)
9. **Feedback & Verification:** The engineer submits verified feedback (`POST /api/v1/incidents/{incident_id}/feedback`) indicating which hypothesis was confirmed, which actions worked or failed, and resolution notes.
10. **Structured Storage (Supabase):** Supabase records `incident_feedback` and updates incident resolution status (`resolved`, `confirmed_root_cause`, etc.).
11. **Persistent Learning (Hindsight Retain):** `memory.retain` stores the verified incident summary, confirmed root cause, successful fix, and failed fix warnings into the organization's Hindsight bank—with secrets/PII stripped.
12. **Future Improvement:** Subsequent incidents on the same or related services recall this verified knowledge immediately, turning past painful outages into fast, evidence-backed guidance.

---

## Architectural Guardrails

1. **No Unnecessary Microservices:** `backend/` imports `memory/` directly as an installable local Python package (`sentinel-ai-shared` in `pyproject.toml`).
2. **Clear Division of Storage:**
   - **Supabase PostgreSQL** = transactional records, organizations, memberships, incidents, analyses, feedback, and memory audit references.
   - **Hindsight Cloud** = persistent AI memory (`retain`, `recall`, `reflect`). Never replace Hindsight with Supabase pgvector.
3. **Strict Memory ON/OFF Isolation:** When `memory_enabled=false` (including during `POST /api/v1/demo/compare`), the backend MUST bypass Hindsight entirely—no `recall`, `reflect`, or `retain` calls—so the comparison reflects genuine stateless vs memory-augmented reasoning.
4. **Multi-Tenant Isolation:**
   - Supabase enforces org isolation via Row-Level Security (`organization_members`).
   - Hindsight isolates memories per organization using distinct `bank_id` namespaces (`sentinel-org-<org_id>`).
5. **Fact vs Hypothesis Integrity:** AI outputs are always tagged as hypotheses (`verified: false`) until an engineer confirms them via feedback.
