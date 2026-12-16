import { useEffect, useState } from "react";
import {
  AlertTriangle,
  Brain,
  CheckCircle2,
  GitCompare,
  Play,
  ShieldAlert,
  Sparkles,
} from "lucide-react";
import { EmptyState } from "@/components/common/EmptyState";
import { SeverityBadge } from "@/components/common/SeverityBadge";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Select } from "@/components/ui/select";
import { Switch } from "@/components/ui/switch";
import { useSentinelStore } from "@/hooks/useSentinelStore";
import { formatConfidence, formatTimestamp, shortId } from "@/lib/utils";

export function MemoryComparisonPage() {
  const {
    incidents,
    selectedIncidentId,
    setSelectedIncidentId,
    lastComparison,
    runComparison,
    actionLoading,
    dataOrigin,
  } = useSentinelStore();

  const [includeReflect, setIncludeReflect] = useState(true);

  useEffect(() => {
    if (selectedIncidentId && (!lastComparison || lastComparison.incident_id !== selectedIncidentId)) {
      void runComparison(selectedIncidentId, includeReflect);
    }
  }, [includeReflect, lastComparison, runComparison, selectedIncidentId]);

  const handleRunCompare = async () => {
    if (!selectedIncidentId) return;
    await runComparison(selectedIncidentId, includeReflect);
  };

  const withoutMem = lastComparison?.without_memory;
  const withMem = lastComparison?.with_memory;
  const linkedFeedback = lastComparison?.linked_feedback ?? [];

  return (
    <div className="space-y-5">
      <Card>
        <CardHeader>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <CardTitle className="flex items-center gap-2 text-base">
                <GitCompare className="h-4 w-4 text-cyan-400" aria-hidden="true" />
                <span>Hindsight Memory ON vs OFF — Side-by-Side Comparison</span>
              </CardTitle>
              <CardDescription>
                Runs the exact same incident payload through stateless mode (`memory_enabled=false`,
                Hindsight never called) vs memory-augmented mode (`memory_enabled=true`).
              </CardDescription>
            </div>
            <Badge variant={dataOrigin === "live_backend" ? "teal" : "amber"}>
              {dataOrigin === "live_backend"
                ? "Live Backend Comparison"
                : "Simulated Mock Comparison"}
            </Badge>
          </div>
        </CardHeader>
        <CardContent className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
          <div className="flex-1 space-y-1.5">
            <label htmlFor="compare-incident-select" className="text-xs font-medium text-slate-400">
              Target Incident (Recommended Demo: payment-service HTTP 503 Incident B)
            </label>
            <Select
              id="compare-incident-select"
              value={selectedIncidentId}
              onChange={(e) => setSelectedIncidentId(e.target.value)}
            >
              {incidents.map((item) => (
                <option key={item.incident_id} value={item.incident_id}>
                  [{item.severity.toUpperCase()}] {item.service_name} — {item.title}
                </option>
              ))}
            </Select>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            <div className="flex items-center gap-2 rounded-lg border border-navy-700 bg-navy-950/70 px-3 py-2">
              <Switch
                id="compare-reflect-switch"
                checked={includeReflect}
                onCheckedChange={setIncludeReflect}
                label="Include Hindsight Reflect synthesis"
              />
              <span className="text-xs text-slate-200">Hindsight Reflect</span>
            </div>

            <Button onClick={() => void handleRunCompare()} disabled={actionLoading || !selectedIncidentId}>
              <Play className="h-3.5 w-3.5" aria-hidden="true" />
              <span>{actionLoading ? "Comparing..." : "Run Comparison"}</span>
            </Button>
          </div>
        </CardContent>
      </Card>

      {!lastComparison || !withoutMem || !withMem ? (
        <EmptyState
          icon={GitCompare}
          title="Run comparison to inspect Memory OFF vs Memory ON"
          description="Select an incident above and click Run Comparison."
        />
      ) : (
        <>
          {/* Observable Differences Bar */}
          <div className="grid gap-4 sm:grid-cols-3">
            <Card>
              <CardContent className="pt-4">
                <p className="text-xs text-slate-400">Recalled Historical Incidents</p>
                <p className="mt-1 text-2xl font-bold text-teal-300">
                  {lastComparison.observable_differences.recalled_memory_count}
                </p>
                <p className="text-[11px] text-slate-500">vs 0 when Memory OFF</p>
              </CardContent>
            </Card>
            <Card>
              <CardContent className="pt-4">
                <p className="text-xs text-slate-400">Traceable Evidence Citations</p>
                <p className="mt-1 text-2xl font-bold text-cyan-300">
                  {lastComparison.observable_differences.evidence_reference_count}
                </p>
                <p className="text-[11px] text-slate-500">Hindsight Recall & Reflect references</p>
              </CardContent>
            </Card>
            <Card>
              <CardContent className="pt-4">
                <p className="text-xs text-slate-400">Hindsight Reflect Synthesis</p>
                <p className="mt-1 text-2xl font-bold text-white">
                  {lastComparison.observable_differences.had_reflection_insight
                    ? "Active"
                    : "Not Triggered"}
                </p>
                <p className="text-[11px] text-slate-500">
                  Generated {formatTimestamp(lastComparison.generated_at)}
                </p>
              </CardContent>
            </Card>
          </div>

          {/* Side-by-Side Split */}
          <div className="grid gap-5 lg:grid-cols-2">
            {/* LEFT: Memory OFF */}
            <Card className="border-slate-700/80">
              <CardHeader className="bg-navy-950/50">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <Badge variant="neutral">MEMORY OFF</Badge>
                    <CardTitle>Stateless AI Response</CardTitle>
                  </div>
                  <SeverityBadge severity={withoutMem.severity} />
                </div>
                <CardDescription>
                  `memory_enabled=false` — Hindsight Recall & Reflect were NOT called
                </CardDescription>
              </CardHeader>

              <CardContent className="space-y-4">
                <div className="rounded-lg border border-navy-700 bg-navy-950/60 p-3">
                  <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                    Summary
                  </p>
                  <p className="mt-1 text-xs leading-relaxed text-slate-200">
                    {withoutMem.summary}
                  </p>
                </div>

                <div className="space-y-2">
                  <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                    Generic Hypotheses (Unverified)
                  </p>
                  {withoutMem.root_cause_hypotheses.map((hyp, i) => (
                    <div key={i} className="rounded-lg border border-navy-700 p-3 text-xs">
                      <div className="flex items-center justify-between gap-2">
                        <Badge variant="amber">UNVERIFIED</Badge>
                        <span className="font-mono text-slate-400">
                          {formatConfidence(hyp.confidence)}
                        </span>
                      </div>
                      <p className="mt-1.5 font-medium text-slate-100">{hyp.hypothesis}</p>
                      <p className="mt-1 text-slate-400">{hyp.rationale}</p>
                    </div>
                  ))}
                </div>

                <div className="space-y-2">
                  <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                    Generic Recommendations
                  </p>
                  {withoutMem.recommended_actions.map((act) => (
                    <div key={act.step} className="rounded-lg border border-navy-700 p-3 text-xs">
                      <span className="font-mono text-slate-400">Step {act.step}: </span>
                      <span className="text-slate-200">{act.action}</span>
                    </div>
                  ))}
                </div>

                <Alert variant="info" title="Recalled Memories: 0">
                  Stateless execution has zero awareness of previous successful fixes or failed
                  remediation attempts.
                </Alert>
              </CardContent>
            </Card>

            {/* RIGHT: Memory ON */}
            <Card className="border-teal-500/45 shadow-teal-950/30">
              <CardHeader className="bg-teal-500/5">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <Badge variant="teal">
                      <Brain className="h-3 w-3" aria-hidden="true" />
                      <span>HINDSIGHT MEMORY ON</span>
                    </Badge>
                    <CardTitle>Memory-Powered Diagnosis</CardTitle>
                  </div>
                  <SeverityBadge severity={withMem.severity} />
                </div>
                <CardDescription>
                  `memory_enabled=true` — Uses Hindsight Recall, Reflect & Verified History
                </CardDescription>
              </CardHeader>

              <CardContent className="space-y-4">
                <div className="rounded-lg border border-teal-500/30 bg-teal-500/5 p-3">
                  <p className="text-[11px] font-semibold uppercase tracking-wider text-teal-300">
                    Memory-Informed Summary
                  </p>
                  <p className="mt-1 text-xs leading-relaxed text-slate-100">{withMem.summary}</p>
                </div>

                <div className="space-y-2">
                  <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                    Root Cause Hypotheses (Still Marked Unverified Until Confirmed)
                  </p>
                  {withMem.root_cause_hypotheses.map((hyp, i) => (
                    <div
                      key={i}
                      className="rounded-lg border border-teal-500/25 bg-navy-950/60 p-3 text-xs"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <Badge variant={hyp.is_verified ? "teal" : "amber"}>
                          <AlertTriangle className="h-3 w-3" aria-hidden="true" />
                          <span>
                            {hyp.is_verified ? "VERIFIED" : "UNVERIFIED HYPOTHESIS"}
                          </span>
                        </Badge>
                        <span className="font-mono text-teal-300">
                          {formatConfidence(hyp.confidence)}
                        </span>
                      </div>
                      <p className="mt-1.5 font-medium text-white">{hyp.hypothesis}</p>
                      <p className="mt-1 text-slate-400">{hyp.rationale}</p>
                    </div>
                  ))}
                </div>

                <div className="space-y-2">
                  <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                    Evidence-Backed Recommendations
                  </p>
                  {withMem.recommended_actions.map((act) => (
                    <div
                      key={act.step}
                      className="rounded-lg border border-navy-700 bg-navy-950/70 p-3 text-xs"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-mono text-cyan-300">Step {act.step}</span>
                        <Badge variant={act.source === "hindsight_verified_history" ? "teal" : "neutral"}>
                          {act.source}
                        </Badge>
                      </div>
                      <p className="mt-1 text-slate-100">{act.action}</p>
                    </div>
                  ))}
                </div>

                {/* Relevant Previous Incidents, Successful Fixes, Failed Fixes, Evidence */}
                <div className="space-y-2 border-t border-navy-700/70 pt-3">
                  <p className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-teal-300">
                    <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
                    <span>Relevant Previous Incidents & Supporting Evidence</span>
                  </p>

                  {withMem.recalled_memories.length === 0 ? (
                    <Alert variant="warning" title="No Historical Memories Recalled">
                      No matching verified memories exist in the active bank yet for this incident.
                    </Alert>
                  ) : (
                    withMem.recalled_memories.map((mem) => (
                      <div
                        key={mem.memory_id}
                        className="space-y-2 rounded-lg border border-teal-500/35 bg-navy-950/80 p-3 text-xs"
                      >
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <span className="font-mono text-teal-300">
                            {mem.memory_id} · Incident #{shortId(mem.incident_ref)}
                          </span>
                          <Badge variant="teal">
                            Relevance {formatConfidence(mem.relevance_score)}
                          </Badge>
                        </div>

                        <div className="flex items-start gap-2 text-emerald-200">
                          <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                          <span>
                            <strong>Successful Resolution:</strong>{" "}
                            {mem.successful_fix ?? mem.summary}
                          </span>
                        </div>

                        {mem.failed_fixes && mem.failed_fixes.length > 0 ? (
                          <div className="flex items-start gap-2 rounded bg-rose-500/15 p-2 text-rose-200">
                            <ShieldAlert className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                            <span>
                              <strong>Failed Fix Warning:</strong> {mem.failed_fixes[0]}
                            </span>
                          </div>
                        ) : null}
                      </div>
                    ))
                  )}

                  {withMem.evidence_references.map((ev, idx) => (
                    <div
                      key={`${ev.reference_id}-${idx}`}
                      className="rounded border border-navy-700 bg-navy-950 p-2.5 text-[11px]"
                    >
                      <span className="font-mono text-cyan-300">
                        [{ev.type}] {ev.reference_id}:{" "}
                      </span>
                      <span className="text-slate-300">{ev.excerpt}</span>
                    </div>
                  ))}
                </div>

                {/* Linked Engineer Feedback */}
                {linkedFeedback.length > 0 ? (
                  <div className="space-y-2 border-t border-navy-700/70 pt-3">
                    <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                      Prior Verified Engineer Feedback
                    </p>
                    {linkedFeedback.map((fb) => (
                      <div
                        key={fb.feedback_id}
                        className="rounded-lg border border-navy-700 bg-navy-950/60 p-3 text-xs text-slate-300"
                      >
                        <p>
                          <strong className="text-white">Confirmed Root Cause:</strong>{" "}
                          {fb.confirmed_root_cause}
                        </p>
                        {fb.engineer_notes ? (
                          <p className="mt-1 text-slate-400">Notes: {fb.engineer_notes}</p>
                        ) : null}
                      </div>
                    ))}
                  </div>
                ) : null}
              </CardContent>
            </Card>
          </div>
        </>
      )}
    </div>
  );
}
