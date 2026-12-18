import type { ReactNode } from "react";
import { formatTimestamp } from "@/lib/utils";
import { cn } from "@/utils/cn";

export interface TimelineEntry {
  id: string;
  timestamp: string;
  title: string;
  subtitle: string;
  badge?: ReactNode;
  icon?: ReactNode;
  onClick?: () => void;
}

export function Timeline({ entries, className }: { entries: TimelineEntry[]; className?: string }) {
  return (
    <div className={cn("space-y-3", className)}>
      {entries.map((entry) => (
        <button
          key={entry.id}
          type="button"
          onClick={entry.onClick}
          className="flex w-full min-w-0 items-start gap-3 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-3 text-left transition-colors hover:border-[var(--border-strong)]"
        >
          {entry.icon ? <div className="mt-0.5 shrink-0">{entry.icon}</div> : null}
          <div className="min-w-0 flex-1">
            <div className="flex items-center justify-between gap-2">
              <p className="truncate text-xs font-semibold text-primary">{entry.title}</p>
              {entry.badge}
            </div>
            <p className="mt-1 line-clamp-2 text-[11px] text-secondary">{entry.subtitle}</p>
            <p className="mt-1.5 font-mono text-[10px] text-secondary/80">
              {formatTimestamp(entry.timestamp)}
            </p>
          </div>
        </button>
      ))}
    </div>
  );
}
