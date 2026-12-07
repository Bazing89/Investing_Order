# Supabase database

Project: **InvestingOrder** (`ipxpalktuyftzgeghglm`), Rao’s Rendezvous.

Project URL: https://ipxpalktuyftzgeghglm.supabase.co

Migration `202611270001_snapshots.sql` was applied to this project's main database through the SQL Editor on November 27, 2026. Version `202611270001`, name `snapshots`, was then recorded in `supabase_migrations.schema_migrations` using the same metadata column layout as the Supabase CLI. The history table is internal migration metadata, not an application data table.

Verified directly against PostgreSQL catalogs:

- `public.scenario_snapshots` exists with row-level security enabled.
- Four policies exist for the `authenticated` role: SELECT, INSERT, UPDATE and DELETE.
- Every read/write policy restricts access to `auth.uid() = owner_id`; UPDATE checks both the existing and proposed owner.
- Migration history returns version `202611270001` with name `snapshots`.

The migration defines `owner_id` as the primary key and a cascading foreign key to `auth.users`, a required object-valued JSONB payload, and an update timestamp. It revokes anonymous table privileges and grants authenticated CRUD access subject to the owner policies.

No financial scenarios or test users were inserted. Live two-user authentication and isolation testing has not been performed. The application still needs its public project URL and key in `.env.local` to use this database; no secret credentials were copied into the repository.

Future schema changes should use new versioned SQL files in `supabase/migrations`. Do not reapply the initial policy definitions manually now that its version is recorded.

## UX data model — applied November 27, 2026

Migration `20261127235613_ux_profiles_scenarios_checklists.sql` adds every application table in section 8 of `docs/INVESTING_ORDER_UX_FLOWS.md`:

- `profiles`: Auth user primary/foreign key, optional display name, saving preference, onboarding state, server timestamp.
- `scenarios`: UUID ID, immutable Auth owner, title, tax year, ruleset/input schema versions, object-valued JSON inputs, calculation status, revision, server timestamp.
- `checklist_items`: UUID ID, immutable scenario parent, action key, calculation revision, completion state, server timestamp; one action per scenario revision.

`auth.users` remains managed by Supabase. Household members and accounts belong inside `scenarios.inputs`. All three new tables have authenticated owner-only RLS and no anonymous privileges. Auth deletion cascades through profiles, scenarios and checklists. The scenario owner/list index and checklist uniqueness index cover foreign-key lookups.

Profiles are created explicitly during authenticated onboarding (there is no Auth signup trigger). Saving preferences are `device_only` (default) or `cloud`; onboarding states are `not_started`, `in_progress`, `completed`. Scenario statuses are `draft`, `ready`, `calculated`, `dirty`; network save states belong to the client. Checklist states are `to_review`, `planned`, `done`.

Start scenarios at revision 1. On every update, send the last-read revision plus one, and filter by both scenario ID and the last-read revision. A stale update either affects zero rows with that filter or raises SQLSTATE `40001`; the client must show a conflict rather than retrying blindly. Use stable scenario UUIDs for insert retries and read the existing row after duplicate-ID responses. Checklist writes must name the current scenario revision. Older marks remain stored but require review when their revision differs from the current scenario. Recalculation and export must use the recorded ruleset and input schema versions.

Migration `20261127235719_restrict_rls_helper_execution.sql` revokes client execution of the existing Supabase-provisioned `rls_auto_enable()` event-trigger helper. It preserves automatic RLS enabling and safely skips projects without that helper.

Verification: `supabase/tests/ux_schema.sql` passed against the live database with two temporary Auth identities and the `authenticated` database role. It tests owner isolation, forbidden cross-owner inserts/updates/deletes, immutable scenario ownership, stale scenario/checklist writes, retained historical marks, anonymous privileges and account cascades. The transaction rolls back all fixtures. Security advisors returned no findings; lint and typecheck passed. This is SQL policy testing, not an end-to-end email/session test.

The frontend still uses `scenario_snapshots` for manual backups. Creating these tables does not switch the app to structured sync: onboarding/profile persistence, per-plan upload consent, conflict UI, queued-write retry handling, checklist revision UI and protected account deletion still need application integration. No existing snapshot data was migrated or uploaded into the new tables.

Supabase migration history reference: https://supabase.com/docs/guides/deployment/database-migrations

## Demo data — December 6, 2026

Seeded the existing app account with four synthetic examples from the app's presets
(balanced builder, early start, couple, high earner). Each title starts with `DEMO —`.
The seed created one profile, four structured scenarios, 19 checklist items marked
`to_review`, and one compatible manual snapshot containing all four plans. No Auth
users were created, existing rows were not overwritten, and no schema was changed.

To load these plans in the app, sign in to the seeded account and open Settings →
Replace workspace from cloud snapshot. This replaces the local workspace; export
any local plans you want to retain first. Structured scenarios are still separate
from the frontend's manual snapshot flow.

The repeatable generator validates the snapshot and reconciles each scenario's
allocation budget before printing SQL:

```bash
node scripts/generate-demo-seed.cjs <existing-auth-user-uuid> > /tmp/demo-seed.sql
```

Review and execute the SQL against the intended project. It runs under authenticated
owner RLS, uses stable IDs per owner, and skips conflicts without overwriting saved
data. It does not replace an existing snapshot or synchronize later edits.

Verification: 34 automated tests, lint, typecheck, live rolled-back SQL ownership /
revision / cascade tests, and web compilation with an HTTP 200 response passed.
Browser automation was unavailable, so interactive sign-in, restore, and native
device behavior were not verified. Security advisors reported leaked-password
protection disabled in Supabase Auth; authentication settings were not changed.

## Admin roles — December 6, 2026

Migration `20261206172542_admin_roles.sql` is applied to InvestingOrder. All accounts
start as members (a missing `account_roles` row also means member). Roles are stored
separately from editable profiles and user metadata; clients cannot directly insert,
update or delete role rows. Guarded RPCs allow admins to list accounts in pages of
25 and assign member/admin roles to other accounts. Admins cannot change their own
role. Role checks query the database, so server access ends immediately on demotion.

Admins can read all uploaded snapshots, structured scenarios and checklist marks.
Existing owner-only write policies are unchanged. Device-only plans are unavailable
to admins. The app exposes Settings → Admin console only after verifying the role;
direct navigation to `/admin` is protected too. Role verification fails closed and
refreshes on sign-in, token refresh, app foreground and manual refresh in Settings.
No service-role key is shipped to the client.

The first administrator must be assigned by a trusted database operator. After
confirming the intended account email, run this in the Supabase SQL Editor (replace
the example email; check that exactly one intended account was updated):

```sql
insert into public.account_roles(user_id, role)
select id, 'admin' from auth.users where lower(email) = lower('owner@example.com')
on conflict (user_id) do update set role = 'admin', updated_at = now()
returning user_id, role;
```

Then sign in and choose Settings → Refresh account role → Admin console. No account
is automatically promoted by this migration or by signup. Additional promotions and
demotions use the console with a confirmation that describes the access being given.

Verification: `supabase/tests/admin_roles.sql` passed against the live database in a
rolled-back transaction. It checks member isolation, blocked direct role writes and
self-promotion, admin reads, blocked cross-owner edits/deletes, self-demotion
prevention, promotion/demotion, immediate revocation and anonymous privilege denial.
All fixtures are rolled back. Lint, typecheck and the existing automated suite passed.
Browser automation was unavailable, so interactive sign-in and native device flows
have not been verified. The security advisor still reports the pre-existing disabled
leaked-password protection setting; this change does not modify Auth settings.
