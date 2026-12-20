-- Restrict Story inserts to owner-owned paths, private media references and a maximum 24h lifetime.
drop policy if exists "users publish own stories" on public.social_stories;
create policy "users publish own stories"
on public.social_stories
for insert
to authenticated
with check (
  user_id = (select auth.uid())
  and (storage.foldername(media_path))[1] = (select auth.uid())::text
  and coalesce(media_url, '') = ''
  and expires_at > now()
  and expires_at <= now() + interval '24 hours'
);
