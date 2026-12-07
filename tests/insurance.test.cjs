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
  corridorPercent,
  reviewCorridor,
  parseIllustrationAmount,
} = require("../src/domain/insurance/corridor.ts");

test("7702 corridor endpoints and annual interpolation match the statutory table", () => {
  for (const [age, percent] of [
    [0, 250],
    [40, 250],
    [41, 243],
    [45, 215],
    [46, 209],
    [50, 185],
    [51, 178],
    [55, 150],
    [56, 146],
    [60, 130],
    [61, 128],
    [65, 120],
    [66, 119],
    [70, 115],
    [71, 113],
    [75, 105],
    [89, 105],
    [90, 105],
    [91, 104],
    [95, 100],
  ]) {
    assert.equal(corridorPercent(age), percent, `age ${age}`);
  }
  for (const age of [-1, 40.5, 96, NaN])
    assert.equal(corridorPercent(age), null);
});
test("GPT comparison distinguishes below, equal and above without an efficiency verdict", () => {
  const result = reviewCorridor(50, 100000, 200000, "gpt");
  assert.equal(result.minimum, 185000);
  assert.equal(result.ratio, 2);
  assert.equal(result.position, "above");
  assert.equal(reviewCorridor(50, 100000, 185000, "gpt").position, "at");
  assert.equal(reviewCorridor(50, 100000, 180000, "gpt").position, "below");
});
test("CVAT, unknown tests and post-table ages do not receive a GPT corridor verdict", () => {
  for (const policyTest of ["cvat", "unknown"]) {
    const result = reviewCorridor(50, 100000, 200000, policyTest);
    assert.equal(result.ratio, 2);
    assert.equal(result.percent, null);
    assert.equal(result.position, null);
  }
  assert.equal(reviewCorridor(96, 100000, 200000, "gpt").minimum, null);
});
test("invalid and zero cash values never produce misleading comparison results", () => {
  for (const age of [-1, 40.5, NaN, 121])
    assert.throws(() => reviewCorridor(age, 100, 200, "gpt"));
  for (const cash of [0, -1, NaN, Infinity])
    assert.throws(() => reviewCorridor(50, cash, 200, "gpt"));
  for (const death of [0, -1, NaN, Infinity])
    assert.throws(() => reviewCorridor(50, 100, death, "gpt"));
  assert.throws(() =>
    reviewCorridor(50, Number.MIN_VALUE, Number.MAX_VALUE, "gpt"),
  );
  assert.throws(
    () => reviewCorridor(50, 0, 100, "gpt"),
    /cash value greater than \$0/,
  );
  assert.throws(
    () => reviewCorridor(50, 100, 0, "gpt"),
    /death benefit greater than \$0/,
  );
});
test("illustration amount parsing accepts money but rejects malformed and partial input", () => {
  assert.equal(parseIllustrationAmount("$100,000.50"), 100000.5);
  assert.equal(parseIllustrationAmount(" 1200 "), 1200);
  for (const input of [
    "",
    " ",
    "12abc",
    "1,2",
    "-100",
    "Infinity",
    "1e6",
    "12.345",
  ])
    assert.ok(Number.isNaN(parseIllustrationAmount(input)), input);
});

test("corridor boundary tolerates penny rounding without hiding a one-cent shortfall", () => {
  const cash = 255215.97;
  assert.equal(reviewCorridor(55, cash, 382823.96, "gpt").position, "at");
  assert.equal(reviewCorridor(55, cash, 382823.95, "gpt").position, "at");
  assert.equal(reviewCorridor(55, cash, 382823.94, "gpt").position, "below");
  assert.equal(reviewCorridor(55, cash, 382823.97, "gpt").position, "above");
});
