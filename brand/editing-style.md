# Editing Style — 2.5D-First Visual Pivot

Target: Creator-grade editorial look (readable in 3 seconds with sound off) while rendering in **10–15 min** on an i5 13th Gen laptop without a dedicated GPU.

## Visual Mix Ratio (Mandatory)
- **70–80% Primary Visuals (2.5D & Editorial):**
  - **AI editorial 3D-style stills** generated via `scripts/fetch_3d_still.py` (`editorial_3d` / `isometric` / `cutaway` / `dark_news`) animated with smooth 2.5D camera push-in, subtle tilt/pan, and parallax depth.
  - **Isometric / 2D motion graphics** (crisp cards, glowing callout pins, spring-eased timelines, animated 2D/isometric comparison bars).
  - **Verified full-bleed editorial photos & B-roll clips** (`VideoClipBeat`, continuous Ken Burns zoom, dark readability scrim).
  - **Bold kinetic typography** for shock numbers and pivots.
- **20–30% Max Real Three.js (1–2 Beats Per Video):**
  - Use `StudioStage.tsx`, `RealGlobeArc.tsx`, `ExplainerKit3D.tsx`, or real `.glb` props fetched via `scripts/fetch_3d_asset.py` **ONLY** when real 3D rotation or a globe truly adds clarity.
  - Before each 3D beat, write a 1-line comment: `// MUTE-TEST: <Hero> | <Action> | <What viewer gets in 3s with sound off>`.

## Hard Anti-Slop Bans
- **NO boxy raw primitives** for real objects (vehicles, people, organs, phones, vaults, planes, gold bars). Use `fetch_3d_still.py` or a fetched `.glb` via `GlbProp`.
- **NO repeated spinning-cylinder bar charts.** Max **1** data-comparison scene per video — prefer crisp animated 2D/isometric bars over fake 3D cylinders.
- **NO duplicate photo or cutout reuse** across beats inside the same video.
- **NO blank bottom half** or sparse empty-top cards; anchor focal visuals across the vertical frame with balanced framing and safe subtitle zone.
- **NO blank 2.5s `LIVE EDITION` outro tail.** Brief gliding brand pill at `0:01–0:04` and 1 mid-video beat only.

## Pacing & Performance Guardrails
- **Max 3 seconds** per static camera angle or slide (zero 5–6s frozen frames).
- Keep every visual cut synced to a spoken pivot, number reveal, or analogy shift.
- i5 speed guardrails: `dpr={1}`, `frames={1}` on `<Environment>` and `<ContactShadows>`, and `enableBloom={false}` unless truly needed for 1 short hero beat.
- Final encode: `1080x1920 @ 30fps`, `libx264 -crf 24 -preset medium -movflags +faststart -c:a aac -b:a 128k` (target `8–14 MB`, hard cap `18 MB`).
