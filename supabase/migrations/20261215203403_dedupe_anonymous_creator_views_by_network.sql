-- Tighten anonymous deduplication: client-provided hashes are validated for
-- API compatibility but never influence the server-derived anonymous identity.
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
  from private.creator_view_config c where c.singleton = true;
  if v_salt is null then raise exception 'Configuration de mesure indisponible'; end if;
  v_headers := coalesce(nullif(current_setting('request.headers', true), '')::jsonb, '{}'::jsonb);
  v_user_agent := left(coalesce(v_headers ->> 'user-agent', 'unknown'), 256);
  if v_uid is null then
    v_ip := nullif(split_part(coalesce(v_headers ->> 'x-forwarded-for', ''), ',', 1), '')::inet;
    if v_ip is null then raise exception 'Adresse réseau du visiteur indisponible'; end if;
    client_ip := v_ip;
    ip_key_hash := encode(
      extensions.digest(convert_to(v_ip::text || '|' || encode(v_salt, 'hex'), 'UTF8'), 'sha256'),
      'hex'
    );
    -- The browser hash is deliberately excluded: changing localStorage cannot
    -- create another anonymous identity for the same IP/user-agent pair.
    viewer_key_hash := encode(
      extensions.digest(
        convert_to('anon|' || v_ip::text || '|' || v_user_agent || '|' || encode(v_salt, 'hex'), 'UTF8'),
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
