import { lazy, Suspense } from "react";
import { AdaptiveCanvas } from "@/components/shared/AdaptiveCanvas";
import { BrandMarkAnimated } from "@/components/shared/BrandMarkAnimated";
import { type BrandMarkSize, BrandMarkStatic } from "@/components/shared/BrandMarkStatic";
import { cn } from "@/utils/cn";

const SentinelShieldLogo3D = lazy(() =>
  import("@/animations/logo/SentinelShieldLogo3D").then((m) => ({
    default: m.SentinelShieldLogo3D,
  })),
);

interface AnimatedBrandMark3DProps {
  size?: "md" | "lg" | "xl";
  progress?: number;
  loop?: boolean;
  showWordmark?: boolean;
  className?: string;
}

const CANVAS_SIZE_MAP: Record<"md" | "lg" | "xl", string> = {
  md: "h-28 w-28",
  lg: "h-44 w-44",
  xl: "h-56 w-56",
};

/**
 * Full 3D particle-to-shield SENTINEL AI emblem powered by Three.js + React Three Fiber,
 * falling back seamlessly to the SVG BrandMarkAnimated when WebGL or reduced-motion applies.
 */
export function AnimatedBrandMark({
  size = "lg",
  progress,
  loop = true,
  showWordmark = true,
  className,
}: AnimatedBrandMark3DProps) {
  const fallback = (
    <div className={cn("flex items-center justify-center", CANVAS_SIZE_MAP[size])}>
      <BrandMarkAnimated size={size} showWordmark={false} />
    </div>
  );

  return (
    <div className={cn("inline-flex flex-col items-center justify-center", className)}>
      <div className={cn("relative", CANVAS_SIZE_MAP[size])}>
        <AdaptiveCanvas
          fallback={fallback}
          cameraPosition={[0, 0, 4.35]}
          fov={42}
          ariaLabel="SENTINEL AI 3D Neural Particle Shield Emblem"
          loadingLabel="Assembling neural shield..."
        >
          <Suspense fallback={null}>
            <SentinelShieldLogo3D progress={progress} loop={loop} />
          </Suspense>
        </AdaptiveCanvas>
      </div>
      {showWordmark ? (
        <div className="mt-1 text-center">
          <p className="font-display text-sm font-bold tracking-[0.26em] text-primary">
            SENTINEL <span className="text-accent">AI</span>
          </p>
          <p className="mt-0.5 text-[11px] text-secondary">From Incident to Intelligence.</p>
        </div>
      ) : null}
    </div>
  );
}

export { BrandMarkStatic };
export type { BrandMarkSize };
