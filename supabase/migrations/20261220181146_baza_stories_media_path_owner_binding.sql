-- Bind every readable Story object to the user who owns its Story row.
-- Prevents a member from attaching another member's media path to their own Story.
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
      and s.user_id::text = (storage.foldername(storage.objects.name))[1]
      and s.expires_at > now()
  )
);
