import { Volume2, VolumeX } from "lucide-react";
import { Button } from "@/components/ui/button";
import { soundEngine } from "@/services/soundEngine";
import { useAudioStore } from "@/stores/useAudioStore";

interface SoundToggleProps {
  showVolumeSlider?: boolean;
}

export function SoundToggle({ showVolumeSlider = false }: SoundToggleProps) {
  const muted = useAudioStore((state) => state.muted);
  const volume = useAudioStore((state) => state.volume);
  const toggleMute = useAudioStore((state) => state.toggleMute);
  const setVolume = useAudioStore((state) => state.setVolume);

  const handleToggle = () => {
    const nextMuted = !muted;
    toggleMute();
    if (!nextMuted) {
      soundEngine.play("uiClick");
    }
  };

  return (
    <div className="inline-flex items-center gap-2">
      <Button
        type="button"
        variant="outline"
        size="sm"
        onClick={handleToggle}
        aria-label={muted ? "Unmute sound effects" : "Mute sound effects"}
        aria-pressed={!muted}
        title={muted ? "Sound muted by default — click to enable" : "Mute sound effects"}
        className="gap-2"
      >
        {muted ? (
          <VolumeX className="h-3.5 w-3.5 text-secondary" aria-hidden="true" />
        ) : (
          <Volume2 className="h-3.5 w-3.5 text-accent" aria-hidden="true" />
        )}
        <span className="hidden sm:inline">{muted ? "Muted" : "Sound ON"}</span>
      </Button>

      {showVolumeSlider ? (
        <input
          id="audio-volume-slider"
          name="audioVolume"
          type="range"
          min={0}
          max={1}
          step={0.05}
          value={volume}
          disabled={muted}
          aria-label="Audio volume"
          onChange={(e) => setVolume(Number(e.target.value))}
          className="h-1.5 w-20 cursor-pointer accent-[var(--accent-primary)] disabled:opacity-40"
        />
      ) : null}
    </div>
  );
}
