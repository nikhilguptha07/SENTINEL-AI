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
  info: "border-accent/40 bg-accent/10 text-indigo-950 dark:text-indigo-100",
  warning: "border-amber-500/40 bg-amber-500/10 text-amber-900 dark:text-amber-100",
  error: "border-rose-500/45 bg-rose-500/10 text-rose-900 dark:text-rose-100",
  success: "border-emerald-500/40 bg-emerald-500/10 text-emerald-900 dark:text-emerald-100",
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
      className={cn(
        "flex items-start gap-3 rounded-lg border p-3.5 text-xs",
        ALERT_STYLES[variant],
        className,
      )}
    >
      <Icon className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
      <div className="space-y-1">
        {title ? <p className="font-semibold text-primary">{title}</p> : null}
        <div className="leading-relaxed opacity-90">{children}</div>
      </div>
    </div>
  );
}
