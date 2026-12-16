import type { ReactNode } from "react";
import { AlertTriangle, CheckCircle2, Info, ShieldAlert } from "lucide-react";
import { cn } from "@/lib/utils";

interface AlertProps {
  variant?: "info" | "warning" | "error" | "success";
  title?: string;
  children: ReactNode;
  className?: string;
}

const ALERT_STYLES = {
  info: "border-cyan-500/35 bg-cyan-500/10 text-cyan-100",
  warning: "border-amber-500/35 bg-amber-500/10 text-amber-100",
  error: "border-rose-500/40 bg-rose-500/10 text-rose-100",
  success: "border-teal-500/35 bg-teal-500/10 text-teal-100",
};

const ALERT_ICONS = {
  info: Info,
  warning: AlertTriangle,
  error: ShieldAlert,
  success: CheckCircle2,
};

export function Alert({ variant = "info", title, children, className }: AlertProps) {
  const Icon = ALERT_ICONS[variant];
  return (
    <div
      role="status"
      className={cn("flex items-start gap-3 rounded-lg border p-3.5 text-xs", ALERT_STYLES[variant], className)}
    >
      <Icon className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
      <div className="space-y-1">
        {title ? <p className="font-semibold text-white">{title}</p> : null}
        <div className="leading-relaxed opacity-90">{children}</div>
      </div>
    </div>
  );
}
