import { cn } from "@/utils/cn";

type StatusTone = "online" | "warning" | "critical" | "offline" | "learning";

const TONE_MAP: Record<StatusTone, { dot: string; text: string }> = {
  online: { dot: "bg-emerald-500", text: "text-emerald-600 dark:text-emerald-400" },
  learning: { dot: "bg-accent", text: "text-accent-btn dark:text-accent" },
  warning: { dot: "bg-amber-500", text: "text-amber-600 dark:text-amber-400" },
  critical: { dot: "bg-rose-500", text: "text-rose-600 dark:text-rose-400" },
  offline: { dot: "bg-muted", text: "text-secondary" },
};

export function StatusIndicator({
  tone = "online",
  label,
  pulse = true,
  className,
}: {
  tone?: StatusTone;
  label: string;
  pulse?: boolean;
  className?: string;
}) {
  const styles = TONE_MAP[tone];
  return (
    <span className={cn("inline-flex items-center gap-2 text-xs font-medium", styles.text, className)}>
      <span className="relative flex h-2 w-2">
        {pulse ? (
          <span
            className={cn(
              "absolute inline-flex h-full w-full animate-ping rounded-full opacity-70",
              styles.dot,
            )}
          />
        ) : null}
        <span className={cn("relative inline-flex h-2 w-2 rounded-full", styles.dot)} />
      </span>
      <span>{label}</span>
    </span>
  );
}
