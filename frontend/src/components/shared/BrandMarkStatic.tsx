import { useId } from "react";
import { cn } from "@/utils/cn";

export type BrandMarkSize = "sm" | "md" | "lg" | "xl";

const SIZE_CLASSES: Record<BrandMarkSize, string> = {
  sm: "h-9 w-9",
  md: "h-12 w-12",
  lg: "h-24 w-24",
  xl: "h-32 w-32",
};

export interface BrandMarkVariantProps {
  size?: BrandMarkSize;
  variantType?: "navbar" | "sidebar" | "emblem";
  showWordmark?: boolean;
  className?: string;
}

/**
 * Static reusable SENTINEL AI emblem:
 * distinctive futuristic angular S monogram inside a neural particle shield.
 * Automatically adapts to dark and light CSS theme tokens.
 */
export function BrandMarkStatic({
  size = "sm",
  variantType = "emblem",
  showWordmark = false,
  className,
}: BrandMarkVariantProps) {
  const uid = useId().replace(/:/g, "");
  const resolvedSize =
    variantType === "navbar" ? "sm" : variantType === "sidebar" ? "sm" : size;

  const emblem = (
    <span
      className={cn(
        "relative inline-flex shrink-0 items-center justify-center",
        SIZE_CLASSES[resolvedSize],
        !showWordmark && className,
      )}
      aria-hidden="true"
    >
      <svg viewBox="0 0 120 120" className="h-full w-full overflow-visible">
        <defs>
          <linearGradient id={`shield-static-${uid}`} x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stopColor="var(--accent-primary)" stopOpacity="0.96" />
            <stop offset="100%" stopColor="var(--text-primary)" stopOpacity="0.38" />
          </linearGradient>
          <radialGradient id={`glow-static-${uid}`} cx="50%" cy="50%" r="50%">
            <stop offset="0%" stopColor="var(--accent-primary)" stopOpacity="0.24" />
            <stop offset="100%" stopColor="var(--accent-primary)" stopOpacity="0" />
          </radialGradient>
        </defs>

        <circle cx="60" cy="60" r="52" fill={`url(#glow-static-${uid})`} />

        {/* Outer faceted neural shield */}
        <path
          d="M60 12 L98 28 V58 C98 81 81 99 60 108 C39 99 22 81 22 58 V28 Z"
          fill="var(--bg-surface)"
          fillOpacity="0.9"
          stroke={`url(#shield-static-${uid})`}
          strokeWidth="2.5"
        />

        {/* Neural perimeter nodes */}
        <circle cx="60" cy="12" r="2.8" fill="var(--accent-primary)" />
        <circle cx="98" cy="28" r="2.5" fill="var(--accent-primary)" />
        <circle cx="22" cy="28" r="2.5" fill="var(--accent-primary)" />
        <circle cx="98" cy="58" r="2.2" fill="var(--text-secondary)" />
        <circle cx="22" cy="58" r="2.2" fill="var(--text-secondary)" />
        <circle cx="60" cy="108" r="2.8" fill="var(--accent-primary)" />

        {/* Particle emission links */}
        <path
          d="M60 36 L60 16 M74 44 L94 31 M46 76 L26 60 M60 84 L60 104"
          stroke="var(--accent-primary)"
          strokeOpacity="0.42"
          strokeWidth="1.2"
          strokeDasharray="2 3"
        />

        {/* Angular futuristic S monogram */}
        <path
          d="M74 40 H50 L41 49 L46 57 L74 63 L79 71 L70 80 H46"
          fill="none"
          stroke="var(--text-primary)"
          strokeWidth="5.6"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
        <path
          d="M74 40 H50 L41 49 L46 57 L74 63 L79 71 L70 80 H46"
          fill="none"
          stroke="var(--accent-primary)"
          strokeWidth="2"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
      </svg>
    </span>
  );

  if (!showWordmark) return emblem;

  return (
    <span className={cn("inline-flex min-w-0 items-center gap-2.5", className)}>
      {emblem}
      <span className="min-w-0">
        <span className="block whitespace-nowrap font-wordmark text-sm font-bold tracking-wider text-primary">
          SENTINEL <span className="text-accent">AI</span>
        </span>
        <span
          className={cn(
            "text-[10px] font-medium text-secondary",
            variantType === "navbar" ? "hidden sm:block" : "block",
          )}
        >
          From Incident to Intelligence
        </span>
      </span>
    </span>
  );
}
