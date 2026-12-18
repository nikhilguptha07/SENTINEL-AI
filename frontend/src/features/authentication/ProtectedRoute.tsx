import type { ReactNode } from "react";
import { Navigate, useLocation } from "react-router-dom";
import { SceneLoader } from "@/components/shared/SceneLoader";
import { useSentinelStore } from "@/hooks/useSentinelStore";
import { isAuthorizedSession, isDemoAuthAllowed, sanitizeRedirectPath } from "@/lib/supabase";

interface ProtectedRouteProps {
  children: ReactNode;
}

/**
 * Reusable authorization guard for operational console routes.
 * Displays a neutral initialization loader while verifying sessions and redirects
 * unauthorized visitors to `/auth` without mounting `<AppShell>` or protected pages.
 */
export function ProtectedRoute({ children }: ProtectedRouteProps) {
  const location = useLocation();
  const { user, authLoading, sessionExpired } = useSentinelStore();

  if (authLoading) {
    return (
      <div
        data-testid="auth-initializing"
        className="flex min-h-screen items-center justify-center bg-[var(--bg-canvas)] text-primary"
      >
        <SceneLoader label="Verifying operator session..." className="min-h-[240px]" />
      </div>
    );
  }

  const authorized = isAuthorizedSession(user, isDemoAuthAllowed());
  if (!authorized) {
    const requestedPath = `${location.pathname}${location.search}${location.hash}`;
    const safeRedirect = sanitizeRedirectPath(requestedPath, "/dashboard");
    const params = new URLSearchParams({ redirect: safeRedirect });
    if (sessionExpired) {
      params.set("reason", "session_expired");
    }
    return <Navigate to={`/auth?${params.toString()}`} replace />;
  }

  return <>{children}</>;
}
