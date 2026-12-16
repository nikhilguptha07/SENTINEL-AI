-- SENTINEL AI — RLS Policy Hardening (0002)
-- Owner: Member 4 (@suvarnarajukavadi-pixel) | Branch: feature/database
-- Layered cleanly over 0001_rls_policies.sql (safe to re-run idempotently):
--   1. Pins search_path on SECURITY DEFINER helpers and restricts EXECUTE grants.
--   2. Revokes all direct privileges from `anon` across all tables and functions.
--   3. Enforces PostgreSQL column-level UPDATE grants on `organizations`,
--      `profiles`, and `incidents` (including `incidents.organization_id` immutability).
--   4. Revokes direct authenticated UPDATE on `organization_members` so role/owner
--      changes occur exclusively through owner-only SECURITY DEFINER RPCs.
--   5. Serializes ownership transfers atomically with SELECT ... FOR UPDATE and
--      single-owner invariants.
--   6. Enforces strict cross-organization tenant isolation and parent-incident consistency.

-- Enable RLS on every core application table.
-- Required because the legacy 0001 policy file is intentionally skipped.

ALTER TABLE public.profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.organizations ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.organization_members ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.incidents ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.incident_analyses ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.incident_feedback ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.memory_references ENABLE ROW LEVEL SECURITY;

-- ============================================================================
-- 1. Hardened SECURITY DEFINER Membership Helpers & Explicit EXECUTE Grants
-- ============================================================================
create or replace function public.is_org_member(target_org_id uuid)
returns boolean
language sql
stable
security definer
set search_path = public, pg_temp
as $$
    select auth.uid() is not null
       and exists (
           select 1
           from public.organization_members om
           where om.organization_id = target_org_id
             and om.user_id = auth.uid()
       );
$$;

create or replace function public.is_org_admin(target_org_id uuid)
returns boolean
language sql
stable
security definer
set search_path = public, pg_temp
as $$
    select auth.uid() is not null
       and exists (
           select 1
           from public.organization_members om
           where om.organization_id = target_org_id
             and om.user_id = auth.uid()
             and om.role in ('owner', 'admin')
       );
$$;

create or replace function public.is_org_owner(target_org_id uuid)
returns boolean
language sql
stable
security definer
set search_path = public, pg_temp
as $$
    select auth.uid() is not null
       and exists (
           select 1
           from public.organization_members om
           where om.organization_id = target_org_id
             and om.user_id = auth.uid()
             and om.role = 'owner'
       );
$$;

-- Restrict EXECUTE on authorization helpers (never expose to PUBLIC or anon).
-- Authenticated users retain EXECUTE so RLS policy evaluation succeeds;
-- service_role retains EXECUTE for trusted backend operations.
revoke all on function public.is_org_member(uuid) from public, anon;
grant execute on function public.is_org_member(uuid) to authenticated, service_role;

revoke all on function public.is_org_admin(uuid) from public, anon;
grant execute on function public.is_org_admin(uuid) to authenticated, service_role;

revoke all on function public.is_org_owner(uuid) from public, anon;
grant execute on function public.is_org_owner(uuid) to authenticated, service_role;

-- Scoped SECURITY DEFINER cross-organization parent consistency helpers.
-- Each helper validates tenant membership via is_org_member(target_org_id) first
-- so callers cannot probe records outside their organization, and avoids RLS
-- recursion or missing-SELECT pitfalls in child-table INSERT WITH CHECK clauses.
create or replace function public.incident_belongs_to_org(
    target_incident_id uuid,
    target_org_id uuid
)
returns boolean
language sql
stable
security definer
set search_path = public, pg_temp
as $$
    select target_incident_id is not null
       and target_org_id is not null
       and public.is_org_member(target_org_id)
       and exists (
           select 1
           from public.incidents i
           where i.id = target_incident_id
             and i.organization_id = target_org_id
       );
$$;

create or replace function public.analysis_belongs_to_incident_and_org(
    target_analysis_id uuid,
    target_incident_id uuid,
    target_org_id uuid
)
returns boolean
language sql
stable
security definer
set search_path = public, pg_temp
as $$
    select target_analysis_id is not null
       and target_incident_id is not null
       and target_org_id is not null
       and public.is_org_member(target_org_id)
       and exists (
           select 1
           from public.incident_analyses a
           where a.id = target_analysis_id
             and a.incident_id = target_incident_id
             and a.organization_id = target_org_id
       );
$$;

create or replace function public.feedback_belongs_to_incident_and_org(
    target_feedback_id uuid,
    target_incident_id uuid,
    target_org_id uuid
)
returns boolean
language sql
stable
security definer
set search_path = public, pg_temp
as $$
    select target_feedback_id is not null
       and target_incident_id is not null
       and target_org_id is not null
       and public.is_org_member(target_org_id)
       and exists (
           select 1
           from public.incident_feedback f
           where f.id = target_feedback_id
             and f.incident_id = target_incident_id
             and f.organization_id = target_org_id
       );
$$;

revoke all on function public.incident_belongs_to_org(uuid, uuid) from public, anon;
grant execute on function public.incident_belongs_to_org(uuid, uuid) to authenticated, service_role;

revoke all on function public.analysis_belongs_to_incident_and_org(uuid, uuid, uuid) from public, anon;
grant execute on function public.analysis_belongs_to_incident_and_org(uuid, uuid, uuid) to authenticated, service_role;

revoke all on function public.feedback_belongs_to_incident_and_org(uuid, uuid, uuid) from public, anon;
grant execute on function public.feedback_belongs_to_incident_and_org(uuid, uuid, uuid) to authenticated, service_role;

-- Preflight check before creating single-owner unique index:
-- Never silently modify existing ownership records. Report zero-owner orgs for
-- manual investigation and abort with an explicit error if duplicate owners exist.
do $$
declare
    duplicate_owner_orgs text;
    zero_owner_orgs text;
begin
    select string_agg(o.id::text || ' (owners=' || cnt.owner_count::text || ')', ', ' order by o.id)
      into duplicate_owner_orgs
      from public.organizations o
      join (
          select organization_id, count(*) as owner_count
          from public.organization_members
          where role = 'owner'
          group by organization_id
          having count(*) > 1
      ) cnt on cnt.organization_id = o.id;

    select string_agg(o.id::text, ', ' order by o.id)
      into zero_owner_orgs
      from public.organizations o
      where not exists (
          select 1
          from public.organization_members om
          where om.organization_id = o.id
            and om.role = 'owner'
      );

    if zero_owner_orgs is not null then
        raise warning
            'Preflight check: organizations with zero owners require manual investigation: %',
            zero_owner_orgs;
    end if;

    if duplicate_owner_orgs is not null then
        raise exception
            'Preflight check failed: organizations with multiple owners must be resolved manually before creating idx_org_members_single_owner: %',
            duplicate_owner_orgs
            using errcode = '23505';
    end if;
end;
$$;

-- Enforce at most one owner per organization at the storage index level.
create unique index if not exists idx_org_members_single_owner
    on public.organization_members (organization_id)
    where (role = 'owner');

-- ============================================================================
-- 2. Defense-in-Depth Triggers for Immutable Columns
-- ============================================================================
-- Uses PostgreSQL `current_user` (connection/role identity, never client request
-- metadata) so trusted DB/admin roles ('postgres', 'supabase_admin', 'service_role')
-- can perform maintenance while client roles remain strictly blocked.
create or replace function public.protect_organization_immutable_fields()
returns trigger
language plpgsql
set search_path = public, pg_temp
as $$
begin
    if current_user not in ('postgres', 'supabase_admin', 'service_role') then
        if new.id is distinct from old.id
           or new.hindsight_bank_id is distinct from old.hindsight_bank_id
           or new.created_by is distinct from old.created_by
           or new.is_demo is distinct from old.is_demo
           or new.created_at is distinct from old.created_at then
            raise exception 'Protected organization fields (id, hindsight_bank_id, created_by, is_demo, created_at) cannot be modified by client roles'
                using errcode = '42501';
        end if;
    end if;
    return new;
end;
$$;

drop trigger if exists trg_organizations_protect_immutable on public.organizations;
create trigger trg_organizations_protect_immutable
    before update on public.organizations
    for each row
    execute function public.protect_organization_immutable_fields();

create or replace function public.protect_org_member_immutable_columns()
returns trigger
language plpgsql
set search_path = public, pg_temp
as $$
begin
    if current_user not in ('postgres', 'supabase_admin', 'service_role') then
        if new.id is distinct from old.id
           or new.organization_id is distinct from old.organization_id
           or new.user_id is distinct from old.user_id
           or new.created_at is distinct from old.created_at then
            raise exception 'Immutable organization_members columns (id, organization_id, user_id, created_at) cannot be changed'
                using errcode = '42501';
        end if;
    end if;
    return new;
end;
$$;

drop trigger if exists trg_org_members_protect_keys on public.organization_members;
create trigger trg_org_members_protect_keys
    before update on public.organization_members
    for each row
    execute function public.protect_org_member_immutable_columns();

create or replace function public.protect_incident_immutable_fields()
returns trigger
language plpgsql
set search_path = public, pg_temp
as $$
begin
    if current_user not in ('postgres', 'supabase_admin', 'service_role') then
        if new.id is distinct from old.id
           or new.organization_id is distinct from old.organization_id
           or new.created_by is distinct from old.created_by
           or new.created_at is distinct from old.created_at then
            raise exception 'Immutable incident fields (id, organization_id, created_by, created_at) cannot be changed by client roles'
                using errcode = '42501';
        end if;
    end if;
    return new;
end;
$$;

drop trigger if exists trg_incidents_protect_immutable on public.incidents;
create trigger trg_incidents_protect_immutable
    before update on public.incidents
    for each row
    execute function public.protect_incident_immutable_fields();

-- ============================================================================
-- 3. Separately Authorized Owner-Only Workflows
-- ============================================================================
-- Owner-only workflow to promote/demote a non-owner member between 'member' and 'admin'.
create or replace function public.set_org_member_role(
    target_org_id uuid,
    target_user_id uuid,
    new_role text
)
returns public.organization_members
language plpgsql
security definer
set search_path = public, pg_temp
as $$
declare
    locked_org_id uuid;
    updated_row public.organization_members;
    current_target_role text;
    affected_rows integer := 0;
begin
    if auth.uid() is null or target_org_id is null or not public.is_org_owner(target_org_id) then
        raise exception 'Only an organization owner may manage admin roles'
            using errcode = '42501';
    end if;

    if target_user_id is null then
        raise exception 'target_user_id must not be null'
            using errcode = '22023';
    end if;

    if new_role is null or new_role not in ('admin', 'member') then
        raise exception 'Invalid target role %. Use transfer_org_ownership for owner transfers.', coalesce(new_role, '<null>')
            using errcode = '22023';
    end if;

    -- Serialize role mutations against concurrent ownership transfers on the same org.
    select o.id
      into locked_org_id
      from public.organizations o
     where o.id = target_org_id
       for update;

    if locked_org_id is null then
        raise exception 'Organization % does not exist', target_org_id
            using errcode = 'P0002';
    end if;

    -- Re-verify ownership under the row lock to prevent concurrent transfer races.
    if not public.is_org_owner(target_org_id) then
        raise exception 'Only an organization owner may manage admin roles'
            using errcode = '42501';
    end if;

    select om.role
      into current_target_role
      from public.organization_members om
     where om.organization_id = target_org_id
       and om.user_id = target_user_id
       for update;

    if current_target_role is null then
        raise exception 'Target user is not a member of organization %', target_org_id
            using errcode = 'P0002';
    end if;

    if current_target_role = 'owner' then
        raise exception 'Owner membership cannot be modified via set_org_member_role'
            using errcode = '42501';
    end if;

    update public.organization_members om
       set role = new_role
     where om.organization_id = target_org_id
       and om.user_id = target_user_id
       and om.role <> 'owner'
    returning om.* into updated_row;

    get diagnostics affected_rows = row_count;
    if affected_rows <> 1 then
        raise exception 'Expected exactly 1 membership row to be updated, got %', affected_rows
            using errcode = 'P0002';
    end if;

    return updated_row;
end;
$$;

-- Owner-only workflow to transfer organization ownership atomically to an existing member.
create or replace function public.transfer_org_ownership(
    target_org_id uuid,
    new_owner_user_id uuid
)
returns void
language plpgsql
security definer
set search_path = public, pg_temp
as $$
declare
    caller_id uuid := auth.uid();
    locked_org_id uuid;
    target_current_role text;
    demoted_count integer := 0;
    promoted_count integer := 0;
    owner_count integer := 0;
begin
    if caller_id is null or target_org_id is null or not public.is_org_owner(target_org_id) then
        raise exception 'Only the current organization owner may transfer ownership'
            using errcode = '42501';
    end if;

    if new_owner_user_id is null or new_owner_user_id = caller_id then
        raise exception 'new_owner_user_id must reference another member in the organization'
            using errcode = '22023';
    end if;

    -- Lock the organization row first to serialize all concurrent ownership transfers.
    select o.id
      into locked_org_id
      from public.organizations o
     where o.id = target_org_id
       for update;

    if locked_org_id is null then
        raise exception 'Organization % does not exist', target_org_id
            using errcode = 'P0002';
    end if;

    -- Re-verify ownership under the row lock in case a concurrent transfer committed first.
    if not public.is_org_owner(target_org_id) then
        raise exception 'Only the current organization owner may transfer ownership'
            using errcode = '42501';
    end if;

    select om.role
      into target_current_role
      from public.organization_members om
     where om.organization_id = target_org_id
       and om.user_id = new_owner_user_id
       for update;

    if target_current_role is null then
        raise exception 'Target user % must already belong to organization %', new_owner_user_id, target_org_id
            using errcode = 'P0002';
    end if;

    update public.organization_members
       set role = 'admin'
     where organization_id = target_org_id
       and user_id = caller_id
       and role = 'owner';

    get diagnostics demoted_count = row_count;
    if demoted_count <> 1 then
        raise exception 'Ownership transfer aborted: expected exactly 1 existing owner to be demoted, got %', demoted_count
            using errcode = '23505';
    end if;

    update public.organization_members
       set role = 'owner'
     where organization_id = target_org_id
       and user_id = new_owner_user_id
       and role <> 'owner';

    get diagnostics promoted_count = row_count;
    if promoted_count <> 1 then
        raise exception 'Ownership transfer aborted: expected exactly 1 target member to become owner, got %', promoted_count
            using errcode = 'P0002';
    end if;

    select count(*)
      into owner_count
      from public.organization_members om
     where om.organization_id = target_org_id
       and om.role = 'owner';

    if owner_count <> 1 then
        raise exception 'Ownership transfer invariant violated: expected 1 owner for organization %, found %', target_org_id, owner_count
            using errcode = '23505';
    end if;
end;
$$;

-- Owner-only workflows may be invoked ONLY by authenticated organization owners
-- (never exposed to PUBLIC, anon, or service_role).
revoke all on function public.set_org_member_role(uuid, uuid, text) from public, anon, service_role;
grant execute on function public.set_org_member_role(uuid, uuid, text) to authenticated;

revoke all on function public.transfer_org_ownership(uuid, uuid) from public, anon, service_role;
grant execute on function public.transfer_org_ownership(uuid, uuid) to authenticated;

-- ============================================================================
-- 4. Table & Column-Level Privilege Grants (Zero anon Access)
-- ============================================================================
revoke all on table public.profiles from anon;
revoke all on table public.organizations from anon;
revoke all on table public.organization_members from anon;
revoke all on table public.incidents from anon;
revoke all on table public.incident_analyses from anon;
revoke all on table public.incident_feedback from anon;
revoke all on table public.memory_references from anon;

revoke all on table public.profiles from authenticated;
revoke all on table public.organizations from authenticated;
revoke all on table public.organization_members from authenticated;
revoke all on table public.incidents from authenticated;
revoke all on table public.incident_analyses from authenticated;
revoke all on table public.incident_feedback from authenticated;
revoke all on table public.memory_references from authenticated;

-- Profiles: users may read/insert own row and update only display metadata.
grant select, insert on table public.profiles to authenticated;
grant update (full_name, avatar_url) on table public.profiles to authenticated;

-- Organizations: admins may update only approved mutable metadata (`name`, `slug`).
-- Protected fields (`id`, `is_demo`, `created_by`, `hindsight_bank_id`, `created_at`) are never writable.
grant select on table public.organizations to authenticated;
grant update (name, slug) on table public.organizations to authenticated;

-- Organization memberships: direct authenticated UPDATE is completely disabled;
-- all role changes and ownership transfers must go exclusively through the
-- owner-only SECURITY DEFINER RPCs (set_org_member_role / transfer_org_ownership).
grant select, insert, delete on table public.organization_members to authenticated;

-- Incidents: org members may read, insert, and update mutable incident fields;
-- `organization_id`, `created_by`, `id`, and `created_at` are not updatable.
grant select, insert, delete on table public.incidents to authenticated;
grant update (
    title,
    service_name,
    environment,
    description,
    error_logs,
    reported_severity,
    classified_severity,
    status,
    metadata
) on table public.incidents to authenticated;

-- Audit/evidence tables: append/read by org members, immutable organization_id, admin-only delete.
grant select, insert, delete on table public.incident_analyses to authenticated;
grant select, insert, delete on table public.incident_feedback to authenticated;
grant select, insert, delete on table public.memory_references to authenticated;

-- ============================================================================
-- 5. Hardened Row-Level Security Policies
-- ============================================================================
-- Profiles
drop policy if exists "profiles_select_own" on public.profiles;
drop policy if exists "profiles_insert_own" on public.profiles;
drop policy if exists "profiles_update_own" on public.profiles;

create policy "profiles_select_own"
    on public.profiles for select
    to authenticated
    using (id = auth.uid());

create policy "profiles_insert_own"
    on public.profiles for insert
    to authenticated
    with check (id = auth.uid());

create policy "profiles_update_own"
    on public.profiles for update
    to authenticated
    using (id = auth.uid())
    with check (id = auth.uid());

-- Organizations
drop policy if exists "organizations_select_member" on public.organizations;
drop policy if exists "organizations_update_admin" on public.organizations;

create policy "organizations_select_member"
    on public.organizations for select
    to authenticated
    using (public.is_org_member(id));

create policy "organizations_update_admin"
    on public.organizations for update
    to authenticated
    using (public.is_org_admin(id))
    with check (public.is_org_admin(id));

-- Organization Members (admins manage 'member' rows only; RPCs exclusively handle role/owner changes)
drop policy if exists "org_members_select_member" on public.organization_members;
drop policy if exists "org_members_insert_admin" on public.organization_members;
drop policy if exists "org_members_update_admin" on public.organization_members;
drop policy if exists "org_members_update_owner" on public.organization_members;
drop policy if exists "org_members_delete_admin" on public.organization_members;
drop policy if exists "org_members_delete_owner" on public.organization_members;

create policy "org_members_select_member"
    on public.organization_members for select
    to authenticated
    using (public.is_org_member(organization_id));

create policy "org_members_insert_admin"
    on public.organization_members for insert
    to authenticated
    with check (
        public.is_org_admin(organization_id)
        and role = 'member'
    );

create policy "org_members_delete_admin"
    on public.organization_members for delete
    to authenticated
    using (
        public.is_org_admin(organization_id)
        and role = 'member'
    );

create policy "org_members_delete_owner"
    on public.organization_members for delete
    to authenticated
    using (
        public.is_org_owner(organization_id)
        and role <> 'owner'
    );

-- Incidents
drop policy if exists "incidents_org_member_all" on public.incidents;
drop policy if exists "incidents_org_member_select" on public.incidents;
drop policy if exists "incidents_org_member_insert" on public.incidents;
drop policy if exists "incidents_org_member_update" on public.incidents;
drop policy if exists "incidents_org_admin_delete" on public.incidents;

create policy "incidents_org_member_select"
    on public.incidents for select
    to authenticated
    using (public.is_org_member(organization_id));

create policy "incidents_org_member_insert"
    on public.incidents for insert
    to authenticated
    with check (
        public.is_org_member(organization_id)
        and (created_by is null or created_by = auth.uid())
    );

create policy "incidents_org_member_update"
    on public.incidents for update
    to authenticated
    using (public.is_org_member(organization_id))
    with check (public.is_org_member(organization_id));

create policy "incidents_org_admin_delete"
    on public.incidents for delete
    to authenticated
    using (public.is_org_admin(organization_id));

-- Incident Analyses (immutable audit rows; parent incident must belong to same org)
drop policy if exists "analyses_org_member_all" on public.incident_analyses;
drop policy if exists "analyses_org_member_select" on public.incident_analyses;
drop policy if exists "analyses_org_member_insert" on public.incident_analyses;
drop policy if exists "analyses_org_admin_delete" on public.incident_analyses;

create policy "analyses_org_member_select"
    on public.incident_analyses for select
    to authenticated
    using (public.is_org_member(organization_id));

create policy "analyses_org_member_insert"
    on public.incident_analyses for insert
    to authenticated
    with check (
        public.is_org_member(organization_id)
        and public.incident_belongs_to_org(incident_id, organization_id)
    );

create policy "analyses_org_admin_delete"
    on public.incident_analyses for delete
    to authenticated
    using (public.is_org_admin(organization_id));

-- Incident Feedback (parent incident & optional analysis must belong to same org)
drop policy if exists "feedback_org_member_all" on public.incident_feedback;
drop policy if exists "feedback_org_member_select" on public.incident_feedback;
drop policy if exists "feedback_org_member_insert" on public.incident_feedback;
drop policy if exists "feedback_org_admin_delete" on public.incident_feedback;

create policy "feedback_org_member_select"
    on public.incident_feedback for select
    to authenticated
    using (public.is_org_member(organization_id));

create policy "feedback_org_member_insert"
    on public.incident_feedback for insert
    to authenticated
    with check (
        public.is_org_member(organization_id)
        and (submitted_by is null or submitted_by = auth.uid())
        and public.incident_belongs_to_org(incident_id, organization_id)
        and (
            analysis_id is null
            or public.analysis_belongs_to_incident_and_org(analysis_id, incident_id, organization_id)
        )
    );

create policy "feedback_org_admin_delete"
    on public.incident_feedback for delete
    to authenticated
    using (public.is_org_admin(organization_id));

-- Memory References (parent incident & optional feedback must belong to same org)
drop policy if exists "memory_refs_org_member_all" on public.memory_references;
drop policy if exists "memory_refs_org_member_select" on public.memory_references;
drop policy if exists "memory_refs_org_member_insert" on public.memory_references;
drop policy if exists "memory_refs_org_admin_delete" on public.memory_references;

create policy "memory_refs_org_member_select"
    on public.memory_references for select
    to authenticated
    using (public.is_org_member(organization_id));

create policy "memory_refs_org_member_insert"
    on public.memory_references for insert
    to authenticated
    with check (
        public.is_org_member(organization_id)
        and public.incident_belongs_to_org(incident_id, organization_id)
        and (
            feedback_id is null
            or public.feedback_belongs_to_incident_and_org(feedback_id, incident_id, organization_id)
        )
    );

create policy "memory_refs_org_admin_delete"
    on public.memory_references for delete
    to authenticated
    using (public.is_org_admin(organization_id));
