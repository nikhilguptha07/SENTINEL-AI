import {
  AlertOctagon,
  AlertTriangle,
  CheckCircle2,
  Clock,
  Info,
  Search,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import type { IncidentStatus, Severity } from "@/types/api";

const SEVERITY_META: Record<
  Severity,
  { label: string; variant: "rose" | "amber" | "cyan" | "emerald"; Icon: typeof AlertOctagon }
> = {
  critical: { label: "CRITICAL", variant: "rose", Icon: AlertOctagon },
  high: { label: "HIGH", variant: "amber", Icon: AlertTriangle },
  medium: { label: "MEDIUM", variant: "cyan", Icon: Info },
  low: { label: "LOW", variant: "emerald", Icon: CheckCircle2 },
};

const STATUS_META: Record<
  IncidentStatus,
  { label: string; variant: "rose" | "amber" | "teal"; Icon: typeof Clock }
> = {
  open: { label: "OPEN", variant: "rose", Icon: Clock },
  investigating: { label: "INVESTIGATING", variant: "amber", Icon: Search },
  resolved: { label: "RESOLVED", variant: "teal", Icon: CheckCircle2 },
};

export function SeverityBadge({ severity }: { severity: Severity }) {
  const { label, variant, Icon } = SEVERITY_META[severity] ?? SEVERITY_META.medium;
  return (
    <Badge variant={variant} aria-label={`Severity: ${label}`}>
      <Icon className="h-3 w-3" aria-hidden="true" />
      <span>{label}</span>
    </Badge>
  );
}

export function StatusBadge({ status }: { status: IncidentStatus }) {
  const { label, variant, Icon } = STATUS_META[status] ?? STATUS_META.open;
  return (
    <Badge variant={variant} aria-label={`Status: ${label}`}>
      <Icon className="h-3 w-3" aria-hidden="true" />
      <span>{label}</span>
    </Badge>
  );
}
