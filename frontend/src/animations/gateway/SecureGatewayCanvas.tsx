import { useEffect, useMemo, useRef } from "react";
import { useGLTF } from "@react-three/drei";
import { useFrame, useThree } from "@react-three/fiber";
import * as THREE from "three";
import { clone as cloneSkeleton } from "three/examples/jsm/utils/SkeletonUtils.js";
import { useMotionStore } from "@/stores/useMotionStore";
import { useThemeStore } from "@/stores/useThemeStore";
import { THEME_PALETTES } from "@/themes/tokens";
import { useCompiledModelPath } from "@/utils/gltfLoader";

export type GatewayAuthState =
  | "idle"
  | "focus"
  | "submitting"
  | "verifying"
  | "two_factor_unavailable"
  | "success"
  | "failed"
  | "expired";

interface SecureGatewayCanvasProps {
  authState: GatewayAuthState;
}

/**
 * Real-time 3D Mechanical Titanium Iris Secure Gateway powered by `secure_gateway.glb`.
 * Keyframed clip (`SecureGatewayAction`) drives overlapping titanium iris shutter blades & hydraulic bolts:
 * locked (0%) -> partial verify aperture (46%) -> retracted wide-open unlock (100%).
 */
export function SecureGatewayCanvas({ authState }: SecureGatewayCanvasProps) {
  const theme = useThemeStore((state) => state.theme);
  const qualityTier = useMotionStore((state) => state.qualityTier);
  const palette = THEME_PALETTES[theme];
  const { camera } = useThree();

  const gatewayPath = useCompiledModelPath("secure_gateway");
  const gltf = useGLTF(gatewayPath);

  const rootRef = useRef<THREE.Group | null>(null);
  const scanRingRef = useRef<THREE.Mesh | null>(null);
  const scrubRef = useRef(0);

  const { gatewayScene, gatewayMixer, gatewayAction, duration, bezelRings } = useMemo(() => {
    const cloned = cloneSkeleton(gltf.scene);
    const rings: THREE.Mesh[] = [];
    cloned.traverse((obj) => {
      if ((obj as THREE.Mesh).isMesh) {
        const mesh = obj as THREE.Mesh;
        mesh.castShadow = true;
        mesh.receiveShadow = true;
        if (
          mesh.name.includes("GatewayOpticalBezelRing") ||
          mesh.name.includes("GatewayOpticalSeam") ||
          mesh.name.includes("PortalJambBeacon")
        ) {
          rings.push(mesh);
        }
      }
    });

    const mixer = new THREE.AnimationMixer(cloned);
    const clip = gltf.animations[0] ?? null;
    let action: THREE.AnimationAction | null = null;
    if (clip) {
      action = mixer.clipAction(clip);
      action.setLoop(THREE.LoopOnce, 1);
      action.clampWhenFinished = true;
      action.play();
    }
    return {
      gatewayScene: cloned,
      gatewayMixer: mixer,
      gatewayAction: action,
      duration: clip?.duration ?? 2.0,
      bezelRings: rings,
    };
  }, [gltf.animations, gltf.scene]);

  const particleCount = qualityTier === "low" ? 90 : 180;
  const particleGeo = useMemo(() => {
    const pos = new Float32Array(particleCount * 3);
    for (let i = 0; i < particleCount; i += 1) {
      const theta = (i / particleCount) * Math.PI * 2;
      const r = 1.68 + ((i * 37) % 100) * 0.012;
      pos[i * 3] = Math.cos(theta) * r;
      pos[i * 3 + 1] = Math.sin(theta) * r;
      pos[i * 3 + 2] = (((i * 73) % 100) / 100 - 0.5) * 1.4;
    }
    const geo = new THREE.BufferGeometry();
    geo.setAttribute("position", new THREE.BufferAttribute(pos, 3));
    return geo;
  }, [particleCount]);

  useEffect(() => {
    return () => {
      gatewayMixer.stopAllAction();
      particleGeo.dispose();
    };
  }, [gatewayMixer, particleGeo]);

  const stateColor =
    authState === "success"
      ? "#22C55E"
      : authState === "failed" || authState === "expired"
        ? "#FF5964"
        : authState === "verifying" || authState === "submitting"
          ? "#7BA7F7"
          : palette.accent;

  useFrame((state, delta) => {
    const t = state.clock.elapsedTime;
    const targetProgress =
      authState === "success"
        ? 1.0
        : authState === "verifying" || authState === "submitting"
          ? 0.44 + Math.sin(t * 4.2) * 0.05
          : authState === "focus"
            ? 0.12
            : 0.0;

    scrubRef.current = THREE.MathUtils.lerp(scrubRef.current, targetProgress, Math.min(1, delta * 4.5));
    if (gatewayAction) {
      gatewayMixer.setTime(duration * scrubRef.current);
    }

    for (const ring of bezelRings) {
      const mat = ring.material as THREE.MeshStandardMaterial;
      if (mat?.emissive) {
        mat.emissive.set(stateColor);
        mat.color.set(stateColor);
      }
    }

    if (rootRef.current) {
      rootRef.current.rotation.y = Math.sin(t * 0.45) * 0.14;
      rootRef.current.rotation.x = Math.cos(t * 0.35) * 0.06;
    }

    // Subtle architectural doorway camera advance on genuine auth success
    const targetZ = authState === "success" ? 4.15 : 5.45;
    camera.position.z = THREE.MathUtils.lerp(camera.position.z, targetZ, Math.min(1, delta * 2.8));

    if (scanRingRef.current) {
      scanRingRef.current.position.y = Math.sin(t * (authState === "verifying" ? 4.8 : 1.9)) * 1.15;
      scanRingRef.current.visible =
        authState === "focus" || authState === "submitting" || authState === "verifying";
    }
  });

  return (
    <>
      <ambientLight intensity={0.46} />
      <directionalLight position={[3, 4.5, 4]} intensity={1.7} color="#ffffff" />
      <pointLight position={[0, 0, 3.2]} intensity={2.2} color={stateColor} />

      <group ref={rootRef}>
        <primitive object={gatewayScene} />

        {/* Holographic biometric calibration sweep bar */}
        <mesh ref={scanRingRef} rotation={[Math.PI / 2, 0, 0]}>
          <ringGeometry args={[0.92, 1.24, 48]} />
          <meshBasicMaterial color={stateColor} transparent opacity={0.46} side={THREE.DoubleSide} />
        </mesh>

        {/* Orbiting telemetry dust */}
        <points geometry={particleGeo}>
          <pointsMaterial color={stateColor} size={0.04} transparent opacity={0.78} />
        </points>
      </group>
    </>
  );
}
