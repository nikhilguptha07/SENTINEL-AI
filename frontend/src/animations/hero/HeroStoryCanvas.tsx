import { useEffect, useMemo, useRef } from "react";
import { useGLTF } from "@react-three/drei";
import { useFrame, useThree } from "@react-three/fiber";
import * as THREE from "three";
import { clone as cloneSkeleton } from "three/examples/jsm/utils/SkeletonUtils.js";
import { soundEngine } from "@/services/soundEngine";
import { useThemeStore } from "@/stores/useThemeStore";
import { THEME_PALETTES } from "@/themes/tokens";
import { useCompiledModelPath } from "@/utils/gltfLoader";

const GLITCH_VERTEX_SHADER = `
  varying vec2 vUv;
  void main() {
    vUv = uv;
    gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
  }
`;

const GLITCH_FRAGMENT_SHADER = `
  uniform float uTime;
  uniform float uNotif;
  uniform float uIncident;
  uniform vec3 uAccent;
  uniform vec3 uBase;
  varying vec2 vUv;

  float hash(float n) {
    return fract(sin(n) * 43758.5453123);
  }

  void main() {
    // Flip UV axes to match glTF Y-up viewer orientation facing the laptop screen
    vec2 baseUv = vec2(1.0 - vUv.x, 1.0 - vUv.y);
    float scanline = sin(baseUv.y * 120.0 + uTime * 8.0) * 0.025;
    float bar = step(0.84, hash(floor(baseUv.y * 28.0) + floor(uTime * 14.0))) * uIncident;
    vec2 uv = baseUv + vec2(bar * 0.075 * sin(uTime * 38.0), 0.0);

    // Subtle console grid inside workspace UI
    float grid = (step(0.96, fract(uv.x * 10.0)) + step(0.96, fract(uv.y * 6.0))) * 0.22;
    vec3 col = mix(uBase, vec3(0.08, 0.24, 0.34), grid);

    // Normal telemetry bars along left column
    float colBars = step(0.1, uv.x) * step(uv.x, 0.45) * step(0.22, uv.y) * step(uv.y, 0.78);
    float barLines = step(0.75, fract(uv.y * 14.0)) * colBars;
    col = mix(col, vec3(0.08, 0.72, 0.65), barLines * 0.38 * (1.0 - uIncident));

    // Top-right suspicious SSO popup box (Scene 1 -> Click in Scene 2)
    float notifBox = step(0.54, uv.x) * step(uv.x, 0.93) * step(0.58, uv.y) * step(uv.y, 0.87);
    float notifBorder = notifBox * (step(uv.x, 0.555) + step(0.915, uv.x) + step(uv.y, 0.6) + step(0.855, uv.y));
    float notifPulse = (0.42 + 0.32 * sin(uTime * 5.2)) * uNotif;
    col = mix(col, vec3(0.95, 0.62, 0.08), clamp(notifBox * 0.38 * uNotif + notifBorder * uNotif, 0.0, 1.0));
    col += uAccent * notifBox * notifPulse * 0.32;

    // Compromise security warning overlay (Scene 2 glitch)
    float warnBand = step(0.14, uv.x) * step(uv.x, 0.86) * step(0.28, uv.y) * step(uv.y, 0.56) * uIncident;
    col = mix(col, uAccent, clamp(warnBand * 0.72 + bar * 0.48, 0.0, 1.0));
    col += scanline;

    gl_FragColor = vec4(col, 0.98);
  }
`;

interface HeroStoryCanvasProps {
  progress: number;
  onSceneReady?: () => void;
}

/**
 * Full 5-chapter real-time 3D Incident Storytelling Experience powered by compiled Blender GLBs:
 * - `hero_workstation.glb`: MIT rigged adult operator (`HeroOperatorAction`), CNC laptop + live GLSL screen
 * - `digital_investigation.glb`: PCB rack hardware topology + Hindsight telemetry vaults
 * Maintains calibrated dark studio lighting across both UI themes.
 */
export function HeroStoryCanvas({ progress, onSceneReady }: HeroStoryCanvasProps) {
  const theme = useThemeStore((state) => state.theme);
  const palette = THEME_PALETTES[theme];
  const { camera } = useThree();

  const heroPath = useCompiledModelPath("hero_workstation");
  const investigationPath = useCompiledModelPath("digital_investigation");

  const heroGltf = useGLTF(heroPath);
  const invGltf = useGLTF(investigationPath);

  const heroGroupRef = useRef<THREE.Group | null>(null);
  const invGroupRef = useRef<THREE.Group | null>(null);
  const deskWarnLightRef = useRef<THREE.PointLight | null>(null);
  const containmentRef = useRef<THREE.Mesh | null>(null);
  const lookAtTarget = useMemo(() => new THREE.Vector3(), []);
  const lastSceneCueRef = useRef<number>(0);

  const screenUniforms = useMemo(
    () => ({
      uTime: { value: 0 },
      uNotif: { value: 0 },
      uIncident: { value: 0 },
      uAccent: { value: new THREE.Color("#FF173D") },
      uBase: { value: new THREE.Color("#0C121D") },
    }),
    [],
  );

  const screenMaterial = useMemo(
    () =>
      new THREE.ShaderMaterial({
        vertexShader: GLITCH_VERTEX_SHADER,
        fragmentShader: GLITCH_FRAGMENT_SHADER,
        uniforms: screenUniforms,
      }),
    [screenUniforms],
  );

  const { heroScene, heroMixer, heroAction, heroDuration } = useMemo(() => {
    const cloned = cloneSkeleton(heroGltf.scene);
    cloned.traverse((obj) => {
      if ((obj as THREE.Mesh).isMesh) {
        const mesh = obj as THREE.Mesh;
        mesh.castShadow = true;
        mesh.receiveShadow = true;
        if (mesh.name.includes("LaptopDisplayMesh")) {
          mesh.material = screenMaterial;
        }
      }
    });

    const mixer = new THREE.AnimationMixer(cloned);
    const clip = heroGltf.animations[0] ?? null;
    let action: THREE.AnimationAction | null = null;
    if (clip) {
      action = mixer.clipAction(clip);
      action.setLoop(THREE.LoopOnce, 1);
      action.clampWhenFinished = true;
      action.play();
    }
    return {
      heroScene: cloned,
      heroMixer: mixer,
      heroAction: action,
      heroDuration: clip?.duration ?? 5.0,
    };
  }, [heroGltf.animations, heroGltf.scene, screenMaterial]);

  const { invScene, hindsightObjects, alertCollarMeshes } = useMemo(() => {
    const cloned = invGltf.scene.clone(true);
    const hindsight: THREE.Object3D[] = [];
    const collars: THREE.Mesh[] = [];

    cloned.traverse((obj) => {
      if (obj.name.startsWith("HindsightPylon") || obj.name.startsWith("MemoryConduit")) {
        hindsight.push(obj);
      }
      if ((obj as THREE.Mesh).isMesh) {
        const mesh = obj as THREE.Mesh;
        mesh.castShadow = true;
        mesh.receiveShadow = true;
        if (mesh.name.includes("IncidentAlertCollar")) {
          collars.push(mesh);
        }
      }
    });
    return { invScene: cloned, hindsightObjects: hindsight, alertCollarMeshes: collars };
  }, [invGltf.scene]);

  useEffect(() => {
    onSceneReady?.();
  }, [onSceneReady]);

  useEffect(() => {
    return () => {
      heroMixer.stopAllAction();
      screenMaterial.dispose();
    };
  }, [heroMixer, screenMaterial]);

  useFrame((state) => {
    const t = state.clock.elapsedTime;
    screenUniforms.uTime.value = t;
    screenUniforms.uNotif.value = progress >= 0.07 ? Math.min(1, (progress - 0.07) / 0.08) : 0;
    screenUniforms.uIncident.value =
      progress < 0.25 ? 0 : progress < 0.42 ? Math.min(1, (progress - 0.25) / 0.09) : 1;

    // Synchronize operator rig clip time strictly across Scenes 1..2 (0.00 -> 0.42)
    if (heroAction) {
      const clipRatio = Math.min(1, Math.max(0, progress / 0.42));
      heroMixer.setTime(heroDuration * clipRatio);
    }

    // Scene audio cues (gated cleanly inside soundEngine when muted)
    const sceneIdx =
      progress < 0.2 ? 1 : progress < 0.38 ? 2 : progress < 0.58 ? 3 : progress < 0.78 ? 4 : 5;
    if (sceneIdx !== lastSceneCueRef.current) {
      lastSceneCueRef.current = sceneIdx;
      if (sceneIdx === 1) soundEngine.play("heroAmbience");
      if (sceneIdx === 2) soundEngine.play("incidentGlitch");
      if (sceneIdx === 3) soundEngine.play("aiActivation");
      if (sceneIdx === 4) soundEngine.play("neuralParticles");
      if (sceneIdx === 5) soundEngine.play("shieldFormation");
    }

    if (deskWarnLightRef.current) {
      deskWarnLightRef.current.intensity =
        progress >= 0.24 && progress < 0.44 ? 2.4 + Math.sin(t * 7.5) * 0.45 : 0.45;
    }

    // Camera choreography across Blender-exported workstation & forensic deck:
    // Note: in Y-up export, seated operator sits around Z=-0.16 facing laptop at Z=+0.49, Y=0.88.
    if (progress < 0.20) {
      const k = progress / 0.20;
      const ease = k * k * (3 - 2 * k);
      camera.position.set(
        THREE.MathUtils.lerp(-0.78, -0.46, ease),
        THREE.MathUtils.lerp(1.42, 1.24, ease),
        THREE.MathUtils.lerp(-0.68, -0.34, ease),
      );
      lookAtTarget.set(
        THREE.MathUtils.lerp(0.0, -0.02, ease),
        THREE.MathUtils.lerp(0.88, 0.88, ease),
        THREE.MathUtils.lerp(0.32, 0.42, ease),
      );
      camera.lookAt(lookAtTarget);
    } else if (progress < 0.36) {
      const k = (progress - 0.20) / 0.16;
      const ease = k * k * (3 - 2 * k);
      camera.position.set(
        THREE.MathUtils.lerp(-0.46, -0.14, ease),
        THREE.MathUtils.lerp(1.24, 1.02, ease),
        THREE.MathUtils.lerp(-0.34, 0.04, ease),
      );
      lookAtTarget.set(0.0, 0.89, 0.48);
      camera.lookAt(lookAtTarget);
    } else if (progress < 0.44) {
      // Dive smoothly straight toward the glowing LaptopDisplayMesh (Z = +0.48)
      const k = (progress - 0.36) / 0.08;
      const ease = k * k * (3 - 2 * k);
      camera.position.set(
        THREE.MathUtils.lerp(-0.14, 0.0, ease),
        THREE.MathUtils.lerp(1.02, 0.90, ease),
        THREE.MathUtils.lerp(0.04, 0.42, ease),
      );
      lookAtTarget.set(0.0, 0.89, 0.56);
      camera.lookAt(lookAtTarget);
    } else {
      // Orbit smoothly inside Digital Investigation + Hindsight Memory Deck
      const k = (progress - 0.44) / 0.56;
      const angle = k * Math.PI * 0.72 + 0.55;
      const radius = THREE.MathUtils.lerp(2.75, 3.15, k);
      camera.position.set(
        Math.sin(angle) * radius,
        THREE.MathUtils.lerp(1.58, 1.85, Math.sin(k * Math.PI)),
        Math.cos(angle) * radius,
      );
      lookAtTarget.set(0.0, 0.42, 0.0);
      camera.lookAt(lookAtTarget);
    }

    if (heroGroupRef.current) {
      heroGroupRef.current.visible = progress < 0.44;
    }
    if (invGroupRef.current) {
      invGroupRef.current.visible = progress >= 0.42;
      invGroupRef.current.rotation.y = Math.max(0, progress - 0.42) * 0.35;
    }

    // Scene 4 -> 5: Reveal Hindsight Memory Pylons & Optical Waveguides smoothly
    const showHindsight = progress >= 0.58;
    for (const obj of hindsightObjects) {
      obj.visible = showHindsight;
    }

    // Scene 5: Stabilize collar color & deploy evidence-informed shield canopy
    const stabilized = progress >= 0.82;
    for (const collar of alertCollarMeshes) {
      const mat = collar.material as THREE.MeshStandardMaterial;
      if (mat?.emissive) {
        mat.emissive.set(stabilized ? "#10B981" : palette.accent);
        mat.color.set(stabilized ? "#10B981" : palette.accent);
      }
    }

    if (containmentRef.current) {
      const deploy = progress >= 0.78 ? Math.min(1, (progress - 0.78) / 0.14) : 0;
      containmentRef.current.visible = deploy > 0.01;
      containmentRef.current.scale.setScalar(THREE.MathUtils.lerp(1.38, 1.0, deploy));
      containmentRef.current.rotation.y = t * 0.25;
    }
  });

  return (
    <>
      <ambientLight intensity={0.42} />
      <directionalLight
        castShadow
        position={[2.4, 3.8, 2.2]}
        intensity={1.75}
        color="#F8FAFC"
        shadow-mapSize-width={1024}
        shadow-mapSize-height={1024}
      />
      <pointLight
        ref={deskWarnLightRef}
        position={[0.0, 1.15, 0.35]}
        intensity={0.5}
        color="#FF173D"
      />
      <pointLight position={[-2.2, 1.8, -1.6]} intensity={0.95} color="#06B6D4" />

      <group ref={heroGroupRef}>
        <primitive object={heroScene} />
      </group>

      <group ref={invGroupRef} visible={false}>
        <primitive object={invScene} />
        <mesh ref={containmentRef} position={[0, 0.54, 0]} visible={false}>
          <icosahedronGeometry args={[1.65, 2]} />
          <meshBasicMaterial color="#10B981" wireframe transparent opacity={0.26} />
        </mesh>
      </group>
    </>
  );
}
