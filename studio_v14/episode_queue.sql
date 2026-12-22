-- Shared Supabase FIFO queue for Hybrid 24/7 Automation
-- (Local Antigravity Worker + GitHub Actions Mini Coder-Agent Fallback)
-- Run ONCE in Supabase SQL Editor: https://supabase.com/dashboard -> SQL Editor

CREATE TABLE IF NOT EXISTS public.episode_queue (
  id             BIGSERIAL PRIMARY KEY,
  topic          TEXT NOT NULL,
  topic_slug     TEXT NOT NULL,
  niche          TEXT NOT NULL DEFAULT 'breaking_news',
  status         TEXT NOT NULL DEFAULT 'pending'
                   CHECK (status IN ('pending', 'claimed_local', 'claimed_gh', 'completed', 'failed')),
  source         TEXT NOT NULL DEFAULT 'local_cli'
                   CHECK (source IN ('telegram', 'github_cron', 'local_cli', 'force_gh')),
  force_gh       BOOLEAN NOT NULL DEFAULT FALSE,
  claimed_by     TEXT,
  claimed_at     TIMESTAMPTZ,
  heartbeat_at   TIMESTAMPTZ,
  created_at     TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  completed_at   TIMESTAMPTZ,
  runner_used    TEXT
                   CHECK (runner_used IS NULL OR runner_used IN ('antigravity_local', 'github_mini_agent')),
  job_id         TEXT,
  mp4_size_mb    DOUBLE PRECISION,
  duration_sec   DOUBLE PRECISION,
  error_log      TEXT
);

CREATE INDEX IF NOT EXISTS idx_episode_queue_status_created
  ON public.episode_queue (status, force_gh DESC, created_at ASC);

CREATE INDEX IF NOT EXISTS idx_episode_queue_topic_slug
  ON public.episode_queue (topic_slug);

CREATE INDEX IF NOT EXISTS idx_episode_queue_completed_at
  ON public.episode_queue (completed_at DESC)
  WHERE status = 'completed';

-- Lock down direct anon access; service_role key (Cloudflare + Worker + GH Actions) bypasses RLS.
ALTER TABLE public.episode_queue ENABLE ROW LEVEL SECURITY;
