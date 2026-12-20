CREATE OR REPLACE FUNCTION public.baza_send_live_gift(
  p_live_session_id uuid,
  p_gift_code text,
  p_quantity integer,
  p_idempotency_key text
)
RETURNS jsonb
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path TO 'pg_catalog', 'public', 'auth'
AS $function$
DECLARE
  v_sender uuid := auth.uid();
  v_live public.vibe_live_sessions%rowtype;
  v_gift public.baza_gift_catalog%rowtype;
  v_wallet public.baza_wallets%rowtype;
  v_total_coins bigint;
  v_creator_cents bigint;
  v_gift_id uuid;
  v_existing public.baza_wallet_ledger%rowtype;
  v_existing_gift public.baza_live_gifts%rowtype;
BEGIN
  IF v_sender IS NULL THEN RAISE EXCEPTION 'Connexion requise.'; END IF;
  IF p_idempotency_key IS NULL OR p_idempotency_key !~* '^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$' THEN RAISE EXCEPTION 'Clé de transaction invalide.'; END IF;
  IF p_quantity IS NULL OR p_quantity < 1 OR p_quantity > 100 THEN RAISE EXCEPTION 'Quantité invalide.'; END IF;

  INSERT INTO public.baza_wallets(user_id) VALUES (v_sender) ON CONFLICT (user_id) DO NOTHING;
  SELECT * INTO v_wallet FROM public.baza_wallets WHERE user_id = v_sender FOR UPDATE;

  SELECT * INTO v_existing FROM public.baza_wallet_ledger WHERE idempotency_key = p_idempotency_key;
  IF FOUND THEN
    IF v_existing.user_id <> v_sender OR v_existing.entry_type <> 'gift_sent' OR v_existing.reference_id IS NULL THEN RAISE EXCEPTION 'Cette clé de transaction est déjà utilisée.'; END IF;
    SELECT * INTO v_existing_gift FROM public.baza_live_gifts WHERE id = v_existing.reference_id;
    IF NOT FOUND THEN RAISE EXCEPTION 'Transaction déjà traitée, reçu introuvable.'; END IF;
    RETURN jsonb_build_object('gift_id',v_existing_gift.id,'coins_spent',v_existing_gift.coins_spent,'gift_code',v_existing_gift.gift_code,'quantity',v_existing_gift.quantity,'replayed',true);
  END IF;

  SELECT * INTO v_live FROM public.vibe_live_sessions WHERE id = p_live_session_id AND status = 'live' FOR SHARE;
  IF NOT FOUND THEN RAISE EXCEPTION 'Ce direct est terminé ou introuvable.'; END IF;
  IF v_live.host_id = v_sender THEN RAISE EXCEPTION 'Le créateur ne peut pas s’envoyer de cadeau.'; END IF;
  SELECT * INTO v_gift FROM public.baza_gift_catalog WHERE code = p_gift_code AND active = true;
  IF NOT FOUND THEN RAISE EXCEPTION 'Cadeau indisponible.'; END IF;

  v_total_coins := v_gift.price_coins::bigint * p_quantity;
  v_creator_cents := v_gift.creator_share_cents::bigint * p_quantity;
  IF v_total_coins <= 0 OR v_creator_cents < 0 THEN RAISE EXCEPTION 'Configuration du cadeau invalide.'; END IF;
  IF v_wallet.coin_balance < v_total_coins THEN RAISE EXCEPTION 'Solde de pièces Baza insuffisant.'; END IF;

  UPDATE public.baza_wallets SET coin_balance=coin_balance-v_total_coins,updated_at=now() WHERE user_id=v_sender;
  INSERT INTO public.baza_wallets(user_id) VALUES (v_live.host_id) ON CONFLICT (user_id) DO NOTHING;
  UPDATE public.baza_wallets SET creator_earnings_cents=creator_earnings_cents+v_creator_cents,updated_at=now() WHERE user_id=v_live.host_id;

  INSERT INTO public.baza_live_gifts(live_session_id,sender_id,creator_id,gift_code,quantity,coins_spent,creator_earnings_cents)
  VALUES (p_live_session_id,v_sender,v_live.host_id,v_gift.code,p_quantity,v_total_coins,v_creator_cents)
  RETURNING id INTO v_gift_id;

  INSERT INTO public.baza_wallet_ledger(user_id,entry_type,coins_delta,reference_id,idempotency_key,description)
  VALUES (v_sender,'gift_sent',-v_total_coins,v_gift_id,p_idempotency_key,'Cadeau envoyé : '||v_gift.name);
  INSERT INTO public.baza_wallet_ledger(user_id,entry_type,earnings_cents_delta,reference_id,description)
  VALUES (v_live.host_id,'gift_received',v_creator_cents,v_gift_id,'Cadeau reçu : '||v_gift.name);

  RETURN jsonb_build_object('gift_id',v_gift_id,'coins_spent',v_total_coins,'gift_code',v_gift.code,'quantity',p_quantity,'replayed',false);
END;
$function$;

REVOKE ALL ON FUNCTION public.baza_send_live_gift(uuid,text,integer,text) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.baza_send_live_gift(uuid,text,integer,text) TO authenticated;