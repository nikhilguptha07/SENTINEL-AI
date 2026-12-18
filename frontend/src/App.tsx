import { BrowserRouter, MemoryRouter } from "react-router-dom";
import { AppProviders } from "@/app/providers";
import { AppRoutes } from "@/app/router";
import { ErrorBoundary } from "@/components/common/ErrorBoundary";

interface AppProps {
  initialPath?: string;
}

export default function App({ initialPath }: AppProps = {}) {
  const useMemoryRouter = typeof window === "undefined" || Boolean(initialPath);

  const tree = (
    <ErrorBoundary>
      <AppProviders>
        <AppRoutes />
      </AppProviders>
    </ErrorBoundary>
  );

  if (useMemoryRouter) {
    return <MemoryRouter initialEntries={[initialPath ?? "/"]}>{tree}</MemoryRouter>;
  }

  return <BrowserRouter>{tree}</BrowserRouter>;
}
