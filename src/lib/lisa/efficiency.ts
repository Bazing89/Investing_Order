import { corridorPercent } from "../../domain/insurance/corridor";
import type { EfficiencyMetrics, LedgerRow, ParsedIllustration } from "./types";

export function cashValueIRR(
  rows: LedgerRow[],
  year: number,
  timing: ParsedIllustration["premiumTiming"],
): number | null {
  if (timing === "UNKNOWN") return null;
  const ledger = rows
    .filter((r) => r.policyYear <= year)
    .sort((a, b) => a.policyYear - b.policyYear);
  if (ledger.length !== year || ledger.some((r, i) => r.policyYear !== i + 1))
    return null;
  const terminal = ledger[year - 1].cashSurrenderValue;
  if (terminal <= 0 || !ledger.some((r) => r.annualPremium > 0)) return null;
  const value = (rate: number) =>
    ledger.reduce(
      (s, r) =>
        s +
        r.annualPremium *
          Math.pow(
            1 + rate,
            year - r.policyYear + (timing === "BEGINNING_OF_YEAR" ? 1 : 0),
          ),
      0,
    ) - terminal;
  let lo = -0.999999,
    hi = 1;
  while (value(hi) < 0 && hi < 1024) hi *= 2;
  if (value(lo) > 0 || value(hi) < 0) return null;
  // Bounded bisection avoids Newton-Raphson divergence for front-loaded funding.
  for (let n = 0; n < 160; n++) {
    const mid = (lo + hi) / 2;
    if (value(mid) > 0) hi = mid;
    else lo = mid;
  }
  return ((lo + hi) / 2) * 100;
}
export function computeEfficiency(p: ParsedIllustration): EfficiencyMetrics {
  const rows = [...p.ledger].sort((a, b) => a.policyYear - b.policyYear),
    m = p.metadata;
  const timing = p.hasDistributions === false ? p.premiumTiming : "UNKNOWN";
  const irr20 = cashValueIRR(rows, 20, timing);
  const nar = (r: LedgerRow) => r.deathBenefit - r.cashValueBeforeSurrender;
  const initial = rows.find((r) => r.policyYear === 1),
    ten = rows.find((r) => r.policyYear === 10);
  const switchRow =
    m.dbSwitchYearInWriting === null
      ? undefined
      : rows.find((r) => r.policyYear === m.dbSwitchYearInWriting);
  const after = switchRow
    ? rows.find((r) => r.policyYear === switchRow.policyYear + 1)
    : undefined;
  return {
    overallVerdict: "INCOMPLETE_DATA",
    automaticFailReasons: [],
    estimatedAllInDragPct: m.fees.estimatedAllInAnnualDragPct,
    breakevenYear:
      rows.find(
        (r) =>
          r.cumulativePremium > 0 &&
          r.cashSurrenderValue >= r.cumulativePremium,
      )?.policyYear ?? null,
    year10CashValueIRR: cashValueIRR(rows, 10, timing),
    year20CashValueIRR: irr20,
    year30CashValueIRR: cashValueIRR(rows, 30, timing),
    narDeclinePctByYear10:
      initial && ten && nar(initial) > 0
        ? (1 - nar(ten) / nar(initial)) * 100
        : null,
    narDeclinePctAfterSwitch:
      switchRow && after && nar(switchRow) > 0
        ? (1 - nar(after) / nar(switchRow)) * 100
        : null,
    // Gross-minus-IRR is a return gap, NOT an estimate of fee-only drag.
    illustratedReturnGapPct:
      m.taxTest === "GPT" && p.grossReturnPct !== null && irr20 !== null
        ? p.grossReturnPct - irr20
        : null,
    corridorComplianceIssues:
      p.ageBasis === "UNKNOWN" || m.taxTest !== "GPT"
        ? []
        : rows.flatMap((r) => {
            const min = corridorPercent(r.attainedAgeStartOfYear);
            if (min === null || r.cashValueBeforeSurrender <= 0) return [];
            return r.deathBenefit + 1 < (r.cashValueBeforeSurrender * min) / 100
              ? [
                  {
                    policyYear: r.policyYear,
                    attainedAge: r.attainedAgeStartOfYear,
                    actualRatioPct:
                      (r.deathBenefit / r.cashValueBeforeSurrender) * 100,
                    statutoryMinPct: min,
                  },
                ]
              : [];
          }),
  };
}
