-- Phase 1: doctor and patient accounts, invites, consent and private chat history.
-- Safe to add beside the old users/messages tables: nothing here changes or deletes them.
--
-- How access works: the API passes on the signed-in person's own token, so these rules apply to
-- every web request. Direct access with the public key follows the same rules.

begin;

create schema if not exists private;
revoke all on schema private from public;
grant usage on schema private to authenticated;

-- Tables ---------------------------------------------------------------------------------------

-- Emails allowed to become doctors. Edited only in the Supabase dashboard.
create table private.doctor_emails (
  email text primary key check (email = lower(email))
);

create table public.profiles (
  id uuid primary key references auth.users (id) on delete cascade,
  role text not null check (role in ('doctor', 'patient')),
  full_name text not null default '' check (length(full_name) <= 100),
  created_at timestamptz not null default now()
);

create table public.patients (
  id uuid primary key default gen_random_uuid(),
  doctor_id uuid not null references public.profiles (id) on delete cascade,
  user_id uuid unique references public.profiles (id) on delete cascade,  -- empty until accepted
  display_name text not null check (length(trim(display_name)) between 1 and 100),
  invite_hash bytea unique,
  invite_expires_at timestamptz,
  consent_version text,
  consent_at timestamptz,
  created_at timestamptz not null default now(),
  check (user_id is distinct from doctor_id)
);
create index patients_doctor_idx on public.patients (doctor_id);

create table public.emergency_contacts (
  patient_id uuid primary key references public.patients (id) on delete cascade,
  name text not null check (length(trim(name)) between 1 and 100),
  phone text not null check (length(trim(phone)) between 3 and 30),
  updated_at timestamptz not null default now()
);

create table public.chat_messages (
  id bigint generated always as identity primary key,
  patient_id uuid not null references public.patients (id) on delete cascade,
  role text not null check (role in ('user', 'assistant')),
  content text not null check (length(content) between 1 and 8000),
  is_crisis boolean not null default false,
  created_at timestamptz not null default now()
);
create index chat_messages_patient_idx on public.chat_messages (patient_id, id desc);

-- Who is asking? -------------------------------------------------------------------------------

create function private.my_patient_id() returns uuid
language sql stable security definer set search_path = '' as $$
  select id from public.patients where user_id = (select auth.uid())
$$;

create function private.my_consented_patient_id() returns uuid
language sql stable security definer set search_path = '' as $$
  select id from public.patients where user_id = (select auth.uid()) and consent_at is not null
$$;

-- True only for the patient's own doctor, and only once the patient has agreed to sharing.
create function private.can_read_as_doctor(p_patient_id uuid) returns boolean
language sql stable security definer set search_path = '' as $$
  select exists (
    select 1 from public.patients p join public.profiles d on d.id = p.doctor_id
    where p.id = p_patient_id and p.doctor_id = (select auth.uid())
      and d.role = 'doctor' and p.consent_at is not null)
$$;

create function private.is_my_doctor(p_profile_id uuid) returns boolean
language sql stable security definer set search_path = '' as $$
  select exists (select 1 from public.patients
    where user_id = (select auth.uid()) and doctor_id = p_profile_id)
$$;

-- Permissions: start from nothing, then allow only what is needed -------------------------------

revoke all on public.profiles, public.patients, public.emergency_contacts, public.chat_messages
  from public, anon, authenticated;

grant select on public.profiles to authenticated;
grant select (id, doctor_id, user_id, display_name, invite_expires_at, consent_version, consent_at, created_at)
  on public.patients to authenticated;  -- never invite_hash
grant delete on public.patients to authenticated;
grant select, delete on public.emergency_contacts to authenticated;
grant insert (patient_id, name, phone), update (patient_id, name, phone)
  on public.emergency_contacts to authenticated;
grant select, delete on public.chat_messages to authenticated;
grant insert (patient_id, role, content, is_crisis) on public.chat_messages to authenticated;

alter table private.doctor_emails enable row level security;
alter table public.profiles enable row level security;
alter table public.patients enable row level security;
alter table public.emergency_contacts enable row level security;
alter table public.chat_messages enable row level security;

create policy "own profile, or my doctor's" on public.profiles for select to authenticated
  using (id = (select auth.uid()) or private.is_my_doctor(id));

create policy "patient sees own record, doctor sees own patients" on public.patients
  for select to authenticated
  using (user_id = (select auth.uid()) or doctor_id = (select auth.uid()));

create policy "doctor cancels an unused invite" on public.patients for delete to authenticated
  using (doctor_id = (select auth.uid()) and user_id is null);

create policy "read contact" on public.emergency_contacts for select to authenticated
  using (patient_id = (select private.my_patient_id()) or private.can_read_as_doctor(patient_id));
create policy "patient adds contact" on public.emergency_contacts for insert to authenticated
  with check (patient_id = (select private.my_consented_patient_id()));
create policy "patient changes contact" on public.emergency_contacts for update to authenticated
  using (patient_id = (select private.my_consented_patient_id()))
  with check (patient_id = (select private.my_consented_patient_id()));
create policy "patient removes contact" on public.emergency_contacts for delete to authenticated
  using (patient_id = (select private.my_patient_id()));

create policy "read messages" on public.chat_messages for select to authenticated
  using (patient_id = (select private.my_patient_id()) or private.can_read_as_doctor(patient_id));
create policy "patient writes after consent" on public.chat_messages for insert to authenticated
  with check (patient_id = (select private.my_consented_patient_id()));
create policy "patient deletes own messages" on public.chat_messages for delete to authenticated
  using (patient_id = (select private.my_patient_id()));

-- Actions --------------------------------------------------------------------------------------

-- Called after sign-in. The role comes from private.doctor_emails, never from the browser.
create function public.ensure_profile() returns public.profiles
language plpgsql security definer set search_path = '' as $$
declare
  account auth.users;
  is_doctor boolean;
  result public.profiles;
begin
  select * into account from auth.users where id = auth.uid();
  if account.id is null or account.email_confirmed_at is null then
    raise exception 'email_not_confirmed';
  end if;
  is_doctor := exists (select 1 from private.doctor_emails where email = lower(account.email));

  insert into public.profiles (id, role, full_name)
  values (account.id, case when is_doctor then 'doctor' else 'patient' end,
          left(coalesce(account.raw_user_meta_data ->> 'full_name', account.raw_user_meta_data ->> 'name', ''), 100))
  on conflict (id) do nothing;

  -- Someone added to doctor_emails after first signing in, unless they are already a patient.
  if is_doctor then
    update public.profiles set role = 'doctor'
    where id = account.id and role = 'patient'
      and not exists (select 1 from public.patients where user_id = account.id);
  end if;

  select * into result from public.profiles where id = account.id;
  return result;
end $$;

-- Returns the invite code once. Only its hash is stored.
create function public.create_invite(p_display_name text)
returns table (patient_id uuid, invite_code text, expires_at timestamptz)
language plpgsql security definer set search_path = '' as $$
declare
  raw text := upper(left(replace(gen_random_uuid()::text, '-', ''), 12));
begin
  if not exists (select 1 from public.profiles where id = auth.uid() and role = 'doctor') then
    raise exception 'not_a_doctor';
  end if;
  expires_at := now() + interval '7 days';
  insert into public.patients (doctor_id, display_name, invite_hash, invite_expires_at)
  values (auth.uid(), trim(p_display_name), sha256(convert_to(raw, 'UTF8')), expires_at)
  returning id into patient_id;
  invite_code := left(raw, 4) || '-' || substr(raw, 5, 4) || '-' || right(raw, 4);
  return next;
end $$;

create function public.accept_invite(p_code text) returns uuid
language plpgsql security definer set search_path = '' as $$
declare
  cleaned text := upper(regexp_replace(p_code, '[^0-9A-Za-z]', '', 'g'));
  result uuid;
begin
  if not exists (select 1 from public.profiles where id = auth.uid() and role = 'patient') then
    raise exception 'not_a_patient';
  end if;
  if exists (select 1 from public.patients where user_id = auth.uid()) then
    raise exception 'already_linked';
  end if;
  update public.patients
  set user_id = auth.uid(), invite_hash = null, invite_expires_at = null
  where invite_hash = sha256(convert_to(cleaned, 'UTF8')) and user_id is null and invite_expires_at > now()
  returning id into result;
  if result is null then
    raise exception 'invalid_invite';
  end if;
  return result;
end $$;

create function public.give_consent(p_version text) returns void
language plpgsql security definer set search_path = '' as $$
begin
  update public.patients set consent_version = p_version, consent_at = now() where user_id = auth.uid();
  if not found then
    raise exception 'not_linked';
  end if;
end $$;

revoke all on all functions in schema private from public, anon;
grant execute on all functions in schema private to authenticated;
revoke all on function public.ensure_profile(), public.create_invite(text),
  public.accept_invite(text), public.give_consent(text) from public, anon;
grant execute on function public.ensure_profile(), public.create_invite(text),
  public.accept_invite(text), public.give_consent(text) to authenticated;

commit;
