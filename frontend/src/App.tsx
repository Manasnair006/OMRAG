import { useEffect } from "react";
import { getMe } from "./api/client";
import { useAuth } from "./store/authStore";
import { useUI } from "./store/uiStore";
import { ChatList, Sidebar, TopBar, useSystemStatus } from "./components/Shell";
import { ChatPanel } from "./components/ChatPanel";
import { LoginScreen } from "./components/LoginScreen";
import { DashboardPage } from "./pages/DashboardPage";
import { UploadPage } from "./pages/UploadPage";
import { LibraryPage } from "./pages/LibraryPage";
import { SourcesPage } from "./pages/SourcesPage";
import { EvaluationPage } from "./pages/EvaluationPage";
import { SettingsPage } from "./pages/SettingsPage";
import { LogsPage } from "./pages/LogsPage";

export default function App() {
  const { token, user, checking, setSession, setChecking } = useAuth();
  const page = useUI((s) => s.page);
  const status = useSystemStatus();

  useEffect(() => {
    let active = true;
    (async () => {
      setChecking(true);
      try {
        const me = await getMe(true);
        if (active) setSession(useAuth.getState().token, me);
      } catch {
        if (active) setSession(null, null);
      }
    })();
    return () => {
      active = false;
    };
  }, []);

  if (checking && !user) {
    return (
      <div className="flex h-full items-center justify-center bg-bg text-sm font-semibold text-text-muted">
        Connecting to OMRAG…
      </div>
    );
  }

  if (!user && !token) {
    return <LoginScreen />;
  }

  if (!user) {
    return <LoginScreen />;
  }

  const renderPage = () => {
    switch (page) {
      case "dashboard":
        return <DashboardPage />;
      case "chat":
        return (
          <>
            <ChatList />
            <div className="min-w-0 flex-1">
              <ChatPanel />
            </div>
          </>
        );
      case "upload":
        return <UploadPage />;
      case "library":
        return <LibraryPage />;
      case "sources":
        return <SourcesPage />;
      case "evaluation":
        return <EvaluationPage />;
      case "settings":
        return <SettingsPage />;
      case "logs":
        return <LogsPage />;
    }
  };

  return (
    <div className="flex h-full">
      <Sidebar status={status} />
      <div className="flex min-w-0 flex-1 flex-col">
        <TopBar status={status} />
        <main className="flex min-h-0 flex-1">{renderPage()}</main>
      </div>
    </div>
  );
}
