-- BAZA STORIES: isolate Story media from the public social-media bucket.
-- The social_stories RLS policy remains the source of truth for who may read each Story.
insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values (
  'social-stories',
  'social-stories',
  false,
  52428800,
  array['image/jpeg','image/png','image/webp','video/mp4','video/webm']
)
on conflict (id) do update
set public = false,
    file_size_limit = excluded.file_size_limit,
    allowed_mime_types = excluded.allowed_mime_types;

drop policy if exists "story media owner upload" on storage.objects;
create policy "story media owner upload"
on storage.objects
for insert
to authenticated
with check (
  bucket_id = 'social-stories'
  and (storage.foldername(name))[1] = (select auth.uid())::text
);

drop policy if exists "story media authorized read" on storage.objects;
create policy "story media authorized read"
on storage.objects
for select
to authenticated
using (
  bucket_id = 'social-stories'
  and exists (
    select 1
    from public.social_stories s
    where s.media_path = storage.objects.name
      and s.expires_at > now()
  )
);

drop policy if exists "story media owner delete" on storage.objects;
create policy "story media owner delete"
on storage.objects
for delete
to authenticated
using (
  bucket_id = 'social-stories'
  and (storage.foldername(name))[1] = (select auth.uid())::text
);
