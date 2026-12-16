-- SENTINEL AI — Proposed Initial PostgreSQL Schema (Supabase)
-- Owner: Member 4 (@suvarnarajukavadi-pixel) | Branch: feature/database
-- NOTE: Review carefully before applying to your Supabase project.

create extension if not exists "pgcrypto";

create table if not exists public.profiles (
    id uuid primary key references auth.users (id) on delete cascade,
    email text unique,
    full_name text,
    avatar_url text,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

create table if not exists public.organizations (
    id uuid primary key default gen_random_uuid(),
    name text not null check (char_length(name) between 2 and 120),
    slug text not null unique check (char_length(slug) between 2 and 80),
    hindsight_bank_id text not null unique,
    created_by uuid references public.profiles (id) on delete set null,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

create table if not exists public.organization_members (
    id uuid primary key default gen_random_uuid(),
    organization_id uuid not null references public.organizations (id) on delete cascade,
    user_id uuid not null references public.profiles (id) on delete cascade,
    role text not null default 'member' check (role in ('owner', 'admin', 'member')),
    created_at timestamptz not null default now(),
    unique (organization_id, user_id)
);

create table if not exists public.incidents (
    id uuid primary key default gen_random_uuid(),
    organization_id uuid not null references public.organizations (id) on delete cascade,
    created_by uuid references public.profiles (id) on delete set null,
    title text not null check (char_length(title) between 3 and 200),
    service_name text not null check (char_length(service_name) between 1 and 100),
    environment text not null default 'production' check (environment in ('production', 'staging', 'development')),
    description text not null,
    error_logs text not null,
    reported_severity text check (reported_severity in ('critical', 'high', 'medium', 'low')),
    classified_severity text check (classified_severity in ('critical', 'high', 'medium', 'low')),
    status text not null default 'open' check (status in ('open', 'investigating', 'resolved')),
    metadata jsonb not null default '{}'::jsonb,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

create table if not exists public.incident_analyses (
    id uuid primary key default gen_random_uuid(),
    incident_id uuid not null references public.incidents (id) on delete cascade,
    organization_id uuid not null references public.organizations (id) on delete cascade,
    severity text not null check (severity in ('critical', 'high', 'medium', 'low')),
    summary text not null,
    root_cause_hypotheses jsonb not null default '[]'::jsonb,
    recommended_actions jsonb not null default '[]'::jsonb,
    recalled_memories jsonb not null default '[]'::jsonb,
    evidence_references jsonb not null default '[]'::jsonb,
    memory_enabled boolean not null default true,
    analysis_status text not null default 'completed' check (analysis_status in ('completed', 'degraded_no_memory', 'failed')),
    warnings jsonb not null default '[]'::jsonb,
    model_used text,
    created_at timestamptz not null default now()
);

create table if not exists public.incident_feedback (
    id uuid primary key default gen_random_uuid(),
    incident_id uuid not null references public.incidents (id) on delete cascade,
    analysis_id uuid references public.incident_analyses (id) on delete set null,
    organization_id uuid not null references public.organizations (id) on delete cascade,
    submitted_by uuid references public.profiles (id) on delete set null,
    outcome text not null check (outcome in ('resolved', 'partially_resolved', 'unresolved')),
    confirmed_root_cause text,
    successful_fix text,
    failed_fixes jsonb not null default '[]'::jsonb,
    recommendation_helpful boolean,
    engineer_notes text,
    retained_in_memory boolean not null default false,
    created_at timestamptz not null default now()
);

create table if not exists public.memory_references (
    id uuid primary key default gen_random_uuid(),
    organization_id uuid not null references public.organizations (id) on delete cascade,
    incident_id uuid not null references public.incidents (id) on delete cascade,
    feedback_id uuid references public.incident_feedback (id) on delete set null,
    bank_id text not null,
    operation text not null check (operation in ('retain', 'recall', 'reflect')),
    hindsight_document_id text,
    verified boolean not null default false,
    summary text,
    metadata jsonb not null default '{}'::jsonb,
    created_at timestamptz not null default now()
);

create index if not exists idx_org_members_user on public.organization_members (user_id);
create index if not exists idx_incidents_org_created on public.incidents (organization_id, created_at desc);
create index if not exists idx_incidents_service on public.incidents (organization_id, service_name);
create index if not exists idx_analyses_incident on public.incident_analyses (incident_id, created_at desc);
create index if not exists idx_feedback_incident on public.incident_feedback (incident_id, created_at desc);
create index if not exists idx_memory_refs_incident on public.memory_references (incident_id, created_at desc);
