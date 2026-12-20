CREATE OR REPLACE FUNCTION public.admin_broadcast_notification(
  p_title text,
  p_body text DEFAULT ''::text,
  p_kind text DEFAULT 'info'::text,
  p_target_url text DEFAULT NULL::text,
  p_recipient_email text DEFAULT NULL::text
)
RETURNS integer
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $function$
DECLARE
  v_count integer := 0;
  v_recipient uuid;
  v_title text := pg_catalog.btrim(pg_catalog.coalesce(p_title, ''));
  v_body text := pg_catalog.coalesce(p_body, '');
  v_kind text := pg_catalog.coalesce(p_kind, '');
  v_target_url text := NULLIF(pg_catalog.btrim(p_target_url), '');
  v_email text := NULLIF(pg_catalog.btrim(p_recipient_email), '');
BEGIN
  IF auth.uid() IS DISTINCT FROM '70849ff8-585c-4017-8a5f-c7fa0caf23cb'::uuid THEN
    RAISE EXCEPTION 'Accès administrateur refusé';
  END IF;

  IF pg_catalog.length(v_title) < 1 OR pg_catalog.length(v_title) > 160 THEN
    RAISE EXCEPTION 'Titre invalide';
  END IF;
  IF pg_catalog.length(v_body) > 1000 THEN
    RAISE EXCEPTION 'Message trop long';
  END IF;
  IF v_kind NOT IN ('info','event','community','account') THEN
    RAISE EXCEPTION 'Type de notification invalide';
  END IF;

  IF v_email IS NOT NULL THEN
    SELECT u.id INTO v_recipient
    FROM auth.users AS u
    WHERE pg_catalog.lower(u.email) = pg_catalog.lower(v_email)
      AND u.deleted_at IS NULL
    LIMIT 1;

    IF v_recipient IS NULL THEN
      RAISE EXCEPTION 'Aucun membre trouvé avec cette adresse e-mail';
    END IF;

    INSERT INTO public.user_notifications(user_id,title,body,kind,target_url)
    VALUES (v_recipient,v_title,v_body,v_kind,v_target_url);
    RETURN 1;
  END IF;

  INSERT INTO public.user_notifications(user_id,title,body,kind,target_url)
  SELECT u.id,v_title,v_body,v_kind,v_target_url
  FROM auth.users AS u
  WHERE u.deleted_at IS NULL;

  GET DIAGNOSTICS v_count = ROW_COUNT;
  RETURN v_count;
END;
$function$;

ALTER FUNCTION public.baza_send_live_gift(uuid,text,integer) SET search_path = '';