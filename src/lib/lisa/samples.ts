import { corridorPercent } from "../../domain/insurance/corridor";
import type { ParsedIllustration, PageChunk } from "./types";
export function lisaSample(cvat = false): {
  illustration: ParsedIllustration;
  pages: PageChunk[];
} {
  const ledger = [];
  let cash = 0,
    cumulative = 0;
  for (let year = 1; year <= 61; year++) {
    const annualPremium = year <= 7 ? 10000 : 0;
    cumulative += annualPremium;
    cash = (cash + annualPremium) * 1.065;
    const age = 29 + year;
    const db = Math.max(
      (cash * (corridorPercent(age) ?? 105)) / 100,
      year < 8 ? 250000 + cash : 250000,
    );
    ledger.push({
      policyYear: year,
      attainedAgeStartOfYear: age,
      annualPremium,
      cumulativePremium: cumulative,
      cashValueBeforeSurrender: Math.round(cash),
      cashSurrenderValue: Math.round(
        Math.max(0, cash - (year <= 10 ? (11 - year) * 1500 : 0)),
      ),
      deathBenefit: Math.round(db),
      netAmountAtRisk: Math.round(db - cash),
      totalPolicyCharges: null,
      pageNumber: 2 + Math.floor((year - 1) / 20),
    });
  }
  const metadata: ParsedIllustration["metadata"] = {
    carrierName: "Fictional Example Carrier",
    productName: "Synthetic accumulation VUL",
    productType: "VUL",
    issueAge: 30,
    riskClass: "Illustrative only",
    initialFaceAmount: 250000,
    isMinimumAllowableDbAtIssue: true,
    taxTest: cvat ? "CVAT" : "GPT",
    guidelineSinglePremium: 72000,
    guidelineLevelPremium: 10000,
    plannedFundingYears: 7,
    actualLastPremiumYearInLedger: 7,
    fundingPctOfGuidelineLimit: 97.22,
    deathBenefitOption: "SWITCH_B_TO_A",
    dbSwitchYearInWriting: 7,
    mecStatus: "NON_MEC",
    sevenPayLimit: 11000,
    fees: {
      coiCurrentDisclosed: true,
      coiGuaranteedDisclosed: true,
      meFeeDisclosed: true,
      adminFeesDisclosed: true,
      subaccountErDisclosed: true,
      estimatedAllInAnnualDragPct: 1,
    },
    stressTests: {
      ratesIllustratedPct: [7.5, 6, 4, 0],
      netOfFeeReturnsShown: true,
      survivesToAge90PlusCurrent: true,
      survivesToAge90PlusAt0Pct: true,
      policyLapseAgeCurrent: null,
      policyLapseAgeGuaranteed: null,
    },
    sourcePages: {},
  };
  const evidence: ParsedIllustration["evidence"] = {};
  const statements: string[] = [
    "SYNTHETIC EDUCATIONAL SAMPLE. Not a carrier policy or a guaranteed outcome.",
  ];
  function fields(obj: Record<string, unknown>, prefix = "") {
    for (const [k, v] of Object.entries(obj)) {
      if (k === "sourcePages") continue;
      const key = prefix + k;
      if (v !== null && typeof v === "object" && !Array.isArray(v))
        fields(v as Record<string, unknown>, key + ".");
      else {
        const quote = `${key}: ${JSON.stringify(v)}`;
        statements.push(quote);
        evidence[key] = [{ pageNumber: 1, quote }];
        metadata.sourcePages[key] = [1];
      }
    }
  }
  fields(metadata as unknown as Record<string, unknown>);
  statements.push(
    "ageBasis: BOY; premiumTiming: BEGINNING_OF_YEAR; grossReturnPct: 7.5; hasDistributions: false (no withdrawals or loans).",
  );
  evidence.ageBasis = [{ pageNumber: 1, quote: statements.at(-1)! }];
  evidence.premiumTiming = evidence.ageBasis;
  evidence.hasDistributions = evidence.ageBasis;
  evidence.grossReturnPct = evidence.ageBasis;
  const pages: PageChunk[] = [
    { pageNumber: 1, text: statements.join("\n"), method: "text" },
  ];
  for (let pageNumber = 2; pageNumber <= 5; pageNumber++) {
    const rows = ledger.filter((r) => r.pageNumber === pageNumber);
    if (rows.length)
      pages.push({
        pageNumber,
        method: "text",
        text:
          "SYNTHETIC current scenario ledger. BOY premiums, EOY cash values.\n" +
          rows
            .map(
              (r) =>
                `Policy year ${r.policyYear}, BOY age ${r.attainedAgeStartOfYear}, premium ${r.annualPremium}, cumulative premiums ${r.cumulativePremium}, account ${r.cashValueBeforeSurrender}, surrender ${r.cashSurrenderValue}, death benefit ${r.deathBenefit}, NAR ${r.netAmountAtRisk}.`,
            )
            .join("\n"),
      });
  }
  return {
    illustration: {
      metadata,
      ledger,
      evidence,
      warnings: [
        "Synthetic arithmetic example. All sample disclosures, fees and 0% survival assertions are fictional; they are not evidence of an actual product.",
      ],
      ageBasis: "BOY",
      premiumTiming: "BEGINNING_OF_YEAR",
      ledgerScenario: "Synthetic current assumptions",
      grossReturnPct: 7.5,
      hasDistributions: false,
      extractionComplete: true,
      documentName: cvat
        ? "Sample CVAT — automatic fail"
        : "Sample GPT VUL — passing design",
    },
    pages,
  };
}
