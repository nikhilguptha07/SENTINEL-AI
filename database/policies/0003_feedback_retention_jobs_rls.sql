-- SENTINEL AI - Row Level Security policies for feedback_retention_jobs

alter table public.feedback_retention_jobs enable row level security;

revoke all on table public.feedback_retention_jobs from anon, authenticated;
grant select on table public.feedback_retention_jobs to authenticated;
GRANT SELECT, INSERT, UPDATE, DELETE
ON TABLE public.feedback_retention_jobs
TO service_role;

drop policy if exists "feedback_retention_jobs_select_member" on public.feedback_retention_jobs;
create policy "feedback_retention_jobs_select_member"
on public.feedback_retention_jobs
for select
to authenticated
using (public.is_org_member(organization_id));
