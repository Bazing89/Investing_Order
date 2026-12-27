import rules2026 from "./2026.json";
import rules2027 from "./2027.json";
export type TaxYear = 2026 | 2027;
export type Rules = typeof rules2027;
export const DEFAULT_TAX_YEAR: TaxYear = 2027;
export const taxYears: TaxYear[] = [2027, 2026];
const byYear: Record<TaxYear, Rules> = { 2026: rules2026, 2027: rules2027 };
export const rulesFor = (year: TaxYear): Rules => byYear[year];
export const isTaxYear = (v: unknown): v is TaxYear => v === 2026 || v === 2027;
