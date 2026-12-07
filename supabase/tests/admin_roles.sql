-- Execute as postgres. All identities and changes roll back.
begin;
select set_config('test.admin', gen_random_uuid()::text, true);
select set_config('test.member', gen_random_uuid()::text, true);
select set_config('test.other', gen_random_uuid()::text, true);
select set_config('test.plan', gen_random_uuid()::text, true);
insert into auth.users(id) values (current_setting('test.admin')::uuid), (current_setting('test.member')::uuid), (current_setting('test.other')::uuid);
insert into public.account_roles(user_id, role) values (current_setting('test.admin')::uuid, 'admin');
set local role authenticated;
select set_config('request.jwt.claim.sub', current_setting('test.member'), true);
insert into public.scenario_snapshots(owner_id, payload) values (auth.uid(), '{}');
insert into public.scenarios(id, title, tax_year, ruleset_version, input_schema_version, inputs)
values (current_setting('test.plan')::uuid, 'Private plan', 2026, 'test', '1', '{}');
insert into public.checklist_items(scenario_id, action_key, calculation_revision)
values (current_setting('test.plan')::uuid, 'review', 1);
do $$ begin
  if private.is_admin() then raise exception 'New member has admin access'; end if;
  if exists(select 1 from public.account_roles) then raise exception 'Member read another account role'; end if;
  begin
    perform public.admin_list_accounts(); raise exception 'Member listed accounts';
  exception when insufficient_privilege then null; end;
  begin
    perform public.admin_set_role(auth.uid(), 'admin'); raise exception 'Member self-promoted';
  exception when insufficient_privilege then null; end;
  begin
    insert into public.account_roles(user_id, role) values (auth.uid(), 'admin'); raise exception 'Direct self-promotion';
  exception when insufficient_privilege then null; end;
  begin
    update public.account_roles set role = 'admin'; raise exception 'Direct role update';
  exception when insufficient_privilege then null; end;
  begin
    delete from public.account_roles; raise exception 'Direct role deletion';
  exception when insufficient_privilege then null; end;
end $$;
select set_config('request.jwt.claim.sub', current_setting('test.other'), true);
do $$ begin
  if exists(select 1 from public.scenarios where id = current_setting('test.plan')::uuid)
    or exists(select 1 from public.scenario_snapshots where owner_id = current_setting('test.member')::uuid)
    or exists(select 1 from public.checklist_items where scenario_id = current_setting('test.plan')::uuid)
  then raise exception 'Member read another member plans'; end if;
end $$;
select set_config('request.jwt.claim.sub', current_setting('test.admin'), true);
do $$ declare affected integer; begin
  if not private.is_admin() then raise exception 'Admin role not recognized'; end if;
  perform public.admin_list_accounts();
  if not exists(select 1 from public.scenarios where id = current_setting('test.plan')::uuid)
    or not exists(select 1 from public.scenario_snapshots where owner_id = current_setting('test.member')::uuid)
    or not exists(select 1 from public.checklist_items where scenario_id = current_setting('test.plan')::uuid)
  then raise exception 'Admin cannot read uploaded plans'; end if;
  update public.scenarios set title = 'Forbidden', revision = 2 where id = current_setting('test.plan')::uuid;
  get diagnostics affected = row_count;
  if affected <> 0 then raise exception 'Admin edited another user plan'; end if;
  update public.scenario_snapshots set payload = '{"forbidden":true}' where owner_id = current_setting('test.member')::uuid;
  get diagnostics affected = row_count;
  if affected <> 0 then raise exception 'Admin edited another user snapshot'; end if;
  update public.checklist_items set completion_state = 'done' where scenario_id = current_setting('test.plan')::uuid;
  get diagnostics affected = row_count;
  if affected <> 0 then raise exception 'Admin edited another user checklist'; end if;
  delete from public.scenarios where id = current_setting('test.plan')::uuid;
  get diagnostics affected = row_count;
  if affected <> 0 then raise exception 'Admin deleted another user plan'; end if;
  delete from public.scenario_snapshots where owner_id = current_setting('test.member')::uuid;
  get diagnostics affected = row_count;
  if affected <> 0 then raise exception 'Admin deleted another user snapshot'; end if;
  begin
    perform public.admin_set_role(auth.uid(), 'member'); raise exception 'Admin changed own role';
  exception when insufficient_privilege then null; end;
  begin
    perform public.admin_set_role(current_setting('test.member')::uuid, 'invalid'); raise exception 'Invalid role accepted';
  exception when invalid_parameter_value then null; end;
  perform public.admin_set_role(current_setting('test.member')::uuid, 'admin');
end $$;
select set_config('request.jwt.claim.sub', current_setting('test.member'), true);
do $$ begin
  if not private.is_admin() then raise exception 'Promotion failed'; end if;
end $$;
select set_config('request.jwt.claim.sub', current_setting('test.admin'), true);
select public.admin_set_role(current_setting('test.member')::uuid, 'member');
select set_config('request.jwt.claim.sub', current_setting('test.member'), true);
do $$ begin
  if private.is_admin() then raise exception 'Demotion did not immediately revoke access'; end if;
  begin
    perform public.admin_list_accounts(); raise exception 'Demoted admin listed accounts';
  exception when insufficient_privilege then null; end;
end $$;
reset role;
do $$ begin
  if has_table_privilege('anon', 'public.account_roles', 'SELECT,INSERT,UPDATE,DELETE')
    or has_function_privilege('anon', 'public.admin_list_accounts(integer)', 'EXECUTE')
    or has_function_privilege('anon', 'public.admin_set_role(uuid,text)', 'EXECUTE')
    or has_function_privilege('anon', 'private.is_admin()', 'EXECUTE')
  then raise exception 'Anonymous access found'; end if;
end $$;
rollback;
select 'PASS: roles, self-promotion prevention, admin plan reads, owner-only writes, self-demotion prevention, immediate revocation, anonymous access; fixtures rolled back' as result;
