import type { HTMLAttributes } from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/utils/cn";

const cardVariants = cva("min-w-0 rounded-xl transition-colors duration-150", {
  variants: {
    variant: {
      glass: "border border-[var(--border-subtle)] bg-surface shadow-sm",
      elevated: "border border-[var(--border-strong)] bg-surface shadow-md",
      floating: "glass-floating",
      holographic: "border border-accent/35 bg-surface shadow-sm",
      default: "border border-[var(--border-subtle)] bg-surface",
    },
    interactive: {
      true: "hover:border-[var(--border-strong)]",
      false: "",
    },
  },
  defaultVariants: {
    variant: "glass",
    interactive: false,
  },
});

export interface CardProps
  extends HTMLAttributes<HTMLDivElement>,
    VariantProps<typeof cardVariants> {}

export function Card({ className, variant, interactive, ...props }: CardProps) {
  return <div className={cn(cardVariants({ variant, interactive }), className)} {...props} />;
}

export function CardHeader({ className, ...props }: HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      className={cn(
        "flex flex-col space-y-1 border-b border-[var(--border-subtle)] px-5 py-4",
        className,
      )}
      {...props}
    />
  );
}

export function CardTitle({ className, ...props }: HTMLAttributes<HTMLHeadingElement>) {
  return (
    <h3
      className={cn("font-display text-sm font-semibold text-primary", className)}
      {...props}
    />
  );
}

export function CardDescription({ className, ...props }: HTMLAttributes<HTMLParagraphElement>) {
  return <p className={cn("text-xs text-secondary", className)} {...props} />;
}

export function CardContent({ className, ...props }: HTMLAttributes<HTMLDivElement>) {
  return <div className={cn("p-5", className)} {...props} />;
}

export function CardFooter({ className, ...props }: HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      className={cn(
        "flex items-center justify-between gap-3 border-t border-[var(--border-subtle)] px-5 py-3.5",
        className,
      )}
      {...props}
    />
  );
}
