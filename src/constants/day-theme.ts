/** Investing Order day mode. Accent fills and accessible text colors are separate. */
export const dayTheme = {
  colors: {
    canvas: "#FFFFFF",
    surface: "#F7F8FA",
    surfaceHover: "#EEF1F4",
    border: "#E3E9ED",
    textPrimary: "#0B0E11",
    textSecondary: "#5B6876",
    textMuted: "#8E9AA5",
    brand: "#00C805",
    brandHover: "#00B004",
    brandText: "#008A04",
    brandSoft: "#EBFCEB",
    danger: "#FF5000",
    dangerText: "#C93B00",
    dangerSoft: "#FFF2EC",
    warningText: "#B45309",
    warningSoft: "#FFFBEB",
    warningBorder: "#FDE68A",
    infoText: "#1D4ED8",
    infoSoft: "#EFF6FF",
    infoBorder: "#BFDBFE",
    buckets: {
      preTax: "#00C805",
      hsa: "#00A389",
      roth: "#2563EB",
      brokerage: "#64748B",
      education: "#7C3AED",
    },
    // Teal fill is too light for small labels; use the darker companion for text.
    hsaText: "#007563",
  },
  fonts: {
    heading: "PlusJakartaSans_700Bold",
    subheading: "PlusJakartaSans_600SemiBold",
    body: "Inter_400Regular",
    label: "Inter_500Medium",
    numeric: "Inter_600SemiBold",
    bold: "Inter_700Bold",
  },
  type: { hero: 36, title: 24, section: 18, body: 14, label: 14, helper: 12 },
} as const;

// Compatibility names used by the existing app primitives and screens.
export const investingColors = {
  bg: dayTheme.colors.canvas,
  surface: dayTheme.colors.surface,
  raised: dayTheme.colors.surfaceHover,
  line: dayTheme.colors.border,
  text: dayTheme.colors.textPrimary,
  muted: dayTheme.colors.textSecondary,
  green: dayTheme.colors.brandText,
  teal: dayTheme.colors.hsaText,
  blue: dayTheme.colors.infoText,
  purple: dayTheme.colors.buckets.education,
  amber: dayTheme.colors.warningText,
  brand: dayTheme.colors.brand,
  brandHover: dayTheme.colors.brandHover,
  brandSoft: dayTheme.colors.brandSoft,
  danger: dayTheme.colors.dangerText,
  dangerSoft: dayTheme.colors.dangerSoft,
  warningSoft: dayTheme.colors.warningSoft,
  warningBorder: dayTheme.colors.warningBorder,
  infoSoft: dayTheme.colors.infoSoft,
  infoBorder: dayTheme.colors.infoBorder,
};

export function readableAccent(color: string): string {
  if (color === dayTheme.colors.brand || color === dayTheme.colors.brandHover)
    return dayTheme.colors.brandText;
  if (color === dayTheme.colors.buckets.hsa) return dayTheme.colors.hsaText;
  if (color === dayTheme.colors.danger) return dayTheme.colors.dangerText;
  return color;
}
