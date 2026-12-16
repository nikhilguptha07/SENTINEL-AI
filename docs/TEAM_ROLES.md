# Team Roles & Ownership — SENTINEL AI

This document defines the confirmed four-member team, Git branches, owned directories, and coordination protocol for **SENTINEL AI** (*HackWithHyderabad 4.0*).

> **Governance Note:** Directory ownership is a collaborative team rule supported by `.github/CODEOWNERS` review requests—not an automatic GitHub write lock. Each member is responsible for verifying `git status` and editing only their assigned files.

---

## Confirmed Team Roster

| Member | Name | GitHub Username | Role | Branch | Owned Directories |
|---|---|---|---|---|---|
| **Member 1** | Nikhil | `@nikhilguptha07` | Repository Owner & Frontend Developer | `feature/frontend` | `frontend/` |
| **Member 2** | Venky | `@kolaVenky123` | Backend & Groq AI Developer | `feature/backend` | `backend/` |
| **Member 3** | Nagarjuna Manda | `@mnagarjuna303-ops` | Team Leader & Hindsight Memory Engineer | `feature/memory` | `memory/` |
| **Member 4** | Suvarna Raju | `@suvarnarajukavadi-pixel` | Database, Integration & DevOps Engineer | `feature/database` | `database/`, `datasets/`, `scripts/`, `.github/`, `tests/integration/` |

### Leadership & Governance Split
- **Team Leader — Nagarjuna Manda (`@mnagarjuna303-ops`):** Responsible for team coordination, technical decisions, progress monitoring, integration planning, and final project demonstration.
- **GitHub Repository Owner — Nikhil (`@nikhilguptha07`):** Remains the GitHub repository owner (`nikhilguptha07/SENTINEL-AI`), managing repository administration, collaborator access, and branch settings alongside Frontend development.

---

## Detailed Responsibilities

### Member 1 — Nikhil (`@nikhilguptha07`) | `feature/frontend`
**Role:** Repository Owner & Frontend Developer  
**Owned Directory:** `frontend/`  
**Repository Ownership:** Remains the GitHub repository owner (`nikhilguptha07/SENTINEL-AI`), maintaining repository access, branch protections, and release merges.

Core deliverables:
- Incident Response Dashboard (React, TypeScript, Vite, Tailwind CSS, shadcn/ui, Lucide React, Recharts).
- Incident submission form (service, environment, severity hint, description, error logs, metadata).
- AI analysis & recommendation panel clearly distinguishing **unverified root-cause hypotheses** from **verified root causes**.
- Incident history view and severity visualization.
- Memory evidence timeline & **Hindsight Memory ON vs OFF comparison** view.
- Engineer feedback interface (confirming root cause, marking resolution success/failure, submitting lessons learned).
- Supabase authentication UI, responsive layout, loading states, and error states.
- Frontend tests (`Vitest`) and Vercel deployment configuration.

### Member 2 — Venky (`@kolaVenky123`) | `feature/backend`
**Role:** Backend & Groq AI Developer  
**Owned Directory:** `backend/`

Core deliverables:
- FastAPI REST application implementing `docs/API_CONTRACT.md`.
- Pydantic v2 request/response validation, ISO 8601 UTC timestamps, and structured error envelopes.
- Groq integration (`openai/gpt-oss-120b`) with structured JSON reasoning, retries, timeouts, and function-calling/parsing fallbacks.
- Agent orchestration calling `memory/` (`recall`, `reflect`, `retain`) when `memory_enabled=true` and skipping Hindsight completely when `memory_enabled=false`.
- Supabase JWT verification and organization-scoped DB persistence calls.
- Graceful degradation if Groq, Hindsight, or Supabase experiences transient failure.
- Backend unit tests (`pytest`) with mocked providers + optional live tests (`@pytest.mark.live`).

### Member 3 — Nagarjuna Manda (`@mnagarjuna303-ops`) | `feature/memory`
**Role:** Team Leader & Hindsight Memory Engineer  
**Owned Directory:** `memory/`  
**Team Leadership:** Leads team coordination, technical decisions, progress monitoring, cross-module integration planning, and the final project demonstration.

Core deliverables:
- Hindsight Cloud connection (`hindsight-client`, `https://api.hindsight.vectorize.io`).
- Organization-isolated memory bank helper (`bank_id` partitioning per organization).
- Typed `retain`, `recall`, `reflect`, and `feedback` operations matching `memory/schemas.py`.
- Storage of incident symptoms, affected services, confirmed root causes, successful fixes, unsuccessful/failed remediation attempts, and verified engineer feedback.
- Traceable memory evidence metadata (incident references, timestamps, verification status).
- Strict secret/PII redaction before retaining memories.
- Graceful fallback and structured warnings when Hindsight Cloud is unreachable.
- Persistence & memory-improvement tests (`memory/tests/`).

### Member 4 — Suvarna Raju (`@suvarnarajukavadi-pixel`) | `feature/database`
**Role:** Database, Integration & DevOps Engineer  
**Owned Directories:** `database/`, `datasets/`, `scripts/`, `.github/`, `tests/integration/`

Core deliverables:
- Supabase project configuration, SQL migrations (`database/migrations/`), and RLS policies (`database/policies/`) preventing cross-organization data leakage.
- Synthetic incident datasets (`datasets/synthetic_incidents/`) including realistic Incident A (HTTP 503 / DB pool exhaustion) and Incident B demo scenarios.
- Seed scripts, environment checks (`scripts/`), and Postman collection/smoke checks.
- End-to-end integration tests (`tests/integration/`) separating offline tests from `@pytest.mark.live` checks.
- GitHub Actions CI/CD workflows, Vercel/Render deployment readiness, and demo/submission preparation.

---

## Cross-Team Coordination Rules

1. **Contract & Technical Decisions:** Coordinate cross-module technical decisions and shared contract updates (`docs/API_CONTRACT.md`, `memory/schemas.py`, `database/migrations/`) with Team Leader `@mnagarjuna303-ops` and get PR approval before merging.
2. **Pull Requests:** Every PR targets `develop` first. Integration planning into `main` is coordinated by `@mnagarjuna303-ops` with Repository Owner `@nikhilguptha07`.
3. **No Direct Pushes:** Never push directly to `main` or `develop`.
4. **Hindsight & Band AI Compliance:** Every member must use **Band AI Desktop** as required by HackWithHyderabad 4.0 and complete their individual submission deliverables (Article, Social Media post, Video) per `docs/HACKATHON_REQUIREMENTS.md`.
