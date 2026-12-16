# SENTINEL AI — Database Schema, RLS & Seeds

**Owner:** Member 4 — Suvarna Raju (`@suvarnarajukavadi-pixel`)  
**Branch:** `feature/database`

## Purpose

Contains proposed PostgreSQL schema migrations, Row-Level Security (RLS) policies, and seed scripts for **Supabase**:
- `migrations/0001_initial_schema.sql`: Core relational schema (`profiles`, `organizations`, `organization_members`, `incidents`, `incident_analyses`, `incident_feedback`, `memory_references`).
- `policies/0001_rls_policies.sql`: Multi-tenant RLS policies preventing cross-organization access.
- `seed/`: Non-sensitive synthetic seed files for local/demo testing.

> **Safety Rule:** Never run destructive migrations against an existing Supabase database without team approval. Keep persistent AI memory in **Hindsight Cloud** (do not replace Hindsight with Supabase vector search).
