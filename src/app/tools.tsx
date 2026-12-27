import { SiteHub } from "@/components/investing/site-hub";
import { C, Notice, Txt } from "@/components/investing/ui";

export default function Tools() {
  return (
    <SiteHub
      title="Financial Tools"
      subtitle="Interactive frameworks for your next financial decision."
      action={<Txt size={13} weight="600">investing order<Txt color={C.green}>.</Txt></Txt>}
      intro="Explore your 2027 contribution order, review life insurance illustrations, and turn the results into a practical plan."
      featured={[
        { title: "Investing Order · 2027 Ladder", description: "Build a household contribution plan around eligibility, employer match, tax brackets, and your goals.", href: "/plans", tag: "FLAGSHIP TOOL" },
        { title: "§ 7702 Corridor Check", description: "Compare an entered death benefit with the age-based GPT corridor. This check is educational and does not establish policy quality or compliance.", href: "/insurance", tag: "INSURANCE TOOL" },
      ]}
      items={[
        { title: "My plans", description: "Create, compare, and review household contribution scenarios.", href: "/plans" },
        { title: "LISA illustration analysis", description: "Review a life insurance illustration with a structured checklist, extracted evidence, and deterministic metrics.", href: "/lisa" },
        { title: "Learning library", description: "Read the methodology behind the investment order and the assumptions used by the planner.", href: "/learn" },
      ]}
    >
      <Notice compact>
        Educational use only. Federal income tax estimates only; excludes FICA, state/local taxes, 3.8% NIIT, and AMT. Rules 2027.1-preview · Independent tax review pending.
      </Notice>
    </SiteHub>
  );
}
