/**
 * Browser capability checks for progressive 3D enhancement and reduced-motion accessibility.
 */
let cachedWebGLSupport: boolean | null = null;

export function resetWebGLCache(): void {
  cachedWebGLSupport = null;
}

export function supportsWebGL(): boolean {
  if (typeof window === "undefined" || typeof document === "undefined") {
    return false;
  }
  if (cachedWebGLSupport !== null) {
    return cachedWebGLSupport;
  }
  try {
    if (!window.WebGLRenderingContext) {
      cachedWebGLSupport = false;
      return false;
    }
    const canvas = document.createElement("canvas");
    const gl = canvas.getContext("webgl2") || canvas.getContext("webgl");
    const supported = Boolean(gl);
    if (gl && "getExtension" in gl) {
      // Immediately release the one-time probe context from Chrome's active WebGL pool.
      gl.getExtension("WEBGL_lose_context")?.loseContext();
    }
    cachedWebGLSupport = supported;
    return supported;
  } catch {
    cachedWebGLSupport = false;
    return false;
  }
}

export function prefersReducedMotion(): boolean {
  if (typeof window === "undefined" || typeof window.matchMedia !== "function") {
    return false;
  }
  return window.matchMedia("(prefers-reduced-motion: reduce)").matches;
}
