# Editing Style — V2.1 Authentic Newspaper Hybrid Mix

Target: Authentic **Newspaper Exclusive** real-photo + flash identity (readable in 3 seconds with sound off) while rendering in **10–15 min** on an i5 13th Gen laptop without a dedicated GPU.

## Visual Mix Ratio (Mandatory)
- **45–55% Real Verified Editorial Photos & Video Clips:**
  - Real people, CEOs, ministers, Indian shops, streets, Parliament/RBI, actual news moments, plus relevant Media Vault clips if available.
  - Classic **Newspaper Exclusive** treatment: crisp off-white/cream paper cutout frames, torn/taped edges, rapid shutter/headline flashes, subtle punch-in/pan, highlighted key phrases, and bold editorial stamps (`ON HOLD`, `BREAKING`, `DECODED`).
- **20–25% Crisp 2D / Isometric Motion Graphics & Data Cards:**
  - Animated comparison bars, X-post / news headline cards, and kinetic typography.
  - **Alternate light cream newspaper beats with dark charcoal beats** so the video has crisp contrast instead of feeling like one dim dark room.
- **15–20% (MAX) AI Editorial 3D Stills (`scripts/fetch_3d_still.py`):**
  - Use **ONLY** for abstract/unphotographable metaphors (balance scales, data tunnels, glowing choice doors, cutaway concepts, future what-ifs).
  - **NEVER** generate an AI image for a real Indian shop, landmark, Parliament building, or real person when a real verified photo/clip can be fetched.
- **Max 1–2 Beats Real Three.js 3D:**
  - Use `StudioStage.tsx`, `RealGlobeArc.tsx`, `ExplainerKit3D.tsx`, or real `.glb` props fetched via `scripts/fetch_3d_asset.py` — only when genuine 3D clarity adds value (multi-layer exploded stack or globe; avoid toy-like raw cubes/balls).
  - Before each 3D beat, write a 1-line comment: `// MUTE-TEST: <Hero> | <Action> | <What viewer gets in 3s with sound off>`.

## Hard Anti-AI-Fatigue & Pacing Rules
- **Never place more than 2 consecutive AI-generated stills** back-to-back.
- **Tight pacing:** Max **2.5–3.0s** per visual beat before a cut, flash, zoom punch, or new cutout overlay — no 4–5s frozen slides.
- **Real faces for quotes:** Whenever quoting a named public figure (e.g., CEO, minister), display a verified real photo (with subtle credit) instead of generic monogram initials like `SN`.
- Keep every visual cut synced to a spoken pivot, number reveal, or analogy shift.

## Hard Anti-Slop Bans
- **NO boxy raw primitives** for real objects (vehicles, people, organs, phones, vaults, planes, gold bars). Use a real photo or a fetched `.glb` via `GlbProp` (or `fetch_3d_still.py` strictly for abstract metaphors).
- **NO repeated spinning-cylinder bar charts.** Max **1** data-comparison scene per video — prefer crisp animated 2D/isometric bars over fake 3D cylinders.
- **NO duplicate photo or cutout reuse** across beats inside the same video.
- **NO blank bottom half** or sparse empty-top cards; anchor focal visuals across the vertical frame with balanced framing and safe subtitle zone.
- **NO blank 2.5s unbranded tail.** Always mount the mandatory animated **`Newspaper Exclusive` outro** (`<LiveEditionBrand showOutro={true} outroDurationSec={2.2} />`, `2.0–2.5s`) after the CTA card/voiceover finishes.
- **CTA variety rotation (`<= 3.5s` max):** Never reuse the same 2-glowing-doors AI backdrop every video! Rotate across:
  1. `cream_poll_slip` (cream newspaper reader poll slip)
  2. `editorial_verdict_card` (bold editorial verdict card)
  3. `split_headline_card` (split headline card)
  4. `two_door_visual` (only once every 4 videos)

## Performance Guardrails
- i5 speed guardrails: `dpr={1}`, `frames={1}` on `<Environment>` and `<ContactShadows>`, and `enableBloom={false}` unless truly needed for 1 short hero beat.
- Final encode: `1080x1920 @ 30fps`, `libx264 -crf 24 -preset medium -movflags +faststart -c:a aac -b:a 128k` (target `8–14 MB`, hard cap `18 MB`).
