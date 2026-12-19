-- Run after applying 20261219000100_baza_live_heart_milestones.sql.
-- Plain PostgreSQL assertions; no pgTAP extension required.

do $checks$
begin
  if to_regclass('public.baza_live_heart_counters') is null then
    raise exception 'Missing table public.baza_live_heart_counters';
  end if;
  if to_regclass('public.baza_live_heart_events') is null then
    raise exception 'Missing table public.baza_live_heart_events';
  end if;
  if to_regclass('public.baza_live_heart_rate_limits') is null then
    raise exception 'Missing table public.baza_live_heart_rate_limits';
  end if;

  if exists (
    select 1 from pg_class c
    where c.oid in (
      'public.baza_live_heart_counters'::regclass,
      'public.baza_live_heart_events'::regclass,
      'public.baza_live_heart_rate_limits'::regclass
    ) and not c.relrowsecurity
  ) then
    raise exception 'RLS must be enabled on every internal heart table';
  end if;
  if not (select p.prosecdef from pg_proc p where p.oid='public.baza_send_live_heart(uuid,integer,uuid)'::regprocedure) then
    raise exception 'The heart write RPC must be SECURITY DEFINER';
  end if;
  if not (select 'search_path=""'=any(p.proconfig) from pg_proc p where p.oid='public.baza_send_live_heart(uuid,integer,uuid)'::regprocedure) then
    raise exception 'The heart write RPC must pin an empty search_path';
  end if;
  if has_function_privilege('anon','public.baza_send_live_heart(uuid,integer,uuid)','EXECUTE') then
    raise exception 'anon must not be able to execute the heart write RPC';
  end if;
  if not has_function_privilege('authenticated','public.baza_send_live_heart(uuid,integer,uuid)','EXECUTE') then
    raise exception 'authenticated must be able to execute the heart write RPC';
  end if;
  if not (select p.prosecdef from pg_proc p where p.oid='public.baza_get_live_heart_total(uuid)'::regprocedure) then
    raise exception 'The heart read RPC must run with definer privileges';
  end if;
  if not (select 'search_path=""'=any(p.proconfig) from pg_proc p where p.oid='public.baza_get_live_heart_total(uuid)'::regprocedure) then
    raise exception 'The heart read RPC must pin an empty search_path';
  end if;
  if has_function_privilege('anon','public.baza_get_live_heart_total(uuid)','EXECUTE') then
    raise exception 'anon must not be able to execute the heart read RPC';
  end if;
  if not has_function_privilege('authenticated','public.baza_get_live_heart_total(uuid)','EXECUTE') then
    raise exception 'authenticated must be able to execute the heart read RPC';
  end if;
  if has_table_privilege('anon','public.baza_live_heart_counters','SELECT')
     or has_table_privilege('authenticated','public.baza_live_heart_counters','SELECT') then
    raise exception 'Client roles must not read internal heart counters directly';
  end if;
end
$checks$;

select 'Baza Vibe live heart security checks passed' as result;
