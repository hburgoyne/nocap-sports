-- Messages from people (the website form) and agents (the send_feedback tool).
-- The public key can add rows. It cannot read, change, or delete them.
create table public.feedback (
  id bigint generated always as identity primary key,
  created_at timestamptz not null default now(),
  source text not null check (source in ('page', 'agent')),
  email text check (char_length(email) <= 254 and email ~ '^[^@[:space:]]+@[^@[:space:]]+[.][^@[:space:]]+$'),
  goal text check (char_length(goal) between 1 and 1000),
  problem text check (char_length(problem) between 1 and 1000),
  -- People leave an email. Agents never do.
  check (
    (source = 'page' and email is not null and problem is null)
    or (source = 'agent' and email is null and goal is not null and problem is not null)
  )
);
create index on public.feedback (source, created_at);

alter table public.feedback enable row level security;
revoke all on public.feedback from anon, authenticated;
grant insert (source, email, goal, problem) on public.feedback to anon;
create policy "Anyone can add feedback" on public.feedback for insert to anon with check (true);

-- At most 100 rows an hour from each source, so spam cannot fill the database.
create schema if not exists private;
create function private.limit_feedback() returns trigger
language plpgsql security definer set search_path = '' as $$
begin
  if (select count(*) from public.feedback
      where source = new.source and created_at > now() - interval '1 hour') >= 100 then
    raise exception 'Too many messages this hour. Try again later.';
  end if;
  return new;
end $$;
revoke all on function private.limit_feedback() from public;
create trigger limit_feedback before insert on public.feedback
  for each row execute function private.limit_feedback();

-- Called on a schedule, because free projects pause after a quiet week.
create function public.ping() returns boolean
language sql stable set search_path = '' as 'select true';
revoke all on function public.ping() from public, authenticated;
grant execute on function public.ping() to anon;
