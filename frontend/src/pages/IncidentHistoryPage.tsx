import { useMemo, useState } from "react";
import { Activity, History, LayoutGrid, List, MessageSquarePlus, Search } from "lucide-react";
import { EmptyState } from "@/components/common/EmptyState";
import { SeverityBadge, StatusBadge } from "@/components/common/SeverityBadge";
import { IncidentCard } from "@/components/shared/IncidentCard";
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  Input,
  ResponsiveTable,
  Select,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui";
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
  const [viewMode, setViewMode] = useState<"table" | "cards">("table");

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
      <Card variant="elevated">
        <CardHeader className="flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <CardTitle>Incident History & Triage Ledger</CardTitle>
            <CardDescription>
              Filter historical and active incidents across services, environments, and resolution
              states
            </CardDescription>
          </div>

          <div className="flex gap-1.5">
            <Button
              size="sm"
              variant={viewMode === "table" ? "primary" : "glass"}
              onClick={() => setViewMode("table")}
            >
              <List className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Table</span>
            </Button>
            <Button
              size="sm"
              variant={viewMode === "cards" ? "primary" : "glass"}
              onClick={() => setViewMode("cards")}
            >
              <LayoutGrid className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Bento Cards</span>
            </Button>
          </div>
        </CardHeader>
        <CardContent className="grid gap-3 sm:grid-cols-4">
          <div className="relative sm:col-span-2">
            <Search
              className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-secondary"
              aria-hidden="true"
            />
            <Input
              id="history-search-input"
              name="historySearch"
              placeholder="Search by service, title, or incident ID..."
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              className="pl-9"
              aria-label="Search incidents"
            />
          </div>

          <Select
            id="history-status-select"
            name="historyStatus"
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
            id="history-severity-select"
            name="historySeverity"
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
      ) : viewMode === "cards" ? (
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {filtered.map((item) => (
            <IncidentCard
              key={item.incident_id}
              incident={item}
              onAnalyze={(id) => {
                setSelectedIncidentId(id);
                setActivePage("analysis");
              }}
              onFeedback={(id) => {
                setSelectedIncidentId(id);
                setActivePage("feedback");
              }}
            />
          ))}
        </div>
      ) : (
        <ResponsiveTable className="min-w-[760px]">
          <TableHeader>
            <TableRow>
              <TableHead>Incident</TableHead>
              <TableHead>Service / Env</TableHead>
              <TableHead>Severity</TableHead>
              <TableHead>Status</TableHead>
              <TableHead>Memories</TableHead>
              <TableHead>Updated</TableHead>
              <TableHead className="text-right">Actions</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {filtered.map((item) => {
              const detail = incidentDetails[item.incident_id];
              const memCount = (memoriesByIncident[item.incident_id] ?? []).length;
              return (
                <TableRow key={item.incident_id}>
                  <TableCell>
                    <p className="font-semibold text-primary">{item.title}</p>
                    <p className="mt-0.5 font-mono text-[11px] text-secondary">
                      #{shortId(item.incident_id)}
                      {detail?.latest_analysis ? " · Analyzed" : ""}
                    </p>
                  </TableCell>
                  <TableCell>
                    <span className="font-mono text-cyan-700 dark:text-cyan-300">
                      {item.service_name}
                    </span>
                    <span className="ml-1.5 text-secondary">({item.environment})</span>
                  </TableCell>
                  <TableCell>
                    <SeverityBadge severity={item.severity} />
                  </TableCell>
                  <TableCell>
                    <StatusBadge status={item.status} />
                  </TableCell>
                  <TableCell>
                    <Badge variant={memCount > 0 ? "teal" : "neutral"}>
                      {memCount} {memCount === 1 ? "ref" : "refs"}
                    </Badge>
                  </TableCell>
                  <TableCell className="font-mono text-[11px] text-secondary">
                    {formatTimestamp(item.updated_at)}
                  </TableCell>
                  <TableCell className="text-right">
                    <div className="inline-flex gap-2">
                      <Button
                        size="sm"
                        variant="glass"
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
                  </TableCell>
                </TableRow>
              );
            })}
          </TableBody>
        </ResponsiveTable>
      )}
    </div>
  );
}
