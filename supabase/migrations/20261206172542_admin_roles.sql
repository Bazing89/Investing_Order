-- Roles are separate from user-editable profiles and JWT metadata.
create schema if not exists private;
revoke all on schema private from public, anon;
grant usage on schema private to authenticated;

create table public.account_roles (
  user_id uuid primary key references auth.users(id) on delete cascade,
  role text not null default 'member' check (role in ('member', 'admin')),
  updated_at timestamptz not null default now()
);
alter table public.account_roles enable row level security;
revoke all on public.account_roles from public, anon, authenticated;
grant select on public.account_roles to authenticated;
create policy "Read own account role" on public.account_roles for select to authenticated
  using (user_id = (select auth.uid()));

-- Intentionally privileged: reads only the current caller's server-managed role.
create function private.is_admin() returns boolean
language sql stable security definer set search_path = '' as $$
  select auth.uid() is not null and exists (
    select 1 from public.account_roles where user_id = auth.uid() and role = 'admin'
  );
$$;
revoke all on function private.is_admin() from public, anon, authenticated;
grant execute on function private.is_admin() to authenticated;

-- Add read access only. Existing ownership checks still govern every write.
create policy "Admins read snapshots" on public.scenario_snapshots for select to authenticated
  using ((select private.is_admin()));
create policy "Admins read scenarios" on public.scenarios for select to authenticated
  using ((select private.is_admin()));
create policy "Admins read checklists" on public.checklist_items for select to authenticated
  using ((select private.is_admin()));
-- The existing checklist ownership policy explicitly checks the scenario's user_id,
-- so admin visibility of the parent never grants cross-owner checklist writes.

create function private.admin_list_accounts(page_offset integer)
returns table (user_id uuid, email text, role text)
language plpgsql security definer set search_path = '' as $$
begin
  if not private.is_admin() then raise exception 'Admin access required' using errcode = '42501'; end if;
  if page_offset is null or page_offset < 0 then raise exception 'Invalid page offset' using errcode = '22023'; end if;
  return query select u.id, u.email::text, coalesce(r.role, 'member')
    from auth.users u left join public.account_roles r on r.user_id = u.id
    order by u.created_at, u.id limit 25 offset page_offset;
end;
$$;

create function private.admin_set_role(target_user_id uuid, new_role text) returns void
language plpgsql security definer set search_path = '' as $$
begin
  -- Serializes role changes; recheck authorization after acquiring the lock.
  perform pg_advisory_xact_lock(6218472301);
  if not private.is_admin() then raise exception 'Admin access required' using errcode = '42501'; end if;
  if target_user_id = auth.uid() then raise exception 'You cannot change your own role' using errcode = '42501'; end if;
  if new_role is null or new_role not in ('member', 'admin') then raise exception 'Invalid role' using errcode = '22023'; end if;
  insert into public.account_roles (user_id, role) values (target_user_id, new_role)
    on conflict (user_id) do update set role = excluded.role, updated_at = now();
end;
$$;
revoke all on function private.admin_list_accounts(integer), private.admin_set_role(uuid, text) from public, anon, authenticated;
grant execute on function private.admin_list_accounts(integer), private.admin_set_role(uuid, text) to authenticated;

-- Exposed RPCs run as the caller; privileged implementations stay in private.
create function public.admin_list_accounts(page_offset integer default 0)
returns table (user_id uuid, email text, role text)
language sql security invoker set search_path = '' as $$
  select * from private.admin_list_accounts(page_offset);
$$;
create function public.admin_set_role(target_user_id uuid, new_role text) returns void
language sql security invoker set search_path = '' as $$
  select private.admin_set_role(target_user_id, new_role);
$$;
revoke all on function public.admin_list_accounts(integer), public.admin_set_role(uuid, text) from public, anon, authenticated;
grant execute on function public.admin_list_accounts(integer), public.admin_set_role(uuid, text) to authenticated;
