import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { PAGE_TO_PATH, PATH_TO_PAGE } from "@/app/routes";
import { type AppPage, SentinelContext } from "@/hooks/useSentinelStore";
import {
  type AuthUserProfile,
  buildSignUpMetadata,
  clearStoredDemoSession,
  createDemoOperatorProfile,
  DEFAULT_DEMO_ORG_ID,
  getSupabaseClient,
  isAuthorizedSession,
  isDemoAuthAllowed,
  isMockFallbackAllowed,
  isSupabaseConfigured,
  isUuid,
  readStoredDemoSession,
  resolveUserOrganizationFromSupabase,
  sessionToProfile,
  shouldTriggerProtectedFetch,
  writeStoredDemoSession,
} from "@/lib/supabase";
import { INCIDENT_B_ID } from "@/services/mockApiAdapter";
import { SentinelApiError } from "@/services/httpClient";
import { SentinelService } from "@/services/sentinelService";
import type {
  AdapterMode,
  AnalyzeIncidentRequest,
  CreateIncidentRequest,
  DataSourceOrigin,
  DemoCompareResponse,
  HealthResponse,
  IncidentAnalysisResponse,
  IncidentDetailResponse,
  IncidentSummaryItem,
  MemoryReferenceItem,
  OperationalMetricsResponse,
  SubmitFeedbackRequest,
  SubmitFeedbackResponse,
} from "@/types/api";

function isSameAuthProfile(a: AuthUserProfile | null, b: AuthUserProfile | null): boolean {
  if (a === b) return true;
  if (!a || !b) return false;
  return (
    a.id === b.id &&
    a.authSource === b.authSource &&
    a.accessToken === b.accessToken &&
    a.organizationId === b.organizationId
  );
}

export function SentinelProvider({ children }: { children: ReactNode }) {
  const location = useLocation();
  const navigate = useNavigate();

  const activePage: AppPage = PATH_TO_PAGE[location.pathname] ?? "overview";

  const setActivePage = useCallback(
    (page: AppPage) => {
      const targetPath = PAGE_TO_PATH[page] ?? "/dashboard";
      if (location.pathname !== targetPath) {
        navigate(targetPath);
      }
    },
    [location.pathname, navigate],
  );

  const mockAllowed = isMockFallbackAllowed();
  const demoAuthAllowed = isDemoAuthAllowed();

  // Enabling mock fallback alone never auto-authenticates: initial demo state restores ONLY an
  // explicitly initiated dev demo session from tab sessionStorage, or starts unauthenticated (`null`).
  const [user, setUser] = useState<AuthUserProfile | null>(() => readStoredDemoSession());
  const [authLoading, setAuthLoading] = useState<boolean>(isSupabaseConfigured());
  const [authError, setAuthError] = useState<string | null>(null);
  const [sessionExpired, setSessionExpired] = useState<boolean>(false);

  const [adapterMode, setAdapterModeState] = useState<AdapterMode>(
    mockAllowed ? "auto" : "live",
  );
  const [dataOrigin, setDataOrigin] = useState<DataSourceOrigin>(
    mockAllowed ? "mock_adapter" : "live_backend",
  );
  const [backendHealth, setBackendHealth] = useState<HealthResponse | null>(null);
  const [statusBanner, setStatusBanner] = useState<string | null>(null);

  const [incidents, setIncidents] = useState<IncidentSummaryItem[]>([]);
  const [incidentDetails, setIncidentDetails] = useState<Record<string, IncidentDetailResponse>>({});
  const [memoriesByIncident, setMemoriesByIncident] = useState<
    Record<string, MemoryReferenceItem[]>
  >({});
  const [metrics, setMetrics] = useState<OperationalMetricsResponse | null>(null);
  const [selectedIncidentId, setSelectedIncidentId] = useState<string>("");
  const [lastComparison, setLastComparison] = useState<DemoCompareResponse | null>(null);

  const [loadingData, setLoadingData] = useState<boolean>(false);
  const [actionLoading, setActionLoading] = useState<boolean>(false);
  const [actionError, setActionError] = useState<string | null>(null);

  const userRef = useRef<AuthUserProfile | null>(user);
  userRef.current = user;

  const tokenRef = useRef<string | null>(null);
  tokenRef.current = user?.accessToken ?? null;

  const selectedIncidentIdRef = useRef<string>(selectedIncidentId);
  selectedIncidentIdRef.current = selectedIncidentId;

  const sessionEpochRef = useRef<number>(0);
  const authOperationIdRef = useRef<number>(0);
  const lastDashboardKeyRef = useRef<string>("");
  const refreshInFlightRef = useRef<Promise<void> | null>(null);

  const service = useMemo(() => {
    const apiBaseUrl = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";
    return new SentinelService(apiBaseUrl, () => tokenRef.current, adapterMode, mockAllowed);
  }, [adapterMode, mockAllowed]);

  const resetSessionData = useCallback(() => {
    sessionEpochRef.current += 1;
    lastDashboardKeyRef.current = "";
    refreshInFlightRef.current = null;
    setBackendHealth(null);
    setStatusBanner(null);
    setIncidents([]);
    setIncidentDetails({});
    setMemoriesByIncident({});
    setMetrics(null);
    setLastComparison(null);
    setSelectedIncidentId("");
    setActionError(null);
    setActionLoading(false);
    setLoadingData(false);
  }, []);

  const handleSessionExpired = useCallback(
    (message = "Your operator session expired or was revoked. Please sign in again.") => {
      authOperationIdRef.current += 1;
      clearStoredDemoSession();
      const previousAuthSource = userRef.current?.authSource;
      userRef.current = null;
      resetSessionData();
      setSessionExpired(true);
      setAuthError(message);
      setUser(null);

      if (previousAuthSource === "supabase") {
        const client = getSupabaseClient();
        if (client) {
          void client.auth.signOut({ scope: "local" }).catch(() => {});
        }
      }
    },
    [resetSessionData],
  );

  const handleProtectedError = useCallback(
    (error: unknown, fallbackMessage: string, epoch: number): boolean => {
      if (epoch !== sessionEpochRef.current) {
        return true;
      }
      if (error instanceof SentinelApiError && error.status === 401) {
        handleSessionExpired("Your operator session expired or was revoked. Please sign in again.");
        return true;
      }
      setActionError(error instanceof Error ? error.message : fallbackMessage);
      return false;
    },
    [handleSessionExpired],
  );

  const applyAuthenticatedProfile = useCallback(
    (nextProfile: AuthUserProfile) => {
      if (isSameAuthProfile(userRef.current, nextProfile)) {
        return;
      }
      sessionEpochRef.current += 1;
      refreshInFlightRef.current = null;
      userRef.current = nextProfile;
      setSessionExpired(false);
      setAuthError(null);
      setActionError(null);
      setUser(nextProfile);
    },
    [],
  );

  const applySupabaseSession = useCallback(
    async (
      client: NonNullable<ReturnType<typeof getSupabaseClient>>,
      session: Parameters<typeof sessionToProfile>[0],
      isCancelled?: () => boolean,
    ): Promise<boolean> => {
      const opId = ++authOperationIdRef.current;
      const baseProfile = sessionToProfile(session);
      const resolvedOrg = await resolveUserOrganizationFromSupabase(client, session.user.id);
      if (isCancelled?.() || opId !== authOperationIdRef.current) {
        return false;
      }
      const hydratedProfile: AuthUserProfile = resolvedOrg
        ? {
            ...baseProfile,
            organizationId: resolvedOrg.organizationId,
            organizationName: resolvedOrg.organizationName ?? baseProfile.organizationName,
          }
        : baseProfile;
      applyAuthenticatedProfile(hydratedProfile);
      return true;
    },
    [applyAuthenticatedProfile],
  );

  useEffect(() => {
    const client = getSupabaseClient();
    if (!client) {
      setAuthLoading(false);
      return;
    }

    let mounted = true;
    client.auth
      .getSession()
      .then(async ({ data, error }) => {
        if (!mounted) return;
        if (error) {
          clearStoredDemoSession();
          resetSessionData();
          setUser(null);
          setAuthError(error.message);
        } else if (data.session) {
          clearStoredDemoSession();
          await applySupabaseSession(client, data.session, () => !mounted);
        } else {
          const demoProfile = readStoredDemoSession();
          setUser(demoProfile);
        }
        if (mounted) {
          setAuthLoading(false);
        }
      })
      .catch((err) => {
        if (!mounted) return;
        setAuthError(err instanceof Error ? err.message : "Failed to initialize auth session.");
        setAuthLoading(false);
      });

    const { data: listener } = client.auth.onAuthStateChange((_event, session) => {
      if (!mounted) return;
      if (session) {
        clearStoredDemoSession();
        void applySupabaseSession(client, session, () => !mounted);
      } else if (userRef.current?.authSource === "supabase") {
        userRef.current = null;
        resetSessionData();
        setUser(null);
      }
    });

    return () => {
      mounted = false;
      authOperationIdRef.current += 1;
      listener.subscription.unsubscribe();
    };
  }, [applySupabaseSession, resetSessionData]);

  const refreshDashboard = useCallback(async () => {
    if (!isAuthorizedSession(userRef.current, isDemoAuthAllowed())) {
      setLoadingData(false);
      return;
    }
    if (refreshInFlightRef.current) {
      return refreshInFlightRef.current;
    }

    const epoch = sessionEpochRef.current;
    const orgId = userRef.current?.organizationId?.trim() || undefined;
    setLoadingData(true);
    setActionError(null);

    const run = (async () => {
      try {
        const [healthRes, listRes, metricsRes] = await Promise.all([
          service.getHealth(),
          service.listIncidents({ limit: 50 }),
          service.getMetrics(orgId),
        ]);
        if (
          epoch !== sessionEpochRef.current ||
          !isAuthorizedSession(userRef.current, isDemoAuthAllowed())
        ) {
          return;
        }

        const activeProfile = userRef.current;
        const resolvedMetricsOrgId = metricsRes.data.organization_id?.trim();
        if (
          activeProfile &&
          activeProfile.authSource === "supabase" &&
          !activeProfile.organizationId &&
          metricsRes.origin === "live_backend" &&
          isUuid(resolvedMetricsOrgId)
        ) {
          const patchedProfile: AuthUserProfile = {
            ...activeProfile,
            organizationId: resolvedMetricsOrgId,
          };
          lastDashboardKeyRef.current = `${patchedProfile.id}:${patchedProfile.authSource}:${patchedProfile.organizationId}`;
          userRef.current = patchedProfile;
          setUser(patchedProfile);
        }

        setBackendHealth(healthRes.data);
        setIncidents(listRes.data.items);
        setMetrics(metricsRes.data);
        setDataOrigin(listRes.origin);
        setStatusBanner(listRes.fallbackWarning);

        const detailPairs = await Promise.all(
          listRes.data.items.slice(0, 12).map(async (item) => {
            const [detailRes, memRes] = await Promise.all([
              service.getIncidentDetail(item.incident_id),
              service.getIncidentMemories(item.incident_id),
            ]);
            return {
              id: item.incident_id,
              detail: detailRes.data,
              memories: memRes.data.items,
            };
          }),
        );
        if (
          epoch !== sessionEpochRef.current ||
          !isAuthorizedSession(userRef.current, isDemoAuthAllowed())
        ) {
          return;
        }

        const nextDetails: Record<string, IncidentDetailResponse> = {};
        const nextMemories: Record<string, MemoryReferenceItem[]> = {};
        for (const entry of detailPairs) {
          nextDetails[entry.id] = entry.detail;
          nextMemories[entry.id] = entry.memories;
        }
        setIncidentDetails(nextDetails);
        setMemoriesByIncident(nextMemories);

        const currentSelected = selectedIncidentIdRef.current;
        if (
          listRes.data.items.length > 0 &&
          (!currentSelected || !listRes.data.items.some((item) => item.incident_id === currentSelected))
        ) {
          setSelectedIncidentId(listRes.data.items[0].incident_id);
        }
      } catch (error) {
        handleProtectedError(error, "Failed to load dashboard data.", epoch);
      } finally {
        refreshInFlightRef.current = null;
        if (epoch === sessionEpochRef.current) {
          setLoadingData(false);
        }
      }
    })();

    refreshInFlightRef.current = run;
    return run;
  }, [handleProtectedError, service]);

  const sessionAuthorized = shouldTriggerProtectedFetch({
    authLoading,
    user,
    demoAuthAllowed,
  });

  useEffect(() => {
    if (!sessionAuthorized) {
      lastDashboardKeyRef.current = "";
      if (!authLoading) {
        setLoadingData(false);
      }
      return;
    }
    const dashboardKey = `${user?.id ?? ""}:${user?.authSource ?? ""}:${user?.organizationId ?? ""}`;
    if (lastDashboardKeyRef.current === dashboardKey) {
      return;
    }
    lastDashboardKeyRef.current = dashboardKey;
    void refreshDashboard();
  }, [authLoading, refreshDashboard, sessionAuthorized, user?.id, user?.authSource, user?.organizationId]);

  const setAdapterMode = useCallback(
    (mode: AdapterMode) => {
      service.setMode(mode);
      setAdapterModeState(service.getMode());
    },
    [service],
  );

  const loadIncidentDetail = useCallback(
    async (incidentId: string): Promise<IncidentDetailResponse | null> => {
      if (!isAuthorizedSession(userRef.current, isDemoAuthAllowed())) return null;
      const epoch = sessionEpochRef.current;
      try {
        const [detailRes, memRes] = await Promise.all([
          service.getIncidentDetail(incidentId),
          service.getIncidentMemories(incidentId),
        ]);
        if (epoch !== sessionEpochRef.current) return null;
        setIncidentDetails((prev) => ({ ...prev, [incidentId]: detailRes.data }));
        setMemoriesByIncident((prev) => ({ ...prev, [incidentId]: memRes.data.items }));
        return detailRes.data;
      } catch (error) {
        handleProtectedError(error, "Failed to load incident details.", epoch);
        return null;
      }
    },
    [handleProtectedError, service],
  );

  const createIncident = useCallback(
    async (
      payload: Omit<CreateIncidentRequest, "organization_id">,
    ): Promise<IncidentDetailResponse | null> => {
      if (!isAuthorizedSession(userRef.current, isDemoAuthAllowed())) return null;
      const epoch = sessionEpochRef.current;
      const resolvedOrgId =
        userRef.current?.organizationId?.trim() ||
        (userRef.current?.authSource === "demo_local" ? DEFAULT_DEMO_ORG_ID : "");
      if (!resolvedOrgId) {
        setActionError("Unable to determine your organization ID. Refresh your session and try again.");
        return null;
      }
      setActionLoading(true);
      setActionError(null);
      try {
        const createdRes = await service.createIncident({
          ...payload,
          organization_id: resolvedOrgId,
        });
        if (epoch !== sessionEpochRef.current) return null;
        const detail = await loadIncidentDetail(createdRes.data.incident_id);
        await refreshDashboard();
        if (epoch !== sessionEpochRef.current) return null;
        setSelectedIncidentId(createdRes.data.incident_id);
        return detail;
      } catch (error) {
        handleProtectedError(error, "Failed to create incident.", epoch);
        return null;
      } finally {
        if (epoch === sessionEpochRef.current) setActionLoading(false);
      }
    },
    [handleProtectedError, loadIncidentDetail, refreshDashboard, service],
  );

  const runAnalysis = useCallback(
    async (
      incidentId: string,
      payload: AnalyzeIncidentRequest,
    ): Promise<IncidentAnalysisResponse | null> => {
      if (!isAuthorizedSession(userRef.current, isDemoAuthAllowed())) return null;
      const epoch = sessionEpochRef.current;
      setActionLoading(true);
      setActionError(null);
      try {
        const res = await service.analyzeIncident(incidentId, payload);
        if (epoch !== sessionEpochRef.current) return null;
        setDataOrigin(res.origin);
        setStatusBanner(res.fallbackWarning);
        await loadIncidentDetail(incidentId);
        await refreshDashboard();
        return epoch === sessionEpochRef.current ? res.data : null;
      } catch (error) {
        handleProtectedError(error, "Incident analysis failed.", epoch);
        return null;
      } finally {
        if (epoch === sessionEpochRef.current) setActionLoading(false);
      }
    },
    [handleProtectedError, loadIncidentDetail, refreshDashboard, service],
  );

  const runComparison = useCallback(
    async (incidentId: string, includeReflect: boolean): Promise<DemoCompareResponse | null> => {
      if (!isAuthorizedSession(userRef.current, isDemoAuthAllowed())) return null;
      const epoch = sessionEpochRef.current;
      setActionLoading(true);
      setActionError(null);
      try {
        const res = await service.compareDemo({
          incident_id: incidentId,
          include_reflect: includeReflect,
        });
        if (epoch !== sessionEpochRef.current) return null;
        setDataOrigin(res.origin);
        setStatusBanner(res.fallbackWarning);
        setLastComparison(res.data);
        return res.data;
      } catch (error) {
        handleProtectedError(error, "Memory comparison failed.", epoch);
        return null;
      } finally {
        if (epoch === sessionEpochRef.current) setActionLoading(false);
      }
    },
    [handleProtectedError, service],
  );

  const submitFeedback = useCallback(
    async (
      incidentId: string,
      payload: SubmitFeedbackRequest,
    ): Promise<SubmitFeedbackResponse | null> => {
      if (!isAuthorizedSession(userRef.current, isDemoAuthAllowed())) return null;
      const epoch = sessionEpochRef.current;
      setActionLoading(true);
      setActionError(null);
      try {
        const res = await service.submitFeedback(incidentId, payload);
        if (epoch !== sessionEpochRef.current) return null;
        setDataOrigin(res.origin);
        setStatusBanner(res.fallbackWarning);
        await loadIncidentDetail(incidentId);
        await refreshDashboard();
        return epoch === sessionEpochRef.current ? res.data : null;
      } catch (error) {
        handleProtectedError(error, "Failed to submit feedback.", epoch);
        return null;
      } finally {
        if (epoch === sessionEpochRef.current) setActionLoading(false);
      }
    },
    [handleProtectedError, loadIncidentDetail, refreshDashboard, service],
  );

  const signInWithEmail = useCallback(
    async (email: string, password: string): Promise<boolean> => {
      setAuthError(null);
      setSessionExpired(false);
      const client = getSupabaseClient();
      if (!client) {
        setAuthError("Supabase public keys are not configured in frontend/.env.");
        return false;
      }
      const { data, error } = await client.auth.signInWithPassword({ email, password });
      if (error) {
        setAuthError(error.message);
        return false;
      }
      if (data.session) {
        clearStoredDemoSession();
        return applySupabaseSession(client, data.session);
      }
      return false;
    },
    [applySupabaseSession],
  );

  const signUpWithEmail = useCallback(
    async (
      email: string,
      password: string,
      fullName: string,
      organizationName?: string,
      joinDemoOrg?: boolean,
    ): Promise<boolean> => {
      setAuthError(null);
      setSessionExpired(false);
      const client = getSupabaseClient();
      if (!client) {
        setAuthError("Supabase public keys are not configured in frontend/.env.");
        return false;
      }
      const metadata = buildSignUpMetadata({
        fullName,
        organizationName,
        joinDemoOrg,
      });
      const { data, error } = await client.auth.signUp({
        email,
        password,
        options: {
          data: metadata,
        },
      });
      if (error) {
        setAuthError(error.message);
        return false;
      }
      if (data.session) {
        clearStoredDemoSession();
        return applySupabaseSession(client, data.session);
      }
      setAuthError("Check your email inbox to confirm your Supabase account.");
      return false;
    },
    [applySupabaseSession],
  );

  const continueInDemoMode = useCallback(
    (email = "nikhil@sentinel-ops.local", roleLabel = "Demo Operator"): boolean => {
      if (!isDemoAuthAllowed()) {
        setAuthError("Local demo authentication is disabled in production or restricted builds.");
        return false;
      }
      authOperationIdRef.current += 1;
      const demoProfile = createDemoOperatorProfile(email, roleLabel);
      writeStoredDemoSession(demoProfile);
      applyAuthenticatedProfile(demoProfile);
      setSelectedIncidentId(INCIDENT_B_ID);
      return true;
    },
    [applyAuthenticatedProfile],
  );

  const signOut = useCallback(async () => {
    authOperationIdRef.current += 1;
    clearStoredDemoSession();
    const client = getSupabaseClient();
    if (client) {
      try {
        await client.auth.signOut();
      } catch {
        // Always complete local state teardown even if network signOut fails
      }
    }
    userRef.current = null;
    resetSessionData();
    setSessionExpired(false);
    setAuthError(null);
    setUser(null);
    setActivePage("auth");
  }, [resetSessionData, setActivePage]);

  const resetMockDemo = useCallback(async () => {
    if (!isAuthorizedSession(userRef.current, isDemoAuthAllowed())) return;
    service.mockClient.reset();
    setLastComparison(null);
    await refreshDashboard();
  }, [refreshDashboard, service]);

  return (
    <SentinelContext.Provider
      value={{
        activePage,
        setActivePage,
        user,
        authLoading,
        authError,
        sessionExpired,
        signInWithEmail,
        signUpWithEmail,
        continueInDemoMode,
        signOut,
        adapterMode,
        setAdapterMode,
        dataOrigin,
        backendHealth,
        statusBanner,
        incidents,
        incidentDetails,
        memoriesByIncident,
        metrics,
        selectedIncidentId,
        setSelectedIncidentId,
        lastComparison,
        loadingData,
        actionLoading,
        actionError,
        clearActionError: () => setActionError(null),
        refreshDashboard,
        loadIncidentDetail,
        createIncident,
        runAnalysis,
        runComparison,
        submitFeedback,
        resetMockDemo,
      }}
    >
      {children}
    </SentinelContext.Provider>
  );
}
