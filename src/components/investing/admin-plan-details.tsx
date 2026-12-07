import { useState } from "react";
import { View } from "react-native";
import { Button, C, Txt } from "./ui";

function Details({
  values,
  depth = 0,
}: {
  values: Record<string, unknown>;
  depth?: number;
}) {
  if (depth > 8)
    return <Txt size={12}>Additional nested details unavailable.</Txt>;
  return (
    <View style={{ gap: 8, paddingLeft: depth ? 12 : 0 }}>
      {Object.entries(values).map(([key, value]) => {
        const label = key
          .replace(/([a-z])([A-Z])/g, "$1 $2")
          .replace(/_/g, " ");
        return (
          <View key={key} style={{ gap: 4 }}>
            {value !== null && typeof value === "object" ? (
              <>
                <Txt size={12} weight="600">
                  {label}
                </Txt>
                <Details
                  values={value as Record<string, unknown>}
                  depth={depth + 1}
                />
              </>
            ) : (
              <Txt size={12} color={C.muted}>
                {label}:{" "}
                {value === null
                  ? "Not provided"
                  : typeof value === "boolean"
                    ? value
                      ? "Yes"
                      : "No"
                    : String(value)}
              </Txt>
            )}
          </View>
        );
      })}
    </View>
  );
}
export function PlanDetails({
  title,
  values,
}: {
  title: string;
  values: Record<string, unknown>;
}) {
  const [open, setOpen] = useState(false);
  return (
    <View
      style={{
        gap: 12,
        paddingVertical: 12,
        borderBottomWidth: 1,
        borderColor: C.line,
      }}
    >
      <Txt weight="600">{title}</Txt>
      <Button secondary onPress={() => setOpen((v) => !v)}>
        {open ? "Hide plan details" : "View plan details"}
      </Button>
      {open && <Details values={values} />}
    </View>
  );
}
