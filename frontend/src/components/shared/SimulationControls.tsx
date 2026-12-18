import { Pause, Play, RotateCcw, SkipForward } from "lucide-react";
import { Button } from "@/components/ui/button";
import { cn } from "@/utils/cn";

interface SimulationControlsProps {
  playing: boolean;
  onPlayPause: () => void;
  onReplay: () => void;
  onSkip?: () => void;
  progress?: number;
  stageLabel?: string;
  className?: string;
}

export function SimulationControls({
  playing,
  onPlayPause,
  onReplay,
  onSkip,
  progress = 0,
  stageLabel,
  className,
}: SimulationControlsProps) {
  const clamped = Math.max(0, Math.min(100, Math.round(progress * 100)));

  return (
    <div
      className={cn(
        "glass-panel flex flex-wrap items-center justify-between gap-3 rounded-xl px-3.5 py-2.5",
        className,
      )}
    >
      <div className="flex items-center gap-2">
        <Button size="sm" variant="primary" onClick={onPlayPause}>
          {playing ? (
            <Pause className="h-3.5 w-3.5" aria-hidden="true" />
          ) : (
            <Play className="h-3.5 w-3.5" aria-hidden="true" />
          )}
          <span>{playing ? "Pause" : "Play"}</span>
        </Button>

        <Button size="sm" variant="glass" onClick={onReplay}>
          <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
          <span>Replay</span>
        </Button>

        {onSkip ? (
          <Button size="sm" variant="outline" onClick={onSkip}>
            <SkipForward className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Skip</span>
          </Button>
        ) : null}
      </div>

      <div className="flex min-w-[160px] flex-1 items-center gap-3">
        <div
          className="h-1.5 flex-1 overflow-hidden rounded-full bg-canvas/80"
          role="progressbar"
          aria-valuenow={clamped}
          aria-valuemin={0}
          aria-valuemax={100}
          aria-label="Animation progress"
        >
          <div
            className="h-full bg-accent transition-[width] duration-150"
            style={{ width: `${clamped}%` }}
          />
        </div>
        {stageLabel ? (
          <span className="font-mono text-[11px] text-secondary">{stageLabel}</span>
        ) : null}
      </div>
    </div>
  );
}
