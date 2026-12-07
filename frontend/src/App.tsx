import { ContributionDocumentsProvider } from "./workspace/ContributionDocuments";
import { ThemeProvider } from "./theme/ThemeProvider";
import { useEffect, useRef, useState } from "react";
import { AuthProvider, useAuth } from "./auth/AuthContext";
import { WorkspaceStateProvider } from "./workspace/WorkspaceState";
import { ChatSessionProvider } from "./workspace/ChatSession";
import { WorkspaceLayout } from "./components/layout/WorkspaceLayout";
import { ChatPage } from "./pages/ChatPage";
import { PersonaDirectoryPage } from "./pages/PersonaDirectoryPage";
import { MyKnowledgePage } from "./pages/MyKnowledgePage";
import { DocumentsPage } from "./pages/DocumentsPage";
import { AnalyticsPage } from "./pages/AnalyticsPage";
import { AdminPage } from "./pages/AdminPage";
import { HomePage } from "./pages/HomePage";
import { LoginScreen } from "./pages/LoginScreen";
import { RegistrationScreen } from "./pages/RegistrationScreen";
import { isAuthRoute, navigate, useHashRoute, type Route, type PageId } from "./routing/routes";
function WorkspacePage({ route }: {
  route: Route;
}) {
  switch (route.id) {
    case "personas": return <PersonaDirectoryPage />;
    case "interview": return <MyKnowledgePage step={route.step} interviewId={route.interviewId} />;
    case "documents": return <DocumentsPage />;
    case "analytics": return <AnalyticsPage />;
    case "admin": return <AdminPage />;
    case "chat": return <ChatPage />;
    default: return <HomePage />;
  }
}
function AppRoutes() {
  const { user, isRestoring, restoreError, retryRestore, logout, verifySession } = useAuth();
  const route = useHashRoute();
  const [notice, setNotice] = useState("");
  const intended = useRef<Route>(isAuthRoute(route.id) ? { id: "home" } : route);
  useEffect(() => {
    void verifySession();
    const onPageShow = () => { void verifySession(); };
    window.addEventListener("pageshow", onPageShow);
    return () => window.removeEventListener("pageshow", onPageShow);
  }, [route.id, verifySession]);
  useEffect(() => {
    if (isRestoring || restoreError)
      return;
    if (user && isAuthRoute(route.id))
      navigate(intended.current, { replace: true });
    if (!user && !isAuthRoute(route.id)) {
      intended.current = route;
      navigate("login", { replace: true });
    }
  }, [user, route, isRestoring, restoreError]);
  if (restoreError)
    return <main className="page">
      <p role="alert">Unable to verify your session. Your saved draft is still available once you reconnect.</p>
      <button className="primary" onClick={retryRestore}>Try again</button>
      <button onClick={logout}>Log out</button>
    </main>;
  if (isRestoring)
    return <main className="page">
      <p role="status">Restoring your session…</p>
    </main>;
  if (!user)
    return route.id === "register" ? <RegistrationScreen onLoginClick={() => navigate("login")} onRegistered={() => { setNotice("Account created. Log in to continue."); navigate("login"); }} /> : <LoginScreen onRegisterClick={() => navigate("register")} notice={notice} />;
  const page: PageId = isAuthRoute(route.id) ? "home" : route.id as PageId;
  const handleLogout = () => { logout(); setNotice(""); intended.current = { id: "home" }; navigate("login", { replace: true }); };
  return <WorkspaceStateProvider key={user.user_id} userId={user.user_id}>
    <ContributionDocumentsProvider collection={route.id === "interview" ? route.interviewId ?? "draft" : undefined}><ChatSessionProvider>
    <WorkspaceLayout page={page} user={user} onLogout={handleLogout}>
      <WorkspacePage route={route} />
    </WorkspaceLayout>
    </ChatSessionProvider></ContributionDocumentsProvider>
  </WorkspaceStateProvider>;
}
export default function App() {
  return <ThemeProvider><AuthProvider>
    <AppRoutes />
  </AuthProvider></ThemeProvider>;
}
