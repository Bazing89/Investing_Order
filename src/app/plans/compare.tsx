import { useMemo, useState } from "react";
import { View } from "react-native";
import { Link } from "expo-router";
import { Shell } from "@/components/investing/shell";
import {
  C,
  Txt,
  Card,
  Button,
  Field,
  Choices,
  Notice,
  Badge,
  useWide,
} from "@/components/investing/ui";
import { usePlans } from "@/features/plan-store";
import { calculate, money } from "@/domain/allocation/engine";
import { rulesFor } from "@/domain/tax/rules";
import type { Allocation, Result, Scenario } from "@/domain/allocation/types";
import {
  remainingBudgetLabel,
  grossWagesHint,
  budgetHint,
  federalScope,
} from "@/constants/planning";
export default function Compare() {
  const store = usePlans(),
    base = store.active,
    wide = useWide();
  const [income, setIncome] = useState(String(base.people[0].wages)),
    [spouseIncome, setSpouseIncome] = useState(
      String(base.people[1]?.wages ?? 0),
    ),
    [budget, setBudget] = useState(String(base.budget)),
    [preference, setPreference] = useState(base.preference),
    [saved, setSaved] = useState(false);
  const changed: Scenario = useMemo(
    () => ({
      ...base,
      people: base.people.map((p, i) => ({
        ...p,
        wages: Number(i === 0 ? income : spouseIncome),
      })),
      budget: Number(budget),
      preference,
    }),
    [base, income, spouseIncome, budget, preference],
  );
  const rules = rulesFor(changed.year);
  const original = calculate(base),
    result = calculate(changed);
  const total = (r: Result, kind: Allocation["kind"]) =>
    r.allocations
      .filter((a) => a.kind === kind)
      .reduce((sum, a) => sum + a.amount, 0);
  const delta = Math.round((result.savings - original.savings) * 100) / 100;
  const iraReview = result.allocations.some(
    (a) => a.kind === "review" && a.capacity > 0,
  );
  const rothPhasedOut = result.magi >= rules[changed.filing].rothPhaseout[1];
  function reset() {
    setIncome(String(base.people[0].wages));
    setSpouseIncome(String(base.people[1]?.wages ?? 0));
    setBudget(String(base.budget));
    setPreference(base.preference);
    setSaved(false);
  }
  return (
    <Shell
      title="A different move. A clearer view."
      subtitle="Adjust a few assumptions to see how your investing order shifts. Your original plan stays intact."
      taxYear={changed.year}
    >
      <View style={{ flexDirection: wide ? "row" : "column", gap: 22 }}>
        <Card style={{ flex: 1 }}>
          <Badge>WHAT IF?</Badge>
          <Field
            label="Your annual gross wages"
            hint={grossWagesHint}
            numeric
            prefix="$"
            value={income}
            onChange={(v) => {
              setIncome(v);
              setSaved(false);
            }}
          />
          {base.filing === "joint" && (
            <Field
              label="Spouse's annual gross wages"
              hint={grossWagesHint}
              numeric
              prefix="$"
              value={spouseIncome}
              onChange={(v) => {
                setSpouseIncome(v);
                setSaved(false);
              }}
            />
          )}
          {base.filing === "joint" &&
            Number.isFinite(Number(income) + Number(spouseIncome)) && (
              <Txt size={12} color={C.muted}>
                Combined household wages:{" "}
                {money(Number(income) + Number(spouseIncome))}
              </Txt>
            )}
          <Field
            label={remainingBudgetLabel(changed.year)}
            hint={budgetHint(changed.year)}
            numeric
            prefix="$"
            value={budget}
            onChange={(v) => {
              setBudget(v);
              setSaved(false);
            }}
          />
          <Choices
            label="Retirement tax outlook"
            value={preference}
            options={[
              { label: "Lower", value: "lower" },
              { label: "Same or higher", value: "same" },
              { label: "Uncertain", value: "uncertain" },
            ]}
            onChange={(v) => {
              setPreference(v);
              setSaved(false);
            }}
          />
          <Txt size={11} color={C.muted}>
            How you expect your future retirement tax bracket to compare to
            today.
          </Txt>
          <Button secondary onPress={reset}>
            Reset changes
          </Button>
        </Card>
        <Card style={{ flex: 2 }}>
          <Txt size={20}>{base.name}</Txt>
          <View style={{ flexDirection: "row", gap: 10 }}>
            <Txt style={{ flex: 1 }} size={11} color={C.muted}>
              Tax year {base.year} · Rules {rules.version}
            </Txt>
            <Txt style={{ flex: 1 }} size={12}>
              Original
            </Txt>
            <Txt style={{ flex: 1 }} size={12} color={C.green}>
              What if
            </Txt>
          </View>
          {[
            {
              label: remainingBudgetLabel(changed.year),
              hint: `Your future contributions for ${changed.year}; excludes contributions already made or committed outside this budget and employer deposits.`,
              a: money(original.budget),
              b: money(result.budget),
            },
            {
              label: "Estimated tax reduction",
              hint: "Modeled federal income tax saved this year from pre-tax 401(k) and HSA contributions.",
              a: money(original.savings),
              b: money(result.savings),
            },
            {
              label: "Marginal federal bracket",
              hint:
                result.budget === 0
                  ? "Based on wages before new retirement contributions, after existing deductions and other plan assumptions."
                  : "Federal tax rate applied to your next taxable dollar based on modeled taxable income.",
              a: `${Math.round(original.bracketAfter * 100)}%`,
              b: `${Math.round(result.bracketAfter * 100)}%`,
            },
            ...(
              [
                [
                  "pretax",
                  "Pre-tax",
                  "Contributions that reduce current-year federal taxable income.",
                ],
                [
                  "hsa",
                  "HSA",
                  "Deductible now, with tax-free growth and withdrawals for qualified medical expenses.",
                ],
                [
                  "roth",
                  "Roth",
                  "Funded with after-tax dollars for tax-free growth and qualified withdrawals.",
                ],
                [
                  "brokerage",
                  "Taxable brokerage",
                  "Flexible investing after tax-advantaged account limits are filled.",
                ],
                [
                  "review",
                  "IRA strategy · review needed",
                  "Reserved dollars requiring review; no Roth conversion is assumed.",
                ],
                [
                  "education",
                  "Education savings",
                  "Dollars allocated to your selected 529 goal.",
                ],
              ] as const
            )
              .filter(
                ([kind]) =>
                  !["review", "education"].includes(kind) ||
                  total(original, kind) > 0 ||
                  total(result, kind) > 0,
              )
              .map(([kind, label, hint]) => ({
                label,
                hint,
                a: money(total(original, kind)),
                b: money(total(result, kind)),
              })),
            ...(original.flexible > 0 || result.flexible > 0
              ? [
                  {
                    label: "Unallocated budget",
                    hint: "Budget remaining after modeled account capacities and goals.",
                    a: money(original.flexible),
                    b: money(result.flexible),
                  },
                ]
              : []),
          ].map((row) => (
            <View
              key={row.label}
              style={{
                flexDirection: "row",
                gap: 10,
                paddingVertical: 15,
                borderTopWidth: 1,
                borderColor: C.line,
              }}
            >
              <View style={{ flex: 1, gap: 5 }}>
                <Txt size={12} color={C.muted}>
                  {row.label}
                </Txt>
                <Txt size={11} color={C.muted}>
                  {row.hint}
                </Txt>
              </View>
              <Txt style={{ flex: 1 }} size={16}>
                {row.a}
              </Txt>
              <Txt style={{ flex: 1 }} size={16} color={C.green}>
                {row.b}
              </Txt>
            </View>
          ))}
          {result.errors.map((e) => (
            <Notice key={e} error>
              {e}
            </Notice>
          ))}
          {!result.errors.length && (
            <Notice>
              {delta === 0
                ? "No change in estimated federal tax reduction."
                : `${money(Math.abs(delta), Number.isInteger(delta) ? 0 : 2)} ${delta < 0 ? "less" : "more"} estimated tax reduction than original.`}{" "}
              No investment return forecasts are included.
            </Notice>
          )}
          {!result.errors.length && (
            <>
              {result.budget === 0 && (
                <View style={{ gap: 8 }}>
                  <Txt size={20}>No dollars allocated in this scenario</Txt>
                  <Notice>
                    With an annual investing budget of $0, no contributions or
                    tax reductions are modeled. Your estimated marginal federal
                    bracket remains {Math.round(result.bracketAfter * 100)}%
                    based on your wages and other plan assumptions.
                  </Notice>
                </View>
              )}
              {preference === "same" &&
                result.bracketBefore >= 0.32 &&
                total(result, "pretax") > 0 && (
                  <View style={{ gap: 8 }}>
                    <Txt size={20}>Why pre-tax contributions still appear</Txt>
                    <Txt color={C.muted}>
                      At a {Math.round(result.bracketBefore * 100)}% marginal
                      federal bracket, pre-tax 401(k) contributions are still
                      prioritized to capture high immediate tax savings, even
                      with a &quot;Same or higher&quot; retirement tax outlook.
                    </Txt>
                  </View>
                )}
              {result.bracketBefore >= 0.22 && result.bracketBefore <= 0.24 && total(result, "pretax") > 0 && <View style={{ gap: 8 }}><Txt size={20}>Why pre-tax contributions still appear</Txt><Txt color={C.muted}>At a {Math.round(result.bracketBefore * 100)}% marginal federal bracket, part of your 401(k) goes in pre-tax to lower this year&apos;s tax. The rest is Roth.</Txt></View>}
              {iraReview && (
                <View style={{ gap: 8 }}>
                  <Badge color={C.amber}>REVIEW NEEDED</Badge>
                  <Txt size={20}>Backdoor Roth IRA strategy flagged</Txt>
                  <Txt color={C.muted}>
                    At this income level, direct Roth IRA contributions are{" "}
                    {rothPhasedOut ? "phased out" : "partially phased out"}. If
                    you use a Backdoor Roth strategy, check for existing pre-tax
                    IRA balances (Traditional, Rollover, SEP, or SIMPLE) to
                    avoid unexpected taxes under the pro-rata rule. Review IRS
                    Form 8606 to report nondeductible basis and conversions.
                  </Txt>
                  <Link
                    href={{ pathname: "/learn", params: { topic: "backdoor" } }}
                  >
                    <Txt color={C.green}>
                      Read the Backdoor Roth &amp; pro-rata guide in Learn →
                    </Txt>
                  </Link>
                </View>
              )}
            </>
          )}
        </Card>
      </View>
      <Card>
        <Txt size={20}>Where the dollars move</Txt>
        {Number(income) === base.people[0].wages &&
          Number(spouseIncome) === (base.people[1]?.wages ?? 0) &&
          Number(budget) === base.budget &&
          preference === base.preference && (
            <Notice>
              Adjust wages, budget, or tax outlook above to see how your
              investing order shifts.
            </Notice>
          )}
        <Txt size={11} color={C.muted}>
          {federalScope} Employer match is additional and is not part of your
          contribution budget.
        </Txt>
        <View style={{ flexDirection: "row", gap: 15 }}>
          <Txt size={12} style={{ flex: 1 }}>
            Estimated employer match (outside budget)
          </Txt>
          <Txt size={12}>{money(original.employerMatch)}</Txt>
          <Txt size={12} color={C.green}>
            → {money(result.employerMatch)}
          </Txt>
        </View>
        {Array.from(
          new Set(
            [...original.allocations, ...result.allocations].map((a) => a.id),
          ),
        ).map((id) => {
          const a = original.allocations.find((x) => x.id === id),
            b = result.allocations.find((x) => x.id === id);
          return (
            <View
              key={id}
              style={{
                flexDirection: "row",
                gap: 15,
                borderBottomWidth: 1,
                borderColor: C.line,
                paddingVertical: 10,
              }}
            >
              <Txt size={12} style={{ flex: 1 }}>
                {b?.title ?? a?.title} · {b?.owner ?? a?.owner}
                {(a?.employer ?? 0) > 0 || (b?.employer ?? 0) > 0
                  ? ` (additional employer match: ${money(a?.employer ?? 0)} → ${money(b?.employer ?? 0)})`
                  : ""}
              </Txt>
              <Txt size={12} color={C.muted}>
                {money(a?.amount ?? 0)}
              </Txt>
              <Txt size={12} color={C.green}>
                → {money(b?.amount ?? 0)}
              </Txt>
            </View>
          );
        })}
      </Card>
      <Button
        disabled={!!result.errors.length || saved}
        onPress={() => {
          const copy = {
            ...changed,
            id: `comparison-${Date.now()}`,
            name: `${base.name} · what if`,
            sample: false,
          };
          store.start(copy);
          setSaved(true);
        }}
      >
        {saved
          ? "Comparison copied to a draft in Plans"
          : "Keep this comparison as a draft"}
      </Button>
    </Shell>
  );
}
