-- The page has two forms: a signup (email only) and feedback (email optional).
alter table public.feedback drop constraint feedback_check;
alter table public.feedback add constraint feedback_check check (
  (source = 'page' and (email is not null or goal is not null) and problem is null)
  or (source = 'agent' and email is null and goal is not null and problem is not null)
);
