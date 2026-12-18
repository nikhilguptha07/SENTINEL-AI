import { useState } from "react";
import { Link } from "react-router-dom";
import {
  Activity,
  ArrowLeft,
  Bell,
  CheckCircle2,
  Cpu,
  Layers,
  Lock,
  Palette,
  ShieldAlert,
  Sparkles,
} from "lucide-react";
import { SeverityBadge, StatusBadge } from "@/components/common/SeverityBadge";
import { BrandMarkAnimated } from "@/components/shared/BrandMarkAnimated";
import { BrandMarkStatic } from "@/components/shared/BrandMarkStatic";
import { ThemeToggle } from "@/components/shared/ThemeToggle";
import {
  Alert,
  Badge,
  Button,
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
  Dialog,
  FloatingGlassNav,
  FormField,
  GlassNavPill,
  GlassTabs,
  Input,
  NotificationToast,
  Select,
  Switch,
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
  Textarea,
  type NotificationIntent,
  type NotificationItem,
} from "@/components/ui";
import { useThemeStore } from "@/stores/useThemeStore";
import { DESIGN_PROPORTIONS, THEME_PALETTES } from "@/themes/tokens";
import { prefersReducedMotion } from "@/utils/webgl";

const SAMPLE_TABLE_ROWS = [
  {
    id: "ACT-401",
    action: "Inspect PostgreSQL pg_stat_activity pool saturation",
    tier: "Preauthorized Low-Risk",
    severity: "medium" as const,
    status: "resolved" as const,
  },
  {
    id: "ACT-402",
    action: "Isolate compromised service token and rotate signing key",
    tier: "Admin Approval Required",
    severity: "critical" as const,
    status: "open" as const,
  },
  {
    id: "ACT-403",
    action: "Retain verified checkout-worker remediation in Hindsight",
    tier: "Engineer Verified",
    severity: "low" as const,
    status: "investigating" as const,
  },
];

export function DesignSystemShowcase() {
  const theme = useThemeStore((state) => state.theme);
  const palette = THEME_PALETTES[theme];
  const reducedMotion = prefersReducedMotion();

  const [activeTab, setActiveTab] = useState<"tokens" | "components" | "overlays">("tokens");
  const [sampleInput, setSampleInput] = useState("payment-service");
  const [sampleSelect, setSampleSelect] = useState("production");
  const [sampleSwitch, setSampleSwitch] = useState(true);
  const [loadingDemo, setLoadingDemo] = useState(false);
  const [dialogOpen, setDialogOpen] = useState(false);
  const [notifications, setNotifications] = useState<NotificationItem[]>([
    {
      id: "notif-1",
      intent: "success",
      title: "Hindsight Bank Synchronized",
      message: "Verified fix mem_101 is indexed under sentinel-org-demo.",
      timestamp: "just now",
    },
    {
      id: "notif-2",
      intent: "warning",
      title: "Mock Design Showcase Mode",
      message: "Interactive sample controls only — no production actions triggered.",
      timestamp: "dev-only",
    },
  ]);

  const addNotification = (intent: NotificationIntent) => {
    const labels: Record<NotificationIntent, { title: string; message: string }> = {
      info: {
        title: "Telemetry Stream Ready",
        message: "Design token contrast & glass backdrop verified.",
      },
      success: {
        title: "Theme Verified",
        message: `Active ${theme.toUpperCase()} palette applied across glass layers.`,
      },
      warning: {
        title: "Approval Gate Triggered",
        message: "High-risk containment actions require explicit admin confirmation.",
      },
      error: {
        title: "Simulated Critical Alert",
        message: "PostgreSQL pool saturation detected on checkout-api (sample).",
      },
    };
    setNotifications((prev) => [
      {
        id: `notif-${Date.now()}`,
        intent,
        title: labels[intent].title,
        message: labels[intent].message,
        timestamp: new Date().toLocaleTimeString("en-US", { hour12: false }),
      },
      ...prev.slice(0, 3),
    ]);
  };

  return (
    <div className="sentinel-grid-bg relative min-h-screen bg-canvas text-primary">
      <div
        className="pointer-events-none fixed -top-48 left-1/2 h-[420px] w-[760px] -translate-x-1/2 rounded-full opacity-20 blur-3xl"
        style={{
          background: "radial-gradient(circle, var(--accent-primary) 0%, transparent 72%)",
        }}
        aria-hidden="true"
      />

      <header className="sticky top-4 z-30 mx-auto max-w-7xl px-4">
        <FloatingGlassNav
          left={
            <div className="flex items-center gap-3">
              <BrandMarkStatic size="sm" />
              <div>
                <div className="flex items-center gap-2">
                  <span className="font-display text-sm font-bold tracking-wider text-primary">
                    SENTINEL AI
                  </span>
                  <Badge variant="rose" className="font-mono text-[10px]">
                    DEV SHOWCASE
                  </Badge>
                </div>
                <p className="text-[11px] text-secondary">
                  Phase 02.1 · Premium Glassmorphism Design System
                </p>
              </div>
            </div>
          }
          center={
            <div className="hidden items-center gap-1 md:flex">
              <GlassNavPill
                active={activeTab === "tokens"}
                onClick={() => setActiveTab("tokens")}
              >
                <Palette className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Tokens & Brand</span>
              </GlassNavPill>
              <GlassNavPill
                active={activeTab === "components"}
                onClick={() => setActiveTab("components")}
              >
                <Layers className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Glass Controls</span>
              </GlassNavPill>
              <GlassNavPill
                active={activeTab === "overlays"}
                onClick={() => setActiveTab("overlays")}
              >
                <Bell className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Tables & Dialogs</span>
              </GlassNavPill>
            </div>
          }
          right={
            <>
              <ThemeToggle />
              <Link to="/">
                <Button variant="glass" size="sm">
                  <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>Foundation</span>
                </Button>
              </Link>
              <Link to="/dashboard">
                <Button size="sm">
                  <Activity className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>Operations Console</span>
                </Button>
              </Link>
            </>
          }
        />
      </header>

      <main className="relative z-10 mx-auto max-w-7xl space-y-8 px-4 pb-16 pt-10">
        {/* Intro & Tab Switcher */}
        <section className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
          <div>
            <p className="font-mono text-xs uppercase tracking-widest text-accent">
              Development-Only Visual Review Surface
            </p>
            <h1 className="mt-1 font-display text-3xl font-bold tracking-wide text-primary sm:text-4xl">
              From Incident to Intelligence.
            </h1>
            <p className="mt-2 max-w-2xl text-sm text-secondary">
              Interactive verification of SENTINEL AI&apos;s 60-30-10 color tokens, Orbitron/Inter
              typography, static & animated S-shield brand marks, glass layers, forms, tables,
              dialogs, and notifications.
            </p>
          </div>
          <GlassTabs
            tabs={[
              { id: "tokens", label: "All Sections" },
              { id: "components", label: "Controls Focus" },
              { id: "overlays", label: "Tables & Dialogs" },
            ]}
            value={activeTab}
            onChange={setActiveTab}
          />
        </section>

        {/* 1. Brand Marks & Typography */}
        <section aria-label="Brand Identity and Typography" className="grid gap-5 lg:grid-cols-12">
          <Card variant="holographic" className="lg:col-span-5">
            <CardHeader>
              <div className="flex items-center justify-between">
                <CardTitle>Reusable S-Shield Brand Marks</CardTitle>
                <Badge variant="holographic">Static + Animated</Badge>
              </div>
              <CardDescription>
                Central futuristic S emitting neural particles into a protective shield perimeter
              </CardDescription>
            </CardHeader>
            <CardContent className="grid grid-cols-2 gap-4 pt-5">
              <div className="flex flex-col items-center justify-center rounded-xl border border-[var(--border-subtle)] bg-canvas/55 p-5 text-center">
                <BrandMarkStatic size="lg" />
                <p className="mt-3 font-display text-xs font-semibold text-primary">
                  Static Variant
                </p>
                <p className="mt-1 text-[11px] text-secondary">
                  Navbar, headers, SSR & reduced-motion
                </p>
              </div>

              <div className="flex flex-col items-center justify-center rounded-xl border border-accent/30 bg-canvas/55 p-5 text-center">
                <BrandMarkAnimated size="lg" />
                <p className="mt-3 font-display text-xs font-semibold text-primary">
                  Animated Variant
                </p>
                <p className="mt-1 text-[11px] text-secondary">
                  Hero focal points & neural shield pulse
                </p>
              </div>
            </CardContent>
            <CardFooter className="font-mono text-[11px] text-secondary">
              <span>prefers-reduced-motion: {reducedMotion ? "true" : "false"}</span>
              <span>Theme: {theme.toUpperCase()}</span>
            </CardFooter>
          </Card>

          <Card variant="glass" className="lg:col-span-7">
            <CardHeader>
              <CardTitle>60-30-10 Color Palette & Typography Scale</CardTitle>
              <CardDescription>
                Orbitron for branding/headings/statistics · Inter for readable UI & tables
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-5">
              <div className="grid gap-3 sm:grid-cols-5">
                {[
                  {
                    label: `Canvas (${DESIGN_PROPORTIONS.backgroundRatio})`,
                    hex: palette.background,
                    className: "bg-canvas",
                  },
                  {
                    label: `Surface (${DESIGN_PROPORTIONS.surfaceRatio})`,
                    hex: palette.surface,
                    className: "bg-surface",
                  },
                  {
                    label: `Accent (${DESIGN_PROPORTIONS.accentRatio})`,
                    hex: palette.accent,
                    className: "bg-accent",
                  },
                  {
                    label: "Primary Text",
                    hex: palette.textPrimary,
                    className: "bg-primary",
                  },
                  {
                    label: "Secondary Text",
                    hex: palette.textSecondary,
                    className: "bg-secondary",
                  },
                ].map((swatch) => (
                  <div
                    key={swatch.label}
                    className="rounded-xl border border-[var(--border-subtle)] bg-canvas/50 p-2.5"
                  >
                    <div
                      className={`h-10 w-full rounded-lg border border-[var(--border-subtle)] ${swatch.className}`}
                    />
                    <p className="mt-2 text-[11px] font-semibold text-primary">{swatch.label}</p>
                    <p className="font-mono text-[10px] text-secondary">{swatch.hex}</p>
                  </div>
                ))}
              </div>

              <div className="grid gap-4 rounded-xl border border-[var(--border-subtle)] bg-canvas/55 p-4 sm:grid-cols-2">
                <div className="space-y-1.5">
                  <p className="font-mono text-[10px] uppercase tracking-wider text-accent">
                    Orbitron · Display & Statistics
                  </p>
                  <p className="font-display text-2xl font-bold text-primary">SENTINEL AI</p>
                  <p className="font-display text-lg font-semibold text-accent">99.4% MTTR GAIN</p>
                </div>
                <div className="space-y-1.5">
                  <p className="font-mono text-[10px] uppercase tracking-wider text-secondary">
                    Inter · Navigation, Body & Tables
                  </p>
                  <p className="text-sm font-medium text-primary">
                    From Incident to Intelligence — glassmorphism operational hierarchy.
                  </p>
                  <p className="font-mono text-xs text-secondary">
                    JetBrains Mono: INC-8A1C6F42 · bank_id: sentinel-org-demo
                  </p>
                </div>
              </div>
            </CardContent>
          </Card>
        </section>

        {/* 2. Bento Grid Glass Surfaces */}
        <section aria-label="Bento Glass Surface Tiers" className="grid gap-4 md:grid-cols-4">
          <Card variant="glass" interactive>
            <CardHeader>
              <CardTitle>Glass Panel</CardTitle>
              <CardDescription>Default translucent card</CardDescription>
            </CardHeader>
            <CardContent className="text-xs text-secondary">
              Backdrop blur with hairline specular top highlight and subtle depth shadow.
            </CardContent>
          </Card>

          <Card variant="elevated" interactive>
            <CardHeader>
              <CardTitle>Glass Elevated</CardTitle>
              <CardDescription>Modals, popovers & primary focus</CardDescription>
            </CardHeader>
            <CardContent className="text-xs text-secondary">
              Higher surface opacity for readable long-form analysis and interactive panels.
            </CardContent>
          </Card>

          <Card variant="floating" interactive>
            <CardHeader>
              <CardTitle>Glass Floating</CardTitle>
              <CardDescription>Navbars & command docks</CardDescription>
            </CardHeader>
            <CardContent className="text-xs text-secondary">
              Stronger backdrop saturation tuned for sticky navigation headers.
            </CardContent>
          </Card>

          <Card variant="holographic" interactive>
            <CardHeader>
              <CardTitle className="flex items-center gap-1.5">
                <Sparkles className="h-3.5 w-3.5 text-accent" aria-hidden="true" />
                <span>Holographic</span>
              </CardTitle>
              <CardDescription>AI intelligence & hero highlights</CardDescription>
            </CardHeader>
            <CardContent className="text-xs text-secondary">
              Controlled crimson gradient sheen with restrained neon perimeter glow.
            </CardContent>
          </Card>
        </section>

        {/* 3. Buttons, Badges & Form Controls */}
        <section aria-label="Buttons, Badges, and Inputs" className="grid gap-5 lg:grid-cols-12">
          <Card variant="glass" className="lg:col-span-6">
            <CardHeader>
              <CardTitle>Buttons & Semantic Severity Badges</CardTitle>
              <CardDescription>
                Keyboard focusable (`Tab`) with accessible icons and contrast in both themes
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-5">
              <div className="flex flex-wrap gap-2.5">
                <Button variant="primary">Primary Action</Button>
                <Button variant="glass">Glass Button</Button>
                <Button variant="holographic">Holographic CTA</Button>
                <Button variant="secondary">Secondary</Button>
                <Button variant="outline">Outline</Button>
                <Button variant="teal">Hindsight Teal</Button>
                <Button variant="danger">Containment</Button>
                <Button
                  variant="glass"
                  loading={loadingDemo}
                  onClick={() => setLoadingDemo((v) => !v)}
                >
                  {loadingDemo ? "Running..." : "Toggle Loading"}
                </Button>
              </div>

              <div className="space-y-2 border-t border-[var(--border-subtle)] pt-4">
                <p className="text-xs font-medium text-secondary">
                  Accessible Severity & Status Indicators
                </p>
                <div className="flex flex-wrap gap-2">
                  <SeverityBadge severity="critical" />
                  <SeverityBadge severity="high" />
                  <SeverityBadge severity="medium" />
                  <SeverityBadge severity="low" />
                  <StatusBadge status="open" />
                  <StatusBadge status="investigating" />
                  <StatusBadge status="resolved" />
                  <Badge variant="glass">Glass Pill</Badge>
                  <Badge variant="holographic">Holographic</Badge>
                </div>
              </div>
            </CardContent>
          </Card>

          <Card variant="glass" className="lg:col-span-6">
            <CardHeader>
              <CardTitle>Translucent Form Controls</CardTitle>
              <CardDescription>
                Consistent focus rings, error messaging, and accessible labels
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="grid gap-4 sm:grid-cols-2">
                <FormField
                  htmlFor="ds-service-input"
                  label="Target Service"
                  required
                  hint="Validated identifier"
                >
                  <Input
                    id="ds-service-input"
                    value={sampleInput}
                    onChange={(e) => setSampleInput(e.target.value)}
                  />
                </FormField>

                <FormField htmlFor="ds-env-select" label="Environment">
                  <Select
                    id="ds-env-select"
                    value={sampleSelect}
                    onChange={(e) => setSampleSelect(e.target.value)}
                  >
                    <option value="production">production</option>
                    <option value="staging">staging</option>
                    <option value="development">development</option>
                  </Select>
                </FormField>
              </div>

              <FormField
                htmlFor="ds-error-demo"
                label="Error State Validation Example"
                error="Error logs must not be empty before AI triage."
              >
                <Textarea
                  id="ds-error-demo"
                  rows={2}
                  defaultValue=""
                  placeholder="Paste sanitized log snippet..."
                  aria-invalid="true"
                />
              </FormField>

              <div className="flex items-center justify-between rounded-xl border border-[var(--border-subtle)] bg-canvas/55 px-3.5 py-2.5">
                <div>
                  <p className="text-xs font-semibold text-primary">Hindsight Persistent Memory</p>
                  <p className="text-[11px] text-secondary">
                    Accessible switch state: {sampleSwitch ? "ON" : "OFF"}
                  </p>
                </div>
                <Switch
                  id="ds-memory-switch"
                  checked={sampleSwitch}
                  onCheckedChange={setSampleSwitch}
                  label="Toggle Hindsight memory preview"
                />
              </div>
            </CardContent>
          </Card>
        </section>

        {/* 4. Glass Table, Dialog & Notifications */}
        <section aria-label="Tables, Dialogs, and Notifications" className="grid gap-5 lg:grid-cols-12">
          <div className="min-w-0 space-y-4 lg:col-span-7">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h2 className="font-display text-base font-semibold text-primary">
                  Glass Ledger Table & Approval Dialog
                </h2>
                <p className="text-xs text-secondary">
                  Hybrid response actions paired with high-risk admin modal confirmation
                </p>
              </div>
              <Button variant="primary" size="sm" onClick={() => setDialogOpen(true)}>
                <Lock className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Open Approval Dialog</span>
              </Button>
            </div>

            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>ID</TableHead>
                  <TableHead>Action</TableHead>
                  <TableHead>Authorization Tier</TableHead>
                  <TableHead>Severity</TableHead>
                  <TableHead>Status</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {SAMPLE_TABLE_ROWS.map((row) => (
                  <TableRow key={row.id}>
                    <TableCell className="font-mono text-xs text-accent">{row.id}</TableCell>
                    <TableCell className="font-medium">{row.action}</TableCell>
                    <TableCell className="text-secondary">{row.tier}</TableCell>
                    <TableCell>
                      <SeverityBadge severity={row.severity} />
                    </TableCell>
                    <TableCell>
                      <StatusBadge status={row.status} />
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </div>

          <Card variant="glass" className="min-w-0 lg:col-span-5">
            <CardHeader>
              <div className="flex items-center justify-between gap-2">
                <CardTitle>Glass Notifications & Alerts</CardTitle>
                <div className="flex gap-1.5">
                  <Button size="sm" variant="outline" onClick={() => addNotification("success")}>
                    <CheckCircle2 className="h-3 w-3" aria-hidden="true" />
                    <span>+Success</span>
                  </Button>
                  <Button size="sm" variant="danger" onClick={() => addNotification("error")}>
                    <ShieldAlert className="h-3 w-3" aria-hidden="true" />
                    <span>+Alert</span>
                  </Button>
                </div>
              </div>
              <CardDescription>Dismissible toast stack and inline banners</CardDescription>
            </CardHeader>
            <CardContent className="space-y-3">
              {notifications.map((item) => (
                <NotificationToast
                  key={item.id}
                  intent={item.intent}
                  title={item.title}
                  message={item.message}
                  timestamp={item.timestamp}
                  onDismiss={() =>
                    setNotifications((prev) => prev.filter((n) => n.id !== item.id))
                  }
                />
              ))}
              <Alert variant="info" title="Inline System Alert">
                <span className="flex items-center gap-1.5">
                  <Cpu className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                  Consistent accessible contrast verified in Dark and Light modes.
                </span>
              </Alert>
            </CardContent>
          </Card>
        </section>
      </main>

      <Dialog
        open={dialogOpen}
        onClose={() => setDialogOpen(false)}
        variant="danger"
        title="Approve High-Risk Remediation Action"
        description="Human-in-the-loop safety check: high-impact containment actions require explicit admin approval before execution."
        footer={
          <>
            <Button variant="outline" onClick={() => setDialogOpen(false)}>
              Cancel
            </Button>
            <Button
              variant="primary"
              onClick={() => {
                setDialogOpen(false);
                addNotification("success");
              }}
            >
              Confirm Approval (Demo)
            </Button>
          </>
        }
      >
        <div className="space-y-2 rounded-xl border border-[var(--border-subtle)] bg-canvas/60 p-3.5 text-xs">
          <p>
            <strong className="text-primary">Target:</strong>{" "}
            <span className="font-mono text-accent">payment-service (production)</span>
          </p>
          <p className="text-secondary">
            Action ACT-402 rotates the compromised service credential and drains active invalid
            sessions. Press <kbd className="rounded border px-1 font-mono">Esc</kbd> or click
            backdrop to close.
          </p>
        </div>
      </Dialog>
    </div>
  );
}
