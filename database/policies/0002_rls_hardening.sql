-- SENTINEL AI — RLS Policy Hardening (0002)
-- Owner: Member 4 (@suvarnarajukavadi-pixel) | Branch: feature/database
-- Layered cleanly over 0001_rls_policies.sql:
--   1. Pins search_path on SECURITY DEFINER helpers to prevent search_path hijacking.
--   2. Explicitly revokes table access from the unauthenticated `anon` role.
--   3. Scopes client policies strictly to `authenticated` org members/admins.
--   4. Prevents privilege escalation via `organization_members` or `organizations`.

-- 1. Harden SECURITY DEFINER membership helper functions.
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

-- 2. Revoke direct table privileges from `anon` and grant minimum access to `authenticated`.
revoke all on table public.profiles from anon;
revoke all on table public.organizations from anon;
revoke all on table public.organization_members from anon;
revoke all on table public.incidents from anon;
revoke all on table public.incident_analyses from anon;
revoke all on table public.incident_feedback from anon;
revoke all on table public.memory_references from anon;

grant select, insert, update on table public.profiles to authenticated;
grant select, update on table public.organizations to authenticated;
grant select, insert, update, delete on table public.organization_members to authenticated;
grant select, insert, update, delete on table public.incidents to authenticated;
grant select, insert, update, delete on table public.incident_analyses to authenticated;
grant select, insert, update, delete on table public.incident_feedback to authenticated;
grant select, insert, update, delete on table public.memory_references to authenticated;

-- 3. Replace policies with explicit `to authenticated` & strict WITH CHECK clauses.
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

drop policy if exists "org_members_select_member" on public.organization_members;
drop policy if exists "org_members_insert_admin" on public.organization_members;
drop policy if exists "org_members_update_admin" on public.organization_members;
drop policy if exists "org_members_delete_admin" on public.organization_members;

create policy "org_members_select_member"
    on public.organization_members for select
    to authenticated
    using (public.is_org_member(organization_id));

create policy "org_members_insert_admin"
    on public.organization_members for insert
    to authenticated
    with check (
        public.is_org_admin(organization_id)
        and role in ('admin', 'member')
    );

create policy "org_members_update_admin"
    on public.organization_members for update
    to authenticated
    using (public.is_org_admin(organization_id))
    with check (
        public.is_org_admin(organization_id)
        and role in ('admin', 'member')
    );

create policy "org_members_delete_admin"
    on public.organization_members for delete
    to authenticated
    using (
        public.is_org_admin(organization_id)
        and role <> 'owner'
    );

drop policy if exists "incidents_org_member_all" on public.incidents;
create policy "incidents_org_member_all"
    on public.incidents for all
    to authenticated
    using (public.is_org_member(organization_id))
    with check (public.is_org_member(organization_id));

drop policy if exists "analyses_org_member_all" on public.incident_analyses;
create policy "analyses_org_member_all"
    on public.incident_analyses for all
    to authenticated
    using (public.is_org_member(organization_id))
    with check (public.is_org_member(organization_id));

drop policy if exists "feedback_org_member_all" on public.incident_feedback;
create policy "feedback_org_member_all"
    on public.incident_feedback for all
    to authenticated
    using (public.is_org_member(organization_id))
    with check (public.is_org_member(organization_id));

drop policy if exists "memory_refs_org_member_all" on public.memory_references;
create policy "memory_refs_org_member_all"
    on public.memory_references for all
    to authenticated
    using (public.is_org_member(organization_id))
    with check (public.is_org_member(organization_id));
