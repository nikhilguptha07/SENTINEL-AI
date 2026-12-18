import type { HTMLAttributes } from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/utils/cn";

const badgeVariants = cva(
  "inline-flex items-center gap-1.5 rounded-md border px-2 py-0.5 text-xs font-medium",
  {
    variants: {
      variant: {
        neutral: "border-[var(--border-subtle)] bg-surface-elevated/80 text-secondary",
        glass: "border-[var(--border-subtle)] bg-surface text-primary",
        holographic: "border-accent/35 bg-accent/10 text-accent-btn dark:text-accent",
        // Semantic status & severity badges ONLY
        cyan: "border-blue-500/35 bg-blue-500/10 text-blue-700 dark:text-blue-400",
        teal: "border-emerald-500/35 bg-emerald-500/10 text-emerald-700 dark:text-emerald-400",
        amber: "border-orange-500/35 bg-orange-500/10 text-orange-700 dark:text-orange-400",
        gold: "border-amber-500/35 bg-amber-500/10 text-amber-700 dark:text-amber-300",
        rose: "border-red-500/35 bg-red-500/10 text-red-700 dark:text-red-400",
        emerald: "border-emerald-500/35 bg-emerald-500/10 text-emerald-700 dark:text-emerald-400",
        indigo: "border-accent/35 bg-accent/10 text-accent-btn dark:text-accent",
      },
    },
    defaultVariants: {
      variant: "neutral",
    },
  },
);

export interface BadgeProps
  extends HTMLAttributes<HTMLSpanElement>,
    VariantProps<typeof badgeVariants> {}

export function Badge({ className, variant, ...props }: BadgeProps) {
  return <span className={cn(badgeVariants({ variant }), className)} {...props} />;
}
