import { Brain, CheckCircle2, Lock, ShieldAlert } from "lucide-react";
import { EmptyState } from "@/components/common/EmptyState";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useSentinelStore } from "@/hooks/useSentinelStore";
import { formatTimestamp, shortId } from "@/lib/utils";

export function MemoryIntelligencePage() {
  const { user, memoriesByIncident, incidents, setSelectedIncidentId, setActivePage } =
    useSentinelStore();

  const bankId = `sentinel-org-${user?.organizationId ?? "default"}`;
  const allMemories = Object.values(memoriesByIncident).flat();
  const verifiedMemories = allMemories.filter((m) => m.verified);
  const failedFixWarnings = allMemories.flatMap((m) =>
    (m.failed_fixes ?? []).map((fix) => ({
      memoryId: m.hindsight_document_id,
      service: m.service_name ?? "unknown",
      fix,
      createdAt: m.created_at,
    })),
  );

  return (
    <div className="space-y-5">
      <Alert variant="info" title="Organization-Scoped Hindsight Memory Bank">
        Memories are isolated per tenant under bank <code className="font-mono">{bankId}</code>.
        Secrets, API tokens, and customer PII are redacted before Hindsight Retain, and unverified
        hypotheses are never stored as confirmed root causes.
      </Alert>

      <div className="grid gap-4 sm:grid-cols-3">
        <Card className="border-[var(--border-subtle)] bg-[var(--bg-surface)]">
          <CardContent className="pt-5">
            <p className="text-xs text-secondary">Active Hindsight Bank ID</p>
            <p className="mt-2 truncate font-mono text-sm font-semibold text-accent">{bankId}</p>
            <p className="mt-1 flex items-center gap-1 text-[11px] text-secondary">
              <Lock className="h-3 w-3 text-emerald-500" aria-hidden="true" />
              <span>Multi-tenant isolated</span>
            </p>
          </CardContent>
        </Card>

        <Card className="border-[var(--border-subtle)] bg-[var(--bg-surface)]">
          <CardContent className="pt-5">
            <p className="text-xs text-secondary">Verified Retained Memories</p>
            <p className="mt-2 font-display text-2xl font-bold text-emerald-400">{verifiedMemories.length}</p>
            <p className="mt-1 text-[11px] text-secondary">
              Confirmed root causes & successful fixes
            </p>
          </CardContent>
        </Card>

        <Card className="border-[var(--border-subtle)] bg-[var(--bg-surface)]">
          <CardContent className="pt-5">
            <p className="text-xs text-secondary">Failed Fix Warnings Captured</p>
            <p className="mt-2 font-display text-2xl font-bold text-amber-400">{failedFixWarnings.length}</p>
            <p className="mt-1 text-[11px] text-secondary">
              Ineffective mitigations flagged to avoid repeating
            </p>
          </CardContent>
        </Card>
      </div>

      <div className="grid gap-5 lg:grid-cols-12">
        <Card className="lg:col-span-7">
          <CardHeader className="flex-row items-center justify-between space-y-0">
            <div>
              <CardTitle>Retained Memory Evidence Timeline</CardTitle>
              <CardDescription>
                Structured memories retained after verified engineer feedback
              </CardDescription>
            </div>
            <Button size="sm" variant="teal" onClick={() => setActivePage("feedback")}>
              Retain New Feedback
            </Button>
          </CardHeader>
          <CardContent className="space-y-3">
            {allMemories.length === 0 ? (
              <EmptyState
                icon={Brain}
                title="No retained memory records yet"
                description="Submit verified engineer feedback on an incident to retain lessons in Hindsight."
              />
            ) : (
              allMemories.map((mem) => {
                const parentIncident = incidents.find((i) => i.incident_id === mem.incident_id);
                return (
                  <div
                    key={mem.memory_reference_id}
                    className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-secondary)] p-4"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <Badge variant="indigo">{mem.operation.toUpperCase()}</Badge>
                        <span className="font-mono text-xs text-accent">
                          {mem.hindsight_document_id}
                        </span>
                      </div>
                      <span className="font-mono text-[11px] text-secondary">
                        {formatTimestamp(mem.created_at)}
                      </span>
                    </div>

                    {parentIncident ? (
                      <p className="mt-2 text-xs font-semibold text-primary">
                        {parentIncident.service_name}: {parentIncident.title} (#
                        {shortId(parentIncident.incident_id)})
                      </p>
                    ) : null}

                    {mem.confirmed_root_cause ? (
                      <div className="mt-2 rounded border border-emerald-500/25 bg-emerald-500/10 p-2.5 text-xs text-emerald-800 dark:text-emerald-100">
                        <span className="font-semibold">Confirmed Root Cause:</span>{" "}
                        {mem.confirmed_root_cause}
                      </div>
                    ) : null}

                    <div className="mt-2 flex items-start gap-2 text-xs text-primary">
                      <CheckCircle2
                        className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-500"
                        aria-hidden="true"
                      />
                      <span>
                        <strong>Successful Fix:</strong> {mem.successful_fix ?? mem.summary}
                      </span>
                    </div>

                    {mem.incident_id ? (
                      <div className="mt-3 flex justify-end">
                        <Button
                          size="sm"
                          variant="ghost"
                          onClick={() => {
                            setSelectedIncidentId(mem.incident_id!);
                            setActivePage("analysis");
                          }}
                        >
                          View Incident
                        </Button>
                      </div>
                    ) : null}
                  </div>
                );
              })
            )}
          </CardContent>
        </Card>

        <Card className="lg:col-span-5">
          <CardHeader>
            <CardTitle>Failed Remediation Registry</CardTitle>
            <CardDescription>
              Historical actions that failed to resolve incidents — surfaced to prevent wasted MTTR
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {failedFixWarnings.length === 0 ? (
              <EmptyState
                icon={ShieldAlert}
                title="No failed fix warnings recorded"
                description="When engineers record failed remediation attempts in feedback, Hindsight retains them as anti-patterns."
              />
            ) : (
              failedFixWarnings.map((item, idx) => (
                <div
                  key={`${item.memoryId}-${idx}`}
                  className="rounded-lg border border-rose-500/30 bg-rose-500/10 p-3.5"
                >
                  <div className="flex items-center justify-between gap-2">
                    <Badge variant="rose">FAILED FIX — AVOID</Badge>
                    <span className="font-mono text-[11px] text-rose-700 dark:text-rose-200">{item.service}</span>
                  </div>
                  <p className="mt-2 text-xs leading-relaxed text-rose-800 dark:text-rose-100">{item.fix}</p>
                  <p className="mt-2 font-mono text-[10px] text-rose-700/80 dark:text-rose-300/70">
                    Source {item.memoryId} · {formatTimestamp(item.createdAt)}
                  </p>
                </div>
              ))
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
