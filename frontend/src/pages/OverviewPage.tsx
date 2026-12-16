import {
  Activity,
  AlertOctagon,
  ArrowRight,
  Brain,
  CheckCircle2,
  Clock,
  GitCompare,
  ShieldAlert,
  Sparkles,
} from "lucide-react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { EmptyState } from "@/components/common/EmptyState";
import { SeverityBadge, StatusBadge } from "@/components/common/SeverityBadge";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useSentinelStore } from "@/hooks/useSentinelStore";
import { formatTimestamp, shortId } from "@/lib/utils";
import type { Severity } from "@/types/api";

const SEVERITY_BAR_COLORS: Record<Severity, string> = {
  critical: "#F43F5E",
  high: "#F59E0B",
  medium: "#06B6D4",
  low: "#10B981",
};

export function OverviewPage() {
  const {
    incidents,
    incidentDetails,
    memoriesByIncident,
    metrics,
    dataOrigin,
    setSelectedIncidentId,
    setActivePage,
  } = useSentinelStore();

  const openIncidentsCount = incidents.filter((item) => item.status !== "resolved").length;
  const criticalCount =
    metrics?.severity_breakdown.critical ??
    incidents.filter((item) => item.severity === "critical").length;
  const resolvedCount =
    metrics?.resolved_incidents ?? incidents.filter((item) => item.status === "resolved").length;
  const totalIncidents = metrics?.total_incidents ?? incidents.length;

  const severityChartData: Array<{ name: string; key: Severity; count: number }> = [
    { name: "Critical", key: "critical", count: metrics?.severity_breakdown.critical ?? 0 },
    { name: "High", key: "high", count: metrics?.severity_breakdown.high ?? 0 },
    { name: "Medium", key: "medium", count: metrics?.severity_breakdown.medium ?? 0 },
    { name: "Low", key: "low", count: metrics?.severity_breakdown.low ?? 0 },
  ];

  const allMemories = Object.values(memoriesByIncident).flat();
  const learningActivityData = [
    {
      stage: "Incidents",
      incidents: totalIncidents,
      verifiedMemories: 0,
    },
    {
      stage: "Analyzed",
      incidents: Object.values(incidentDetails).filter((d) => d.latest_analysis).length,
      verifiedMemories: Math.max(0, allMemories.length - 1),
    },
    {
      stage: "Verified Feedback",
      incidents: metrics?.total_feedback_count ?? 0,
      verifiedMemories: metrics?.verified_memories_retained ?? allMemories.length,
    },
  ];

  const recentRecommendations = Object.values(incidentDetails)
    .flatMap((detail) =>
      (detail.latest_analysis?.recommended_actions ?? []).map((action) => ({
        incidentId: detail.incident_id,
        service: detail.service_name,
        title: detail.title,
        ...action,
      })),
    )
    .slice(0, 5);

  const timelineEvents = [
    ...incidents.map((item) => ({
      id: `inc-${item.incident_id}`,
      timestamp: item.created_at,
      type: "incident" as const,
      title: item.title,
      subtitle: `${item.service_name} (${item.environment})`,
      incidentId: item.incident_id,
      severity: item.severity,
    })),
    ...allMemories.map((mem) => ({
      id: `mem-${mem.memory_reference_id}`,
      timestamp: mem.created_at,
      type: "memory" as const,
      title: `Hindsight ${mem.operation}: ${mem.hindsight_document_id}`,
      subtitle: mem.summary,
      incidentId: mem.incident_id ?? "",
      severity: "low" as Severity,
    })),
  ]
    .sort((a, b) => new Date(b.timestamp).getTime() - new Date(a.timestamp).getTime())
    .slice(0, 6);

  return (
    <div className="space-y-6">
      {/* KPI Cards */}
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <Card>
          <CardContent className="flex items-start justify-between pt-5">
            <div>
              <p className="text-xs font-medium text-slate-400">Total Incidents</p>
              <p className="mt-2 text-3xl font-bold tracking-tight text-white">{totalIncidents}</p>
              <p className="mt-1 text-[11px] text-slate-400">
                {dataOrigin === "live_backend" ? "Live Supabase records" : "Mock demo dataset"}
              </p>
            </div>
            <div className="rounded-lg border border-cyan-500/30 bg-cyan-500/10 p-2.5 text-cyan-300">
              <Activity className="h-5 w-5" aria-hidden="true" />
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardContent className="flex items-start justify-between pt-5">
            <div>
              <p className="text-xs font-medium text-slate-400">Open & Investigating</p>
              <p className="mt-2 text-3xl font-bold tracking-tight text-amber-300">
                {openIncidentsCount}
              </p>
              <p className="mt-1 text-[11px] text-slate-400">Active operational triage queue</p>
            </div>
            <div className="rounded-lg border border-amber-500/30 bg-amber-500/10 p-2.5 text-amber-300">
              <Clock className="h-5 w-5" aria-hidden="true" />
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardContent className="flex items-start justify-between pt-5">
            <div>
              <p className="text-xs font-medium text-slate-400">Critical Incidents</p>
              <p className="mt-2 text-3xl font-bold tracking-tight text-rose-300">
                {criticalCount}
              </p>
              <p className="mt-1 text-[11px] text-slate-400">High-impact production outages</p>
            </div>
            <div className="rounded-lg border border-rose-500/35 bg-rose-500/15 p-2.5 text-rose-300">
              <AlertOctagon className="h-5 w-5" aria-hidden="true" />
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardContent className="flex items-start justify-between pt-5">
            <div>
              <p className="text-xs font-medium text-slate-400">Resolved & Retained</p>
              <p className="mt-2 text-3xl font-bold tracking-tight text-teal-300">
                {resolvedCount}
              </p>
              <p className="mt-1 text-[11px] text-slate-400">
                {metrics?.verified_memories_retained ?? allMemories.length} verified memories in
                Hindsight
              </p>
            </div>
            <div className="rounded-lg border border-teal-500/35 bg-teal-500/15 p-2.5 text-teal-300">
              <CheckCircle2 className="h-5 w-5" aria-hidden="true" />
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Charts Row */}
      <div className="grid gap-5 lg:grid-cols-2">
        <Card>
          <CardHeader className="flex-row items-center justify-between space-y-0">
            <div>
              <CardTitle>Incident Severity Distribution</CardTitle>
              <CardDescription>Classified incident counts across severity tiers</CardDescription>
            </div>
            <Badge variant={dataOrigin === "live_backend" ? "teal" : "amber"}>
              {dataOrigin === "live_backend" ? "Live" : "Mock"}
            </Badge>
          </CardHeader>
          <CardContent className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={severityChartData} margin={{ top: 10, right: 12, left: -18, bottom: 0 }}>
                <CartesianGrid stroke="#1C2A49" strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="name" stroke="#94A3B8" fontSize={12} tickLine={false} />
                <YAxis stroke="#94A3B8" fontSize={12} allowDecimals={false} tickLine={false} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "#0A101E",
                    borderColor: "#1C2A49",
                    borderRadius: "8px",
                    fontSize: "12px",
                    color: "#F1F5F9",
                  }}
                />
                <Bar dataKey="count" radius={[6, 6, 0, 0]}>
                  {severityChartData.map((entry) => (
                    <Cell key={entry.key} fill={SEVERITY_BAR_COLORS[entry.key]} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex-row items-center justify-between space-y-0">
            <div>
              <CardTitle>Agent Learning Activity</CardTitle>
              <CardDescription>
                Progression from raw incidents to verified Hindsight memories
              </CardDescription>
            </div>
            <Button size="sm" variant="teal" onClick={() => setActivePage("compare")}>
              <GitCompare className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Compare ON/OFF</span>
            </Button>
          </CardHeader>
          <CardContent className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart
                data={learningActivityData}
                margin={{ top: 10, right: 12, left: -18, bottom: 0 }}
              >
                <defs>
                  <linearGradient id="tealGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#14B8A6" stopOpacity={0.35} />
                    <stop offset="95%" stopColor="#14B8A6" stopOpacity={0} />
                  </linearGradient>
                  <linearGradient id="cyanGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#06B6D4" stopOpacity={0.25} />
                    <stop offset="95%" stopColor="#06B6D4" stopOpacity={0} />
                  </linearGradient>
                </defs>
                <CartesianGrid stroke="#1C2A49" strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="stage" stroke="#94A3B8" fontSize={12} tickLine={false} />
                <YAxis stroke="#94A3B8" fontSize={12} allowDecimals={false} tickLine={false} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "#0A101E",
                    borderColor: "#1C2A49",
                    borderRadius: "8px",
                    fontSize: "12px",
                    color: "#F1F5F9",
                  }}
                />
                <Area
                  type="monotone"
                  dataKey="incidents"
                  name="Incidents / Feedback"
                  stroke="#06B6D4"
                  fill="url(#cyanGrad)"
                  strokeWidth={2}
                />
                <Area
                  type="monotone"
                  dataKey="verifiedMemories"
                  name="Verified Memories"
                  stroke="#14B8A6"
                  fill="url(#tealGrad)"
                  strokeWidth={2}
                />
              </AreaChart>
            </ResponsiveContainer>
          </CardContent>
        </Card>
      </div>

      {/* Timeline + Recalled Memories + Recommendations */}
      <div className="grid gap-5 xl:grid-cols-3">
        <Card>
          <CardHeader>
            <CardTitle>Incident & Retention Timeline</CardTitle>
            <CardDescription>Recent operational events across services</CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {timelineEvents.length === 0 ? (
              <EmptyState
                icon={Clock}
                title="No incident events yet"
                description="Submit an incident to start populating the timeline."
              />
            ) : (
              timelineEvents.map((event) => (
                <button
                  key={event.id}
                  type="button"
                  onClick={() => {
                    if (event.incidentId) {
                      setSelectedIncidentId(event.incidentId);
                      setActivePage(event.type === "memory" ? "memory" : "analysis");
                    }
                  }}
                  className="flex w-full items-start gap-3 rounded-lg border border-navy-700/70 bg-navy-950/60 p-3 text-left transition-colors hover:border-cyan-500/40"
                >
                  <div className="mt-0.5">
                    {event.type === "memory" ? (
                      <Brain className="h-4 w-4 text-teal-400" aria-hidden="true" />
                    ) : (
                      <ShieldAlert className="h-4 w-4 text-cyan-400" aria-hidden="true" />
                    )}
                  </div>
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center justify-between gap-2">
                      <p className="truncate text-xs font-semibold text-slate-100">{event.title}</p>
                      {event.type === "incident" ? (
                        <SeverityBadge severity={event.severity} />
                      ) : (
                        <Badge variant="teal">RETAINED</Badge>
                      )}
                    </div>
                    <p className="mt-1 line-clamp-2 text-[11px] text-slate-400">{event.subtitle}</p>
                    <p className="mt-1.5 font-mono text-[10px] text-slate-500">
                      {formatTimestamp(event.timestamp)}
                    </p>
                  </div>
                </button>
              ))
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex-row items-center justify-between space-y-0">
            <div>
              <CardTitle>Recently Recalled / Retained Memories</CardTitle>
              <CardDescription>Verified outcomes ready for cross-session recall</CardDescription>
            </div>
            <Button size="sm" variant="ghost" onClick={() => setActivePage("memory")}>
              <span>Explore</span>
              <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
            </Button>
          </CardHeader>
          <CardContent className="space-y-3">
            {allMemories.length === 0 ? (
              <EmptyState
                icon={Brain}
                title="No retained memories yet"
                description="Submit verified engineer feedback to build persistent Hindsight intelligence."
              />
            ) : (
              allMemories.slice(0, 4).map((mem) => (
                <div
                  key={mem.memory_reference_id}
                  className="rounded-lg border border-teal-500/25 bg-navy-950/70 p-3"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-[11px] text-teal-300">
                      {mem.hindsight_document_id}
                    </span>
                    <Badge variant={mem.verified ? "teal" : "neutral"}>
                      {mem.verified ? "VERIFIED" : "UNVERIFIED"}
                    </Badge>
                  </div>
                  <p className="mt-1.5 text-xs font-medium text-slate-200">{mem.summary}</p>
                  {mem.failed_fixes && mem.failed_fixes.length > 0 ? (
                    <p className="mt-1.5 rounded bg-rose-500/10 px-2 py-1 text-[11px] text-rose-300">
                      Failed fix noted: {mem.failed_fixes[0]}
                    </p>
                  ) : null}
                  <div className="mt-2 flex items-center justify-between text-[10px] text-slate-500">
                    <span>{mem.service_name ?? "service"}</span>
                    <span className="font-mono">{formatTimestamp(mem.created_at)}</span>
                  </div>
                </div>
              ))
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex-row items-center justify-between space-y-0">
            <div>
              <CardTitle>Recent AI Recommendations</CardTitle>
              <CardDescription>Non-destructive steps requiring engineer verification</CardDescription>
            </div>
            <Button size="sm" variant="ghost" onClick={() => setActivePage("analysis")}>
              <span>Analyze</span>
              <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
            </Button>
          </CardHeader>
          <CardContent className="space-y-3">
            {recentRecommendations.length === 0 ? (
              <EmptyState
                icon={Sparkles}
                title="No AI analyses run yet"
                description="Open Incident Analysis or Memory ON/OFF Demo to run Groq + Hindsight triage."
                action={
                  <Button size="sm" onClick={() => setActivePage("analysis")}>
                    Run Analysis
                  </Button>
                }
              />
            ) : (
              recentRecommendations.map((rec, idx) => (
                <div
                  key={`${rec.incidentId}-${rec.step}-${idx}`}
                  className="rounded-lg border border-navy-700/70 bg-navy-950/60 p-3"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-mono text-[11px] text-cyan-300">
                      {rec.service} · #{shortId(rec.incidentId)}
                    </span>
                    <Badge
                      variant={rec.risk_level === "safe_read_only" ? "teal" : "amber"}
                    >
                      {rec.risk_level === "safe_read_only" ? "Read-Only" : "Needs Approval"}
                    </Badge>
                  </div>
                  <p className="mt-1.5 text-xs text-slate-200">{rec.action}</p>
                  <div className="mt-2 flex items-center justify-between text-[10px] text-slate-500">
                    <span>Source: {rec.source}</span>
                    <StatusBadge
                      status={
                        incidents.find((i) => i.incident_id === rec.incidentId)?.status ?? "open"
                      }
                    />
                  </div>
                </div>
              ))
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
