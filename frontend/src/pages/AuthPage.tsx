import { useState, type FormEvent } from "react";
import { KeyRound, ShieldCheck, UserPlus } from "lucide-react";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { useSentinelStore } from "@/hooks/useSentinelStore";
import { isSupabaseConfigured } from "@/lib/supabase";

export function AuthPage() {
  const { user, authLoading, authError, signInWithEmail, signUpWithEmail, continueInDemoMode } =
    useSentinelStore();

  const [mode, setMode] = useState<"signin" | "signup">("signin");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [fullName, setFullName] = useState("");

  const supabaseReady = isSupabaseConfigured();

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (mode === "signin") {
      await signInWithEmail(email.trim(), password);
    } else {
      await signUpWithEmail(email.trim(), password, fullName.trim());
    }
  };

  return (
    <div className="mx-auto max-w-lg space-y-5 py-4">
      <Card>
        <CardHeader>
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2.5">
              <ShieldCheck className="h-5 w-5 text-cyan-400" aria-hidden="true" />
              <CardTitle className="text-base">SENTINEL AI Authentication</CardTitle>
            </div>
            <Badge variant={supabaseReady ? "teal" : "amber"}>
              {supabaseReady ? "Supabase Connected" : "Local Demo Auth"}
            </Badge>
          </div>
          <CardDescription>
            Uses Supabase public Anon Key only (`VITE_SUPABASE_URL`, `VITE_SUPABASE_ANON_KEY`). No
            privileged service keys exist in browser code.
          </CardDescription>
        </CardHeader>

        <CardContent className="space-y-4">
          {user ? (
            <Alert variant="success" title="Active Session">
              Signed in as <strong>{user.email}</strong> ({user.authSource}) · Organization{" "}
              <span className="font-mono">{user.organizationId}</span>.
            </Alert>
          ) : null}

          {!supabaseReady ? (
            <Alert variant="info" title="Supabase Env Placeholders Detected">
              Populate <code>VITE_SUPABASE_URL</code> and <code>VITE_SUPABASE_ANON_KEY</code> in{" "}
              <code>frontend/.env</code> for live Supabase Auth, or enter Local Demo Mode below.
            </Alert>
          ) : null}

          {authError ? (
            <Alert variant="error" title="Authentication Notice">
              {authError}
            </Alert>
          ) : null}

          <div className="flex gap-2 rounded-lg border border-navy-700 bg-navy-950 p-1">
            <button
              type="button"
              onClick={() => setMode("signin")}
              className={`flex-1 rounded-md py-1.5 text-xs font-medium transition-colors ${
                mode === "signin"
                  ? "bg-navy-800 text-cyan-300"
                  : "text-slate-400 hover:text-white"
              }`}
            >
              Sign In
            </button>
            <button
              type="button"
              onClick={() => setMode("signup")}
              className={`flex-1 rounded-md py-1.5 text-xs font-medium transition-colors ${
                mode === "signup"
                  ? "bg-navy-800 text-cyan-300"
                  : "text-slate-400 hover:text-white"
              }`}
            >
              Create Account
            </button>
          </div>

          <form onSubmit={(e) => void handleSubmit(e)} className="space-y-3.5">
            {mode === "signup" ? (
              <div className="space-y-1.5">
                <label htmlFor="auth-fullname" className="text-xs font-medium text-slate-300">
                  Full Name
                </label>
                <Input
                  id="auth-fullname"
                  placeholder="Nikhil Guptha"
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  required
                />
              </div>
            ) : null}

            <div className="space-y-1.5">
              <label htmlFor="auth-email" className="text-xs font-medium text-slate-300">
                Work Email
              </label>
              <Input
                id="auth-email"
                type="email"
                placeholder="sre@company.com"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
              />
            </div>

            <div className="space-y-1.5">
              <label htmlFor="auth-password" className="text-xs font-medium text-slate-300">
                Password
              </label>
              <Input
                id="auth-password"
                type="password"
                placeholder="••••••••"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
              />
            </div>

            <Button type="submit" className="w-full" disabled={authLoading || !supabaseReady}>
              {mode === "signin" ? (
                <KeyRound className="h-4 w-4" aria-hidden="true" />
              ) : (
                <UserPlus className="h-4 w-4" aria-hidden="true" />
              )}
              <span>
                {authLoading
                  ? "Authenticating..."
                  : mode === "signin"
                    ? "Sign In with Supabase"
                    : "Sign Up with Supabase"}
              </span>
            </Button>
          </form>

          <div className="border-t border-navy-700/70 pt-4">
            <Button
              type="button"
              variant="teal"
              className="w-full"
              onClick={() => continueInDemoMode(email || "nikhil@sentinel-ops.local")}
            >
              Continue in Local Demo Mode
            </Button>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
