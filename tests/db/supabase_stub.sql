-- The parts of Supabase that the migrations rely on, including its open default permissions.
create role anon nologin;
create role authenticated nologin;
create role authenticator login noinherit password 'postgres';
grant anon, authenticated to authenticator;
grant usage on schema public to anon, authenticated;
alter default privileges in schema public grant all on tables to anon, authenticated;
alter default privileges in schema public grant all on functions to anon, authenticated;

create schema auth;
grant usage on schema auth to anon, authenticated;
create table auth.users (
  id uuid primary key, email text, email_confirmed_at timestamptz, raw_user_meta_data jsonb default '{}'
);
create function auth.uid() returns uuid language sql stable as $$
  select (nullif(current_setting('request.jwt.claims', true), '')::jsonb ->> 'sub')::uuid
$$;

create table public.users (id bigint primary key, email text);
create table public.messages (id bigint primary key, content text);
insert into public.users values (1, 'old@example.com');
insert into public.messages values (1, 'old private message');
