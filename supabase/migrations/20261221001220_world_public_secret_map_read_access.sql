
-- Public map reads only; collection rows remain private to each authenticated user.
drop policy if exists "Public can read active World secret spawns" on public.baza_world_secret_spawns;
create policy "Public can read active World secret spawns" on public.baza_world_secret_spawns for select to anon, authenticated using (active = true);
drop policy if exists "Public can read active World secret catalog" on public.baza_world_secrets;
create policy "Public can read active World secret catalog" on public.baza_world_secrets for select to anon, authenticated using (status='active' and (starts_at is null or starts_at<=now()) and (ends_at is null or ends_at>now()));
grant select on public.baza_world_secret_spawns to anon, authenticated;
grant select on public.baza_world_secrets to anon, authenticated;
