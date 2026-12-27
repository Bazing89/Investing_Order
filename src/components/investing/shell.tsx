import { Link, usePathname, router, type Href } from "expo-router";
import { useState, type ReactNode, type Ref, type ElementRef } from "react";
import { View, ScrollView, Pressable, ActivityIndicator } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { C, Txt, Icon, Button, Notice, useWide } from "./ui";
import { usePlans } from "@/features/plan-store";
import { DEFAULT_TAX_YEAR, type TaxYear } from "@/domain/tax/rules";

const nav = [
  { label: "Overview", href: "/", icon: "home", children: [] },
  { label: "My plans", href: "/plans", icon: "plans", children: [] },
  {
    label: "Personal Finance",
    href: "/learn",
    icon: "chart",
    children: [
      { label: "Taxes & NIIT", href: "/learn?topic=tax" },
      { label: "Factor ETFs", href: "/learn" },
      { label: "Life Insurance Lab", href: "/insurance" },
    ],
  },
  { label: "RR International", href: "/international", icon: "globe", children: [] },
  { label: "Financial Tools", href: "/tools", icon: "layers", children: [] },
  { label: "Soul Searching", href: "/soul-searching", icon: "spark", children: [] },
  { label: "Videos & Resources", href: "/videos-resources", icon: "play", children: [] },
  { label: "About", href: "/about", icon: "info", children: [] },
] as const;

function selectedFor(href: string, pathname: string, children: readonly { href: string }[]) {
  return pathname === href || pathname.startsWith(`${href}/`) || children.some((child) => pathname.startsWith(child.href.split("?")[0]));
}

function BrandLockup({ closeMenu }: { closeMenu?: () => void }) {
  return (
    <Link href="/" accessibilityLabel="Rao’s Rendezvous home" asChild>
      <Pressable onPress={closeMenu} style={{ minHeight: 44, flexDirection: "row", alignItems: "center", gap: 10 }}>
        <View style={{ width: 35, height: 35, borderWidth: 1.5, borderColor: C.green, borderRadius: 12, alignItems: "center", justifyContent: "center", backgroundColor: C.brandSoft }}>
          <Txt size={12} weight="700" color={C.green}>RR</Txt>
        </View>
        <View style={{ flex: 1, minWidth: 0, gap: 1 }}>
          <Txt size={17} weight="700" style={{ letterSpacing: -0.45 }}>Rao’s Rendezvous</Txt>
          <Txt size={11} weight="500" color={C.muted} style={{ fontVariant: ["proportional-nums"] }}>Tax-smart wealth</Txt>
        </View>
      </Pressable>
    </Link>
  );
}

function NavigationItems({ pathname, closeMenu }: { pathname: string; closeMenu?: () => void }) {
  return (
    <View style={{ gap: 4 }}>
      {nav.map((item) => {
        const selected = selectedFor(item.href, pathname, item.children);
        return (
          <View key={item.href} style={{ gap: 2 }}>
            <Link href={item.href as Href} asChild>
              <Pressable
                onPress={closeMenu}
                accessibilityRole="link"
                accessibilityState={{ selected }}
                style={{
                  minHeight: 44,
                  paddingVertical: 8,
                  paddingHorizontal: 12,
                  gap: 10,
                  flexDirection: "row",
                  alignItems: "center",
                  borderRadius: 8,
                  backgroundColor: selected ? C.brandSoft : "transparent",
                }}
              >
                <Icon name={item.icon} size={19} color={selected ? C.green : C.muted} />
                <Txt size={12} weight={selected ? "600" : "400"} color={selected ? C.green : C.text}>{item.label}</Txt>
              </Pressable>
            </Link>
            {selected && item.children.map((child) => (
              <Link key={child.href} href={child.href as Href} asChild>
                <Pressable onPress={closeMenu} style={{ minHeight: 44, paddingLeft: 42, paddingVertical: 11, borderRadius: 6 }}>
                  <Txt size={11} color={pathname.startsWith(child.href.split("?")[0]) ? C.green : C.muted}>{child.label}</Txt>
                </Pressable>
              </Link>
            ))}
          </View>
        );
      })}
    </View>
  );
}

export function Shell({
  children,
  title,
  subtitle,
  action,
  scrollRef,
  hideHeading = false,
  hideFooter = false,
  taxYear = DEFAULT_TAX_YEAR,
}: {
  children: ReactNode;
  title: string;
  subtitle?: string;
  action?: ReactNode;
  scrollRef?: Ref<ElementRef<typeof ScrollView>>;
  hideHeading?: boolean;
  hideFooter?: boolean;
  taxYear?: TaxYear;
}) {
  const wide = useWide();
  const pathname = usePathname();
  const insets = useSafeAreaInsets();
  const store = usePlans();
  const [menuOpen, setMenuOpen] = useState(false);
  const closeMenu = () => setMenuOpen(false);

  return (
    <View style={{ flex: 1, backgroundColor: C.bg, flexDirection: "row", paddingTop: insets.top }}>
      {wide && (
        <View style={{ width: 248, flexGrow: 0, height: "100%", paddingHorizontal: 16, paddingTop: 20, paddingBottom: 16, borderRightWidth: 1, borderColor: C.line }}>
          <BrandLockup />
          <ScrollView style={{ flex: 1, marginTop: 16 }} contentContainerStyle={{ gap: 15, paddingBottom: 12 }}>
            <NavigationItems pathname={pathname} />
          </ScrollView>
          <View style={{ flexShrink: 0, gap: 11, paddingTop: 12, paddingBottom: 16, borderTopWidth: 1, borderColor: C.line }}>
            <View style={{ flexDirection: "row", gap: 8, alignItems: "center" }}>
              <Icon name="shield" size={14} color={C.muted} />
              <Txt size={10} color={C.muted}>{store.status}</Txt>
            </View>
            <Pressable onPress={() => router.push("/settings")} accessibilityRole="link" style={{ flexDirection: "row", gap: 10, alignItems: "center", minHeight: 44 }}>
              <View style={{ width: 32, height: 32, backgroundColor: C.brandSoft, borderRadius: 18, justifyContent: "center", alignItems: "center" }}>
                <Txt color={C.green} size={10} weight="600">RR</Txt>
              </View>
              <View>
                <Txt size={11}>{store.session ? "Your account" : "Your workspace"}</Txt>
                <Txt size={9} color={C.muted}>{store.session ? "Signed in" : "Local preview"}</Txt>
              </View>
            </Pressable>
          </View>
        </View>
      )}
      <View style={{ flex: 1, minWidth: 0 }}>
        {!wide && (
          <View style={{ minHeight: 58, paddingHorizontal: 19, paddingVertical: 11, flexDirection: "row", alignItems: "center", justifyContent: "space-between", borderBottomWidth: 1, borderColor: C.line, backgroundColor: C.bg }}>
            <BrandLockup closeMenu={closeMenu} />
            <Pressable onPress={() => setMenuOpen((open) => !open)} accessibilityRole="button" accessibilityLabel={menuOpen ? "Close navigation menu" : "Open navigation menu"} accessibilityState={{ expanded: menuOpen }} style={{ minWidth: 44, minHeight: 44, alignItems: "center", justifyContent: "center", borderRadius: 10, backgroundColor: menuOpen ? C.brandSoft : C.surface }}>
              <Icon name={menuOpen ? "close" : "menu"} color={C.text} size={21} />
            </Pressable>
          </View>
        )}
        {!wide && menuOpen && (
          <View style={{ maxHeight: 390, paddingHorizontal: 16, paddingTop: 10, paddingBottom: 14, borderBottomWidth: 1, borderColor: C.line, backgroundColor: C.bg }}>
            <ScrollView contentContainerStyle={{ gap: 5 }}>
              <NavigationItems pathname={pathname} closeMenu={closeMenu} />
              <Pressable onPress={() => { closeMenu(); router.push("/settings"); }} style={{ minHeight: 44, justifyContent: "center", paddingVertical: 11, paddingHorizontal: 12 }}>
                <Txt size={12} color={C.green}>Your account and settings →</Txt>
              </Pressable>
            </ScrollView>
          </View>
        )}
        <ScrollView
          ref={scrollRef}
          keyboardShouldPersistTaps="handled"
          contentInsetAdjustmentBehavior="automatic"
          contentContainerStyle={{
            paddingHorizontal: wide ? 43 : 21,
            paddingTop: wide ? 28 : 14,
            paddingBottom: wide ? 24 : 72,
            gap: 29,
            maxWidth: 1200,
            width: "100%",
            alignSelf: "center",
          }}
        >
          {!hideHeading && (
            <View style={{ flexDirection: "row", alignItems: "center", gap: 12, justifyContent: "space-between" }}>
              <View style={{ gap: 5, flex: 1 }}>
                <Txt variant="heading" weight="700" style={{ letterSpacing: -0.48 }}>{title}</Txt>
                {!!subtitle && <Txt size={12} color={C.muted}>{subtitle}</Txt>}
              </View>
              {action ?? (wide && (
                <View style={{ flexDirection: "row", gap: 8, alignItems: "center", borderWidth: 1, borderColor: C.line, borderRadius: 7, padding: 11 }}>
                  <Icon name="clock" size={14} />
                  <Txt size={11}>{taxYear} IRS limits</Txt>
                </View>
              ))}
            </View>
          )}
          {!!store.error && (
            <View style={{ gap: 10 }}>
              <Notice error>{store.error}</Notice>
              <Button secondary small onPress={store.retry}>Retry loading</Button>
            </View>
          )}
          {store.loading ? <ActivityIndicator color={C.green} accessibilityLabel="Loading saved plans" /> : children}
          {!hideFooter && (
            <View style={{ marginTop: 32, borderTopWidth: 1, borderColor: C.line, paddingTop: 16, gap: 5 }}>
              <Txt size={11} color={C.muted}>Built for clarity. Designed for your next move. · {taxYear}</Txt>
              <Link href="/tools" accessibilityLabel="Read educational disclaimer and model scope">
                <Txt size={10} color={C.muted}>Educational disclaimer and model scope ↗</Txt>
              </Link>
            </View>
          )}
        </ScrollView>
      </View>
    </View>
  );
}
