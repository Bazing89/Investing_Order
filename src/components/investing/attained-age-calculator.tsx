import { useState } from "react";
import { Pressable, View } from "react-native";
import {
  calculateContractYearAttainedAge,
  contractYearAgeError,
  displayCalendarDate,
  localDateYMD,
} from "@/domain/insurance/contract-year-age";
import { DateInput } from "./date-input";
import { Button, C, Card, Icon, Notice, Txt } from "./ui";

export function AttainedAgeCalculator({
  onApply,
}: {
  onApply: (age: number) => void;
}) {
  const [open, setOpen] = useState(false);
  // These dates stay here: never part of plan storage, exports, URLs, or cloud snapshots.
  const [dob, setDob] = useState("");
  const [policyStart, setPolicyStart] = useState("");
  const [reviewDate, setReviewDate] = useState(() => localDateYMD(new Date()));
  const error = contractYearAgeError(dob, policyStart, reviewDate);
  const result = calculateContractYearAttainedAge(dob, policyStart, reviewDate);
  return (
    <View style={{ gap: 10 }}>
      <Pressable
        accessibilityRole="button"
        accessibilityState={{ expanded: open }}
        onPress={() => setOpen(!open)}
        style={({ pressed }) => ({
          minHeight: 44,
          flexDirection: "row",
          alignItems: "center",
          gap: 8,
          opacity: pressed ? 0.7 : 1,
        })}
      >
        <Txt size={12} color={C.green} style={{ flex: 1 }}>
          {open
            ? "Hide age calculator"
            : "Not sure? Calculate from DOB & policy anniversary"}
        </Txt>
        <Icon name={open ? "down" : "plus"} size={16} color={C.green} />
      </Pressable>
      {open && (
        <Card style={{ backgroundColor: C.surface, padding: 16, gap: 12 }}>
          <Txt size={12} color={C.muted}>
            All three dates are required. Dates stay on this screen and are not
            saved or uploaded.
          </Txt>
          <DateInput
            label="Insured's date of birth"
            value={dob}
            onChange={setDob}
          />
          <DateInput
            label="Policy start date"
            value={policyStart}
            onChange={setPolicyStart}
            hint="Found on your policy schedule or annual statement"
          />
          <DateInput
            label="Statement / review date"
            value={reviewDate}
            onChange={setReviewDate}
            hint="Defaults to today; change if reviewing a past or future illustration year"
          />
          {error && (
            <Notice error compact>
              {error}
            </Notice>
          )}
          {result && (
            <View style={{ gap: 8 }} accessibilityLiveRegion="polite">
              <Txt size={12} color={C.muted}>
                Most recent policy anniversary:
              </Txt>
              <Txt weight="600">
                {displayCalendarDate(result.contractYearStart)}
              </Txt>
              <Txt size={12} color={C.muted}>
                Start-of-contract-year attained age:
              </Txt>
              <Txt variant="numeric" size={24}>
                {result.attainedAge}
              </Txt>
              <Txt size={12} color={C.muted}>
                (Age Last Birthday)
              </Txt>
              {result.attainedAge > 120 && (
                <Notice error compact>
                  The calculated age is outside this tool’s supported range of
                  0–120.
                </Notice>
              )}
              <Button
                small
                disabled={result.attainedAge > 120}
                onPress={() => {
                  onApply(result.attainedAge);
                  setOpen(false);
                }}
              >
                Use age {result.attainedAge}
              </Button>
            </View>
          )}
          <Txt size={12} color={C.muted}>
            Calculated using Age Last Birthday. Some policies use Age Nearest
            Birthday—confirm the attained age shown on your policy illustration.
          </Txt>
          <Txt size={12} color={C.muted}>
            February 29 anniversaries and birthdays use February 28 in non-leap
            years; confirm your policy’s convention.
          </Txt>
        </Card>
      )}
    </View>
  );
}
