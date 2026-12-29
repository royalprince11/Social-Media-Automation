# Studio v15 — Flagship Multi-Niche Episode Design Rules

Applies to **every** bespoke episode inside `engines/remotion_studio/src/episodes/<job_id>/` (**100% zero-cost stack**; never use/suggest Sarvam, ElevenLabs, Pexels, Pixabay, or Firecrawl).

---

## 1. Visual World & Zero-SaaS-Cards Rule
- **BANNED:** Flat white rounded SaaS/dashboard cards, HTML box/tile grids, LinkedIn-carousel layouts, or passive photos buried behind opaque boxes.
- **MANDATED:** A continuous physical editorial world (`ArchivalDeskSurface` + real photos + cast shadows + narrow-band cached grain) using `src/components/EditorialDeskKit.tsx` (`TornPhotoPrint`, `RedPushpin`, `CorkboardString`, `InkAnnotation`, `TapeStripLabel`, `DeskStamp`) and verified `rembg` cutouts layered in front of giant kinetic typography.
- **NO developer / QA text on screen (Hard Rule):** Never render internal verification strings on video frames (`"NO FAKE SPLIT"`, `"SOI ALIGNED"`, `"SURVEY OF INDIA OUTLINE"`, `"UNIFORM 3D BLOCKS"`, template IDs, debug scores). Always write clean viewer-facing editorial copy (e.g., `"CEPA DEC 2026"`, `"100 BLOCKS = $138B"`, `"INDIA · 11 LIVE"`).
- **Text legibility over photos:** Whenever small or light text sits over a photo (bright sky, lights, cluttered street), enforce a subtle local dark gradient scrim (`rgba(10,12,16,0.55–0.85)`) or crisp soft `textShadow`.
- **Zero blank opening frames:** Every beat opens **already alive and mid-motion** on frame `0–5` (verify both `start+5f` AND `mid-beat` JPGs via `read_file`).
- **No fake `VERIFIED` stamps** on unverified images. Use honest source stamps (`LIVEMINT REPORT`, `PIB INDIA`, `FRAMEWORK ONLY`).

## 2. True 3D (`Blender 5.3 EEVEE` + `Three.js`) & Map Mandate
- **Real 3D Duration Quota + `PRIMITIVE_3D_BAN` (Phase 3.1):** For `tech_ai`, `science_mystery`, `history_untold`, `india_stories` (engineering/explainer), and `evergreen_bank`, **40–50% of total video duration** MUST be **REAL animated 3D** (static AI images like `VISUAL METAPHOR · 3D` do NOT count!). Explicitly **ban** toy-box / flat-slab 3D made solely of bare colored `RoundedBox` plates + floating spheres or empty boxes + torus rings. Use: (1) **Blender 5.3 EEVEE** (`resolve_blender_binary()`) + real GLB models (`fetch_3d_asset.py` / `v3_studio/glb_asset_fetcher.py`) or `blender_diorama_v11.py` / `blender_scene_coder_v11.py`, (2) **R3F/Three.js** with GLB meshes or `studio_kit` data rigs (`BarChart3D`, `RealGlobeArc`, `VerticalCrossSection`, `WaffleGrid3D`), or (3) **3D isometric/cutaway + `v3_studio/depth3d_engine.py` parallax** (`models_cache/depth_anything_v2_small`) + animated flow overlays (`zach-d-films` / `vox`).
- **9:16 Vertical Fill, Motion & Emoji Hygiene:** 3D subject + lit studio floor MUST fill **>= 65–75%** of the `1080×1920` frame (NO `>30%` dead black void at bottom!). Every 2D photo card must animate (Ken Burns zoom/pan, highlight sweep, or stamp pop). **Ban raw Unicode flag emojis** (`🇮🇳` breaks into `IN` in headless Chrome) — use inline SVG flags or clean pill badges (`INDIA`). Minimum 3D callout font size **`>= 26px`** at `1080×1920`.
- For `breaking_news`, `india_geopolitics`, and `finance_business`, keep real verified photos/newspaper evidence paired with 3D data charts/maps where helpful.
- Use `src/components/RealGlobeArc.tsx` (4K physical Earth + `src/data/india_official_outline.json` Survey of India outline — intact J&K & Ladakh). **NEVER** use raw `world-atlas/countries-110m.json` flat outlines for India.
- Use `src/components/ThreeEditorialScenes.tsx` (`ThreePaymentCard3D`, `ThreeExtrudedBars3D`, `ThreeBullionStack3D`) or build new topic-specific Three.js/Blender 5.3 objects where 3D elevates the beat.
- **Factual chart ratios only:** Never color an arbitrary subset of a chart/grid without a verified real percentage.

## 3. TTS vs. Bottom Caption Parity (Acronyms + Digits!)
- **TTS Input (`tts_devanagari`):** **100% pure Devanagari words** — **0 Latin letters (`[A-Za-z]`), 0 Arabic digits (`[0-9]`)**. Spell numbers, years, decimals, and spaced acronyms (`यू पी आई`, `यू ए ई`, `पी एम`, `आर बी आई`, `ए आई`, `इसरो`) in natural flowing Hindi for `Puck` (never send `systemInstruction` or English style prompts to Gemini TTS).
- **Bottom Caption Pills (Displayed):**
  - Display **joined Devanagari acronyms** (`यूपीआई`, `यूएई`, `पीएम`, `आरबीआई`, `एआई`, `एनपीसीआई`, `जीडीपी`) merged **before** pill chunking so pills never split mid-acronym.
  - Display **readable Arabic digits** (`12`, `2026`, `2027`, `25.47`, `$138B`, `82`) instead of spelling out long Hindi number words (`दो हज़ार छब्बीस` → `2026`, `पच्चीस पॉइंट चार सात` → `25.47`, `एक सौ अड़तीस` → `138`, `बारह दिसंबर` → `12 दिसंबर`)!

## 4. Six Distinct Niche Visual Worlds
Every episode locks **ONE** world matching its topic (never recycle the exact same palette/desk/font mood across unrelated niches):

| `niche_world` | Palette (BG / Primary / Accent / Ink) | Desk Surface & Lighting | Typography Pairing | Motion & Camera Signature |
|---|---|---|---|---|
| `finance_policy` | Dark Walnut `#171614` + Cream `#FAF2DC` / Emerald `#065F46` / Brass `#F59E0B` | Cutting mat + aged newsprint dossier + warm lamp pool | `Anton` display + `Georgia` serif quotes + `Consolas` ticks | Smooth extruded 3D bars/cards, crisp spring snaps, highlighter sweeps |
| `crime_noir` | Obsidian Charcoal `#0E0D0F` + Concrete `#1E1D21` / Crimson `#DC2626` / Amber `#F59E0B` | Dark evidence corkboard + harsh top spotlight + cold vignette | `Impact`/`Anton` condensed + typewriter `Consolas` | Fast whip-pans, slamming `CLASSIFIED`/`FIR` stamps, red pushpin webs |
| `tech_ai` | Deep Slate `#0B1120` + Grid Steel `#1E293B` / Electric Cyan `#06B6D4` / Acid Lime `#A3E635` | Blueprint glass-grid desk + subtle cyan rim light | `Poppins` geometric bold + `Consolas` terminal mono | Snappy spring parallax, glowing wireframe sweeps, HUD brackets, Z-zooms |
| `space_science` | Cosmic Void `#050814` + Graphite `#141B2D` / Solar Gold `#FBBF24` / Plasma Blue `#38BDF8` | Observatory dark table + starfield depth + rim halo | `Anton` wide caps + clean `Poppins` + orbital mono | Slow orbital glides, `RealGlobeArc` / 3D spheres, telemetry reticles |
| `sports_culture` | Stadium Night `#0D1117` + Chalk `#F8FAFC` / Floodlight Orange `#F97316` / Turf Green `#22C55E` | Floodlight arena poster desk + diagonal halftone slash | `Anton` slam caps + ultra-bold `Poppins` | Kinetic whip cuts, punch-shake slams, diagonal split-screen action |
| `history_archive` | Sepia Umber `#2A2118` + Aged Parchment `#EFE3C8` / Rust Ink `#9A3412` / Brass `#B45309` | Vintage wood archive table + heavy halftone + vignette | `Georgia` classic broadsheet serif + distressed mono | Gentle Ken Burns drifts, torn-page wipes, sepia photo parallax, wax/ink stamps |

## 5. Anti-Repetition Memory (`studio_v14/recent_styles.json`)
- Before designing any new episode, **read** `studio_v14/recent_styles.json` (last **5** episodes).
- Avoid repeating the immediately preceding episode's exact **`opening_hook_prop`** (e.g., `ThreePaymentCard3D`) or exact **`three_js_primitives_used`** combo back-to-back.
- Rotate `niche_world`, hook framing, and primary editorial layout whenever two topics fall in nearby niches.
- After shipping an episode to Telegram, **prepend** its `{job_id, date, niche_world, opening_hook_prop, three_js_primitives_used}` entry to `recent_styles.json` (keep last 5).

## 6. Audio Mastering Standard (`v2_studio/voice_engine.py`)
- Exact **`1.00x` `atempo`** by default (no metallic pitch stretch — tune word count naturally for `44–54s`, hard max `58.0s`).
- Generous silence padding (`pad_ms=145`) + `22ms` cosine edge crossfades.
- Single smooth broadcast sidechain (`ratio=2.2, attack=60ms, release=520ms`) — **zero double-duck pumping**.
- Warm EQ (`highpass=75Hz`, `+1.8 dB @ 185Hz`, `-1.2 dB @ 3.8kHz`, `-0.8 dB @ 6.8kHz`, `loudnorm=-14 LUFS`), selective filmic SFX (`-20` to `-17 dB`), and smooth **`1.15s` BGM tail fade-out**.

## 7. Safe Bands & Verification Gate (`1080×1920`, `30fps`, `<= 58.0s`)
- Top Chrome: `y: 0..160px` | Stage: `y: 176..1496px` | Captions: `y: 1520..1780px`.
- Narrow-band cached `AnimatedFilmGrain` (`192..255`, 6-frame boil) -> crisp H.264 `< 50 MB` straight out of Remotion.
- Visual QA: inspect **both `start+5f` AND `mid-beat`** JPGs for key beats via `read_file` before uploading.
