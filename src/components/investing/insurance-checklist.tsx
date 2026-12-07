import { useState } from "react";
import { Pressable, View } from "react-native";
import { Badge, Button, C, Card, Icon, Notice, SectionTitle, Txt } from "./ui";
import { ProtectionNote } from "./protection-note";
import { insuranceSources } from "@/domain/insurance/corridor";

import * as Clipboard from "expo-clipboard";
import { ExternalLink } from "@/components/external-link";

const sections = [
  {
    title: "Design goal and illustration request",
    items: [
      "Confirm the need for permanent insurance and whether long-term cash accumulation is the intended goal.",
      "For this accumulation-focused design preference, request GPT with the minimum allowable death benefit, and ask the carrier to disclose Guideline Single Premium (GSP) and Guideline Level Premium (GLP) limits.",
      "GPT-only is this checklist’s design preference. CVAT is legally permitted; a CVAT illustration does not establish a defective policy.",
    ],
  },
  {
    title: "Funding and separate tax tests",
    items: [
      "Request a written premium amount and funding window, including whether additional premiums may be needed under adverse conditions.",
      "Discuss the proposed 95–99% guideline-limit funding target with the carrier. It is a design preference, not a safe harbor or a recommendation to pay that amount.",
      "IRC §7702 defines life insurance using GPT or CVAT. IRC §7702A separately determines MEC status using the 7-pay test; passing one test does not establish that the other is satisfied.",
      "Ask for separate §7702A 7-pay/MEC limits and confirmation of how premiums, benefit changes and distributions affect testing. Staying within GPT limits does not by itself establish non-MEC status.",
      "Illustrate no planned premiums after the funding window, and show when extra premiums would be required. Do not assume indefinite survival at zero premium.",
    ],
  },
  {
    title: "Death benefit structure",
    items: [
      "Ask the carrier to explain the minimum death benefit permitted for the proposed funding and the need for coverage above that amount.",
      "If using Option B followed by Option A, document the proposed switch year, availability, costs and tax consequences. Option B (Increasing) followed by Option A (Level) is a common accumulation-design approach, not a universal requirement. Benefit changes may trigger a material-change review, a new 7-pay MEC test, or reduced-benefit retesting; have the carrier confirm before making a change.",
      "Request a year-by-year net amount at risk and explain whether and when it declines. A DB/CV ratio alone cannot determine actual insurance charges.",
    ],
  },
  {
    title: "Costs and disclosures",
    items: [
      "Request current and guaranteed cost-of-insurance schedules, mortality and expense charges, monthly administration fees, premium loads, surrender-charge schedules and subaccount expense ratios.",
      "Ask how all-in costs are measured over time. The proposed 1.25% annual drag target is a design preference, not a statutory ceiling or a guarantee.",
    ],
  },
  {
    title: "Returns and stress testing",
    items: [
      "Request carrier-permitted illustrations at 7.5%, 6%, 4% and 0%, clearly identifying whether assumptions are gross or net of each fee. These are scenarios, not forecasts.",
      "Request net-of-fee values and a guaranteed maximum charges column, plus current-charge versus guaranteed-charge stress tests through age 90 and beyond, including the contractual maturity age.",
      "Ask the carrier to show lapse risk, additional premium needs, loans and adverse return sequences. An illustration does not guarantee survivability.",
    ],
  },
  {
    title: "Unresolved items to take back to the carrier",
    items: [
      "Missing guideline or MEC limits; unexplained death benefit above the design target; an undefined proposed B-to-A switch; premiums outside the intended window; or missing cost disclosures all require clarification.",
      "An illustration using CVAT does not match this GPT-focused request; ask for the requested alternative and an explanation rather than labeling the policy an automatic failure.",
      "Ask which design or funding changes remain possible and what contractual or tax consequences apply. Do not assume a policy can never be changed or repaired.",
    ],
  },
];

export function InsuranceChecklist() {
  const [open, setOpen] = useState<number | null>(0);
  const [copied, setCopied] = useState(false);
  const [copyError, setCopyError] = useState("");
  async function copyQuestions() {
    setCopied(false);
    setCopyError("");
    const content = [
      "VUL illustration review questions for my carrier / agent",
      ...sections.flatMap((section) => [
        "",
        section.title,
        ...section.items.map((item, i) => `${i + 1}. ${item}`),
      ]),
      "",
      ...insuranceSources.map((source) => `${source.title}: ${source.url}`),
    ].join("\n");
    try {
      const success = await Clipboard.setStringAsync(content);
      if (!success) throw Error("Clipboard unavailable");
      setCopied(true);
    } catch {
      setCopyError(
        "Could not copy questions. Select and copy the checklist text, or retry.",
      );
    }
  }
  return (
    <View style={{ gap: 16 }}>
      <SectionTitle
        title="VUL illustration review checklist"
        subtitle="Questions for your carrier and insurance professional"
      />
      <Notice>
        Intended for high earners evaluating permanent life insurance only after
        maximizing standard tax-advantaged accounts and confirming an insurance
        need.
      </Notice>
      <ProtectionNote />
      <Button
        secondary
        onPress={() => {
          void copyQuestions();
        }}
      >
        {copied ? "Questions copied" : "Copy questions for carrier / agent"}
      </Button>
      {copyError ? <Notice error>{copyError}</Notice> : null}
      <Notice>
        This checklist reflects a proposed GPT-focused, cash-accumulation
        design. Funding targets, cost targets and benefit-switch preferences are
        not legal requirements or a policy quality score. Structure and funding
        matter alongside carrier costs, policy terms, investment performance and
        your insurance needs.
      </Notice>
      {sections.map((section, i) => (
        <Card key={section.title}>
          <Pressable
            accessibilityRole="button"
            accessibilityState={{ expanded: open === i }}
            onPress={() => setOpen(open === i ? null : i)}
            style={{
              minHeight: 44,
              flexDirection: "row",
              alignItems: "center",
              gap: 12,
            }}
          >
            <View style={{ flex: 1, gap: 8 }}>
              <Badge color={C.teal}>REVIEW {i + 1}</Badge>
              <Txt size={20}>{section.title}</Txt>
            </View>
            <Icon name={open === i ? "down" : "plus"} />
          </Pressable>
          {open === i &&
            section.items.map((item, j) => (
              <View key={item} style={{ flexDirection: "row", gap: 10 }}>
                <Txt color={C.teal}>{j + 1}.</Txt>
                <View style={{ flex: 1 }}>
                  <Txt color={C.muted}>{item}</Txt>
                </View>
              </View>
            ))}
        </Card>
      ))}
      {insuranceSources.map((source) => (
        <ExternalLink
          key={source.url}
          href={source.url}
          style={{ paddingVertical: 10 }}
        >
          <Txt size={12} color={C.green}>
            {source.title} ↗
          </Txt>
        </ExternalLink>
      ))}
    </View>
  );
}
