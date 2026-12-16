import { useState } from "react";
import {
  ArrowRight,
  Brain,
  CheckCircle2,
  FlaskConical,
  GitCompare,
  Lock,
  Play,
  RotateCcw,
  ShieldAlert,
} from "lucide-react";
import { Link, useNavigate } from "react-router-dom";
import { SentinelShieldLogo3D } from "@/animations/logo/SentinelShieldLogo3D";
import { AdaptiveCanvas } from "@/components/shared/AdaptiveCanvas";
import { BrandMarkStatic } from "@/components/shared/BrandMarkStatic";
import { SoundToggle } from "@/components/shared/SoundToggle";
import { ThemeToggle } from "@/components/shared/ThemeToggle";
import { Badge, Button } from "@/components/ui";
import { useMotionStore } from "@/stores/useMotionStore";
import { CinematicStoryPlayer } from "./CinematicStoryPlayer";
import type { StoryPlayerState } from "./storyPlayerState";

const CAPABILITY_ROWS = [
  {
    step: "01",
    title: "Structured incident intake",
    summary:
      "Capture service impact, deployment SHA, environment context, and raw error streams into typed incident records.",
  },
  {
    step: "02",
    title: "Hindsight historical recall",
    summary:
      "Retrieve organization-scoped resolutions, verified root causes, and failed remediation warnings from previous outages.",
  },
  {
    step: "03",
    title: "Evidence-grounded synthesis",
    summary:
      "Distinguish unverified AI hypotheses from engineer-confirmed evidence with transparent source citations.",
  },
  {
    step: "04",
    title: "Human-approved containment",
    summary:
      "Separate read-only diagnostics from destructive mitigation actions requiring explicit engineer approval.",
  },
];

const LIFECYCLE_STEPS = [
  { num: "1", title: "Incident intake", detail: "Structured payload & logs" },
  { num: "2", title: "Signal correlation", detail: "Timeline & affected node" },
  { num: "3", title: "Hindsight recall", detail: "Matched fixes & warnings" },
  { num: "4", title: "Controlled response", detail: "Operator authorization gate" },
  { num: "5", title: "Verified retain", detail: "Feedback strengthens next run" },
];

export function LandingPage() {
  const navigate = useNavigate();
  const shouldReduceMotion = useMotionStore((state) => state.shouldReduceMotion);
  const reducedMotion = shouldReduceMotion();

  const [playerState, setPlayerState] = useState<StoryPlayerState>(() =>
    reducedMotion ? "docked" : "loading",
  );
  const [heroDemoMemoryOn, setHeroDemoMemoryOn] = useState(true);
  const [logoReplaySeed, setLogoReplaySeed] = useState(0);

  return (
    <div className="min-h-screen overflow-x-clip bg-[var(--bg-canvas)] text-primary">
      {/* Opening Story Player: Fullscreen throughout narrative -> 1.05s dock top-right on completion */}
      <CinematicStoryPlayer playerState={playerState} onStateChange={setPlayerState} />

      {/* Section 1: Minimal Matte Floating Navigation */}
      <header className="sticky top-0 z-30 border-b border-[var(--border-subtle)] bg-[var(--bg-canvas)]/95 backdrop-blur-sm">
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between gap-4 px-4 sm:px-6 lg:px-8">
          <Link to="/" className="flex shrink-0 items-center gap-2 focus-visible:outline-none">
            <BrandMarkStatic size="sm" variantType="navbar" showWordmark />
          </Link>

          <nav aria-label="Landing sections" className="hidden items-center gap-7 text-sm text-secondary md:flex">
            <a href="#capabilities" className="transition-colors hover:text-primary">
              Product
            </a>
            <a href="#hindsight" className="transition-colors hover:text-primary">
              Hindsight
            </a>
            <a href="#how-it-works" className="transition-colors hover:text-primary">
              How it works
            </a>
            <Link to="/simulations" className="transition-colors hover:text-primary">
              Simulations
            </Link>
          </nav>

          <div className="flex shrink-0 items-center gap-1.5 sm:gap-2.5">
            <ThemeToggle />
            <div className="hidden sm:block">
              <SoundToggle />
            </div>
            <Link
              to="/auth"
              className="hidden rounded-lg px-3 py-1.5 text-xs font-medium text-secondary transition-colors hover:text-primary sm:inline-flex"
            >
              Sign in
            </Link>
            <Button size="sm" className="whitespace-nowrap" onClick={() => navigate("/dashboard")}>
              <span className="sm:hidden">Console</span>
              <span className="hidden sm:inline">Launch console</span>
              <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
            </Button>
          </div>
        </div>
      </header>

      <main>
        {/* Section 2: Asymmetric Editorial Hero (Right top slot reserved strictly for docked player) */}
        <section className="mx-auto grid max-w-7xl gap-10 px-4 pb-16 pt-14 sm:px-6 sm:pt-20 lg:grid-cols-12 lg:px-8 lg:pb-24">
          <div className="space-y-6 lg:col-span-7">
            <p className="font-mono text-xs uppercase tracking-[0.14em] text-secondary">
              Incident Intelligence · Persistent Memory Architecture
            </p>

            <h1 className="font-display text-4xl font-semibold leading-[1.06] tracking-tight text-primary sm:text-5xl lg:text-[4rem]">
              Turn every incident into intelligence.
            </h1>

            <p className="max-w-xl text-base leading-relaxed text-secondary sm:text-lg">
              SENTINEL AI analyzes production incidents, recalls verified previous resolutions and
              failed mitigations via Hindsight Cloud, and supports controlled engineer response.
            </p>

            <div className="flex flex-wrap items-center gap-3 pt-1">
              <Button size="lg" onClick={() => navigate("/dashboard")}>
                <span>Explore demo</span>
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </Button>
              <a
                href="#how-it-works"
                className="inline-flex h-11 items-center justify-center rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface)] px-5 text-sm font-medium text-primary transition-colors hover:border-[var(--border-strong)] hover:bg-[var(--bg-elevated)]"
              >
                How it works
              </a>
              <button
                type="button"
                onClick={() => setPlayerState("replaying")}
                className="inline-flex h-11 items-center gap-2 rounded-lg px-3.5 text-sm font-medium text-secondary transition-colors hover:text-primary"
              >
                <Play className="h-3.5 w-3.5 text-accent" aria-hidden="true" />
                <span>Replay opening story</span>
              </button>
            </div>

            <p className="font-mono text-xs text-muted">
              SENTINEL AI · From Incident to Intelligence.
            </p>
          </div>

          {/* Right slot reserved cleanly for Top-Right Docked Story Player (zero competing big card) */}
          <div className="hidden items-start justify-end lg:col-span-5 lg:flex">
            {playerState === "closed" ? (
              <div className="flex h-[198px] w-[352px] flex-col items-start justify-between rounded-xl border border-dashed border-[var(--border-subtle)] bg-[var(--bg-secondary)] p-5">
                <span className="font-mono text-[11px] uppercase tracking-wider text-muted">
                  Opening Narrative Dock
                </span>
                <p className="text-xs leading-relaxed text-secondary">
                  Review the 12.5s Blender workstation-to-Hindsight incident walkthrough.
                </p>
                <Button size="sm" variant="outline" onClick={() => setPlayerState("replaying")}>
                  <Play className="h-3.5 w-3.5 text-accent" aria-hidden="true" />
                  <span>Replay walkthrough</span>
                </Button>
              </div>
            ) : (
              <div aria-hidden="true" className="h-[220px] w-[352px]" />
            )}
          </div>
        </section>

        {/* Section 3: Capabilities + Compact Independent Signature Mark */}
        <section
          id="capabilities"
          className="border-t border-[var(--border-subtle)] bg-[var(--bg-secondary)]"
        >
          <div className="mx-auto grid max-w-7xl gap-12 px-4 py-16 sm:px-6 lg:grid-cols-12 lg:px-8 lg:py-24">
            <div className="space-y-6 lg:col-span-5">
              <div className="space-y-3">
                <p className="font-mono text-xs uppercase tracking-[0.14em] text-accent">
                  Observe · Understand · Remember · Respond
                </p>
                <h2 className="font-display text-3xl font-semibold tracking-tight text-primary sm:text-4xl">
                  Built for investigation clarity, not alert noise.
                </h2>
                <p className="text-sm leading-relaxed text-secondary">
                  Every resolved incident becomes searchable structural knowledge across services,
                  releases, and teams—without overwriting human engineer authority.
                </p>
              </div>

              {/* Independent SENTINEL S-to-Shield Identity Mark */}
              <div className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-4">
                <div className="flex items-center justify-between pb-2">
                  <span className="font-mono text-[11px] text-muted">
                    SENTINEL S · Shield Monolith
                  </span>
                  <button
                    type="button"
                    onClick={() => setLogoReplaySeed((s) => s + 1)}
                    className="inline-flex items-center gap-1 text-[11px] font-medium text-secondary hover:text-primary"
                  >
                    <RotateCcw className="h-3 w-3" aria-hidden="true" />
                    <span>Animate mark</span>
                  </button>
                </div>
                <div className="h-[180px] w-full overflow-hidden rounded-lg bg-[#0D0E12]">
                  <AdaptiveCanvas
                    key={logoReplaySeed}
                    fallback={
                      <div className="flex h-full items-center justify-center">
                        <BrandMarkStatic size="lg" />
                      </div>
                    }
                    cameraPosition={[0, 0, 4.9]}
                    fov={44}
                    ariaLabel="SENTINEL S particle shield 3D signature mark"
                  >
                    <SentinelShieldLogo3D key={logoReplaySeed} loop />
                  </AdaptiveCanvas>
                </div>
              </div>
            </div>

            <div className="divide-y divide-[var(--border-subtle)] border-y border-[var(--border-subtle)] lg:col-span-7">
              {CAPABILITY_ROWS.map((row) => (
                <div key={row.step} className="grid gap-3 py-6 sm:grid-cols-12 sm:items-baseline">
                  <span className="font-mono text-xs text-muted sm:col-span-2">{row.step}</span>
                  <div className="space-y-1.5 sm:col-span-10">
                    <h3 className="font-display text-lg font-medium text-primary">{row.title}</h3>
                    <p className="text-sm leading-relaxed text-secondary">{row.summary}</p>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </section>

        {/* Section 4: Inline Hindsight Memory OFF vs ON Demonstration */}
        <section id="hindsight" className="border-t border-[var(--border-subtle)]">
          <div className="mx-auto max-w-7xl space-y-8 px-4 py-16 sm:px-6 lg:px-8 lg:py-24">
            <div className="flex flex-col items-start gap-5">
              <div className="max-w-2xl space-y-2.5">
                <p className="font-mono text-xs uppercase tracking-[0.14em] text-accent">
                  Hindsight Persistent Memory
                </p>
                <h2 className="font-display text-3xl font-semibold tracking-tight text-primary sm:text-4xl">
                  See why historical context outperforms stateless triage.
                </h2>
                <p className="text-sm leading-relaxed text-secondary">
                  Toggle Hindsight retrieval for a simulated `auth-edge` token replay incident. When
                  disabled, zero historical records are injected or fabricated.
                </p>
              </div>

              <div className="inline-flex max-w-full flex-wrap rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-secondary)] p-1">
                <button
                  type="button"
                  onClick={() => setHeroDemoMemoryOn(false)}
                  className={`rounded-md px-3.5 py-2 text-xs font-medium transition-colors ${
                    !heroDemoMemoryOn
                      ? "bg-[var(--bg-surface)] text-primary shadow-sm"
                      : "text-secondary hover:text-primary"
                  }`}
                >
                  Memory OFF (Stateless)
                </button>
                <button
                  type="button"
                  onClick={() => setHeroDemoMemoryOn(true)}
                  className={`rounded-md px-3.5 py-2 text-xs font-medium transition-colors ${
                    heroDemoMemoryOn
                      ? "bg-[var(--accent-button)] text-white shadow-sm"
                      : "text-secondary hover:text-primary"
                  }`}
                >
                  Hindsight Memory ON
                </button>
              </div>
            </div>

            <div className="grid gap-6 lg:grid-cols-2">
              {/* Left Pane: Stateless Output */}
              <div
                className={`rounded-xl border p-6 transition-colors ${
                  !heroDemoMemoryOn
                    ? "border-[var(--border-strong)] bg-[var(--bg-surface)]"
                    : "border-[var(--border-subtle)] bg-[var(--bg-secondary)] opacity-75"
                }`}
              >
                <div className="flex items-center justify-between gap-2 pb-4">
                  <span className="font-display text-base font-medium text-primary">
                    Without Hindsight (Stateless Model)
                  </span>
                  <Badge variant="neutral">memory_enabled = false</Badge>
                </div>
                <div className="space-y-3 border-t border-[var(--border-subtle)] pt-4 text-sm">
                  <p className="text-secondary">
                    <strong className="text-primary">AI Hypothesis:</strong> Abnormal edge session
                    traffic detected; inspect nginx access logs and rate-limit source IP.
                  </p>
                  <p className="flex items-start gap-2 rounded-lg border border-amber-500/35 bg-amber-500/10 p-3 text-xs text-amber-800 dark:text-amber-200">
                    <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
                    <span>
                      Blind spot: No knowledge that blocking the edge IP failed last month when the
                      attacker kept replaying an active OAuth refresh token family.
                    </span>
                  </p>
                  <p className="font-mono text-xs text-muted">
                    Recalled precedents: 0 · Verified historical match: none
                  </p>
                </div>
              </div>

              {/* Right Pane: Hindsight Memory Output */}
              <div
                className={`rounded-xl border p-6 transition-colors ${
                  heroDemoMemoryOn
                    ? "border-[var(--accent-primary)]/50 bg-[var(--bg-surface)]"
                    : "border-[var(--border-subtle)] bg-[var(--bg-secondary)] opacity-75"
                }`}
              >
                <div className="flex items-center justify-between gap-2 pb-4">
                  <span className="font-display text-base font-medium text-primary">
                    With Hindsight Memory ON
                  </span>
                  <Badge variant="indigo">2 Verified Citations</Badge>
                </div>
                <div className="space-y-3 border-t border-[var(--border-subtle)] pt-4 text-sm">
                  <div className="rounded-lg border border-emerald-500/35 bg-emerald-500/10 p-3 text-xs text-emerald-800 dark:text-emerald-200">
                    <div className="flex items-center gap-1.5 font-mono font-semibold">
                      <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                      <span>mem_sim_101 · 94% similarity · Verified Resolution</span>
                    </div>
                    <p className="mt-1">
                      Revoke the active OAuth refresh token family and rotate the signing key on{" "}
                      <code>auth-edge</code>.
                    </p>
                  </div>

                  <div className="rounded-lg border border-amber-500/35 bg-amber-500/10 p-3 text-xs text-amber-800 dark:text-amber-200">
                    <span className="font-mono font-semibold">
                      mem_sim_102 · Failed Fix Warning:
                    </span>{" "}
                    Edge IP block alone left existing refresh sessions valid across alternate exit
                    POPs.
                  </div>

                  <div className="flex items-center justify-between pt-1">
                    <span className="font-mono text-xs text-muted">
                      Evidence backed · Human approval required
                    </span>
                    <Link
                      to="/compare"
                      className="inline-flex items-center gap-1 text-xs font-medium text-accent hover:underline"
                    >
                      <GitCompare className="h-3.5 w-3.5" aria-hidden="true" />
                      <span>Open full comparison</span>
                    </Link>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* Section 5: Connected Incident Lifecycle & Product Access */}
        <section
          id="how-it-works"
          className="border-t border-[var(--border-subtle)] bg-[var(--bg-secondary)]"
        >
          <div className="mx-auto max-w-7xl space-y-10 px-4 py-16 sm:px-6 lg:px-8 lg:py-24">
            <div className="max-w-2xl space-y-2">
              <p className="font-mono text-xs uppercase tracking-[0.14em] text-secondary">
                Feedback Loop
              </p>
              <h2 className="font-display text-3xl font-semibold tracking-tight text-primary">
                Continuous incident learning loop.
              </h2>
            </div>

            <div className="grid gap-4 md:grid-cols-5">
              {LIFECYCLE_STEPS.map((item) => (
                <div
                  key={item.num}
                  className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-4"
                >
                  <span className="font-mono text-xs text-accent">0{item.num}</span>
                  <p className="mt-2 font-display text-sm font-medium text-primary">{item.title}</p>
                  <p className="mt-1 text-xs text-secondary">{item.detail}</p>
                </div>
              ))}
            </div>

            <div className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-6">
              <div className="space-y-1">
                <h3 className="font-display text-xl font-medium text-primary">
                  Ready to inspect live workflows or safe attack simulations?
                </h3>
                <p className="text-sm text-secondary">
                  Test real API contracts, Hindsight Memory toggles, and six isolated threat
                  scenarios.
                </p>
              </div>
              <div className="flex flex-wrap gap-3">
                <Button onClick={() => navigate("/dashboard")}>
                  <Brain className="h-4 w-4" aria-hidden="true" />
                  <span>Open Operations Console</span>
                </Button>
                <Button variant="outline" onClick={() => navigate("/simulations")}>
                  <FlaskConical className="h-4 w-4" aria-hidden="true" />
                  <span>Simulation Lab</span>
                </Button>
                <Button variant="outline" onClick={() => navigate("/auth")}>
                  <Lock className="h-4 w-4" aria-hidden="true" />
                  <span>Vault Sign In</span>
                </Button>
              </div>
            </div>
          </div>
        </section>
      </main>

      {/* Section 6: Quiet Architectural Footer */}
      <footer className="border-t border-[var(--border-subtle)] bg-[var(--bg-canvas)]">
        <div className="mx-auto flex max-w-7xl flex-col justify-between gap-4 px-4 py-8 text-xs text-secondary sm:flex-row sm:items-center sm:px-6 lg:px-8">
          <div className="space-y-1">
            <p className="font-medium text-primary">
              SENTINEL AI · From Incident to Intelligence
            </p>
            <p className="text-muted">
              Frontend gracefully connects to FastAPI backend when online or runs cleanly in
              explicitly labeled local demo mode. All simulations use isolated mock data.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-4">
            <Link to="/dashboard" className="hover:text-primary">
              Console
            </Link>
            <Link to="/compare" className="hover:text-primary">
              Memory Comparison
            </Link>
            <Link to="/simulations" className="hover:text-primary">
              Simulations
            </Link>
            <Link to="/auth" className="hover:text-primary">
              Auth Portal
            </Link>
          </div>
        </div>
      </footer>
    </div>
  );
}
