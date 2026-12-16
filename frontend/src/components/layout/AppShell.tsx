import { useState, type ReactNode } from "react";
import {
  Activity,
  Brain,
  Database,
  FilePlus2,
  GitCompare,
  History,
  LayoutDashboard,
  LogOut,
  Menu,
  MessageSquarePlus,
  Settings,
  ShieldCheck,
  UserCheck,
  X,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Alert } from "@/components/ui/alert";
import { type AppPage, useSentinelStore } from "@/hooks/useSentinelStore";
import { cn } from "@/lib/utils";

interface NavItem {
  id: AppPage;
  label: string;
  group: "Operations" | "Hindsight Memory" | "System";
  icon: typeof LayoutDashboard;
}

const NAV_ITEMS: NavItem[] = [
  { id: "overview", label: "Overview", group: "Operations", icon: LayoutDashboard },
  { id: "submit", label: "Submit Incident", group: "Operations", icon: FilePlus2 },
  { id: "analysis", label: "Incident Analysis", group: "Operations", icon: Activity },
  { id: "history", label: "Incident History", group: "Operations", icon: History },
  { id: "memory", label: "Hindsight Intelligence", group: "Hindsight Memory", icon: Brain },
  { id: "compare", label: "Memory ON / OFF", group: "Hindsight Memory", icon: GitCompare },
  { id: "feedback", label: "Engineer Feedback", group: "Hindsight Memory", icon: MessageSquarePlus },
  { id: "auth", label: "Authentication", group: "System", icon: UserCheck },
  { id: "settings", label: "Settings", group: "System", icon: Settings },
];

const GROUPS: Array<NavItem["group"]> = ["Operations", "Hindsight Memory", "System"];

export function AppShell({ children }: { children: ReactNode }) {
  const {
    activePage,
    setActivePage,
    dataOrigin,
    statusBanner,
    user,
    signOut,
    actionError,
    clearActionError,
  } = useSentinelStore();
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  const currentItem = NAV_ITEMS.find((item) => item.id === activePage) ?? NAV_ITEMS[0];

  const handleSelectPage = (page: AppPage) => {
    setActivePage(page);
    setMobileMenuOpen(false);
  };

  const navContent = (
    <div className="flex h-full flex-col justify-between bg-navy-900 px-3 py-5">
      <div className="space-y-6">
        <div className="flex items-center gap-3 px-2">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg border border-cyan-500/40 bg-cyan-500/15 text-cyan-300">
            <ShieldCheck className="h-5 w-5" aria-hidden="true" />
          </div>
          <div>
            <p className="text-sm font-bold tracking-wider text-white">SENTINEL AI</p>
            <p className="text-[11px] font-medium text-teal-400">Hindsight Incident Agent</p>
          </div>
        </div>

        <nav aria-label="Primary Navigation" className="space-y-5">
          {GROUPS.map((group) => (
            <div key={group} className="space-y-1">
              <p className="px-2.5 text-[10px] font-semibold uppercase tracking-widest text-slate-500">
                {group}
              </p>
              <div className="space-y-0.5">
                {NAV_ITEMS.filter((item) => item.group === group).map((item) => {
                  const Icon = item.icon;
                  const active = item.id === activePage;
                  return (
                    <button
                      key={item.id}
                      type="button"
                      onClick={() => handleSelectPage(item.id)}
                      className={cn(
                        "flex w-full items-center gap-2.5 rounded-lg px-2.5 py-2 text-left text-xs font-medium transition-colors",
                        active
                          ? "border border-cyan-500/35 bg-cyan-500/10 text-cyan-200"
                          : "border border-transparent text-slate-300 hover:bg-navy-800/80 hover:text-white",
                      )}
                    >
                      <Icon
                        className={cn("h-4 w-4 shrink-0", active ? "text-cyan-400" : "text-slate-400")}
                        aria-hidden="true"
                      />
                      <span>{item.label}</span>
                    </button>
                  );
                })}
              </div>
            </div>
          ))}
        </nav>
      </div>

      <div className="space-y-3 border-t border-navy-700/70 pt-4">
        <div className="rounded-lg border border-navy-700/80 bg-navy-950/70 p-2.5">
          <div className="flex items-center justify-between gap-2">
            <span className="truncate text-xs font-semibold text-slate-200">
              {user?.fullName ?? "Not signed in"}
            </span>
            <Badge variant={user?.authSource === "supabase" ? "teal" : "amber"}>
              {user?.authSource === "supabase" ? "Auth" : "Demo"}
            </Badge>
          </div>
          <p className="mt-1 truncate font-mono text-[10px] text-slate-400">
            {user?.organizationName ?? "Select login"}
          </p>
        </div>

        {user ? (
          <Button
            variant="ghost"
            size="sm"
            className="w-full justify-start text-slate-400 hover:text-rose-300"
            onClick={() => void signOut()}
          >
            <LogOut className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Sign out</span>
          </Button>
        ) : null}
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen bg-navy-950 text-slate-100">
      <aside className="hidden w-64 shrink-0 border-r border-navy-700/70 lg:block">
        <div className="sticky top-0 h-screen">{navContent}</div>
      </aside>

      {mobileMenuOpen ? (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div
            className="fixed inset-0 bg-black/70 backdrop-blur-sm"
            onClick={() => setMobileMenuOpen(false)}
          />
          <aside className="relative z-10 h-full w-64 border-r border-navy-700">
            <button
              type="button"
              aria-label="Close navigation menu"
              onClick={() => setMobileMenuOpen(false)}
              className="absolute right-3 top-4 rounded-md p-1 text-slate-400 hover:bg-navy-800 hover:text-white"
            >
              <X className="h-4 w-4" />
            </button>
            {navContent}
          </aside>
        </div>
      ) : null}

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 border-b border-navy-700/70 bg-navy-950/90 px-4 py-3 backdrop-blur-md sm:px-6">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-3">
              <button
                type="button"
                aria-label="Open navigation menu"
                onClick={() => setMobileMenuOpen(true)}
                className="rounded-lg border border-navy-700 bg-navy-900 p-2 text-slate-300 hover:text-white lg:hidden"
              >
                <Menu className="h-4 w-4" />
              </button>
              <div>
                <h1 className="text-base font-semibold tracking-tight text-white sm:text-lg">
                  {currentItem.label}
                </h1>
                <p className="text-xs text-slate-400">
                  Every incident makes SENTINEL smarter — Hindsight Cloud Incident Intelligence
                </p>
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-2.5">
              <Badge variant={dataOrigin === "live_backend" ? "teal" : "amber"}>
                <Database className="h-3 w-3" aria-hidden="true" />
                <span>
                  {dataOrigin === "live_backend"
                    ? "LIVE BACKEND API"
                    : "MOCK DEMO DATA (Backend Offline)"}
                </span>
              </Badge>

              <Button
                size="sm"
                variant="teal"
                onClick={() => setActivePage("compare")}
                className="hidden sm:inline-flex"
              >
                <GitCompare className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Memory ON/OFF Demo</span>
              </Button>

              <Button size="sm" onClick={() => setActivePage("submit")}>
                <FilePlus2 className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Report Incident</span>
              </Button>
            </div>
          </div>
        </header>

        <main className="flex-1 space-y-5 p-4 sm:p-6">
          {statusBanner ? (
            <Alert variant="warning" title="Development Mock Adapter Active">
              {statusBanner}
            </Alert>
          ) : null}

          {actionError ? (
            <Alert variant="error" title="Operation Notice">
              <div className="flex items-center justify-between gap-4">
                <span>{actionError}</span>
                <button
                  type="button"
                  onClick={clearActionError}
                  className="text-xs font-semibold underline hover:text-white"
                >
                  Dismiss
                </button>
              </div>
            </Alert>
          ) : null}

          {children}
        </main>
      </div>
    </div>
  );
}
