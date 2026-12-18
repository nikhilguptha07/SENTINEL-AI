-- SENTINEL AI - Database-backed feedback retention jobs for idempotent Hindsight sync

create table if not exists public.feedback_retention_jobs (
    id uuid primary key default gen_random_uuid(),
    organization_id uuid not null references public.organizations(id) on delete cascade,
    incident_id uuid not null references public.incidents(id) on delete cascade,
    feedback_id uuid not null references public.incident_feedback(id) on delete cascade,
    idempotency_key text not null check (char_length(btrim(idempotency_key)) > 0),
    hindsight_document_id text not null check (char_length(btrim(hindsight_document_id)) > 0),
    status text not null default 'pending' check (status in ('pending', 'claimed', 'retry_pending', 'completed')),
    claim_token text,
    claimed_by_worker text,
    lease_expires_at timestamptz,
    attempt_count integer not null default 0 check (attempt_count >= 0),
    last_error text,
    memory_reference_id text,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now(),
    constraint uq_feedback_retention_jobs_org_idempotency unique (organization_id, idempotency_key),
    constraint uq_feedback_retention_jobs_feedback unique (feedback_id)
);

create index if not exists idx_feedback_retention_jobs_org_feedback
    on public.feedback_retention_jobs(organization_id, feedback_id);

create index if not exists idx_feedback_retention_jobs_org_status_lease
    on public.feedback_retention_jobs(organization_id, status, lease_expires_at);

create index if not exists idx_feedback_retention_jobs_org_incident
    on public.feedback_retention_jobs(organization_id, incident_id);

create index if not exists idx_feedback_retention_jobs_hindsight_doc
    on public.feedback_retention_jobs(hindsight_document_id);

drop trigger if exists trg_feedback_retention_jobs_set_updated_at on public.feedback_retention_jobs;
create trigger trg_feedback_retention_jobs_set_updated_at
before update on public.feedback_retention_jobs
for each row execute function public.set_updated_at();

create or replace function public.enforce_retention_job_org_consistency()
returns trigger
language plpgsql
set search_path = public, pg_temp
as $$
declare
    incident_org_id uuid;
    feedback_incident_id uuid;
    feedback_org_id uuid;
begin
    select i.organization_id into incident_org_id
    from public.incidents i
    where i.id = new.incident_id;

    if incident_org_id is null or incident_org_id <> new.organization_id then
        raise exception 'Organization mismatch between retention job and incident %', new.incident_id;
    end if;

    select f.incident_id, f.organization_id
    into feedback_incident_id, feedback_org_id
    from public.incident_feedback f
    where f.id = new.feedback_id;

    if feedback_incident_id is null
       or feedback_incident_id <> new.incident_id
       or feedback_org_id <> new.organization_id then
        raise exception 'Organization or incident mismatch between retention job and feedback %', new.feedback_id;
    end if;

    return new;
end;
$$;

drop trigger if exists trg_feedback_retention_jobs_org_guard on public.feedback_retention_jobs;
create trigger trg_feedback_retention_jobs_org_guard
before insert or update on public.feedback_retention_jobs
for each row execute function public.enforce_retention_job_org_consistency();
