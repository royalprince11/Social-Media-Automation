# Build Episode Playbook (Standard Operating Procedure)

Self-contained end-to-end checklist for any fresh agent building a bespoke 9:16 Short/Reel (`1080×1920`, `30fps`, `<= 58.0s`, **100% zero-cost** — never use Sarvam, ElevenLabs, Pexels, Pixabay, or Firecrawl).

---

## Step 1 — Pre-Flight & Anti-Repetition Check
1. Read `studio_v14/EPISODE_DESIGN_RULES.md` and `studio_v14/recent_styles.json`.
2. Pick **1 fresh topic** via `python -m boardroom_engine.trends_radar` (check no repeats against recent `boardroom_output/ed_*`).
3. Choose the matching **`niche_world`** (`finance_policy`, `crime_noir`, `tech_ai`, `space_science`, `sports_culture`, `history_archive`) and pick a **different `opening_hook_prop` and 3D primitive mix** from the top entry in `recent_styles.json`.

## Step 2 — 5-Agent Disjoint Research (`winner_bundle.json`)
1. Run `run_boardroom_session(topic, niche=..., research_only=True, verify_media_downloads=False)` (uses `A1_archival`, `A2_breaking`, `A3_narrative`, `A4_data_geo`, `A5_verifier` with **exclusive scraper ownership**, single `shared_harvest.json`, `max_inflight=1` per free-tier provider, `18s` timeout, circuit breaker).
2. Read `boardroom_output/<job_id>/winner_bundle.json` and `shared_harvest.json`. Confirm:
   - `0` duplicate scrapes in `scrape_invocations`,
   - `0` off-topic articles kept (`A5_verifier` relevance `< 2` dropped),
   - Every stat, quote, date, and name is verified in scraped text.

## Step 3 — Real Photos & Verified `rembg` Cutouts
1. Gather **real high-res subject portraits & scene photos** into `engines/remotion_studio/public/episodes/<slug>/` (Wikimedia Commons, Wikipedia `pageimages`, NASA, Openverse, verified news `og:image`).
2. Visually inspect **every single photo** with `read_file`. Delete thumbnails, text-baked banners, `SPECIMEN` notes, watermarks, or off-topic shots.
3. Run `boardroom_engine.cutout_helper.generate_subject_cutout(..., model_name="u2net")` ONLY on crisp portraits. Visually inspect every cutout PNG with `read_file` — discard immediately if limbs/hair/edges are erased!

## Step 4 — Pure `1.00x` `Puck` Audio & Readable Captions
1. Write **10–12 flowing conversational Hindi beats** (~140–158 words -> naturally `44–53s`, hard max `58.0s`):
   - `tts_devanagari`: assert **0 `[A-Za-z]` and 0 `[0-9]`** (spaced acronyms like `यू पी आई`, `पी एम`, `ए आई`).
   - `caption_text`: readable Hindi/Hinglish with **joined acronyms** (`यूपीआई`, `पीएम`, `एआई`) and **Arabic digits** (`12`, `2026`, `25.47`, `138`)!
2. Call `v2_studio.voice_engine.synthesize_v2_audio(..., pace=1.0, voice_name="Puck")` (never send `systemInstruction` or English style directions; keep `1.00x` `atempo`, single smooth `ratio=2.2` sidechain, `-14 LUFS`, `1.15s` BGM exhale tail).
3. Save `timings.json` inside both `boardroom_output/<job_id>/` and `engines/remotion_studio/src/episodes/<slug>/`.

## Step 5 — Bespoke Mixed-Media + Real 3D TSX Episode
1. Create `engines/remotion_studio/src/episodes/<slug>/` (`theme.ts`, `BeatsPart1.tsx`, `BeatsPart2.tsx`, `Episode.tsx`) and register `<Composition id="..." />` in `src/Root.tsx`.
2. Enforce rules from `EPISODE_DESIGN_RULES.md`:
   - **Real 3D Duration Quota + `PRIMITIVE_3D_BAN` (Phase 3.1):** For `tech_ai`, `science_mystery`, `history_untold`, `india_stories` (engineering/explainer), and `evergreen_bank` topics, **40–50% of total video duration** MUST be **REAL animated 3D** (NOT 15%!). Static/flat AI images (e.g. `VISUAL METAPHOR · 3D`) **NEVER** count toward the 3D quota.
   - **Hard `PRIMITIVE_3D_BAN`:** NEVER ship bare colored `RoundedBox` plates + floating spheres/dots or empty boxes + torus rings. Every 3D beat MUST use one of these tiers:
     1. **Blender 5.3 EEVEE** (`resolve_blender_binary()`, studio HDRI `assets/3d_library/hdri/studio.hdr` fallback `v3_output/hdri_cache/studio_small_09_1k.hdr`) rendering **real GLB models** (`scripts/fetch_3d_asset.py` / `v3_studio/glb_asset_fetcher.py`) or rich `v3_studio/blender_diorama_v11.py` / `blender_scene_coder_v11.py` scenes with PBR materials, contact shadows, and **active camera orbit/dolly/zoom**.
     2. **Remotion R3F/Three.js** with loaded GLB meshes or `studio_kit` data rigs (`BarChart3D`, `RealGlobeArc`, `VerticalCrossSection`, `WaffleGrid3D`).
     3. **High-res 3D isometric/cutaway keyframe + `v3_studio/depth3d_engine.py` parallax** (`models_cache/depth_anything_v2_small`) with animated glowing flow paths, arrows, particles, and callout pins (or `external_kits/claude-animation-skills/skills/zach-d-films/` / `vox/`).
   - **9:16 Framing, Motion & Typography:** 3D hero + lit studio floor MUST fill **>= 65–75%** of the `1080×1920` vertical frame (NO `>30%` dead black void at bottom!). Every 2D photo card must have live motion (Ken Burns zoom/pan, highlight sweep, or stamp pop — zero frozen stills). **Ban raw Unicode flag emojis** (e.g. `🇮🇳`, which breaks into `IN` in headless Chrome) — use inline SVG flags or pill badges (`INDIA`). Minimum 3D callout font size **`>= 26px`** at `1080×1920`.
   - **Causal Storytelling Pacing:** Stop stat-dumping! For explainer/evergreen topics, spend **>= 50% of runtime** on step-by-step `"kaise aur kyun?"` causal storytelling (*Professor of How* / *FactTechz* style, micro-cliffhangers every 6–8s); cap rapid-fire stat cards. Keep `trim_voice_pauses.py --keep 0.14` (`120–180ms` micro-breaths).
   - For `breaking_news`, `india_geopolitics`, and `finance_business`, keep real verified photos/newspaper evidence paired with 3D data charts/maps where they add clarity.
   - Zero SaaS boxes, zero dev/QA text on screen, scrim behind small text over bright photos.
   - Reuse `EditorialDeskKit.tsx`, `EditorialTextures.tsx` (narrow-band grain), `RealGlobeArc.tsx` (Survey of India outline), and `ThreeEditorialScenes.tsx` (or new topic-specific 3D objects).
   - Strict safe bands: Top `0–160px`, Stage `176–1496px`, Captions `1520–1780px`.
   - Every beat opens **already alive (`opacity: 1`, mid-motion)**.

## Step 6 — Compile, Render & Dual-Frame Visual QA
1. Run `npx --no-install tsc --noEmit` in `engines/remotion_studio` until exit `0`.
2. Render `1080×1920`, `30fps`, `h264`, `yuv420p`, `--crf=22`, `--concurrency=1`; mux `v2_master_mix.wav` with `ffmpeg` (`-c:v copy -c:a aac -b:a 192k -shortest -movflags +faststart`).
3. Confirm file size **`< 50 MB`** and duration **`<= 58.0s`**.
4. Extract **`start+5f` AND `mid-beat`** JPGs for every key beat via `ffmpeg` and visually inspect ALL of them with `read_file`.
5. Run **1 auto-fix pass** if any blank opening frame, overlap, clipping, low legibility, crossed string, or dev text appears; re-compile, re-render, and re-verify fixed frames.

## Step 7 — Ship & Record Memory
1. Write verbatim `boardroom_output/<job_id>/sources_used.txt` (including rejected assets & every photo/data URL).
2. Update `studio_v14/recent_styles.json` (prepend episode, keep last 5).
3. Write truthful `audit_bundle.json` and sync via `boardroom_engine.cloud_sync.sync_audit_bundle(...)`.
4. **Single-Authoritative Shipping (No Duplicate Vault Uploads!):** When running under `local_hybrid_worker.py`, finish by finalizing `episode_queue` (`job_queue.py complete ...`) and **LET `local_hybrid_worker.py`'s `execute_one_job` run `ship_temp_video_and_buttons` ONCE** (uploads to `rendered-videos`, archives once to Vault under atomic DB lock, delivers video + Boss QA card). Do NOT manually invoke `send_telegram_video` or `--ship-meta` during a worker-orchestrated run (use `--ship-meta` ONLY for manual rescue runs).
