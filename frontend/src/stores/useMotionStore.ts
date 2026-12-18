import { create } from "zustand";
import { createJSONStorage, persist, type StateStorage } from "zustand/middleware";
import { prefersReducedMotion, supportsWebGL } from "@/utils/webgl";

const noopStorage: StateStorage = {
  getItem: () => null,
  setItem: () => {},
  removeItem: () => {},
};

export type MotionPreferenceMode = "system" | "reduced" | "full";
export type RenderQualityTier = "high" | "balanced" | "low";

export function detectRenderQuality(): RenderQualityTier {
  if (typeof window === "undefined") return "balanced";
  const isSmallViewport = window.innerWidth < 768;
  const cores = typeof navigator !== "undefined" ? navigator.hardwareConcurrency ?? 4 : 4;
  if (isSmallViewport || cores <= 2) return "low";
  if (window.innerWidth < 1366 || cores <= 4) return "balanced";
  return "high";
}

interface MotionStoreState {
  motionPreference: MotionPreferenceMode;
  qualityTier: RenderQualityTier;
  setMotionPreference: (mode: MotionPreferenceMode) => void;
  setQualityTier: (tier: RenderQualityTier) => void;
  shouldReduceMotion: () => boolean;
  canUseWebGL: () => boolean;
}

export const useMotionStore = create<MotionStoreState>()(
  persist(
    (set, get) => ({
      motionPreference: "system",
      qualityTier: detectRenderQuality(),
      setMotionPreference: (motionPreference) => set({ motionPreference }),
      setQualityTier: (qualityTier) => set({ qualityTier }),
      shouldReduceMotion: () => {
        const pref = get().motionPreference;
        if (pref === "reduced") return true;
        if (pref === "full") return false;
        return prefersReducedMotion();
      },
      canUseWebGL: () => supportsWebGL(),
    }),
    {
      name: "sentinel-motion-preference",
      storage: createJSONStorage(() =>
        typeof window !== "undefined" ? window.localStorage : noopStorage,
      ),
      partialize: (state) => ({
        motionPreference: state.motionPreference,
        qualityTier: state.qualityTier,
      }),
    },
  ),
);
