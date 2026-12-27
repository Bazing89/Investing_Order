import type { Href } from "expo-router";
import { View } from "react-native";
import { C, Icon, Txt, useWide } from "@/components/investing/ui";
import { LinkPressable } from "./link-pressable";
import { DEFAULT_TAX_YEAR } from "@/domain/tax/rules";
import { dayTheme } from "@/constants/day-theme";
import { SubscribeBanner } from "./subscribe-banner";

const routes = {
  investingOrder: "/plans/builder",
  corridorCheck: "/insurance",
  startReading: "/learn",
} as const satisfies Record<string, Href>;

const tools = [
  {
    title: `${DEFAULT_TAX_YEAR} Investing Order`,
    body: "See where your next investment dollar should go.",
    shortBody: "See where your next investment dollar should go.",
    icon: "layers",
    href: routes.investingOrder,
  },
  {
    title: "§ 7702 corridor check",
    body: "Test a life insurance illustration against the tax rule.",
    shortBody: "Test a life insurance illustration.",
    icon: "shield",
    href: routes.corridorCheck,
  },
] as const;

const paths = [
  {
    title: "Personal Finance",
    body: "Taxes, investing and life insurance, explained simply.",
    icon: "chart",
    essay: "Your Tax Bracket Is the Order of Operations",
    href: "https://raosrendezvous.substack.com/p/your-tax-bracket-is-the-order-of",
  },
  {
    title: "RR International",
    body: "Money decisions for a life between the US and India.",
    icon: "globe",
    essay: "Your US Estate Tax Is Probably Zero. Your India Paperwork Isn’t.",
    href: "https://rrinternational.substack.com/p/your-us-estate-tax-is-probably-zero",
  },
  {
    title: "Soul Searching",
    body: "Going Inwards essays on Advaita Vedānta and self-inquiry.",
    icon: "spark",
    essay: "Why Your Mind Feels Like a Browser With 50 Tabs Open",
    href: "https://goinginwards.substack.com/p/why-your-mind-feels-like-a-browser",
  },
] as const;

function IconTile({ name, size = 40 }: { name: string; size?: number }) {
  return (
    <View style={{ width: size, height: size, borderRadius: 11, backgroundColor: C.brandSoft, alignItems: "center", justifyContent: "center" }}>
      <Icon name={name} size={size / 2} color={C.green} />
    </View>
  );
}

export function HomeContent() {
  const wide = useWide();
  return (
    <View style={{ gap: wide ? 20 : 12 }}>
      <View
        style={{
          flexDirection: wide ? "row" : "column",
          alignItems: wide ? "center" : "stretch",
          gap: wide ? 40 : 12,
          padding: wide ? 28 : 0,
          borderRadius: 20,
          backgroundColor: wide ? C.surface : "transparent",
        }}
      >
        <View style={{ flex: wide ? 1 : undefined, gap: 0 }}>
          <View accessibilityRole="header" aria-level={1}>
            <Txt variant="heading" weight="700" style={{ fontSize: wide ? 28 : 24, lineHeight: wide ? 34 : 30, fontWeight: "700", letterSpacing: 0, textAlign: "left" }}>
              Know where your next investment dollar goes.
            </Txt>
            <Txt variant="heading" weight="500" color={C.muted} style={{ fontSize: wide ? 20 : 18, lineHeight: wide ? 28 : 26, fontWeight: "500", fontFamily: dayTheme.fonts.label, letterSpacing: 0, marginTop: 4, textAlign: "left" }}>
              Live thoughtfully.
            </Txt>
          </View>
          <Txt size={wide ? 15 : 14} color={C.muted} style={{ fontSize: wide ? 15 : 14, lineHeight: wide ? 22 : 20, letterSpacing: 0, fontWeight: "400", fontVariant: ["proportional-nums"], marginTop: 8, textAlign: "left" }}>
            {wide
              ? "Plain-English tools and essays on tax-smart investing, US–India life, and the deeper questions behind our choices."
              : "Plain-English tools and essays on money, US–India life and deeper questions."}
          </Txt>
          <View style={{ flexDirection: "row", flexWrap: "wrap", alignItems: "center", gap: wide ? 8 : 2, paddingTop: wide ? 20 : 16 }}>
            <LinkPressable
              href={routes.investingOrder}
              label="Plan my next dollar with Investing Order"
              style={{ minHeight: 48, paddingHorizontal: wide ? 24 : 16, borderRadius: 30, backgroundColor: C.brand, flexDirection: "row", alignItems: "center", justifyContent: "center", gap: 8 }}
              hoverStyle={{ backgroundColor: C.brandHover }}
            >
              <Txt size={15} weight="600">Plan my next dollar</Txt>
              <Icon name="arrow" size={17} color={C.text} />
            </LinkPressable>
            <LinkPressable
              href={routes.startReading}
              label="Start reading personal finance essays"
              style={{ minHeight: 48, paddingHorizontal: wide ? 16 : 10, borderRadius: 30, flexDirection: "row", alignItems: "center", gap: 8 }}
              hoverStyle={{ backgroundColor: C.raised }}
            >
              <Txt size={15} weight="600" color={C.green}>Start Reading</Txt>
              <Icon name="arrow" size={16} color={C.green} />
            </LinkPressable>
          </View>
        </View>
        <View style={{ flex: wide ? 1 : undefined, gap: wide ? 10 : 8 }}>
          {tools.map((tool) => (
            <LinkPressable
              key={tool.title}
              href={tool.href}
              label={tool.title}
              style={{ minHeight: 58, flexDirection: "row", alignItems: "center", gap: 14, padding: wide ? 18 : 9, borderRadius: 14, borderWidth: 1, borderColor: C.line, backgroundColor: C.bg }}
              hoverStyle={{ borderColor: C.green }}
            >
              <IconTile name={tool.icon} />
              <View style={{ flex: 1 }}>
                <Txt size={15} weight="600">{tool.title}</Txt>
                <Txt size={13} color={C.muted}>{tool.body}</Txt>
              </View>
              <Icon name="arrow" size={18} color={C.green} />
            </LinkPressable>
          ))}
        </View>
      </View>

      <View style={{ gap: wide ? 12 : 4 }}>
        <View accessibilityRole="header" aria-level={2}>
          <Txt variant="section">New here? Start with one essay</Txt>
        </View>
        <View style={{ flexDirection: wide ? "row" : "column", gap: wide ? 16 : 0 }}>
          {paths.map((path) => wide ? (
            <LinkPressable
              key={path.title}
              href={path.href}
              label={`${path.title}: ${path.essay}`}
              external
              style={{ flexGrow: 1, flexShrink: 1, flexBasis: 0, minHeight: 174, gap: 10, padding: 18, borderRadius: 16, borderWidth: 1, borderColor: C.line, backgroundColor: C.bg }}
              hoverStyle={{ borderColor: C.green }}
            >
              <View style={{ flexDirection: "row", alignItems: "center", gap: 12 }}>
                <IconTile name={path.icon} size={36} />
                <Txt variant="section" style={{ flexShrink: 1 }}>{path.title}</Txt>
              </View>
              <Txt size={13} color={C.muted} style={{ fontVariant: ["proportional-nums"] }}>{path.body}</Txt>
              <View style={{ flex: 1 }} />
              <Txt size={14} weight="600" color={C.green}>{path.essay} →</Txt>
            </LinkPressable>
          ) : (
            <LinkPressable
              key={path.title}
              href={path.href}
              label={`${path.title}: ${path.essay}`}
              external
              style={{ minHeight: 54, flexDirection: "row", alignItems: "center", gap: 12, paddingVertical: 6, borderBottomWidth: 1, borderColor: C.line }}
            >
              <IconTile name={path.icon} size={34} />
              <View style={{ flex: 1 }}>
                <Txt size={12} color={C.muted}>{path.title}</Txt>
                <Txt size={14} weight="600" style={{ lineHeight: 19 }}>{path.essay}</Txt>
              </View>
              <Icon name="arrow" size={16} color={C.green} />
            </LinkPressable>
          ))}
        </View>
      </View>

      <SubscribeBanner />
      <Txt size={12} color={C.muted} style={{ fontSize: 11, lineHeight: 16 }}>
        For education only; not financial, tax, or legal advice.
      </Txt>
    </View>
  );
}
