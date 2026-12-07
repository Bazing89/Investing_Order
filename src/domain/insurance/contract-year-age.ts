export interface ContractYearAgeResult {
  attainedAge: number;
  contractYearStart: string;
}
type CalendarDate = { y: number; m: number; d: number };
const leapYear = (y: number) => y % 4 === 0 && (y % 100 !== 0 || y % 400 === 0);
const daysInMonth = (y: number, m: number) =>
  [31, leapYear(y) ? 29 : 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][m - 1];

/** Calendar-only parsing: never interpret a YYYY-MM-DD string as a UTC instant. */
export function parseYMD(value: string): CalendarDate | null {
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(value);
  if (!match) return null;
  const [y, m, d] = match.slice(1).map(Number);
  if (y < 1 || m < 1 || m > 12 || d < 1 || d > daysInMonth(y, m)) return null;
  return { y, m, d };
}
const compare = (a: CalendarDate, b: CalendarDate) =>
  a.y - b.y || a.m - b.m || a.d - b.d;
const clampDay = (y: number, m: number, d: number) =>
  Math.min(d, daysInMonth(y, m));
const format = ({ y, m, d }: CalendarDate) =>
  `${String(y).padStart(4, "0")}-${String(m).padStart(2, "0")}-${String(d).padStart(2, "0")}`;

export function contractYearAgeError(
  dobYMD: string,
  startYMD: string,
  reviewYMD: string,
): string | null {
  const dob = parseYMD(dobYMD),
    start = parseYMD(startYMD),
    review = parseYMD(reviewYMD);
  if (dobYMD && !dob) return "Enter a valid date of birth (YYYY-MM-DD).";
  if (startYMD && !start)
    return "Enter a valid policy start date (YYYY-MM-DD).";
  if (reviewYMD && !review) return "Enter a valid review date (YYYY-MM-DD).";
  if (dob && start && compare(start, dob) < 0)
    return "Policy start date must be on or after the date of birth.";
  if (start && review && compare(review, start) < 0)
    return "Review date must be on or after the policy start date.";
  return null;
}

/** Age Last Birthday at the latest policy anniversary on/before the review date.
 * Feb 29 anniversaries and birthdays use Feb 28 in non-leap years.
 */
export function calculateContractYearAttainedAge(
  dobYMD: string,
  policyStartYMD: string,
  reviewDateYMD: string,
): ContractYearAgeResult | null {
  const dob = parseYMD(dobYMD),
    start = parseYMD(policyStartYMD),
    review = parseYMD(reviewDateYMD);
  if (
    !dob ||
    !start ||
    !review ||
    contractYearAgeError(dobYMD, policyStartYMD, reviewDateYMD)
  )
    return null;
  let y = review.y;
  if (compare({ y, m: start.m, d: clampDay(y, start.m, start.d) }, review) > 0)
    y--;
  const anniversary = { y, m: start.m, d: clampDay(y, start.m, start.d) };
  const birthday = { y, m: dob.m, d: clampDay(y, dob.m, dob.d) };
  const attainedAge = y - dob.y - (compare(anniversary, birthday) < 0 ? 1 : 0);
  return { attainedAge, contractYearStart: format(anniversary) };
}

/** Convert only at the date-picker boundary, using local calendar components. */
export function localDateYMD(date: Date): string {
  return format({
    y: date.getFullYear(),
    m: date.getMonth() + 1,
    d: date.getDate(),
  });
}
export function datePickerValue(ymd: string): Date | null {
  const value = parseYMD(ymd);
  if (!value) return null;
  const date = new Date(0);
  date.setFullYear(value.y, value.m - 1, value.d);
  date.setHours(12, 0, 0, 0);
  return date;
}
export function displayCalendarDate(ymd: string): string {
  const value = parseYMD(ymd);
  if (!value) return ymd;
  const months = [
    "Jan",
    "Feb",
    "Mar",
    "Apr",
    "May",
    "Jun",
    "Jul",
    "Aug",
    "Sep",
    "Oct",
    "Nov",
    "Dec",
  ];
  return `${months[value.m - 1]} ${value.d}, ${value.y}`;
}
