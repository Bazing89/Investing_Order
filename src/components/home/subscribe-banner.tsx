import { View } from "react-native";
import { C, Icon, Txt, useWide } from "@/components/investing/ui";
import { LinkPressable } from "./link-pressable";

const publications = {
  finance: "https://raosrendezvous.substack.com/subscribe",
  international: "https://rrinternational.substack.com/subscribe",
  inwards: "https://goinginwards.substack.com/subscribe",
} as const;

export function SubscribeBanner({
  publication = "finance",
  title = "Found this useful? Stay in touch.",
  body = "New essays by email. Unsubscribe any time.",
}: {
  publication?: keyof typeof publications;
  title?: string;
  body?: string;
}) {
  const wide = useWide();
  return (
    <View
      style={{
        flexDirection: "row",
        alignItems: "center",
        gap: 14,
        paddingVertical: wide ? 10 : 6,
        paddingHorizontal: wide ? 20 : 14,
        borderRadius: 14,
        backgroundColor: C.surface,
      }}
    >
      {wide && <Icon name="mail" size={20} color={C.green} />}
      <View style={{ flex: 1 }}>
        <Txt size={14} weight="600">{title}</Txt>
        {wide && <Txt size={13} color={C.muted}>{body}</Txt>}
      </View>
      <LinkPressable
        href={publications[publication]}
        label={`Subscribe to ${publication} essays`}
        external
        style={{
          minHeight: 44,
          paddingHorizontal: 18,
          borderRadius: 30,
          borderWidth: 1,
          borderColor: C.muted,
          backgroundColor: C.bg,
          alignItems: "center",
          justifyContent: "center",
        }}
        hoverStyle={{ backgroundColor: C.raised }}
      >
        <Txt size={14} weight="600">Subscribe</Txt>
      </LinkPressable>
    </View>
  );
}
