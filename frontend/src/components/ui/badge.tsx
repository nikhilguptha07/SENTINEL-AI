import type { HTMLAttributes } from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/lib/utils";

const badgeVariants = cva(
  "inline-flex items-center gap-1.5 rounded-md border px-2 py-0.5 text-xs font-medium tracking-wide",
  {
    variants: {
      variant: {
        neutral: "border-navy-700 bg-navy-800/80 text-slate-300",
        cyan: "border-cyan-500/35 bg-cyan-500/10 text-cyan-300",
        teal: "border-teal-500/35 bg-teal-500/10 text-teal-300",
        amber: "border-amber-500/35 bg-amber-500/10 text-amber-300",
        rose: "border-rose-500/40 bg-rose-500/15 text-rose-300",
        emerald: "border-emerald-500/35 bg-emerald-500/10 text-emerald-300",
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
