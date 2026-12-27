import { SiteHub } from "@/components/investing/site-hub";
import { SubscribeBanner } from "@/components/home/subscribe-banner";

export default function International() {
  return (
    <SiteHub
      title="RR International"
      subtitle="Cross-border finance for globally connected households."
      intro="A place for practical discussions of US–India financial decisions, NRI banking, and the friction that appears when money crosses borders."
      items={[
        { title: "NRI banking in practice", description: "Planned coverage includes account setup, maintenance, and the practical differences between NRE and NRO accounts.", tag: "INDIA" },
        { title: "Banking friction and closures", description: "Planned case studies on the experience of managing NRI accounts, including Axis and ICICI banking workflows.", tag: "CASE STUDIES" },
        { title: "US–India financial considerations", description: "Cross-border questions to research across residency, accounts, transfers, and household planning.", tag: "CROSS-BORDER" },
      ]}
    >
      <SubscribeBanner publication="international" />
    </SiteHub>
  );
}
