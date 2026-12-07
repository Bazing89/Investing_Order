import { useEffect, useState } from "react";
import { View } from "react-native";
import { Shell } from "@/components/investing/shell";
import { Badge, Button, C, Card, Notice, Txt } from "@/components/investing/ui";
import { PlanDetails } from "@/components/investing/admin-plan-details";
import { usePlans } from "@/features/plan-store";
import { useRole } from "@/features/role-provider";
import { supabase } from "@/lib/supabase";
import { parsePlanData } from "@/lib/plan-data";
import type { AccountRole } from "@/lib/roles";

type Account = { user_id: string; email: string | null; role: AccountRole };
type SavedPlan = {
  id: string;
  title: string;
  inputs: Record<string, unknown>;
  updated_at: string;
};

export default function Admin() {
  const { session } = usePlans();
  const { isAdmin, refresh: refreshRole } = useRole();
  const [accounts, setAccounts] = useState<Account[]>([]);
  const [page, setPage] = useState(0);
  const [selected, setSelected] = useState<Account | null>(null);
  const [plans, setPlans] = useState<SavedPlan[]>([]);
  const [planPage, setPlanPage] = useState(0);
  const [snapshot, setSnapshot] = useState<ReturnType<
    typeof parsePlanData
  > | null>(null);
  const [pending, setPending] = useState<Account | null>(null);
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(true);
  const [planLoading, setPlanLoading] = useState(false);
  const [loadedPlansKey, setLoadedPlansKey] = useState("");
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [reload, setReload] = useState(0);
  useEffect(() => {
    let disposed = false;
    if (!supabase || !isAdmin) return;
    void (async () => {
      await Promise.resolve();
      if (disposed) return;
      setLoading(true);
      setAccounts([]);
      setPending(null);
      try {
        const { data, error: failure } = await supabase!.rpc(
          "admin_list_accounts",
          { page_offset: page * 25 },
        );
        if (failure) throw failure;
        if (!disposed) {
          setAccounts(data ?? []);
          setError("");
        }
      } catch {
        if (!disposed) {
          setError(
            "Could not load accounts. Check your connection and admin access, then retry.",
          );
          void refreshRole();
        }
      } finally {
        if (!disposed) setLoading(false);
      }
    })();
    return () => {
      disposed = true;
    };
  }, [page, reload, isAdmin, refreshRole, session?.user.id]);

  useEffect(() => {
    let disposed = false;
    if (!supabase || !selected || !isAdmin) return;
    const client = supabase;
    void (async () => {
      await Promise.resolve();
      if (disposed) return;
      setPlans([]);
      setSnapshot(null);
      setPlanLoading(true);
      try {
        const [rows, backup] = await Promise.all([
          client
            .from("scenarios")
            .select("id,title,inputs,updated_at")
            .eq("user_id", selected.user_id)
            .order("id")
            .range(planPage * 25, planPage * 25 + 24),
          client
            .from("scenario_snapshots")
            .select("payload")
            .eq("owner_id", selected.user_id)
            .maybeSingle(),
        ]);
        if (rows.error || backup.error) throw rows.error ?? backup.error;
        const parsed = backup.data ? parsePlanData(backup.data.payload) : null;
        if (parsed && parsed.ownerId !== selected.user_id)
          throw Error("Snapshot ownership mismatch");
        if (!disposed) {
          setLoadedPlansKey(`${selected.user_id}:${planPage}`);
          setPlans(rows.data ?? []);
          setSnapshot(parsed);
          setError("");
        }
      } catch {
        if (!disposed) {
          setLoadedPlansKey(`${selected.user_id}:${planPage}`);
          setError(
            "Could not load this account’s saved plans. Retry or refresh your admin access.",
          );
          void refreshRole();
        }
      } finally {
        if (!disposed) setPlanLoading(false);
      }
    })();
    return () => {
      disposed = true;
    };
  }, [selected, planPage, reload, isAdmin, refreshRole]);

  async function changeRole() {
    if (!supabase || !pending || busy) return;
    setBusy(true);
    setMessage("");
    try {
      const next = pending.role === "admin" ? "member" : "admin";
      const { error: failure } = await supabase.rpc("admin_set_role", {
        target_user_id: pending.user_id,
        new_role: next,
      });
      if (failure) throw failure;
      setMessage(`Role updated to ${next}.`);
      setPending(null);
      setReload((v) => v + 1);
    } catch {
      setError("Role change failed. Check your admin access and retry.");
      void refreshRole();
    } finally {
      setBusy(false);
    }
  }

  if (!isAdmin) return null;
  return (
    <Shell
      title="Admin console"
      subtitle="Manage account access and review cloud-saved plans."
    >
      <Notice>
        Admin access includes financial information uploaded by users. Plans
        stored only on a user’s device are unavailable here. Saved plans are
        read-only.
      </Notice>
      {!!error && <Notice error>{error}</Notice>}
      {!!message && <Notice>{message}</Notice>}
      <Button
        secondary
        disabled={busy || loading || planLoading}
        onPress={() => setReload((v) => v + 1)}
      >
        Refresh
      </Button>
      <Card>
        <Txt size={22}>Accounts</Txt>
        {loading ? (
          <Txt>Loading accounts…</Txt>
        ) : accounts.length === 0 ? (
          <Txt>No accounts on this page.</Txt>
        ) : (
          accounts.map((account) => (
            <View
              key={account.user_id}
              style={{
                gap: 10,
                borderBottomWidth: 1,
                borderColor: C.line,
                paddingBottom: 16,
              }}
            >
              <Txt weight="600">{account.email ?? account.user_id}</Txt>
              <Badge>{account.role.toUpperCase()}</Badge>
              <Button
                secondary
                disabled={busy}
                onPress={() => {
                  setSelected(account);
                  setPlanPage(0);
                }}
              >
                View saved plans
              </Button>
              {account.user_id === session?.user.id ? (
                <Txt size={12} color={C.muted}>
                  Your admin role cannot be changed here.
                </Txt>
              ) : (
                <Button
                  secondary
                  disabled={busy}
                  onPress={() => {
                    setPending(account);
                    setMessage("");
                  }}
                >
                  {account.role === "admin" ? "Change to member" : "Make admin"}
                </Button>
              )}
            </View>
          ))
        )}
        <View style={{ flexDirection: "row", flexWrap: "wrap", gap: 10 }}>
          <Button
            secondary
            disabled={page === 0 || loading || busy}
            onPress={() => setPage((v) => v - 1)}
          >
            Previous accounts
          </Button>
          <Button
            secondary
            disabled={accounts.length < 25 || loading || busy}
            onPress={() => setPage((v) => v + 1)}
          >
            Next accounts
          </Button>
        </View>
      </Card>
      {pending && (
        <Card>
          <Txt size={20}>Confirm role change</Txt>
          <Notice>
            {pending.role === "admin"
              ? `Remove admin access from ${pending.email ?? pending.user_id}?`
              : `Give ${pending.email ?? pending.user_id} permission to manage roles and read all cloud-saved financial plans?`}
          </Notice>
          <Button disabled={busy} onPress={() => void changeRole()}>
            {busy ? "Updating…" : "Confirm role change"}
          </Button>
          <Button secondary disabled={busy} onPress={() => setPending(null)}>
            Cancel
          </Button>
        </Card>
      )}
      {selected && (
        <Card>
          <Txt size={22}>Saved plans: {selected.email ?? selected.user_id}</Txt>
          {planLoading ||
          loadedPlansKey !== `${selected.user_id}:${planPage}` ? (
            <Txt>Loading plans…</Txt>
          ) : (
            <>
              <Txt size={18}>Manual cloud snapshot</Txt>
              {!snapshot ? (
                <Txt>No cloud snapshot uploaded.</Txt>
              ) : (
                <>
                  {snapshot.plans.length === 0 && !snapshot.draft && (
                    <Txt>The snapshot contains no saved plans or draft.</Txt>
                  )}
                  {snapshot.plans.map((plan) => (
                    <PlanDetails
                      key={plan.id}
                      title={plan.name}
                      values={plan as unknown as Record<string, unknown>}
                    />
                  ))}
                  {snapshot.draft && (
                    <PlanDetails
                      title={`Draft: ${snapshot.draft.name}`}
                      values={
                        snapshot.draft as unknown as Record<string, unknown>
                      }
                    />
                  )}
                </>
              )}
              <Txt size={18}>Individual cloud plans</Txt>
              {plans.length === 0 && (
                <Txt>No individual plans on this page.</Txt>
              )}
              {plans.map((plan) => (
                <PlanDetails
                  key={plan.id}
                  title={plan.title}
                  values={plan.inputs}
                />
              ))}
              <Button
                secondary
                disabled={planPage === 0}
                onPress={() => setPlanPage((v) => v - 1)}
              >
                Previous plans
              </Button>
              <Button
                secondary
                disabled={plans.length < 25}
                onPress={() => setPlanPage((v) => v + 1)}
              >
                Next plans
              </Button>
            </>
          )}
          <Button
            secondary
            onPress={() => {
              setSelected(null);
              setPlans([]);
              setSnapshot(null);
            }}
          >
            Close saved plans
          </Button>
        </Card>
      )}
    </Shell>
  );
}
