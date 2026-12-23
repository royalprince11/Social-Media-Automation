---
name: vault-pack-curator
description: Format, verify, and index structured Telegram Media Vault story packs (1 header card + 8-10 verified photos + 3-4 clips, indexed by file_id in Supabase) for Shorts Empire.
---

# Vault Pack Curator

Use this skill when harvesting, curating, or inspecting story packs archived into the `Shorts Empire Media Vault` Telegram channel.

## Standard Story Pack Schema
Every curated pack posted to the Telegram Media Vault MUST contain:
1. **1 Header Card (text message):**
   - `PACK_ID` & `NICHE` tag (e.g., `#breaking_news`, `#finance_business`, `#cricket_sports`, `#tech_ai`, `#india_geopolitics`, `#science_mystery`, `#history_untold`)
   - `TITLE`: exact real news headline or story title (India-First score `>= 7/10`, zero ads/PR)
   - `SOURCE_CREATOR`: real publisher or YouTuber/channel name + URL (never generic placeholders)
   - `VISUAL_STYLE`: recommended niche world (`finance_policy`, `crime_noir`, `tech_ai`, `space_science`, `sports_culture`, `history_archive`)
   - `VERIFIED_FACTS`: 4-6 crisp bullet points with real numbers, dates, venues, and named quotes
   - `CREATED_AT_IST`: timestamp in `Asia/Kolkata`
2. **8-10 Verified High-Res Photos:**
   - Passed deduplication (URL + SHA-256 + 64-bit dHash) and watermark ban (`getty`, `shutterstock`, `alamy`, `istock`, `dreamstime`, `123rf`, `vecteezy`, etc.).
   - Passed Vision relevance check (`score >= 7/10` matching the exact entity/sport/topic).
   - Minimum `500x340` resolution; aspect ratio within `[0.35, 2.8]`.
   - Caption each photo with concise subject + source credit.
3. **3-4 Copyright-Safe B-Roll Clips (when available):**
   - Prefer Wikimedia, NASA, Internet Archive, or CC-BY YouTube segments (`<= 18 MB` MP4).
   - Skip gracefully with honest note if cloud IP bot-check blocks download.

## Supabase `file_id` Indexing
Record every uploaded Telegram asset's `file_id`, `file_unique_id`, `media_type` (`photo` | `video` | `document`), `pack_id`, `niche`, `caption`, and `source_url` in Supabase (e.g., vault index table / `_state/tg_vault_config.json` channel target) so cloud and local renderers can pull verified media via Bot API `getFile` without re-scraping.

## Safety & Hygiene Rules
- Never expose `TELEGRAM_BOT_TOKEN`, `SUPABASE_SERVICE_ROLE_KEY`, or channel secrets in pack captions or git commits.
- Keep `Shorts Empire Media Vault` strictly separate from the creator's private DM control chat (`TELEGRAM_CHAT_ID`).
