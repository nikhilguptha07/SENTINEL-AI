import { cn } from "@/utils/cn";

export function Skeleton({ className }: { className?: string }) {
  return (
    <div
      aria-hidden="true"
      className={cn(
        "animate-pulse rounded-xl border border-[var(--border-subtle)] bg-surface-elevated/70",
        className,
      )}
    />
  );
}
