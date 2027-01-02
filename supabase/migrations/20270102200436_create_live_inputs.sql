-- Inputs that the live server needs and that we do not publish. Today that is the NBA injury list.
-- scripts/injury_list.py saves it with the secret key, which reads the table directly. The live server
-- has a key of its own that can read one row at a time and do nothing else, and we keep only its hash.
create table public.live_inputs (
  name text primary key,
  checked_at timestamptz not null,
  content jsonb not null
);
alter table public.live_inputs enable row level security; -- and no rules, so the public key sees nothing
revoke all on public.live_inputs from public, anon, authenticated;
grant select on public.live_inputs to service_role;

create table private.live_key (hash text primary key); -- sha256, in hex
alter table private.live_key enable row level security;
revoke all on private.live_key from public, anon, authenticated;

-- The morning job and the pregame job can overlap, so an older list never replaces a newer one.
create function public.save_live_input(name text, checked_at timestamptz, content jsonb) returns void
language sql security definer set search_path = '' as $$
  insert into public.live_inputs as l (name, checked_at, content)
  values (save_live_input.name, save_live_input.checked_at, save_live_input.content)
  on conflict on constraint live_inputs_pkey do update
  set checked_at = excluded.checked_at, content = excluded.content
  where l.checked_at <= excluded.checked_at;
$$;
revoke all on function public.save_live_input(text, timestamptz, jsonb) from public, anon, authenticated;
grant execute on function public.save_live_input(text, timestamptz, jsonb) to service_role;

-- A wrong key is an error, not an empty answer, so that the server's log says so.
create function public.read_live_input(name text, key text) returns jsonb
language plpgsql stable security definer set search_path = '' as $$
begin
  if not exists (select from private.live_key k
                 where k.hash = pg_catalog.encode(pg_catalog.sha256(pg_catalog.convert_to(read_live_input.key, 'UTF8')), 'hex')) then
    raise insufficient_privilege using message = 'wrong key';
  end if;
  return (select l.content from public.live_inputs l where l.name = read_live_input.name);
end $$;
revoke all on function public.read_live_input(text, text) from public, authenticated;
grant execute on function public.read_live_input(text, text) to anon;
