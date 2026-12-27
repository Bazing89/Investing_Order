export type TaxTestType = "GPT" | "CVAT" | "UNKNOWN";
export type DeathBenefitOption =
  "OPTION_A_LEVEL" | "OPTION_B_INCREASING" | "SWITCH_B_TO_A" | "UNKNOWN";
export type CheckStatus =
  "PASS" | "WARN" | "FAIL" | "AUTOMATIC_FAIL" | "NEEDS_VERIFICATION";
export type OverallVerdict =
  "PASS" | "PASS_WITH_WARNINGS" | "AUTOMATIC_FAIL" | "INCOMPLETE_DATA";
export interface FeeDisclosures {
  coiCurrentDisclosed: boolean | null;
  coiGuaranteedDisclosed: boolean | null;
  meFeeDisclosed: boolean | null;
  adminFeesDisclosed: boolean | null;
  subaccountErDisclosed: boolean | null;
  estimatedAllInAnnualDragPct: number | null;
}
export interface StressTestCoverage {
  ratesIllustratedPct: number[];
  netOfFeeReturnsShown: boolean | null;
  survivesToAge90PlusCurrent: boolean | null;
  survivesToAge90PlusAt0Pct: boolean | null;
  policyLapseAgeCurrent: number | null;
  policyLapseAgeGuaranteed: number | null;
}
export interface PolicyMetadata {
  carrierName: string | null;
  productName: string | null;
  productType: "VUL" | "IUL" | "UL" | "WHOLE_LIFE" | "UNKNOWN";
  issueAge: number | null;
  riskClass: string | null;
  initialFaceAmount: number | null;
  isMinimumAllowableDbAtIssue: boolean | null;
  taxTest: TaxTestType;
  guidelineSinglePremium: number | null;
  guidelineLevelPremium: number | null;
  plannedFundingYears: number | null;
  actualLastPremiumYearInLedger: number | null;
  fundingPctOfGuidelineLimit: number | null;
  deathBenefitOption: DeathBenefitOption;
  dbSwitchYearInWriting: number | null;
  mecStatus: "NON_MEC" | "MEC" | "UNKNOWN";
  sevenPayLimit: number | null;
  fees: FeeDisclosures;
  stressTests: StressTestCoverage;
  sourcePages: Record<string, number[]>;
}
export interface LedgerRow {
  policyYear: number;
  attainedAgeStartOfYear: number;
  annualPremium: number;
  cumulativePremium: number;
  cashValueBeforeSurrender: number;
  cashSurrenderValue: number;
  deathBenefit: number;
  netAmountAtRisk: number;
  totalPolicyCharges?: number | null;
  pageNumber: number;
}
export interface PageChunk {
  pageNumber: number;
  text: string;
  method: "text" | "vision" | "unreadable";
}
export interface Evidence {
  pageNumber: number;
  quote: string;
}
export interface ParsedIllustration {
  metadata: PolicyMetadata;
  ledger: LedgerRow[];
  evidence: Record<string, Evidence[]>;
  warnings: string[];
  ageBasis: "BOY" | "EOY_CONVERTED" | "UNKNOWN";
  premiumTiming: "BEGINNING_OF_YEAR" | "END_OF_YEAR" | "UNKNOWN";
  ledgerScenario: string;
  grossReturnPct: number | null;
  hasDistributions: boolean | null;
  extractionComplete: boolean;
  documentName: string;
}
export interface ChecklistItemResult {
  id: string;
  section: "SECTION_0" | "SECTION_1" | "SECTION_2" | "SECTION_3" | "SECTION_4";
  title: string;
  status: CheckStatus;
  isAutoFailTrigger: boolean;
  summary: string;
  extractedEvidence: string | null;
  pageCitations: number[];
  agentQuestion?: string;
}
export interface EfficiencyMetrics {
  overallVerdict: OverallVerdict;
  automaticFailReasons: string[];
  estimatedAllInDragPct: number | null;
  breakevenYear: number | null;
  year10CashValueIRR: number | null;
  year20CashValueIRR: number | null;
  year30CashValueIRR: number | null;
  narDeclinePctByYear10: number | null;
  narDeclinePctAfterSwitch: number | null;
  illustratedReturnGapPct: number | null;
  corridorComplianceIssues: {
    policyYear: number;
    attainedAge: number;
    actualRatioPct: number;
    statutoryMinPct: number;
  }[];
}
export interface Analysis {
  checklist: ChecklistItemResult[];
  efficiency: EfficiencyMetrics;
  revisionEmail: string;
}
export interface LisaSession {
  token: string;
  expiresAt: number;
  illustration: ParsedIllustration;
  pages: PageChunk[];
}
