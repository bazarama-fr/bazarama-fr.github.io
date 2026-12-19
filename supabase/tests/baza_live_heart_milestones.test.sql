begin;
select plan(8);

select has_table('public', 'baza_live_heart_counters', 'sharded cumulative counter table exists');
select has_table('public', 'baza_live_heart_events', 'idempotency ledger exists');
select has_table('public', 'baza_live_heart_rate_limits', 'per-user rate limiter exists');

select ok(
  (select c.relrowsecurity from pg_class c where c.oid = 'public.baza_live_heart_counters'::regclass),
  'counter table has RLS enabled'
);
select ok(
  (select p.prosecdef from pg_proc p where p.oid = 'public.baza_send_live_heart(uuid,integer,uuid)'::regprocedure),
  'write RPC runs with definer privileges'
);
select ok(
  (select 'search_path=""' = any(p.proconfig) from pg_proc p where p.oid = 'public.baza_send_live_heart(uuid,integer,uuid)'::regprocedure),
  'write RPC pins an empty search_path'
);
select ok(
  not has_function_privilege('anon', 'public.baza_send_live_heart(uuid,integer,uuid)', 'EXECUTE'),
  'anonymous users cannot execute the heart write RPC'
);
select ok(
  has_function_privilege('authenticated', 'public.baza_send_live_heart(uuid,integer,uuid)', 'EXECUTE'),
  'authenticated users can execute the heart write RPC'
);

select * from finish();
rollback;
