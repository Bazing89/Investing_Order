import { rulesFor, type TaxYear } from "@/domain/tax/rules";
export const federalScope =
  "Federal income tax estimates only; excludes FICA, state/local taxes, 3.8% NIIT, and AMT.";
export const budgetLabel = (year: TaxYear) => `Remaining ${year} investing budget`;
export const remainingBudgetLabel = budgetLabel;
export const grossWagesHint =
  "Include salary and bonuses before pre-tax 401(k), HSA, or health-insurance deductions—not W-2 Box 1 or take-home pay.";
export const budgetHint = (year: TaxYear) => `Enter only your own future contributions for ${year}, after contributions already made or committed outside this budget. Exclude employer matches and employer HSA deposits. $1 pre-tax uses $1 of this budget; zero is allowed.`;
const usd = (n: number) => `$${n.toLocaleString("en-US")}`;
export const rothCatchUpNote = (year: TaxYear) => {
  const r = rulesFor(year);
  return `For ${year}, workers age 50+ whose ${year - 1} FICA wages from the plan sponsor were above ${usd(r.rothCatchUpWages)} must make workplace catch-up contributions as Roth. Confirm with payroll. Ages 60–63 use the higher ${usd(r.superCatchUp)} catch-up limit; other eligible ages use ${usd(r.catchUp)}.`;
};
export const builderSteps = [
  "Household",
  "Income",
  "Workplace",
  "HSA",
  "IRA",
  "Goals",
  "Saving",
  "Review",
];
export const bucketLabels = {
  pretax: "Pre-tax",
  hsa: "HSA",
  roth: "Roth",
  brokerage: "Taxable brokerage",
};
