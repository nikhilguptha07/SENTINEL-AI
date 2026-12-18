import { useEffect, useState, type ReactNode } from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { SentinelProvider } from "@/hooks/SentinelProvider";
import { applyThemeToDocument, useThemeStore } from "@/stores/useThemeStore";

export function AppProviders({ children }: { children: ReactNode }) {
  const theme = useThemeStore((state) => state.theme);
  const [queryClient] = useState(
    () =>
      new QueryClient({
        defaultOptions: {
          queries: {
            retry: 1,
            refetchOnWindowFocus: false,
            staleTime: 30_000,
          },
        },
      }),
  );

  useEffect(() => {
    applyThemeToDocument(theme);
  }, [theme]);

  return (
    <QueryClientProvider client={queryClient}>
      <SentinelProvider>{children}</SentinelProvider>
    </QueryClientProvider>
  );
}
