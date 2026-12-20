-- BAZA CALL: private call records, WebRTC signaling and push subscriptions.
/* This migration is mirrored from the applied Supabase migration. */
create table if not exists public.baza_calls (
  id uuid primary key default gen_random_uuid(),
  conversation_id uuid not null references public.listing_conversations(id) on delete cascade,
  caller_id uuid not null references auth.users(id) on delete cascade,
  callee_id uuid not null references auth.users(id) on delete cascade,
  call_type text not null check (call_type in ('audio','video')),
  status text not null default 'ringing' check (status in ('ringing','accepted','rejected','cancelled','missed','ended')),
  created_at timestamptz not null default now(),
  answered_at timestamptz,
  ended_at timestamptz,
  expires_at timestamptz not null default (now() + interval '45 seconds'),
  constraint baza_calls_distinct_users check (caller_id <> callee_id)
);
create index if not exists baza_calls_callee_recent_idx on public.baza_calls(callee_id, created_at desc);
create index if not exists baza_calls_caller_recent_idx on public.baza_calls(caller_id, created_at desc);
create index if not exists baza_calls_conversation_recent_idx on public.baza_calls(conversation_id, created_at desc);
alter table public.baza_calls enable row level security;
create policy "Call participants read calls" on public.baza_calls for select to authenticated using ((select auth.uid()) in (caller_id, callee_id));
create policy "Conversation participant starts call" on public.baza_calls for insert to authenticated with check (caller_id = (select auth.uid()) and exists (select 1 from public.listing_conversations c where c.id = conversation_id and ((c.buyer_id = caller_id and c.seller_id = callee_id) or (c.seller_id = caller_id and c.buyer_id = callee_id))));
create policy "Call participants update call" on public.baza_calls for update to authenticated using ((select auth.uid()) in (caller_id, callee_id)) with check ((select auth.uid()) in (caller_id, callee_id));
create or replace function public.guard_baza_call_transition() returns trigger language plpgsql set search_path = '' as $$
begin
 if new.caller_id <> old.caller_id or new.callee_id <> old.callee_id or new.conversation_id <> old.conversation_id or new.call_type <> old.call_type or new.created_at <> old.created_at then raise exception 'Call identity fields are immutable'; end if;
 if new.status is distinct from old.status then
  if old.status <> 'ringing' and new.status <> 'ended' then raise exception 'Invalid call state transition'; end if;
  if new.status in ('accepted','rejected') and (select auth.uid()) <> old.callee_id then raise exception 'Only recipient can accept or reject'; elsif new.status='cancelled' and (select auth.uid()) <> old.caller_id then raise exception 'Only caller can cancel'; elsif new.status='ended' and (select auth.uid()) not in (old.caller_id,old.callee_id) then raise exception 'Only participant can end'; end if;
  if new.status='accepted' then new.answered_at=now(); end if;
  if new.status in ('rejected','cancelled','missed','ended') then new.ended_at=now(); end if;
 end if;
 return new;
end; $$;
create trigger baza_calls_guard_transition before update on public.baza_calls for each row execute function public.guard_baza_call_transition();
create table if not exists public.baza_call_signals (id uuid primary key default gen_random_uuid(),call_id uuid not null references public.baza_calls(id) on delete cascade,sender_id uuid not null references auth.users(id) on delete cascade,signal_type text not null check (signal_type in ('offer','answer','ice','hangup')),payload jsonb not null default '{}'::jsonb,created_at timestamptz not null default now());
create index if not exists baza_call_signals_call_created_idx on public.baza_call_signals(call_id,created_at);
alter table public.baza_call_signals enable row level security;
create policy "Call participants read signals" on public.baza_call_signals for select to authenticated using (exists(select 1 from public.baza_calls c where c.id=call_id and (select auth.uid()) in (c.caller_id,c.callee_id)));
create policy "Call participants send own signals" on public.baza_call_signals for insert to authenticated with check (sender_id=(select auth.uid()) and exists(select 1 from public.baza_calls c where c.id=call_id and (select auth.uid()) in (c.caller_id,c.callee_id) and c.status in ('ringing','accepted')));
create table if not exists public.baza_push_subscriptions (id uuid primary key default gen_random_uuid(),user_id uuid not null references auth.users(id) on delete cascade,endpoint text not null unique,p256dh text not null,auth_key text not null,device_label text,created_at timestamptz not null default now(),updated_at timestamptz not null default now());
create index if not exists baza_push_subscriptions_user_idx on public.baza_push_subscriptions(user_id);
alter table public.baza_push_subscriptions enable row level security;
create policy "Users manage their own push subscriptions" on public.baza_push_subscriptions for all to authenticated using ((select auth.uid())=user_id) with check ((select auth.uid())=user_id);
do $$ begin
 if not exists(select 1 from pg_publication_tables where pubname='supabase_realtime' and schemaname='public' and tablename='baza_calls') then alter publication supabase_realtime add table public.baza_calls; end if;
 if not exists(select 1 from pg_publication_tables where pubname='supabase_realtime' and schemaname='public' and tablename='baza_call_signals') then alter publication supabase_realtime add table public.baza_call_signals; end if;
end $$;
create schema if not exists private;
revoke all on schema private from public,anon,authenticated;
create or replace function private.notify_baza_call_insert() returns trigger language plpgsql security definer set search_path='' as $$
declare caller_name text;
begin
 select coalesce(nullif(p.display_name,''),'Un membre Bazarama') into caller_name from public.profiles p where p.id=new.caller_id;
 insert into public.user_notifications(user_id,title,body,kind,target_url) values(new.callee_id,case when new.call_type='video' then 'Appel vidéo entrant' else 'Appel vocal entrant' end,coalesce(caller_name,'Un membre Bazarama') || ' vous appelle.','call','/?call=' || new.id::text);
 return new;
end; $$;
revoke all on function private.notify_baza_call_insert() from public,anon,authenticated;
create trigger baza_call_notify_callee after insert on public.baza_calls for each row execute function private.notify_baza_call_insert();