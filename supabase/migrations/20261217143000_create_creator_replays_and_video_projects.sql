create table if not exists public.creator_replays (
  id uuid primary key default gen_random_uuid(),
  owner_id uuid not null references auth.users(id) on delete cascade,
  live_session_id uuid references public.vibe_live_sessions(id) on delete set null,
  title text not null default 'Nouveau replay' check (char_length(title) <= 120),
  description text not null default '' check (char_length(description) <= 2000),
  status text not null default 'awaiting_recording' check (status in ('awaiting_recording','recording','processing','ready','failed','deleted')),
  storage_path text,
  thumbnail_path text,
  mime_type text,
  file_size_bytes bigint check (file_size_bytes is null or file_size_bytes >= 0),
  duration_seconds integer check (duration_seconds is null or duration_seconds >= 0),
  visibility text not null default 'private' check (visibility in ('private','unlisted','public')),
  published_post_id uuid references public.social_posts(id) on delete set null,
  error_message text check (error_message is null or char_length(error_message) <= 1000),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  completed_at timestamptz,
  deleted_at timestamptz
);
create index if not exists creator_replays_owner_created_idx on public.creator_replays(owner_id, created_at desc);
create index if not exists creator_replays_live_session_idx on public.creator_replays(live_session_id) where live_session_id is not null;
create index if not exists creator_replays_status_idx on public.creator_replays(status, updated_at desc);
alter table public.creator_replays enable row level security;
create policy "Creators read own replays" on public.creator_replays for select to authenticated using ((select auth.uid()) = owner_id);
create policy "Creators create own replays" on public.creator_replays for insert to authenticated with check ((select auth.uid()) = owner_id);
create policy "Creators update own replays" on public.creator_replays for update to authenticated using ((select auth.uid()) = owner_id) with check ((select auth.uid()) = owner_id);
create policy "Creators delete own replays" on public.creator_replays for delete to authenticated using ((select auth.uid()) = owner_id);

create table if not exists public.creator_video_projects (
  id uuid primary key default gen_random_uuid(),
  owner_id uuid not null references auth.users(id) on delete cascade,
  title text not null default 'Nouveau projet' check (char_length(title) <= 120),
  description text not null default '' check (char_length(description) <= 2000),
  schema_version integer not null default 1 check (schema_version > 0),
  project_data jsonb not null default '{"tracks":[],"clips":[],"settings":{"aspectRatio":"9:16"}}'::jsonb,
  status text not null default 'draft' check (status in ('draft','rendering','ready','failed','archived')),
  export_storage_path text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
create index if not exists creator_video_projects_owner_updated_idx on public.creator_video_projects(owner_id, updated_at desc);
alter table public.creator_video_projects enable row level security;
create policy "Creators read own video projects" on public.creator_video_projects for select to authenticated using ((select auth.uid()) = owner_id);
create policy "Creators create own video projects" on public.creator_video_projects for insert to authenticated with check ((select auth.uid()) = owner_id);
create policy "Creators update own video projects" on public.creator_video_projects for update to authenticated using ((select auth.uid()) = owner_id) with check ((select auth.uid()) = owner_id);
create policy "Creators delete own video projects" on public.creator_video_projects for delete to authenticated using ((select auth.uid()) = owner_id);
