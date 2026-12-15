-- BAZARAMA: server-derived creator-view identity and server-timed qualification.
-- Existing creator_view_events are preserved. No existing RLS policy is disabled.
-- Rollback: see 20261215190000_rollback_creator_view_tracking.sql.

create table private.creator_view_config (
  singleton boolean primary key default true check (singleton),
  identity_salt bytea not null
);

insert into private.creator_view_config(singleton, identity_salt)
values (true, extensions.gen_random_bytes(32))
on conflict (singleton) do nothing;

create table private.creator_view_sessions (
  post_id uuid not null references public.social_posts(id) on delete cascade,
  viewer_key_hash text not null check (viewer_key_hash ~ '^[a-f0-9]{64}$'),
  creator_id uuid not null,
  started_at timestamptz not null default clock_timestamp(),
  completed_at timestamptz,
  primary key (post_id, viewer_key_hash)
);

create index creator_view_sessions_started_at_idx
  on private.creator_view_sessions(started_at);

create table private.creator_view_rate_limits (
  ip_key_hash text not null check (ip_key_hash ~ '^[a-f0-9]{64}$'),
  window_start timestamptz not null,
  request_count integer not null check (request_count between 1 and 60),
  primary key (ip_key_hash, window_start)
);

create index creator_view_rate_limits_window_idx
  on private.creator_view_rate_limits(window_start);

alter table private.creator_view_config enable row level security;
alter table private.creator_view_sessions enable row level security;
alter table private.creator_view_rate_limits enable row level security;

revoke all on private.creator_view_config from public, anon, authenticated;
revoke all on private.creator_view_sessions from public, anon, authenticated;
revoke all on private.creator_view_rate_limits from public, anon, authenticated;

create or replace function private.resolve_creator_view_identity(p_client_key text)
returns table(viewer_key_hash text, ip_key_hash text, client_ip inet)
language plpgsql
security definer
set search_path = ''
as $function$
declare
  v_uid uuid := auth.uid();
  v_headers jsonb;
  v_user_agent text;
  v_ip inet;
  v_salt bytea;
  v_client_key text := lower(coalesce(p_client_key, ''));
begin
  if v_client_key !~ '^[a-f0-9]{64}$' then
    raise exception 'Identifiant client invalide';
  end if;

  select c.identity_salt into v_salt
  from private.creator_view_config c
  where c.singleton = true;

  if v_salt is null then
    raise exception 'Configuration de mesure indisponible';
  end if;

  v_headers := coalesce(
    nullif(current_setting('request.headers', true), '')::jsonb,
    '{}'::jsonb
  );
  v_user_agent := left(coalesce(v_headers ->> 'user-agent', 'unknown'), 256);

  if v_uid is null then
    v_ip := nullif(split_part(coalesce(v_headers ->> 'x-forwarded-for', ''), ',', 1), '')::inet;
    if v_ip is null then
      raise exception 'Adresse réseau du visiteur indisponible';
    end if;
    client_ip := v_ip;
    ip_key_hash := encode(
      extensions.digest(convert_to(v_ip::text || '|' || encode(v_salt, 'hex'), 'UTF8'), 'sha256'),
      'hex'
    );
    viewer_key_hash := encode(
      extensions.digest(
        convert_to('anon|' || v_ip::text || '|' || v_user_agent || '|' || v_client_key || '|' || encode(v_salt, 'hex'), 'UTF8'),
        'sha256'
      ),
      'hex'
    );
  else
    client_ip := null;
    ip_key_hash := null;
    viewer_key_hash := encode(
      extensions.digest(convert_to('user|' || v_uid::text || '|' || encode(v_salt, 'hex'), 'UTF8'), 'sha256'),
      'hex'
    );
  end if;

  return next;
end;
$function$;

revoke all on function private.resolve_creator_view_identity(text) from public, anon, authenticated;

create or replace function public.start_creator_view(
  p_post_id uuid,
  p_viewer_key_hash text
)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $function$
declare
  v_creator uuid;
  v_identity record;
  v_count integer;
  v_window timestamptz := date_trunc('minute', clock_timestamp());
begin
  if p_post_id is null then
    raise exception 'Publication invalide';
  end if;

  select p.author_id into v_creator
  from public.social_posts p
  where p.id = p_post_id;

  if not found then
    raise exception 'Publication introuvable';
  end if;

  if auth.uid() is not null and auth.uid() = v_creator then
    return jsonb_build_object('started', false, 'reason', 'own_view');
  end if;

  select * into v_identity
  from private.resolve_creator_view_identity(p_viewer_key_hash);

  if exists (
    select 1 from public.creator_view_events e
    where e.post_id = p_post_id and e.viewer_key_hash = v_identity.viewer_key_hash
  ) then
    return jsonb_build_object('started', false, 'already_recorded', true);
  end if;

  if exists (
    select 1 from private.creator_view_sessions s
    where s.post_id = p_post_id and s.viewer_key_hash = v_identity.viewer_key_hash
  ) then
    return jsonb_build_object('started', true, 'already_started', true, 'minimum_seconds', 10);
  end if;

  if v_identity.ip_key_hash is not null then
    insert into private.creator_view_rate_limits(ip_key_hash, window_start, request_count)
    values (v_identity.ip_key_hash, v_window, 1)
    on conflict (ip_key_hash, window_start)
    do update set request_count = private.creator_view_rate_limits.request_count + 1
      where private.creator_view_rate_limits.request_count < 60
    returning request_count into v_count;

    if not found then
      raise exception 'Trop de demandes de visionnage depuis ce réseau. Réessayez plus tard.';
    end if;
  end if;

  insert into private.creator_view_sessions(post_id, viewer_key_hash, creator_id)
  values (p_post_id, v_identity.viewer_key_hash, v_creator)
  on conflict (post_id, viewer_key_hash) do nothing;

  return jsonb_build_object('started', true, 'minimum_seconds', 10);
end;
$function$;

create or replace function public.record_creator_view(
  p_post_id uuid,
  p_viewer_key_hash text,
  p_watched_seconds integer default 0
)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $function$
declare
  v_identity record;
  v_session private.creator_view_sessions%rowtype;
  v_inserted integer := 0;
begin
  if p_post_id is null then
    raise exception 'Publication invalide';
  end if;

  select * into v_identity
  from private.resolve_creator_view_identity(p_viewer_key_hash);

  select * into v_session
  from private.creator_view_sessions s
  where s.post_id = p_post_id
    and s.viewer_key_hash = v_identity.viewer_key_hash
  for update;

  if not found then
    return jsonb_build_object('recorded', false, 'eligible', false, 'reason', 'session_not_started');
  end if;

  if auth.uid() is not null and auth.uid() = v_session.creator_id then
    return jsonb_build_object('recorded', false, 'eligible', false, 'reason', 'own_view');
  end if;

  if v_session.completed_at is not null then
    return jsonb_build_object('recorded', false, 'eligible', true, 'reason', 'already_recorded');
  end if;

  if v_session.started_at < clock_timestamp() - interval '30 minutes' then
    return jsonb_build_object('recorded', false, 'eligible', false, 'reason', 'session_expired');
  end if;

  if clock_timestamp() < v_session.started_at + interval '10 seconds' then
    return jsonb_build_object('recorded', false, 'eligible', false, 'reason', 'server_time_below_10_seconds');
  end if;

  -- p_watched_seconds is intentionally ignored: the client cannot declare its own watch duration.
  insert into public.creator_view_events(post_id, creator_id, viewer_key_hash, watched_seconds, eligible)
  values (p_post_id, v_session.creator_id, v_identity.viewer_key_hash, 10, true)
  on conflict (post_id, viewer_key_hash) do nothing;

  get diagnostics v_inserted = row_count;

  update private.creator_view_sessions
  set completed_at = clock_timestamp()
  where post_id = p_post_id
    and viewer_key_hash = v_identity.viewer_key_hash
    and completed_at is null;

  return jsonb_build_object(
    'recorded', v_inserted = 1,
    'eligible', true,
    'reason', case when v_inserted = 1 then 'recorded' else 'already_recorded' end
  );
end;
$function$;

revoke all on function public.start_creator_view(uuid, text) from public, anon, authenticated;
grant execute on function public.start_creator_view(uuid, text) to anon, authenticated;

revoke all on function public.record_creator_view(uuid, text, integer) from public, anon, authenticated;
grant execute on function public.record_creator_view(uuid, text, integer) to anon, authenticated;
