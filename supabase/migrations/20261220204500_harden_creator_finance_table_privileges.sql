REVOKE ALL PRIVILEGES ON TABLE public.creator_earnings FROM anon, authenticated, service_role;
REVOKE ALL PRIVILEGES ON TABLE public.creator_payout_requests FROM anon, authenticated, service_role;
GRANT SELECT ON TABLE public.creator_earnings TO authenticated;
GRANT SELECT ON TABLE public.creator_payout_requests TO authenticated;