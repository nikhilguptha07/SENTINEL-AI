-- SENTINEL AI — Migration 0002: Auth Triggers, Cross-Org Integrity & Performance Indexes
-- Owner: Member 4 (@suvarnarajukavadi-pixel) | Branch: feature/database
-- Non-destructive, idempotent migration layered cleanly over 0001_initial_schema.sql.
-- NOTE: Keeps all AI vector/semantic memory strictly in Hindsight Cloud (no pgvector).

-- 1. Distinguish seeded sandbox/demo organizations from private tenant organizations.
alter table public.organizations
    add column if not exists is_demo boolean not null default false;

-- 2. Deterministic Hindsight bank identifier helper matching docs/MEMORY_DESIGN.md.
create or replace function public.build_hindsight_bank_id(org_id uuid)
returns text
language sql
immutable
as $$
    select 'sentinel-org-' || org_id::text;
$$;

-- 3. Automatic updated_at timestamp maintenance.
create or replace function public.set_updated_at()
returns trigger
language plpgsql
set search_path = public, pg_temp
as $$
begin
    new.updated_at = now();
    return new;
end;
$$;

drop trigger if exists trg_profiles_set_updated_at on public.profiles;
create trigger trg_profiles_set_updated_at
    before update on public.profiles
    for each row
    execute function public.set_updated_at();

drop trigger if exists trg_organizations_set_updated_at on public.organizations;
create trigger trg_organizations_set_updated_at
    before update on public.organizations
    for each row
    execute function public.set_updated_at();

drop trigger if exists trg_incidents_set_updated_at on public.incidents;
create trigger trg_incidents_set_updated_at
    before update on public.incidents
    for each row
    execute function public.set_updated_at();

-- 4. Cross-organization relational consistency guard on child incident tables.
-- Prevents an analysis, feedback, or memory reference from referencing an incident
-- belonging to a different organization, even when written with service_role.
create or replace function public.enforce_incident_org_consistency()
returns trigger
language plpgsql
set search_path = public, pg_temp
as $$
declare
    parent_org_id uuid;
    linked_incident_id uuid;
    linked_org_id uuid;
begin
    select i.organization_id
      into parent_org_id
      from public.incidents i
     where i.id = new.incident_id;

    if not found or parent_org_id is null then
        raise exception 'Referenced incident % does not exist', new.incident_id
            using errcode = '23503';
    end if;

    if new.organization_id is distinct from parent_org_id then
        raise exception
            'Cross-organization mismatch: row organization_id % does not match incident organization_id %',
            new.organization_id,
            parent_org_id
            using errcode = '42501';
    end if;

    if tg_table_name = 'incident_feedback' and new.analysis_id is not null then
        select a.incident_id, a.organization_id
          into linked_incident_id, linked_org_id
          from public.incident_analyses a
         where a.id = new.analysis_id;

        if not found then
            raise exception 'Referenced analysis_id % does not exist', new.analysis_id
                using errcode = '23503';
        end if;

        if linked_incident_id is distinct from new.incident_id then
            raise exception
                'analysis_id % does not belong to incident_id %',
                new.analysis_id,
                new.incident_id
                using errcode = '42501';
        end if;

        if linked_org_id is distinct from new.organization_id then
            raise exception
                'Cross-organization mismatch: analysis_id % organization_id % does not match feedback organization_id %',
                new.analysis_id,
                linked_org_id,
                new.organization_id
                using errcode = '42501';
        end if;
    end if;

    if tg_table_name = 'memory_references' and new.feedback_id is not null then
        select f.incident_id, f.organization_id
          into linked_incident_id, linked_org_id
          from public.incident_feedback f
         where f.id = new.feedback_id;

        if not found then
            raise exception 'Referenced feedback_id % does not exist', new.feedback_id
                using errcode = '23503';
        end if;

        if linked_incident_id is distinct from new.incident_id then
            raise exception
                'feedback_id % does not belong to incident_id %',
                new.feedback_id,
                new.incident_id
                using errcode = '42501';
        end if;

        if linked_org_id is distinct from new.organization_id then
            raise exception
                'Cross-organization mismatch: feedback_id % organization_id % does not match memory reference organization_id %',
                new.feedback_id,
                linked_org_id,
                new.organization_id
                using errcode = '42501';
        end if;
    end if;

    return new;
end;
$$;

drop trigger if exists trg_incident_analyses_org_guard on public.incident_analyses;
create trigger trg_incident_analyses_org_guard
    before insert or update on public.incident_analyses
    for each row
    execute function public.enforce_incident_org_consistency();

drop trigger if exists trg_incident_feedback_org_guard on public.incident_feedback;
create trigger trg_incident_feedback_org_guard
    before insert or update on public.incident_feedback
    for each row
    execute function public.enforce_incident_org_consistency();

drop trigger if exists trg_memory_references_org_guard on public.memory_references;
create trigger trg_memory_references_org_guard
    before insert or update on public.memory_references
    for each row
    execute function public.enforce_incident_org_consistency();

-- 5. Provision profile and organization membership automatically when a Supabase Auth user signs up.
-- Security rule: never allow arbitrary user_metadata.organization_id to attach a user to a
-- private tenant organization. Auto-join is permitted ONLY for explicitly flagged is_demo=true
-- organizations; otherwise a dedicated isolated organization is created with role='owner'.
create or replace function public.handle_new_user()
returns trigger
language plpgsql
security definer
set search_path = public, auth, pg_temp
as $$
declare
    requested_org_text text;
    requested_org_id uuid;
    demo_org_exists boolean := false;
    new_org_id uuid;
    derived_name text;
    derived_slug text;
begin
    insert into public.profiles (id, email, full_name, avatar_url)
    values (
        new.id,
        new.email,
        coalesce(nullif(trim(new.raw_user_meta_data->>'full_name'), ''), split_part(coalesce(new.email, 'sre'), '@', 1)),
        nullif(trim(new.raw_user_meta_data->>'avatar_url'), '')
    )
    on conflict (id) do update
        set email = coalesce(excluded.email, public.profiles.email),
            full_name = coalesce(nullif(excluded.full_name, ''), public.profiles.full_name),
            updated_at = now();

    requested_org_text := nullif(trim(new.raw_user_meta_data->>'organization_id'), '');
    if requested_org_text is not null
       and requested_org_text ~* '^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$' then
        requested_org_id := requested_org_text::uuid;

        select exists (
            select 1
            from public.organizations o
            where o.id = requested_org_id
              and o.is_demo = true
        ) into demo_org_exists;

        if demo_org_exists then
            insert into public.organization_members (organization_id, user_id, role)
            values (requested_org_id, new.id, 'member')
            on conflict (organization_id, user_id) do nothing;
            return new;
        end if;
    end if;

    -- Create an isolated personal/team organization for standard signups.
    new_org_id := gen_random_uuid();
    derived_name := coalesce(
        nullif(trim(new.raw_user_meta_data->>'organization_name'), ''),
        coalesce(nullif(trim(new.raw_user_meta_data->>'full_name'), ''), 'SENTINEL') || ' Workspace'
    );
    derived_name := left(derived_name, 120);
    if char_length(derived_name) < 2 then
        derived_name := 'SENTINEL Workspace';
    end if;
    derived_slug := 'org-' || replace(left(new_org_id::text, 18), '-', '');

    insert into public.organizations (id, name, slug, hindsight_bank_id, created_by, is_demo)
    values (
        new_org_id,
        derived_name,
        derived_slug,
        public.build_hindsight_bank_id(new_org_id),
        new.id,
        false
    );

    insert into public.organization_members (organization_id, user_id, role)
    values (new_org_id, new.id, 'owner')
    on conflict (organization_id, user_id) do nothing;

    return new;
end;
$$;

drop trigger if exists on_auth_user_created on auth.users;
create trigger on_auth_user_created
    after insert on auth.users
    for each row
    execute function public.handle_new_user();

-- 6. Safe non-destructive data quality constraints (NOT VALID avoids blocking pre-existing rows).
do $$
begin
    if not exists (
        select 1 from pg_constraint where conname = 'chk_incidents_description_nonempty'
    ) then
        alter table public.incidents
            add constraint chk_incidents_description_nonempty
            check (char_length(trim(description)) >= 1) not valid;
    end if;

    if not exists (
        select 1 from pg_constraint where conname = 'chk_incidents_error_logs_nonempty'
    ) then
        alter table public.incidents
            add constraint chk_incidents_error_logs_nonempty
            check (char_length(trim(error_logs)) >= 1) not valid;
    end if;

    if not exists (
        select 1 from pg_constraint where conname = 'chk_analyses_summary_nonempty'
    ) then
        alter table public.incident_analyses
            add constraint chk_analyses_summary_nonempty
            check (char_length(trim(summary)) >= 1) not valid;
    end if;

    if not exists (
        select 1 from pg_constraint where conname = 'chk_memory_refs_bank_id_nonempty'
    ) then
        alter table public.memory_references
            add constraint chk_memory_refs_bank_id_nonempty
            check (char_length(trim(bank_id)) >= 1) not valid;
    end if;
end
$$;

-- 7. Additional multi-tenant query & audit indexes.
create index if not exists idx_org_members_org_user
    on public.organization_members (organization_id, user_id);

create index if not exists idx_incidents_org_status_created
    on public.incidents (organization_id, status, created_at desc);

create index if not exists idx_incidents_org_severity
    on public.incidents (organization_id, classified_severity, reported_severity);

create index if not exists idx_analyses_org_created
    on public.incident_analyses (organization_id, created_at desc);

create index if not exists idx_feedback_org_created
    on public.incident_feedback (organization_id, created_at desc);

create index if not exists idx_feedback_analysis
    on public.incident_feedback (analysis_id)
    where analysis_id is not null;

create index if not exists idx_memory_refs_org_op_verified
    on public.memory_references (organization_id, operation, verified);

create index if not exists idx_memory_refs_hindsight_doc
    on public.memory_references (hindsight_document_id)
    where hindsight_document_id is not null;
