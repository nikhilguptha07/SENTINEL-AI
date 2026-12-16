import { Component, type ErrorInfo, type ReactNode } from "react";
import { ShieldAlert } from "lucide-react";
import { Button } from "@/components/ui/button";

interface ErrorBoundaryState {
  hasError: boolean;
  message: string;
}

export class ErrorBoundary extends Component<{ children: ReactNode }, ErrorBoundaryState> {
  state: ErrorBoundaryState = {
    hasError: false,
    message: "",
  };

  static getDerivedStateFromError(error: Error): ErrorBoundaryState {
    return {
      hasError: true,
      message: error.message || "An unexpected interface error occurred.",
    };
  }

  componentDidCatch(error: Error, info: ErrorInfo): void {
    console.error("SENTINEL UI ErrorBoundary caught:", error, info.componentStack);
  }

  render(): ReactNode {
    if (this.state.hasError) {
      return (
        <div className="flex min-h-screen items-center justify-center bg-canvas p-6 text-primary">
          <div className="glass-holographic max-w-md space-y-4 rounded-2xl p-6 text-center">
            <div className="mx-auto flex h-11 w-11 items-center justify-center rounded-xl border border-accent/40 bg-accent/15 text-accent">
              <ShieldAlert className="h-5 w-5" aria-hidden="true" />
            </div>
            <h2 className="font-display text-lg font-semibold">Interface Recovery Mode</h2>
            <p className="text-xs leading-relaxed text-secondary">{this.state.message}</p>
            <Button
              variant="primary"
              onClick={() => {
                this.setState({ hasError: false, message: "" });
                if (typeof window !== "undefined") {
                  window.location.assign("/");
                }
              }}
            >
              Return to Foundation Home
            </Button>
          </div>
        </div>
      );
    }

    return this.props.children;
  }
}
