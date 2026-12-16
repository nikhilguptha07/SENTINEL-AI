import { BrandMarkAnimated } from "@/components/shared/BrandMarkAnimated";
import { cn } from "@/utils/cn";

export function SceneLoader({
  label = "Initializing 3D Scene...",
  className,
}: {
  label?: string;
  className?: string;
}) {
  return (
    <div
      className={cn(
        "glass-panel flex min-h-[260px] flex-col items-center justify-center rounded-2xl p-6 text-center",
        className,
      )}
      role="status"
      aria-live="polite"
    >
      <BrandMarkAnimated size="md" />
      <p className="mt-4 font-display text-xs font-semibold tracking-wider text-primary">
        SENTINEL ENGINE
      </p>
      <p className="mt-1 font-mono text-[11px] text-secondary">{label}</p>
    </div>
  );
}
