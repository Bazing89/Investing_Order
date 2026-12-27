import { useState } from "react";
import { Pressable, View } from "react-native";
import { money } from "@/domain/allocation/engine";
import type { Allocation, Result } from "@/domain/allocation/types";
import { C, Txt, Icon, kindColor, Badge, Notice } from "./ui";
const treatment = {
  roth: "ROTH · AFTER TAX",
  pretax: "PRE-TAX",
  hsa: "HSA · PRE-TAX",
  brokerage: "TAXABLE",
  education: "529 · EDUCATION",
  review: "CONDITIONAL · RESERVED",
};
export function LadderRow({
  row,
  index,
  next,
  joint = false,
  year = 2027,
}: {
  row: Allocation;
  index: number;
  next: boolean;
  joint?: boolean;
  year?: number;
}) {
  const [open, setOpen] = useState(false),
    color = kindColor[row.kind],
    funded = row.amount >= row.capacity;
  return (
    <View style={{ borderBottomWidth: 1, borderColor: C.line }}>
      <Pressable
        accessibilityRole="button"
        accessibilityLabel={`${row.title}, ${money(row.amount)}. Why this step?`}
        accessibilityState={{ expanded: open }}
        onPress={() => setOpen(!open)}
        style={({ hovered }) => ({
          flexDirection: "row",
          paddingVertical: 21,
          gap: 15,
          alignItems: "center",
          backgroundColor: hovered ? C.surface : "transparent",
        })}
      >
        <View
          style={{
            width: 36,
            height: 36,
            borderWidth: 1,
            borderColor: `${color}60`,
            borderRadius: 50,
            alignItems: "center",
            justifyContent: "center",
          }}
        >
          <Txt size={12} color={C.text}>
            {String(index + 1).padStart(2, "0")}
          </Txt>
        </View>
        <View style={{ flex: 1, gap: 5 }}>
          <Txt size={14} weight="500">
            {row.title}
          </Txt>
          <View
            style={{
              flexDirection: "row",
              alignItems: "center",
              flexWrap: "wrap",
              gap: 8,
            }}
          >
            <Badge color={C.muted}>
              {row.owner === "Household"
                ? joint
                  ? "Joint"
                  : "You"
                : row.owner}
            </Badge>
            <Txt size={9} color={C.muted}>
              {treatment[row.kind]}
            </Txt>
            {next && <Badge>Next dollar</Badge>}
          </View>
        </View>
        <View style={{ alignItems: "flex-end", gap: 6 }}>
          <Txt size={18} weight="500" style={{ fontVariant: ["tabular-nums"] }}>
            {money(row.amount)}
          </Txt>
          <Txt size={9} color={funded ? C.muted : C.green}>
            {row.kind === "review"
              ? "Review needed"
              : funded
                ? "Target allocated"
                : `${money(row.capacity - row.amount)} left`}
          </Txt>
        </View>
        <Icon name={open ? "down" : "chevron"} size={15} />
      </Pressable>
      {open && (
        <View style={{ gap: 12, paddingLeft: 51, paddingBottom: 22 }}>
          <Txt size={12} color={C.muted}>
            {row.reason}
          </Txt>
          {row.id.startsWith("match-") && (
            <Txt size={12} color={C.muted}>
              Employer 401(k) match does not count toward your employee deferral
              cap. Check whether your employer offers a year-end true-up before
              front-loading 401(k) contributions early in the year.
            </Txt>
          )}
          {row.kind === "hsa" && (
            <Txt size={12} color={C.muted}>
              Employer HSA deposits count toward the annual HSA limit.
              Contributions through an eligible employer cafeteria plan
              generally avoid Social Security and Medicare taxes; 7.65% is a
              common combined employee rate, but actual savings depend on wage
              limits and your payroll. This app excludes FICA savings. State
              treatment varies: California and New Jersey generally tax HSA
              contributions and earnings.
            </Txt>
          )}
          {row.kind === "roth" && row.id.startsWith("ira-") && (
            <Txt size={12} color={C.muted}>
              Contributions for {year} can generally be made up to the April {year + 1}
              tax filing deadline. Confirm the applicable deadline with the IRS
              and your custodian.
            </Txt>
          )}
          {row.kind === "pretax" && (
            <Txt size={12} color={C.muted}>
              Pre-tax contributions reduce federal taxable income today;
              distributions are generally taxed as ordinary income in
              retirement.
            </Txt>
          )}
          {row.kind === "brokerage" && (
            <Txt size={12} color={C.muted}>
              Taxable brokerage has no retirement age withdrawal restriction, so
              funds can be accessible before age 59½. Most gains on investments
              held more than one year use 0%, 15%, or 20% federal long-term
              capital-gains rates; short-term gains generally use
              ordinary-income rates. Special asset rates and NIIT may also
              apply.
            </Txt>
          )}
          {row.kind === "education" && (
            <Txt size={12} color={C.muted}>
              529 contributions are not federally deductible; state deductions
              and credits vary and are not modeled. An eligible 529-to-Roth IRA
              transfer may be available for the same beneficiary, subject to a
              15-year account requirement, exclusion of recent five-year
              contributions and earnings, annual IRA and compensation limits,
              direct transfer rules, and a $35,000 lifetime limit. Confirm
              eligibility before transferring.
            </Txt>
          )}
          <View style={{ height: 4, backgroundColor: C.line, borderRadius: 4 }}>
            <View
              style={{
                width: `${Math.min(100, row.capacity ? (row.amount / row.capacity) * 100 : 0)}%`,
                height: 4,
                backgroundColor: color,
                borderRadius: 4,
              }}
            />
          </View>
          <Txt size={11} color={C.muted}>
            This step: {money(row.amount)} of {money(row.capacity)} remaining
            capacity · Previously used: {money(row.existing)}
          </Txt>
          {row.employer > 0 && (
            <Txt size={11} color={C.green}>
              Additional employer match: {money(row.employer)} · outside your
              budget
            </Txt>
          )}
          <Txt size={11} color={C.muted}>
            Modeled federal income tax: {money(row.taxBefore, 2)} →{" "}
            {money(row.taxAfter, 2)} · Reduction:{" "}
            {money(row.taxBefore - row.taxAfter, 2)}
          </Txt>
        </View>
      )}
    </View>
  );
}
export function Ladder({
  result,
  joint = false,
  year = 2027,
}: {
  result: Result;
  joint?: boolean;
  year?: number;
}) {
  const rows = result.allocations.filter((row) => row.capacity > 0 || row.existing > 0);
  return (
    <View>
      {result.errors.map((e) => (
        <Notice key={e} error>
          {e}
        </Notice>
      ))}
      {rows.map((row, i) => (
        <LadderRow
          key={row.id}
          row={row}
          joint={joint}
          year={year}
          index={i}
          next={row.id === result.next?.id}
        />
      ))}
      {result.flexible > 0 && (
        <View style={{ paddingVertical: 20 }}>
          <Notice>
            {money(result.flexible)} remains flexible and unallocated after your
            targets.
          </Notice>
        </View>
      )}
    </View>
  );
}
