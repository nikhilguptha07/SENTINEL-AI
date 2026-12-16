import type { ButtonHTMLAttributes } from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/lib/utils";

const buttonVariants = cva(
  "inline-flex items-center justify-center gap-2 rounded-lg text-sm font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-400/70 focus-visible:ring-offset-2 focus-visible:ring-offset-navy-950 disabled:pointer-events-none disabled:opacity-50",
  {
    variants: {
      variant: {
        primary:
          "bg-cyan-500 text-slate-950 font-semibold hover:bg-cyan-400 shadow-sm shadow-cyan-950/50",
        secondary:
          "bg-navy-800 text-slate-100 border border-navy-700 hover:bg-navy-700/80 hover:border-slate-600",
        outline:
          "border border-navy-700 bg-transparent text-slate-200 hover:bg-navy-800/70 hover:text-white",
        ghost: "text-slate-300 hover:bg-navy-800/70 hover:text-white",
        teal: "bg-teal-500/15 text-teal-300 border border-teal-500/35 hover:bg-teal-500/25",
        danger:
          "bg-rose-500/15 text-rose-300 border border-rose-500/35 hover:bg-rose-500/25",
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
    VariantProps<typeof buttonVariants> {}

export function Button({ className, variant, size, ...props }: ButtonProps) {
  return <button className={cn(buttonVariants({ variant, size }), className)} {...props} />;
}
