const ts = require("typescript");
require.extensions[".ts"] = (mod, file) => mod._compile(require("fs").readFileSync(file, "utf8"), file);
require.extensions[".ts"] = (mod, file) => mod._compile(ts.transpileModule(require("fs").readFileSync(file, "utf8"), { compilerOptions: { module: ts.ModuleKind.CommonJS, esModuleInterop: true, resolveJsonModule: true } }).outputText, file);
const { test } = require("node:test");
const assert = require("node:assert/strict");
const { calculate, pretaxLineSide, PRETAX_LINE_RANGE, TIER_RULE } = require("../src/domain/allocation/engine.ts");
const { freshScenario, person } = require("../src/domain/scenarios/presets.ts");
const { rulesFor } = require("../src/domain/tax/rules/index.ts");
function scenario(year, rate, preference, opts = {}) {
  const rules = rulesFor(year), idx = rules.rates.indexOf(rate);
  const taxable = idx < rules.single.thresholds.length ? rules.single.thresholds[idx] - 100 : rules.single.thresholds.at(-1) + 20000;
  const s = freshScenario();
  Object.assign(s, { year, filing: "single", name: `${year} ${rate} ${preference}`, otherIncome: 0, deduction: null, budget: 100000, hsa: "none", hsaEligible: false, preference, ready: true });
  s.people = [{ ...person("you", "You"), age: opts.age ?? 35, wages: taxable + rules.single.deduction, priorWages: opts.priorWages ?? 0, workplace: true, rothAvailable: opts.rothAvailable ?? true, catchUp: true, matchPercent: 0, matchRate: 0, pretaxExisting: 0, rothExisting: 0, iraExisting: 0, iraBalances: "none" }];
  return s;
}
function rows(s) { return calculate(s).allocations.filter((a) => /^(match|work|catch)-/.test(a.id)); }
for (const rate of [0.1, 0.12, 0.22, 0.24, 0.32, 0.35, 0.37]) {
  for (const preference of ["lower", "uncertain", "same"]) {
    test(`2027 ${rate * 100}% workplace treatment · ${preference}`, () => {
      const workplace = rows(scenario(2027, rate, preference));
      assert.ok(workplace.length);
      if (rate <= 0.12) assert.ok(workplace.every((r) => r.kind === "roth"));
      else if (rate >= 0.32) assert.ok(workplace.every((r) => r.kind === "pretax"));
      else {
        const pretax = workplace.filter((r) => r.kind === "pretax").reduce((sum, r) => sum + r.amount, 0);
        const expectedShare = preference === "lower" ? 0.75 : preference === "same" ? 0.25 : 0.5;
        assert.equal(pretax, 25500 * expectedShare);
      }
    });
  }
}
test("2027 taxable income $5,000 above 12% ceiling receives exactly $5,000 pre-tax", () => {
  const s = scenario(2027, 0.22, "uncertain");
  s.people[0].wages = rulesFor(2027).single.thresholds[1] + 5000 + rulesFor(2027).single.deduction;
  const r = calculate(s);
  assert.equal(r.allocations.filter((x) => /^(match|work|catch)-/.test(x.id) && x.kind === "pretax").reduce((sum, x) => sum + x.amount, 0), 5000);
});
test("2027 workplace without Roth stays pre-tax", () => {
  const r = calculate(scenario(2027, 0.24, "same", { rothAvailable: false }));
  assert.ok(r.allocations.filter((x) => /^(match|work|catch)-/.test(x.id)).every((x) => x.kind === "pretax"));
});
test("required Roth catch-up is excluded without Roth in 2026 and pre-tax in 2027", () => {
  for (const year of [2026, 2027]) {
    const r = calculate(scenario(year, 0.32, "same", { age: 56, priorWages: 152000, rothAvailable: false }));
    const catchups = r.allocations.filter((x) => x.id.startsWith("catch-"));
    if (year === 2026) {
      assert.equal(catchups.length, 0);
      assert.ok(r.warnings.some((w) => w.includes("catch-up funding requires Roth availability")));
    } else {
      assert.ok(catchups.some((x) => x.kind === "pretax"));
    }
  }
});
function raoScenario(year, hsaEligible, wageOverride = 200000, budget = 100000, education = true, preference = "same") {
  const s = freshScenario();
  Object.assign(s, { year, filing: "joint", otherIncome: 20000, deduction: null, budget, hsa: "family", hsaEligible, hsaExisting: 0, hsaEmployer: 0, hsaOwner: "you", preference, education, brokerageTarget: education ? 20000 : null, educationTarget: 50000, ready: true });
  s.people = [
    { ...person("you", "You"), age: 56, wages: wageOverride, priorWages: wageOverride, workplace: true, rothAvailable: true, catchUp: true, matchPercent: 4, matchRate: 50, pretaxExisting: 0, rothExisting: 0, iraExisting: 0, iraBalances: "yes" },
    { ...person("spouse", "Spouse"), age: 51, wages: 150000, priorWages: 150000, workplace: true, rothAvailable: true, catchUp: true, matchPercent: 0, matchRate: 0, pretaxExisting: 0, rothExisting: 0, iraExisting: 0, iraBalances: "yes" },
  ];
  return s;
}
for (const [year, expected] of [[2026, { capacity: 65000, match: 6000, matchPretax: 2000, youRoth: 12375, youPretax: 4125, youCatch: 8000, spouseRoth: 18375, spousePretax: 6125, spouseCatch: 8000, brokerage: 17800, savings: 2940 }], [2027, { capacity: 68000, match: 6000, matchPretax: 2000, youRoth: 13125, youPretax: 4375, youCatch: 8500, spouseRoth: 19125, spousePretax: 6375, spouseCatch: 8500, brokerage: 14800, savings: 3060 }]]) {
  test(`Rao ${year} unconfirmed HSA golden results`, () => {
    const s = raoScenario(year, false), r = calculate(s), amount = (id) => r.allocations.find((a) => a.id === id)?.amount ?? 0;
    assert.equal(s.people.reduce((sum, p) => sum + require("../src/domain/allocation/engine.ts").workplaceLimit(p, year), 0), expected.capacity);
    assert.equal(amount("match-roth-you"), expected.match);
    assert.equal(amount("match-pretax-you"), expected.matchPretax);
    assert.equal(amount("work-roth-you"), expected.youRoth);
    assert.equal(amount("work-pretax-you"), expected.youPretax);
    assert.equal(amount("catch-work-roth-you"), expected.youCatch);
    assert.equal(amount("work-roth-spouse"), expected.spouseRoth);
    assert.equal(amount("work-pretax-spouse"), expected.spousePretax);
    assert.equal(amount("catch-work-roth-spouse"), expected.spouseCatch);
    assert.equal(amount("hsa"), 0);
    assert.equal(amount("brokerage"), expected.brokerage);
    assert.equal(r.savings, expected.savings);
  });
}
test("2027 32% high-income example yields pre-tax base plus Roth catch-up", () => {
  const r = calculate(raoScenario(2027, true, 300000, 120000, false));
  const amount = (id) => r.allocations.find((a) => a.id === id)?.amount ?? 0;
  assert.equal(amount("work-pretax-you") + amount("match-pretax-you"), 25500);
  assert.equal(amount("catch-work-roth-you"), 8500);
  assert.equal(amount("work-pretax-spouse") + amount("catch-work-pretax-spouse"), 34000);
  assert.equal(r.savings, 18292);
});
function smallBudgetScenario(year, wages, budget, preference, matchPercent = 0, matchRate = 0) {
  const s = scenario(year, 0.24, preference);
  s.people[0].age = 40;
  s.people[0].wages = wages;
  s.people[0].priorWages = wages;
  s.people[0].matchPercent = matchPercent;
  s.people[0].matchRate = matchRate;
  s.people[0].catchUp = false;
  s.people[0].iraBalances = "yes";
  s.budget = budget;
  return s;
}
function amounts(s) {
  const r = calculate(s);
  return {
    roth: r.allocations.filter((a) => a.kind === "roth").reduce((sum, a) => sum + a.amount, 0),
    pretax: r.allocations.filter((a) => a.kind === "pretax").reduce((sum, a) => sum + a.amount, 0),
    savings: r.savings,
  };
}
for (const year of [2026, 2027]) {
  for (const [preference, expected] of [["same", { roth: 7500, pretax: 2500, savings: 600 }], ["uncertain", { roth: 5000, pretax: 5000, savings: 1200 }], ["lower", { roth: 2500, pretax: 7500, savings: 1800 }]]) {
    test(`${year} $200,000 wages, $10,000 budget, ${preference} split`, () => assert.deepEqual(amounts(smallBudgetScenario(year, 200000, 10000, preference)), expected));
  }
  for (const [preference, expected] of [["same", { roth: 3750, pretax: 1250, savings: 300 }], ["lower", { roth: 1250, pretax: 3750, savings: 900 }]]) {
    test(`${year} $200,000 wages, $5,000 budget with match, ${preference} split`, () => assert.deepEqual(amounts(smallBudgetScenario(year, 200000, 5000, preference, 4, 50)), expected));
  }
  for (const [preference, expected] of [["same", { roth: 9375, pretax: 625, savings: 137.5 }], ["lower", { roth: 8125, pretax: 1875, savings: 412.5 }]]) {
    test(`${year} $100,000 wages with $7,500 Roth IRA first, ${preference} split`, () => assert.deepEqual(amounts(smallBudgetScenario(year, 100000, 10000, preference)), expected));
  }
}
function exactScenario({ year, filing = "single", wages, ages = [40], priorWages = wages, budget = 60000, preference = "same", rothAvailable = true, matchPercent = 0, matchRate = 0, hsa = "none", hsaEligible = false, otherIncome = 0, iraBalances = "yes" }) {
  const s = freshScenario();
  Object.assign(s, { year, filing, otherIncome, deduction: null, budget, hsa, hsaEligible, hsaExisting: 0, hsaEmployer: 0, hsaOwner: "you", preference, education: false, brokerageTarget: null, educationTarget: 0, ready: true });
  const wageList = Array.isArray(wages) ? wages : [wages];
  const ageList = Array.isArray(ages) ? ages : [ages];
  const priorList = Array.isArray(priorWages) ? priorWages : [priorWages];
  s.people = wageList.map((wage, i) => ({ ...person(i ? "spouse" : "you", i ? "Spouse" : "You"), age: ageList[i] ?? 40, wages: wage, priorWages: priorList[i] ?? wage, workplace: true, rothAvailable, catchUp: true, matchPercent: i === 0 ? matchPercent : 0, matchRate: i === 0 ? matchRate : 0, pretaxExisting: 0, rothExisting: 0, iraExisting: 0, iraBalances }));
  return s;
}
function outcome(s) {
  const r = calculate(s);
  const total = (kind) => r.allocations.filter((a) => a.kind === kind).reduce((sum, a) => sum + a.amount, 0);
  return { taxable: r.baselineIncome, roth: total("roth"), pretax: total("pretax"), hsa: total("hsa"), review: total("review"), savings: r.savings, warnings: r.warnings };
}
function nearPretaxLineScenario(year, filing, offset, { rothAvailable = true, workplace = true } = {}) {
  const deduction = rulesFor(year)[filing].deduction;
  const line = rulesFor(year)[filing].thresholds[TIER_RULE.lastIndexOf("mix")];
  const wages = filing === "joint" ? [line + offset + deduction, 0] : line + offset + deduction;
  const s = exactScenario({ year, filing, wages, budget: 60000, preference: "same" });
  s.people.forEach((p) => { p.rothAvailable = rothAvailable; p.workplace = workplace; });
  return s;
}
for (const year of [2026, 2027]) for (const filing of ["single", "joint"]) {
  for (const [offset, expected] of [[-5001, null], [-5000, "below"], [0, "below"], [1, "above"], [5000, "above"], [5001, null]]) {
    test(`32% bracket note · ${year} ${filing} · ${offset} from 24% ceiling`, () => {
      assert.equal(PRETAX_LINE_RANGE, 5000);
      const s = nearPretaxLineScenario(year, filing, offset);
      assert.equal(pretaxLineSide(s, calculate(s)), expected);
    });
  }
  test(`32% bracket note is hidden without Roth · ${year} ${filing}`, () => {
    const s = nearPretaxLineScenario(year, filing, 0, { rothAvailable: false });
    assert.equal(pretaxLineSide(s, calculate(s)), null);
  });
  test(`32% bracket note is hidden without a workplace plan · ${year} ${filing}`, () => {
    const s = nearPretaxLineScenario(year, filing, 0, { workplace: false });
    assert.equal(pretaxLineSide(s, calculate(s)), null);
  });
}
const explicitCases = [
  ["2026 12% cutoff", { year: 2026, wages: 66500, preference: "uncertain" }, { taxable: 50400, roth: 32000, pretax: 0, review: 0, savings: 0 }],
  ["2026 12% cutoff plus one", { year: 2026, wages: 66501, preference: "uncertain" }, { taxable: 50401, roth: 31999, pretax: 1, review: 0, savings: 0.22 }],
  ["2026 24% cutoff", { year: 2026, wages: 217875 }, { taxable: 201775, roth: 18375, pretax: 6125, review: 7500, savings: 1470 }],
  ["2026 24% cutoff plus one", { year: 2026, wages: 217876 }, { taxable: 201776, roth: 0, pretax: 24500, review: 7500, savings: 5880.08 }],
  ["2027 12% cutoff", { year: 2027, wages: 68625, preference: "uncertain" }, { taxable: 52025, roth: 33000, pretax: 0, review: 0, savings: 0 }],
  ["2027 12% cutoff plus one", { year: 2027, wages: 68626, preference: "uncertain" }, { taxable: 52026, roth: 32999, pretax: 1, review: 0, savings: 0.22 }],
  ["2027 24% cutoff", { year: 2027, wages: 224925 }, { taxable: 208325, roth: 19125, pretax: 6375, review: 7500, savings: 1530 }],
  ["2027 24% cutoff plus one", { year: 2027, wages: 224926 }, { taxable: 208326, roth: 0, pretax: 25500, review: 7500, savings: 6120.08 }],
  ["2026 joint 24% cutoff", { year: 2026, filing: "joint", wages: [285750, 150000], budget: 100000 }, { taxable: 403550, roth: 36750, pretax: 12250, review: 15000, savings: 2940 }],
  ["2026 joint 24% cutoff plus one", { year: 2026, filing: "joint", wages: [285751, 150000], budget: 100000 }, { taxable: 403551, roth: 0, pretax: 49000, review: 15000, savings: 11760.08 }],
  ["2027 joint 24% cutoff", { year: 2027, filing: "joint", wages: [299850, 150000], budget: 100000 }, { taxable: 416650, roth: 38250, pretax: 12750, review: 15000, savings: 3060 }],
  ["2027 joint 24% cutoff plus one", { year: 2027, filing: "joint", wages: [299851, 150000], budget: 100000 }, { taxable: 416651, roth: 0, pretax: 51000, review: 15000, savings: 12240.08 }],
];
for (const [label, input, expected] of explicitCases) test(`expected values · ${label}`, () => { const { warnings, ...actual } = outcome(exactScenario(input)); assert.deepEqual(actual, { ...expected, hsa: 0 }); });
for (const [year, ages, expectedRoth, expectedPretax, expectedSavings] of [[2026, [59], 8000, 24500, 8575], [2026, [60], 11250, 24500, 8575], [2026, [63], 11250, 24500, 8575], [2027, [59], 8500, 25500, 8725.5], [2027, [60], 11750, 25500, 8725.5], [2027, [63], 11750, 25500, 8725.5]]) test(`expected values · ${year} super catch-up age ${ages[0]}`, () => {
  const wage = 300000, r = outcome(exactScenario({ year, wages: wage, ages, priorWages: wage }));
  assert.deepEqual({ roth: r.roth, pretax: r.pretax, review: r.review, savings: r.savings }, { roth: expectedRoth, pretax: expectedPretax, review: 8600, savings: expectedSavings });
});
for (const [year, prior, expectedRoth, expectedPretax, expectedReview, expectedSavings] of [[2026, 150000, 0, 32500, 8600, 11230.25], [2026, 150001, 8000, 24500, 8600, 8575], [2027, 155000, 0, 34000, 8600, 11445.5], [2027, 155001, 8500, 25500, 8600, 8725.5]]) test(`expected values · ${year} age 56 prior wages ${prior}`, () => {
  const r = outcome(exactScenario({ year, wages: 300000, ages: [56], priorWages: [prior] }));
  assert.deepEqual({ roth: r.roth, pretax: r.pretax, review: r.review, savings: r.savings }, { roth: expectedRoth, pretax: expectedPretax, review: expectedReview, savings: expectedSavings });
});
for (const [year, prior, expectedRoth, expectedPretax, expectedReview, expectedSavings] of [[2026, 150000, 290, 32500, 8310, 7800], [2026, 150001, 0, 24500, 8600, 5880], [2027, 155000, 4020, 34000, 4580, 8160], [2027, 155001, 0, 25500, 8600, 6120]]) test(`expected values · ${year} age 56 no Roth prior wages ${prior}`, () => {
  const r = outcome(exactScenario({ year, wages: 200000, ages: [56], priorWages: [prior], rothAvailable: false }));
  assert.deepEqual({ roth: r.roth, pretax: r.pretax, review: r.review, savings: Math.round(r.savings) }, { roth: expectedRoth, pretax: expectedPretax, review: expectedReview, savings: expectedSavings });
  if (prior > rulesFor(year).rothCatchUpWages) assert.ok(r.warnings.some((w) => w.includes("catch-up funding requires Roth availability")));
});
for (const [year, age, expectedHsa, expectedRoth, expectedPretax, expectedSavings] of [[2026, 54, 4400, 34975, 6125, 2315.5], [2026, 55, 5400, 34975, 6125, 2535.5], [2027, 54, 4500, 36225, 6375, 2392.5], [2027, 55, 5500, 36225, 6375, 2612.5]]) test(`expected values · ${year} self-only HSA age ${age}`, () => {
  const r = outcome(exactScenario({ year, wages: 120000, ages: [age], hsa: "self", hsaEligible: true }));
  assert.deepEqual({ roth: r.roth, pretax: r.pretax, hsa: r.hsa, review: r.review, savings: r.savings }, { roth: expectedRoth, pretax: expectedPretax, hsa: expectedHsa, review: 0, savings: expectedSavings });
});
for (const [year, expectedEmployee, expectedEmployer] of [[2026, 14400, 7200], [2027, 15000, 7500]]) test(`expected values · ${year} match pay compensation cap`, () => {
  const s = exactScenario({ year, wages: 450000, budget: 60000, matchPercent: 4, matchRate: 50 });
  const r = calculate(s), matchRows = r.allocations.filter((a) => a.id.startsWith("match-"));
  assert.equal(matchRows.reduce((sum, a) => sum + a.amount, 0), expectedEmployee);
  assert.equal(matchRows.reduce((sum, a) => sum + a.employer, 0), expectedEmployer);
});
for (const [year, wages, expectedRoth, expectedPretax, expectedReview, expectedSavings] of [[2026, 164125, 23375, 6125, 2500, 1470], [2027, 169375, 24125, 6375, 2500, 1530]]) test(`expected values · ${year} one-third Roth IRA phaseout`, () => {
  const r = outcome(exactScenario({ year, wages }));
  assert.deepEqual({ roth: r.roth, pretax: r.pretax, review: r.review, savings: r.savings }, { roth: expectedRoth, pretax: expectedPretax, review: expectedReview, savings: expectedSavings });
});
test("Rao 2027 lower outlook updates totals and splits the employer-match step", () => {
  const r = calculate(raoScenario(2027, false, 200000, 100000, true, "lower"));
  const total = (kind) => r.allocations.filter((a) => a.kind === kind).reduce((sum, a) => sum + a.amount, 0);
  assert.deepEqual({ roth: total("roth"), pretax: total("pretax"), savings: r.savings }, { roth: 29750, pretax: 38250, savings: 9180 });
  assert.equal(r.allocations.find((a) => a.id === "match-roth-you")?.amount, 2000);
  assert.equal(r.allocations.find((a) => a.id === "match-pretax-you")?.amount, 6000);
});
for (const age of [59, 64]) for (const year of [2026, 2027]) test(`age ${age} uses standard catch-up limit for ${year}`, () => {
  const r = calculate(exactScenario({ year, wages: 300000, ages: [age], priorWages: [300000] }));
  const catchup = r.allocations.filter((a) => a.id.startsWith("catch-"));
  assert.equal(catchup.reduce((sum, a) => sum + a.capacity, 0), year === 2026 ? 8000 : 8500);
});
for (const [year, preference, expected] of [[2026, "same", { roth: 7500, pretax: 2500, savings: 600 }], [2026, "uncertain", { roth: 5000, pretax: 5000, savings: 1200 }], [2026, "lower", { roth: 2500, pretax: 7500, savings: 1800 }], [2027, "same", { roth: 7500, pretax: 2500, savings: 600 }], [2027, "uncertain", { roth: 5000, pretax: 5000, savings: 1200 }], [2027, "lower", { roth: 2500, pretax: 7500, savings: 1800 }]]) test(`${year} $10,000 match budget keeps the same ${preference} split`, () => {
  assert.deepEqual(amounts(smallBudgetScenario(year, 200000, 10000, preference, 4, 50)), expected);
});
