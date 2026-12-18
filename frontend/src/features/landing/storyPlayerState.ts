export type StoryPlayerState =
  | "loading"
  | "fullscreen-playing"
  | "story-completed"
  | "docking"
  | "docked"
  | "replaying"
  | "closed";

export type StoryPlayerEvent =
  | "READY"
  | "FINISH_STORY"
  | "BEGIN_DOCK"
  | "FINISH_DOCK"
  | "SKIP"
  | "REPLAY"
  | "CLOSE";

export interface StoryChapter {
  id: number;
  index: number;
  title: string;
  caption: string;
  startSec: number;
  endSec: number;
}

export const STORY_CHAPTERS: StoryChapter[] = [
  {
    id: 1,
    index: 1,
    title: "Routine Triage",
    caption: "Engineer monitors edge telemetry on a Titanium workstation.",
    startSec: 0,
    endSec: 3.0,
  },
  {
    id: 2,
    index: 2,
    title: "Suspicious Prompt",
    caption: "An unverified Admin SSO notification prompts interaction and triggers a simulated replay anomaly.",
    startSec: 3.0,
    endSec: 5.5,
  },
  {
    id: 3,
    index: 3,
    title: "Spatial Investigation",
    caption: "Camera enters the workstation display into live incident timeline and affected auth-edge evidence.",
    startSec: 5.5,
    endSec: 8.0,
  },
  {
    id: 4,
    index: 4,
    title: "Hindsight Memory Recall",
    caption: "Verified precedent mem_sim_101 surfaces alongside failed-fix warning mem_sim_102.",
    startSec: 8.0,
    endSec: 11.0,
  },
  {
    id: 5,
    index: 5,
    title: "Intelligence Captured",
    caption: "Simulated token revocation restores protection — From Incident to Intelligence.",
    startSec: 11.0,
    endSec: 12.5,
  },
];

export const STORY_DURATION_SEC = 12.5;

export function resolveInitialPlayerState(
  reducedMotion = false,
  webglReady = true,
): StoryPlayerState {
  if (reducedMotion || !webglReady) return "docked";
  return "loading";
}

export function isFullscreenPlayerState(state: StoryPlayerState): boolean {
  return (
    state === "loading" ||
    state === "fullscreen-playing" ||
    state === "story-completed" ||
    state === "replaying"
  );
}

export function getActiveStoryChapter(progressOrSec: number): StoryChapter {
  const sec = progressOrSec <= 1.0 && progressOrSec >= 0 ? progressOrSec * STORY_DURATION_SEC : progressOrSec;
  return (
    STORY_CHAPTERS.find((c) => sec >= c.startSec && sec < c.endSec) ??
    STORY_CHAPTERS[STORY_CHAPTERS.length - 1]
  );
}

export function getFullscreenViewportRect(
  viewportWidth: number,
  viewportHeight: number,
): DockedPlayerRect {
  return {
    top: 0,
    left: 0,
    width: viewportWidth,
    height: viewportHeight,
    borderRadius: 0,
  };
}

export function canBeginDocking(state: StoryPlayerState, explicitSkip = false): boolean {
  if (explicitSkip) {
    return state === "loading" || state === "fullscreen-playing" || state === "replaying";
  }
  return state === "story-completed";
}

export function transitionStoryState(
  state: StoryPlayerState,
  event: StoryPlayerEvent,
): StoryPlayerState {
  switch (event) {
    case "READY":
      return state === "loading" ? "fullscreen-playing" : state;
    case "FINISH_STORY":
      return state === "fullscreen-playing" || state === "replaying"
        ? "story-completed"
        : state;
    case "BEGIN_DOCK":
      return state === "story-completed" ? "docking" : state;
    case "FINISH_DOCK":
      return state === "docking" ? "docked" : state;
    case "SKIP":
      return state === "closed" ? "closed" : "docking";
    case "REPLAY":
      return "replaying";
    case "CLOSE":
      return "closed";
    default:
      return state;
  }
}

export interface DockedPlayerRect {
  top: number;
  left: number;
  width: number;
  height: number;
  borderRadius: number;
}

export function getDockedTargetRect(
  viewportWidth: number,
  viewportHeight: number,
): DockedPlayerRect {
  if (viewportWidth >= 1024) {
    const width = 352;
    const height = 198;
    const rightMargin = Math.max(24, Math.min(40, (viewportWidth - 1280) * 0.35 + 24));
    return {
      top: 88,
      left: Math.max(24, viewportWidth - width - rightMargin),
      width,
      height,
      borderRadius: 12,
    };
  }
  if (viewportWidth >= 640) {
    const width = 288;
    const height = 162;
    return {
      top: 82,
      left: Math.max(16, viewportWidth - width - 16),
      width,
      height,
      borderRadius: 12,
    };
  }
  const width = Math.min(256, Math.max(200, viewportWidth - 24));
  const height = Math.round((width * 9) / 16);
  return {
    top: Math.max(72, viewportHeight - height - 16),
    left: Math.max(12, viewportWidth - width - 12),
    width,
    height,
    borderRadius: 12,
  };
}
