import { describe, expect, it } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import { MemoryRouter } from "react-router-dom";
import { AppProviders } from "../src/app/providers";
import { CinematicStoryPlayer } from "../src/features/landing/CinematicStoryPlayer";
import {
  canBeginDocking,
  getActiveStoryChapter,
  getDockedTargetRect,
  getFullscreenViewportRect,
  isFullscreenPlayerState,
  resolveInitialPlayerState,
  STORY_CHAPTERS,
} from "../src/features/landing/storyPlayerState";

describe("CinematicStoryPlayer state machine & docking geometry", () => {
  it("starts in loading -> fullscreen when WebGL and motion are enabled, and defaults to accessible docked mode otherwise", () => {
    expect(resolveInitialPlayerState(false, true)).toBe("loading");
    expect(resolveInitialPlayerState(true, true)).toBe("docked");
    expect(resolveInitialPlayerState(false, false)).toBe("docked");

    expect(isFullscreenPlayerState("loading")).toBe(true);
    expect(isFullscreenPlayerState("fullscreen-playing")).toBe(true);
    expect(isFullscreenPlayerState("story-completed")).toBe(true);
    expect(isFullscreenPlayerState("replaying")).toBe(true);
    expect(isFullscreenPlayerState("docked")).toBe(false);
    expect(isFullscreenPlayerState("closed")).toBe(false);
  });

  it("blocks docking until story-completed is reached unless explicitly skipped", () => {
    expect(canBeginDocking("loading", false)).toBe(false);
    expect(canBeginDocking("fullscreen-playing", false)).toBe(false);
    expect(canBeginDocking("story-completed", false)).toBe(true);
    expect(canBeginDocking("docked", false)).toBe(false);

    // Explicit user skip transitions cleanly from loading/fullscreen-playing/replaying
    expect(canBeginDocking("fullscreen-playing", true)).toBe(true);
    expect(canBeginDocking("loading", true)).toBe(true);
    expect(canBeginDocking("replaying", true)).toBe(true);
  });

  it("computes distinct top-right desktop/tablet docking rectangles and safe mobile positioning", () => {
    const full = getFullscreenViewportRect(1920, 1080);
    expect(full).toEqual({ top: 0, left: 0, width: 1920, height: 1080, borderRadius: 0 });

    const desktopDock = getDockedTargetRect(1920, 1080);
    expect(desktopDock.top).toBe(88);
    expect(desktopDock.left).toBeLessThan(1920 - 352);
    expect(desktopDock.width).toBe(352);
    expect(desktopDock.height).toBe(198);
    expect(desktopDock.borderRadius).toBe(12);

    const tabletDock = getDockedTargetRect(768, 1024);
    expect(tabletDock.top).toBe(82);
    expect(tabletDock.width).toBe(288);

    const mobileDock = getDockedTargetRect(390, 844);
    expect(mobileDock.top).toBeGreaterThan(600);
    expect(mobileDock.width).toBeLessThanOrEqual(256);
  });

  it("maps progress across all 5 incident-to-recovery story chapters cleanly", () => {
    expect(STORY_CHAPTERS).toHaveLength(5);
    expect(getActiveStoryChapter(0.05).index).toBe(1);
    expect(getActiveStoryChapter(0.25).index).toBe(2);
    expect(getActiveStoryChapter(0.45).index).toBe(3);
    expect(getActiveStoryChapter(0.65).index).toBe(4);
    expect(getActiveStoryChapter(0.95).index).toBe(5);
  });

  it("preserves the complete storytelling player inside the docked mini-player (never replaces with logo) and unmounts cleanly when closed", () => {
    const noop = () => {};
    const fullscreenHtml = renderToStaticMarkup(
      <MemoryRouter>
        <AppProviders>
          <CinematicStoryPlayer
            playerState="fullscreen-playing"
            setPlayerState={noop}
            reducedMotion={false}
            webglReady={true}
          />
        </AppProviders>
      </MemoryRouter>,
    );
    expect(fullscreenHtml).toContain('data-story-state="fullscreen-playing"');
    expect(fullscreenHtml).toContain("Skip Intro");

    const dockedHtml = renderToStaticMarkup(
      <MemoryRouter>
        <AppProviders>
          <CinematicStoryPlayer
            playerState="docked"
            setPlayerState={noop}
            reducedMotion={false}
            webglReady={true}
          />
        </AppProviders>
      </MemoryRouter>,
    );
    expect(dockedHtml).toContain('data-story-state="docked"');
    expect(dockedHtml).toContain("Incident Story");
    expect(dockedHtml).toContain("Replay fullscreen story");
    expect(dockedHtml).toContain("Close storytelling player");
    expect(dockedHtml).not.toContain("SIGNATURE EMBLEM REVEAL");

    const closedHtml = renderToStaticMarkup(
      <MemoryRouter>
        <AppProviders>
          <CinematicStoryPlayer
            playerState="closed"
            setPlayerState={noop}
            reducedMotion={false}
            webglReady={true}
          />
        </AppProviders>
      </MemoryRouter>,
    );
    expect(closedHtml).toBe("");
  });
});
