-- SENTINEL AI — Proposed Row-Level Security (RLS) Policies
-- Ensures strict cross-organization isolation in Supabase.

alter table public.profiles enable row level security;
alter table public.organizations enable row level security;
alter table public.organization_members enable row level security;
alter table public.incidents enable row level security;
alter table public.incident_analyses enable row level security;
alter table public.incident_feedback enable row level security;
alter table public.memory_references enable row level security;

create or replace function public.is_org_member(target_org_id uuid)
returns boolean
language sql
stable
security definer
as $$
    select exists (
        select 1
        from public.organization_members om
        where om.organization_id = target_org_id
          and om.user_id = auth.uid()
    );
$$;

create policy "profiles_select_own"
    on public.profiles for select
    using (id = auth.uid());

create policy "profiles_update_own"
    on public.profiles for update
    using (id = auth.uid());

create policy "organizations_select_member"
    on public.organizations for select
    using (public.is_org_member(id));

create policy "org_members_select_member"
    on public.organization_members for select
    using (public.is_org_member(organization_id));

create policy "incidents_org_member_all"
    on public.incidents for all
    using (public.is_org_member(organization_id))
    with check (public.is_org_member(organization_id));

create policy "analyses_org_member_all"
    on public.incident_analyses for all
    using (public.is_org_member(organization_id))
    with check (public.is_org_member(organization_id));

create policy "feedback_org_member_all"
    on public.incident_feedback for all
    using (public.is_org_member(organization_id))
    with check (public.is_org_member(organization_id));

create policy "memory_refs_org_member_all"
    on public.memory_references for all
    using (public.is_org_member(organization_id))
    with check (public.is_org_member(organization_id));
