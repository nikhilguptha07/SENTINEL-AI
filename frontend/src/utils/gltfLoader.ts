import { useEffect, useState } from "react";
import { useGLTF } from "@react-three/drei";

export type SentinelModelAssetKey =
  | "hero_workstation"
  | "digital_investigation"
  | "sentinel_logo_shield"
  | "secure_gateway"
  | "hindsight_memory"
  | "sim_phishing"
  | "sim_brute_force"
  | "sim_malware"
  | "sim_account_compromise"
  | "sim_data_breach"
  | "sim_ddos";

interface ModelManifest {
  generated: boolean;
  status: string;
  assets: Record<SentinelModelAssetKey, string>;
}

const DEFAULT_MODEL_ASSETS: Record<SentinelModelAssetKey, string> = {
  hero_workstation: "/models/hero_workstation.glb",
  digital_investigation: "/models/digital_investigation.glb",
  sentinel_logo_shield: "/models/sentinel_logo_shield.glb",
  secure_gateway: "/models/secure_gateway.glb",
  hindsight_memory: "/models/hindsight_memory.glb",
  sim_phishing: "/models/sim_phishing.glb",
  sim_brute_force: "/models/sim_brute_force.glb",
  sim_malware: "/models/sim_malware.glb",
  sim_account_compromise: "/models/sim_account_compromise.glb",
  sim_data_breach: "/models/sim_data_breach.glb",
  sim_ddos: "/models/sim_ddos.glb",
};

let cachedManifest: ModelManifest | null = {
  generated: true,
  status: "compiled_blender_4_2_9",
  assets: DEFAULT_MODEL_ASSETS,
};

/**
 * Resolves compiled Blender GLB runtime paths from `public/models/manifest.json`.
 */
export function useCompiledModelPath(assetKey: SentinelModelAssetKey): string {
  const [url, setUrl] = useState<string>(
    () => cachedManifest?.assets[assetKey] ?? DEFAULT_MODEL_ASSETS[assetKey],
  );

  useEffect(() => {
    if (typeof window === "undefined" || typeof fetch !== "function") return;
    let cancelled = false;
    fetch("/models/manifest.json")
      .then((res) => (res.ok ? (res.json() as Promise<ModelManifest>) : null))
      .then((manifest) => {
        if (!cancelled && manifest?.generated) {
          cachedManifest = manifest;
          setUrl(manifest.assets[assetKey] ?? DEFAULT_MODEL_ASSETS[assetKey]);
        }
      })
      .catch(() => {
        // Fallback path remains DEFAULT_MODEL_ASSETS[assetKey].
      });

    return () => {
      cancelled = true;
    };
  }, [assetKey]);

  return url;
}

export function preloadHeroModels(): void {
  if (typeof window === "undefined") return;
  try {
    useGLTF.preload(DEFAULT_MODEL_ASSETS.hero_workstation);
    useGLTF.preload(DEFAULT_MODEL_ASSETS.digital_investigation);
  } catch {
    // Non-fatal in headless test environments.
  }
}
