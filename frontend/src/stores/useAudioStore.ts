import { create } from "zustand";
import { createJSONStorage, persist, type StateStorage } from "zustand/middleware";

const noopStorage: StateStorage = {
  getItem: () => null,
  setItem: () => {},
  removeItem: () => {},
};

interface AudioState {
  muted: boolean;
  volume: number;
  hasUserInteracted: boolean;
  setMuted: (muted: boolean) => void;
  toggleMute: () => void;
  setVolume: (volume: number) => void;
  unlockAudio: () => void;
}

export const useAudioStore = create<AudioState>()(
  persist(
    (set, get) => ({
      // Mandatory: muted by default until permitted user interaction
      muted: true,
      volume: 0.45,
      hasUserInteracted: false,
      setMuted: (muted) => set({ muted, hasUserInteracted: true }),
      toggleMute: () => set({ muted: !get().muted, hasUserInteracted: true }),
      setVolume: (volume) =>
        set({ volume: Math.max(0, Math.min(1, volume)), hasUserInteracted: true }),
      unlockAudio: () => set({ hasUserInteracted: true }),
    }),
    {
      name: "sentinel-audio-preference",
      storage: createJSONStorage(() =>
        typeof window !== "undefined" ? window.localStorage : noopStorage,
      ),
      partialize: (state) => ({ muted: state.muted, volume: state.volume }),
    },
  ),
);
