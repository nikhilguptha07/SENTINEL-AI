import { Howl, Howler } from "howler";
import { useAudioStore } from "@/stores/useAudioStore";

export type SoundCue =
  | "heroAmbience"
  | "suspiciousNotification"
  | "incidentGlitch"
  | "aiActivation"
  | "neuralParticles"
  | "shieldFormation"
  | "logoReveal"
  | "gatewayRotation"
  | "identityScan"
  | "authSuccess"
  | "authFailure"
  | "criticalAlert"
  | "responseConfirm"
  | "uiClick"
  | "simPhishing"
  | "simBruteForce"
  | "simMalware"
  | "simAccountCompromise"
  | "simDataBreach"
  | "simDdos";

interface SynthSpec {
  durationSec: number;
  startHz: number;
  endHz: number;
  waveform: "sine" | "triangle" | "sawtooth" | "pulse";
  harmonics?: number;
  pulseRateHz?: number;
  amplitude?: number;
}

const SOUND_SPECS: Record<SoundCue, SynthSpec> = {
  heroAmbience: { durationSec: 1.4, startHz: 78, endHz: 96, waveform: "sine", harmonics: 1.5, amplitude: 0.2 },
  suspiciousNotification: { durationSec: 0.28, startHz: 740, endHz: 520, waveform: "triangle", pulseRateHz: 10, amplitude: 0.32 },
  incidentGlitch: { durationSec: 0.38, startHz: 420, endHz: 95, waveform: "sawtooth", pulseRateHz: 28, amplitude: 0.35 },
  aiActivation: { durationSec: 0.48, startHz: 260, endHz: 620, waveform: "sine", harmonics: 2, amplitude: 0.3 },
  neuralParticles: { durationSec: 0.52, startHz: 440, endHz: 880, waveform: "triangle", pulseRateHz: 14, amplitude: 0.26 },
  shieldFormation: { durationSec: 0.65, startHz: 220, endHz: 523.25, waveform: "sine", harmonics: 1.5, amplitude: 0.32 },
  logoReveal: { durationSec: 0.72, startHz: 196, endHz: 392, waveform: "sine", harmonics: 2, amplitude: 0.34 },
  gatewayRotation: { durationSec: 0.4, startHz: 140, endHz: 185, waveform: "triangle", amplitude: 0.24 },
  identityScan: { durationSec: 0.45, startHz: 520, endHz: 780, waveform: "sine", pulseRateHz: 12, amplitude: 0.25 },
  authSuccess: { durationSec: 0.48, startHz: 440, endHz: 660, waveform: "sine", harmonics: 1.5, amplitude: 0.34 },
  authFailure: { durationSec: 0.38, startHz: 240, endHz: 140, waveform: "sawtooth", pulseRateHz: 8, amplitude: 0.3 },
  criticalAlert: { durationSec: 0.42, startHz: 580, endHz: 410, waveform: "pulse", pulseRateHz: 9, amplitude: 0.34 },
  responseConfirm: { durationSec: 0.34, startHz: 392, endHz: 587.33, waveform: "triangle", amplitude: 0.3 },
  uiClick: { durationSec: 0.08, startHz: 640, endHz: 480, waveform: "sine", amplitude: 0.18 },
  simPhishing: { durationSec: 0.36, startHz: 680, endHz: 440, waveform: "triangle", pulseRateHz: 11, amplitude: 0.28 },
  simBruteForce: { durationSec: 0.32, startHz: 180, endHz: 140, waveform: "pulse", pulseRateHz: 22, amplitude: 0.3 },
  simMalware: { durationSec: 0.44, startHz: 310, endHz: 165, waveform: "sawtooth", pulseRateHz: 18, amplitude: 0.28 },
  simAccountCompromise: { durationSec: 0.4, startHz: 490, endHz: 290, waveform: "triangle", pulseRateHz: 15, amplitude: 0.28 },
  simDataBreach: { durationSec: 0.46, startHz: 620, endHz: 240, waveform: "sawtooth", amplitude: 0.28 },
  simDdos: { durationSec: 0.5, startHz: 130, endHz: 260, waveform: "pulse", pulseRateHz: 30, amplitude: 0.3 },
};

function encodeBase64(bytes: Uint8Array): string {
  let binary = "";
  for (let i = 0; i < bytes.length; i += 1) {
    binary += String.fromCharCode(bytes[i]);
  }
  if (typeof window !== "undefined" && typeof window.btoa === "function") {
    return window.btoa(binary);
  }
  return "";
}

function buildSynthesizedWavDataUri(spec: SynthSpec): string {
  const sampleRate = 22050;
  const numSamples = Math.max(1, Math.floor(sampleRate * spec.durationSec));
  const dataSize = numSamples * 2;
  const buffer = new ArrayBuffer(44 + dataSize);
  const view = new DataView(buffer);

  const writeStr = (offset: number, str: string) => {
    for (let i = 0; i < str.length; i += 1) {
      view.setUint8(offset + i, str.charCodeAt(i));
    }
  };

  writeStr(0, "RIFF");
  view.setUint32(4, 36 + dataSize, true);
  writeStr(8, "WAVE");
  writeStr(12, "fmt ");
  view.setUint32(16, 16, true);
  view.setUint16(20, 1, true);
  view.setUint16(22, 1, true);
  view.setUint32(24, sampleRate, true);
  view.setUint32(28, sampleRate * 2, true);
  view.setUint16(32, 2, true);
  view.setUint16(34, 16, true);
  writeStr(36, "data");
  view.setUint32(40, dataSize, true);

  let phase = 0;
  const amp = spec.amplitude ?? 0.28;
  for (let i = 0; i < numSamples; i += 1) {
    const progress = i / numSamples;
    const freq = spec.startHz + (spec.endHz - spec.startHz) * progress;
    phase += (2 * Math.PI * freq) / sampleRate;

    let sample = Math.sin(phase);
    if (spec.waveform === "triangle") {
      sample = (2 / Math.PI) * Math.asin(Math.sin(phase));
    } else if (spec.waveform === "sawtooth") {
      sample = 2 * ((phase / (2 * Math.PI)) % 1) - 1;
    } else if (spec.waveform === "pulse") {
      sample = Math.sin(phase) >= 0 ? 0.8 : -0.8;
    }

    if (spec.harmonics) {
      sample = 0.72 * sample + 0.28 * Math.sin(phase * spec.harmonics);
    }

    if (spec.pulseRateHz) {
      const gate = 0.55 + 0.45 * Math.sin(2 * Math.PI * spec.pulseRateHz * (i / sampleRate));
      sample *= gate;
    }

    const attack = Math.min(1, progress / 0.08);
    const release = Math.min(1, (1 - progress) / 0.22);
    const envelope = attack * release;

    const pcm = Math.max(-1, Math.min(1, sample * envelope * amp));
    view.setInt16(44 + i * 2, Math.floor(pcm * 32767), true);
  }

  const encoded = encodeBase64(new Uint8Array(buffer));
  return encoded ? `data:audio/wav;base64,${encoded}` : "";
}

class SentinelSoundEngine {
  private readonly cache = new Map<SoundCue, Howl>();

  private getHowl(cue: SoundCue): Howl | null {
    if (typeof window === "undefined") return null;
    const existing = this.cache.get(cue);
    if (existing) return existing;

    const uri = buildSynthesizedWavDataUri(SOUND_SPECS[cue]);
    if (!uri) return null;

    try {
      const howl = new Howl({
        src: [uri],
        format: ["wav"],
        volume: useAudioStore.getState().volume,
      });
      this.cache.set(cue, howl);
      return howl;
    } catch {
      return null;
    }
  }

  play(cue: SoundCue): void {
    const { muted, volume, hasUserInteracted } = useAudioStore.getState();
    if (muted || !hasUserInteracted || typeof window === "undefined") {
      return;
    }
    try {
      Howler.mute(false);
      Howler.volume(volume);
      const sound = this.getHowl(cue);
      if (sound) {
        sound.volume(volume);
        sound.play();
      }
    } catch {
      // Never block UI execution on browser audio decode restrictions.
    }
  }
}

export const soundEngine = new SentinelSoundEngine();
