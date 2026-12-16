# SENTINEL AI — Deployment & Operations Guide

**Owner:** Member 4 — Suvarna Raju (`@suvarnarajukavadi-pixel`) | Branch: `feature/database`  
**Cost Guardrail:** Use free/sandbox tiers only; **do not provision paid cloud resources without team approval.**

---

## 1. Supabase Database & Auth Setup

### A. Apply Migrations & RLS Policies (Non-Destructive Order)
Confirm your target is an **isolated non-production Supabase project** (never run unreviewed migrations on production). Open **Supabase Dashboard -> SQL Editor** (or `psql -v ON_ERROR_STOP=1` against your target Supabase database) and run these files strictly in order:

1. `database/migrations/0001_initial_schema.sql` — Core tables (`profiles`, `organizations`, `organization_members`, `incidents`, `incident_analyses`, `incident_feedback`, `memory_references`) and base indexes.
2. `database/migrations/0002_auth_triggers_constraints_and_indexes.sql` — `is_demo` flag, `set_updated_at()` triggers, cross-organization parent consistency triggers, `on_auth_user_created` profile/org provisioning trigger, data-quality checks, and query indexes.
3. `database/migrations/0003_feedback_retention_jobs.sql` — `feedback_retention_jobs` table, lease/idempotency indexes, `updated_at` trigger, and parent consistency trigger.
4. `database/policies/0002_rls_hardening.sql` — Enables Row-Level Security on all 7 core tables, pins `search_path` on `SECURITY DEFINER` helpers, revokes `anon` table privileges, enforces column-level `UPDATE` grants and `incidents.organization_id` immutability, enforces owner-only role/transfer RPCs, and drops any legacy `0001_rls_policies.sql` policies *(skip `database/policies/0001_rls_policies.sql`; `0002_rls_hardening.sql` intentionally supersedes it)*.
5. `database/policies/0003_feedback_retention_jobs_rls.sql` — Enables RLS on `feedback_retention_jobs` and configures `authenticated` (`SELECT`) + `service_role` grants.

> **Note:** Because this repository uses standalone SQL files under `database/` rather than a `supabase/` CLI directory, `supabase_migrations.schema_migrations` will not exist unless managed separately by Supabase CLI.
> **Do NOT enable `pgvector` or replace Hindsight Cloud with PostgreSQL vector search.** Structured relational records live in Supabase; AI memory lives in Hindsight Cloud.

### B. Seed Synthetic Demo Data (Repeatable / Idempotent)
Option 1 (SQL Editor): Run `database/seed/0001_demo_org_and_synthetic_incidents.sql`.  
Option 2 (CLI with `backend/.env` populated):
```bash
python scripts/seed_synthetic_data.py --dry-run
python scripts/seed_synthetic_data.py --seed-supabase
```

### C. Configure Supabase Auth
In **Supabase Dashboard -> Authentication -> URL Configuration**:
- **Site URL:** Your Vercel production URL (e.g., `https://<your-app>.vercel.app`) or `http://localhost:5173` for local dev.
- **Redirect URLs:** Add `http://localhost:5173/**` and `https://<your-app>.vercel.app/**`.
- **Email Auth:** Keep Email/Password enabled. Note that `handle_new_user()` automatically creates `public.profiles` and joins `550e8400-e29b-41d4-a716-446655440000` ONLY when `is_demo = true`, while creating an isolated private organization for all other signups.

### D. Verify Connectivity & RLS Enforcement
```bash
python scripts/verify_supabase.py --require-live
```

---

## 2. Hindsight Cloud Integration

1. Sign in to **Hindsight Cloud Console**: https://ui.hindsight.vectorize.io/
2. Generate an API key (`hsk_...`) and set:
   - `HINDSIGHT_BASE_URL=https://api.hindsight.vectorize.io` *(note: live verification scripts also accept `HINDSIGHT_API_URL` as an alias)*
   - `HINDSIGHT_API_KEY=<your_hindsight_api_key>` *(server-side only)*
   - `HINDSIGHT_BANK_ID=sentinel-default-org` *(fallback only; active tenant banks always use `sentinel-org-<organization_id>`)*
3. Optional: Retain the verified synthetic demo resolutions into Hindsight Cloud for the demo org (`sentinel-org-550e8400-e29b-41d4-a716-446655440000`):
   ```bash
   python scripts/seed_synthetic_data.py --seed-hindsight
   ```

---

## 3. Backend Deployment on Render

Create a **Web Service** on Render (Free tier unless approved otherwise) connected to `nikhilguptha07/SENTINEL-AI`:

- **Root Directory:** *(leave blank / repository root `/` so `backend/` can import `memory/`)*
- **Runtime:** Python 3.11+
- **Build Command:**
  ```bash
  pip install -r backend/requirements.txt && pip install -e .
  ```
- **Start Command:**
  ```bash
  uvicorn backend.app.main:app --host 0.0.0.0 --port $PORT
  ```
- **Health Check Path:** `/health`
- **Required Environment Variables (Render Dashboard -> Environment):**
  - `APP_ENV=production`
  - `CORS_ORIGINS=https://<your-vercel-domain>.vercel.app,http://localhost:5173`
  - `GROQ_API_KEY=<server-side secret>`
  - `GROQ_MODEL=openai/gpt-oss-120b`
  - `HINDSIGHT_API_KEY=<server-side secret>`
  - `HINDSIGHT_BASE_URL=https://api.hindsight.vectorize.io`
  - `HINDSIGHT_BANK_ID=sentinel-default-org`
  - `SUPABASE_URL=https://<project-ref>.supabase.co`
  - `SUPABASE_ANON_KEY=<supabase-anon-key>`
  - `SUPABASE_SERVICE_ROLE_KEY=<server-side secret>`
  - `STORAGE_BACKEND_MODE=supabase`

Verify after deploy:
```bash
curl https://<your-render-service>.onrender.com/health
```

---

## 4. Frontend Deployment on Vercel

Import `nikhilguptha07/SENTINEL-AI` in Vercel (Hobby/Free tier unless approved otherwise):

- **Framework Preset:** Vite
- **Root Directory:** `frontend`
- **Install Command:** `npm install`
- **Build Command:** `npm run build`
- **Output Directory:** `dist`
- **Public Environment Variables (Vercel Project Settings):**
  - `VITE_API_BASE_URL=https://<your-render-service>.onrender.com`
  - `VITE_SUPABASE_URL=https://<project-ref>.supabase.co`
  - `VITE_SUPABASE_ANON_KEY=<supabase-anon-key>`

> **Security Rule:** NEVER add `SUPABASE_SERVICE_ROLE_KEY`, `GROQ_API_KEY`, or `HINDSIGHT_API_KEY` to Vercel or any `VITE_*` variable.

---

## 5. Cross-Team Integration Checklist

- **Nikhil (`@nikhilguptha07` — Frontend):** Configure `VITE_SUPABASE_URL` + `VITE_SUPABASE_ANON_KEY` in Vercel and local `frontend/.env`; ensure `CORS_ORIGINS` on Render includes the Vercel origin.
- **Venky (`@kolaVenky123` — Backend):** Use `SUPABASE_SERVICE_ROLE_KEY` strictly server-side on Render alongside `require_org_membership`; verify `GET /health` reports `supabase_configured=true`, `groq_configured=true`, `hindsight_configured=true`.
- **Nagarjuna (`@mnagarjuna303-ops` — Memory & Team Lead):** Confirm `bank_id` format `sentinel-org-<organization_id>` matches `public.organizations.hindsight_bank_id` and `memory_references.bank_id`.

---

## 6. CI/CD & Opt-In Live Testing

- **Standard CI (`.github/workflows/ci.yml`):** Automatically runs `secret-scan`, `backend-tests`, `memory-tests`, `integration-checks`, and `frontend-build` on pushes and PRs to `main` / `develop`.
- **Opt-In Live Checks (`.github/workflows/live-integration.yml`):** Manually triggered via GitHub Actions `workflow_dispatch` with `confirm_authorized_test_credentials=true` against configured `integration-test` environment secrets, or run locally once `.env` is configured:
  ```bash
  python scripts/verify_supabase.py --require-live
  pytest -m live -v
  ```
