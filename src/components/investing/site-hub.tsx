import type { ReactNode } from "react";
import { View } from "react-native";
import { Shell } from "@/components/investing/shell";
import { Badge, C, Card, Icon, SectionTitle, Txt } from "@/components/investing/ui";
import { LinkPressable } from "@/components/home/link-pressable";

export type HubItem = {
  title: string;
  description: string;
  href?: "/plans" | "/insurance" | "/lisa" | "/learn" | "/settings";
  tag?: string;
};

export function SiteHub({
  title,
  subtitle,
  intro,
  items,
  featured,
  children,
  action,
}: {
  title: string;
  subtitle: string;
  intro: string;
  items: HubItem[];
  featured?: HubItem[];
  children?: ReactNode;
  action?: ReactNode;
}) {
  return (
    <Shell title={title} subtitle={subtitle} action={action}>
      <Card style={{ gap: 14, backgroundColor: C.surface, padding: 25 }}>
        <Badge>RAO’S RENDEZVOUS</Badge>
        <Txt size={25} weight="600" style={{ maxWidth: 760 }}>{intro}</Txt>
      </Card>
      {!!featured?.length && (
        <View style={{ gap: 12 }}>
          <SectionTitle title="Explore" subtitle="Start with a topic or tool." />
          <View style={{ flexDirection: "row", flexWrap: "wrap", gap: 14 }}>
            {featured.map((item) => (
              <HubCard key={item.title} item={item} />
            ))}
          </View>
        </View>
      )}
      <View style={{ gap: 12 }}>
        <SectionTitle title={featured?.length ? "Topics in this section" : "Topics and collections"} />
        <View style={{ flexDirection: "row", flexWrap: "wrap", gap: 14 }}>
          {items.map((item) => <HubCard key={item.title} item={item} />)}
        </View>
      </View>
      {children}
    </Shell>
  );
}

function HubCard({ item }: { item: HubItem }) {
  const content = (
    <Card style={{ flex: 1, minWidth: 245, maxWidth: 450, gap: 10 }}>
      {!!item.tag && <Badge>{item.tag}</Badge>}
      <View style={{ flexDirection: "row", alignItems: "center", gap: 12 }}>
        <Txt size={19} weight="600" style={{ flex: 1 }}>{item.title}</Txt>
        {item.href && <Icon name="arrow" size={17} color={C.green} />}
      </View>
      <Txt size={12} color={C.muted}>{item.description}</Txt>
    </Card>
  );
  if (!item.href) return content;
  return (
    <LinkPressable href={item.href} label={item.title} style={{ flexGrow: 1 }} hoverStyle={{ opacity: 0.83 }}>
      {content}
    </LinkPressable>
  );
}
