import { createClient, type Session, type SupabaseClient } from "@supabase/supabase-js";

const SUPABASE_URL = import.meta.env.VITE_SUPABASE_URL ?? "";
const SUPABASE_ANON_KEY = import.meta.env.VITE_SUPABASE_ANON_KEY ?? "";

/** Check whether public Supabase configuration contains real project credentials. */
export function isSupabaseConfigured(): boolean {
  return Boolean(
    SUPABASE_URL &&
      SUPABASE_ANON_KEY &&
      !SUPABASE_URL.includes("your-project-ref") &&
      !SUPABASE_ANON_KEY.includes("your_supabase_anon_key"),
  );
}

/**
 * Allow local mock fallback / demo auth ONLY in non-production builds unless explicitly disabled.
 * Production builds (`import.meta.env.PROD`) strictly disable mock fallbacks so failures surface safely.
 */
export function isMockFallbackAllowed(): boolean {
  if (import.meta.env.PROD) {
    return false;
  }
  return import.meta.env.VITE_ENABLE_MOCK_FALLBACK !== "false";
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
