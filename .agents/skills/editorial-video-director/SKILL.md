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
- **`BarChart3D`:** ONLY with real extracted metrics and units. Reject `[1, 2, 3, 4, 5]`, `T1..T5`, or flat equal values. Always keep bars padded so right-edge labels never clip.
- **`WaffleGrid3D`:** ONLY with a real verified stat/percentage (never fabricate `100%` or arbitrary splits).
- **`SplitCompare`:** Set niche-appropriate `icon` (`"none" | "versus" | "arrow" | "money" | "clock"`). Never use a bank-wire envelope on sports or non-finance topics.
- **`HeroPoster`:** Zero ad-like `"WATCH NOW"` badges. Never draw random red circles/arrows over faces or real photos (`show_annotations` only on graphic cards).
- **Bottom chips:** Unique, non-empty, fact-backed chips only — never repeated placeholders.

## Mandatory Photo Vision QA & Deduplication
- Every downloaded photo MUST pass multimodal Vision QA (`score >= 7/10` and `relevant: true`) for the exact topic, sport, and entity before beat assignment. Discard aquariums, coral reefs, unrelated animals, wrong sports (volleyball/rugby on cricket), watermarks, and heavy text clutter.
- Enforce strict 1-use-per-video photo deduplication via URL + SHA-256 + 64-bit dHash.

## Contrast, Captions & SFX
- Alternate dark (`dark_mat` / `corkboard`) beats with at least 1 `cream` paper beat (`NewspaperQuote` or `PinnedTimeline`).
- Use `AdaptiveCaptions` (auto-adapting dark/cream pill + joined Devanagari acronyms) and `SegmentedProgress`.
- Stage transition SFX (`whoosh`, `ui_pop`, `paper_flip`, `sub_impact`, `tick`) from `assets/sfx/*.wav` with graceful silent fallback if missing.
- Always run `npx --no-install tsc --noEmit`, inspect `start+5f` and `mid-beat` frames visually, and never render dev/QA labels (`"SOI ALIGNED"`, `"NO FAKE SPLIT"`, `"DEBUG"`).
