import { useId } from "react";
import { type BrandMarkSize, type BrandMarkVariantProps } from "@/components/shared/BrandMarkStatic";
import { cn } from "@/utils/cn";

const SIZE_CLASSES: Record<BrandMarkSize, string> = {
  sm: "h-9 w-9",
  md: "h-12 w-12",
  lg: "h-24 w-24",
  xl: "h-32 w-32",
};

/**
 * 2D SVG Animated SENTINEL AI emblem (also serves as reduced-motion & WebGL fallback):
 * futuristic angular S core emitting pulsing neural filaments into a protective shield.
 */
export function BrandMarkAnimated({
  size = "lg",
  showWordmark = false,
  className,
}: BrandMarkVariantProps) {
  const uid = useId().replace(/:/g, "");

  return (
    <span className={cn("inline-flex flex-col items-center gap-2.5", className)}>
      <span
        className={cn(
          "animate-sentinel-float relative inline-flex shrink-0 items-center justify-center",
          SIZE_CLASSES[size],
        )}
        aria-hidden="true"
      >
        <svg viewBox="0 0 120 120" className="h-full w-full overflow-visible">
          <defs>
            <linearGradient id={`shield-anim-${uid}`} x1="0%" y1="0%" x2="100%" y2="100%">
              <stop offset="0%" stopColor="var(--accent-primary)" stopOpacity="1" />
              <stop offset="65%" stopColor="var(--text-primary)" stopOpacity="0.45" />
              <stop offset="100%" stopColor="var(--accent-primary)" stopOpacity="0.9" />
            </linearGradient>
            <radialGradient id={`glow-anim-${uid}`} cx="50%" cy="50%" r="50%">
              <stop offset="0%" stopColor="var(--accent-primary)" stopOpacity="0.35" />
              <stop offset="60%" stopColor="var(--accent-primary)" stopOpacity="0.08" />
              <stop offset="100%" stopColor="var(--accent-primary)" stopOpacity="0" />
            </radialGradient>
          </defs>

          <circle cx="60" cy="60" r="56" fill={`url(#glow-anim-${uid})`} />

          {/* Orbital telemetry ring */}
          <g className="animate-neural-orbit">
            <circle
              cx="60"
              cy="60"
              r="52"
              fill="none"
              stroke="var(--accent-primary)"
              strokeOpacity="0.24"
              strokeWidth="1"
              strokeDasharray="4 6"
            />
            <circle cx="60" cy="8" r="2.2" fill="var(--accent-primary)" />
            <circle cx="112" cy="60" r="1.8" fill="var(--text-secondary)" />
            <circle cx="60" cy="112" r="2.2" fill="var(--accent-primary)" />
          </g>

          {/* Shield base + animated energy outline */}
          <path
            d="M60 14 L96 29 V58 C96 80 80 97 60 106 C40 97 24 80 24 58 V29 Z"
            fill="var(--bg-surface)"
            fillOpacity="0.82"
            stroke={`url(#shield-anim-${uid})`}
            strokeWidth="2.5"
          />
          <path
            d="M60 14 L96 29 V58 C96 80 80 97 60 106 C40 97 24 80 24 58 V29 Z"
            fill="none"
            stroke="var(--accent-primary)"
            strokeWidth="1.5"
            strokeDasharray="10 8"
            className="animate-shield-energy"
          />

          {/* Emerging neural filament streams from angular S core */}
          <path
            d="M60 36 L60 17 M75 43 L92 31 M45 77 L28 60 M60 84 L60 103 M44 43 L28 31 M76 77 L92 60"
            stroke="var(--accent-primary)"
            strokeOpacity="0.55"
            strokeWidth="1.25"
            strokeDasharray="2 3"
          />

          {/* Pulsing neural shield vertices */}
          <circle cx="60" cy="14" r="3" fill="var(--accent-primary)" className="animate-neural-pulse" />
          <circle cx="96" cy="29" r="2.6" fill="var(--accent-primary)" className="animate-neural-pulse" />
          <circle cx="24" cy="29" r="2.6" fill="var(--accent-primary)" className="animate-neural-pulse" />
          <circle cx="96" cy="58" r="2.2" fill="var(--text-primary)" className="animate-neural-pulse" />
          <circle cx="24" cy="58" r="2.2" fill="var(--text-primary)" className="animate-neural-pulse" />
          <circle cx="60" cy="106" r="3" fill="var(--accent-primary)" className="animate-neural-pulse" />

          {/* Angular futuristic S core */}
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
            strokeWidth="2.2"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
        </svg>
      </span>
      {showWordmark ? (
        <span className="font-wordmark text-sm font-bold tracking-[0.22em] text-primary">
          SENTINEL <span className="text-accent">AI</span>
        </span>
      ) : null}
    </span>
  );
}
