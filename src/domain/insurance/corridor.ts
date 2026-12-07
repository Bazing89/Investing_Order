export type PolicyTest = "gpt" | "cvat" | "unknown";
export const insuranceSources = [
  {
    title: "IRC §7702 — GPT, CVAT, and the cash value corridor",
    url: "https://uscode.house.gov/view.xhtml?req=granuleid:USC-prelim-title26-section7702&num=0&edition=prelim",
  },
  {
    title: "IRC §7702A — Separate MEC and 7-pay rules",
    url: "https://uscode.house.gov/view.xhtml?req=granuleid:USC-prelim-title26-section7702A&num=0&edition=prelim",
  },
];

// §7702(d)(2): interpolate by full attained year at the start of the contract year.
// Ages beyond the published table require carrier review rather than extrapolation.
export function corridorPercent(age: number): number | null {
  if (!Number.isInteger(age) || age < 0 || age > 95) return null;
  const points = [
    [0, 250],
    [40, 250],
    [45, 215],
    [50, 185],
    [55, 150],
    [60, 130],
    [65, 120],
    [70, 115],
    [75, 105],
    [90, 105],
    [95, 100],
  ];
  for (let i = 1; i < points.length; i++) {
    const [endAge, endPercent] = points[i];
    const [startAge, startPercent] = points[i - 1];
    if (age <= endAge)
      return (
        startPercent +
        ((endPercent - startPercent) * (age - startAge)) / (endAge - startAge)
      );
  }
  return null;
}

export function reviewCorridor(
  age: number,
  cashValue: number,
  deathBenefit: number,
  test: PolicyTest,
) {
  if (!Number.isInteger(age) || age < 0 || age > 120)
    throw new Error("Enter a whole insured age from 0 to 120.");
  if (!Number.isFinite(cashValue) || cashValue <= 0)
    throw new Error(
      "Enter a cash value greater than $0 to calculate the death-benefit ratio.",
    );
  if (!Number.isFinite(deathBenefit) || deathBenefit <= 0)
    throw new Error(
      "Enter a death benefit greater than $0 to calculate the death-benefit ratio.",
    );
  const ratio = deathBenefit / cashValue;
  if (!Number.isFinite(ratio * 100))
    throw new Error(
      "These values are too large to compare. Check the illustration amounts.",
    );
  const percent = test === "gpt" ? corridorPercent(age) : null;
  const minimum = percent === null ? null : (cashValue * percent) / 100;
  if (minimum !== null && !Number.isFinite(minimum))
    throw new Error("These values are too large to compare.");
  // Half a cent accommodates rounding a carrier value to cents. The scaled
  // epsilon covers binary floating-point error without hiding meaningful shortfalls.
  const roundingTolerance =
    minimum === null
      ? 0
      : 0.005 + Number.EPSILON * Math.max(deathBenefit, minimum);
  const position =
    minimum === null
      ? null
      : Math.abs(deathBenefit - minimum) <= roundingTolerance
        ? "at"
        : deathBenefit > minimum
          ? "above"
          : "below";
  return { ratio, percent, minimum, position };
}

// Reject partial numbers (e.g. 12abc), exponents, and malformed thousands groups.
export function parseIllustrationAmount(value: string): number {
  const cleaned = value.trim().replace(/^\$\s*/, "");
  if (!/^(?:\d+|\d{1,3}(?:,\d{3})+)(?:\.\d{1,2})?$/.test(cleaned)) return NaN;
  return Number(cleaned.replaceAll(",", ""));
}
