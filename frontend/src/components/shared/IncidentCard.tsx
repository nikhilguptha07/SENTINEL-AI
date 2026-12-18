import { Activity, MessageSquarePlus } from "lucide-react";
import { SeverityBadge, StatusBadge } from "@/components/common/SeverityBadge";
import { Button, Card, CardContent } from "@/components/ui";
import { formatTimestamp, shortId } from "@/lib/utils";
import type { IncidentSummaryItem } from "@/types/api";

interface IncidentCardProps {
  incident: IncidentSummaryItem;
  onAnalyze?: (incidentId: string) => void;
  onFeedback?: (incidentId: string) => void;
}

export function IncidentCard({ incident, onAnalyze, onFeedback }: IncidentCardProps) {
  return (
    <Card variant="glass" interactive className="min-w-0">
      <CardContent className="space-y-3 pt-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <SeverityBadge severity={incident.severity} />
            <StatusBadge status={incident.status} />
          </div>
          <span className="font-mono text-[11px] text-secondary">#{shortId(incident.incident_id)}</span>
        </div>

        <div>
          <h4 className="font-display text-sm font-semibold text-primary">{incident.title}</h4>
          <p className="mt-1 font-mono text-xs text-secondary">
            {incident.service_name} · {incident.environment}
          </p>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-2 border-t border-[var(--border-subtle)] pt-3">
          <span className="font-mono text-[10px] text-secondary">
            {formatTimestamp(incident.updated_at)}
          </span>
          <div className="flex gap-2">
            {onAnalyze ? (
              <Button size="sm" variant="glass" onClick={() => onAnalyze(incident.incident_id)}>
                <Activity className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Analyze</span>
              </Button>
            ) : null}
            {onFeedback ? (
              <Button size="sm" variant="outline" onClick={() => onFeedback(incident.incident_id)}>
                <MessageSquarePlus className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Feedback</span>
              </Button>
            ) : null}
          </div>
        </div>
      </CardContent>
    </Card>
  );
}
