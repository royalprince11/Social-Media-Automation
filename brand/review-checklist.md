# Review Checklist — Pre-Ship Visual & Editorial QA

Run EVERY check before finalizing `episode_queue` or sending an approval card.

## 1. 3-Second Mute Test
- Watch extracted `start+5f` and `mid-beat` frames **without audio**: can a viewer instantly tell what the hero object, conflict, and stakes are inside 3 seconds?
- If a frame looks empty, confusing, cluttered, or has text overlapping faces/subtitles -> fix that beat before shipping.

## 2. Indian Subject Accuracy & Real Media Mix (V2.1)
- **Real media check:** Are at least **~45–50%** of beats real verified photos/clips (not AI-generated)? Are there **no more than 2 consecutive AI stills**?
- **Contrast & flash check:** Does the video alternate crisp cream newspaper-cutout/flash beats with dark charcoal beats (instead of one dim dark room)?
- **Public figure check:** Do quoted public figures (CEOs, ministers, cricketers) show **real verified photos** (with subtle credit) instead of plain letter/monogram avatars like `SN`?
- **STRICT:** Never use random foreign/Western stock photos for Indian people, cricketers, politicians, cities, currency, banks, trains, or events.
- Visually inspect EVERY photo, `rembg` cutout, and generated `fetch_3d_still.py` PNG via `read_file`.
- Reject watermarked stock agencies, distorted hands/faces, garbled AI text, or mismatched hardware (e.g., classical server racks for quantum topics).

## 3. Numbers, Dates & Symbols
- Verify `$` symbols and numbers stay intact everywhere (`$1.17B`, NEVER stripped to `1.17B`; `₹`, `%`, crore/lakh accurate to verified scraped sources).
- Verify peak-to-trough chart deltas and labels mathematically match the script.
- Confirm current IST year/date lock (no hallucinated `2024`/`2025` unless quoting verified historical events).

## 4. Script, AI-Tells & 3D Explainer Check (Phase 3)
- **Zero bot feel:** Reject scripts opening with `"Dekhiye"`, `"Namaskar"`, `"Aaj hum baat karenge"`, `"Kya aap jaante hain..."`, or padded with `"Toh dosto"`, `"Not X. Y."` contrast reveals, `"No X, no Y, no Z."` negation lists, rhetorical `"The result? ..."`, colon reveals, reflexive threes, or flat textbook sentences (see `.agents/skills/copywriting/references/ai-tells.md`).
- **Voice pacing:** Confirm varied sentence lengths (4-word punches + 12-word explanations) and `trim_voice_pauses.py --keep 0.14` (`~120–180ms` micro-breaths).
- **Real 3D/explainer share:** For `science_mystery`, `tech_ai`, `history_untold`, `india_stories`, and `evergreen_bank`, target **40–50%** clean real 3D/explainer beats (Blender 5.3 EEVEE / `ExplainerKit3D` / `ThreeStudioRig` / `R3F3DStage` / `maplibre-gl` / `zach-d-films`). Keep breaking news, geopolitics, and finance anchored in verified photos & evidence cards.

## 5. Public Caption & Metadata Hygiene
- Zero internal debug/log text in YouTube description, Instagram caption, or Telegram preview card: strip `=== VERIFIED...`, `DATE_IST`, `5-Agent`, `0 duplicate scrapes`, `NICHE:`, `JOB_ID:`, `VISION_QA:`.
- Format sources as a single clean line of publisher names (e.g., `Sources: RBI, PIB, The Indian Express`).
- Zero duplicate hashtags and zero fake `@GoI_MeitY` tweets or placeholder analyst names.

## 6. Boss QA Gate & Visual Benchmarking (Fail-Closed — `scripts/qa_gate.py`)
Run:
```bash
python scripts/qa_gate.py --mp4 "<final.mp4>" --tsx "<episode.tsx>" --voice-sec <sec> --sources "<sources_used.txt>" --dossier "<chapter_dossier.md>" --audit "<audit_bundle.json>" --niche "<niche>" --report-out "<job_dir>/qa_gate_report.json"
```
Saves `qa_gate_report.json` + compact Boss QA summary inside `episode_queue.compliance_json` (`boss_qa_score`, `subscores`, `critical_defects`, `warnings`, `fix_instructions`, `benchmark_refs`, `verdict`).
- **Hard threshold:** `boss_qa_score >= boss_qa_min_score` (default `85` in `system_settings`) AND **`0` critical defects** AND **`compliance_status == "PASS"`**.
- **Objective FFmpeg/FFprobe checks:** `1080x1920`, valid FPS (`24–60`), audio/video streams, dead silence (`>= 2.0s`), audio clipping/near-silent check, mid black frames, mandatory outro tail, non-black end, no long frozen tail.
- **Fact cross-check:** Numbers, currency (`$`/`₹`), percentages, and dates must match `sources_used.txt` / `chapter_dossier.md` / `audit_bundle.json` (unsupported claims = `critical_defect`).
- **Visual benchmarking:** Compares sampled frames against up to 2–3 cached Top-30 creator thumbnails from `system_settings.watchlist_intel_feed` (fails gracefully when offline).
- **Rubric flags:**
  - **`has_brand_outro`** (**HARD GATE**): Animated Newspaper Exclusive banner MUST appear in the final `2.5s`.
  - **`real_media_pct`**: Target `>= 45%` real verified photos/clips (for news/finance/geopolitics; 40–50% 3D/explainer for explainer niches).
  - **`max_consecutive_ai`**: Must be `<= 2` back-to-back AI stills.
  - **`real_faces_for_quotes`**: No plain monogram initials for named public figures.
  - **`no_empty_podium_slop`**: No empty glowing arches/podiums/doors without a subject.
  - **`mobile_text_readable`**: No tiny unreadable 3D labels or clipped/overlapping text.
  - **`no_long_frozen_tail`**: No `> 3.5s` static unmoving frame at the end.
- **Retry & Opt-Out policy:** Up to **2** targeted self-fix retries passing exact `fix_instructions`. If Boss QA still fails, hold at `awaiting_approval` (NEVER auto-approved, NEVER archived as `#EVERGREEN_BANK`) and display `Boss QA: XX/100` + defects on Telegram.

## 7. Surgical Edit-Mode Rule (`edit_episode`)
- Inspect the parent episode folder (`boardroom_output/<target_job_id>/`) and extracted frames of the parent video FIRST.
- List the exact faulty beat(s) and root cause before editing.
- Apply a **surgical fix ONLY on the flagged beat(s)** — NEVER wipe or rebuild working approved scenes from scratch.
- Re-render, inspect updated frames via `read_file`, and confirm the exact complaint is solved before finalizing.
