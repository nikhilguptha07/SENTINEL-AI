import { Suspense, lazy, useEffect, useState } from "react";
import {
  CheckCircle2,
  FlaskConical,
  Lock,
  Pause,
  Play,
  RotateCcw,
  ShieldAlert,
  StepForward,
} from "lucide-react";
import { SeverityBadge } from "@/components/common/SeverityBadge";
import { AdaptiveCanvas } from "@/components/shared/AdaptiveCanvas";
import { StatusIndicator } from "@/components/shared/StatusIndicator";
import { Alert, Badge, Button, Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui";
import { soundEngine } from "@/services/soundEngine";
import { useMotionStore } from "@/stores/useMotionStore";
import {
  SIMULATION_SCENARIOS,
  type SimulationPhase,
  type SimulationScenario,
} from "./scenarios";

const SimulationScene3D = lazy(() =>
  import("@/animations/simulations/SimulationScene3D").then((m) => ({
    default: m.SimulationScene3D,
  })),
);

const PHASE_SEQUENCE: SimulationPhase[] = [
  "idle",
  "attack",
  "analysis",
  "awaiting_approval",
  "contained",
  "recovered",
];

const PHASE_LABEL: Record<SimulationPhase, string> = {
  idle: "Baseline nominal",
  attack: "Simulated anomaly triggered",
  analysis: "AI synthesis & Hindsight lookup",
  awaiting_approval: "Awaiting human approval",
  contained: "Containment active (simulated)",
  recovered: "Recovered cleanly",
};

function SimulationFallback2D({
  scenario,
  phase,
}: {
  scenario: SimulationScenario;
  phase: SimulationPhase;
}) {
  const isContained = phase === "contained" || phase === "recovered";
  const isAlert = phase === "attack" || phase === "analysis" || phase === "awaiting_approval";
  return (
    <div className="flex h-full w-full flex-col items-center justify-center gap-3 p-6 text-center">
      <Badge variant={isContained ? "emerald" : isAlert ? "rose" : "indigo"}>
        {scenario.code} · {PHASE_LABEL[phase]}
      </Badge>
      <h3 className="font-display text-lg font-medium text-primary">{scenario.title}</h3>
      <p className="max-w-md text-xs text-secondary">{scenario.description}</p>
    </div>
  );
}

/**
 * Unified Scenario Explorer across all six isolated synthetic attack simulations.
 * High-risk containment remains gated behind explicit Admin/Operator confirmation (`awaiting_approval`).
 */
export function SimulationLabPage() {
  const shouldReduceMotion = useMotionStore((state) => state.shouldReduceMotion);
  const reducedMotion = shouldReduceMotion();

  const [selectedId, setSelectedId] = useState(SIMULATION_SCENARIOS[0].id);
  const [phaseIdx, setPhaseIdx] = useState(0);
  const [playing, setPlaying] = useState(false);

  const scenario =
    SIMULATION_SCENARIOS.find((item) => item.id === selectedId) ?? SIMULATION_SCENARIOS[0];
  const phase = PHASE_SEQUENCE[phaseIdx];

  useEffect(() => {
    setPhaseIdx(0);
    setPlaying(false);
  }, [selectedId]);

  useEffect(() => {
    if (!playing) return;
    // Pause strictly at human approval gate (`awaiting_approval` = index 4) until confirmed!
    if (phase === "awaiting_approval" || phase === "recovered") {
      setPlaying(false);
      return;
    }
    const timer = window.setTimeout(
      () => {
        const nextIdx = Math.min(PHASE_SEQUENCE.length - 1, phaseIdx + 1);
        setPhaseIdx(nextIdx);
        if (PHASE_SEQUENCE[nextIdx] === "attack") {
          soundEngine.play(scenario.soundCue);
        } else if (PHASE_SEQUENCE[nextIdx] === "recovered") {
          soundEngine.play("responseConfirm");
        }
      },
      reducedMotion ? 300 : 1150,
    );
    return () => window.clearTimeout(timer);
  }, [phase, phaseIdx, playing, reducedMotion, scenario.soundCue]);

  const handleStep = () => {
    setPlaying(false);
    if (phase === "awaiting_approval") return;
    setPhaseIdx((prev) => Math.min(PHASE_SEQUENCE.length - 1, prev + 1));
  };

  const handleApproveContainment = () => {
    setPhaseIdx(4);
    setPlaying(true);
    soundEngine.play("responseConfirm");
  };

  const handleReset = () => {
    setPlaying(false);
    setPhaseIdx(0);
  };

  const visibleLogsCount = Math.min(
    scenario.logs.length,
    phaseIdx === 0 ? 1 : phaseIdx === 1 ? 2 : phaseIdx === 2 ? 3 : scenario.logs.length,
  );

  return (
    <div className="space-y-5">
      <Alert variant="info" title="Isolated Synthetic Cybersecurity Simulation Sandbox">
        All six scenarios run inside deterministic browser state using synthetic telemetry only. No real
        network scans, malware payloads, or infrastructure mutations are executed.
      </Alert>

      {/* Single Clean Scenario Selector Tabs */}
      <div
        role="tablist"
        aria-label="Threat simulation scenarios"
        className="flex flex-wrap gap-2 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-secondary)] p-2"
      >
        {SIMULATION_SCENARIOS.map((item) => {
          const active = item.id === scenario.id;
          return (
            <button
              key={item.id}
              type="button"
              role="tab"
              aria-selected={active}
              onClick={() => setSelectedId(item.id)}
              className={`inline-flex items-center gap-2 rounded-lg px-3 py-2 text-xs font-medium transition-colors ${
                active
                  ? "bg-[var(--bg-surface)] text-primary shadow-sm ring-1 ring-[var(--accent-primary)]/45"
                  : "text-secondary hover:bg-[var(--bg-surface)]/60 hover:text-primary"
              }`}
            >
              <span className="font-mono text-[11px] text-accent">{item.code}</span>
              <span>{item.title.split(" — ")[0]}</span>
            </button>
          );
        })}
      </div>

      {/* Unified Scenario Explorer Workspace */}
      <div className="grid gap-6 lg:grid-cols-12">
        {/* Left: Large 16:9 3D Viewport + Playback Transport */}
        <Card className="border-[var(--border-subtle)] bg-[var(--bg-surface)] lg:col-span-7">
          <CardHeader className="flex-row flex-wrap items-center justify-between gap-2 space-y-0 border-b border-[var(--border-subtle)] pb-4">
            <div className="space-y-1">
              <div className="flex items-center gap-2">
                <span className="font-mono text-xs text-accent">{scenario.code}</span>
                <SeverityBadge severity={scenario.defaultSeverity} />
              </div>
              <CardTitle className="font-display text-lg font-medium text-primary">
                {scenario.title}
              </CardTitle>
              <CardDescription className="text-xs text-secondary">
                {scenario.subtitle}
              </CardDescription>
            </div>
            <StatusIndicator
              tone={
                phase === "contained" || phase === "recovered"
                  ? "online"
                  : phase === "idle"
                    ? "offline"
                    : "warning"
              }
              label={PHASE_LABEL[phase]}
            />
          </CardHeader>

          <CardContent className="space-y-4 pt-4">
            <div className="h-[340px] w-full overflow-hidden rounded-xl border border-[var(--border-subtle)] bg-[#0E1014] sm:h-[380px]">
              <AdaptiveCanvas
                fallback={<SimulationFallback2D scenario={scenario} phase={phase} />}
                cameraPosition={[0, 1.05, 3.25]}
                fov={42}
                ariaLabel={`${scenario.title} 3D simulation scene`}
                loadingLabel="Loading simulation asset..."
              >
                <Suspense fallback={null}>
                  <SimulationScene3D scenarioId={scenario.id} phase={phase} />
                </Suspense>
              </AdaptiveCanvas>
            </div>

            {/* Progress Stage Stepper */}
            <div className="grid grid-cols-6 gap-1">
              {PHASE_SEQUENCE.map((stepPhase, idx) => (
                <div
                  key={stepPhase}
                  className={`h-1.5 rounded-full transition-colors ${
                    idx <= phaseIdx
                      ? idx >= 4
                        ? "bg-emerald-500"
                        : idx >= 1 && idx <= 3
                          ? "bg-amber-400"
                          : "bg-accent"
                      : "bg-[var(--bg-elevated)]"
                  }`}
                  title={PHASE_LABEL[stepPhase]}
                />
              ))}
            </div>

            {/* Transport Controls */}
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex items-center gap-2">
                <Button
                  size="sm"
                  onClick={() => {
                    if (phase === "recovered") {
                      setPhaseIdx(0);
                    }
                    setPlaying((p) => !p);
                  }}
                  disabled={phase === "awaiting_approval"}
                >
                  {playing ? <Pause className="h-3.5 w-3.5" /> : <Play className="h-3.5 w-3.5" />}
                  <span>
                    {phase === "awaiting_approval"
                      ? "Approval Gate Paused"
                      : playing
                        ? "Pause"
                        : phase === "recovered"
                          ? "Replay"
                          : "Run Scenario"}
                  </span>
                </Button>

                <Button
                  size="sm"
                  variant="outline"
                  onClick={handleStep}
                  disabled={phase === "awaiting_approval" || phase === "recovered"}
                >
                  <StepForward className="h-3.5 w-3.5" />
                  <span>Next stage</span>
                </Button>

                <Button size="sm" variant="ghost" onClick={handleReset}>
                  <RotateCcw className="h-3.5 w-3.5" />
                  <span>Reset</span>
                </Button>
              </div>

              <span className="font-mono text-[11px] text-muted">
                Stage {phaseIdx + 1} / {PHASE_SEQUENCE.length}
              </span>
            </div>
          </CardContent>
        </Card>

        {/* Right: Structured Timeline, Evidence, Diagnosis & Approval Gate */}
        <Card className="border-[var(--border-subtle)] bg-[var(--bg-surface)] lg:col-span-5">
          <CardHeader className="border-b border-[var(--border-subtle)] pb-4">
            <CardTitle className="flex items-center gap-2 font-display text-base font-medium text-primary">
              <FlaskConical className="h-4 w-4 text-accent" aria-hidden="true" />
              <span>Scenario Telemetry & Response Gate</span>
            </CardTitle>
            <CardDescription className="text-xs text-secondary">
              Inspect evidence progression before authorizing simulated containment
            </CardDescription>
          </CardHeader>

          <CardContent className="space-y-4 pt-4">
            {/* Observed Simulation Log */}
            <div className="space-y-2">
              <p className="text-xs font-medium text-secondary">Synthetic Event Log</p>
              <div className="space-y-1.5 rounded-lg border border-[var(--border-subtle)] bg-[#0E1014] p-3 font-mono text-[11px] leading-relaxed text-[#D0D5DF]">
                {scenario.logs.slice(0, visibleLogsCount).map((line, i) => (
                  <p key={i}>{line}</p>
                ))}
              </div>
            </div>

            {/* AI Hypothesis Box */}
            <div className="space-y-1.5 border-t border-[var(--border-subtle)] pt-3">
              <div className="flex items-center justify-between gap-2">
                <p className="text-xs font-medium text-secondary">AI-Assisted Assessment</p>
                <Badge variant="amber">Simulated Hypothesis</Badge>
              </div>
              <p className="text-xs leading-relaxed text-primary">{scenario.aiSummary}</p>
            </div>

            {/* Human-Gated Containment Decision */}
            <div className="space-y-3 border-t border-[var(--border-subtle)] pt-3">
              <p className="text-xs font-medium text-secondary">Recommended Containment Action</p>
              <div className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-secondary)] p-3 text-xs text-primary">
                {scenario.recommendedAction}
              </div>

              {phaseIdx < 3 ? (
                <p className="flex items-center gap-2 text-xs text-muted">
                  <Lock className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>Play or step forward to reach human authorization gate.</span>
                </p>
              ) : phase === "awaiting_approval" ? (
                <div className="space-y-2 rounded-lg border border-amber-500/40 bg-amber-500/10 p-3.5">
                  <div className="flex items-center gap-2 text-xs font-semibold text-amber-800 dark:text-amber-200">
                    <ShieldAlert className="h-4 w-4 shrink-0" aria-hidden="true" />
                    <span>High-Impact Containment Requires Engineer Approval</span>
                  </div>
                  <Button className="w-full" onClick={handleApproveContainment}>
                    <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
                    <span>{scenario.approvalActionLabel}</span>
                  </Button>
                </div>
              ) : (
                <div className="space-y-1.5 rounded-lg border border-emerald-500/35 bg-emerald-500/10 p-3.5 text-xs text-emerald-800 dark:text-emerald-200">
                  <div className="flex items-center gap-1.5 font-semibold">
                    <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
                    <span>Simulated Containment Executed</span>
                  </div>
                  <p>{scenario.recoverySummary}</p>
                </div>
              )}
            </div>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
