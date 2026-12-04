-- Run this in Supabase SQL Editor to enable 24/7 Cloud Brain & Approval Queue Sync
create table if not exists public.watchlist_channels (
  handle text primary key,
  channel_id text,
  niche text not null,
  display_name text,
  median_views bigint default 0,
  last_scanned_at timestamptz default now()
);

create table if not exists public.viral_outliers (
  video_id text primary key,
  channel_handle text not null,
  niche text not null,
  title text not null,
  url text not null,
  published_at text,
  views bigint default 0,
  median_views bigint default 0,
  outlier_score double precision default 1.0,
  views_per_hour double precision default 0.0,
  created_at timestamptz default now()
);

create table if not exists public.niche_playbooks (
  niche text primary key,
  winning_hooks jsonb default '[]'::jsonb,
  viral_angles jsonb default '[]'::jsonb,
  recommended_style text default 'aevy_doc',
  avoid_patterns jsonb default '[]'::jsonb,
  top_ideas jsonb default '[]'::jsonb,
  updated_at timestamptz default now()
);

create table if not exists public.scheduled_posts (
  id bigserial primary key,
  niche text not null,
  topic text not null,
  style text default 'aevy_doc',
  mode text default 'scheduled',
  scheduled_for_ist text not null,
  video_path text,
  script_json jsonb default '{}'::jsonb,
  feedback_log jsonb default '[]'::jsonb,
  version integer default 1,
  status text default 'pending_approval',
  tg_message_id bigint default 0,
  reminder_sent boolean default false,
  created_at timestamptz default now(),
  updated_at timestamptz default now()
);

create table if not exists public.produced_videos (
  id bigserial primary key,
  niche text not null,
  topic text not null,
  style text,
  video_path text,
  status text default 'rendered',
  created_at timestamptz default now()
);
