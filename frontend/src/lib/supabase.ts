import { createClient, type Session, type SupabaseClient } from "@supabase/supabase-js";

const SUPABASE_URL = import.meta.env.VITE_SUPABASE_URL ?? "";
const SUPABASE_ANON_KEY = import.meta.env.VITE_SUPABASE_ANON_KEY ?? "";
const DEMO_SESSION_STORAGE_KEY = "sentinel.dev_demo_session.v1";

export interface AuthEnvFlags {
  PROD?: boolean;
  VITE_ENABLE_MOCK_FALLBACK?: string;
  VITE_ENABLE_DEMO_AUTH?: string;
  VITE_SUPABASE_URL?: string;
  VITE_SUPABASE_ANON_KEY?: string;
}

function getRuntimeEnv(override?: AuthEnvFlags): AuthEnvFlags {
  if (override) return override;
  return {
    PROD: import.meta.env.PROD,
    VITE_ENABLE_MOCK_FALLBACK: import.meta.env.VITE_ENABLE_MOCK_FALLBACK,
    VITE_ENABLE_DEMO_AUTH: import.meta.env.VITE_ENABLE_DEMO_AUTH,
    VITE_SUPABASE_URL: SUPABASE_URL,
    VITE_SUPABASE_ANON_KEY: SUPABASE_ANON_KEY,
  };
}

/** Check whether public Supabase configuration contains real project credentials. */
export function isSupabaseConfigured(envOverride?: AuthEnvFlags): boolean {
  const env = getRuntimeEnv(envOverride);
  const url = env.VITE_SUPABASE_URL ?? "";
  const anonKey = env.VITE_SUPABASE_ANON_KEY ?? "";
  return Boolean(
    url &&
      anonKey &&
      !url.includes("your-project-ref") &&
      !anonKey.includes("your_supabase_anon_key"),
  );
}

/**
 * Allow local mock fallback ONLY in non-production builds unless explicitly disabled.
 * Production builds (`import.meta.env.PROD`) strictly disable mock fallbacks so failures surface safely.
 */
export function isMockFallbackAllowed(envOverride?: AuthEnvFlags): boolean {
  const env = getRuntimeEnv(envOverride);
  if (env.PROD) {
    return false;
  }
  return env.VITE_ENABLE_MOCK_FALLBACK !== "false";
}

/**
 * Local demo authentication requires non-production mode and explicit permission.
 * Enabling mock fallback alone never auto-authenticates; operators must still initiate a demo session.
 */
export function isDemoAuthAllowed(envOverride?: AuthEnvFlags): boolean {
  const env = getRuntimeEnv(envOverride);
  if (env.PROD) {
    return false;
  }
  return isMockFallbackAllowed(env) && env.VITE_ENABLE_DEMO_AUTH !== "false";
}

let cachedClient: SupabaseClient | null = null;

/** Return a lazy-initialized Supabase browser client using public anon configuration only. */
export function getSupabaseClient(): SupabaseClient | null {
  if (!isSupabaseConfigured()) {
    return null;
  }
  if (!cachedClient) {
    cachedClient = createClient(SUPABASE_URL, SUPABASE_ANON_KEY, {
      auth: {
        persistSession: true,
        autoRefreshToken: true,
      },
    });
  }
  return cachedClient;
}

export interface AuthUserProfile {
  id: string;
  email: string;
  fullName: string;
  organizationId: string;
  organizationName: string;
  authSource: "supabase" | "demo_local";
  accessToken: string | null;
}

export const DEFAULT_DEMO_ORG_ID = "550e8400-e29b-41d4-a716-446655440000";

/** Verify whether the active profile represents an authorized operator or permitted dev demo session. */
export function isAuthorizedSession(
  profile: AuthUserProfile | null,
  demoAllowed = isDemoAuthAllowed(),
): boolean {
  if (!profile) return false;
  if (profile.authSource === "supabase") {
    return Boolean(profile.accessToken && profile.accessToken.trim().length > 0);
  }
  if (profile.authSource === "demo_local") {
    return demoAllowed;
  }
  return false;
}

/**
 * Determine whether protected dashboard data fetches may run for the current session state.
 * Public visitors and initializing sessions must never trigger protected API requests.
 */
export function shouldTriggerProtectedFetch({
  authLoading,
  user,
  demoAuthAllowed,
}: {
  authLoading: boolean;
  user: AuthUserProfile | null;
  demoAuthAllowed: boolean;
}): boolean {
  if (authLoading) return false;
  return isAuthorizedSession(user, demoAuthAllowed);
}

/** Restrict post-login redirects strictly to safe internal app routes (never external URLs or /auth loops). */
export function sanitizeRedirectPath(
  rawPath: string | null | undefined,
  fallback = "/dashboard",
): string {
  if (!rawPath) return fallback;
  const trimmed = rawPath.trim();
  if (!trimmed.startsWith("/") || trimmed.startsWith("//") || trimmed.includes("\\")) {
    return fallback;
  }
  if (trimmed === "/auth" || trimmed.startsWith("/auth?")) {
    return fallback;
  }
  return trimmed;
}

export function createDemoOperatorProfile(
  email = "nikhil@sentinel-ops.local",
  roleLabel = "Demo Operator",
): AuthUserProfile {
  return {
    id: "11111111-2222-3333-4444-555555555555",
    email,
    fullName: `Nikhil (${roleLabel})`,
    organizationId: DEFAULT_DEMO_ORG_ID,
    organizationName: "SENTINEL Ops Demo Org",
    authSource: "demo_local",
    accessToken: null,
  };
}

export function readStoredDemoSession(envOverride?: AuthEnvFlags): AuthUserProfile | null {
  if (typeof window === "undefined") return null;
  if (!isDemoAuthAllowed(envOverride)) {
    try {
      window.sessionStorage.removeItem(DEMO_SESSION_STORAGE_KEY);
    } catch {
      // ignore storage errors
    }
    return null;
  }
  try {
    const raw = window.sessionStorage.getItem(DEMO_SESSION_STORAGE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as AuthUserProfile;
    return isAuthorizedSession(parsed, true) && parsed.authSource === "demo_local" ? parsed : null;
  } catch {
    return null;
  }
}

export function writeStoredDemoSession(
  profile: AuthUserProfile,
  envOverride?: AuthEnvFlags,
): void {
  if (typeof window === "undefined" || !isDemoAuthAllowed(envOverride)) return;
  try {
    window.sessionStorage.setItem(DEMO_SESSION_STORAGE_KEY, JSON.stringify(profile));
  } catch {
    // ignore storage errors
  }
}

export function clearStoredDemoSession(): void {
  if (typeof window === "undefined") return;
  try {
    window.sessionStorage.removeItem(DEMO_SESSION_STORAGE_KEY);
  } catch {
    // ignore storage errors
  }
}

export function sessionToProfile(session: Session): AuthUserProfile {
  const metadata = session.user.user_metadata ?? {};
  return {
    id: session.user.id,
    email: session.user.email ?? "engineer@sentinel.local",
    fullName:
      typeof metadata.full_name === "string" && metadata.full_name.trim()
        ? metadata.full_name
        : (session.user.email?.split("@")[0] ?? "SRE Operator"),
    organizationId:
      typeof metadata.organization_id === "string" && metadata.organization_id.trim()
        ? metadata.organization_id
        : DEFAULT_DEMO_ORG_ID,
    organizationName:
      typeof metadata.organization_name === "string" && metadata.organization_name.trim()
        ? metadata.organization_name
        : "SENTINEL Ops Team",
    authSource: "supabase",
    accessToken: session.access_token,
  };
}

export function getPublicConfigSummary() {
  return {
    apiBaseUrl: import.meta.env.VITE_API_BASE_URL || "http://localhost:8000",
    supabaseConfigured: isSupabaseConfigured(),
    supabaseUrlPreview: isSupabaseConfigured()
      ? SUPABASE_URL
      : "Not configured (placeholder in .env)",
  };
}
