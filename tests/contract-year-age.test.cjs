const ts = require("typescript");
require.extensions[".ts"] = (mod, file) =>
  mod._compile(
    ts.transpileModule(require("fs").readFileSync(file, "utf8"), {
      compilerOptions: { module: ts.ModuleKind.CommonJS },
    }).outputText,
    file,
  );
const { test } = require("node:test");
const assert = require("node:assert/strict");
const {
  calculateContractYearAttainedAge: calculate,
  contractYearAgeError,
  parseYMD,
  localDateYMD,
  datePickerValue,
  displayCalendarDate,
} = require("../src/domain/insurance/contract-year-age.ts");

test("before policy anniversary uses age 55 despite a chronological age of 56", () => {
  assert.deepEqual(calculate("1970-06-14", "2001-12-07", "2026-12-04"), {
    attainedAge: 55,
    contractYearStart: "2025-12-07",
  });
});
test("on the policy anniversary contract-year age advances to 56", () => {
  assert.deepEqual(calculate("1970-06-14", "2001-12-07", "2026-12-07"), {
    attainedAge: 56,
    contractYearStart: "2026-12-07",
  });
});
test("leap-day policy anniversary clamps to February 28 in a non-leap year", () => {
  assert.deepEqual(calculate("1980-02-29", "2020-02-29", "2025-02-28"), {
    attainedAge: 45,
    contractYearStart: "2025-02-28",
  });
  assert.deepEqual(calculate("1980-02-29", "2020-02-29", "2024-02-28"), {
    attainedAge: 43,
    contractYearStart: "2023-02-28",
  });
  assert.deepEqual(calculate("1980-02-29", "2020-02-29", "2024-02-29"), {
    attainedAge: 44,
    contractYearStart: "2024-02-29",
  });
});
test("invalid date order blocks a result and gives the requested inline explanation", () => {
  assert.equal(calculate("2000-01-01", "1999-12-31", "2026-12-05"), null);
  assert.equal(
    contractYearAgeError("2000-01-01", "1999-12-31", "2026-12-05"),
    "Policy start date must be on or after the date of birth.",
  );
  assert.equal(calculate("1970-06-14", "2001-12-07", "2001-12-06"), null);
  assert.equal(
    contractYearAgeError("1970-06-14", "2001-12-07", "2001-12-06"),
    "Review date must be on or after the policy start date.",
  );
});
test("strict calendar validation rejects impossible and incomplete dates", () => {
  for (const date of [
    "",
    "2026-2-01",
    "2026-02-29",
    "1900-02-29",
    "2026-04-31",
    "2026-13-01",
    "2026-00-01",
    "2026-01-00",
    "0000-01-01",
    "2026-01-01T00:00:00Z",
  ]) {
    assert.equal(parseYMD(date), null, date);
    assert.equal(calculate(date, "2020-01-01", "2026-01-01"), null, date);
    assert.equal(calculate("1970-01-01", date, "2026-01-01"), null, date);
    assert.equal(calculate("1970-01-01", "2020-01-01", date), null, date);
  }
  assert.deepEqual(parseYMD("2000-02-29"), { y: 2000, m: 2, d: 29 });
  assert.equal(displayCalendarDate("2025-12-07"), "Dec 7, 2025");
  assert.deepEqual(calculate("2020-01-01", "2020-01-01", "2020-01-01"), {
    attainedAge: 0,
    contractYearStart: "2020-01-01",
  });
});
test("calendar calculations and date-picker round trips do not shift across timezones", () => {
  const previous = process.env.TZ;
  try {
    for (const zone of [
      "UTC",
      "America/New_York",
      "Pacific/Kiritimati",
      "America/Los_Angeles",
    ]) {
      process.env.TZ = zone;
      assert.deepEqual(calculate("1970-06-14", "2001-12-07", "2026-12-04"), {
        attainedAge: 55,
        contractYearStart: "2025-12-07",
      });
      for (const day of [
        "2026-12-04",
        "2020-02-29",
        "0001-01-01",
        "0099-12-31",
      ])
        assert.equal(
          localDateYMD(datePickerValue(day)),
          day,
          `${zone}: ${day}`,
        );
    }
    process.env.TZ = "America/New_York";
    assert.equal(localDateYMD(new Date("2026-12-05T00:30:00Z")), "2026-12-04");
    process.env.TZ = "Pacific/Kiritimati";
    assert.equal(localDateYMD(new Date("2026-12-05T00:30:00Z")), "2026-12-05");
  } finally {
    if (previous === undefined) delete process.env.TZ;
    else process.env.TZ = previous;
  }
});
