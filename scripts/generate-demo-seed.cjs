// Generate SQL only; review it before executing against your Supabase project.
// Usage: node scripts/generate-demo-seed.cjs <existing-auth-user-uuid> > /tmp/demo-seed.sql
const fs = require("node:fs");
const assert = require("node:assert/strict");
const { createHash } = require("node:crypto");
const ts = require("typescript");

require.extensions[".ts"] = (mod, file) =>
  mod._compile(
    ts.transpileModule(fs.readFileSync(file, "utf8"), {
      compilerOptions: {
        module: ts.ModuleKind.CommonJS,
        esModuleInterop: true,
        resolveJsonModule: true,
      },
    }).outputText,
    file,
  );

const owner = process.argv[2];
if (!/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(owner ?? "")) {
  throw Error("Pass an existing Supabase Auth user UUID.");
}
const { presets } = require("../src/domain/scenarios/presets.ts");
const { calculate, rules } = require("../src/domain/allocation/engine.ts");
// This module's only alias is a type-only import, removed by transpilation.
const { parsePlanData } = require("../src/lib/plan-data.ts");
const quote = (value) => "'" + String(value).replaceAll("'", "''") + "'";
const json = (value) => quote(JSON.stringify(value)) + "::jsonb";
const uuid = (key) => {
  const hex = createHash("sha256").update(`${owner}:investing-order-demo-v1:${key}`).digest("hex");
  return `${hex.slice(0, 8)}-${hex.slice(8, 12)}-4${hex.slice(13, 16)}-a${hex.slice(17, 20)}-${hex.slice(20, 32)}`;
};
const plans = presets.map((preset) => ({
  ...structuredClone(preset),
  id: uuid(preset.id),
  name: `DEMO — ${preset.name}`,
  updatedAt: new Date().toISOString(),
}));
const payload = parsePlanData({ ownerId: owner, plans, activeId: plans[0].id, draft: null, checks: {} });
const sql = [
  "-- Synthetic app examples only. Existing rows and snapshots are never overwritten.",
  "begin;",
  "set local role authenticated;",
  `select set_config('request.jwt.claim.sub', ${quote(owner)}, true);`,
  `insert into public.profiles(user_id, display_name) values (${quote(owner)}, 'Demo data owner') on conflict (user_id) do nothing;`,
];
for (const plan of plans) {
  const result = calculate(plan);
  assert.deepEqual(result.errors, []);
  assert.ok(Math.abs(result.allocations.reduce((sum, row) => sum + row.amount, 0) + result.flexible - plan.budget) < 0.01);
  sql.push(`insert into public.scenarios(id, user_id, title, tax_year, ruleset_version, input_schema_version, inputs, status) values (${quote(plan.id)}, ${quote(owner)}, ${quote(plan.name)}, ${plan.year}, ${quote(rules.version)}, '1', ${json(plan)}, 'calculated') on conflict (id) do nothing;`);
  for (const row of result.allocations.filter((row) => row.amount > 0)) {
    sql.push(`insert into public.checklist_items(scenario_id, action_key, calculation_revision, completion_state) select id, ${quote(row.id)}, revision, 'to_review' from public.scenarios where id = ${quote(plan.id)} and user_id = ${quote(owner)} and revision = 1 on conflict (scenario_id, calculation_revision, action_key) do nothing;`);
  }
}
sql.push(
  `insert into public.scenario_snapshots(owner_id, payload) values (${quote(owner)}, ${json(payload)}) on conflict (owner_id) do nothing;`,
  "commit;",
);
process.stdout.write(sql.join("\n") + "\n");
