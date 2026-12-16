import { useEffect, useMemo, useRef } from "react";
import { useGLTF } from "@react-three/drei";
import { useFrame } from "@react-three/fiber";
import * as THREE from "three";
import { useMotionStore } from "@/stores/useMotionStore";
import { useThemeStore } from "@/stores/useThemeStore";
import { STORY_TIMELINE_SPEC } from "@/themes/motion";
import { THEME_PALETTES } from "@/themes/tokens";
import { useCompiledModelPath } from "@/utils/gltfLoader";

const ANGULAR_S_POINTS: Array<[number, number, number]> = [
  [0.54, 0.68, 0.04],
  [-0.34, 0.68, 0.04],
  [-0.58, 0.44, 0.04],
  [-0.38, 0.12, 0.04],
  [0.38, -0.10, 0.04],
  [0.58, -0.42, 0.04],
  [0.34, -0.68, 0.04],
  [-0.54, -0.68, 0.04],
];

const SHIELD_OUTLINE_POINTS: Array<[number, number, number]> = [
  [0, 1.44, 0],
  [1.12, 0.98, 0],
  [1.14, -0.06, 0],
  [0.84, -0.80, 0],
  [0, -1.44, 0],
  [-0.84, -0.80, 0],
  [-1.14, -0.06, 0],
  [-1.12, 0.98, 0],
  [0, 1.44, 0],
];

function createSeededPrng(seed: number): () => number {
  let a = seed >>> 0;
  return () => {
    a |= 0;
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function samplePath(points: Array<[number, number, number]>, count: number): Float32Array {
  const result = new Float32Array(count * 3);
  const vectors = points.map((p) => new THREE.Vector3(p[0], p[1], p[2]));
  const totalSegments = vectors.length - 1;
  const v = new THREE.Vector3();

  for (let i = 0; i < count; i += 1) {
    const t = (i / Math.max(1, count - 1)) * totalSegments;
    const segIdx = Math.min(totalSegments - 1, Math.floor(t));
    const localT = t - segIdx;
    v.lerpVectors(vectors[segIdx], vectors[segIdx + 1], localT);
    result[i * 3] = v.x;
    result[i * 3 + 1] = v.y;
    result[i * 3 + 2] = v.z;
  }
  return result;
}

export interface SentinelShieldLogo3DProps {
  progress?: number;
  loop?: boolean;
  onComplete?: () => void;
}

/**
 * Independent SENTINEL AI Signature Logo Sequence (separate from landing story player):
 * Renders compiled Blender `sentinel_logo_shield.glb` beveled titanium S + armor shield plates,
 * driven synchronously by 340 deterministic seeded neural particles assembling the perimeter.
 */
export function SentinelShieldLogo3D({
  progress,
  loop = false,
  onComplete,
}: SentinelShieldLogo3DProps) {
  const theme = useThemeStore((state) => state.theme);
  const qualityTier = useMotionStore((state) => state.qualityTier);
  const palette = THEME_PALETTES[theme];
  const modelPath = useCompiledModelPath("sentinel_logo_shield");
  const gltf = useGLTF(modelPath);

  const particleCount = qualityTier === "low" ? 180 : qualityTier === "balanced" ? 260 : 340;
  const elapsedRef = useRef(0);
  const completedRef = useRef(false);

  const groupRef = useRef<THREE.Group | null>(null);
  const particlesMaterialRef = useRef<THREE.PointsMaterial | null>(null);
  const ringRef = useRef<THREE.Mesh | null>(null);

  const { logoScene, sGroupObjects, shieldArmorObjects } = useMemo(() => {
    const cloned = gltf.scene.clone(true);
    const sObjs: THREE.Object3D[] = [];
    const shieldObjs: THREE.Object3D[] = [];

    cloned.traverse((obj) => {
      if (obj.name.startsWith("SentinelMonolithS") || obj.name.startsWith("SentinelCoreFilament")) {
        sObjs.push(obj);
      } else if (obj.name.startsWith("ShieldArmourPlate") || obj.name.startsWith("ShieldVertexNode")) {
        shieldObjs.push(obj);
      }
    });
    return { logoScene: cloned, sGroupObjects: sObjs, shieldArmorObjects: shieldObjs };
  }, [gltf.scene]);

  const { particleGeometry, originPositions, swirlPositions, targetPositions } = useMemo(() => {
    const origins = samplePath(ANGULAR_S_POINTS, particleCount);
    const targets = samplePath(SHIELD_OUTLINE_POINTS, particleCount);
    const swirls = new Float32Array(particleCount * 3);
    const rng = createSeededPrng(STORY_TIMELINE_SPEC.seed);

    for (let i = 0; i < particleCount; i += 1) {
      const angle = (i / particleCount) * Math.PI * 6 + rng() * 0.45;
      const radius = 1.25 + rng() * 0.78;
      swirls[i * 3] = Math.cos(angle) * radius;
      swirls[i * 3 + 1] = Math.sin(angle) * radius * 0.92;
      swirls[i * 3 + 2] = (rng() - 0.5) * 1.45;
    }

    const pGeo = new THREE.BufferGeometry();
    pGeo.setAttribute("position", new THREE.BufferAttribute(new Float32Array(origins), 3));
    return {
      particleGeometry: pGeo,
      originPositions: origins,
      swirlPositions: swirls,
      targetPositions: targets,
    };
  }, [particleCount]);

  useEffect(() => {
    return () => {
      particleGeometry.dispose();
    };
  }, [particleGeometry]);

  useFrame((state, delta) => {
    let p = progress;
    if (p === undefined) {
      elapsedRef.current += delta;
      const cycle = STORY_TIMELINE_SPEC.logoFormationSec;
      if (loop) {
        p = Math.min(1, (elapsedRef.current % (cycle + 2.4)) / cycle);
      } else {
        p = Math.min(1, elapsedRef.current / cycle);
        if (p >= 1 && !completedRef.current) {
          completedRef.current = true;
          onComplete?.();
        }
      }
    }

    const posAttr = particleGeometry.getAttribute("position") as THREE.BufferAttribute;
    const arr = posAttr.array as Float32Array;
    for (let i = 0; i < particleCount; i += 1) {
      const ix = i * 3;
      const iy = i * 3 + 1;
      const iz = i * 3 + 2;

      if (p < 0.24) {
        arr[ix] = originPositions[ix];
        arr[iy] = originPositions[iy];
        arr[iz] = originPositions[iz];
      } else if (p < 0.58) {
        const t = (p - 0.24) / 0.34;
        const ease = 1 - Math.pow(1 - t, 3);
        arr[ix] = originPositions[ix] + (swirlPositions[ix] - originPositions[ix]) * ease;
        arr[iy] = originPositions[iy] + (swirlPositions[iy] - originPositions[iy]) * ease;
        arr[iz] = originPositions[iz] + (swirlPositions[iz] - originPositions[iz]) * ease;
      } else {
        const t = Math.min(1, (p - 0.58) / 0.3);
        const ease = t * t * (3 - 2 * t);
        arr[ix] = swirlPositions[ix] + (targetPositions[ix] - swirlPositions[ix]) * ease;
        arr[iy] = swirlPositions[iy] + (targetPositions[iy] - swirlPositions[iy]) * ease;
        arr[iz] = swirlPositions[iz] + (targetPositions[iz] - swirlPositions[iz]) * ease;
      }
    }
    posAttr.needsUpdate = true;

    const sScale = p < 0.18 ? THREE.MathUtils.lerp(0.75, 1.0, p / 0.18) : 1.0;
    for (const sObj of sGroupObjects) {
      sObj.scale.setScalar(sScale);
    }

    const shieldReveal = p < 0.68 ? 0 : Math.min(1, (p - 0.68) / 0.22);
    for (const plate of shieldArmorObjects) {
      plate.visible = shieldReveal > 0.04;
      plate.scale.setScalar(THREE.MathUtils.lerp(0.84, 1.0, shieldReveal));
    }

    if (particlesMaterialRef.current) {
      const particleVis = p < 0.18 ? 0 : Math.min(1, (p - 0.18) / 0.14);
      particlesMaterialRef.current.opacity = particleVis * 0.94;
    }

    if (ringRef.current) {
      ringRef.current.rotation.z = state.clock.elapsedTime * 0.5;
      ringRef.current.scale.setScalar(p < 0.16 ? 0.35 : p < 0.5 ? 1.05 : 0.94);
    }

    if (groupRef.current) {
      groupRef.current.rotation.y = Math.sin(state.clock.elapsedTime * 0.55) * 0.16;
    }
  });

  return (
    <>
      <ambientLight intensity={0.48} />
      <directionalLight position={[3.6, 4.2, 4.5]} intensity={1.9} color="#FFFFFF" />
      <pointLight position={[-3.2, -1.8, 3.2]} intensity={1.85} color={palette.accent} />

      <group ref={groupRef}>
        <primitive object={logoScene} />

        <mesh ref={ringRef} rotation={[0.45, 0, 0]}>
          <torusGeometry args={[1.05, 0.008, 12, 64]} />
          <meshBasicMaterial color={palette.accent} transparent opacity={0.22} />
        </mesh>

        <points geometry={particleGeometry}>
          <pointsMaterial
            ref={particlesMaterialRef}
            color={palette.accent}
            size={qualityTier === "low" ? 0.068 : 0.052}
            sizeAttenuation
            transparent
            opacity={0.94}
          />
        </points>
      </group>
    </>
  );
}
