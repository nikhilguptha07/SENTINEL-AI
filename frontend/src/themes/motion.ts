/**
 * Shared Motion & Deterministic Animation Constants for SENTINEL AI (Midnight Intelligence V3).
 */
export const MOTION_EASING = {
  standard: "cubic-bezier(0.22, 1, 0.36, 1)",
  entrance: "cubic-bezier(0.16, 1, 0.3, 1)",
  sharp: "cubic-bezier(0.4, 0, 0.2, 1)",
  gsapDock: "power3.inOut",
} as const;

export const MOTION_DURATION_MS = {
  instant: 120,
  fast: 180,
  normal: 260,
  slow: 420,
} as const;

export const STORY_TIMELINE_SPEC = {
  totalDurationSec: 13.5,
  completedHoldMs: 650,
  dockDurationSec: 1.2,
  replayDurationSec: 0.72,
  logoFormationSec: 3.4,
  seed: 20260401,
} as const;

export const INTERACTIVE_SURFACE_CLASSES =
  "transition-all duration-200 ease-out hover:-translate-y-0.5 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/70";
