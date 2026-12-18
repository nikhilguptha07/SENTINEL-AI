# SENTINEL AI — Database Schema, RLS & Seeds

**Owner:** Member 4 — Suvarna Raju (`@suvarnarajukavadi-pixel`)  
**Branch:** `feature/database`

## Contents

- `migrations/0001_initial_schema.sql`: Core relational schema (`profiles`, `organizations`, `organization_members`, `incidents`, `incident_analyses`, `incident_feedback`, `memory_references`).
- `migrations/0002_auth_triggers_constraints_and_indexes.sql`: Non-destructive auth provisioning trigger (`on_auth_user_created`), automatic `updated_at` triggers, cross-organization parent consistency guards, `is_demo` isolation flag, and multi-tenant indexes.
- `policies/0001_rls_policies.sql`: Baseline Row-Level Security policies enabling tenant isolation.
- `policies/0002_rls_hardening.sql`: `SECURITY DEFINER` `search_path` pinning, `anon` privilege revocation, `authenticated`-scoped policies, and admin/owner guardrails.
- `seed/0001_demo_org_and_synthetic_incidents.sql`: Idempotent SQL seed data for the Demo Org and Secondary Isolation Canary Org.
- `DEPLOYMENT.md`: Step-by-step deployment guide for Supabase, Hindsight Cloud, Render, and Vercel.

## Quick Verification Commands

```bash
python scripts/verify_supabase.py
python scripts/seed_synthetic_data.py --dry-run
python scripts/secret_scan.py
pytest tests/integration -m "not live"
```

> **Safety Rule:** Never run destructive migrations against an existing Supabase database without team approval. Keep persistent AI memory in **Hindsight Cloud** (do not replace Hindsight with Supabase vector search).
