import { useEffect, useMemo, useRef } from "react";
import { useGLTF } from "@react-three/drei";
import { useFrame } from "@react-three/fiber";
import * as THREE from "three";
import { useThemeStore } from "@/stores/useThemeStore";
import { THEME_PALETTES } from "@/themes/tokens";
import type { RecalledMemory } from "@/types/api";
import { useCompiledModelPath } from "@/utils/gltfLoader";

interface MemoryGraph3DProps {
  memoryEnabled: boolean;
  recalledMemories: RecalledMemory[];
  hasReflection: boolean;
}

/**
 * Interactive 3D Memory Vault Graph built on `hindsight_memory.glb`:
 * - Memory OFF: Strictly shows ONLY the isolated center IncidentNodeVault + silicon PCB (zero fabricated towers/edges).
 * - Memory ON: Illuminates Caged Memory Crystal Pylons, optical waveguide conduits, & Hindsight Reflect ring.
 */
export function MemoryGraph3D({
  memoryEnabled,
  recalledMemories,
  hasReflection,
}: MemoryGraph3DProps) {
  const theme = useThemeStore((state) => state.theme);
  const palette = THEME_PALETTES[theme];
  const modelPath = useCompiledModelPath("hindsight_memory");
  const gltf = useGLTF(modelPath);

  const groupRef = useRef<THREE.Group | null>(null);
  const reflectRingRef = useRef<THREE.Mesh | null>(null);

  const { memoryScene, vaultTowers } = useMemo(() => {
    const cloned = gltf.scene.clone(true);
    const towerGroups: Array<THREE.Object3D[]> = [[], [], []];

    cloned.traverse((obj) => {
      for (let idx = 0; idx < 3; idx += 1) {
        const suffix = `_0${idx}`;
        if (
          obj.name.startsWith(`MemoryVaultPlinth${suffix}`) ||
          obj.name.startsWith(`MemoryCrystalVault${suffix}`) ||
          obj.name.startsWith(`MemoryVaultCap${suffix}`) ||
          obj.name.startsWith(`MemoryCageStrut${suffix}`) ||
          obj.name.startsWith(`MemoryWaveguide${suffix}`)
        ) {
          towerGroups[idx].push(obj);
        }
      }
    });
    return { memoryScene: cloned, vaultTowers: towerGroups };
  }, [gltf.scene]);

  // Extra orbital crystal markers when backend returns >3 recalled historical citations
  const extraCount = memoryEnabled ? Math.max(0, recalledMemories.length - 3) : 0;

  useEffect(() => {
    const activeTowers = memoryEnabled ? Math.min(3, Math.max(1, recalledMemories.length)) : 0;
    for (let idx = 0; idx < 3; idx += 1) {
      const visible = memoryEnabled && recalledMemories.length > 0 && idx < activeTowers;
      for (const node of vaultTowers[idx]) {
        node.visible = visible;
      }
    }
  }, [memoryEnabled, recalledMemories.length, vaultTowers]);

  useFrame((state, delta) => {
    if (groupRef.current) {
      groupRef.current.rotation.y += delta * (memoryEnabled ? 0.24 : 0.08);
    }
    if (reflectRingRef.current) {
      reflectRingRef.current.rotation.z = state.clock.elapsedTime * 0.7;
      const pulse = 1 + Math.sin(state.clock.elapsedTime * 3.0) * 0.08;
      reflectRingRef.current.scale.setScalar(pulse);
    }
  });

  return (
    <>
      <ambientLight intensity={0.78} />
      <directionalLight position={[2.8, 3.6, 2.8]} intensity={1.95} color="#FFFFFF" />
      <directionalLight position={[-2.4, 2.0, -2.0]} intensity={0.75} color="#B8BEC9" />
      <pointLight
        position={[0, 2.2, 1.8]}
        intensity={2.0}
        color={memoryEnabled ? palette.accent : "#FF5964"}
      />

      <group ref={groupRef} position={[0, -0.38, 0]} rotation={[0.18, 0.55, 0]}>
        <primitive object={memoryScene} />

        {/* Hindsight Reflect synthesis ring suspended above IncidentNodeVault when triggered */}
        {memoryEnabled && hasReflection ? (
          <mesh ref={reflectRingRef} position={[0, 1.15, 0]} rotation={[Math.PI / 2, 0, 0]}>
            <torusGeometry args={[0.52, 0.018, 12, 56]} />
            <meshStandardMaterial color={palette.accent} emissive={palette.accent} emissiveIntensity={1.4} />
          </mesh>
        ) : null}

        {/* Extra retrieved memory nodes if backend returns more than 3 evidence items */}
        {extraCount > 0
          ? Array.from({ length: extraCount }).map((_, idx) => {
              const angle = (idx / extraCount) * Math.PI * 2;
              return (
                <mesh
                  key={`extra-mem-${idx}`}
                  position={[Math.cos(angle) * 1.55, 0.75, Math.sin(angle) * 1.55]}
                >
                  <octahedronGeometry args={[0.14, 0]} />
                  <meshStandardMaterial
                    color="#818CF8"
                    emissive="#818CF8"
                    emissiveIntensity={1.25}
                  />
                </mesh>
              );
            })
          : null}
      </group>
    </>
  );
}
