import { Cpu, Sparkles } from "lucide-react";
import { Select } from "@/components/ui/select";
import {
  type MotionPreferenceMode,
  type RenderQualityTier,
  useMotionStore,
} from "@/stores/useMotionStore";

export function MotionPreferences() {
  const motionPreference = useMotionStore((state) => state.motionPreference);
  const qualityTier = useMotionStore((state) => state.qualityTier);
  const setMotionPreference = useMotionStore((state) => state.setMotionPreference);
  const setQualityTier = useMotionStore((state) => state.setQualityTier);

  return (
    <div className="grid gap-3 sm:grid-cols-2">
      <div className="space-y-1.5">
        <label
          htmlFor="motion-preference-select"
          className="flex items-center gap-1.5 text-xs font-medium text-secondary"
        >
          <Sparkles className="h-3.5 w-3.5 text-accent" aria-hidden="true" />
          <span>Motion & 3D Accessibility</span>
        </label>
        <Select
          id="motion-preference-select"
          value={motionPreference}
          onChange={(e) => setMotionPreference(e.target.value as MotionPreferenceMode)}
        >
          <option value="system">System Preference (Auto)</option>
          <option value="full">Full 3D & Animations</option>
          <option value="reduced">Reduced Motion (2D Accessible Mode)</option>
        </Select>
      </div>

      <div className="space-y-1.5">
        <label
          htmlFor="render-quality-select"
          className="flex items-center gap-1.5 text-xs font-medium text-secondary"
        >
          <Cpu className="h-3.5 w-3.5 text-accent" aria-hidden="true" />
          <span>3D Render Quality</span>
        </label>
        <Select
          id="render-quality-select"
          value={qualityTier}
          onChange={(e) => setQualityTier(e.target.value as RenderQualityTier)}
        >
          <option value="high">High (Full Particle Density)</option>
          <option value="balanced">Balanced (Laptop Optimized)</option>
          <option value="low">Low (Battery / Mobile Optimized)</option>
        </Select>
      </div>
    </div>
  );
}
