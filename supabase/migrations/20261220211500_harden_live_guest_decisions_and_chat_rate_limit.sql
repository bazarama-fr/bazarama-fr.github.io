CREATE OR REPLACE FUNCTION public.baza_decide_live_guest_request(
  p_request_id uuid,
  p_decision text
)
RETURNS uuid
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $function$
DECLARE
  v_user uuid := auth.uid();
  v_req public.baza_live_guest_requests%rowtype;
  v_host uuid;
  v_accepted_count integer;
BEGIN
  IF v_user IS NULL THEN RAISE EXCEPTION 'Connexion requise.'; END IF;
  IF p_decision IS NULL OR p_decision NOT IN ('accepted','rejected') THEN RAISE EXCEPTION 'Décision invalide.'; END IF;
  SELECT * INTO v_req FROM public.baza_live_guest_requests WHERE id=p_request_id FOR UPDATE;
  IF NOT FOUND THEN RAISE EXCEPTION 'Demande introuvable.'; END IF;
  IF v_req.status <> 'pending' THEN RAISE EXCEPTION 'Cette demande a déjà été traitée.'; END IF;
  SELECT host_id INTO v_host FROM public.vibe_live_sessions
  WHERE id=v_req.live_session_id AND status='live' FOR UPDATE;
  IF v_host IS DISTINCT FROM v_user THEN RAISE EXCEPTION 'Seul le créateur peut traiter cette demande.'; END IF;
  IF p_decision='accepted' THEN
    SELECT count(*) INTO v_accepted_count FROM public.baza_live_guest_requests
    WHERE live_session_id=v_req.live_session_id AND status='accepted';
    IF v_accepted_count >= 5 THEN RAISE EXCEPTION 'Les six places vidéo sont déjà occupées (hôte compris).'; END IF;
  END IF;
  UPDATE public.baza_live_guest_requests SET status=p_decision,decided_at=pg_catalog.now()
  WHERE id=p_request_id AND status='pending';
  IF NOT FOUND THEN RAISE EXCEPTION 'Cette demande a déjà été traitée.'; END IF;
  RETURN p_request_id;
END;
$function$;
ALTER FUNCTION public.baza_decide_live_guest(uuid,boolean) SET search_path = '';
CREATE OR REPLACE FUNCTION public.baza_send_live_chat_message(
  p_live_session_id uuid,p_body text
)
RETURNS public.baza_live_chat_messages
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $function$
DECLARE
  v_user uuid := auth.uid();
  v_live public.vibe_live_sessions%rowtype;
  v_message public.baza_live_chat_messages%rowtype;
  v_text text := pg_catalog.btrim(COALESCE(p_body,''));
  v_recent_count integer;
BEGIN
  IF v_user IS NULL THEN RAISE EXCEPTION 'Connexion requise.'; END IF;
  IF pg_catalog.char_length(v_text)<1 OR pg_catalog.char_length(v_text)>300 THEN RAISE EXCEPTION 'Le message doit contenir entre 1 et 300 caractères.'; END IF;
  SELECT * INTO v_live FROM public.vibe_live_sessions WHERE id=p_live_session_id AND status='live';
  IF NOT FOUND THEN RAISE EXCEPTION 'Ce direct est terminé ou introuvable.'; END IF;
  PERFORM pg_catalog.pg_advisory_xact_lock(pg_catalog.hashtextextended('baza_live_chat:'||p_live_session_id::text||':'||v_user::text,0));
  SELECT count(*) INTO v_recent_count FROM public.baza_live_chat_messages
  WHERE live_session_id=p_live_session_id AND user_id=v_user
    AND created_at>pg_catalog.now()-interval '800 milliseconds';
  IF v_recent_count>0 THEN RAISE EXCEPTION 'Tu envoies les messages trop rapidement. Réessaie dans un instant.'; END IF;
  INSERT INTO public.baza_live_chat_messages(live_session_id,user_id,body)
  VALUES(p_live_session_id,v_user,v_text) RETURNING * INTO v_message;
  RETURN v_message;
END;
$function$;
CREATE INDEX IF NOT EXISTS baza_live_chat_user_session_created_idx
ON public.baza_live_chat_messages(user_id,live_session_id,created_at DESC);