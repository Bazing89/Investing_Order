import { useState } from "react";
import { View } from "react-native";
import { Link, router } from "expo-router";
import { ProtectionNote } from "@/components/investing/protection-note";
import { SubscribeBanner } from "@/components/home/subscribe-banner";
import { ExternalLink } from "@/components/external-link";
import { AttainedAgeCalculator } from "@/components/investing/attained-age-calculator";
import { Shell } from "@/components/investing/shell";
import {
  Badge,
  Button,
  C,
  Card,
  Choices,
  Field,
  Notice,
  Txt,
  useWide,
} from "@/components/investing/ui";
import { money } from "@/domain/allocation/engine";
import {
  insuranceSources,
  parseIllustrationAmount,
  reviewCorridor,
  type PolicyTest,
} from "@/domain/insurance/corridor";

export default function InsuranceReview() {
  const wide = useWide();
  const [age, setAge] = useState("");
  const [calculatorKey, setCalculatorKey] = useState(0);
  const [cash, setCash] = useState("");
  const [death, setDeath] = useState("");
  const [test, setTest] = useState<PolicyTest>("unknown");
  const [result, setResult] = useState<ReturnType<
    typeof reviewCorridor
  > | null>(null);
  const [error, setError] = useState("");
  function edit<T>(setter: (v: T) => void, value: T) {
    setter(value);
    setResult(null);
    setError("");
  }
  function review() {
    try {
      const insuredAge = /^\d+$/.test(age.trim()) ? Number(age) : NaN;
      setResult(
        reviewCorridor(
          insuredAge,
          parseIllustrationAmount(cash),
          parseIllustrationAmount(death),
          test,
        ),
      );
      setError("");
    } catch (e) {
      setResult(null);
      setError(
        e instanceof Error ? e.message : "Check your illustration values.",
      );
    }
  }
  return (
    <Shell
      title="Insurance illustration review"
      subtitle="Check the IRC §7702 cash value corridor on a permanent life insurance or VUL illustration."
    >
      <Notice>
        Why is this here? For high earners who have already filled standard
        tax-advantaged accounts, permanent life insurance (such as a VUL) is
        sometimes pitched as a tax-advantaged vehicle. Use this tool to
        sanity-check one key IRS ratio before reviewing the full policy.
      </Notice>
      <View
        style={{
          flexDirection: wide ? "row" : "column",
          gap: 20,
          alignItems: "flex-start",
        }}
      >
        <Card
          style={{
            flex: wide ? 1 : undefined,
            width: wide ? undefined : "100%",
          }}
        >
          <Badge>LATEST POLICY ILLUSTRATION</Badge>
          <Txt size={22}>Start with matching values</Txt>
          <Txt size={12} color={C.muted}>
            Enter values from the same contract year in your policy
            illustration. This tool models a single-insured policy; joint-life
            policies require carrier review.
          </Txt>
          <Field
            label="Insured's attained age (start of contract year)"
            value={age}
            onChange={(v) => edit(setAge, v)}
            numeric
            hint="Use your age on your most recent policy anniversary (start of the contract year)—not necessarily your current age today."
          />
          <AttainedAgeCalculator
            key={calculatorKey}
            onApply={(value) => edit(setAge, String(value))}
          />
          <Field
            label="Cash value (before surrender charges)"
            value={cash}
            onChange={(v) => edit(setCash, v)}
            numeric
            prefix="$"
            hint="Use the policy's cash value for that contract year before deducting surrender charges or policy loans. Confirm the exact §7702 cash value figure with your carrier."
          />
          <Field
            label="Death benefit"
            value={death}
            onChange={(v) => edit(setDeath, v)}
            numeric
            prefix="$"
            hint="Use the base death benefit for that contract year, excluding qualified additional benefits such as accidental death riders."
          />
          <Choices<PolicyTest>
            label="IRS tax test shown on the illustration"
            value={test}
            onChange={(v) => edit(setTest, v)}
            options={[
              { label: "Guideline Premium Test (GPT)", value: "gpt" },
              { label: "Cash Value Accumulation Test (CVAT)", value: "cvat" },
              { label: "Not sure", value: "unknown" },
            ]}
          />
          <Txt size={11} color={C.muted}>
            Look for &quot;GPT&quot; or &quot;CVAT&quot; in the policy summary
            on the Policy Specifications page or in Illustration Assumptions /
            tax-compliance footnotes of your illustration. The corridor table
            below applies to GPT.
          </Txt>
          {error ? <Notice error>{error}</Notice> : null}
          <Button onPress={review}>Review illustration values</Button>
          <Button
            secondary
            onPress={() => {
              setAge("");
              setCalculatorKey((key) => key + 1);
              setCash("");
              setDeath("");
              setTest("unknown");
              setResult(null);
              setError("");
            }}
          >
            Clear values
          </Button>
        </Card>
        <View
          style={{
            flex: wide ? 1 : undefined,
            width: wide ? undefined : "100%",
            gap: 20,
          }}
          accessibilityLiveRegion="polite"
        >
          <Card>
            <Badge color={C.teal}>CORRIDOR COMPARISON</Badge>
            {!result ? (
              <Txt color={C.muted}>
                Enter the illustration values and select Review to see the ratio
                and, for GPT policies, the age-based corridor minimum.
              </Txt>
            ) : (
              <>
                <Txt color={C.muted}>Death benefit ÷ cash value:</Txt>
                <Txt size={36}>
                  {(result.ratio * 100).toLocaleString("en-US", {
                    maximumFractionDigits: 2,
                  })}
                  %
                </Txt>
                <Txt color={C.muted}>
                  (
                  {result.ratio.toLocaleString("en-US", {
                    minimumFractionDigits: 1,
                    maximumFractionDigits: 4,
                  })}
                  ×)
                </Txt>
                {result.percent !== null ? (
                  <>
                    <Txt>
                      GPT corridor minimum at age {Number(age)}:{" "}
                      {result.percent}%
                    </Txt>
                    <Txt>
                      Illustrative minimum death benefit:{" "}
                      {money(result.minimum!, 2)}
                    </Txt>
                    <Txt size={22}>
                      {result.position === "above"
                        ? "Above the corridor minimum"
                        : result.position === "at"
                          ? "At the corridor minimum"
                          : "Below the corridor minimum"}
                    </Txt>
                    <Txt color={C.muted}>
                      {result.position === "below"
                        ? `Your entered death benefit (${money(parseIllustrationAmount(death), 2)}) is below the age-${Number(age)} GPT corridor minimum (${money(result.minimum!, 2)}). A shortfall on an active GPT policy needs carrier review: depending on the contract and correction rules, a death-benefit increase or distribution may be needed to preserve §7702 tax treatment. Double-check the tax test and cash value column; do not make policy changes based on this calculation alone.`
                        : result.position === "above"
                          ? `Your entered death benefit (${money(parseIllustrationAmount(death), 2)}) exceeds the age-${Number(age)} GPT corridor minimum (${money(result.minimum!, 2)}). A larger death benefit relative to cash value generally increases the Net Amount at Risk (NAR), which can raise Cost of Insurance (COI) charges when cash accumulation is your goal. This ratio alone does not establish tax compliance or policy efficiency. Review the full fee schedule with a qualified insurance professional.`
                          : `Your entered death benefit (${money(parseIllustrationAmount(death), 2)}) matches the age-${Number(age)} GPT corridor minimum (${money(result.minimum!, 2)}), allowing for penny rounding. Future cash value growth may require a higher death benefit to maintain the corridor, sometimes called riding the corridor; the adjustment depends on the contract. Meeting this ratio alone does not establish tax compliance or policy efficiency. Confirm the illustration values, tax test, and corridor rules directly with the carrier.`}
                    </Txt>
                  </>
                ) : (
                  <>
                    <Txt size={22}>Carrier verification required</Txt>
                    <Txt color={C.muted}>
                      {test === "gpt"
                        ? "The statutory IRC §7702(d)(2) corridor table ends at age 95 (100%). Post-95 maturity or extension rules depend on your contract. Ask the carrier to review later years; this tool does not extrapolate."
                        : test === "cvat"
                          ? "CVAT follows actuarial net single premium limits rather than this GPT table. Ask the carrier for the policy’s §7702 CVAT factors by attained age and the guaranteed versus current COI schedules."
                          : "Check the Policy Specifications page or Illustration Assumptions footnotes for GPT or CVAT. Confirm the tax test with the carrier before interpreting the ratio."}
                    </Txt>
                  </>
                )}
              </>
            )}
          </Card>
          <Card>
            <Txt size={20}>Review the whole policy</Txt>
            <Txt color={C.muted}>
              A corridor ratio is only one checkpoint—it does not evaluate
              policy charges, funding limits, lapse risk, or suitability for
              your goals. Modified Endowment Contract (MEC) testing under IRC
              §7702A is separate from GPT corridor limits.
            </Txt>
            <Card>
              <Badge>LISA · ILLUSTRATION REVIEW</Badge>
              <Txt size={20}>Have a cash-value policy illustration?</Txt>
              <Txt size={12} color={C.muted}>
                Upload the PDF to check the accumulation-design checklist,
                inspect the ledger and ask page-cited questions.
              </Txt>
              <Button onPress={() => router.push("/lisa")}>
                Open LISA analysis
              </Button>
            </Card>
            <ProtectionNote concise />
            <Link href={{ pathname: "/learn", params: { topic: "vul" } }}>
              <Txt color={C.green}>
                Open VUL illustration review checklist →
              </Txt>
            </Link>
            {insuranceSources.map((source) => (
              <ExternalLink
                key={source.url}
                href={source.url}
                style={{ paddingVertical: 8 }}
              >
                <Txt size={12} color={C.green}>
                  {source.title} ↗
                </Txt>
              </ExternalLink>
            ))}
          </Card>
        </View>
      </View>
      <Notice>
        Educational planning tool only. Displayed results do not establish
        policy efficiency, tax compliance, MEC status, or future performance.
        Confirm all policy values and tax rules with your carrier and a licensed
        professional.
      </Notice>
      <Txt size={11} color={C.muted}>
        Values stay in this screen’s session and are not uploaded.
      </Txt>
      {result && <SubscribeBanner title="More plain-English life insurance essays" />}
    </Shell>
  );
}
