import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { PAGE_TO_PATH, PATH_TO_PAGE } from "@/app/routes";
import { type AppPage, SentinelContext } from "@/hooks/useSentinelStore";
import {
  type AuthUserProfile,
  DEFAULT_DEMO_ORG_ID,
  getSupabaseClient,
  isMockFallbackAllowed,
  isSupabaseConfigured,
  sessionToProfile,
} from "@/lib/supabase";
import { INCIDENT_B_ID } from "@/services/mockApiAdapter";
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
  const [user, setUser] = useState<AuthUserProfile | null>(() =>
    mockAllowed && !isSupabaseConfigured()
      ? {
          id: "11111111-2222-3333-4444-555555555555",
          email: "nikhil@sentinel-ops.local",
          fullName: "Nikhil (Demo Operator)",
          organizationId: DEFAULT_DEMO_ORG_ID,
          organizationName: "SENTINEL Ops Demo Org",
          authSource: "demo_local",
          accessToken: null,
        }
      : null,
  );
  const [authLoading, setAuthLoading] = useState<boolean>(isSupabaseConfigured());
  const [authError, setAuthError] = useState<string | null>(null);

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
  const [selectedIncidentId, setSelectedIncidentId] = useState<string>(INCIDENT_B_ID);
  const [lastComparison, setLastComparison] = useState<DemoCompareResponse | null>(null);

  const [loadingData, setLoadingData] = useState<boolean>(true);
  const [actionLoading, setActionLoading] = useState<boolean>(false);
  const [actionError, setActionError] = useState<string | null>(null);

  const tokenRef = useRef<string | null>(null);
  tokenRef.current = user?.accessToken ?? null;

  const service = useMemo(() => {
    const apiBaseUrl = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";
    return new SentinelService(apiBaseUrl, () => tokenRef.current, adapterMode, mockAllowed);
  }, [adapterMode, mockAllowed]);

  useEffect(() => {
    const client = getSupabaseClient();
    if (!client) {
      setAuthLoading(false);
      return;
    }

    let mounted = true;
    client.auth.getSession().then(({ data, error }) => {
      if (!mounted) return;
      if (error) {
        setAuthError(error.message);
      } else if (data.session) {
        setUser(sessionToProfile(data.session));
      } else {
        setUser(null);
      }
      setAuthLoading(false);
    });

    const { data: listener } = client.auth.onAuthStateChange((_event, session) => {
      if (!mounted) return;
      if (session) {
        setUser(sessionToProfile(session));
      } else {
        setUser(null);
      }
    });

    return () => {
      mounted = false;
      listener.subscription.unsubscribe();
    };
  }, []);

  const refreshDashboard = useCallback(async () => {
    setLoadingData(true);
    setActionError(null);
    try {
      const [healthRes, listRes, metricsRes] = await Promise.all([
        service.getHealth(),
        service.listIncidents({ limit: 50 }),
        service.getMetrics(user?.organizationId),
      ]);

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

      const nextDetails: Record<string, IncidentDetailResponse> = {};
      const nextMemories: Record<string, MemoryReferenceItem[]> = {};
      for (const entry of detailPairs) {
        nextDetails[entry.id] = entry.detail;
        nextMemories[entry.id] = entry.memories;
      }
      setIncidentDetails(nextDetails);
      setMemoriesByIncident(nextMemories);

      if (
        listRes.data.items.length > 0 &&
        !listRes.data.items.some((item) => item.incident_id === selectedIncidentId)
      ) {
        setSelectedIncidentId(listRes.data.items[0].incident_id);
      }
    } catch (error) {
      setActionError(error instanceof Error ? error.message : "Failed to load dashboard data.");
    } finally {
      setLoadingData(false);
    }
  }, [selectedIncidentId, service, user?.organizationId]);

  useEffect(() => {
    void refreshDashboard();
  }, [refreshDashboard]);

  const setAdapterMode = useCallback(
    (mode: AdapterMode) => {
      service.setMode(mode);
      setAdapterModeState(mode);
    },
    [service],
  );

  const loadIncidentDetail = useCallback(
    async (incidentId: string): Promise<IncidentDetailResponse | null> => {
      try {
        const [detailRes, memRes] = await Promise.all([
          service.getIncidentDetail(incidentId),
          service.getIncidentMemories(incidentId),
        ]);
        setIncidentDetails((prev) => ({ ...prev, [incidentId]: detailRes.data }));
        setMemoriesByIncident((prev) => ({ ...prev, [incidentId]: memRes.data.items }));
        return detailRes.data;
      } catch (error) {
        setActionError(error instanceof Error ? error.message : "Failed to load incident details.");
        return null;
      }
    },
    [service],
  );

  const createIncident = useCallback(
    async (
      payload: Omit<CreateIncidentRequest, "organization_id">,
    ): Promise<IncidentDetailResponse | null> => {
      setActionLoading(true);
      setActionError(null);
      try {
        const createdRes = await service.createIncident({
          ...payload,
          organization_id: user?.organizationId ?? DEFAULT_DEMO_ORG_ID,
        });
        const detail = await loadIncidentDetail(createdRes.data.incident_id);
        await refreshDashboard();
        setSelectedIncidentId(createdRes.data.incident_id);
        return detail;
      } catch (error) {
        setActionError(error instanceof Error ? error.message : "Failed to create incident.");
        return null;
      } finally {
        setActionLoading(false);
      }
    },
    [loadIncidentDetail, refreshDashboard, service, user?.organizationId],
  );

  const runAnalysis = useCallback(
    async (
      incidentId: string,
      payload: AnalyzeIncidentRequest,
    ): Promise<IncidentAnalysisResponse | null> => {
      setActionLoading(true);
      setActionError(null);
      try {
        const res = await service.analyzeIncident(incidentId, payload);
        setDataOrigin(res.origin);
        setStatusBanner(res.fallbackWarning);
        await loadIncidentDetail(incidentId);
        await refreshDashboard();
        return res.data;
      } catch (error) {
        setActionError(error instanceof Error ? error.message : "Incident analysis failed.");
        return null;
      } finally {
        setActionLoading(false);
      }
    },
    [loadIncidentDetail, refreshDashboard, service],
  );

  const runComparison = useCallback(
    async (incidentId: string, includeReflect: boolean): Promise<DemoCompareResponse | null> => {
      setActionLoading(true);
      setActionError(null);
      try {
        const res = await service.compareDemo({
          incident_id: incidentId,
          include_reflect: includeReflect,
        });
        setDataOrigin(res.origin);
        setStatusBanner(res.fallbackWarning);
        setLastComparison(res.data);
        return res.data;
      } catch (error) {
        setActionError(error instanceof Error ? error.message : "Memory comparison failed.");
        return null;
      } finally {
        setActionLoading(false);
      }
    },
    [service],
  );

  const submitFeedback = useCallback(
    async (
      incidentId: string,
      payload: SubmitFeedbackRequest,
    ): Promise<SubmitFeedbackResponse | null> => {
      setActionLoading(true);
      setActionError(null);
      try {
        const res = await service.submitFeedback(incidentId, payload);
        setDataOrigin(res.origin);
        setStatusBanner(res.fallbackWarning);
        await loadIncidentDetail(incidentId);
        await refreshDashboard();
        return res.data;
      } catch (error) {
        setActionError(error instanceof Error ? error.message : "Failed to submit feedback.");
        return null;
      } finally {
        setActionLoading(false);
      }
    },
    [loadIncidentDetail, refreshDashboard, service],
  );

  const signInWithEmail = useCallback(
    async (email: string, password: string): Promise<boolean> => {
      setAuthError(null);
      const client = getSupabaseClient();
      if (!client) {
        setAuthError("Supabase public keys are not configured in frontend/.env — use Demo Mode.");
        return false;
      }
      setAuthLoading(true);
      const { data, error } = await client.auth.signInWithPassword({ email, password });
      setAuthLoading(false);
      if (error) {
        setAuthError(error.message);
        return false;
      }
      if (data.session) {
        setUser(sessionToProfile(data.session));
        setActivePage("overview");
      }
      return true;
    },
    [setActivePage],
  );

  const signUpWithEmail = useCallback(
    async (email: string, password: string, fullName: string): Promise<boolean> => {
      setAuthError(null);
      const client = getSupabaseClient();
      if (!client) {
        setAuthError("Supabase public keys are not configured in frontend/.env — use Demo Mode.");
        return false;
      }
      setAuthLoading(true);
      const { data, error } = await client.auth.signUp({
        email,
        password,
        options: {
          data: {
            full_name: fullName,
            organization_id: DEFAULT_DEMO_ORG_ID,
            organization_name: "SENTINEL Ops Team",
          },
        },
      });
      setAuthLoading(false);
      if (error) {
        setAuthError(error.message);
        return false;
      }
      if (data.session) {
        setUser(sessionToProfile(data.session));
        setActivePage("overview");
      } else {
        setAuthError("Check your email inbox to confirm your Supabase account.");
      }
      return true;
    },
    [setActivePage],
  );

  const continueInDemoMode = useCallback(
    (email = "nikhil@sentinel-ops.local") => {
      if (!mockAllowed) {
        setAuthError("Local demo authentication is disabled in production builds.");
        return;
      }
      setAuthError(null);
      setUser({
        id: "11111111-2222-3333-4444-555555555555",
        email,
        fullName: "Nikhil (Demo Operator)",
        organizationId: DEFAULT_DEMO_ORG_ID,
        organizationName: "SENTINEL Ops Demo Org",
        authSource: "demo_local",
        accessToken: null,
      });
      setActivePage("overview");
    },
    [mockAllowed, setActivePage],
  );

  const signOut = useCallback(async () => {
    const client = getSupabaseClient();
    if (client) {
      await client.auth.signOut();
    }
    setUser(null);
    setActivePage("auth");
  }, [setActivePage]);

  const resetMockDemo = useCallback(async () => {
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
