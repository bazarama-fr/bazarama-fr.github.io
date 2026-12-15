-- Rollback for 20261215190000_harden_creator_view_tracking.sql.
-- Restores the previous record_creator_view implementation and removes only
-- the newly introduced private tracking objects/functions.

create or replace function public.record_creator_view(
  p_post_id uuid,
  p_viewer_key_hash text,
  p_watched_seconds integer default 0
)
returns jsonb
language plpgsql
security definer
set search_path = 'pg_catalog', 'public', 'pg_temp'
as $function$
declare
  v_creator uuid;
  v_seconds integer := greatest(0, least(coalesce(p_watched_seconds,0), 3600));
  v_eligible boolean;
begin
  if p_viewer_key_hash is null or p_viewer_key_hash !~ '^[a-f0-9]{64}$' then
    raise exception 'Identifiant de visionnage invalide';
  end if;
  select author_id into v_creator from public.social_posts where id=p_post_id;
  if not found then raise exception 'Publication introuvable'; end if;
  if auth.uid() is not null and auth.uid()=v_creator then
    return jsonb_build_object('recorded',false,'eligible',false,'reason','own_view');
  end if;
  insert into public.creator_view_events(post_id,creator_id,viewer_key_hash,watched_seconds,eligible)
  values(p_post_id,v_creator,p_viewer_key_hash,v_seconds,v_seconds>=10)
  on conflict(post_id,viewer_key_hash) do update
    set watched_seconds=greatest(public.creator_view_events.watched_seconds,excluded.watched_seconds),
        eligible=(public.creator_view_events.eligible or excluded.eligible);
  select eligible into v_eligible from public.creator_view_events
    where post_id=p_post_id and viewer_key_hash=p_viewer_key_hash;
  return jsonb_build_object('recorded',true,'eligible',coalesce(v_eligible,false));
end;
$function$;

revoke all on function public.start_creator_view(uuid, text) from public, anon, authenticated;
drop function if exists public.start_creator_view(uuid, text);
drop function if exists private.record_creator_view_internal(uuid, text, integer);
drop function if exists private.start_creator_view_internal(uuid, text);
drop function if exists private.resolve_creator_view_identity(text);
drop table if exists private.creator_view_rate_limits;
drop table if exists private.creator_view_sessions;
drop table if exists private.creator_view_config;
revoke usage on schema private from anon;
