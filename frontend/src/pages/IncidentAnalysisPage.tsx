import { useEffect, useState } from "react";
import {
  AlertTriangle,
  Brain,
  CheckCircle2,
  GitCompare,
  MessageSquarePlus,
  Play,
  ShieldAlert,
  Terminal,
} from "lucide-react";
import { EmptyState } from "@/components/common/EmptyState";
import { SeverityBadge, StatusBadge } from "@/components/common/SeverityBadge";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Select } from "@/components/ui/select";
import { Switch } from "@/components/ui/switch";
import { useSentinelStore } from "@/hooks/useSentinelStore";
import { formatConfidence, formatTimestamp, shortId } from "@/lib/utils";

export function IncidentAnalysisPage() {
  const {
    incidents,
    incidentDetails,
    selectedIncidentId,
    setSelectedIncidentId,
    loadIncidentDetail,
    runAnalysis,
    setActivePage,
    actionLoading,
  } = useSentinelStore();

  const [memoryEnabled, setMemoryEnabled] = useState(true);
  const [includeReflect, setIncludeReflect] = useState(true);

  const detail = incidentDetails[selectedIncidentId];
  const analysis = detail?.latest_analysis ?? null;

  useEffect(() => {
    if (selectedIncidentId && !detail) {
      void loadIncidentDetail(selectedIncidentId);
    }
  }, [detail, loadIncidentDetail, selectedIncidentId]);

  const handleAnalyze = async () => {
    if (!selectedIncidentId) return;
    await runAnalysis(selectedIncidentId, {
      memory_enabled: memoryEnabled,
      include_reflect: includeReflect,
      max_recalled_memories: 5,
    });
  };

  return (
    <div className="space-y-5">
      {/* Control Bar */}
      <Card>
        <CardContent className="flex flex-col gap-4 pt-5 lg:flex-row lg:items-center lg:justify-between">
          <div className="flex-1 space-y-1.5">
            <label htmlFor="analysis-incident-select" className="text-xs font-medium text-slate-400">
              Select Incident for AI Triage
            </label>
            <Select
              id="analysis-incident-select"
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

          <div className="flex flex-wrap items-center gap-4">
            <div className="flex items-center gap-2.5 rounded-lg border border-navy-700 bg-navy-950/70 px-3 py-2">
              <Switch
                id="analysis-memory-toggle"
                checked={memoryEnabled}
                onCheckedChange={setMemoryEnabled}
                label="Toggle Hindsight memory"
              />
              <div>
                <p className="text-xs font-semibold text-white">
                  Hindsight {memoryEnabled ? "ON" : "OFF"}
                </p>
                <p className="text-[10px] text-slate-400">
                  {memoryEnabled ? "Uses Recall & Reflect" : "Stateless baseline"}
                </p>
              </div>
            </div>

            <div className="flex items-center gap-2.5 rounded-lg border border-navy-700 bg-navy-950/70 px-3 py-2">
              <Switch
                id="analysis-reflect-toggle"
                checked={includeReflect}
                disabled={!memoryEnabled}
                onCheckedChange={setIncludeReflect}
                label="Include Hindsight Reflect"
              />
              <span className="text-xs font-medium text-slate-300">Reflect</span>
            </div>

            <Button onClick={() => void handleAnalyze()} disabled={actionLoading || !selectedIncidentId}>
              <Play className="h-3.5 w-3.5" aria-hidden="true" />
              <span>{actionLoading ? "Analyzing..." : "Run Analysis"}</span>
            </Button>

            <Button
              variant="teal"
              onClick={() => setActivePage("compare")}
              disabled={!selectedIncidentId}
            >
              <GitCompare className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Compare ON/OFF</span>
            </Button>
          </div>
        </CardContent>
      </Card>

      {!detail ? (
        <EmptyState
          icon={Terminal}
          title="No incident selected"
          description="Select an existing incident above or submit a new incident to inspect logs and run AI triage."
        />
      ) : (
        <div className="grid gap-5 xl:grid-cols-12">
          {/* Incident Logs & Metadata */}
          <Card className="xl:col-span-5">
            <CardHeader>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <SeverityBadge severity={detail.classified_severity ?? detail.reported_severity} />
                <StatusBadge status={detail.status} />
              </div>
              <CardTitle className="pt-2 text-base">{detail.title}</CardTitle>
              <CardDescription className="font-mono">
                {detail.service_name} · {detail.environment} · ID {shortId(detail.incident_id)}
              </CardDescription>
            </CardHeader>

            <CardContent className="space-y-4">
              <div>
                <p className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                  Description
                </p>
                <p className="mt-1.5 text-sm leading-relaxed text-slate-200">{detail.description}</p>
              </div>

              <div>
                <p className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                  Metadata
                </p>
                <div className="mt-1.5 flex flex-wrap gap-2">
                  {Object.entries(detail.metadata).map(([k, v]) => (
                    <Badge key={k} variant="neutral" className="font-mono text-[11px]">
                      {k}: {v}
                    </Badge>
                  ))}
                </div>
              </div>

              <div>
                <p className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                  Error Logs
                </p>
                <pre className="mt-1.5 max-h-72 overflow-auto rounded-lg border border-navy-700 bg-navy-950 p-3 font-mono text-[11px] leading-relaxed text-cyan-200">
                  {detail.error_logs}
                </pre>
              </div>

              <div className="flex items-center justify-between border-t border-navy-700/60 pt-3 text-[11px] text-slate-400">
                <span>Created {formatTimestamp(detail.created_at)}</span>
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => setActivePage("feedback")}
                >
                  <MessageSquarePlus className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>Submit Feedback</span>
                </Button>
              </div>
            </CardContent>
          </Card>

          {/* AI Analysis Panel */}
          <div className="space-y-5 xl:col-span-7">
            {!analysis ? (
              <Card>
                <CardContent className="pt-6">
                  <EmptyState
                    icon={Brain}
                    title="Analysis not run yet for this incident"
                    description="Click Run Analysis above to generate Groq hypotheses and retrieve Hindsight historical memories."
                    action={
                      <Button onClick={() => void handleAnalyze()} disabled={actionLoading}>
                        <Play className="h-3.5 w-3.5" aria-hidden="true" />
                        <span>Run Analysis Now</span>
                      </Button>
                    }
                  />
                </CardContent>
              </Card>
            ) : (
              <>
                {analysis.warnings.length > 0 ? (
                  <Alert variant="warning" title="Analysis Notice">
                    <ul className="list-disc space-y-1 pl-4">
                      {analysis.warnings.map((w, idx) => (
                        <li key={idx}>{w}</li>
                      ))}
                    </ul>
                  </Alert>
                ) : null}

                <Card>
                  <CardHeader>
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <CardTitle>Diagnosis Summary</CardTitle>
                        <Badge variant={analysis.memory_enabled ? "teal" : "neutral"}>
                          {analysis.memory_enabled ? "Hindsight ON" : "Hindsight OFF"}
                        </Badge>
                      </div>
                      <div className="flex items-center gap-2">
                        <Badge
                          variant={
                            analysis.analysis_status === "completed"
                              ? "emerald"
                              : analysis.analysis_status === "degraded_no_memory"
                                ? "amber"
                                : "rose"
                          }
                        >
                          {analysis.analysis_status}
                        </Badge>
                        {analysis.model_used ? (
                          <span className="font-mono text-[11px] text-slate-400">
                            {analysis.model_used}
                          </span>
                        ) : null}
                      </div>
                    </div>
                  </CardHeader>
                  <CardContent>
                    <p className="text-sm leading-relaxed text-slate-100">{analysis.summary}</p>
                  </CardContent>
                </Card>

                {/* Root Cause Hypotheses */}
                <Card>
                  <CardHeader>
                    <div className="flex items-center justify-between">
                      <div>
                        <CardTitle>Root Cause Hypotheses</CardTitle>
                        <CardDescription>
                          AI hypotheses remain unverified until confirmed by an engineer
                        </CardDescription>
                      </div>
                      <Badge variant="amber">
                        <AlertTriangle className="h-3 w-3" aria-hidden="true" />
                        <span>Needs Verification</span>
                      </Badge>
                    </div>
                  </CardHeader>
                  <CardContent className="space-y-3">
                    {analysis.root_cause_hypotheses.map((hyp, index) => (
                      <div
                        key={index}
                        className="rounded-lg border border-navy-700 bg-navy-950/70 p-3.5"
                      >
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <Badge variant={hyp.is_verified ? "teal" : "amber"}>
                            {hyp.is_verified ? "VERIFIED ROOT CAUSE" : "UNVERIFIED HYPOTHESIS"}
                          </Badge>
                          <span className="font-mono text-xs text-cyan-300">
                            Confidence {formatConfidence(hyp.confidence)}
                          </span>
                        </div>
                        <p className="mt-2 text-sm font-medium text-white">{hyp.hypothesis}</p>
                        <p className="mt-1 text-xs text-slate-400">{hyp.rationale}</p>
                      </div>
                    ))}
                  </CardContent>
                </Card>

                {/* Recommended Actions */}
                <Card>
                  <CardHeader>
                    <CardTitle>Recommended Remediation Steps</CardTitle>
                    <CardDescription>
                      No commands are auto-executed on infrastructure; review risk tags before acting
                    </CardDescription>
                  </CardHeader>
                  <CardContent className="space-y-3">
                    {analysis.recommended_actions.map((step) => (
                      <div
                        key={step.step}
                        className="flex items-start gap-3 rounded-lg border border-navy-700 bg-navy-950/60 p-3.5"
                      >
                        <div className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full border border-cyan-500/40 bg-cyan-500/15 font-mono text-xs font-bold text-cyan-300">
                          {step.step}
                        </div>
                        <div className="min-w-0 flex-1 space-y-1.5">
                          <p className="text-sm text-slate-100">{step.action}</p>
                          <div className="flex flex-wrap gap-2">
                            <Badge
                              variant={step.risk_level === "safe_read_only" ? "teal" : "amber"}
                            >
                              {step.risk_level === "safe_read_only" ? (
                                <CheckCircle2 className="h-3 w-3" aria-hidden="true" />
                              ) : (
                                <ShieldAlert className="h-3 w-3" aria-hidden="true" />
                              )}
                              <span>
                                {step.risk_level === "safe_read_only"
                                  ? "Safe Read-Only"
                                  : "Requires Engineer Approval"}
                              </span>
                            </Badge>
                            <Badge variant="neutral">Source: {step.source}</Badge>
                          </div>
                        </div>
                      </div>
                    ))}
                  </CardContent>
                </Card>

                {/* Recalled Memories & Supporting Evidence */}
                <Card>
                  <CardHeader>
                    <CardTitle>Supporting Hindsight Memory Evidence</CardTitle>
                    <CardDescription>
                      Traceable historical incidents & Reflect synthesis cited during diagnosis
                    </CardDescription>
                  </CardHeader>
                  <CardContent className="space-y-3">
                    {!analysis.memory_enabled ? (
                      <Alert variant="info" title="Hindsight Memory Disabled">
                        Memory was turned OFF for this run. Hindsight Recall and Reflect were not
                        called, so zero historical memories were retrieved.
                      </Alert>
                    ) : analysis.recalled_memories.length === 0 ? (
                      <EmptyState
                        icon={Brain}
                        title="No matching historical memories found"
                        description="Once engineers submit verified feedback on incidents, Hindsight retains lessons for future recalls."
                      />
                    ) : (
                      <>
                        {analysis.recalled_memories.map((mem) => (
                          <div
                            key={mem.memory_id}
                            className="rounded-lg border border-teal-500/30 bg-teal-500/5 p-3.5"
                          >
                            <div className="flex flex-wrap items-center justify-between gap-2">
                              <span className="font-mono text-xs text-teal-300">
                                {mem.memory_id} · Incident {shortId(mem.incident_ref)}
                              </span>
                              <div className="flex items-center gap-2">
                                <Badge variant={mem.verified ? "teal" : "neutral"}>
                                  {mem.verified ? "Verified Outcome" : "Unverified"}
                                </Badge>
                                <span className="font-mono text-xs text-slate-300">
                                  Relevance {formatConfidence(mem.relevance_score)}
                                </span>
                              </div>
                            </div>
                            <p className="mt-2 text-sm text-slate-100">{mem.summary}</p>
                            {mem.failed_fixes && mem.failed_fixes.length > 0 ? (
                              <p className="mt-2 rounded border border-rose-500/30 bg-rose-500/10 px-2.5 py-1.5 text-xs text-rose-200">
                                <strong>Avoid Failed Fix:</strong> {mem.failed_fixes[0]}
                              </p>
                            ) : null}
                          </div>
                        ))}

                        {analysis.evidence_references.length > 0 ? (
                          <div className="space-y-2 border-t border-navy-700/70 pt-3">
                            <p className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                              Evidence Citations
                            </p>
                            {analysis.evidence_references.map((ev, idx) => (
                              <div
                                key={`${ev.reference_id}-${idx}`}
                                className="rounded border border-navy-700 bg-navy-950/70 p-2.5 text-xs"
                              >
                                <div className="flex items-center justify-between font-mono text-[11px] text-cyan-300">
                                  <span>
                                    {ev.type} ({ev.reference_id})
                                  </span>
                                  <span className="text-slate-500">
                                    {formatTimestamp(ev.timestamp)}
                                  </span>
                                </div>
                                <p className="mt-1 text-slate-300">{ev.excerpt}</p>
                              </div>
                            ))}
                          </div>
                        ) : null}
                      </>
                    )}
                  </CardContent>
                </Card>
              </>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
