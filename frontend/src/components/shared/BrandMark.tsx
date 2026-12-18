import { BrandMarkAnimated } from "@/components/shared/BrandMarkAnimated";
import { type BrandMarkSize, BrandMarkStatic } from "@/components/shared/BrandMarkStatic";

export { BrandMarkAnimated, BrandMarkStatic };
export type { BrandMarkSize };

interface BrandMarkProps {
  size?: BrandMarkSize;
  variant?: "static" | "animated";
  className?: string;
}

/**
 * Reusable SENTINEL AI emblem wrapper.
 * Automatically picks `static` for compact navigation marks (`sm`/`md`) and `animated`
 * for hero/showcase emblems (`lg`/`xl`) unless overridden via `variant`.
 */
export function BrandMark({ size = "sm", variant, className }: BrandMarkProps) {
  const resolvedVariant = variant ?? (size === "lg" || size === "xl" ? "animated" : "static");
  if (resolvedVariant === "animated") {
    return <BrandMarkAnimated size={size} className={className} />;
  }
  return <BrandMarkStatic size={size} className={className} />;
}
