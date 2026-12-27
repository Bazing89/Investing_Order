# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

@AGENTS.md

## What this is

Investing Order is an Expo SDK 58 / Expo Router app (iOS, Android, web) that helps US households decide the order in which to fund their contributions (401k/IRA/HSA/brokerage/education) under the 2026 federal rules. It also includes life-insurance review tools (`/insurance`, `/lisa`). The web build is a static Expo export deployed to Cloudflare. `/lisa` calls a separate Cloudflare Worker API.

## Commands

```bash
npm run web            # dev server in the browser (npm start for native / Expo Go)
npm run lint           # expo lint
npm run typecheck      # tsc --noEmit (app only; workers/ is excluded)
npm test               # node --test tests/*.test.cjs
node --test tests/engine.test.cjs                          # one test file
node --test --test-name-pattern="bracket" tests/engine.test.cjs  # one test by name
npm run build          # expo export --platform web (Cloudflare site build)
npm run lisa:build     # bundle workers/lisa → .lisa-build/worker.js (esbuild)
npm run lisa:typecheck # typecheck the Worker against its own tsconfig
```

The project uses npm (`package-lock.json`), so use `npx`, not `bunx`. Run lint, typecheck and tests before declaring work done. If you touch `workers/lisa/`, also run `lisa:typecheck`.

Tests are plain `node:test` CommonJS files. Each one registers a `require.extensions[".ts"]` hook that transpiles TypeScript with the `typescript` package on the fly. As a result, tested modules must be importable without React Native or Expo, and must use **relative imports, not the `@/` alias**. Keep domain/logic code pure so it stays testable this way.

## Architecture

- **`src/app/`**: Expo Router routes only. `_layout.tsx` loads fonts, wraps the app in `PlanProvider` → `RoleProvider`, and gates `/admin` on the verified role. Planning flow is under `plans/` (builder wizard → ladder → tax-view / compare / checklist). Auth email flows live at `auth/[mode].tsx` and `auth/callback.tsx` (URL scheme `rao`).
- **`src/domain/`**: pure calculation logic with no UI imports.
  - `allocation/engine.ts`: `calculate(scenario)` produces the contribution ladder. All money is handled in integer cents, so the allocations plus the flexible remainder must sum exactly to the budget (the tests check this over generated scenarios). Tax figures come from `tax/rules/2026.json`. Employer match dollars sit outside the contribution budget.
  - `insurance/`: §7702 GPT corridor (`corridor.ts`) and contract-year attained age (`contract-year-age.ts`). LISA reuses these.
  - `scenarios/presets.ts`: synthetic example households and `freshScenario`.
- **`src/features/plan-store.tsx`**: the single app state store (React context, `usePlans()`). Plans are session-only by default. The user can opt in to device persistence (AsyncStorage key `investing-order:v1`, written through a serialized storage queue) and separately to manual cloud snapshot upload/restore through Supabase (`scenario_snapshots`). Persisted data is validated with `src/lib/plan-data.ts` (`parsePlanData`).
- **`src/features/role-provider.tsx`** + `src/lib/roles.ts`: the admin role is checked against the database (the `account_roles` table / RPCs). The check fails closed and refreshes on sign-in, token refresh and app foreground.
- **`src/lib/`**: Supabase client (`supabase` is null when env vars are missing, in which case the app runs as a local preview), auth storage, and CSV/PDF export. Platform splits use the `.web.ts(x)` suffix (e.g. `export.web.ts`, `auth-storage.web.ts`, `components/lisa/upload.web.tsx`).
- **LISA** (`/lisa`): the deterministic checklist, IRR, schema validation and citation retrieval are in `src/lib/lisa/` and run on the client. `workers/lisa/` is a Cloudflare Worker (Durable Object sessions with a two-hour expiry, Workers AI for PDF extraction and chat) served at `raosrendezvous.com/api/lisa/*`, and can be overridden with `EXPO_PUBLIC_LISA_API_URL`. The Worker is deployed separately from the site with `node scripts/deploy-lisa-worker.cjs` (needs `CLOUDFLARE_ACCOUNT_ID` and `CLOUDFLARE_API_TOKEN`; pass `--initial` only on a first deploy). Bindings are in `workers/lisa/deployment.json`. Full details are in `docs/LISA.md`.
- **Supabase** (`supabase/`): add schema changes as new timestamped files in `supabase/migrations/`; never edit applied migrations. The tables are `scenario_snapshots`, `profiles`, `scenarios`, `checklist_items` and `account_roles`, all with owner-only RLS plus admin read access. `supabase/tests/*.sql` are rolled-back policy tests that run against the database. Structured `scenarios` use optimistic revision checks, but the frontend still syncs only through `scenario_snapshots`. See `supabase/README.md`.
- **Styling**: React Native style tokens from `src/constants/theme.ts` / `day-theme.ts` and `C` from `components/investing/ui.tsx`. No Tailwind. Inter and Plus Jakarta Sans are bundled. `tests/theme.test.cjs` enforces text contrast.

## Conventions and constraints

- Env: copy `.env.example` → `.env.local` and set `EXPO_PUBLIC_SUPABASE_URL` and `EXPO_PUBLIC_SUPABASE_KEY` (publishable key only, never a service-role key). Restart Expo after changing them.
- The model's limitations (no state tax, AMT, credits, and so on) are shown in the UI and in exports. Keep those disclosures accurate when you change the engine. Sample data must stay visibly labeled as synthetic.
- `ios/` is a generated, git-ignored prebuild output. Don't edit it.
- Files whose names end in ` 2` (e.g. `src/lib/export 2.ts`, `tests/engine.test 2.cjs`) are untracked Finder/iCloud duplicates, not real sources. Ignore them and don't edit them.
- Design and planning background is in `docs/` (`INVESTING_ORDER_APP_PLAN.md`, `INVESTING_ORDER_UX_FLOWS.md`, `IMPLEMENTATION.md`).
