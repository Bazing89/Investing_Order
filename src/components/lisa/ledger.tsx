import { useState } from "react";
import { View, ScrollView } from "react-native";
import Svg, { Polyline, Line as SvgLine } from "react-native-svg";
import { Button, Txt, C } from "@/components/investing/ui";
import { money } from "@/domain/allocation/engine";
import type { LedgerRow } from "@/lib/lisa/types";
export function LisaLedger({
  rows,
  onPage,
}: {
  rows: LedgerRow[];
  onPage: (page: number) => void;
}) {
  const [table, setTable] = useState(false),
    [page, setPage] = useState(0);
  const max = Math.max(
    1,
    ...rows.flatMap((r) => [
      r.cashValueBeforeSurrender,
      r.cumulativePremium,
      r.deathBenefit - r.cashValueBeforeSurrender,
    ]),
  );
  const point = (get: (r: LedgerRow) => number) =>
    rows
      .map(
        (r, i) =>
          `${20 + (i / Math.max(1, rows.length - 1)) * 560},${200 - (Math.max(0, get(r)) / max) * 180}`,
      )
      .join(" ");
  const columns = [
    "Year",
    "BOY age",
    "Premium",
    "Cumulative",
    "Account value",
    "Surrender value",
    "Death benefit",
    "NAR",
    "Charges",
    "PDF page",
  ];
  return (
    <View style={{ gap: 14 }}>
      <View style={{ flexDirection: "row", gap: 10, flexWrap: "wrap" }}>
        <Button small secondary={!table} onPress={() => setTable(true)}>
          Ledger table
        </Button>
        <Button small secondary={table} onPress={() => setTable(false)}>
          Value chart
        </Button>
      </View>
      {!rows.length ? (
        <Txt size={12}>No verifiable ledger rows were extracted.</Txt>
      ) : table ? (
        <>
          <ScrollView
            horizontal
            accessibilityLabel="Year-by-year illustration ledger"
          >
            <View>
              <View
                style={{
                  flexDirection: "row",
                  backgroundColor: C.surface,
                  paddingVertical: 12,
                }}
              >
                {columns.map((c) => (
                  <Txt
                    key={c}
                    size={11}
                    weight="600"
                    style={{
                      width: c === "Year" || c === "BOY age" ? 65 : 125,
                    }}
                  >
                    {c}
                  </Txt>
                ))}
              </View>
              {rows.slice(page * 15, page * 15 + 15).map((r) => (
                <View
                  key={r.policyYear}
                  style={{
                    flexDirection: "row",
                    paddingVertical: 10,
                    borderBottomWidth: 1,
                    borderColor: C.line,
                  }}
                >
                  {[
                    r.policyYear,
                    r.attainedAgeStartOfYear,
                    ...[
                      r.annualPremium,
                      r.cumulativePremium,
                      r.cashValueBeforeSurrender,
                      r.cashSurrenderValue,
                      r.deathBenefit,
                      r.deathBenefit - r.cashValueBeforeSurrender,
                    ].map(money),
                    r.totalPolicyCharges === null ||
                    r.totalPolicyCharges === undefined
                      ? "Not disclosed"
                      : money(r.totalPolicyCharges),
                  ].map((v, i) => (
                    <Txt key={i} size={11} style={{ width: i < 2 ? 65 : 125 }}>
                      {v}
                    </Txt>
                  ))}
                  <Button small secondary onPress={() => onPage(r.pageNumber)}>
                    [Page {r.pageNumber}]
                  </Button>
                </View>
              ))}
            </View>
          </ScrollView>
          <View style={{ flexDirection: "row", gap: 10 }}>
            <Button
              small
              secondary
              disabled={page === 0}
              onPress={() => setPage((v) => v - 1)}
            >
              Previous rows
            </Button>
            <Button
              small
              secondary
              disabled={(page + 1) * 15 >= rows.length}
              onPress={() => setPage((v) => v + 1)}
            >
              Next rows
            </Button>
          </View>
        </>
      ) : (
        <>
          <Svg
            width="100%"
            height={220}
            viewBox="0 0 600 220"
            accessibilityRole="image"
            accessibilityLabel="Illustrated account value, cumulative premiums and net amount at risk over policy years. Not investment performance or a guarantee."
          >
            <SvgLine x1={20} y1={200} x2={580} y2={200} stroke={C.line} />
            <Polyline
              points={point((r) => r.cashValueBeforeSurrender)}
              stroke="#008A04"
              strokeWidth={3}
              fill="none"
            />
            <Polyline
              points={point((r) => r.cumulativePremium)}
              stroke="#1D4ED8"
              strokeWidth={2}
              fill="none"
            />
            <Polyline
              points={point((r) => r.deathBenefit - r.cashValueBeforeSurrender)}
              stroke="#B45309"
              strokeWidth={2}
              fill="none"
            />
          </Svg>
          <View style={{ flexDirection: "row", flexWrap: "wrap", gap: 16 }}>
            <Txt size={11} color="#008A04">
              ● Account value
            </Txt>
            <Txt size={11} color="#1D4ED8">
              ● Cumulative premiums
            </Txt>
            <Txt size={11} color="#B45309">
              ● NAR
            </Txt>
          </View>
          <Txt size={11} color={C.muted}>
            Policy years {rows[0].policyYear}–{rows.at(-1)?.policyYear} · scale
            $0–{money(max)} · illustrated values, not guaranteed performance.
          </Txt>
        </>
      )}
    </View>
  );
}
