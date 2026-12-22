-- ============================================================================
-- Shorts Empire Studio — Phase 3A Master Supabase Schema (Idempotent)
-- Run ONCE in Supabase Dashboard -> SQL Editor.
-- Safe on both fresh databases AND databases that already ran episode_queue.sql.
--
-- Security / RLS Model:
--   Row Level Security (RLS) is ENABLED on all tables with ZERO anon policies.
--   Server-side runners (Local Antigravity Worker, GitHub Actions Fallback,
--   Cloudflare Pages Functions in Phase 3B/3C) authenticate using
--   SUPABASE_SERVICE_ROLE_KEY, which automatically bypasses RLS.
--   NEVER expose SUPABASE_SERVICE_ROLE_KEY or tokens to client browsers or Git.
-- ============================================================================

-- 1. EPISODE QUEUE (Shared FIFO + edit jobs + approval + SEO + compliance)
CREATE TABLE IF NOT EXISTS public.episode_queue (
  id                 BIGSERIAL PRIMARY KEY,
  job_type           TEXT NOT NULL DEFAULT 'create'
                       CHECK (job_type IN ('create', 'edit_episode')),
  target_job_id      TEXT,
  edit_instructions  TEXT,
  topic              TEXT NOT NULL,
  topic_slug         TEXT NOT NULL,
  niche              TEXT NOT NULL DEFAULT 'breaking_news',
  channel_id         BIGINT,
  status             TEXT NOT NULL DEFAULT 'pending'
                       CHECK (status IN (
                         'pending', 'claimed_local', 'claimed_gh',
                         'awaiting_approval', 'approved', 'scheduled',
                         'published', 'rejected', 'completed', 'failed'
                       )),
  source             TEXT NOT NULL DEFAULT 'local_cli'
                       CHECK (source IN ('telegram', 'github_cron', 'web_ui', 'local_cli')),
  runner_preference  TEXT NOT NULL DEFAULT 'auto'
                       CHECK (runner_preference IN ('auto', 'local', 'github')),
  claimed_by         TEXT,
  claimed_at         TIMESTAMPTZ,
  heartbeat_at       TIMESTAMPTZ,
  retry_count        INTEGER NOT NULL DEFAULT 0,
  runner_used        TEXT,
  job_id             TEXT,
  mp4_size_mb        DOUBLE PRECISION,
  duration_sec       DOUBLE PRECISION,
  cover_frame_url    TEXT,
  seo_json           JSONB,
  compliance_status  TEXT,
  compliance_json    JSONB,
  scheduled_for      TIMESTAMPTZ,
  completed_at       TIMESTAMPTZ,
  error_log          TEXT,
  created_at         TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Safe column upgrades if an earlier episode_queue table already existed
ALTER TABLE public.episode_queue ADD COLUMN IF NOT EXISTS job_type TEXT NOT NULL DEFAULT 'create';
ALTER TABLE public.episode_queue ADD COLUMN IF NOT EXISTS target_job_id TEXT;
ALTER TABLE public.episode_queue ADD COLUMN IF NOT EXISTS edit_instructions TEXT;
ALTER TABLE public.episode_queue ADD COLUMN IF NOT EXISTS topic_slug TEXT;
ALTER TABLE public.episode_queue ADD COLUMN IF NOT EXISTS channel_id BIGINT;
ALTER TABLE public.episode_queue ADD COLUMN IF NOT EXISTS runner_preference TEXT NOT NULL DEFAULT 'auto';
ALTER TABLE public.episode_queue ADD COLUMN IF NOT EXISTS retry_count INTEGER NOT NULL DEFAULT 0;
ALTER TABLE public.episode_queue ADD COLUMN IF NOT EXISTS cover_frame_url TEXT;
ALTER TABLE public.episode_queue ADD COLUMN IF NOT EXISTS seo_json JSONB;
ALTER TABLE public.episode_queue ADD COLUMN IF NOT EXISTS compliance_status TEXT;
ALTER TABLE public.episode_queue ADD COLUMN IF NOT EXISTS compliance_json JSONB;
ALTER TABLE public.episode_queue ADD COLUMN IF NOT EXISTS scheduled_for TIMESTAMPTZ;
ALTER TABLE public.episode_queue ADD COLUMN IF NOT EXISTS completed_at TIMESTAMPTZ;

-- Widen legacy CHECK constraints safely if migrating from Part 3 episode_queue.sql
DO $$
BEGIN
  IF EXISTS (
    SELECT 1 FROM pg_constraint
    WHERE conrelid = 'public.episode_queue'::regclass AND conname = 'episode_queue_status_check'
  ) THEN
    ALTER TABLE public.episode_queue DROP CONSTRAINT episode_queue_status_check;
  END IF;
  ALTER TABLE public.episode_queue
    ADD CONSTRAINT episode_queue_status_check CHECK (status IN (
      'pending', 'claimed_local', 'claimed_gh',
      'awaiting_approval', 'approved', 'scheduled',
      'published', 'rejected', 'completed', 'failed'
    ));

  IF EXISTS (
    SELECT 1 FROM pg_constraint
    WHERE conrelid = 'public.episode_queue'::regclass AND conname = 'episode_queue_source_check'
  ) THEN
    ALTER TABLE public.episode_queue DROP CONSTRAINT episode_queue_source_check;
  END IF;
  ALTER TABLE public.episode_queue
    ADD CONSTRAINT episode_queue_source_check CHECK (source IN (
      'telegram', 'github_cron', 'web_ui', 'local_cli', 'force_gh'
    ));

  IF EXISTS (
    SELECT 1 FROM pg_constraint
    WHERE conrelid = 'public.episode_queue'::regclass AND conname = 'episode_queue_runner_used_check'
  ) THEN
    ALTER TABLE public.episode_queue DROP CONSTRAINT episode_queue_runner_used_check;
  END IF;
END $$;

UPDATE public.episode_queue
SET topic_slug = LEFT(TRIM(BOTH '-' FROM REGEXP_REPLACE(LOWER(topic), '[^a-z0-9]+', '-', 'g')), 64)
WHERE topic_slug IS NULL OR topic_slug = '';

CREATE INDEX IF NOT EXISTS idx_eq_status_pref_created
  ON public.episode_queue (status, runner_preference, created_at ASC);
CREATE INDEX IF NOT EXISTS idx_eq_topic_slug
  ON public.episode_queue (topic_slug);
CREATE INDEX IF NOT EXISTS idx_eq_completed_at
  ON public.episode_queue (completed_at DESC)
  WHERE status IN ('awaiting_approval', 'approved', 'scheduled', 'published', 'completed');

-- 2. PIPELINE EVENTS (Drives live UI progress feed)
CREATE TABLE IF NOT EXISTS public.pipeline_events (
  id           BIGSERIAL PRIMARY KEY,
  queue_id     BIGINT REFERENCES public.episode_queue(id) ON DELETE SET NULL,
  job_id       TEXT,
  stage        TEXT NOT NULL
                 CHECK (stage IN (
                   'queued', 'research', 'policy_check', 'audio', 'coding_tsx',
                   'tsc_fix', 'rendering', 'qa', 'packaging', 'uploading', 'done', 'error'
                 )),
  progress_pct INTEGER NOT NULL DEFAULT 0
                 CHECK (progress_pct >= 0 AND progress_pct <= 100),
  message      TEXT NOT NULL DEFAULT '',
  created_at   TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_pe_queue_created
  ON public.pipeline_events (queue_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_pe_created
  ON public.pipeline_events (created_at DESC);

-- 3. CHANNELS (YouTube / Instagram OAuth storage — Phase 3B populates tokens)
CREATE TABLE IF NOT EXISTS public.channels (
  id                  BIGSERIAL PRIMARY KEY,
  platform            TEXT NOT NULL CHECK (platform IN ('youtube', 'instagram')),
  account_name        TEXT NOT NULL,
  external_id         TEXT NOT NULL DEFAULT '',
  access_token        TEXT,
  refresh_token       TEXT,
  token_expires_at    TIMESTAMPTZ,
  is_verified_app     BOOLEAN NOT NULL DEFAULT FALSE,
  auto_publish        BOOLEAN NOT NULL DEFAULT FALSE,
  auto_reply_comments BOOLEAN NOT NULL DEFAULT FALSE,
  default_niche       TEXT NOT NULL DEFAULT 'breaking_news',
  updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_channels_platform_ext
  ON public.channels (platform, external_id)
  WHERE external_id <> '';

-- 4. PUBLISHED VIDEOS (Analytics & ranking tracker)
CREATE TABLE IF NOT EXISTS public.published_videos (
  id                BIGSERIAL PRIMARY KEY,
  queue_id          BIGINT REFERENCES public.episode_queue(id) ON DELETE SET NULL,
  channel_id        BIGINT REFERENCES public.channels(id) ON DELETE SET NULL,
  platform          TEXT NOT NULL CHECK (platform IN ('youtube', 'instagram')),
  platform_video_id TEXT NOT NULL,
  title             TEXT NOT NULL DEFAULT '',
  url               TEXT NOT NULL DEFAULT '',
  privacy_status    TEXT NOT NULL DEFAULT 'private',
  views             BIGINT NOT NULL DEFAULT 0,
  likes             BIGINT NOT NULL DEFAULT 0,
  comments_count    BIGINT NOT NULL DEFAULT 0,
  rank_position     INTEGER,
  engagement_rate   DOUBLE PRECISION NOT NULL DEFAULT 0.0,
  published_at      TIMESTAMPTZ,
  last_synced_at    TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE (platform, platform_video_id)
);

CREATE INDEX IF NOT EXISTS idx_pv_channel_views
  ON public.published_videos (channel_id, views DESC);

-- 5. COMMENTS INBOX (Sentiment + AI draft replies + approval)
CREATE TABLE IF NOT EXISTS public.comments_inbox (
  id                  BIGSERIAL PRIMARY KEY,
  channel_id          BIGINT REFERENCES public.channels(id) ON DELETE SET NULL,
  platform_video_id   TEXT NOT NULL,
  platform_comment_id TEXT NOT NULL UNIQUE,
  author_name         TEXT NOT NULL DEFAULT '',
  comment_text        TEXT NOT NULL DEFAULT '',
  sentiment           TEXT NOT NULL DEFAULT 'neutral'
                        CHECK (sentiment IN ('positive', 'question', 'negative', 'spam', 'neutral')),
  ai_draft_reply      TEXT,
  reply_status        TEXT NOT NULL DEFAULT 'pending'
                        CHECK (reply_status IN ('pending', 'approved', 'replied', 'ignored')),
  replied_at          TIMESTAMPTZ,
  fetched_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_ci_status_fetched
  ON public.comments_inbox (reply_status, fetched_at DESC);

-- 6. CHAT HISTORY (Shared Telegram + Web UI conversation memory)
CREATE TABLE IF NOT EXISTS public.chat_history (
  id         BIGSERIAL PRIMARY KEY,
  source     TEXT NOT NULL CHECK (source IN ('telegram', 'web_ui')),
  role       TEXT NOT NULL CHECK (role IN ('user', 'assistant', 'tool')),
  content    TEXT NOT NULL DEFAULT '',
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_ch_source_created
  ON public.chat_history (source, created_at DESC);

-- 7. SYSTEM SETTINGS (Kill-switch, approval mode, YouTube quota, design notes)
CREATE TABLE IF NOT EXISTS public.system_settings (
  key        TEXT PRIMARY KEY,
  value_json JSONB NOT NULL,
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

INSERT INTO public.system_settings (key, value_json) VALUES
  ('automation_paused', 'false'::jsonb),
  ('approval_mode', '"approve_first"'::jsonb),
  ('yt_daily_quota_used', '0'::jsonb),
  ('yt_daily_quota_date', '""'::jsonb),
  ('custom_design_notes', '[]'::jsonb)
ON CONFLICT (key) DO NOTHING;

-- Enable RLS across all tables (service_role bypasses RLS automatically).
ALTER TABLE public.episode_queue ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.pipeline_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.channels ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.published_videos ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.comments_inbox ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.chat_history ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.system_settings ENABLE ROW LEVEL SECURITY;
