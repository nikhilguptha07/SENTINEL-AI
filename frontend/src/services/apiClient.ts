import type {
  AnalyzeIncidentRequest,
  ApiErrorEnvelope,
  CreateIncidentRequest,
  DemoCompareRequest,
  DemoCompareResponse,
  HealthResponse,
  Incident,
  IncidentAnalysisResponse,
  IncidentDetailResponse,
  IncidentListResponse,
  IncidentMemoriesResponse,
  IncidentStatus,
  OperationalMetricsResponse,
  Severity,
  SubmitFeedbackRequest,
  SubmitFeedbackResponse,
} from "@/types/api";

export interface ListIncidentsParams {
  organization_id?: string;
  service_name?: string;
  status?: IncidentStatus;
  severity?: Severity;
  limit?: number;
  offset?: number;
}

export interface SentinelApiClient {
  getHealth(): Promise<HealthResponse>;
  listIncidents(params?: ListIncidentsParams): Promise<IncidentListResponse>;
  getIncidentDetail(incidentId: string): Promise<IncidentDetailResponse>;
  createIncident(payload: CreateIncidentRequest): Promise<Incident>;
  analyzeIncident(
    incidentId: string,
    payload: AnalyzeIncidentRequest,
  ): Promise<IncidentAnalysisResponse>;
  submitFeedback(
    incidentId: string,
    payload: SubmitFeedbackRequest,
  ): Promise<SubmitFeedbackResponse>;
  getIncidentMemories(incidentId: string, refresh?: boolean): Promise<IncidentMemoriesResponse>;
  compareDemo(payload: DemoCompareRequest): Promise<DemoCompareResponse>;
  getMetrics(organizationId?: string): Promise<OperationalMetricsResponse>;
}

export class SentinelApiError extends Error {
  status: number;
  code: string;
  details?: Record<string, unknown>;
  requestId?: string;

  constructor(
    message: string,
    status: number,
    code = "API_ERROR",
    details?: Record<string, unknown>,
    requestId?: string,
  ) {
    super(message);
    this.name = "SentinelApiError";
    this.status = status;
    this.code = code;
    this.details = details;
    this.requestId = requestId;
  }
}

export class HttpSentinelApiClient implements SentinelApiClient {
  private readonly baseUrl: string;
  private readonly getAccessToken: () => string | null;

  constructor(baseUrl: string, getAccessToken: () => string | null) {
    this.baseUrl = baseUrl.replace(/\/+$/, "");
    this.getAccessToken = getAccessToken;
  }

  private async request<T>(path: string, init: RequestInit = {}, requireAuth = true): Promise<T> {
    const headers = new Headers(init.headers);
    if (!headers.has("Content-Type") && init.body) {
      headers.set("Content-Type", "application/json");
    }

    if (requireAuth) {
      const token = this.getAccessToken();
      if (token) {
        headers.set("Authorization", `Bearer ${token}`);
      }
    }

    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), 15000);

    try {
      const response = await fetch(`${this.baseUrl}${path}`, {
        ...init,
        headers,
        signal: controller.signal,
      });

      if (!response.ok) {
        let parsedError: ApiErrorEnvelope | null = null;
        try {
          parsedError = (await response.json()) as ApiErrorEnvelope;
        } catch {
          parsedError = null;
        }
        throw new SentinelApiError(
          parsedError?.error?.message ?? `Request failed with status ${response.status}`,
          response.status,
          parsedError?.error?.code ?? "HTTP_ERROR",
          parsedError?.error?.details,
          parsedError?.error?.request_id,
        );
      }

      return (await response.json()) as T;
    } catch (error) {
      if (error instanceof SentinelApiError) {
        throw error;
      }
      if (error instanceof DOMException && error.name === "AbortError") {
        throw new SentinelApiError("Backend request timed out after 15s.", 504, "TIMEOUT");
      }
      throw new SentinelApiError(
        error instanceof Error ? error.message : "Network error connecting to SENTINEL backend.",
        0,
        "NETWORK_ERROR",
      );
    } finally {
      clearTimeout(timeoutId);
    }
  }

  getHealth(): Promise<HealthResponse> {
    return this.request<HealthResponse>("/health", { method: "GET" }, false);
  }

  listIncidents(params: ListIncidentsParams = {}): Promise<IncidentListResponse> {
    const search = new URLSearchParams();
    if (params.organization_id) search.set("organization_id", params.organization_id);
    if (params.service_name) search.set("service_name", params.service_name);
    if (params.status) search.set("status", params.status);
    if (params.severity) search.set("severity", params.severity);
    if (params.limit !== undefined) search.set("limit", String(params.limit));
    if (params.offset !== undefined) search.set("offset", String(params.offset));
    const qs = search.toString();
    return this.request<IncidentListResponse>(`/api/v1/incidents${qs ? `?${qs}` : ""}`);
  }

  getIncidentDetail(incidentId: string): Promise<IncidentDetailResponse> {
    return this.request<IncidentDetailResponse>(`/api/v1/incidents/${incidentId}`);
  }

  createIncident(payload: CreateIncidentRequest): Promise<Incident> {
    return this.request<Incident>("/api/v1/incidents", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  }

  analyzeIncident(
    incidentId: string,
    payload: AnalyzeIncidentRequest,
  ): Promise<IncidentAnalysisResponse> {
    return this.request<IncidentAnalysisResponse>(`/api/v1/incidents/${incidentId}/analyze`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
  }

  submitFeedback(
    incidentId: string,
    payload: SubmitFeedbackRequest,
  ): Promise<SubmitFeedbackResponse> {
    return this.request<SubmitFeedbackResponse>(`/api/v1/incidents/${incidentId}/feedback`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
  }

  getIncidentMemories(incidentId: string, refresh = false): Promise<IncidentMemoriesResponse> {
    const qs = refresh ? "?refresh=true" : "";
    return this.request<IncidentMemoriesResponse>(`/api/v1/incidents/${incidentId}/memories${qs}`);
  }

  compareDemo(payload: DemoCompareRequest): Promise<DemoCompareResponse> {
    return this.request<DemoCompareResponse>("/api/v1/demo/compare", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  }

  getMetrics(organizationId?: string): Promise<OperationalMetricsResponse> {
    const qs = organizationId ? `?organization_id=${encodeURIComponent(organizationId)}` : "";
    return this.request<OperationalMetricsResponse>(`/api/v1/metrics${qs}`);
  }
}
