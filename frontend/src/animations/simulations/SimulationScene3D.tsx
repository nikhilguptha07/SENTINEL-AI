import { useEffect, useMemo, useRef } from "react";
import { useGLTF } from "@react-three/drei";
import { useFrame } from "@react-three/fiber";
import * as THREE from "three";
import type { SimulationPhase, SimulationScenarioId } from "@/features/simulation-lab/scenarios";
import { useThemeStore } from "@/stores/useThemeStore";
import { THEME_PALETTES } from "@/themes/tokens";
import { type SentinelModelAssetKey, useCompiledModelPath } from "@/utils/gltfLoader";

interface SimulationScene3DProps {
  scenarioId: SimulationScenarioId;
  phase: SimulationPhase;
}

const SCENARIO_TO_ASSET: Record<SimulationScenarioId, SentinelModelAssetKey> = {
  phishing: "sim_phishing",
  brute_force: "sim_brute_force",
  malware: "sim_malware",
  account_compromise: "sim_account_compromise",
  data_breach: "sim_data_breach",
  ddos: "sim_ddos",
};

const SCENARIO_ROTATION_Y: Record<SimulationScenarioId, number> = {
  phishing: Math.PI,
  brute_force: 0,
  malware: Math.PI,
  account_compromise: 0,
  data_breach: Math.PI,
  ddos: 0,
};

/**
 * Six distinct compiled-Blender 3D Simulation Environments synchronized strictly to simulation phase.
 * High-risk containment remains blocked behind Admin Approval until authorized (`phase === "contained" | "recovered"`).
 */
export function SimulationScene3D({ scenarioId, phase }: SimulationScene3DProps) {
  const theme = useThemeStore((state) => state.theme);
  const palette = THEME_PALETTES[theme];

  const assetKey = SCENARIO_TO_ASSET[scenarioId];
  const modelPath = useCompiledModelPath(assetKey);
  const gltf = useGLTF(modelPath);

  const groupRef = useRef<THREE.Group | null>(null);
  const stormRef = useRef<THREE.Points | null>(null);
  const exfilPacketsRef = useRef<THREE.Group | null>(null);
  const rogueRingRef = useRef<THREE.Object3D | null>(null);
  const quarantineMeshRef = useRef<THREE.Mesh | null>(null);

  const isAlert = phase === "attack" || phase === "analysis" || phase === "awaiting_approval";
  const isContained = phase === "contained" || phase === "recovered";
  const activeColor = isContained ? "#22C55E" : isAlert ? "#FF5964" : palette.accent;

  const { simScene, indicatorMeshes, rogueObj } = useMemo(() => {
    const cloned = gltf.scene.clone(true);
    const indicators: THREE.Mesh[] = [];
    let rogue: THREE.Object3D | null = null;

    cloned.traverse((obj) => {
      if (obj.name.includes("RogueSessionMonitorRing")) {
        rogue = obj;
      }
      if ((obj as THREE.Mesh).isMesh) {
        const mesh = obj as THREE.Mesh;
        mesh.castShadow = true;
        mesh.receiveShadow = true;
        if (
          mesh.name.includes("Alert") ||
          mesh.name.includes("SensorRing") ||
          mesh.name.includes("Quarantine") ||
          mesh.name.includes("ScrubberRing") ||
          mesh.name.includes("Exfil")
        ) {
          indicators.push(mesh);
        }
      }
    });
    return { simScene: cloned, indicatorMeshes: indicators, rogueObj: rogue };
  }, [gltf.scene]);

  useEffect(() => {
    rogueRingRef.current = rogueObj;
  }, [rogueObj]);

  const stormGeometry = useMemo(() => {
    const count = 180;
    const pos = new Float32Array(count * 3);
    for (let i = 0; i < count; i += 1) {
      const a = (i / count) * Math.PI * 2;
      const r = 1.2 + ((i * 29) % 100) * 0.016;
      pos[i * 3] = Math.cos(a) * r;
      pos[i * 3 + 1] = (((i * 43) % 100) / 100 - 0.5) * 1.45 + 0.55;
      pos[i * 3 + 2] = Math.sin(a) * r;
    }
    const geo = new THREE.BufferGeometry();
    geo.setAttribute("position", new THREE.BufferAttribute(pos, 3));
    return geo;
  }, []);

  useEffect(() => {
    return () => {
      stormGeometry.dispose();
    };
  }, [stormGeometry]);

  useFrame((state, delta) => {
    const t = state.clock.elapsedTime;
    if (groupRef.current) {
      const baseYaw = SCENARIO_ROTATION_Y[scenarioId];
      groupRef.current.rotation.y = baseYaw + Math.sin(t * (isAlert ? 0.65 : 0.3)) * 0.38;
    }

    for (const mesh of indicatorMeshes) {
      const mat = mesh.material as THREE.MeshStandardMaterial;
      if (mat?.emissive) {
        mat.emissive.set(activeColor);
        mat.color.set(activeColor);
      }
    }

    if (rogueRingRef.current) {
      rogueRingRef.current.visible = !isContained;
      rogueRingRef.current.rotation.y += delta * (isAlert ? 2.4 : 0.6);
    }

    if (stormRef.current) {
      stormRef.current.rotation.y += delta * (isAlert ? 1.9 : 0.35);
      const scale = isContained ? 1.45 : isAlert ? 0.8 + Math.sin(t * 5.2) * 0.08 : 1.0;
      stormRef.current.scale.setScalar(scale);
    }

    if (exfilPacketsRef.current) {
      exfilPacketsRef.current.children.forEach((child, idx) => {
        if (isAlert && scenarioId === "data_breach") {
          const d = ((t * 1.25 + idx * 0.25) % 1.4) + 0.38;
          child.position.set(d, 0.52 + (idx - 2) * 0.14, 0.1);
          child.visible = true;
        } else {
          child.visible = false;
        }
      });
    }

    if (quarantineMeshRef.current) {
      quarantineMeshRef.current.visible = isContained;
      quarantineMeshRef.current.rotation.y = t * 0.4;
    }
  });

  return (
    <>
      <ambientLight intensity={0.85} />
      <directionalLight position={[3.2, 4.4, 3.8]} intensity={2.1} color="#ffffff" castShadow />
      <directionalLight position={[-3.0, 2.2, -2.0]} intensity={0.85} color="#B8BEC9" />
      <pointLight position={[0, 1.8, 2.8]} intensity={2.1} color={activeColor} />

      <group ref={groupRef} position={[0, -0.52, 0]} scale={0.86}>
        <primitive object={simScene} />

        {(scenarioId === "brute_force" || scenarioId === "ddos") ? (
          <points ref={stormRef} geometry={stormGeometry}>
            <pointsMaterial color={activeColor} size={0.055} transparent opacity={0.9} />
          </points>
        ) : null}

        <group ref={exfilPacketsRef}>
          {Array.from({ length: 5 }).map((_, idx) => (
            <mesh key={idx} visible={false}>
              <boxGeometry args={[0.12, 0.12, 0.12]} />
              <meshStandardMaterial color="#FF5964" emissive="#FF5964" emissiveIntensity={1.35} />
            </mesh>
          ))}
        </group>

        <mesh ref={quarantineMeshRef} position={[0, 0.65, 0]} visible={false}>
          <icosahedronGeometry args={[1.68, 1]} />
          <meshBasicMaterial color="#22C55E" wireframe transparent opacity={0.28} />
        </mesh>
      </group>
    </>
  );
}
