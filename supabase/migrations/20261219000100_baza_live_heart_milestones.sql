-- BAZARAMA LIVE HEART MILESTONES
-- Persistent cumulative hearts with 1,000-heart visual milestones.
-- This migration is intentionally stored in the feature branch; it is not applied to production here.

create table if not exists public.baza_live_heart_counters (
  live_session_id uuid not null references public.vibe_live_sessions(id) on delete cascade,
  shard smallint not null check (shard >= 0 and shard < 32),
  heart_count bigint not null default 0 check (heart_count >= 0),
  updated_at timestamptz not null default now(),
  primary key (live_session_id, shard)
);

create table if not exists public.baza_live_heart_events (
  id uuid primary key default gen_random_uuid(),
  live_session_id uuid not null references public.vibe_live_sessions(id) on delete cascade,
  sender_id uuid not null references auth.users(id) on delete cascade,
  idempotency_key uuid not null,
  quantity smallint not null check (quantity between 1 and 20),
  created_at timestamptz not null default now(),
  unique (live_session_id, sender_id, idempotency_key)
);

create table if not exists public.baza_live_heart_rate_limits (
  live_session_id uuid not null references public.vibe_live_sessions(id) on delete cascade,
  sender_id uuid not null references auth.users(id) on delete cascade,
  last_batch_at timestamptz not null default '-infinity'::timestamptz,
  primary key (live_session_id, sender_id)
);

alter table public.baza_live_heart_counters enable row level security;
alter table public.baza_live_heart_events enable row level security;
alter table public.baza_live_heart_rate_limits enable row level security;

revoke all on table public.baza_live_heart_counters from anon, authenticated;
revoke all on table public.baza_live_heart_events from anon, authenticated;
revoke all on table public.baza_live_heart_rate_limits from anon, authenticated;

create or replace function public.baza_send_live_heart(
  p_live_session_id uuid,
  p_quantity integer,
  p_idempotency_key uuid
)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $function$
declare
  v_sender uuid := auth.uid();
  v_shard smallint;
  v_inserted uuid;
  v_total bigint;
  v_allowed uuid;
begin
  if v_sender is null then
    raise exception 'Connexion requise.';
  end if;

  if p_live_session_id is null or p_idempotency_key is null
     or p_quantity is null or p_quantity < 1 or p_quantity > 20 then
    raise exception 'Réaction invalide.';
  end if;

  if not exists (
    select 1
    from public.vibe_live_sessions s
    where s.id = p_live_session_id and s.status = 'live'
  ) then
    raise exception 'Ce direct est terminé ou introuvable.';
  end if;

  -- Idempotency: a retried packet can never add the same batch twice.
  if exists (
    select 1
    from public.baza_live_heart_events e
    where e.live_session_id = p_live_session_id
      and e.sender_id = v_sender
      and e.idempotency_key = p_idempotency_key
  ) then
    select coalesce(sum(c.heart_count), 0)::bigint into v_total
    from public.baza_live_heart_counters c
    where c.live_session_id = p_live_session_id;
    return jsonb_build_object(
      'accepted', true,
      'duplicate', true,
      'total', v_total,
      'milestone', (v_total / 1000),
      'progress', mod(v_total, 1000)
    );
  end if;

  -- A user can send at most one batch every 250 ms; each batch is capped at 20.
  insert into public.baza_live_heart_rate_limits(live_session_id, sender_id, last_batch_at)
  values (p_live_session_id, v_sender, clock_timestamp())
  on conflict (live_session_id, sender_id) do update
    set last_batch_at = excluded.last_batch_at
    where public.baza_live_heart_rate_limits.last_batch_at
      < clock_timestamp() - interval '250 milliseconds'
  returning sender_id into v_allowed;

  if v_allowed is null then
    select coalesce(sum(c.heart_count), 0)::bigint into v_total
    from public.baza_live_heart_counters c
    where c.live_session_id = p_live_session_id;
    return jsonb_build_object(
      'accepted', false,
      'reason', 'rate_limited',
      'total', v_total,
      'milestone', (v_total / 1000),
      'progress', mod(v_total, 1000)
    );
  end if;

  insert into public.baza_live_heart_events(
    live_session_id, sender_id, idempotency_key, quantity
  )
  values (p_live_session_id, v_sender, p_idempotency_key, p_quantity)
  on conflict (live_session_id, sender_id, idempotency_key) do nothing
  returning id into v_inserted;

  if v_inserted is null then
    select coalesce(sum(c.heart_count), 0)::bigint into v_total
    from public.baza_live_heart_counters c
    where c.live_session_id = p_live_session_id;
    return jsonb_build_object(
      'accepted', true,
      'duplicate', true,
      'total', v_total,
      'milestone', (v_total / 1000),
      'progress', mod(v_total, 1000)
    );
  end if;

  -- Stable per-user sharding avoids forcing every reaction through one hot row.
  v_shard := mod((hashtextextended(v_sender::text, 0) & 2147483647), 32)::smallint;

  insert into public.baza_live_heart_counters(
    live_session_id, shard, heart_count, updated_at
  )
  values (p_live_session_id, v_shard, p_quantity, clock_timestamp())
  on conflict (live_session_id, shard) do update
    set heart_count = public.baza_live_heart_counters.heart_count + excluded.heart_count,
        updated_at = excluded.updated_at;

  select coalesce(sum(c.heart_count), 0)::bigint into v_total
  from public.baza_live_heart_counters c
  where c.live_session_id = p_live_session_id;

  return jsonb_build_object(
    'accepted', true,
    'duplicate', false,
    'total', v_total,
    'milestone', (v_total / 1000),
    'progress', mod(v_total, 1000)
  );
end;
$function$;

create or replace function public.baza_get_live_heart_total(p_live_session_id uuid)
returns bigint
language plpgsql
security definer
set search_path = ''
stable
as $function$
declare
  v_total bigint;
begin
  if auth.uid() is null then
    raise exception 'Connexion requise.';
  end if;

  if not exists (
    select 1
    from public.vibe_live_sessions s
    where s.id = p_live_session_id
      and (s.status = 'live' or s.host_id = auth.uid())
  ) then
    raise exception 'Ce direct est terminé ou introuvable.';
  end if;

  select coalesce(sum(c.heart_count), 0)::bigint into v_total
  from public.baza_live_heart_counters c
  where c.live_session_id = p_live_session_id;

  return v_total;
end;
$function$;

revoke all on function public.baza_send_live_heart(uuid, integer, uuid) from public, anon;
revoke all on function public.baza_get_live_heart_total(uuid) from public, anon;
grant execute on function public.baza_send_live_heart(uuid, integer, uuid) to authenticated;
grant execute on function public.baza_get_live_heart_total(uuid) to authenticated;

comment on table public.baza_live_heart_counters is
  'Sharded cumulative heart totals for Baza Vibe live sessions. Internal table; access through RPC only.';
comment on table public.baza_live_heart_events is
  'Idempotency ledger for accepted live-heart batches. Internal table; access through RPC only.';
