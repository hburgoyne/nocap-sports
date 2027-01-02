-- Every row of every table that is ours, for scripts/backup.py. New tables are included by themselves.
-- It returns emails and feedback, so only the secret key may call it.
create function public.export_tables() returns jsonb
language plpgsql stable security definer set search_path = '' as $$
declare
  t record;
  found_rows jsonb;
  everything jsonb := '{}';
begin
  for t in select schemaname, tablename from pg_catalog.pg_tables where schemaname in ('public', 'private') order by 1, 2 loop
    execute pg_catalog.format('select coalesce(pg_catalog.jsonb_agg(pg_catalog.to_jsonb(x)), ''[]'') from %I.%I x', t.schemaname, t.tablename) into found_rows;
    everything := everything || pg_catalog.jsonb_build_object(t.schemaname || '.' || t.tablename, found_rows);
  end loop;
  return everything;
end $$;
revoke all on function public.export_tables() from public, anon, authenticated;
grant execute on function public.export_tables() to service_role;
