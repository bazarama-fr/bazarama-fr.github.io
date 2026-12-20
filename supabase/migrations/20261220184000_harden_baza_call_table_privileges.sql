-- Restrict BAZA CALL table access to the operations used by the browser and Push worker.
-- Row ownership remains enforced by the existing RLS policies.
revoke all privileges on table public.baza_calls from anon, authenticated, service_role;
revoke all privileges on table public.baza_call_signals from anon, authenticated, service_role;

grant select, insert on table public.baza_calls to authenticated;
grant select on table public.baza_calls to service_role;
-- Call participants may update call lifecycle fields only; participant and conversation
-- identity fields remain immutable to browser clients.
grant update (status, answered_at, ended_at) on table public.baza_calls to authenticated;

grant select, insert on table public.baza_call_signals to authenticated;
grant select, insert, delete on table public.baza_call_signals to service_role;
