import { z } from "zod";
import type { ParsedIllustration, PageChunk, PolicyMetadata } from "./types";
const money = z.number().finite().min(0).max(1e12).nullable();
const yes = z.boolean().nullable();
export const metadataSchema = z.object({
  carrierName: z.string().max(300).nullable(),
  productName: z.string().max(300).nullable(),
  productType: z.enum(["VUL", "IUL", "UL", "WHOLE_LIFE", "UNKNOWN"]),
  issueAge: z.number().int().min(0).max(120).nullable(),
  riskClass: z.string().max(300).nullable(),
  initialFaceAmount: money,
  isMinimumAllowableDbAtIssue: yes,
  taxTest: z.enum(["GPT", "CVAT", "UNKNOWN"]),
  guidelineSinglePremium: money,
  guidelineLevelPremium: money,
  plannedFundingYears: z.number().int().min(1).max(120).nullable(),
  actualLastPremiumYearInLedger: z.number().int().min(1).max(120).nullable(),
  fundingPctOfGuidelineLimit: z.number().finite().min(0).max(1000).nullable(),
  deathBenefitOption: z.enum([
    "OPTION_A_LEVEL",
    "OPTION_B_INCREASING",
    "SWITCH_B_TO_A",
    "UNKNOWN",
  ]),
  dbSwitchYearInWriting: z.number().int().min(1).max(120).nullable(),
  mecStatus: z.enum(["NON_MEC", "MEC", "UNKNOWN"]),
  sevenPayLimit: money,
  fees: z.object({
    coiCurrentDisclosed: yes,
    coiGuaranteedDisclosed: yes,
    meFeeDisclosed: yes,
    adminFeesDisclosed: yes,
    subaccountErDisclosed: yes,
    estimatedAllInAnnualDragPct: z.number().finite().min(0).max(100).nullable(),
  }),
  stressTests: z.object({
    ratesIllustratedPct: z
      .array(z.number().finite().min(-100).max(100))
      .max(30),
    netOfFeeReturnsShown: yes,
    survivesToAge90PlusCurrent: yes,
    survivesToAge90PlusAt0Pct: yes,
    policyLapseAgeCurrent: z.number().int().min(0).max(130).nullable(),
    policyLapseAgeGuaranteed: z.number().int().min(0).max(130).nullable(),
  }),
});
const amount = z.number().finite().min(0).max(1e12);
export const extractionSchema = z.object({
  metadata: metadataSchema,
  hasDistributions: yes,
  ageBasis: z.enum(["BOY", "EOY_CONVERTED", "UNKNOWN"]),
  premiumTiming: z.enum(["BEGINNING_OF_YEAR", "END_OF_YEAR", "UNKNOWN"]),
  grossReturnPct: z.number().finite().min(-100).max(100).nullable(),
  ledgerScenario: z.string().max(500),
  extractionComplete: z.boolean(),
  warnings: z.array(z.string().max(1000)).max(100),
  evidence: z.object(
    Object.fromEntries(
      [
        ...Object.keys(metadataSchema.shape).filter(
          (k) => k !== "fees" && k !== "stressTests",
        ),
        ...Object.keys(metadataSchema.shape.fees.shape).map((k) => "fees." + k),
        ...Object.keys(metadataSchema.shape.stressTests.shape).map(
          (k) => "stressTests." + k,
        ),
        "ageBasis",
        "premiumTiming",
        "hasDistributions",
        "grossReturnPct",
      ].map((k) => [
        k,
        z
          .array(
            z.object({
              pageNumber: z.number().int().min(1),
              quote: z.string().min(1).max(4000),
            }),
          )
          .max(3),
      ]),
    ),
  ),
  ledger: z
    .array(
      z.object({
        policyYear: z.number().int().min(1).max(120),
        attainedAgeStartOfYear: z.number().int().min(0).max(130),
        annualPremium: amount,
        cumulativePremium: amount,
        cashValueBeforeSurrender: amount,
        cashSurrenderValue: amount,
        deathBenefit: amount,
        totalPolicyCharges: amount.nullable(),
        pageNumber: z.number().int().min(1),
        sourceQuote: z.string().min(1).max(5000),
      }),
    )
    .max(120),
});
export const extractionJsonSchema = z.toJSONSchema(extractionSchema);
const normalize = (s: string) => s.toLowerCase().replace(/\s+/g, " ").trim();
function hasNumber(text: string, n: number) {
  return (text.match(/-?\d[\d,]*(?:\.\d+)?/g) ?? []).some(
    (v) => Math.abs(Number(v.replaceAll(",", "")) - n) < 0.005,
  );
}
export function validateExtraction(
  raw: unknown,
  pages: PageChunk[],
  documentName: string,
): ParsedIllustration {
  const d = extractionSchema.parse(raw),
    warnings = [...d.warnings];
  let complete =
    d.extractionComplete && pages.every((p) => p.method === "text");
  const evidence = Object.fromEntries(
    Object.entries(d.evidence).map(([k, entries]) => [
      k,
      entries.filter((e) => {
        const page = pages.find((p) => p.pageNumber === e.pageNumber);
        return !!page && normalize(page.text).includes(normalize(e.quote));
      }),
    ]),
  );
  const sourcePages: Record<string, number[]> = {};
  for (const [field, entries] of Object.entries(evidence))
    sourcePages[field] = [...new Set(entries.map((e) => e.pageNumber))];
  // Every claimed metadata value must have a literal, in-document evidence quote.
  function validateFields(obj: Record<string, unknown>, prefix = "") {
    for (const [key, value] of Object.entries(obj)) {
      const field = prefix + key;
      if (
        value !== null &&
        typeof value === "object" &&
        !Array.isArray(value)
      ) {
        validateFields(value as Record<string, unknown>, field + ".");
        continue;
      }
      if (value === null || value === "UNKNOWN" || value === false) continue;
      const quotes = (evidence[field] ?? []).map((e) => e.quote).join(" ");
      const supported =
        quotes.length > 0 &&
        (typeof value === "number"
          ? hasNumber(quotes, value)
          : Array.isArray(value)
            ? value.every((v) => typeof v === "number" && hasNumber(quotes, v))
            : true);
      if (!supported) {
        obj[key] = Array.isArray(value)
          ? []
          : typeof value === "string" &&
              [
                "taxTest",
                "productType",
                "deathBenefitOption",
                "mecStatus",
              ].includes(key)
            ? "UNKNOWN"
            : null;
        warnings.push(
          `No verifiable page evidence for ${field}; check the PDF.`,
        );
        complete = false;
      }
    }
  }
  validateFields(d.metadata);
  let ageBasis = d.ageBasis,
    premiumTiming = d.premiumTiming;
  if (!evidence.ageBasis?.length) {
    ageBasis = "UNKNOWN";
    complete = false;
    warnings.push(
      "Beginning/end-of-year age basis was not established. Corridor checking is incomplete.",
    );
  }
  if (!evidence.premiumTiming?.length) {
    premiumTiming = "UNKNOWN";
    warnings.push("Premium timing was not established. IRR is unavailable.");
  }
  if (!evidence.hasDistributions?.length) d.hasDistributions = null;
  if (d.hasDistributions !== false) {
    complete = false;
    warnings.push(
      "Withdrawals, loans or their absence were not established. Premium-only IRR is unavailable.",
    );
  }
  if (
    d.grossReturnPct !== null &&
    !(evidence.grossReturnPct ?? []).some((e) =>
      hasNumber(e.quote, d.grossReturnPct!),
    )
  )
    d.grossReturnPct = null;
  const seen = new Set<number>();
  const ledger = d.ledger
    .filter((r) => {
      const page = pages.find((p) => p.pageNumber === r.pageNumber);
      const valid =
        !!page &&
        normalize(page.text).includes(normalize(r.sourceQuote)) &&
        [
          r.policyYear,
          r.annualPremium,
          r.cumulativePremium,
          r.cashValueBeforeSurrender,
          r.cashSurrenderValue,
          r.deathBenefit,
          ...(r.totalPolicyCharges === null ? [] : [r.totalPolicyCharges]),
          r.attainedAgeStartOfYear + (ageBasis === "EOY_CONVERTED" ? 1 : 0),
        ].every((n) => hasNumber(r.sourceQuote, n)) &&
        !seen.has(r.policyYear);
      if (!valid) {
        warnings.push(
          `Policy year ${r.policyYear} could not be grounded in a unique source row; excluded.`,
        );
        complete = false;
      } else seen.add(r.policyYear);
      return valid;
    })
    .sort((a, b) => a.policyYear - b.policyYear)
    .map(({ sourceQuote, ...r }) => {
      evidence[`ledger.${r.policyYear}`] = [
        { pageNumber: r.pageNumber, quote: sourceQuote },
      ];
      return {
        ...r,
        netAmountAtRisk: r.deathBenefit - r.cashValueBeforeSurrender,
      };
    });
  let cumulative = 0;
  ledger.forEach((r, i) => {
    cumulative += r.annualPremium;
    if (
      r.policyYear !== i + 1 ||
      Math.abs(cumulative - r.cumulativePremium) >
        Math.max(1, r.policyYear * 0.5)
    ) {
      complete = false;
      warnings.push(
        `Year ${r.policyYear}: missing rows, premium totals or scenario alignment need review.`,
      );
    }
  });
  if (!ledger.length) {
    complete = false;
    warnings.push(
      "No complete current-assumption ledger was established. No efficiency verdict is available.",
    );
  }
  return {
    metadata: { ...d.metadata, sourcePages } as PolicyMetadata,
    ledger,
    evidence,
    warnings: [...new Set(warnings)],
    ageBasis,
    premiumTiming,
    hasDistributions: d.hasDistributions,
    extractionComplete: complete,
    documentName,
    ledgerScenario: d.ledgerScenario,
    grossReturnPct: d.grossReturnPct,
  };
}
