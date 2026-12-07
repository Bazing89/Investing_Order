import { AppState } from "react-native";
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useRef,
  useState,
  type ReactNode,
} from "react";
import { usePlans } from "@/features/plan-store";
import { supabase } from "@/lib/supabase";
import { accountRole, type AccountRole } from "@/lib/roles";

const Context = createContext({
  role: "member" as AccountRole,
  isAdmin: false,
  loading: false,
  error: "",
  refresh: async () => {},
});

export function RoleProvider({ children }: { children: ReactNode }) {
  const { session, recoverySession, authReady } = usePlans();
  const userId = session?.user.id;
  const [state, setState] = useState({
    userId: undefined as string | undefined,
    role: "member" as AccountRole,
    loading: true,
    error: "",
  });
  const revision = useRef(0);
  const refresh = useCallback(async () => {
    const request = ++revision.current;
    setState((previous) => ({
      userId,
      role:
        previous.userId === userId && !recoverySession
          ? previous.role
          : "member",
      loading: !!userId && !recoverySession,
      error: "",
    }));
    if (!supabase || !userId || recoverySession) return;
    try {
      const { data, error } = await supabase
        .from("account_roles")
        .select("role")
        .eq("user_id", userId)
        .maybeSingle();
      if (error) throw error;
      if (request === revision.current)
        setState({
          userId,
          role: accountRole(data?.role),
          loading: false,
          error: "",
        });
    } catch {
      if (request === revision.current)
        setState({
          userId,
          role: "member",
          loading: false,
          error: "Could not verify your account role. Retry when connected.",
        });
    }
  }, [userId, recoverySession]);
  const invalidate = useCallback(() => {
    revision.current++;
  }, []);
  useEffect(() => {
    let disposed = false;
    void Promise.resolve().then(() => {
      if (!disposed) return refresh();
    });
    const listener = AppState.addEventListener("change", (next) => {
      if (next === "active") void refresh();
    });
    return () => {
      disposed = true;
      invalidate();
      listener.remove();
    };
  }, [refresh, invalidate, session?.access_token]);
  const current = state.userId === userId && !recoverySession;
  const role = current ? state.role : "member";
  return (
    <Context.Provider
      value={{
        role,
        isAdmin: !!userId && current && role === "admin",
        loading:
          !authReady ||
          (!!userId && !recoverySession && (!current || state.loading)),
        error: current ? state.error : "",
        refresh,
      }}
    >
      {children}
    </Context.Provider>
  );
}

export function useRole() {
  return useContext(Context);
}
