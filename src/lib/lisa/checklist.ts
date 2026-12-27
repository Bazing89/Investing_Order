import { corridorPercent } from "../../domain/insurance/corridor";
import { computeEfficiency } from "./efficiency";
import type {
  Analysis,
  CheckStatus,
  ChecklistItemResult,
  ParsedIllustration,
} from "./types";

export const sections = [
  "IRS Testing",
  "Funding",
  "Death Benefit Engineering",
  "Cost Control",
  "Returns & Stress Testing",
];
export const designRationale =
  "This checklist reviews long-term cash-value accumulation designs using GPT and a carrier-confirmed minimum death benefit. CVAT is rejected by this design checklist; it is a legally recognized alternative tax test, not inherently an invalid policy. Funding, fee and switch targets below are design preferences, not IRS requirements.";
export function analyzeIllustration(
  p: ParsedIllustration,
  reviewed = false,
): Analysis {
  const m = p.metadata,
    f = m.fees,
    s = m.stressTests,
    e = computeEfficiency(p),
    items: ChecklistItemResult[] = [];
  function add(
    section: number,
    id: string,
    title: string,
    status: CheckStatus,
    summary: string,
    fields: string[],
    question: string,
  ) {
    const ev = fields.flatMap((k) => p.evidence[k] ?? []);
    const pages = [
      ...new Set([
        ...fields.flatMap((k) => m.sourcePages[k] ?? []),
        ...ev.map((x) => x.pageNumber),
      ]),
    ].sort((a, b) => a - b);
    items.push({
      id,
      section: `SECTION_${section}` as ChecklistItemResult["section"],
      title,
      status,
      isAutoFailTrigger: status === "AUTOMATIC_FAIL",
      summary,
      extractedEvidence: ev.map((x) => x.quote).join(" · ") || null,
      pageCitations: pages,
      agentQuestion: status === "PASS" ? undefined : question,
    });
  }
  const missing: CheckStatus = p.extractionComplete
    ? "AUTOMATIC_FAIL"
    : "NEEDS_VERIFICATION";
  add(
    0,
    "s0_gpt_only",
    "GPT tax test",
    m.taxTest === "GPT"
      ? "PASS"
      : m.taxTest === "CVAT"
        ? "AUTOMATIC_FAIL"
        : "NEEDS_VERIFICATION",
    `Tax test: ${m.taxTest}.`,
    ["taxTest"],
    "Please confirm the tax test in writing and provide a GPT illustration for this accumulation design.",
  );
  add(
    0,
    "s0_gsp_glp",
    "GSP and GLP disclosures",
    m.guidelineSinglePremium !== null && m.guidelineLevelPremium !== null
      ? "PASS"
      : missing,
    `GSP: ${m.guidelineSinglePremium ?? "not established"}; GLP: ${m.guidelineLevelPremium ?? "not established"}.`,
    ["guidelineSinglePremium", "guidelineLevelPremium"],
    "Please disclose the Guideline Single Premium and Guideline Level Premium limits and their source pages.",
  );
  const funding = m.fundingPctOfGuidelineLimit;
  add(
    0,
    "s0_target_funding",
    "95–99% funding target and non-MEC status",
    m.mecStatus === "MEC" || (funding !== null && funding > 100)
      ? "FAIL"
      : funding === null || m.mecStatus === "UNKNOWN"
        ? "NEEDS_VERIFICATION"
        : funding >= 95 && funding <= 99
          ? "PASS"
          : "WARN",
    `Funding: ${funding === null ? "not established" : `${funding}%`}; MEC status: ${m.mecStatus}. Values above 99% fall outside the design buffer.`,
    ["fundingPctOfGuidelineLimit", "mecStatus", "sevenPayLimit"],
    "Please show year-by-year cumulative guideline limits, the 95–99% funding buffer, and the separate seven-pay/non-MEC calculation.",
  );
  const corridorReady =
    m.taxTest === "GPT" &&
    p.ageBasis !== "UNKNOWN" &&
    p.ledger.length > 0 &&
    p.ledger.every((r) => corridorPercent(r.attainedAgeStartOfYear) !== null);
  add(
    0,
    "s0_corridor",
    "GPT cash-value corridor",
    e.corridorComplianceIssues.length
      ? "FAIL"
      : corridorReady
        ? "PASS"
        : "NEEDS_VERIFICATION",
    e.corridorComplianceIssues.length
      ? `${e.corridorComplianceIssues.length} row(s) below the statutory floor after $1 rounding tolerance.`
      : "Uses beginning-of-contract-year age and cash value before surrender charges. Unrecognized ages or age basis require review.",
    ["ageBasis", ...p.ledger.map((r) => `ledger.${r.policyYear}`)],
    "Please verify beginning-of-year attained ages and the §7702(d)(2) corridor using account value before surrender charges.",
  );
  const last =
    p.ledger.filter((r) => r.annualPremium > 0).at(-1)?.policyYear ?? null;
  const actual =
    Math.max(last ?? 0, m.actualLastPremiumYearInLedger ?? 0) || null;
  const extra =
    m.plannedFundingYears !== null &&
    actual !== null &&
    actual > m.plannedFundingYears;
  const window = m.plannedFundingYears;
  const fundingRows =
    window === null ? [] : p.ledger.filter((r) => r.policyYear <= window);
  const fixed =
    window !== null &&
    fundingRows.length === window &&
    fundingRows.every(
      (r, i) =>
        r.policyYear === i + 1 &&
        r.annualPremium > 0 &&
        Math.abs(r.annualPremium - fundingRows[0].annualPremium) < 1,
    ) &&
    p.ledger.some((r) => r.policyYear > window);
  add(
    1,
    "s1_fixed_window",
    "Fixed front-loaded funding window",
    extra
      ? "AUTOMATIC_FAIL"
      : !window || !p.ledger.length
        ? "NEEDS_VERIFICATION"
        : fixed
          ? "PASS"
          : "WARN",
    `Planned funding: ${window ?? "unknown"} years; last observed premium: year ${actual ?? "unknown"}.`,
    ["plannedFundingYears", "actualLastPremiumYearInLedger"],
    "Please provide fixed premiums for the agreed funding window and explicit $0 premiums thereafter.",
  );
  const through90 = p.ledger.some(
    (r) =>
      r.attainedAgeStartOfYear >= 90 &&
      r.cashValueBeforeSurrender > 0 &&
      r.annualPremium === 0,
  );
  const earlyLapse =
    s.policyLapseAgeCurrent !== null && s.policyLapseAgeCurrent < 90;
  add(
    1,
    "s1_zero_prem_survival",
    "Zero-premium survival through age 90+",
    earlyLapse || s.survivesToAge90PlusCurrent === false
      ? "FAIL"
      : through90 && s.survivesToAge90PlusCurrent === true
        ? "PASS"
        : "NEEDS_VERIFICATION",
    "Checks the illustrated horizon after funding ends; no finite illustration proves indefinite survival.",
    [
      "stressTests.survivesToAge90PlusCurrent",
      "stressTests.policyLapseAgeCurrent",
    ],
    "Please show account values through age 90+ at $0 premiums after the funding window.",
  );
  add(
    2,
    "s2_min_db",
    "Carrier-confirmed minimum GPT death benefit",
    m.isMinimumAllowableDbAtIssue === false
      ? "AUTOMATIC_FAIL"
      : m.isMinimumAllowableDbAtIssue === true
        ? "PASS"
        : "NEEDS_VERIFICATION",
    "Minimum GPT death benefit must be established by the carrier; it cannot be inferred from the corridor alone.",
    ["isMinimumAllowableDbAtIssue", "initialFaceAmount"],
    "Please confirm the minimum GPT death benefit for this insured and planned premium in writing.",
  );
  const switched =
    m.deathBenefitOption === "SWITCH_B_TO_A" &&
    m.dbSwitchYearInWriting !== null;
  add(
    2,
    "s2_b_to_a_switch",
    "Written Option B → A switch",
    switched
      ? "PASS"
      : p.extractionComplete
        ? "AUTOMATIC_FAIL"
        : "NEEDS_VERIFICATION",
    switched
      ? `Switch documented in policy year ${m.dbSwitchYearInWriting}.`
      : "A mandatory switch year was not established.",
    ["deathBenefitOption", "dbSwitchYearInWriting"],
    "Please put the mandatory Option B to Option A switch and exact policy year in writing.",
  );
  const decline = e.narDeclinePctByYear10;
  add(
    2,
    "s2_nar_decline",
    "Early, material NAR decline",
    decline === null
      ? "NEEDS_VERIFICATION"
      : decline >= 20 &&
          e.narDeclinePctAfterSwitch !== null &&
          e.narDeclinePctAfterSwitch > 0
        ? "PASS"
        : "WARN",
    `Year-10 NAR reduction: ${decline === null ? "not calculable" : `${decline.toFixed(1)}%`}. This checklist defines material as at least 20%; review the post-switch trajectory.`,
    p.ledger.map((r) => `ledger.${r.policyYear}`),
    "Please explain the NAR trajectory and show a material decline after the B-to-A switch.",
  );
  const coi = [
    f.coiCurrentDisclosed,
    f.coiGuaranteedDisclosed,
    f.subaccountErDisclosed,
  ];
  add(
    3,
    "s3_coi_er_disclosed",
    "Current/guaranteed COI and subaccount ERs",
    coi.includes(false)
      ? "AUTOMATIC_FAIL"
      : coi.every((v) => v === true)
        ? "PASS"
        : "NEEDS_VERIFICATION",
    "Requires both COI schedules and the underlying subaccount expense ratios.",
    [
      "fees.coiCurrentDisclosed",
      "fees.coiGuaranteedDisclosed",
      "fees.subaccountErDisclosed",
    ],
    "Please disclose current and guaranteed COI schedules and each subaccount expense ratio.",
  );
  add(
    3,
    "s3_me_admin_disclosed",
    "M&E and administration fees",
    f.meFeeDisclosed === true && f.adminFeesDisclosed === true
      ? "PASS"
      : f.meFeeDisclosed === null || f.adminFeesDisclosed === null
        ? "NEEDS_VERIFICATION"
        : "WARN",
    "M&E and administrative fees must both be disclosed.",
    ["fees.meFeeDisclosed", "fees.adminFeesDisclosed"],
    "Please itemize M&E and administration fees.",
  );
  const drag = e.estimatedAllInDragPct;
  add(
    3,
    "s3_all_in_drag",
    "All-in annual drag ≤1.25%",
    drag === null
      ? "NEEDS_VERIFICATION"
      : drag <= 1.25
        ? "PASS"
        : drag <= 1.75
          ? "WARN"
          : "FAIL",
    drag === null
      ? "A complete annual fee-drag calculation is not disclosed. Gross return minus IRR is not fee-only drag."
      : `Disclosed all-in annual drag: ${drag}%. Confirm included charges and valuation basis.`,
    ["fees.estimatedAllInAnnualDragPct"],
    "Please provide an annual all-in drag calculation including COI, M&E, administration, premium charges and subaccount ERs.",
  );
  const absent = [7.5, 6, 4, 0].filter(
    (rate) => !s.ratesIllustratedPct.some((x) => Math.abs(rate - x) < 0.001),
  );
  add(
    4,
    "s4_required_rates",
    "7.5%, 6%, 4% and 0% scenarios",
    absent.length ? "FAIL" : "PASS",
    absent.length
      ? `Missing illustrated rates: ${absent.map((x) => `${x}%`).join(", ")}.`
      : "All four required rates are present.",
    ["stressTests.ratesIllustratedPct"],
    "Please provide comparable 7.5%, 6%, 4% and 0% stress-test ledgers.",
  );
  add(
    4,
    "s4_net_of_fee",
    "Net-of-fee returns",
    s.netOfFeeReturnsShown === true
      ? "PASS"
      : s.netOfFeeReturnsShown === false
        ? "WARN"
        : "NEEDS_VERIFICATION",
    "Gross illustrated returns are not take-home cash-value returns.",
    ["stressTests.netOfFeeReturnsShown"],
    "Please show net-of-fee returns and identify each scenario’s gross assumptions.",
  );
  add(
    4,
    "s4_age90_survival",
    "Age 90+ current and 0% stress survival",
    earlyLapse ||
      s.survivesToAge90PlusAt0Pct === false ||
      s.survivesToAge90PlusCurrent === false
      ? "FAIL"
      : through90 &&
          s.survivesToAge90PlusAt0Pct === true &&
          s.survivesToAge90PlusCurrent === true
        ? "PASS"
        : p.extractionComplete && p.ledger.length && !through90
          ? "FAIL"
          : "NEEDS_VERIFICATION",
    "Survival must be evidenced under the current and zero-return scenarios; a short ledger is insufficient.",
    [
      "stressTests.survivesToAge90PlusAt0Pct",
      "stressTests.survivesToAge90PlusCurrent",
      "stressTests.policyLapseAgeGuaranteed",
    ],
    "Please demonstrate positive account value to age 90+ in both current and 0% stress scenarios.",
  );
  const auto = items.filter((i) => i.status === "AUTOMATIC_FAIL");
  e.automaticFailReasons = auto.map((i) => `${i.title}: ${i.summary}`);
  e.overallVerdict = auto.length
    ? "AUTOMATIC_FAIL"
    : !reviewed ||
        !p.extractionComplete ||
        items.some(
          (i) => i.status === "FAIL" || i.status === "NEEDS_VERIFICATION",
        )
      ? "INCOMPLETE_DATA"
      : items.some((i) => i.status === "WARN")
        ? "PASS_WITH_WARNINGS"
        : "PASS";
  const questions = items
    .filter((i) => i.agentQuestion)
    .map(
      (i) =>
        `- ${i.title}: ${i.agentQuestion}${i.pageCitations.length ? ` (illustration pages ${i.pageCitations.join(", ")})` : ""}`,
    );
  return {
    checklist: items,
    efficiency: e,
    revisionEmail: `Subject: Request for revised cash-value accumulation illustration\n\nPlease review the following items against the Rao’s Rendezvous accumulation-design checklist. These are educational design preferences, not a finding that a contract violates tax law.\n\n${questions.join("\n")}\n\nPlease identify the source page for each response and send a revised, carrier-generated illustration. Please keep the insured, premium timing and return assumptions comparable. Thank you.`,
  };
}
