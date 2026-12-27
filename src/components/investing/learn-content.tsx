import { useRef, useState, type ElementRef } from "react";

import { View, Pressable, ScrollView } from "react-native";
import { Shell } from "@/components/investing/shell";
import {
  C,
  Button,
  Txt,
  Card,
  Badge,
  Icon,
  SectionTitle,
  Notice,
  useWide,
} from "@/components/investing/ui";
import { DEFAULT_TAX_YEAR, rulesFor } from "@/domain/tax/rules";
import { InsuranceChecklist } from "@/components/investing/insurance-checklist";
import { ExternalLink } from "@/components/external-link";
import { federalScope, rothCatchUpNote } from "@/constants/planning";

const lessons = [
  {
    topic: "tax",
    title: "Your tax bracket is a starting point.",
    tag: "THE BIG IDEA",
    body: "A marginal rate is the tax on your next taxable dollar. Your effective rate is modeled federal income tax divided by gross wages and supported other income. A pre-tax contribution can remove dollars from your highest current bracket, but later withdrawals may be taxable. Roth dollars are taxed now, with qualified withdrawals tax-free.",
  },
  {
    topic: "match",
    title: "First, capture the match.",
    tag: "01 · WORKPLACE",
    body: "Start with employee contributions needed to receive your employer’s match. Employer matching dollars are additional and do not consume your entered savings budget. Employer match does not use your employee deferral cap. Vesting determines when employer dollars become yours; a year-end true-up may restore missed match if contributions were front-loaded. Confirm both provisions with your plan.",
  },
  {
    topic: "hsa",
    title: "The HSA has a special place.",
    tag: "02 · HEALTH",
    body: "An HSA can combine deductible contributions with tax-free qualified medical withdrawals. Eligibility matters: coverage, Medicare enrollment, other insurance, annual contribution history and who owns the HSA can all change your room. Family coverage has one shared base limit, including employer deposits. The last-month rule can permit a full-year limit for December eligibility, but generally requires remaining eligible through the end of the following year; failed testing can cause income inclusion and a 10% additional tax. Medicare Part A enrollment after age 65 can be retroactive by up to six months, but not before Medicare eligibility; review HSA contribution timing before applying. This app models confirmed full-year eligibility only.",
  },
  {
    topic: "roth",
    title: "Roth or pre-tax? It depends.",
    tag: "03 · THE PIVOT",
    body: "In Rao's method, the 10% and 12% brackets use Roth. The 22% and 24% brackets split between Roth and pre-tax, based on the tax rate you expect in retirement. From 32% up, contributions go in pre-tax. The model recalculates marginal rates as deductions accumulate. Future retirement rates are a personal assumption, not a forecast. Relocating can change your retirement state tax rate, which this federal-only model does not estimate.",
  },
  {
    topic: "backdoor",
    title: "An IRA strategy is not an extra limit.",
    tag: "04 · ELIGIBILITY",
    body: "Traditional and Roth IRA contributions share an annual limit. Direct Roth eligibility phases out with modified adjusted gross income. A backdoor contribution and conversion can involve pro-rata taxation based on all relevant IRA balances and basis, including Traditional, Rollover, SEP, and SIMPLE IRAs. Use IRS Form 8606 to report nondeductible basis and conversions, and review year-end IRA balances. A reverse rollover of eligible pre-tax IRA funds into an accepting employer 401(k) before December 31 may reduce pro-rata IRA balances; nondeductible basis cannot be rolled into the plan. Check plan acceptance, timing, tax consequences, and separate spouse balances with a professional. The app reserves conditional dollars for review instead of claiming a tax-free conversion.",
  },
  {
    topic: "goals",
    title: "Flexibility before education.",
    tag: "05 · YOUR GOALS",
    body: "After retirement priorities, choose a brokerage target before funding a 529 goal. Brokerage has no statutory annual contribution limit; your target is a planning choice. Once both goals are met, excess funds remain flexible and unallocated. Most long-term capital gains use federal 0%, 15%, or 20% rates, while short-term gains generally use ordinary-income rates; special asset rates and NIIT may also apply. 529 contributions are not federally deductible; state benefits and gift-tax rules need separate review. Eligible direct 529-to-Roth IRA transfers for the same beneficiary have a $35,000 lifetime cap, a 15-year account requirement, five-year contribution/earnings exclusions, annual IRA limits, and compensation requirements. Confirm all eligibility rules with the providers; this app does not model rollovers.",
  },
];
export function LearnContent({
  initialTopic = "intro",
}: {
  initialTopic?: string;
}) {
  const rules = rulesFor(DEFAULT_TAX_YEAR);
  const initialIndex = lessons.findIndex(
    (lesson) => lesson.topic === initialTopic,
  );
  const [open, setOpen] = useState<number | null>(
    initialIndex < 0 ? (initialTopic === "intro" ? 0 : null) : initialIndex,
  );
  const wide = useWide();
  const scroll = useRef<ElementRef<typeof ScrollView>>(null);
  const positions = useRef<Record<string, number>>({});
  const pending = useRef<string | null>(
    initialTopic === "intro" ? null : initialTopic,
  );
  function jump(topic: string) {
    pending.current = topic;
    const index = lessons.findIndex((lesson) => lesson.topic === topic);
    if (index >= 0) setOpen(index);
    if (positions.current[topic] !== undefined)
      scroll.current?.scrollTo({ y: positions.current[topic], animated: true });
  }
  function place(topic: string, y: number) {
    positions.current[topic] = y;
    if (pending.current === topic) {
      scroll.current?.scrollTo({ y, animated: false });
      pending.current = null;
    }
  }
  return (
    <Shell
      scrollRef={scroll}
      title="Know the why behind the next move."
      subtitle="A little understanding goes a long way."
    >
      <View style={{ gap: 12 }}>
        <Txt size={14} weight="600">
          Jump to topic
        </Txt>
        <View style={{ flexDirection: "row", flexWrap: "wrap", gap: 8 }}>
          {[
            ...lessons.map((lesson) => ({
              topic: lesson.topic,
              label:
                lesson.topic === "backdoor"
                  ? "IRAs & pro-rata"
                  : lesson.topic === "tax"
                    ? "Tax brackets"
                    : lesson.topic === "roth"
                      ? "Roth vs. pre-tax"
                      : lesson.topic === "match"
                        ? "Employer match"
                        : lesson.topic === "hsa"
                          ? "HSA"
                          : "Brokerage & education",
            })),
            { topic: "vul", label: "VUL checklist" },
            { topic: "sources", label: "Sources" },
          ].map(({ topic, label }) => (
            <Button key={topic} small secondary onPress={() => jump(topic)}>
              {label}
            </Button>
          ))}
        </View>
      </View>
      <Card
        style={{
          backgroundColor: C.bg,
          borderColor: C.line,
          padding: wide ? 35 : 24,
        }}
      >
        <Badge>THE RAO’S RENDEZVOUS METHODOLOGY</Badge>
        <Txt size={wide ? 39 : 29} style={{ letterSpacing: -1, maxWidth: 650 }}>
          Your tax bracket is the order of operations.
        </Txt>
        <Txt size={13} color={C.muted} style={{ maxWidth: 600 }}>
          A practical framework for deciding which account gets your next
          dollar. Built around your household, your eligibility and the taxes on
          that dollar.
        </Txt>
        <ExternalLink href="https://raosrendezvous.substack.com/p/your-tax-bracket-is-the-order-of?r=778881">
          <Txt size={12} color={C.green}>
            Read the original article ↗
          </Txt>
        </ExternalLink>
      </Card>
      <SectionTitle
        title="Build your investing intuition"
        subtitle="Open a lesson to see how the framework works."
      />
      {lessons.map((lesson, i) => (
        <View
          key={lesson.topic}
          onLayout={(event) => place(lesson.topic, event.nativeEvent.layout.y)}
        >
          <Pressable
            accessibilityRole="button"
            accessibilityState={{ expanded: open === i }}
            onPress={() => setOpen(open === i ? null : i)}
          >
            <Card>
              <View
                style={{
                  flexDirection: "row",
                  justifyContent: "space-between",
                }}
              >
                <Badge color={i === 2 ? C.teal : C.green}>{lesson.tag}</Badge>
                <Icon name={open === i ? "down" : "plus"} />
              </View>
              <Txt size={23}>{lesson.title}</Txt>
              {open === i && (
                <View style={{ gap: 12 }}>
                  {i === 0 && (
                    <Txt weight="600">
                      Only dollars above each bracket threshold are taxed at the
                      higher rate—never your entire income.
                    </Txt>
                  )}
                  <Txt size={14} color={C.muted}>
                    {lesson.body}
                  </Txt>
                  {i === 3 && <Notice>{rothCatchUpNote(DEFAULT_TAX_YEAR)}</Notice>}
                </View>
              )}
            </Card>
          </Pressable>
        </View>
      ))}
      <View onLayout={(event) => place("vul", event.nativeEvent.layout.y)}>
        <InsuranceChecklist />
      </View>
      <View
        onLayout={(event) => place("sources", event.nativeEvent.layout.y)}
        style={{ gap: 16 }}
      >
        <SectionTitle
          title="The rules behind the math"
          subtitle={`Rules verified: ${rules.year} · Source-checked ${rules.verifiedAt} · ${rules.version} · Independent review pending`}
        />
        <Card>
          {rules.sources.map((source) => (
            <ExternalLink
              key={source.url}
              href={source.url}
              style={{ paddingVertical: 9 }}
            >
              <Txt size={12} color={C.green}>
                {source.title} ↗
              </Txt>
            </ExternalLink>
          ))}
        </Card>
      </View>
      <Notice>
        {federalScope} Independent tax review is pending. This model covers W-2
        Single and MFJ households and federal ordinary income only. It does not
        calculate state taxes, credits, AMT, preferential income, NIIT or IRMAA.
        Conversion simulators and full insurance policy evaluation are outside
        this release.
      </Notice>
    </Shell>
  );
}
