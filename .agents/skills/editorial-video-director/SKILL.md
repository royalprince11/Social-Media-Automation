---
name: editorial-video-director
description: Direct Shorts Empire 9:16 editorial videos (1080x1920 @ 30fps) with niche-matched StudioKit templates, zero fake charts or placeholder defaults, mandatory Vision QA on every photo, dark/cream visual rhythm, and UPI-Canada v15 craft standards.
---

# Editorial Video Director

Use this skill when building bespoke local Remotion episodes or configuring `StudioKitEpisode` cloud renders.

## Quality Benchmark
Study `engines/remotion_studio/src/episodes/upi_canada_v1/` (`Episode.tsx`, `BeatsPart1.tsx`, `BeatsPart2.tsx`, `theme.ts`) as the craft baseline:
- Strict vertical bands: Top Chrome `0-160px`, Stage `176-1496px` (`left/right: 44px`), Captions `1520-1780px`.
- Zero blank opening frames: every beat renders at opacity `1` on frame `0` with spring camera settle (`BeatCameraWhip`).
- Tactile physical surfaces (`ArchivalDeskSurface`: `dark_mat`, `warm_archive`, `corkboard`), torn paper edges, film grain, and vignette.

## Zero Fake Charts / Zero Placeholder Defaults
- **Niche allowlist:** Pick templates strictly from `NICHE_TEMPLATE_ALLOWLIST[niche_world]` in `scripts/gh_mini_agent.py`. NEVER force `"5 distinct templates"` by inventing fake data.
- **`MapOrGlobeCorridor`:** ONLY when real `from_coords`, `to_coords`, `from_label`, and `to_label` exist in the story. Zero hardcoded India/Canada defaults.
- **`BarChart3D`:** ONLY with real extracted metrics and units. Reject `[1, 2, 3, 4, 5]`, `T1..T5`, `0 vs X` two-bar charts, `LEGACY`/placeholder labels, or flat equal values. Never draw colored bar height for value `0`. Always keep bars padded so right-edge labels never clip.
- **`WaffleGrid3D`:** ONLY with a real verified stat/percentage (never fabricate `100%` or arbitrary splits).
- **`SplitCompare`:** Set niche-appropriate `icon` (`"none" | "versus" | "arrow" | "money" | "clock"`). Never use a bank-wire envelope on sports or non-finance topics.
- **`HeroPoster`:** Zero ad-like `"WATCH NOW"` badges. Never draw random red circles/arrows over faces or real photos (`show_annotations` only on graphic cards).
- **Bottom chips:** Unique, non-empty, fact-backed chips only — never repeated placeholders.

## Mandatory Photo Vision QA, Framing & Deduplication
- Every downloaded photo MUST pass strict multimodal Vision QA JSON (`relevant: true`, `score >= 8/10`, `is_infographic_or_chart: false`, `is_cartoon_or_meme: false`, `has_heavy_text: false`, `subject_type: "person"|"scene"|"object"|"graphic"`) for the exact topic and entity before beat assignment. Discard infographics, cartoons/memes, text-heavy screenshots, diplomacy/parliament/tarp mismatches on tech/AI topics, wrong sports, and watermarks.
- If Vision QA leaves `< 6` unique photos, run a 2nd-pass search using clean generic niche-relevant visual queries (e.g., for `ai_tech`: `"data center server racks"`, `"GPU microchip semiconductor"`, `"software engineers coding office"`, `"supercomputer cluster"`).
- **Smart head-safe framing:** use `objectPosition: "50% 20%"` when `subject_type === "person"`, `"50% 35%"` otherwise. If natural vs container aspect ratio mismatch exceeds `2.0x`, switch to `contain` over a blurred matching backdrop (`EditorialPhotoFrame`).
- **Hard No-Blank-Beat rule (`<= 30%` blank space):** NEVER emit `HeroPoster`, `CounterSkyline`, or `OutroCard` without a verified `photo` or `video_src` — convert photo-less beats to self-contained graphic blocks (`NumberedCauseCards`, `AccountabilityStack`, `SocialPostCard`, or `VerticalCrossSection`).
- **Honest QA stamps:** Never emit `VISION_QA_PASS` if `< 4` verified real photos/clips were actually placed in beats (emit `VISION_QA_WARN (low_media)`).
- Enforce strict 1-use-per-video photo deduplication via URL + SHA-256 + 64-bit dHash.

## All 16 StudioKit Templates & Repetition Caps
- Explicitly consider ALL 6 newer blocks (`VideoClipBeat`, `SocialPostCard`, `VerticalCrossSection`, `NumberedCauseCards`, `MapPinPolaroid`, `AccountabilityStack`) alongside the classic 10, requiring **at least 2 new blocks** per 8–10 beat video when data/media fits.
- Cap `CollageGrid` and `PinnedTimeline` to **max 1 occurrence** each per 8–10 beat video.
- `CollageGrid` requires `>= 3` items (evenly distributed, mobile-legible); `PinnedTimeline` requires `>= 3` specific non-filler milestones (expand cards cleanly when photo-less).
- `HeroPoster` stat pill must join value + unit cleanly (`10,000 GPUs`, `fit-content` badge); `CounterSkyline` uses Indian commas + space before multi-letter units (`10,000 GPUs`).
- `NewspaperQuote`: remove faint background ghost words; reject ANY generic author (`Expert Panel`, `Technology Analyst`, `Industry Expert`, `Chief Analyst`, `Market Desk`, `Analysts`, `Officials`, `Sources`, `Report`, `Desk`) or cliché text.
- `OutroCard`: show `globe_asia.json` Lottie ONLY on `geopolitics` theme; animate closing CTA lockup during the `1.8s` (`54`-frame) tail BEFORE the `0.6s` fade-to-black.

## Mandatory 2D + 3D Hybrid Rule (Local Antigravity Runs — Option 1)
Every bespoke local episode (`scripts/local_hybrid_worker.py` / Option 1) MUST combine:
- **At least 2-3 real 3D explainer scenes** powered by `Three.js` / `React Three Fiber` (`@remotion/three` — e.g. 3D extruded map/globe, 3D cutaway diagram, 3D orbiting object/device, or 3D glassmorphic chart/timeline), blended cleanly with crisp 2D editorial beats.
- **Real copyright-safe `VideoClipBeat`s** (4-6s trimmed muted MP4s) and `SocialPostCard` official statements when verified media exists.
- **1.8s (`54` frames) outro tail + smooth 0.6s fade-to-black + BGM fade-out + continuous Ken Burns motion** on EVERY photo beat (no dead-frozen frames).
- **Check `vault_packs` first** (`brain/vault_client.py`) for verified media before live scraping.
- **Self-Improving Flywheel:** Reuse `src/studio_kit/` helpers (`AdaptiveCaptions`, `SegmentedProgress`, `StudioSfxTrigger`, `VideoClipBeat`, `SocialPostCard`, `VerticalCrossSection`, `NumberedCauseCards`, `MapPinPolaroid`, `AccountabilityStack`) without mutating `StudioKitEpisode.tsx` for one-off episodes.
- **Strict Cloud 2D Mode (`renderMode: "cloud_2d"`):** CPU-only GitHub Actions fallback renders (`scripts/gh_mini_agent.py`) MUST stay 100% 2D SVG/CSS (zero heavy WebGL/Three.js canvases).

## Contrast, Captions & SFX
- Alternate dark theme beats with at least 1 `cream` paper beat (`NewspaperQuote` or `PinnedTimeline`).
- Use one of the 8 distinct theme packs (`ai_tech`, `geopolitics`, `cricket_sports`, `bollywood_ent`, `finance_business`, `breaking_disaster`, `india_stories`, `history_culture`) — never put a finance look on sports, Bollywood, or disaster stories.
- Use `AdaptiveCaptions` (auto-adapting dark/cream pill + joined Devanagari acronyms) and `SegmentedProgress`.
- Stage transition SFX (`whoosh`, `ui_pop`, `paper_flip`, `sub_impact`, `tick`) from `assets/sfx/*.wav` plus a ducked ambient BGM bed (`assets/bgm/studio_kit/*.mp3`, ~`0.085` vol, fading to `0` across the outro tail).
- Always run `npx --no-install tsc --noEmit`, inspect `start+5f` and `mid-beat` frames visually, and never render dev/QA labels (`"SOI ALIGNED"`, `"NO FAKE SPLIT"`, `"DEBUG"`).
