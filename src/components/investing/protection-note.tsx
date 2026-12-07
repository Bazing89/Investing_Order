import { View } from "react-native";
import { dayTheme } from "@/constants/theme";
import { Txt } from "./ui";

/** Protection guidance stays visible outside the collapsible checklist lessons. */
export function ProtectionNote({ concise = false }: { concise?: boolean }) {
  return (
    <View
      style={{
        backgroundColor: dayTheme.colors.warningSoft,
        borderColor: dayTheme.colors.warningBorder,
        borderWidth: 1,
        borderRadius: 12,
        padding: 16,
        gap: 10,
      }}
    >
      <Txt
        size={15}
        weight="600"
        color={dayTheme.colors.warningText}
        style={{ fontFamily: dayTheme.fonts.subheading }}
      >
        {concise
          ? "Protection vs. Accumulation"
          : "Important Note: Family Protection Comes First"}
      </Txt>
      {concise ? (
        <Txt size={14} style={{ lineHeight: 14 * 1.55 }}>
          Minimum-corridor designs discussed here focus on cash-value
          accumulation, not on sizing family protection. If your family relies
          on this policy to replace income, pay off a mortgage, or fund
          education, size the death benefit to that need (typically with
          standalone term coverage) and{" "}
          <Txt weight="600">
            do not reduce a needed death benefit just to lower Cost of Insurance
            (COI) charges.
          </Txt>
        </Txt>
      ) : (
        <Txt size={14} style={{ lineHeight: 14 * 1.55 }}>
          Everything here about minimum death benefits, corridor floors, and
          front-loaded funding describes a structure designed for{" "}
          <Txt weight="600">long-term cash-value accumulation</Txt>. It is not
          designed for family life insurance protection. If a policy’s purpose
          is to protect a family—to replace income, pay off a mortgage, or fund
          a child’s education if you die—the death benefit must be sized to that
          need, and a minimum-face accumulation design is the wrong tool for
          that job.{" "}
          <Txt weight="600">
            Protection needs come first, usually with enough term coverage,
            priced on its own.
          </Txt>{" "}
          Do not shrink the death benefit on a policy your family depends on to
          chase a lower cost of insurance.
        </Txt>
      )}
    </View>
  );
}
