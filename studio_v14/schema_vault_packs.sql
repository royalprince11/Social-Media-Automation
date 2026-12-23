-- Idempotent Supabase migration for structured Telegram Media Vault Video Packs (Step 6)
-- Run in Supabase SQL Editor if not already applied. RLS is enabled; service role bypasses RLS.

CREATE TABLE IF NOT EXISTS public.vault_packs (
  id BIGSERIAL PRIMARY KEY,
  pack_code TEXT NOT NULL UNIQUE,
  topic TEXT NOT NULL,
  niche TEXT NOT NULL DEFAULT 'breaking_disaster',
  india_score INTEGER NOT NULL DEFAULT 0 CHECK (india_score >= 0 AND india_score <= 10),
  source_creator TEXT NOT NULL DEFAULT '',
  video_style TEXT NOT NULL DEFAULT 'breaking_disaster',
  facts_json JSONB NOT NULL DEFAULT '[]'::jsonb,
  photos_json JSONB NOT NULL DEFAULT '[]'::jsonb,
  clips_json JSONB NOT NULL DEFAULT '[]'::jsonb,
  vault_chat_id TEXT NOT NULL DEFAULT '',
  header_message_id BIGINT,
  status TEXT NOT NULL DEFAULT 'ready' CHECK (status IN ('ready', 'used', 'archived')),
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_vault_packs_status_niche
  ON public.vault_packs (status, niche, created_at DESC);

ALTER TABLE public.vault_packs ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS vault_packs_service_role_all ON public.vault_packs;
CREATE POLICY vault_packs_service_role_all
  ON public.vault_packs
  FOR ALL
  USING (auth.role() = 'service_role')
  WITH CHECK (auth.role() = 'service_role');
