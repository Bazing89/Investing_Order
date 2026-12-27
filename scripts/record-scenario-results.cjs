const fs = require("node:fs");
const path = require("node:path");
const ts = require("typescript");
require.extensions[".ts"] = (mod, file) => mod._compile(ts.transpileModule(fs.readFileSync(file, "utf8"), { compilerOptions: { module: ts.ModuleKind.CommonJS, esModuleInterop: true, resolveJsonModule: true } }).outputText, file);
const { calculate, workplaceLimit, hsaRoom } = require("../src/domain/allocation/engine.ts");
const { freshScenario, person } = require("../src/domain/scenarios/presets.ts");
const { rulesFor } = require("../src/domain/tax/rules/index.ts");
const baseline = (year, filing, taxable, preference = "uncertain", budget = 100000) => {
  const r = freshScenario();
  Object.assign(r, { name: `${year} ${filing} ${taxable} ${preference}`, year, filing, otherIncome: 0, deduction: null, budget, hsa: "none", hsaEligible: false, hsaExisting: 0, hsaEmployer: 0, hsaOwner: "you", preference, education: false, brokerageTarget: null, educationTarget: 0, ready: true });
  r.people = [{ ...person("you", "You"), age: 35, wages: taxable + rulesFor(year)[filing].deduction, priorWages: 0, workplace: true, rothAvailable: true, catchUp: false, matchPercent: 0, matchRate: 0, pretaxExisting: 0, rothExisting: 0, iraExisting: 0, iraBalances: "none" }];
  return r;
};
function rao(year, eligible, preference = "same", education = true, budget = 100000, high = false) {
  const s = freshScenario();
  Object.assign(s, { year, name: `Rao example ${year} HSA ${eligible ? "confirmed" : "unconfirmed"} ${preference}`, filing: "joint", otherIncome: 20000, deduction: null, budget, hsa: "family", hsaEligible: eligible, hsaExisting: 0, hsaEmployer: 0, hsaOwner: "you", preference, education, brokerageTarget: education ? 20000 : null, educationTarget: 50000, ready: true });
  s.people = [
    { ...person("you", "You"), age: 56, wages: high ? 300000 : 200000, priorWages: high ? 300000 : 200000, workplace: true, rothAvailable: true, catchUp: true, matchPercent: 4, matchRate: 50, pretaxExisting: 0, rothExisting: 0, iraExisting: 0, iraBalances: "yes" },
    { ...person("spouse", "Spouse"), age: 51, wages: 150000, priorWages: 150000, workplace: true, rothAvailable: true, catchUp: true, matchPercent: 0, matchRate: 0, pretaxExisting: 0, rothExisting: 0, iraExisting: 0, iraBalances: "yes" },
  ];
  return s;
}
function exact(year, { filing = "single", wages, ages, priorWages, budget = 60000, preference = "same", rothAvailable = true, matchPercent = 0, matchRate = 0, hsa = "none", hsaEligible = false, iraBalances = "yes" }) {
  const s = freshScenario();
  Object.assign(s, { year, filing, name: `${year} scenario fixture`, otherIncome: 0, deduction: null, budget, hsa, hsaEligible, hsaExisting: 0, hsaEmployer: 0, hsaOwner: "you", preference, education: false, brokerageTarget: null, educationTarget: 0, ready: true });
  const wageList = Array.isArray(wages) ? wages : [wages];
  const ageList = Array.isArray(ages) ? ages : [ages ?? 40];
  const priorList = Array.isArray(priorWages) ? priorWages : [priorWages];
  s.people = wageList.map((wage, i) => ({ ...person(i ? "spouse" : "you", i ? "Spouse" : "You"), age: ageList[i] ?? 40, wages: wage, priorWages: priorList[i] ?? wage, workplace: true, rothAvailable, catchUp: true, matchPercent: i === 0 ? matchPercent : 0, matchRate: i === 0 ? matchRate : 0, pretaxExisting: 0, rothExisting: 0, iraExisting: 0, iraBalances }));
  return s;
}
const cases = [];
const bracketExpected = {
  2026: {
    12: { lower: [32000, 0, 0], uncertain: [32000, 0, 0], same: [32000, 0, 0] },
    22: { lower: [13625, 18375, 4042.5], uncertain: [19750, 12250, 2695], same: [25875, 6125, 1347.5] },
    24: { lower: [6125, 18375, 4410], uncertain: [12250, 12250, 2940], same: [18375, 6125, 1470] },
    32: { lower: [0, 24500, 7840], uncertain: [0, 24500, 7840], same: [0, 24500, 7840] },
    35: { lower: [0, 24500, 8575], uncertain: [0, 24500, 8575], same: [0, 24500, 8575] },
    37: { lower: [0, 24500, 8855], uncertain: [0, 24500, 8855], same: [0, 24500, 8855] },
  },
  2027: {
    12: { lower: [33000, 0, 0], uncertain: [33000, 0, 0], same: [33000, 0, 0] },
    22: { lower: [13875, 19125, 4207.5], uncertain: [20250, 12750, 2805], same: [26625, 6375, 1402.5] },
    24: { lower: [6375, 19125, 4590], uncertain: [12750, 12750, 3060], same: [19125, 6375, 1530] },
    32: { lower: [0, 25500, 8160], uncertain: [0, 25500, 8160], same: [0, 25500, 8160] },
    35: { lower: [0, 25500, 8925], uncertain: [0, 25500, 8925], same: [0, 25500, 8925] },
    37: { lower: [0, 25500, 9195], uncertain: [0, 25500, 9195], same: [0, 25500, 9195] },
  },
};
for (const year of [2026, 2027]) {
  const r = rulesFor(year);
  for (const bracket of [0.1, 0.12, 0.22, 0.24, 0.32, 0.35, 0.37]) {
    const idx = r.rates.indexOf(bracket);
    const threshold = idx < r.single.thresholds.length ? r.single.thresholds[idx] : r.single.thresholds.at(-1) + 30000;
    for (const outlook of ["lower", "uncertain", "same"]) {
      const s = baseline(year, "single", threshold - r.single.deduction + 100, outlook, 100000);
      if (bracket === 0.1) { s.people[0].wages = 25000; s.budget = 40000; }
      const expectedAmounts = bracket === 0.1
        ? { roth: year === 2026 ? 32000 : 32500, pretax: 0, savings: 0 }
        : (() => { const [roth, pretax, savings] = bracketExpected[year][Math.round(bracket * 100)][outlook]; return { roth, pretax, savings }; })();
      cases.push({ id: `${year}-${Math.round(bracket * 100)}-${outlook}`, s, expected: bracket === 0.1 ? `wages $25,000; all Roth, $${year === 2026 ? "32,000" : "32,500"}` : "bracket allocation amounts from the independent scenario check", expectedAmounts });
    }
  }
}
// Part 5 bracket boundary fixtures: the expected values below are transcribed from the brief.
for (const [label, input, expectedAmounts] of [
  ["2026-single-12-top", { year: 2026, wages: 66500, preference: "uncertain" }, { taxable: 50400, roth: 32000, pretax: 0, review: 0, savings: 0 }],
  ["2026-single-12-over", { year: 2026, wages: 66501, preference: "uncertain" }, { taxable: 50401, roth: 31999, pretax: 1, review: 0, savings: 0.22 }],
  ["2026-single-24-top", { year: 2026, wages: 217875 }, { taxable: 201775, roth: 18375, pretax: 6125, review: 7500, savings: 1470 }],
  ["2026-single-24-over", { year: 2026, wages: 217876 }, { taxable: 201776, roth: 0, pretax: 24500, review: 7500, savings: 5880.08 }],
  ["2027-single-12-top", { year: 2027, wages: 68625, preference: "uncertain" }, { taxable: 52025, roth: 33000, pretax: 0, review: 0, savings: 0 }],
  ["2027-single-12-over", { year: 2027, wages: 68626, preference: "uncertain" }, { taxable: 52026, roth: 32999, pretax: 1, review: 0, savings: 0.22 }],
  ["2027-single-24-top", { year: 2027, wages: 224925 }, { taxable: 208325, roth: 19125, pretax: 6375, review: 7500, savings: 1530 }],
  ["2027-single-24-over", { year: 2027, wages: 224926 }, { taxable: 208326, roth: 0, pretax: 25500, review: 7500, savings: 6120.08 }],
  ["2026-joint-24-top", { year: 2026, filing: "joint", wages: [285750, 150000], budget: 100000 }, { taxable: 403550, roth: 36750, pretax: 12250, review: 15000, savings: 2940 }],
  ["2026-joint-24-over", { year: 2026, filing: "joint", wages: [285751, 150000], budget: 100000 }, { taxable: 403551, roth: 0, pretax: 49000, review: 15000, savings: 11760.08 }],
  ["2027-joint-24-top", { year: 2027, filing: "joint", wages: [299850, 150000], budget: 100000 }, { taxable: 416650, roth: 38250, pretax: 12750, review: 15000, savings: 3060 }],
  ["2027-joint-24-over", { year: 2027, filing: "joint", wages: [299851, 150000], budget: 100000 }, { taxable: 416651, roth: 0, pretax: 51000, review: 15000, savings: 12240.08 }],
]) cases.push({ id: `cutoff-${label}`, s: exact(input.year, input), expected: "brief part 5 bracket cutoff", expectedAmounts });

// Part 1 small-budget values, transcribed from the expected-value table.
for (const year of [2026, 2027]) {
  for (const [preference, values] of [["same", [7500, 2500, 600]], ["uncertain", [5000, 5000, 1200]], ["lower", [2500, 7500, 1800]]]) {
    const [roth, pretax, savings] = values;
    cases.push({ id: `small-${year}-200k-10k-${preference}`, s: exact(year, { wages: 200000, budget: 10000, preference }), expected: "brief part 1 $10,000 workplace budget split", expectedAmounts: { roth, pretax, savings } });
  }
  for (const [preference, values] of [["same", [3750, 1250, 300]], ["lower", [1250, 3750, 900]]]) {
    const [roth, pretax, savings] = values;
    cases.push({ id: `small-${year}-200k-5k-match-${preference}`, s: exact(year, { wages: 200000, budget: 5000, preference, matchPercent: 4, matchRate: 50 }), expected: "brief part 1 $5,000 match-step split", expectedAmounts: { roth, pretax, savings } });
  }
  for (const [preference, values] of [["same", [9375, 625, 137.5]], ["lower", [8125, 1875, 412.5]]]) {
    const [roth, pretax, savings] = values;
    cases.push({ id: `small-${year}-100k-10k-ira-first-${preference}`, s: exact(year, { wages: 100000, budget: 10000, preference }), expected: "brief part 1 Roth IRA-first split", expectedAmounts: { roth, pretax, savings } });
  }
}
cases.push({ id: "2027-top12-plus-5000", s: baseline(2027, "single", rulesFor(2027).single.thresholds[1] + 5000, "uncertain", 100000), expected: "exactly $5,000 pre-tax", expectedAmounts: { pretax: 5000 } });
for (const [year, eligible] of [[2026, false], [2027, false], [2027, true]]) cases.push({ id: `Rao-${year}-HSA-${eligible ? "confirmed" : "unconfirmed"}`, s: rao(year, eligible), expected: "brief part 7 example", expectedAmounts: year === 2026 ? { roth: 52750, pretax: 12250, review: 17200, brokerage: 17800, savings: 2940 } : { roth: 55250, pretax: 12750, hsa: eligible ? 10000 : 0, review: 17200, brokerage: eligible ? 4800 : 14800, savings: eligible ? 5460 : 3060 } });
for (const preference of ["uncertain", "lower"]) cases.push({ id: `Rao-2027-HSA-unconfirmed-${preference}`, s: rao(2027, false, preference), expected: "Rao sensitivity by retirement outlook", expectedAmounts: preference === "uncertain" ? { roth: 42500, pretax: 25500, review: 17200, brokerage: 14800, savings: 6120 } : { roth: 29750, pretax: 38250, review: 17200, brokerage: 14800, savings: 9180 } });
for (const year of [2026, 2027]) {
  const matchCap = baseline(year, "single", 433400, "same", 60000);
  matchCap.name = `${year} compensation cap for employer match`;
  matchCap.people[0] = { ...matchCap.people[0], age: 40, wages: 450000, priorWages: 450000, matchPercent: 4, matchRate: 50, rothAvailable: true, catchUp: false };
  cases.push({ id: `${year}-match-compensation-cap`, s: matchCap, expected: `employee match step $${year === 2026 ? "14,400" : "15,000"}; employer match $${year === 2026 ? "7,200" : "7,500"}`, expectedAmounts: { match: year === 2026 ? 14400 : 15000, employerMatch: year === 2026 ? 7200 : 7500 } });
}
cases.push({ id: "2027-high-32-required-Roth-catchup", s: rao(2027, true, "same", false, 120000, true), expected: "pre-tax workplace plus required Roth catch-up", expectedAmounts: { roth: 8500, pretax: 59500, hsa: 10000, savings: 18292 } });
for (const [year, wageLine] of [[2026, 150000], [2027, 155000]]) {
  for (const over of [false, true]) {
    const s = baseline(year, "single", 183400, "same", 60000);
    s.people[0] = { ...s.people[0], age: 56, wages: 200000, priorWages: wageLine + (over ? 1 : 0), catchUp: true, rothAvailable: false };
    const expectedAmounts = year === 2026
      ? over
        ? { roth: 0, pretax: 24500, review: 8600, savings: 5880 }
        : { roth: 290, pretax: 32500, review: 8310, savings: 7800 }
      : over
        ? { roth: 0, pretax: 25500, review: 8600, savings: 6120 }
        : { roth: 4020, pretax: 34000, review: 4580, savings: 8160 };
    cases.push({ id: `${year}-wage-threshold-no-Roth-${over ? "one-over" : "at-line"}`, s, expected: over ? "required Roth catch-up excluded with warning" : "wage line; catch-up may remain pre-tax", expectedAmounts });
  }
}
// Part 5 catch-up: separate rows for ages 59, 60, 63, and 64, then the two age-56 wage-line cases.
for (const [year, age, expectedRoth, expectedPretax, savings] of [
  [2026, 59, 8000, 24500, 8575], [2026, 60, 11250, 24500, 8575], [2026, 63, 11250, 24500, 8575], [2026, 64, 8000, 24500, 8575],
  [2027, 59, 8500, 25500, 8725.5], [2027, 60, 11750, 25500, 8725.5], [2027, 63, 11750, 25500, 8725.5], [2027, 64, 8500, 25500, 8725.5],
]) cases.push({ id: `catchup-${year}-age-${age}-300k`, s: exact(year, { wages: 300000, ages: [age] }), expected: "brief part 5 age-based catch-up", expectedAmounts: { roth: expectedRoth, pretax: expectedPretax, review: 8600, savings } });
for (const [year, wageLine, atLine, over] of [
  [2026, 150000, [0, 32500, 8600, 11230.25], [8000, 24500, 8600, 8575]],
  [2027, 155000, [0, 34000, 8600, 11445.5], [8500, 25500, 8600, 8725.5]],
]) {
  for (const [suffix, priorWages, amounts] of [["at-line", wageLine, atLine], ["one-over", wageLine + 1, over]]) {
    const [roth, pretax, review, savings] = amounts;
    cases.push({ id: `catchup-${year}-age-56-300k-${suffix}`, s: exact(year, { wages: 300000, ages: [56], priorWages: [priorWages] }), expected: "brief part 5 age-56 catch-up wage line", expectedAmounts: { roth, pretax, review, savings } });
  }
}
// Part 5 self-only HSA and Roth IRA phaseout expected values, transcribed from the brief.
for (const [year, age, hsaAmount, roth, pretax, savings] of [
  [2026, 54, 4400, 34975, 6125, 2315.5], [2026, 55, 5400, 34975, 6125, 2535.5],
  [2027, 54, 4500, 36225, 6375, 2392.5], [2027, 55, 5500, 36225, 6375, 2612.5],
]) cases.push({ id: `hsa-${year}-self-age-${age}`, s: exact(year, { wages: 120000, ages: [age], hsa: "self", hsaEligible: true }), expected: "brief part 5 self-only HSA age case", expectedAmounts: { roth, pretax, hsa: hsaAmount, review: 0, savings } });
for (const [year, wages, roth, pretax, review, savings] of [[2026, 164125, 23375, 6125, 2500, 1470], [2027, 169375, 24125, 6375, 2500, 1530]])
  cases.push({ id: `ira-${year}-one-third-phaseout`, s: exact(year, { wages }), expected: "brief part 5 one-third Roth IRA phaseout", expectedAmounts: { roth, pretax, hsa: 0, review, savings } });
const rows = cases.map(({ id, s, expected, expectedAmounts }) => {
  const r = calculate(s);
  const totals = Object.fromEntries(["roth", "pretax", "hsa", "review", "brokerage", "education"].map((kind) => [kind, r.allocations.filter((a) => a.kind === kind).reduce((sum, a) => sum + a.amount, 0)]));
  const workplaceByOwner = s.people.map((p) => ({ owner: p.name, capacity: workplaceLimit(p, s.year), allocated: r.allocations.filter((a) => a.owner === p.name && /^(match|work|catch)-/.test(a.id)).reduce((sum, a) => sum + a.amount, 0), rows: r.allocations.filter((a) => a.owner === p.name && /^(match|work|catch)-/.test(a.id)).map((a) => `${a.id}=${a.amount}`).join("; ") }));
  const actualAmounts = { ...totals, savings: r.savings, match: r.allocations.filter((a) => a.id.startsWith("match-")).reduce((sum, a) => sum + a.amount, 0), employerMatch: r.employerMatch, taxable: r.baselineIncome };
  const mismatches = Object.entries(expectedAmounts ?? {}).filter(([key, expectedValue]) => Math.round((actualAmounts[key] - expectedValue) * 100) !== 0).map(([key, expectedValue]) => ({ key, expected: expectedValue, actual: actualAmounts[key] }));
  return { id, year: s.year, filing: s.filing, preference: s.preference, input: { name: s.name, otherIncome: s.otherIncome, deductionEntered: s.deduction, deductionUsed: s.deduction ?? rulesFor(s.year)[s.filing].deduction, budget: s.budget, hsa: s.hsa, hsaEligible: s.hsaEligible, hsaOwner: s.hsaOwner, hsaExisting: s.hsaExisting, hsaEmployer: s.hsaEmployer, education: s.education, brokerageTarget: s.brokerageTarget, educationTarget: s.educationTarget, people: s.people.map((p) => ({ name: p.name, age: p.age, wages: p.wages, priorWages: p.priorWages, workplace: p.workplace, rothAvailable: p.rothAvailable, catchUp: p.catchUp, matchPercent: p.matchPercent, matchRate: p.matchRate, pretaxExisting: p.pretaxExisting, rothExisting: p.rothExisting, iraExisting: p.iraExisting, iraBalances: p.iraBalances })) }, baselineIncome: r.baselineIncome, proposedIncome: r.proposedIncome, baselineTax: r.baselineTax, proposedTax: r.proposedTax, bracketAfter: `${Math.round(r.bracketAfter * 100)}%`, allocations: r.allocations, bracket: `${Math.round(r.bracketBefore * 100)}%`, hsaEligible: s.hsaEligible, hsaRoomIfConfirmed: hsaRoom(s), budget: s.budget, savings: r.savings, flexible: r.flexible, totals, workplaceByOwner, warnings: r.warnings, errors: r.errors, employerMatch: r.employerMatch, expected, expectedAmounts, mismatches };
});
const money = (n) => `$${Math.round(n).toLocaleString("en-US")}`;
const moneyExact = (n) => `$${Number(n).toLocaleString("en-US", { minimumFractionDigits: 0, maximumFractionDigits: 2 })}`;
const moneyCents = (n) => `$${Number(n).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
const md = ["# Investing Order scenario results", "", `Generated ${new Date().toISOString()}. Results are from the current calculator code and sourced tax rules. This report is for review; rule assumptions are not independent tax advice.`, "", "## Summary matrix", "", "| Case | Year | Filing | Baseline bracket | Outlook | HSA | Roth | Pre-tax | HSA | Review | Brokerage | Education | Tax reduction | Employer match | Flexible | Expected amounts (tests) | Status |", "|---|---:|---|---:|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|"];
for (const x of rows) md.push(`| ${x.id} | ${x.year} | ${x.filing} | ${x.bracket} | ${x.preference} | ${x.input.hsa === "none" ? "No HSA coverage" : x.hsaEligible ? "Confirmed" : "Not confirmed"} | ${money(x.totals.roth)} | ${money(x.totals.pretax)} | ${money(x.totals.hsa)} | ${money(x.totals.review)} | ${money(x.totals.brokerage)} | ${money(x.totals.education)} | ${money(x.savings)} | ${money(x.employerMatch)} | ${money(x.flexible)} | ${x.expectedAmounts ? JSON.stringify(x.expectedAmounts) : x.expected} | ${x.errors.length ? `ERROR: ${x.errors.join("; ")}` : x.mismatches.length ? "EXPECTED MISMATCH" : "OK"} |`);
md.push("", "## Workplace detail and warnings", "");
for (const x of rows) {
  md.push(`### ${x.id}`, "", `Expected check: ${x.expected}.`, "", "**Inputs**", "", `- Year and filing status: ${x.year}, ${x.filing}; outlook: ${x.preference}. Budget: ${money(x.input.budget)}; other income: ${money(x.input.otherIncome)}; deduction entered: ${x.input.deductionEntered == null ? "default" : money(x.input.deductionEntered)}; deduction used: ${money(x.input.deductionUsed)}; baseline taxable income: ${money(x.baselineIncome)}.`, `- HSA: ${x.input.hsa === "none" ? "none (no HSA coverage)" : x.input.hsa}; eligibility ${x.input.hsaEligible ? "confirmed" : "not confirmed"}; owner ${x.input.hsaOwner}; existing ${money(x.input.hsaExisting)}; employer ${money(x.input.hsaEmployer)}; modeled room if confirmed ${money(x.hsaRoomIfConfirmed)}.`, `- Brokerage target: ${x.input.brokerageTarget == null ? "none" : money(x.input.brokerageTarget)}; education: ${x.input.education ? "on" : "off"}; education target: ${money(x.input.educationTarget)}.`, ...x.input.people.map((p) => `- ${p.name}: age ${p.age}; wages ${money(p.wages)}; prior-year wages ${money(p.priorWages)}; workplace plan ${p.workplace ? "yes" : "no"}; plan offers Roth ${p.rothAvailable ? "yes" : "no"}; match ${p.matchPercent}% at ${p.matchRate}%; existing pre-tax ${money(p.pretaxExisting)}; existing Roth ${money(p.rothExisting)}; IRA contribution ${money(p.iraExisting)}; IRA balances answer: ${p.iraBalances}.`), "", "**Actual and expected amounts**", "", "| Amount | Expected (typed test fixture) | Actual |", "|---|---:|---:|");
  const amountChecks = [["Baseline taxable income", "taxable", x.baselineIncome], ["Roth", "roth", x.totals.roth], ["Pre-tax", "pretax", x.totals.pretax], ["HSA", "hsa", x.totals.hsa], ["Review", "review", x.totals.review], ["Brokerage", "brokerage", x.totals.brokerage], ["Education", "education", x.totals.education], ["Tax reduction", "savings", x.savings], ["Employee match-step contributions", "match", x.allocations.filter((a) => a.id.startsWith("match-")).reduce((sum, a) => sum + a.amount, 0)], ["Employer match", "employerMatch", x.employerMatch]];
  for (const [label, key, actual] of amountChecks) md.push(`| ${label} | ${x.expectedAmounts && x.expectedAmounts[key] != null ? key === "savings" ? moneyCents(x.expectedAmounts[key]) : moneyExact(x.expectedAmounts[key]) : "—"} | ${key === "savings" ? moneyCents(actual) : moneyExact(actual)} |`);
  md.push("", "| Owner | Limit/capacity | Allocated | Contribution rows |", "|---|---:|---:|---|");
  for (const p of x.workplaceByOwner) md.push(`| ${p.owner} | ${money(p.capacity)} | ${money(p.allocated)} | ${p.rows || "—"} |`);
  md.push("", `Warnings: ${x.warnings.length ? x.warnings.join("; ") : "None"}`, "");
}
const mismatches = rows.flatMap((x) => x.mismatches.map((m) => ({ ...m, id: x.id, input: x.input })));
if (mismatches.length) {
  md.push("## Expected amount mismatches", "", "Expected values below are unchanged from the brief. Review these cases; no expected value was adjusted to match the calculator.", "");
  for (const m of mismatches) md.push(`- **${m.id} · ${m.key}:** expected ${moneyExact(m.expected)}, actual ${moneyExact(m.actual)}. Inputs: ${JSON.stringify(m.input)}.`);
}
const output = path.join(__dirname, "..", "docs", "INVESTING_ORDER_SCENARIO_RESULTS.md");
fs.writeFileSync(output, md.join("\n"));
console.log(`Recorded ${rows.length} cases in ${output}`);
if (mismatches.length) console.error(`${mismatches.length} expected amount mismatch(es) recorded in the report.`);
