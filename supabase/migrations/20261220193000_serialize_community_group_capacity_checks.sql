-- Serialize group capacity checks to prevent concurrent requests from bypassing limits.
-- Keeps existing business rules: max 10 owned groups and max 250 members per group.

create or replace function public.create_community_group(
  p_name text,
  p_description text,
  p_visibility text,
  p_invite_code text,
  p_nickname text
)
returns uuid
language plpgsql
security definer
set search_path to ''
as $function$
declare
  v_user uuid := auth.uid();
  v_group uuid;
  v_owned integer;
begin
  if v_user is null then raise exception 'Connecte-toi pour créer un groupe.'; end if;
  if char_length(btrim(coalesce(p_name,''))) not between 3 and 40 then
    raise exception 'Le nom doit contenir entre 3 et 40 caractères.';
  end if;
  if p_visibility not in ('public','private') then raise exception 'Type de groupe invalide.'; end if;
  if p_visibility='private' and char_length(coalesce(p_invite_code,''))<24 then
    raise exception 'Code privé invalide.';
  end if;
  perform pg_catalog.pg_advisory_xact_lock(
    pg_catalog.hashtextextended('community_group_owner:' || v_user::text, 0)
  );
  select count(*) into v_owned from public.community_groups where owner_id=v_user;
  if v_owned>=10 then raise exception 'Tu peux créer au maximum 10 groupes.'; end if;
  insert into public.community_groups(name,description,visibility,owner_id)
  values(btrim(p_name),left(coalesce(p_description,''),180),p_visibility,v_user)
  returning id into v_group;
  insert into public.community_group_members(group_id,user_id,nickname,role)
  values(v_group,v_user,left(btrim(coalesce(p_nickname,'Membre')),24),'owner');
  if p_visibility='private' then
    insert into private.community_group_invites(group_id,invite_code)
    values(v_group,p_invite_code);
  end if;
  return v_group;
end
$function$;

create or replace function public.join_community_group(
  p_group_id uuid,
  p_invite_code text,
  p_nickname text
)
returns boolean
language plpgsql
security definer
set search_path to ''
as $function$
declare
  v_user uuid := auth.uid();
  v_visibility text;
  v_expected_code text;
  v_count integer;
begin
  if v_user is null then raise exception 'Connecte-toi pour rejoindre un groupe.'; end if;
  select visibility into v_visibility from public.community_groups where id=p_group_id;
  if not found then raise exception 'Groupe introuvable.'; end if;
  if v_visibility='private' then
    select invite_code into v_expected_code from private.community_group_invites where group_id=p_group_id;
    if v_expected_code is null or p_invite_code is distinct from v_expected_code then
      raise exception 'Code d’invitation incorrect.';
    end if;
  end if;
  perform pg_catalog.pg_advisory_xact_lock(
    pg_catalog.hashtextextended('community_group_members:' || p_group_id::text, 0)
  );
  if not exists(select 1 from public.community_group_members where group_id=p_group_id and user_id=v_user) then
    select count(*) into v_count from public.community_group_members where group_id=p_group_id;
    if v_count>=250 then raise exception 'Ce groupe a atteint sa limite de 250 membres.'; end if;
  end if;
  insert into public.community_group_members(group_id,user_id,nickname,role)
  values(p_group_id,v_user,left(btrim(coalesce(p_nickname,'Membre')),24),'member')
  on conflict(group_id,user_id) do nothing;
  return true;
end
$function$;
