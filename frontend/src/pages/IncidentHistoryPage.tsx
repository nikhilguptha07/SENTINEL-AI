import { useMemo, useState } from "react";
import { Activity, History, MessageSquarePlus, Search } from "lucide-react";
import { EmptyState } from "@/components/common/EmptyState";
import { SeverityBadge, StatusBadge } from "@/components/common/SeverityBadge";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { useSentinelStore } from "@/hooks/useSentinelStore";
import { formatTimestamp, shortId } from "@/lib/utils";
import type { IncidentStatus, Severity } from "@/types/api";

export function IncidentHistoryPage() {
  const {
    incidents,
    incidentDetails,
    memoriesByIncident,
    setSelectedIncidentId,
    setActivePage,
  } = useSentinelStore();

  const [query, setQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState<"all" | IncidentStatus>("all");
  const [severityFilter, setSeverityFilter] = useState<"all" | Severity>("all");

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return incidents.filter((item) => {
      if (statusFilter !== "all" && item.status !== statusFilter) return false;
      if (severityFilter !== "all" && item.severity !== severityFilter) return false;
      if (!q) return true;
      return (
        item.title.toLowerCase().includes(q) ||
        item.service_name.toLowerCase().includes(q) ||
        item.incident_id.toLowerCase().includes(q)
      );
    });
  }, [incidents, query, severityFilter, statusFilter]);

  return (
    <div className="space-y-5">
      <Card>
        <CardHeader>
          <CardTitle>Incident History & Triage Ledger</CardTitle>
          <CardDescription>
            Filter historical and active incidents across services, environments, and resolution
            states
          </CardDescription>
        </CardHeader>
        <CardContent className="grid gap-3 sm:grid-cols-4">
          <div className="relative sm:col-span-2">
            <Search
              className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-500"
              aria-hidden="true"
            />
            <Input
              placeholder="Search by service, title, or incident ID..."
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              className="pl-9"
              aria-label="Search incidents"
            />
          </div>

          <Select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value as "all" | IncidentStatus)}
            aria-label="Filter by status"
          >
            <option value="all">All Statuses</option>
            <option value="open">open</option>
            <option value="investigating">investigating</option>
            <option value="resolved">resolved</option>
          </Select>

          <Select
            value={severityFilter}
            onChange={(e) => setSeverityFilter(e.target.value as "all" | Severity)}
            aria-label="Filter by severity"
          >
            <option value="all">All Severities</option>
            <option value="critical">critical</option>
            <option value="high">high</option>
            <option value="medium">medium</option>
            <option value="low">low</option>
          </Select>
        </CardContent>
      </Card>

      {filtered.length === 0 ? (
        <EmptyState
          icon={History}
          title="No matching incidents found"
          description="Try clearing search filters or submit a new incident."
        />
      ) : (
        <Card>
          <CardContent className="overflow-x-auto p-0">
            <table className="w-full min-w-[760px] text-left text-xs">
              <thead className="border-b border-navy-700/80 bg-navy-950/70 text-[11px] uppercase tracking-wider text-slate-400">
                <tr>
                  <th className="px-4 py-3">Incident</th>
                  <th className="px-4 py-3">Service / Env</th>
                  <th className="px-4 py-3">Severity</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3">Memories</th>
                  <th className="px-4 py-3">Updated</th>
                  <th className="px-4 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-navy-700/60">
                {filtered.map((item) => {
                  const detail = incidentDetails[item.incident_id];
                  const memCount = (memoriesByIncident[item.incident_id] ?? []).length;
                  return (
                    <tr key={item.incident_id} className="hover:bg-navy-800/40">
                      <td className="px-4 py-3.5">
                        <p className="font-semibold text-slate-100">{item.title}</p>
                        <p className="mt-0.5 font-mono text-[11px] text-slate-500">
                          #{shortId(item.incident_id)}
                          {detail?.latest_analysis ? " · Analyzed" : ""}
                        </p>
                      </td>
                      <td className="px-4 py-3.5">
                        <span className="font-mono text-cyan-300">{item.service_name}</span>
                        <span className="ml-1.5 text-slate-400">({item.environment})</span>
                      </td>
                      <td className="px-4 py-3.5">
                        <SeverityBadge severity={item.severity} />
                      </td>
                      <td className="px-4 py-3.5">
                        <StatusBadge status={item.status} />
                      </td>
                      <td className="px-4 py-3.5">
                        <Badge variant={memCount > 0 ? "teal" : "neutral"}>
                          {memCount} {memCount === 1 ? "ref" : "refs"}
                        </Badge>
                      </td>
                      <td className="px-4 py-3.5 font-mono text-[11px] text-slate-400">
                        {formatTimestamp(item.updated_at)}
                      </td>
                      <td className="px-4 py-3.5 text-right">
                        <div className="inline-flex gap-2">
                          <Button
                            size="sm"
                            variant="outline"
                            onClick={() => {
                              setSelectedIncidentId(item.incident_id);
                              setActivePage("analysis");
                            }}
                          >
                            <Activity className="h-3.5 w-3.5" aria-hidden="true" />
                            <span>Analyze</span>
                          </Button>
                          <Button
                            size="sm"
                            variant="ghost"
                            onClick={() => {
                              setSelectedIncidentId(item.incident_id);
                              setActivePage("feedback");
                            }}
                          >
                            <MessageSquarePlus className="h-3.5 w-3.5" aria-hidden="true" />
                            <span>Feedback</span>
                          </Button>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </CardContent>
        </Card>
      )}
    </div>
  );
}
