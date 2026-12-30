-- Every file our models have read, saved by scripts/archive.py. Private: with no
-- policy for it on storage.objects, the public key can do nothing here.
insert into storage.buckets (id, name, public, file_size_limit)
values ('inputs', 'inputs', false, 50 * 1024 * 1024);
