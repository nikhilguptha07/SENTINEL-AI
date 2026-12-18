import {
  Component,
  Suspense,
  useEffect,
  useRef,
  useState,
  type ReactNode,
} from "react";
import { Environment, Lightformer } from "@react-three/drei";
import { Canvas } from "@react-three/fiber";
import * as THREE from "three";
import { SceneLoader } from "@/components/shared/SceneLoader";
import { useMotionStore } from "@/stores/useMotionStore";
import { cn } from "@/utils/cn";
import { supportsWebGL } from "@/utils/webgl";

interface WebGLErrorBoundaryState {
  hasError: boolean;
}

class WebGLErrorBoundary extends Component<
  { fallback: ReactNode; children: ReactNode },
  WebGLErrorBoundaryState
> {
  state: WebGLErrorBoundaryState = { hasError: false };

  static getDerivedStateFromError(): WebGLErrorBoundaryState {
    return { hasError: true };
  }

  render(): ReactNode {
    if (this.state.hasError) {
      return this.props.fallback;
    }
    return this.props.children;
  }
}

interface AdaptiveCanvasProps {
  children: ReactNode;
  fallback: ReactNode;
  cameraPosition?: [number, number, number];
  fov?: number;
  className?: string;
  ariaLabel?: string;
  loadingLabel?: string;
  /** Maintain calibrated dark studio backdrop so metallic/emissive 3D fidelity stays sharp even in light mode. */
  studioBackdrop?: boolean;
}

/**
 * Shared Three.js / React Three Fiber canvas wrapper providing:
 * - Automatic WebGL detection & accessible 2D fallback
 * - Reduced-motion awareness & error boundary
 * - ACES Filmic tone mapping + offline procedural Lightformer IBL reflections (zero external HDR CDN calls)
 * - IntersectionObserver offscreen pause + tab visibility pause
 * - Adaptive DPR scaling by quality tier
 */
export function AdaptiveCanvas({
  children,
  fallback,
  cameraPosition = [0, 0, 5.4],
  fov = 42,
  className,
  ariaLabel = "Interactive 3D security visualization",
  loadingLabel = "Loading 3D environment...",
  studioBackdrop = true,
}: AdaptiveCanvasProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const qualityTier = useMotionStore((state) => state.qualityTier);
  const motionPref = useMotionStore((state) => state.motionPreference);
  const shouldReduceMotion = useMotionStore((state) => state.shouldReduceMotion);

  const [inView, setInView] = useState(true);
  const [tabHidden, setTabHidden] = useState(false);

  const webglReady = supportsWebGL();
  const reduced = shouldReduceMotion();

  useEffect(() => {
    if (typeof document === "undefined") return;
    const onVisibility = () => {
      setTabHidden(document.visibilityState === "hidden");
    };
    document.addEventListener("visibilitychange", onVisibility);
    return () => document.removeEventListener("visibilitychange", onVisibility);
  }, []);

  useEffect(() => {
    const node = containerRef.current;
    if (!node || typeof IntersectionObserver === "undefined") return;
    const observer = new IntersectionObserver(
      (entries) => {
        if (entries[0]) {
          setInView(entries[0].isIntersecting);
        }
      },
      { threshold: 0.05 },
    );
    observer.observe(node);
    return () => observer.disconnect();
  }, []);

  if (!webglReady || reduced || motionPref === "reduced") {
    return <div className={cn("relative", className)}>{fallback}</div>;
  }

  const isSoftwareRenderer =
    typeof navigator !== "undefined" &&
    (navigator.webdriver === true || /HeadlessChrome/i.test(navigator.userAgent));

  const dpr: [number, number] =
    qualityTier === "low" || isSoftwareRenderer
      ? [1, 1]
      : qualityTier === "balanced"
        ? [1, 1.35]
        : [1, 1.75];

  return (
    <div
      ref={containerRef}
      className={cn(
        "relative h-full w-full overflow-hidden",
        studioBackdrop && "bg-[#0B0E14]",
        className,
      )}
      role="img"
      aria-label={ariaLabel}
    >
      <WebGLErrorBoundary fallback={fallback}>
        <Suspense fallback={<SceneLoader label={loadingLabel} className="h-full min-h-[240px]" />}>
          <Canvas
            shadows={qualityTier !== "low"}
            dpr={dpr}
            frameloop={inView && !tabHidden ? "always" : "never"}
            camera={{ position: cameraPosition, fov }}
            gl={{
              antialias: qualityTier !== "low",
              alpha: !studioBackdrop,
              toneMapping: THREE.ACESFilmicToneMapping,
              toneMappingExposure: 1.06,
              powerPreference: "high-performance",
            }}
          >
            {studioBackdrop ? <color attach="background" args={["#0B0E14"]} /> : null}
            {/* Offline procedural IBL Lightformers give metallic titanium & obsidian realistic highlights */}
            <Environment resolution={64} frames={1}>
              <Lightformer
                form="rect"
                intensity={2.4}
                color="#F8FAFC"
                scale={[6, 2.5, 1]}
                position={[2.5, 4.2, 3.5]}
                target={[0, 0, 0]}
              />
              <Lightformer
                form="rect"
                intensity={1.5}
                color="#06B6D4"
                scale={[5, 3, 1]}
                position={[-4, 1.8, -2]}
                target={[0, 0, 0]}
              />
              <Lightformer
                form="ring"
                intensity={1.8}
                color="#FF173D"
                scale={[3.2, 3.2, 1]}
                position={[0, 2.2, -4.5]}
                target={[0, 0, 0]}
              />
            </Environment>
            {children}
          </Canvas>
        </Suspense>
      </WebGLErrorBoundary>
    </div>
  );
}
