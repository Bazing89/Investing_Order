import { cloneScenario } from "@/domain/scenarios/presets";
import { useMemo, useState } from "react";
import { View } from "react-native";
import { router, Link } from "expo-router";
import { Shell } from "@/components/investing/shell";
import {
  C,
  Txt,
  Button,
  Card,
  Badge,
  SectionTitle,
  Notice,
  useWide,
} from "@/components/investing/ui";
import { Ladder } from "@/components/investing/ladder";
import { usePlans } from "@/features/plan-store";
import { SubscribeBanner } from "@/components/home/subscribe-banner";
import {
  calculate,
  money,
  hsaRoom,
  PRETAX_LINE_RANGE,
  pretaxLineSide,
} from "@/domain/allocation/engine";
import { rulesFor } from "@/domain/tax/rules";
import {
  federalScope,
  remainingBudgetLabel,
  rothCatchUpNote,
} from "@/constants/planning";
export default function LadderScreen() {
  const store = usePlans(),
    s = store.active,
    r = useMemo(() => calculate(s), [s]),
    wide = useWide();
  const [confirmDelete, setConfirmDelete] = useState(false);
  const rules = rulesFor(s.year);
  const lineSide = pretaxLineSide(s, r);
  return (
    <Shell
      title={s.sample ? "Investing Order" : s.name}
      subtitle={`${s.sample ? `${s.name} · ` : ""}Your ${s.year} contribution ladder`}
      taxYear={s.year}
      action={
        <Button
          small
          secondary
          onPress={() => {
            store.start(s);
            router.push("/plans/builder");
          }}
        >
          {s.sample ? "Use as starting point" : "Edit inputs"}
        </Button>
      }
    >
      {s.sample && (
        <Notice>
          Fictional example · These values are not your personal financial
          profile.
        </Notice>
      )}
      <View style={{ flexDirection: wide ? "row" : "column", gap: 15 }}>
        {[
          { label: remainingBudgetLabel(s.year), value: money(s.budget) },
          { label: "Estimated federal reduction", value: money(r.savings) },
          {
            label: "Marginal bracket",
            value: `${r.bracketBefore * 100}% → ${r.bracketAfter * 100}%`,
          },
          { label: "Flexible savings left", value: money(r.flexible) },
        ].map((item) => (
          <Card key={item.label} style={{ flex: 1 }}>
            <Txt size={11} color={C.muted}>
              {item.label}
            </Txt>
            <Txt size={27} color={C.green}>
              {item.value}
            </Txt>
            {item.label === "Estimated federal reduction" && r.savings === 0 && r.allocations.some((a) => a.kind === "roth" && a.amount > 0) && <Txt size={11} color={C.muted}>Roth doesn&apos;t lower this year&apos;s tax. Qualified withdrawals are tax-free.</Txt>}
          </Card>
        ))}
      </View>
      {!s.hsaEligible && hsaRoom(s) > 0 && <Card><Notice>Your HSA is not in this plan yet. Confirm full-year eligibility to add up to {money(hsaRoom(s))}.</Notice><Button secondary onPress={() => { store.start({ ...s, builderStep: 3 }); router.push("/plans/builder"); }}>Review HSA eligibility</Button></Card>}
      <View style={{ flexDirection: "row", flexWrap: "wrap", gap: 10 }}>
        <Button icon="check" onPress={() => router.push("/plans/checklist")}>
          Execution checklist
        </Button>
        <Button secondary onPress={() => router.push("/plans/compare")}>
          Compare a change
        </Button>
        <Button secondary onPress={() => router.push("/plans/tax-view")}>
          Explore tax impact
        </Button>
      </View>
      <View style={{ flexDirection: wide ? "row" : "column", gap: 32 }}>
        <View style={{ flex: 2, gap: 14 }}>
          <SectionTitle
            title="A purpose for every dollar"
            subtitle="Tap a step to see its capacity, reasoning and tax arithmetic."
          />
          {lineSide && (
            <Notice>
              {lineSide === "below"
                ? `You’re close to the 32% bracket. Your estimated taxable income is within ${money(PRETAX_LINE_RANGE)} of where it starts. If your income ends up higher, your regular 401(k) contributions could move from a Roth and pre-tax split to all pre-tax.`
                : `You’re just inside the 32% bracket. Your estimated taxable income is within ${money(PRETAX_LINE_RANGE)} of where it starts. If your income ends up lower, your regular 401(k) contributions could move from all pre-tax to a Roth and pre-tax split.`}
            </Notice>
          )}
          <Ladder joint={s.filing === "joint"} result={r} year={s.year} />
        </View>
        <View style={{ flex: wide ? 1 : undefined, gap: 16 }}>
          <Card>
            <Txt size={18}>How it adds up</Txt>
            {[
              {
                label: "Your allocated budget",
                value: money(
                  r.allocations.reduce((sum, a) => sum + a.amount, 0),
                ),
              },
              { label: "Flexible savings", value: money(r.flexible) },
              { label: "Total budget", value: money(r.budget) },
              {
                label: "Estimated employer match (outside your budget)",
                value: money(r.employerMatch),
              },
            ].map((item) => (
              <View
                key={item.label}
                style={{
                  flexDirection: "row",
                  justifyContent: "space-between",
                  gap: 15,
                }}
              >
                <Txt size={11} color={C.muted}>
                  {item.label}
                </Txt>
                <Txt size={12}>{item.value}</Txt>
              </View>
            ))}
          </Card>
          <Card>
            <Badge color={C.amber}>ASSUMPTIONS & REVIEW</Badge>
            <Txt size={12} color={C.muted}>
              {federalScope} No credits, capital-gain stacking, or IRMAA
              calculation.
            </Txt>
            <Txt size={12} color={C.muted}>
              Lower-bracket IRA sequencing and brokerage targets are product
              interpretations of Rao’s methodology.
            </Txt>
            {s.people.some((p) => p.workplace && p.age >= 50) && (
              <Notice>{rothCatchUpNote(s.year)}</Notice>
            )}
            {r.warnings.map((w) => (
              <Notice key={w}>{w}</Notice>
            ))}
            <Link href="/learn">
              <Txt size={12} color={C.green}>
                Methodology & sources ↗
              </Txt>
            </Link>
            <Txt size={10} color={C.muted}>
              {rules.version} · {rules.reviewStatus}
            </Txt>
          </Card>
        </View>
      </View>
      {!s.sample && (
        <Card>
          <Txt size={18}>Manage this plan</Txt>
          <View style={{ flexDirection: "row", flexWrap: "wrap", gap: 10 }}>
            <Button
              secondary
              onPress={() => {
                store.start({
                  ...cloneScenario(s),
                  id: `copy-${Date.now()}`,
                  name: `${s.name} · copy`,
                  builderStep: 0,
                });
                router.push("/plans/builder");
              }}
            >
              Duplicate as a draft
            </Button>
            <Button secondary onPress={() => setConfirmDelete(!confirmDelete)}>
              Delete this plan
            </Button>
          </View>
          {confirmDelete && (
            <>
              <Txt size={20}>Delete &quot;{s.name}&quot;?</Txt>
              <Notice>
                Remove this plan and its checklist from this workspace? Existing
                exports and cloud snapshots are separate and will not be
                deleted.
              </Notice>
              <Button
                destructive
                onPress={() => {
                  store.remove(s.id);
                  router.replace("/plans");
                }}
              >
                Delete plan
              </Button>
              <Button secondary onPress={() => setConfirmDelete(false)}>
                Keep plan
              </Button>
            </>
          )}
        </Card>
      )}
      <SubscribeBanner title="Want the reasoning behind each step?" />
    </Shell>
  );
}
