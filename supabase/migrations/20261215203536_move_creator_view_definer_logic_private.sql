-- Keep the public RPCs as SECURITY INVOKER wrappers. Privileged work remains
-- in private-schema SECURITY DEFINER functions that are not exposed by PostgREST.
grant usage on schema private to anon, authenticated;

create or replace function private.start_creator_view_internal(p_post_id uuid, p_viewer_key_hash text)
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
  if p_post_id is null then raise exception 'Publication invalide'; end if;
  select p.author_id into v_creator from public.social_posts p where p.id = p_post_id;
  if not found then raise exception 'Publication introuvable'; end if;
  if auth.uid() is not null and auth.uid() = v_creator then
    return jsonb_build_object('started', false, 'reason', 'own_view');
  end if;
  select * into v_identity from private.resolve_creator_view_identity(p_viewer_key_hash);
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
    if not found then raise exception 'Trop de demandes de visionnage depuis ce réseau. Réessayez plus tard.'; end if;
  end if;
  insert into private.creator_view_sessions(post_id, viewer_key_hash, creator_id)
  values (p_post_id, v_identity.viewer_key_hash, v_creator)
  on conflict (post_id, viewer_key_hash) do nothing;
  return jsonb_build_object('started', true, 'minimum_seconds', 10);
end;
$function$;

create or replace function private.record_creator_view_internal(
  p_post_id uuid, p_viewer_key_hash text, p_watched_seconds integer default 0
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
  if p_post_id is null then raise exception 'Publication invalide'; end if;
  select * into v_identity from private.resolve_creator_view_identity(p_viewer_key_hash);
  select * into v_session from private.creator_view_sessions s
  where s.post_id = p_post_id and s.viewer_key_hash = v_identity.viewer_key_hash
  for update;
  if not found then return jsonb_build_object('recorded', false, 'eligible', false, 'reason', 'session_not_started'); end if;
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
  -- Client-supplied p_watched_seconds is intentionally ignored.
  insert into public.creator_view_events(post_id, creator_id, viewer_key_hash, watched_seconds, eligible)
  values (p_post_id, v_session.creator_id, v_identity.viewer_key_hash, 10, true)
  on conflict (post_id, viewer_key_hash) do nothing;
  get diagnostics v_inserted = row_count;
  update private.creator_view_sessions set completed_at = clock_timestamp()
  where post_id = p_post_id and viewer_key_hash = v_identity.viewer_key_hash and completed_at is null;
  return jsonb_build_object(
    'recorded', v_inserted = 1,
    'eligible', true,
    'reason', case when v_inserted = 1 then 'recorded' else 'already_recorded' end
  );
end;
$function$;

revoke all on function private.start_creator_view_internal(uuid, text) from public, anon, authenticated;
grant execute on function private.start_creator_view_internal(uuid, text) to anon, authenticated;
revoke all on function private.record_creator_view_internal(uuid, text, integer) from public, anon, authenticated;
grant execute on function private.record_creator_view_internal(uuid, text, integer) to anon, authenticated;

create or replace function public.start_creator_view(p_post_id uuid, p_viewer_key_hash text)
returns jsonb
language sql
security invoker
set search_path = ''
as $function$
  select private.start_creator_view_internal(p_post_id, p_viewer_key_hash);
$function$;

create or replace function public.record_creator_view(
  p_post_id uuid, p_viewer_key_hash text, p_watched_seconds integer default 0
)
returns jsonb
language sql
security invoker
set search_path = ''
as $function$
  select private.record_creator_view_internal(p_post_id, p_viewer_key_hash, p_watched_seconds);
$function$;

revoke all on function public.start_creator_view(uuid, text) from public, anon, authenticated;
grant execute on function public.start_creator_view(uuid, text) to anon, authenticated;
revoke all on function public.record_creator_view(uuid, text, integer) from public, anon, authenticated;
grant execute on function public.record_creator_view(uuid, text, integer) to anon, authenticated;
