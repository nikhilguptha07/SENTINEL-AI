import type { ReactNode } from "react";
import { cn } from "@/utils/cn";

interface FormFieldProps {
  htmlFor: string;
  label: string;
  hint?: string;
  error?: string;
  required?: boolean;
  children: ReactNode;
  className?: string;
}

export function FormField({
  htmlFor,
  label,
  hint,
  error,
  required,
  children,
  className,
}: FormFieldProps) {
  return (
    <div className={cn("space-y-1.5", className)}>
      <label htmlFor={htmlFor} className="flex items-center gap-1 text-xs font-medium text-secondary">
        <span>{label}</span>
        {required ? <span className="text-accent" aria-hidden="true">*</span> : null}
      </label>
      {children}
      {error ? (
        <p role="alert" className="text-[11px] font-medium text-accent">
          {error}
        </p>
      ) : hint ? (
        <p className="text-[11px] text-secondary/80">{hint}</p>
      ) : null}
    </div>
  );
}
