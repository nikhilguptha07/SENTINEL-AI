import type { ReactNode } from "react";
import { cn } from "@/utils/cn";

export function FloatingGlassNav({
  left,
  center,
  right,
  className,
}: {
  left: ReactNode;
  center?: ReactNode;
  right?: ReactNode;
  className?: string;
}) {
  return (
    <nav
      aria-label="Glass Navigation Bar"
      className={cn(
        "glass-floating flex flex-wrap items-center justify-between gap-3 rounded-2xl px-4 py-3 sm:px-6",
        className,
      )}
    >
      <div className="flex items-center gap-3">{left}</div>
      {center ? <div className="flex flex-wrap items-center gap-1.5">{center}</div> : null}
      {right ? <div className="flex flex-wrap items-center gap-2.5">{right}</div> : null}
    </nav>
  );
}

export function GlassNavPill({
  active = false,
  onClick,
  children,
  className,
}: {
  active?: boolean;
  onClick?: () => void;
  children: ReactNode;
  className?: string;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={cn(
        "inline-flex items-center gap-2 rounded-xl border px-3 py-1.5 text-xs font-medium transition-all focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/70",
        active
          ? "border-accent/45 bg-accent/15 text-primary shadow-sm"
          : "border-transparent text-secondary hover:border-[var(--border-subtle)] hover:bg-surface/70 hover:text-primary",
        className,
      )}
    >
      {children}
    </button>
  );
}

export function GlassTabs<T extends string>({
  tabs,
  value,
  onChange,
  className,
}: {
  tabs: Array<{ id: T; label: string }>;
  value: T;
  onChange: (value: T) => void;
  className?: string;
}) {
  return (
    <div
      role="tablist"
      className={cn(
        "glass-panel inline-flex flex-wrap gap-1 rounded-xl p-1",
        className,
      )}
    >
      {tabs.map((tab) => {
        const selected = tab.id === value;
        return (
          <button
            key={tab.id}
            type="button"
            role="tab"
            aria-selected={selected}
            onClick={() => onChange(tab.id)}
            className={cn(
              "rounded-lg px-3 py-1.5 text-xs font-medium transition-all focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/70",
              selected
                ? "bg-accent text-white shadow-sm"
                : "text-secondary hover:bg-surface-elevated/70 hover:text-primary",
            )}
          >
            {tab.label}
          </button>
        );
      })}
    </div>
  );
}
