import { CheckCircle2, RefreshCw, RotateCcw, Server, ShieldCheck, XCircle } from "lucide-react";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Select } from "@/components/ui/select";
import { useSentinelStore } from "@/hooks/useSentinelStore";
import { getPublicConfigSummary } from "@/lib/supabase";
import type { AdapterMode } from "@/types/api";

function CheckStatusBadge({ ok }: { ok: boolean }) {
  return (
    <Badge variant={ok ? "teal" : "neutral"}>
      {ok ? (
        <CheckCircle2 className="h-3 w-3" aria-hidden="true" />
      ) : (
        <XCircle className="h-3 w-3" aria-hidden="true" />
      )}
      <span>{ok ? "Configured / Ready" : "Not Configured"}</span>
    </Badge>
  );
}

export function SettingsPage() {
  const {
    adapterMode,
    setAdapterMode,
    dataOrigin,
    backendHealth,
    refreshDashboard,
    resetMockDemo,
    loadingData,
    user,
  } = useSentinelStore();

  const publicConfig = getPublicConfigSummary();

  return (
    <div className="mx-auto max-w-4xl space-y-5">
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Server className="h-4 w-4 text-cyan-400" aria-hidden="true" />
            <span>API Integration & Adapter Mode</span>
          </CardTitle>
          <CardDescription>
            Seamlessly switch between live FastAPI endpoints (`backend/`) and the replaceable
            in-browser Mock API Adapter during development.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-1.5">
              <label htmlFor="adapter-mode-select" className="text-xs font-medium text-slate-300">
                API Client Mode
              </label>
              <Select
                id="adapter-mode-select"
                value={adapterMode}
                onChange={(e) => setAdapterMode(e.target.value as AdapterMode)}
              >
                <option value="auto">Auto (Prefer Live API, fallback to Mock)</option>
                <option value="live">Live Backend API Only</option>
                <option value="mock">Mock Demo Adapter Only</option>
              </Select>
            </div>

            <div className="flex items-end gap-2">
              <Button
                variant="secondary"
                onClick={() => void refreshDashboard()}
                disabled={loadingData}
              >
                <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                <span>{loadingData ? "Checking..." : "Re-check Backend Health"}</span>
              </Button>

              {dataOrigin === "mock_adapter" ? (
                <Button variant="outline" onClick={() => void resetMockDemo()}>
                  <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>Reset Mock Data</span>
                </Button>
              ) : null}
            </div>
          </div>

          <Alert variant={dataOrigin === "live_backend" ? "success" : "info"}>
            Active Data Origin: <strong>{dataOrigin}</strong> · Configured Backend URL:{" "}
            <code className="font-mono">{publicConfig.apiBaseUrl}</code>
          </Alert>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Backend `/health` Diagnostics</CardTitle>
          <CardDescription>
            Live status reported by `GET /health` (or mock diagnostics when backend is offline)
          </CardDescription>
        </CardHeader>
        <CardContent className="grid gap-3 sm:grid-cols-2">
          <div className="flex items-center justify-between rounded-lg border border-navy-700 bg-navy-950/60 p-3 text-xs">
            <span>Service</span>
            <span className="font-mono text-cyan-300">{backendHealth?.service ?? "unknown"}</span>
          </div>
          <div className="flex items-center justify-between rounded-lg border border-navy-700 bg-navy-950/60 p-3 text-xs">
            <span>Environment</span>
            <span className="font-mono text-slate-200">
              {backendHealth?.environment ?? "unknown"}
            </span>
          </div>
          <div className="flex items-center justify-between rounded-lg border border-navy-700 bg-navy-950/60 p-3 text-xs">
            <span>Shared Memory Package</span>
            <CheckStatusBadge ok={Boolean(backendHealth?.checks.memory_module_importable)} />
          </div>
          <div className="flex items-center justify-between rounded-lg border border-navy-700 bg-navy-950/60 p-3 text-xs">
            <span>Groq LLM Configured</span>
            <CheckStatusBadge ok={Boolean(backendHealth?.checks.groq_configured)} />
          </div>
          <div className="flex items-center justify-between rounded-lg border border-navy-700 bg-navy-950/60 p-3 text-xs">
            <span>Hindsight Cloud Configured</span>
            <CheckStatusBadge ok={Boolean(backendHealth?.checks.hindsight_configured)} />
          </div>
          <div className="flex items-center justify-between rounded-lg border border-navy-700 bg-navy-950/60 p-3 text-xs">
            <span>Supabase Backend Configured</span>
            <CheckStatusBadge ok={Boolean(backendHealth?.checks.supabase_configured)} />
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <ShieldCheck className="h-4 w-4 text-teal-400" aria-hidden="true" />
            <span>Client Security & Public Configuration</span>
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-2 text-xs text-slate-300">
          <p>
            <strong>Frontend Public URL:</strong>{" "}
            <code className="font-mono text-cyan-300">{publicConfig.supabaseUrlPreview}</code>
          </p>
          <p>
            <strong>Active Organization:</strong>{" "}
            <code className="font-mono text-slate-200">{user?.organizationId ?? "None"}</code>
          </p>
          <p className="text-slate-400">
            Security guarantee: Server-side privileged credentials (Groq, Hindsight, and Supabase
            service-role keys) are strictly excluded from browser code and{" "}
            <code>VITE_*</code> environment variables.
          </p>
        </CardContent>
      </Card>
    </div>
  );
}
