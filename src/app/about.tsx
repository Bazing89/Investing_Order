import { View } from "react-native";
import { ExternalLink } from "@/components/external-link";
import { SiteHub } from "@/components/investing/site-hub";
import { Card, C, Txt } from "@/components/investing/ui";

export default function About() {
  return (
    <SiteHub
      title="About Rao’s Rendezvous"
      subtitle="A permanent home for tools, writing, and inquiry."
      intro="Rao’s Rendezvous brings practical personal-finance tools and essays together with writing about purpose, self-inquiry, and society. The aim is to make complex ideas easier to explore and put into context."
      items={[
        { title: "Financial clarity", description: "Interactive tools and educational writing to help people examine their choices and assumptions.", tag: "MISSION" },
        { title: "A wider conversation", description: "Personal finance, cross-border experience, inner life, and the systems around us belong in the same conversation.", tag: "PERSPECTIVE" },
      ]}
    >
      <View style={{ gap: 12 }}>
        <Card style={{ gap: 10 }}>
          <Txt size={18} weight="600">Follow the writing</Txt>
          <ExternalLink href="https://raosrendezvous.substack.com/p/your-tax-bracket-is-the-order-of?r=778881">
            <Txt size={12} color={C.green}>Rao’s Rendezvous on Substack ↗</Txt>
          </ExternalLink>
          <Txt size={11} color={C.muted}>Links for Going Inwards, YouTube, Reddit, and LinkedIn can be added when their public destinations are supplied.</Txt>
        </Card>
      </View>
    </SiteHub>
  );
}
