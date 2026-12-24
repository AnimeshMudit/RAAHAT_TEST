-- The old users and messages tables could be read by anyone holding the public key.
-- This blocks that without deleting any rows. Anything still using the old tables will stop working.

do $$
declare
  old_table text;
begin
  foreach old_table in array array['users', 'messages'] loop
    if to_regclass('public.' || old_table) is not null then
      execute format('alter table public.%I enable row level security', old_table);
      execute format('revoke all on public.%I from public, anon, authenticated', old_table);
    end if;
  end loop;
end $$;
