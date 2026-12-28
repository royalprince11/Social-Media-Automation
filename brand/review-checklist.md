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

## 4. Public Caption & Metadata Hygiene
- Zero internal debug/log text in YouTube description, Instagram caption, or Telegram preview card: strip `=== VERIFIED...`, `DATE_IST`, `5-Agent`, `0 duplicate scrapes`, `NICHE:`, `JOB_ID:`, `VISION_QA:`.
- Format sources as a single clean line of publisher names (e.g., `Sources: RBI, PIB, The Indian Express`).
- Zero duplicate hashtags and zero fake `@GoI_MeitY` tweets or placeholder analyst names.

## 5. Surgical Edit-Mode Rule (`edit_episode`)
- Inspect the parent episode folder (`boardroom_output/<target_job_id>/`) and extracted frames of the parent video FIRST.
- List the exact faulty beat(s) and root cause before editing.
- Apply a **surgical fix ONLY on the flagged beat(s)** — NEVER wipe or rebuild working approved scenes from scratch.
- Re-render, inspect updated frames via `read_file`, and confirm the exact complaint is solved before finalizing.
