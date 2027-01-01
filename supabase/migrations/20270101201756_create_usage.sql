-- How many times each tool was used each day. Totals only: there is no row for a
-- single request. nocap/usage.py adds to them. The public key can add one to a
-- total, and cannot read, lower, or delete anything.
create table private.usage (
  day date not null default (now() at time zone 'utc')::date,
  tool text not null check (tool ~ '^[a-z_]{1,40}$'),
  outcome text not null check (outcome in ('ok', 'not_covered', 'refused', 'failed')),
  game text not null check (game in ('', 'scheduled', 'not_scheduled')),
  own_news boolean not null,  -- the agent named a quarterback, a pitcher, or who is out
  sport text not null check (sport ~ '^[a-z_]{0,40}$'),  -- what it asked list_models about
  question text not null check (question ~ '^[a-z_]{0,40}$'),
  calls integer not null default 1,
  primary key (day, tool, outcome, game, own_news, sport, question)
);
alter table private.usage enable row level security;
revoke all on private.usage from public, anon, authenticated;

create function public.count_use(
  tool text, outcome text, game text default '', own_news boolean default false,
  sport text default '', question text default ''
) returns void
language plpgsql security definer set search_path = '' as $$
#variable_conflict use_column
begin
  update private.usage u set calls = u.calls + 1
  where u.day = (now() at time zone 'utc')::date and u.tool = count_use.tool and u.outcome = count_use.outcome
    and u.game = count_use.game and u.own_news = count_use.own_news
    and u.sport = count_use.sport and u.question = count_use.question;
  if found then return; end if;
  -- At most 1,000 kinds of request a day, so spam cannot fill the database. Real use has far fewer.
  if (select count(*) from private.usage u where u.day = (now() at time zone 'utc')::date) >= 1000 then return; end if;
  insert into private.usage as u (tool, outcome, game, own_news, sport, question)
  values (count_use.tool, count_use.outcome, count_use.game, count_use.own_news, count_use.sport, count_use.question)
  on conflict on constraint usage_pkey do update set calls = u.calls + 1;
end $$;
revoke all on function public.count_use(text, text, text, boolean, text, text) from public, authenticated;
grant execute on function public.count_use(text, text, text, boolean, text, text) to anon;
