import { AppShell } from "@/components/layout/AppShell";
import { SentinelProvider } from "@/hooks/SentinelProvider";
import { useSentinelStore } from "@/hooks/useSentinelStore";
import { AuthPage } from "@/pages/AuthPage";
import { FeedbackPage } from "@/pages/FeedbackPage";
import { IncidentAnalysisPage } from "@/pages/IncidentAnalysisPage";
import { IncidentHistoryPage } from "@/pages/IncidentHistoryPage";
import { MemoryComparisonPage } from "@/pages/MemoryComparisonPage";
import { MemoryIntelligencePage } from "@/pages/MemoryIntelligencePage";
import { OverviewPage } from "@/pages/OverviewPage";
import { SettingsPage } from "@/pages/SettingsPage";
import { SubmitIncidentPage } from "@/pages/SubmitIncidentPage";

function ActivePageView() {
  const { activePage } = useSentinelStore();

  switch (activePage) {
    case "overview":
      return <OverviewPage />;
    case "submit":
      return <SubmitIncidentPage />;
    case "analysis":
      return <IncidentAnalysisPage />;
    case "history":
      return <IncidentHistoryPage />;
    case "memory":
      return <MemoryIntelligencePage />;
    case "compare":
      return <MemoryComparisonPage />;
    case "feedback":
      return <FeedbackPage />;
    case "auth":
      return <AuthPage />;
    case "settings":
      return <SettingsPage />;
    default:
      return <OverviewPage />;
  }
}

export default function App() {
  return (
    <SentinelProvider>
      <AppShell>
        <ActivePageView />
      </AppShell>
    </SentinelProvider>
  );
}
