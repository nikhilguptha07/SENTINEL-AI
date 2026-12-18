import type { ButtonHTMLAttributes } from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { Loader2 } from "lucide-react";
import { cn } from "@/lib/utils";

const buttonVariants = cva(
  "inline-flex items-center justify-center gap-2 rounded-lg text-sm font-medium transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/70 focus-visible:ring-offset-2 focus-visible:ring-offset-canvas disabled:pointer-events-none disabled:opacity-50",
  {
    variants: {
      variant: {
        primary:
          "bg-[#4F46E5] text-white font-semibold hover:bg-[#4338CA] shadow-sm",
        glass:
          "border border-[var(--border-subtle)] bg-surface text-primary hover:border-[var(--border-strong)] hover:bg-surface-elevated",
        holographic:
          "border border-accent/35 bg-surface text-primary font-medium hover:border-accent/60 hover:bg-surface-elevated",
        secondary:
          "bg-surface text-primary border border-[var(--border-strong)] hover:bg-surface-elevated",
        outline:
          "border border-[var(--border-strong)] bg-transparent text-primary hover:bg-surface",
        ghost: "text-secondary hover:bg-surface-elevated/70 hover:text-primary",
        teal: "border border-emerald-500/35 bg-emerald-500/10 text-emerald-700 hover:bg-emerald-500/20 dark:text-emerald-300",
        intel: "border border-accent/35 bg-accent/10 text-accent-btn hover:bg-accent/20 dark:text-accent",
        danger:
          "border border-red-500/35 bg-red-500/10 text-red-700 hover:bg-red-500/20 dark:text-red-400",
      },
      size: {
        sm: "h-8 px-3 text-xs",
        md: "h-9 px-4",
        lg: "h-10 px-5",
      },
    },
    defaultVariants: {
      variant: "primary",
      size: "md",
    },
  },
);

export interface ButtonProps
  extends ButtonHTMLAttributes<HTMLButtonElement>,
    VariantProps<typeof buttonVariants> {
  loading?: boolean;
}

export function Button({
  className,
  variant,
  size,
  loading = false,
  disabled,
  children,
  ...props
}: ButtonProps) {
  return (
    <button
      className={cn(buttonVariants({ variant, size }), className)}
      disabled={disabled || loading}
      aria-busy={loading || undefined}
      {...props}
    >
      {loading ? <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" /> : null}
      {children}
    </button>
  );
}
