import { Link } from "react-router-dom";
import {
  Activity,
  ArrowRight,
  Cpu,
  GitCompare,
  Layers,
  Palette,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import { BrandMark } from "@/components/shared/BrandMark";
import { ThemeToggle } from "@/components/shared/ThemeToggle";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { useThemeStore } from "@/stores/useThemeStore";
import { THEME_PALETTES } from "@/themes/tokens";
import { prefersReducedMotion, supportsWebGL } from "@/utils/webgl";

const FOUNDATION_CAPABILITIES = [
  {
    icon: Palette,
    title: "60-30-10 Design Tokens",
    status: "Active",
    detail:
      "Centralized CSS variables switching seamlessly between Obsidian Dark (#08090B / #FF173D) and Crisp Light (#FAFAFC / #D90429).",
  },
  {
    icon: Layers,
    title: "Feature-Based Architecture",
    status: "Initialized",
    detail:
      "Modular layout across landing, authentication, dashboard, incidents, AI analyst, simulation lab, and shared Hindsight services.",
  },
  {
    icon: Cpu,
    title: "State, Query & HTTP Stack",
    status: "Configured",
    detail:
      "React 18 strict TypeScript with Zustand persisted theme state, TanStack Query, Axios interceptors, and React Router v7.",
  },
  {
    icon: Sparkles,
    title: "Progressive 3D & Motion Guard",
    status: "Ready for Phase 02",
    detail:
      "Reduced-motion media query support and safe WebGL capability detection active before Three.js / R3F scene loading.",
  },
];

export function FoundationScreen() {
  const theme = useThemeStore((state) => state.theme);
  const palette = THEME_PALETTES[theme];
  const webglAvailable = supportsWebGL();
  const reducedMotion = prefersReducedMotion();

  return (
    <div className="relative min-h-screen overflow-hidden bg-canvas text-primary">
      {/* Subtle radial atmospheric accent glow (restrained 10% accent budget) */}
      <div
        className="pointer-events-none absolute -top-40 left-1/2 h-[420px] w-[720px] -translate-x-1/2 rounded-full opacity-20 blur-3xl"
        style={{
          background:
            "radial-gradient(circle, var(--accent-primary) 0%, transparent 70%)",
        }}
        aria-hidden="true"
      />

      {/* Floating Glass Navbar */}
      <header className="sticky top-4 z-30 mx-auto max-w-6xl px-4">
        <div className="glass-panel flex flex-wrap items-center justify-between gap-3 rounded-2xl px-4 py-3 sm:px-6">
          <div className="flex items-center gap-3">
            <BrandMark size="sm" />
            <div>
              <span className="font-display text-sm font-bold tracking-wider text-primary">
                SENTINEL AI
              </span>
              <p className="text-[11px] text-secondary">Phase 01 · Frontend Foundation</p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <ThemeToggle />
            {import.meta.env.DEV ? (
              <Link to="/design-system">
                <Button variant="glass" size="sm">
                  <Palette className="h-3.5 w-3.5 text-accent" aria-hidden="true" />
                  <span>Design System</span>
                </Button>
              </Link>
            ) : null}
            <Link to="/compare">
              <Button variant="outline" size="sm">
                <GitCompare className="h-3.5 w-3.5 text-accent" aria-hidden="true" />
                <span>Memory ON/OFF</span>
              </Button>
            </Link>
            <Link to="/dashboard">
              <Button size="sm">
                <span>Operations Console</span>
                <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
              </Button>
            </Link>
          </div>
        </div>
      </header>

      {/* Main Foundation Hero */}
      <main className="relative z-10 mx-auto max-w-6xl px-4 pb-16 pt-12 sm:pt-16">
        <section className="mx-auto flex max-w-3xl flex-col items-center text-center">
          <div className="mb-6">
            <BrandMark size="lg" />
          </div>

          <Badge variant="rose" className="mb-4 px-3 py-1 font-mono text-[11px]">
            <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
            <span>PHASE 01 FOUNDATION · HINDSIGHT INTEGRATION READY</span>
          </Badge>

          <h1 className="font-display text-4xl font-extrabold tracking-wider text-primary sm:text-5xl md:text-6xl">
            SENTINEL <span className="text-accent">AI</span>
          </h1>

          <p className="mt-3 font-display text-base font-medium tracking-wide text-secondary sm:text-xl">
            From Incident to Intelligence.
          </p>

          <p className="mt-4 max-w-2xl text-sm leading-relaxed text-secondary">
            Hybrid AI-powered cybersecurity and incident response console combining structured
            triage, Hindsight persistent memory, and human-in-the-loop approval for high-risk
            remediation actions.
          </p>

          <div className="mt-7 flex flex-wrap items-center justify-center gap-3">
            <Link to="/dashboard">
              <Button size="lg">
                <Activity className="h-4 w-4" aria-hidden="true" />
                <span>Launch Operations Console</span>
              </Button>
            </Link>
            <Link to="/compare">
              <Button variant="outline" size="lg">
                <GitCompare className="h-4 w-4 text-accent" aria-hidden="true" />
                <span>View Hindsight ON/OFF Demo</span>
              </Button>
            </Link>
          </div>

          {/* Live Runtime Telemetry Pill (Strictly Observable Client Environment State) */}
          <div className="mt-6 flex flex-wrap items-center justify-center gap-2 font-mono text-[11px] text-secondary">
            <span className="rounded-md border border-[var(--border-subtle)] bg-surface px-2.5 py-1">
              Theme: {theme.toUpperCase()} ({palette.accent})
            </span>
            <span className="rounded-md border border-[var(--border-subtle)] bg-surface px-2.5 py-1">
              WebGL: {webglAvailable ? "Detected (Fallback Ready)" : "SVG Fallback Active"}
            </span>
            <span className="rounded-md border border-[var(--border-subtle)] bg-surface px-2.5 py-1">
              Motion: {reducedMotion ? "Reduced" : "Standard"}
            </span>
          </div>
        </section>

        {/* Bento Grid Status Section */}
        <section
          aria-label="Phase 01 Foundation Status"
          className="mt-14 grid gap-4 sm:grid-cols-2 lg:grid-cols-4"
        >
          {FOUNDATION_CAPABILITIES.map((item) => {
            const Icon = item.icon;
            return (
              <div
                key={item.title}
                className="glass-panel flex flex-col justify-between rounded-2xl p-5 transition-transform duration-200 hover:-translate-y-0.5"
              >
                <div>
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex h-9 w-9 items-center justify-center rounded-lg border border-accent/30 bg-accent/10 text-accent">
                      <Icon className="h-4 w-4" aria-hidden="true" />
                    </div>
                    <Badge variant="neutral" className="font-mono text-[10px]">
                      {item.status}
                    </Badge>
                  </div>
                  <h2 className="mt-4 font-display text-sm font-semibold text-primary">
                    {item.title}
                  </h2>
                  <p className="mt-2 text-xs leading-relaxed text-secondary">{item.detail}</p>
                </div>
              </div>
            );
          })}
        </section>
      </main>
    </div>
  );
}
