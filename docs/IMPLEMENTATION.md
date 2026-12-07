# Investing Order implementation

The Expo starter is now an interactive, mobile-first planning MVP with a Robinhood-inspired charcoal/lime palette, simple typography, desktop navigation rail and mobile bottom navigation. This is an independent Investing Order interface.

## Run

```sh
npm install
npm run web
# Or run `npm start` and open in Expo Go / a compatible development build.
npm run lint
npm run typecheck
npm test
```

Expo SDK 58 is retained. Native projects remain generated. Reusable React Native style tokens and Expo UI controls provide cross-platform styling; Tailwind was not added. No site, backend or store deployment was performed.

## Available

- Overview with synthetic sample data visibly labeled; four example households.
- Eight-part household wizard with Single/MFJ branching, year-end ages, wages, existing/committed contributions, simple employer matches, HSA eligibility, IRA review items, contribution budget and explicit brokerage-before-education targets.
- Pure TypeScript calculation engine; integer-cent allocations; progressive ordinary federal tax; per-person workplace and IRA ledgers; Roth phaseouts; age catch-ups; high-wage Roth catch-up handling; employer dollars outside the contribution budget.
- Full contribution ladder with account reasoning and tax arithmetic; separate taxable-income and IRA-MAGI views.
- Original-versus-modified scenario comparison with copy-to-draft.
- Review checklist; local CSV export and native PDF sharing / web print-to-PDF preview. Files include model limitations and sources.
- Session-only default; opt-in device persistence; draft resume; clear-device action; checklist invalidation when recalculating a saved plan.
- Supabase email registration, sign-in, resend verification and recovery screens, callback handling, and an owner-protected SQL migration for manually uploaded cloud snapshots. No financial upload occurs during calculation.

## Connect Supabase

1. Copy `.env.example` to `.env.local` and enter your project URL as `EXPO_PUBLIC_SUPABASE_URL` and **public publishable** key as `EXPO_PUBLIC_SUPABASE_KEY` (the legacy `EXPO_PUBLIC_SUPABASE_ANON_KEY` variable remains supported). Never use a service-role key in Expo.
2. Apply `supabase/migrations/202611270001_snapshots.sql` to the intended project.
3. Enable email confirmation and configure the application callback URLs in Supabase. The current scheme is `rao`, with callback path `/auth/callback`; add the appropriate web origin as well. Recovery callbacks include `type=recovery`.
4. Restart Expo after changing environment variables.
5. Verify cold/warm email callbacks on each target platform and test policies with two independent users before publishing.

Without configuration the app explicitly runs as a local preview. It does not pretend an account has been created. Once configured, the builder requires authentication to finish a personal plan. Authentication tokens and email-flow verifiers persist using Expo SecureStore on native and origin-scoped browser storage on web; this is separate from financial-data saving. Cloud snapshots require separate explicit opt-in and are manual uploads, **not automatic multi-device synchronization**. Settings can explicitly restore a snapshot, replacing the workspace after a warning.

## Boundaries before production

- Backend provisioning, live auth/recovery tests, conflict-aware synchronization, profile/email changes and a protected recent-authentication account-deletion function remain to be implemented and verified. Account deletion is visibly unavailable; clearing local data does not claim to delete an account.
- Device storage is unencrypted; it must not be advertised as a secure vault. Cloud backup schema has owner row policies but has not been exercised against a live Supabase project.
- The engine supports a limited federal ordinary income model and simple full-salary, single-tier matching. It excludes capital-gain/qualified-dividend stacking, tax credits, state taxes, AMT, QBI, NIIT, IRMAA, partial-year HSA coverage and simultaneous-plan aggregation. Those limitations appear in the app and exports.
- Only the selected HSA owner’s catch-up is modeled. A spouse’s separate HSA catch-up requires review. Age 65+ requires a reviewed deduction estimate.
- Backdoor IRA dollars are conditionally reserved, not treated as a completed tax-free conversion. Roth/pre-tax preferences and lower-bracket sequencing are methodology assumptions, not statutory rules.
- PDF/CSV code is bundled, but actual native share sheets, browser print dialogs, large text, keyboard behavior and screen readers require device/browser QA.
- The sourced 2026 rules and golden fixtures need independent qualified tax review before this becomes a public financial-planning product. A 2027 ruleset is not included.

## Validation

Initial review updates: the Overview inputs summary appears at the top right on wide screens and near the top on mobile. The new `/insurance` destination provides an on-device, session-only DB/CV comparison using the §7702(d) GPT corridor and the insured's attained age at the start of the contract year. CVAT/unknown test choices and ages beyond the published table do not receive a GPT corridor verdict. Editing inputs clears the previous result. Learn includes the VUL illustration review checklist, with GPT-only, funding, fee and benefit-switch targets labeled as design preferences. The tool does not assess efficiency, compliance, MEC status or suitability.

The insurance suite tests statutory endpoints and annual interpolation, above/at/below comparisons, unsupported comparisons, invalid values and money parsing. All 23 tests, lint and typecheck passed after the review changes. The web app bundled and the insurance route returned HTTP 200. Browser automation was unavailable, so interactive mobile/desktop layout, keyboard and screen-reader checks remain manual QA.

The engine suite exercises bracket boundaries, the article’s $6,200/$1,488 fixture, Roth phaseouts, contribution ages, household HSA room, external employer dollars, zero budgets, education ordering, conditional IRA workflows and 400 deterministic generated scenarios. The generated cases check cents conservation, unique allocation IDs, workplace capacity and explanation-tax reconciliation.

Browser UI automation was unavailable in the implementation environment. Build checks and server responses do not substitute for an interactive device walkthrough.


## December 5, 2026 — Day mode implementation

The active app now uses the day palette exported by `src/constants/theme.ts`, with pure tokens in `src/constants/day-theme.ts`. Chart fills retain the specified green/teal/blue/slate/purple bucket colors; small labels use readable companion colors on white. White cards use thin borders, with separate info/error surfaces. Inter 400/500/600/700 and Plus Jakarta Sans 600/700 are bundled locally and loaded through Expo Font; weight-specific imports include only the six requested faces. Shared text and numeric inputs use tabular numerals; exports also request tabular numerals. Tax-engine calculations are unchanged.

The reset form uses compact fields, reduced gaps, one password-guidance line, and a short recovery footer. Chrome responsive checks at 1280×800 showed the entire Update password button above the fold with both unavailable-account and missing-link messages present. The overview was also inspected at 390×844. Captures are in `output/day-mode-verification/`. These are web viewport checks; native device and live account-email flows remain unverified.

Lint, typecheck, all 27 tests (including text-contrast checks), and the production web export passed. The export is in `output/day-mode-build/`.


## Attained-age helper

Insurance review includes a collapsed-by-default date helper immediately below the attained-age explanation. DOB, policy start, and review dates stay in the helper’s component state; applying the result copies only the numeric age to the existing insurance input and invalidates any previous comparison. Clear values remounts the helper and clears its dates. Native uses the installed Expo UI date picker; web uses labeled date inputs. Review date defaults to the device’s local calendar date.

The pure calendar calculation finds the policy anniversary on or before the review date and computes Age Last Birthday there. February 29 anniversaries and birthdays use February 28 in non-leap years, as disclosed in the UI; policy conventions still require confirmation. Invalid dates and reversed date order block the preview. The corridor comparison now allows half-cent rounding plus scaled floating-point epsilon, avoiding false above/below labels without overlooking a full-cent discrepancy. Monetary explanations show cents.

All 34 tests, lint, and typecheck pass. Tests cover the supplied pre/on-anniversary fixtures, leap-day behavior, invalid input/order, local-date boundaries across timezones, and the supplied rounded corridor example. Browser checks confirmed disclosure, live result, inline order validation, apply/collapse, and clear behavior. Native pickers require a device walkthrough.

## Protection versus accumulation note

A shared warning callout is pinned below the VUL checklist audience note on Learn. Its concise version appears inside Insurance Review’s whole-policy card, immediately above the VUL checklist deep link. Both use the existing day-mode warning palette, Plus Jakarta Sans semibold headings, Inter body copy, and emphasized protection guidance. The concise wording describes accumulation-focused designs rather than implying that statutory corridor ratios apply only to those designs. Calculator behavior is unchanged.

Both placements were inspected at desktop width and at 390×844 in Chrome’s responsive viewport, including the insurance-to-Learn link. Lint, typecheck, and all 34 tests pass.


## Supabase project connection

The local app is configured through git-ignored `.env.local` for the InvestingOrder project (`ipxpalktuyftzgeghglm`). `EXPO_PUBLIC_SUPABASE_KEY` is the preferred publishable-key variable, with the old `EXPO_PUBLIC_SUPABASE_ANON_KEY` supported as a fallback. Existing SecureStore/native and origin-scoped web authentication storage, PKCE callbacks, and explicit financial snapshot uploads are preserved. The client dependency was already installed; no duplicate client or todo screen was introduced.

The live Auth settings endpoint accepted the supplied configuration and reported email authentication enabled. A read-only SDK query reached the snapshot table and was denied for the anonymous role as expected (Postgres `42501`). Existing authenticated snapshot policies restrict reads, inserts, updates, and deletes to `auth.uid() = owner_id`. No database changes, account creation, or email sends were performed. Expo was restarted to load the new environment.
