import { useState } from "react";
import { Platform, Pressable, View } from "react-native";
import { DateTimePicker } from "@expo/ui/community/datetime-picker";
import {
  datePickerValue,
  localDateYMD,
} from "@/domain/insurance/contract-year-age";
import { Button, C, Txt } from "./ui";
export interface DateInputProps {
  label: string;
  value: string;
  onChange: (value: string) => void;
  hint?: string;
}
/** The Expo picker supplies its own native Host. Dates cross this boundary in local time. */
export function DateInput({ label, value, onChange, hint }: DateInputProps) {
  const [open, setOpen] = useState(false);
  return (
    <View style={{ gap: 6 }}>
      <Txt size={14} weight="500">
        {label}
      </Txt>
      <Pressable
        accessibilityRole="button"
        accessibilityLabel={`${label}: ${value || "Choose date"}`}
        accessibilityState={{ expanded: open }}
        onPress={() => setOpen(!open)}
        style={({ pressed }) => ({
          minHeight: 44,
          padding: 10,
          borderWidth: 1,
          borderColor: C.muted,
          borderRadius: 9,
          backgroundColor: pressed ? C.raised : C.bg,
        })}
      >
        <Txt variant="numeric">{value || "Choose date"}</Txt>
      </Pressable>
      {open && (
        <DateTimePicker
          value={datePickerValue(value) ?? new Date()}
          mode="date"
          display="spinner"
          themeVariant="light"
          accentColor={C.green}
          onValueChange={(_event, date) => {
            onChange(localDateYMD(date));
            if (Platform.OS === "android") setOpen(false);
          }}
          onDismiss={() => setOpen(false)}
        />
      )}
      {open && Platform.OS !== "android" && (
        <Button
          small
          secondary
          onPress={() => {
            if (!value) onChange(localDateYMD(new Date()));
            setOpen(false);
          }}
        >
          Done
        </Button>
      )}
      {hint && (
        <Txt size={12} color={C.muted}>
          {hint}
        </Txt>
      )}
    </View>
  );
}
