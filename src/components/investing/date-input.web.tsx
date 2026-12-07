import { useId } from "react";
import { View } from "react-native";
import { dayTheme } from "@/constants/theme";
import type { DateInputProps } from "./date-input";
import { C, Txt } from "./ui";
export function DateInput({ label, value, onChange, hint }: DateInputProps) {
  const id = useId();
  return (
    <View style={{ gap: 6 }}>
      <label
        htmlFor={id}
        style={{
          fontFamily: dayTheme.fonts.label,
          fontSize: 14,
          lineHeight: 1.5,
          color: C.text,
        }}
      >
        {label}
      </label>
      <input
        id={id}
        type="date"
        autoComplete="off"
        required
        value={value}
        min="0001-01-01"
        max="9999-12-31"
        onChange={(event) => onChange(event.currentTarget.value)}
        style={{
          boxSizing: "border-box",
          width: "100%",
          minWidth: 0,
          minHeight: 44,
          padding: 10,
          border: `1px solid ${C.muted}`,
          borderRadius: 9,
          backgroundColor: C.bg,
          color: C.text,
          fontFamily: dayTheme.fonts.numeric,
          fontSize: 15,
          fontVariantNumeric: "tabular-nums",
          colorScheme: "light",
        }}
      />
      {hint && (
        <Txt size={12} color={C.muted}>
          {hint}
        </Txt>
      )}
    </View>
  );
}
