import type { ReactNode } from "react";
import { AlertTriangle, CheckCircle2, Info, ShieldAlert, X } from "lucide-react";
import { cn } from "@/utils/cn";

export type NotificationIntent = "info" | "success" | "warning" | "error";

export interface NotificationItem {
  id: string;
  intent: NotificationIntent;
  title: string;
  message: string;
  timestamp?: string;
}

const INTENT_STYLES: Record<NotificationIntent, string> = {
  info: "border-cyan-500/40",
  success: "border-teal-500/40",
  warning: "border-amber-500/45",
  error: "border-accent/55",
};

const INTENT_ICON_STYLE: Record<NotificationIntent, string> = {
  info: "text-cyan-700 dark:text-cyan-300 bg-cyan-500/15",
  success: "text-teal-700 dark:text-teal-300 bg-teal-500/15",
  warning: "text-amber-700 dark:text-amber-300 bg-amber-500/15",
  error: "text-accent bg-accent/15",
};

const INTENT_ICONS = {
  info: Info,
  success: CheckCircle2,
  warning: AlertTriangle,
  error: ShieldAlert,
};

interface NotificationToastProps {
  intent: NotificationIntent;
  title: string;
  message: string;
  timestamp?: string;
  onDismiss?: () => void;
  action?: ReactNode;
  className?: string;
}

export function NotificationToast({
  intent,
  title,
  message,
  timestamp,
  onDismiss,
  action,
  className,
}: NotificationToastProps) {
  const Icon = INTENT_ICONS[intent];

  return (
    <div
      role="status"
      className={cn(
        "glass-elevated flex items-start gap-3 rounded-xl p-3.5 text-xs",
        INTENT_STYLES[intent],
        className,
      )}
    >
      <div
        className={cn(
          "flex h-7 w-7 shrink-0 items-center justify-center rounded-lg",
          INTENT_ICON_STYLE[intent],
        )}
      >
        <Icon className="h-4 w-4" aria-hidden="true" />
      </div>

      <div className="min-w-0 flex-1 space-y-1">
        <div className="flex items-center justify-between gap-2">
          <p className="font-semibold text-primary">{title}</p>
          {timestamp ? (
            <span className="font-mono text-[10px] text-secondary">{timestamp}</span>
          ) : null}
        </div>
        <p className="leading-relaxed text-secondary">{message}</p>
        {action ? <div className="pt-1">{action}</div> : null}
      </div>

      {onDismiss ? (
        <button
          type="button"
          onClick={onDismiss}
          aria-label="Dismiss notification"
          className="rounded-md p-1 text-secondary transition-colors hover:bg-surface hover:text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/70"
        >
          <X className="h-3.5 w-3.5" />
        </button>
      ) : null}
    </div>
  );
}
