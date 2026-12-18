import { useCallback, useEffect, useRef, useState } from "react";
import gsap from "gsap";
import {
  Captions,
  Maximize2,
  Pause,
  Play,
  RotateCcw,
  SkipForward,
  Volume2,
  VolumeX,
  X,
} from "lucide-react";
import { SoundToggle } from "@/components/shared/SoundToggle";
import { cn } from "@/lib/utils";
import { soundEngine } from "@/services/soundEngine";
import { useAudioStore } from "@/stores/useAudioStore";
import { useMotionStore } from "@/stores/useMotionStore";
import {
  STORY_CHAPTERS,
  STORY_DURATION_SEC,
  type StoryPlayerState,
  canBeginDocking,
  getDockedTargetRect,
  transitionStoryState,
} from "./storyPlayerState";

interface CinematicStoryPlayerProps {
  playerState: StoryPlayerState;
  onStateChange?: (next: StoryPlayerState) => void;
  setPlayerState?: (next: StoryPlayerState) => void;
  reducedMotion?: boolean;
  webglReady?: boolean;
}

const VIDEO_SRC = "/media/sentinel-story-v3.mp4";
const POSTER_SRC = "/media/sentinel-story-poster.png";

/**
 * Fullscreen-to-Docked Narrative Player rendering the deterministic Blender film (`sentinel-story-v3.mp4`).
 * Remains 100% full-viewport throughout storytelling and executes a smooth 1.05s GSAP dock to top-right
 * strictly after story completion (or explicit user Skip), preserving playback controls and captions.
 */
export function CinematicStoryPlayer({
  playerState,
  onStateChange,
  setPlayerState,
  reducedMotion: reducedMotionOverride,
}: CinematicStoryPlayerProps) {
  const shouldReduceMotion = useMotionStore((state) => state.shouldReduceMotion);
  const reducedMotion = reducedMotionOverride ?? shouldReduceMotion();
  const muted = useAudioStore((state) => state.muted);
  const toggleMute = useAudioStore((state) => state.toggleMute);
  const soundEnabled = !muted;
  const emitStateChange = onStateChange ?? setPlayerState;

  const frameRef = useRef<HTMLDivElement | null>(null);
  const videoRef = useRef<HTMLVideoElement | null>(null);

  const [elapsedSec, setElapsedSec] = useState(0);
  const [paused, setPaused] = useState(false);
  const [showCaptions, setShowCaptions] = useState(true);
  const [videoFallbackMode, setVideoFallbackMode] = useState(false);

  const stateRef = useRef(playerState);
  useEffect(() => {
    stateRef.current = playerState;
  }, [playerState]);

  const dispatch = useCallback(
    (event: Parameters<typeof transitionStoryState>[1]) => {
      const next = transitionStoryState(stateRef.current, event);
      if (next !== stateRef.current) {
        emitStateChange?.(next);
      }
      return next;
    },
    [emitStateChange],
  );

  // Ready on mount or immediate docked summary when prefers-reduced-motion is active
  useEffect(() => {
    if (playerState !== "loading") return;
    if (reducedMotion) {
      emitStateChange?.("docked");
      setElapsedSec(STORY_DURATION_SEC);
      return;
    }
    const timer = window.setTimeout(() => {
      dispatch("READY");
    }, 80);
    return () => window.clearTimeout(timer);
  }, [dispatch, emitStateChange, playerState, reducedMotion]);

  // Synchronized fallback timer when running in video-decode-disabled environments
  useEffect(() => {
    if (!videoFallbackMode) return;
    const playing = playerState === "fullscreen-playing" || playerState === "replaying";
    if (!playing || paused) return;

    const startMs = performance.now() - elapsedSec * 1000;
    let rafId = 0;
    const tick = (now: number) => {
      const nextSec = Math.min(STORY_DURATION_SEC, (now - startMs) / 1000);
      setElapsedSec(nextSec);
      if (nextSec >= STORY_DURATION_SEC) {
        dispatch("FINISH_STORY");
        return;
      }
      rafId = window.requestAnimationFrame(tick);
    };
    rafId = window.requestAnimationFrame(tick);
    return () => window.cancelAnimationFrame(rafId);
  }, [dispatch, elapsedSec, paused, playerState, videoFallbackMode]);

  // Sync HTML5 video element with player state & audio mute preference
  useEffect(() => {
    const vid = videoRef.current;
    if (!vid || videoFallbackMode) return;
    vid.muted = !soundEnabled;
    if (playerState === "fullscreen-playing" || playerState === "replaying") {
      if (!paused) {
        const playPromise = vid.play();
        if (playPromise) {
          void playPromise.catch(() => {
            // Autoplay blocked -> switch cleanly to fallback poster playback timeline
            setVideoFallbackMode(true);
          });
        }
      } else {
        vid.pause();
      }
    } else if (playerState === "docked" || playerState === "story-completed") {
      vid.pause();
    }
  }, [paused, playerState, soundEnabled, videoFallbackMode]);

  // Subtle cue when chapter crosses threshold (audio remains off by default until user enables)
  const currentChapter =
    STORY_CHAPTERS.find((c) => elapsedSec >= c.startSec && elapsedSec < c.endSec) ??
    STORY_CHAPTERS[STORY_CHAPTERS.length - 1];
  const lastChapterRef = useRef<number>(1);
  useEffect(() => {
    if (
      (playerState === "fullscreen-playing" || playerState === "replaying") &&
      currentChapter.id !== lastChapterRef.current
    ) {
      lastChapterRef.current = currentChapter.id;
      if (currentChapter.id === 2) {
        soundEngine.play("criticalAlert");
      } else if (currentChapter.id === 4) {
        soundEngine.play("aiActivation");
      }
    }
  }, [currentChapter.id, playerState]);

  // Mandatory brief hold on completion frame before GSAP docking
  useEffect(() => {
    if (playerState !== "story-completed") return;
    const timer = window.setTimeout(() => {
      if (canBeginDocking(stateRef.current)) {
        dispatch("BEGIN_DOCK");
      }
    }, 450);
    return () => window.clearTimeout(timer);
  }, [dispatch, playerState]);

  // Smooth GSAP FLIP-style dock tween from 100% viewport to reserved 16:9 top-right slot
  useEffect(() => {
    const el = frameRef.current;
    if (!el) return;

    if (playerState === "fullscreen-playing" || playerState === "replaying" || playerState === "loading") {
      gsap.killTweensOf(el);
      gsap.set(el, {
        top: 0,
        left: 0,
        width: window.innerWidth,
        height: window.innerHeight,
        borderRadius: 0,
      });
      return;
    }

    if (playerState === "docking") {
      const target = getDockedTargetRect(window.innerWidth, window.innerHeight);
      if (reducedMotion) {
        gsap.set(el, target);
        dispatch("FINISH_DOCK");
        return;
      }
      gsap.killTweensOf(el);
      gsap.to(el, {
        top: target.top,
        left: target.left,
        width: target.width,
        height: target.height,
        borderRadius: target.borderRadius,
        duration: 1.05,
        ease: "power3.inOut",
        onComplete: () => {
          dispatch("FINISH_DOCK");
        },
      });
    }

    if (playerState === "docked") {
      const target = getDockedTargetRect(window.innerWidth, window.innerHeight);
      gsap.set(el, target);
    }
  }, [dispatch, playerState, reducedMotion]);

  // Keep docked player cleanly aligned on resize
  useEffect(() => {
    const onResize = () => {
      const el = frameRef.current;
      if (!el || stateRef.current !== "docked") return;
      gsap.set(el, getDockedTargetRect(window.innerWidth, window.innerHeight));
    };
    window.addEventListener("resize", onResize);
    return () => window.removeEventListener("resize", onResize);
  }, []);

  const handleSkip = () => {
    setPaused(false);
    setElapsedSec(STORY_DURATION_SEC);
    if (videoRef.current) {
      videoRef.current.pause();
      if (Number.isFinite(videoRef.current.duration) && videoRef.current.duration > 0) {
        videoRef.current.currentTime = videoRef.current.duration;
      }
    }
    dispatch("SKIP");
  };

  const handleReplay = () => {
    setPaused(false);
    setElapsedSec(0);
    lastChapterRef.current = 1;
    setVideoFallbackMode(false);
    if (videoRef.current) {
      videoRef.current.currentTime = 0;
    }
    dispatch("REPLAY");
  };

  const togglePlayPause = () => {
    const vid = videoRef.current;
    if (playerState === "docked") {
      handleReplay();
      return;
    }
    setPaused((prev) => {
      const nextPaused = !prev;
      if (vid && !videoFallbackMode) {
        if (nextPaused) vid.pause();
        else void vid.play().catch(() => setVideoFallbackMode(true));
      }
      return nextPaused;
    });
  };

  if (playerState === "closed") {
    return null;
  }

  const isFullscreen =
    playerState === "loading" ||
    playerState === "fullscreen-playing" ||
    playerState === "story-completed" ||
    playerState === "replaying";
  const progressPct = Math.min(100, (elapsedSec / STORY_DURATION_SEC) * 100);

  return (
    <div
      ref={frameRef}
      data-testid="cinematic-story-player"
      data-story-state={playerState}
      aria-label="SENTINEL AI Opening Incident Narrative"
      className={cn(
        "fixed z-50 overflow-hidden bg-[#101114] transition-shadow",
        playerState === "docked" || playerState === "docking"
          ? "border border-[#30333A] shadow-[0_18px_48px_rgba(0,0,0,0.65)]"
          : "border-0",
      )}
      style={{
        top: 0,
        left: 0,
        width: "100vw",
        height: "100vh",
      }}
    >
      {/* Rendered Blender Narrative Film with Safe Poster Fallback */}
      {!videoFallbackMode ? (
        <video
          ref={videoRef}
          src={VIDEO_SRC}
          poster={POSTER_SRC}
          playsInline
          autoPlay={!reducedMotion}
          muted={!soundEnabled}
          preload="auto"
          onTimeUpdate={(e) => {
            const vid = e.currentTarget;
            setElapsedSec(vid.currentTime || 0);
          }}
          onEnded={() => {
            setElapsedSec(STORY_DURATION_SEC);
            dispatch("FINISH_STORY");
          }}
          onError={() => {
            setVideoFallbackMode(true);
          }}
          className="h-full w-full object-cover"
        />
      ) : (
        <div className="relative h-full w-full">
          <img
            src={POSTER_SRC}
            alt={currentChapter.caption}
            className="h-full w-full object-cover"
          />
          <div className="absolute inset-0 bg-[#101114]/35" />
        </div>
      )}

      {/* Subtle Dark Scrim on Top/Bottom Edges for Crisp Control Readability in Fullscreen */}
      {isFullscreen ? (
        <>
          <div
            aria-hidden="true"
            className="pointer-events-none absolute inset-x-0 top-0 h-28 bg-gradient-to-b from-[#0A0B0E]/80 to-transparent"
          />
          <div
            aria-hidden="true"
            className="pointer-events-none absolute inset-x-0 bottom-0 h-36 bg-gradient-to-t from-[#0A0B0E]/90 to-transparent"
          />

          {/* Top Fullscreen Controls Bar */}
          <div className="absolute inset-x-0 top-0 flex items-center justify-between px-5 py-4 sm:px-8 sm:py-5">
            <div className="flex items-center gap-3">
              <span className="font-wordmark text-xs font-semibold tracking-[0.2em] text-[#F4F5F7]">
                SENTINEL AI
              </span>
              <span className="hidden rounded border border-[#30333A] bg-[#16171B]/90 px-2 py-0.5 font-mono text-[11px] text-[#A1A7B3] sm:inline-block">
                Rendered Narrative · Simulated Incident
              </span>
            </div>

            <div className="flex items-center gap-2">
              <SoundToggle />
              <button
                type="button"
                aria-label="Toggle story captions"
                onClick={() => setShowCaptions((prev) => !prev)}
                className={cn(
                  "inline-flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-medium transition-colors",
                  showCaptions
                    ? "border-[#818CF8]/60 bg-[#202228]/90 text-[#F4F5F7]"
                    : "border-[#30333A] bg-[#16171B]/85 text-[#A1A7B3] hover:text-[#F4F5F7]",
                )}
              >
                <Captions className="h-3.5 w-3.5" aria-hidden="true" />
                <span className="hidden sm:inline">Captions</span>
              </button>
              <button
                type="button"
                onClick={handleSkip}
                className="inline-flex items-center gap-1.5 rounded-lg border border-[#30333A] bg-[#202228]/90 px-3.5 py-1.5 text-xs font-medium text-[#F4F5F7] transition-colors hover:border-[#818CF8]"
              >
                <span>Skip Intro</span>
                <SkipForward className="h-3.5 w-3.5" aria-hidden="true" />
              </button>
            </div>
          </div>

          {/* Bottom Fullscreen Chapter Scrubber & Accessible Caption */}
          <div className="absolute inset-x-0 bottom-0 px-5 pb-5 sm:px-8 sm:pb-7">
            <div className="mx-auto max-w-4xl space-y-3">
              {showCaptions ? (
                <div className="rounded-xl border border-[#30333A] bg-[#16171B]/90 px-4 py-2.5">
                  <div className="flex items-center justify-between gap-3">
                    <span className="font-mono text-[11px] uppercase tracking-wider text-[#818CF8]">
                      0{currentChapter.id} · {currentChapter.title}
                    </span>
                    <span className="font-mono text-[11px] text-[#858B97]">
                      {elapsedSec.toFixed(1)}s / {STORY_DURATION_SEC.toFixed(1)}s
                    </span>
                  </div>
                  <p className="mt-1 text-xs text-[#F4F5F7] sm:text-sm">
                    {currentChapter.caption}
                  </p>
                </div>
              ) : null}

              <div className="flex items-center gap-3">
                <button
                  type="button"
                  aria-label={paused ? "Resume story" : "Pause story"}
                  onClick={togglePlayPause}
                  className="inline-flex h-8 w-8 items-center justify-center rounded-lg border border-[#30333A] bg-[#202228] text-[#F4F5F7] hover:border-[#818CF8]"
                >
                  {paused ? <Play className="h-3.5 w-3.5" /> : <Pause className="h-3.5 w-3.5" />}
                </button>
                <div
                  className="h-1.5 flex-1 overflow-hidden rounded-full bg-[#292C33]"
                  role="progressbar"
                  aria-valuemin={0}
                  aria-valuemax={100}
                  aria-valuenow={Math.round(progressPct)}
                >
                  <div
                    className="h-full rounded-full bg-[#818CF8] transition-[width] duration-150"
                    style={{ width: `${progressPct}%` }}
                  />
                </div>
                <button
                  type="button"
                  aria-label="Replay story from start"
                  onClick={handleReplay}
                  className="inline-flex h-8 w-8 items-center justify-center rounded-lg border border-[#30333A] bg-[#202228] text-[#A1A7B3] hover:text-[#F4F5F7]"
                >
                  <RotateCcw className="h-3.5 w-3.5" />
                </button>
              </div>
            </div>
          </div>
        </>
      ) : null}

      {/* Minimal Docked Top-Right Controls Overlay */}
      {playerState === "docked" ? (
        <div className="absolute inset-x-0 bottom-0 flex items-center justify-between gap-2 border-t border-[#30333A]/90 bg-[#101114]/92 px-2.5 py-1.5">
          <div className="min-w-0">
            <p className="truncate font-mono text-[10px] text-[#B8BEC9]">
              Incident Story · 12.5s
            </p>
          </div>
          <div className="flex shrink-0 items-center gap-1">
            <button
              type="button"
              aria-label="Replay fullscreen story"
              onClick={handleReplay}
              title="Replay fullscreen story"
              className="inline-flex items-center gap-1 rounded px-2 py-1 text-[10px] font-medium text-[#F4F5F7] hover:bg-[#202228]"
            >
              <Maximize2 className="h-3 w-3 text-[#818CF8]" aria-hidden="true" />
              <span>Replay</span>
            </button>
            <button
              type="button"
              aria-label={soundEnabled ? "Mute narrative audio" : "Enable narrative audio"}
              onClick={toggleMute}
              title={soundEnabled ? "Mute" : "Sound"}
              className="rounded p-1 text-[#A1A7B3] hover:bg-[#202228] hover:text-[#F4F5F7]"
            >
              {soundEnabled ? <Volume2 className="h-3 w-3" /> : <VolumeX className="h-3 w-3" />}
            </button>
            <button
              type="button"
              aria-label="Close storytelling player"
              onClick={() => dispatch("CLOSE")}
              title="Close storytelling player"
              className="rounded p-1 text-[#A1A7B3] hover:bg-[#202228] hover:text-[#F4F5F7]"
            >
              <X className="h-3 w-3" />
            </button>
          </div>
        </div>
      ) : null}
    </div>
  );
}
