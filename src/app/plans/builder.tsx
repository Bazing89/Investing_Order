import { useState } from "react";
import { View, KeyboardAvoidingView, Platform } from "react-native";
import { router } from "expo-router";
import { Shell } from "@/components/investing/shell";
import {
  C,
  Txt,
  Card,
  Button,
  Field,
  Choices,
  Toggle,
  Badge,
  Notice,
  useWide,
} from "@/components/investing/ui";
import { usePlans } from "@/features/plan-store";
import { person } from "@/domain/scenarios/presets";
import type { Person, Scenario } from "@/domain/allocation/types";
import { rulesFor, taxYears, type TaxYear } from "@/domain/tax/rules";
import {
  validate,
  money,
  workplaceLimit,
  hsaRoom,
} from "@/domain/allocation/engine";
import { supabase } from "@/lib/supabase";
import {
  builderSteps as steps,
  federalScope,
  remainingBudgetLabel,
  grossWagesHint,
  budgetHint,
  rothCatchUpNote,
} from "@/constants/planning";
function NumberField({
  label,
  value,
  change,
  hint,
  dollar = true,
  error,
}: {
  label: string;
  value: number | null;
  change: (n: number) => void;
  hint?: string;
  dollar?: boolean;
  error?: string;
}) {
  const format = (n: number) => n.toLocaleString("en-US", { maximumFractionDigits: 2 });
  const [text, setText] = useState(
    value === null || !Number.isFinite(value) ? "" : format(value),
  );
  return (
    <View style={{ gap: 7 }}>
      <Field
        label={label}
        value={text}
        onChange={(v) => {
          setText(v);
          change(v.trim() === "" ? NaN : Number(v.replace(/,/g, "")));
        }}
        onBlur={() => {
          const parsed = Number(text.replace(/,/g, ""));
          setText(text.trim() === "" || !Number.isFinite(parsed) ? "" : format(parsed));
        }}
        numeric
        prefix={dollar ? "$" : undefined}
        hint={hint}
      />
      {!!error && <Notice error>{error}</Notice>}
    </View>
  );
}
export default function Builder() {
  const store = usePlans(),
    wide = useWide(),
    s = store.draft;
  const [step, setStep] = useState(s?.builderStep ?? 0),
    [errors, setErrors] = useState<string[]>([]);
  if (!s)
    return (
      <Shell title="Build your plan">
        <Card>
          <Txt>No draft yet.</Txt>
          <Button onPress={() => store.start()}>Start a new plan to determine tax-efficient investing order</Button>
          <Button secondary onPress={() => router.push("/plans")}>
            Back to My plans
          </Button>
        </Card>
      </Shell>
    );
  const patch = (change: Partial<Scenario>) =>
    store.updateDraft({ ...s, ...change });
  const rules = rulesFor(s.year);
  function changeYear(year: TaxYear) {
    if (year === s!.year) return;
    const wasStandard = s!.deduction === rules[s!.filing].deduction;
    patch({ year, deduction: wasStandard ? rulesFor(year)[s!.filing].deduction : s!.deduction });
  }
  const patchPerson = (i: number, change: Partial<Person>) =>
    patch({
      people: s.people.map((p, j) => (j === i ? { ...p, ...change } : p)),
    });
  function go(index: number) {
    setErrors([]);
    setStep(index);
    if (s) store.updateDraft({ ...s, builderStep: index });
  }
  function next() {
    const all = validate(s!);
    const required =
      step === 0
        ? all.filter((e) =>
            /year-end age|household details|plan a name|near-term/.test(e),
          )
        : step === 1
          ? all.filter((e) => /deduction|amount/.test(e))
          : step === 2
            ? all.filter((e) => /workplace|match/.test(e))
            : step === 5
              ? all.filter((e) => /brokerage|amount/.test(e))
              : [];
    if (required.length) {
      setErrors(required);
      return;
    }
    go(Math.min(7, step + 1));
  }
  function finish() {
    const issues = validate(s!);
    setErrors(issues);
    if (issues.length) return;
    if (supabase && !store.session) {
      router.push("/auth/sign-in");
      return;
    }
    store.save(s!);
    router.replace("/plans/ladder");
  }
  return (
    <Shell
      title="Make your next dollar count."
      subtitle="A few details today. A clearer plan for the year."
      taxYear={s.year}
      action={
        <Button small secondary onPress={() => router.push("/plans")}>
          Continue later
        </Button>
      }
    >
      <KeyboardAvoidingView
        behavior={Platform.OS === "ios" ? "padding" : undefined}
        style={{ gap: 25 }}
      >
        <View style={{ flexDirection: "row", gap: 6 }}>
          {steps.map((label, i) => (
            <View key={label} style={{ flex: 1, gap: 9 }}>
              <View
                style={{
                  height: 3,
                  borderRadius: 3,
                  backgroundColor: i <= step ? C.green : C.line,
                }}
              />
              {wide && (
                <Txt size={10} color={i === step ? C.green : C.muted}>
                  {label}
                </Txt>
              )}
            </View>
          ))}
        </View>
        <View
          style={{ maxWidth: 700, width: "100%", alignSelf: "center", gap: 22 }}
        >
          <View style={{ gap: 6 }}>
            <Badge>
              STEP {step + 1} OF 8 · {steps[step].toUpperCase()}
            </Badge>
            <Txt size={29} style={{ letterSpacing: -0.7 }}>
              {
                [
                  "Let’s start with you.",
                  "The bigger income picture.",
                  "Put your workplace benefits to work.",
                  "A healthy advantage.",
                  "Make room for your future.",
                  "Give your dollars a destination.",
                  "Your plan. Your choice.",
                  "A quick look before the ladder.",
                ][step]
              }
            </Txt>
          </View>
          {errors
            .filter((e) => step !== 0 || !e.includes("year-end age"))
            .map((e) => (
              <Notice key={e} error>
                {e}
              </Notice>
            ))}
          {step === 0 && (
            <Card>
              <Field
                label="Plan name"
                value={s.name}
                onChange={(name) => patch({ name })}
              />
              <Choices label="Tax year" value={String(s.year)} options={taxYears.map((y) => ({ label: String(y), value: String(y) }))} onChange={(v) => changeYear(Number(v) as TaxYear)} />
              <Choices
                label="Filing status"
                value={s.filing}
                options={[
                  { label: "Single", value: "single" },
                  { label: "Married filing jointly", value: "joint" },
                ]}
                onChange={(filing) =>
                  patch({
                    filing,
                    people:
                      filing === "single"
                        ? [s.people[0]]
                        : [
                            s.people[0],
                            s.people[1] ?? {
                              ...person("spouse", "Spouse"),
                              age: 0,
                              wages: 0,
                              priorWages: 0,
                              workplace: false,
                              pretaxExisting: 0,
                              matchPercent: 0,
                            },
                          ],
                  })
                }
              />
              <Txt size={11} color={C.muted}>
                Head of Household and Married filing separately
                are not supported in this preview.
              </Txt>
              {s.people.map((p, i) => (
                <View
                  key={p.id}
                  style={{
                    gap: 14,
                    paddingTop: 15,
                    borderTopWidth: 1,
                    borderColor: C.line,
                  }}
                >
                  <Txt color={C.green} size={12}>
                    {p.name}
                  </Txt>
                  <NumberField
                    label={
                      i === 0
                        ? `Your age (as of Dec 31, ${s.year})`
                        : `Spouse's age (as of Dec 31, ${s.year})`
                    }
                    hint="Used for IRS catch-up limits (50+ for retirement plans, 55+ for HSAs)."
                    error={
                      errors.some((e) =>
                        e.includes(`${p.name}: enter a year-end age`),
                      ) &&
                      (!Number.isInteger(p.age) || p.age < 18 || p.age > 100)
                        ? i === 0
                          ? "Enter your age as of Dec 31 (18–100)."
                          : "Enter your spouse's age as of Dec 31 (18–100)."
                        : undefined
                    }
                    value={p.age || null}
                    dollar={false}
                    change={(age) => patchPerson(i, { age })}
                  />
                </View>
              ))}
              <Toggle
                label="My investing budget is ready"
                value={s.ready}
                onChange={(ready) => patch({ ready })}
                hint="I have considered near-term expenses, emergency savings and debt priorities."
              />
            </Card>
          )}
          {step === 1 && (
            <Card>
              <Notice>
                Annual gross wages (before pre-tax 401(k)/HSA deductions).
                Existing and committed contributions are entered separately.
              </Notice>
              {s.people.map((p, i) => (
                <NumberField
                  key={p.id}
                  label={
                    i === 0
                      ? "Your annual gross wages (pre-tax)"
                      : "Spouse's annual gross wages (pre-tax)"
                  }
                  hint={grossWagesHint}
                  value={p.wages}
                  change={(wages) => patchPerson(i, { wages })}
                />
              ))}
              <NumberField
                label="Other ordinary income"
                value={s.otherIncome}
                change={(otherIncome) => patch({ otherIncome })}
                hint="For example, taxable interest. Do not include qualified dividends, long-term gains, Social Security or self-employment income."
              />
              <Toggle
                label="Use a reviewed deduction estimate"
                value={s.deduction !== null}
                onChange={(v) =>
                  patch({ deduction: v ? rules[s.filing].deduction : null })
                }
                hint={`Otherwise use the base ${money(rules[s.filing].deduction)} standard deduction. Age 65+ requires a reviewed estimate.`}
              />
              {s.deduction !== null && (
                <NumberField
                  label="Total deduction estimate"
                  value={s.deduction}
                  change={(deduction) => patch({ deduction })}
                />
              )}
              {s.deduction !== null &&
                Number.isFinite(s.deduction) &&
                s.deduction < rules[s.filing].deduction && (
                  <Notice>
                    Your estimate is below the{" "}
                    {money(rules[s.filing].deduction)} {s.year} standard deduction.
                    Most filers use the higher eligible deduction; confirm your
                    situation before using this lower estimate.
                  </Notice>
                )}
              <Notice>
                {federalScope} Complex income and credits are outside this
                model. If those affect your household, use this as a partial
                planning illustration.
              </Notice>
            </Card>
          )}
          {step === 2 &&
            s.people.map((p, i) => (
              <Card key={p.id}>
                <Badge>{p.name.toUpperCase()}</Badge>
                <Toggle
                  label={i === 0 ? "I have one 401(k) or 403(b)" : "My spouse has one 401(k) or 403(b)"}
                  value={p.workplace}
                  onChange={(workplace) =>
                    patchPerson(i, {
                      workplace,
                      ...(workplace
                        ? {}
                        : {
                            pretaxExisting: 0,
                            rothExisting: 0,
                            matchPercent: 0,
                          }),
                    })
                  }
                  hint="Governmental 457(b) plans have a separate deferral limit. This tool models one primary 401(k) or 403(b) per person; multiple plans need manual review."
                />
                {p.workplace && (
                  <>
                    <NumberField
                      label={i === 0 ? "Your contribution % needed for full employer match" : "Spouse's contribution % needed for full employer match"}
                      value={p.matchPercent}
                      dollar={false}
                      change={(matchPercent) =>
                        patchPerson(i, { matchPercent })
                      }
                      hint="For a dollar-for-dollar match on the first 4%, enter 4 here and 100 in the next field. Use 0 for no match."
                    />
                    <NumberField
                      label="Employer match rate (%)"
                      dollar={false}
                      value={p.matchRate}
                      change={(matchRate) => patchPerson(i, { matchRate })}
                    />
                    <Txt size={12} weight="600">
                      Employee contributions only — do not include employer
                      match.
                    </Txt>
                    <Txt size={11} color={C.muted}>
                      Employer 401(k) match does not count toward your employee
                      deferral cap. Workplace limits apply individually to each
                      spouse, not combined.
                    </Txt>
                    <NumberField
                      label="Existing + committed pre-tax contributions"
                      value={p.pretaxExisting}
                      change={(pretaxExisting) =>
                        patchPerson(i, { pretaxExisting })
                      }
                      hint="Include future contributions outside this new budget. Do not include employer dollars."
                    />
                    <NumberField
                      label="Existing + committed Roth workplace contributions"
                      value={p.rothExisting}
                      change={(rothExisting) =>
                        patchPerson(i, { rothExisting })
                      }
                    />
                    <Toggle
                      label={i === 0 ? "My plan offers Roth contributions" : "Spouse's plan offers Roth contributions"}
                      value={p.rothAvailable}
                      onChange={(rothAvailable) =>
                        patchPerson(i, { rothAvailable })
                      }
                    />
                    {p.age >= 50 && (
                      <>
                        <Toggle
                          label={i === 0 ? "My plan permits age-based catch-up contributions" : "Spouse's plan permits age-based catch-up contributions"}
                          value={p.catchUp}
                          onChange={(catchUp) => patchPerson(i, { catchUp })}
                        />
                        <NumberField
                          label={`${s.year - 1} FICA wages from this employer`}
                          value={p.priorWages}
                          change={(priorWages) =>
                            patchPerson(i, { priorWages })
                          }
                          hint="Use prior-year Social Security/FICA wages from the plan sponsor; confirm this amount with payroll."
                        />
                        <Notice>{rothCatchUpNote(s.year)}</Notice>
                      </>
                    )}
                    <Notice>
                      {`Uses a simple single-tier match on W-2 salary up to the ${s.year} IRS compensation limit of ${money(rules.compensationLimit)}. `}
                      Check eligible salary, match true-up, vesting and
                      remaining payroll opportunities before executing.
                    </Notice>
                  </>
                )}
              </Card>
            ))}
          {step === 3 && (
            <Card>
              <Choices
                label="HSA coverage"
                value={s.hsa}
                options={[
                  { label: "Not eligible / none", value: "none" },
                  { label: "Self-only", value: "self" },
                  { label: "Family", value: "family" },
                  { label: "Partial year / unsure", value: "review" },
                ]}
                onChange={(hsa) => patch({ hsa })}
              />
              {s.hsa !== "none" && (
                <>
                  {s.hsa === "review" ? <Notice>Partial-year or uncertain coverage is not calculated here, so this plan will not put money in an HSA. Choose Self-only or Family once you know your coverage.</Notice> : <>
                  <Choices
                    label="HSA account owner"
                    value={s.hsaOwner}
                    options={s.people.map((p) => ({
                      label: p.name,
                      value: p.id,
                    }))}
                    onChange={(hsaOwner) => patch({ hsaOwner })}
                  />
                  <Toggle
                    label="Full-year HSA eligibility confirmed"
                    value={s.hsaEligible}
                    onChange={(hsaEligible) => patch({ hsaEligible })}
                    hint="Confirm eligible HDHP coverage all year and no Medicare, general-purpose FSA, or non-HDHP secondary coverage. You must not be a tax dependent."
                  />
                  {!s.hsaEligible && <Notice>Turn this on to include your HSA. Until then, this plan leaves out up to {money(hsaRoom(s))} of HSA contributions.</Notice>}
                  <NumberField
                    label="Employee HSA contributions already made or committed"
                    value={s.hsaExisting}
                    change={(hsaExisting) => patch({ hsaExisting })}
                  />
                  <NumberField
                    label="Employer HSA contributions"
                    hint="Employer HSA deposits count toward your annual IRS HSA limit, unlike employer 401(k) match under the employee deferral cap."
                    value={s.hsaEmployer}
                    change={(hsaEmployer) => patch({ hsaEmployer })}
                  />
                  <Notice>
                    Family coverage shares one base limit. Only the selected
                    owner’s age-55 catch-up is modeled. Spouse catch-ups and
                    coverage changes need separate review. The $1,000 age-55+
                    catch-up must be contributed to that spouse’s own HSA.
                  </Notice>
                  </>}
                </>
              )}
            </Card>
          )}
          {step === 4 &&
            s.people.map((p, i) => (
              <Card key={p.id}>
                <Badge>{p.name.toUpperCase()}</Badge>
                <NumberField
                  label="Traditional + Roth IRA contributions already made"
                  value={p.iraExisting}
                  change={(iraExisting) => patchPerson(i, { iraExisting })}
                  hint="Include contributions committed outside this budget; both types share one annual limit."
                />
                <Choices
                  label="Traditional, Rollover, SEP or SIMPLE IRA pre-tax balances?"
                  value={p.iraBalances}
                  options={[
                    { label: "None reported", value: "none" },
                    { label: "Yes", value: "yes" },
                    { label: "I’m not sure", value: "unknown" },
                  ]}
                  onChange={(iraBalances) => patchPerson(i, { iraBalances })}
                />
                <Txt size={11} color={C.muted}>
                  Include Traditional, Rollover, SEP, and SIMPLE IRAs; exclude
                  401(k), 403(b), and Roth IRAs. Traditional and Roth
                  contributions share one annual IRA cap. The pro-rata rule
                  applies individually: one spouse’s pre-tax IRA does not affect
                  the other spouse’s Backdoor Roth conversion.
                </Txt>
                <Notice>
                  Direct Roth eligibility is calculated after proposed
                  deductions. A backdoor IRA strategy is always conditional
                  here; year-end balances, nondeductible basis and Form 8606
                  need review.
                </Notice>
              </Card>
            ))}
          {step === 5 && (
            <Card>
              <NumberField
                label={remainingBudgetLabel(s.year)}
                value={s.budget}
                change={(budget) => patch({ budget })}
                hint={budgetHint(s.year)}
              />
              <Choices
                label="Expected retirement tax rate compared with today"
                value={s.preference}
                options={[
                  { label: "Lower", value: "lower" },
                  { label: "Same or higher", value: "same" },
                  { label: "Uncertain", value: "uncertain" },
                ]}
                onChange={(preference) => patch({ preference })}
              />
              <Txt size={12} color={C.muted}>This sets your Roth and pre-tax mix in the 22% and 24% brackets. Below that, your 401(k) is all Roth. Above that, it is pre-tax.</Txt>
              <Toggle
                label="Add an education savings goal"
                value={s.education}
                onChange={(education) => patch({ education })}
                hint="Fund tax-advantaged retirement steps first, then your selected taxable brokerage target, then the 529 goal. 529 contributions are not federally tax-deductible; state tax benefits vary and are not modeled."
              />
              {s.education && (
                <>
                  <NumberField
                    label="Annual brokerage target (required, zero allowed)"
                    value={s.brokerageTarget}
                    change={(brokerageTarget) => patch({ brokerageTarget })}
                  />
                  <NumberField
                    label="Annual 529 education target"
                    value={s.educationTarget}
                    change={(educationTarget) => patch({ educationTarget })}
                  />
                </>
              )}
              <Notice>
                Tax savings are shown separately and are not automatically
                reinvested. Monthly equivalents are planning amounts, not
                instructions to change payroll.
              </Notice>
            </Card>
          )}
          {step === 6 && (
            <Card>
              <Toggle
                label="Save plans on this device"
                value={store.local}
                onChange={(v) => {
                  void store.setLocal(v);
                }}
                hint="Opt in to keep your inputs after closing the app. Device storage is not encrypted by this app."
              />
              <Notice>
                {supabase
                  ? "Personal plans require sign-in. Cloud uploading is a separate, explicit snapshot action in Settings."
                  : "Local preview: Supabase has not been configured. You can build a plan in this session; no account or financial data is sent to a backend."}
              </Notice>
              <Txt color={C.muted} size={12}>
                Clearing browser site data will remove local plans. Use Export
                on the Checklist screen to keep a backup.
              </Txt>
              <Txt color={C.muted} size={12}>
                With device saving off, closing or refreshing the app clears
                your draft. You can change your preference in Settings.
              </Txt>
            </Card>
          )}
          {step === 7 && (
            <Card>
              <Badge>TAX YEAR {s.year}</Badge>
              <Txt size={23}>{s.name}</Txt>
              {[
                {
                  label: "Household",
                  value:
                    s.filing === "single" ? "Single" : "Married filing jointly",
                  edit: 0,
                },
                {
                  label: "Gross wages",
                  value: money(s.people.reduce((sum, p) => sum + p.wages, 0)),
                  edit: 1,
                },
                {
                  label: "Workplace capacity",
                  value: money(
                    s.people.reduce(
                      (sum, p) =>
                        sum +
                        (p.workplace
                          ? Math.max(
                              0,
                              workplaceLimit(p, s.year) -
                                p.pretaxExisting -
                                p.rothExisting,
                            )
                          : 0),
                      0,
                    ),
                  ),
                  edit: 2,
                },
                { label: "HSA coverage", value: s.hsa === "none" ? "None" : s.hsa === "self" ? `Self-only${s.hsaEligible ? "" : " · not confirmed, not funded"}` : s.hsa === "family" ? `Family${s.hsaEligible ? "" : " · not confirmed, not funded"}` : "Partial year / unsure · not funded", edit: 3 },
                {
                  label: "IRA history",
                  value:
                    money(s.people.reduce((sum, p) => sum + p.iraExisting, 0)) +
                    " already made or committed",
                  edit: 4,
                },
                {
                  label: remainingBudgetLabel(s.year),
                  value: money(s.budget),
                  edit: 5,
                },
                {
                  label: "Retirement tax outlook",
                  value:
                    s.preference === "lower"
                      ? "Lower"
                      : s.preference === "same"
                        ? "Same or higher"
                        : "Uncertain",
                  edit: 5,
                },
                {
                  label: "Saving preference",
                  value: store.local ? "On this device" : "Session only",
                  edit: 6,
                },
              ].map((row) => (
                <View
                  key={row.label}
                  style={{
                    flexDirection: "row",
                    gap: 15,
                    alignItems: "center",
                    paddingVertical: 7,
                  }}
                >
                  <Txt size={12} color={C.muted} style={{ flex: 1 }}>
                    {row.label}
                  </Txt>
                  <Txt size={13}>{row.value}</Txt>
                  <Button secondary small onPress={() => go(row.edit)}>
                    Edit
                  </Button>
                </View>
              ))}
              <Notice>This preview puts your 401(k) in Roth in the 10% and 12% brackets, splits it in the 22% and 24% brackets, and uses pre-tax from 32% up. All figures are estimates; conditional IRA dollars are held for review. {federalScope}</Notice>
              {s.people.some((p) => p.workplace && p.age >= 50) && (
                <Notice>{rothCatchUpNote(s.year)}</Notice>
              )}
              {validate(s).map((e) => (
                <Notice key={e} error>
                  {e}
                </Notice>
              ))}
            </Card>
          )}
          <View
            style={{
              flexDirection: "row",
              justifyContent: "space-between",
              gap: 12,
              paddingBottom: 20,
            }}
          >
            <Button
              secondary
              onPress={() =>
                step === 0 ? router.push("/plans") : go(step - 1)
              }
            >
              Back
            </Button>
            <Button onPress={step === 7 ? finish : next} icon="arrow">
              {step === 7 ? "Save & view my plan" : "Continue"}
            </Button>
          </View>
        </View>
      </KeyboardAvoidingView>
    </Shell>
  );
}
