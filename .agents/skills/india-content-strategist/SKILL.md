---
name: india-content-strategist
description: Apply Shorts Empire's India-first topic gate, viral Hinglish hook formulas, real-stat script rules, anti-filler bans, and TTS acronym pronunciation normalization before scripting or queuing any Short/Reel.
---

# India Content Strategist

Use this skill whenever selecting, scoring, queuing, or writing a Hindi/Hinglish Short/Reel for an Indian audience (`<= 58.0s`).

## 1. Hard India-First Audience Gate (`score 0-10`, reject `< 7`)
- **Auto-Allow (`8-10`):**
  - India directly involved: Parliament/policy, RBI, SEBI, UPI, GDP, GST, ISRO, DRDO, IPL, Team India, WTC impact, Indian startups/tech, India geopolitics, Indian rail/defence.
  - Global mega-events with direct Indian impact: ICC World Cup / knockouts / Champions Trophy, major global AI/chip/tech launches (OpenAI, Gemini, Nvidia, Apple), US tariffs, crude oil / rupee / dollar shocks, viral India Google Trends.
- **Auto-Reject (`0-6`):**
  - Non-India bilateral sports (e.g., `AUS v ENG`, `SA v NZ` regular series).
  - Foreign domestic news/leagues with zero India angle (NFL, NBA, NRL, county cricket, US/UK local politics).
  - Ads, PR taglines, sponsored copy, product slogans (`"helps us grow"`, `"buy now"`).

Implementation references: `boardroom_engine/trends_radar.py` (`score_india_relevance`), `studio_web/functions/_lib/brain.js` (`scoreIndiaRelevance`).

## 2. Viral 4-Part Retention Script Arc (10-11 beats, ~130-145 spoken words)
1. **Hook (0-3s):** Pattern interrupt — verified shocking stat, contrast, score, date, or direct twist. Zero generic filler.
2. **Stakes (3-12s):** Why an Indian viewer should care right now (real wallet, policy, pride, or safety impact).
3. **Escalation / Twist (12-38s):** Verified facts, named quotes, or `SocialPostCard` official statements with varied pacing (mix short punchy beats with data/clip beats).
4. **Satisfying Payoff & Closing (last 6-8s):** Resolve Beat 1 cleanly (callback to the opening hook OR punchy payoff + natural comment-inviting question like `"Aapki kya ray hai? Comments mein batao"`). No abrupt textbook cut.

- **Real facts only (`>= 4-5` distinct facts):** Every stat, score, date, venue, player/official name, cost, and quote must come directly from scraped research articles (`shared_harvest` / `winner_bundle`). Never repeat the same single number more than once across the script (max 1 reuse). Zero invented numbers, zero fabricated quotes.
- **Natural Indian Hindi:** Use everyday conversational terms (`एआई मॉडल्स` / `AI मॉडल्स`, `सिस्टम`, `टेक्नोलॉजी`, `ग्लोबल`, `इकॉनमी`) — avoid stiff literal translations like `"बड़े भाषा मॉडल"`, `"प्रौद्योगिकी"`, `"अर्थव्यवस्था"`, `"वैश्विक"`, `"अनुसंधान"`.
- **8-Niche Rotation (Canonical Names Only):** Rotate auto-picks strictly across `ai_tech`, `geopolitics`, `cricket_sports`, `bollywood_ent`, `finance_business`, `breaking_disaster`, `india_stories`, and `history_culture` (never emit legacy `space_science`; penalize repeating any niche twice in a row).
- **Banned AI Filler & Fake Quotes:** NEVER use:
  - `"Sochiye, kya aapko pata hai..."` / `"क्या आपको पता है..."`
  - `"Every run matters"` / `"Captain's strategy will dictate"` / `"Game changer"` / `"transform the technological landscape"`
  - Generic/anonymous attributions (`Expert Panel`, `Technology Analyst`, `Industry Expert`, `Chief Analyst`, `Market Desk`, `Financial Analyst`, `Analysts`, `Experts`, `Observers`, `Sources`, `Officials`, `Report`, `Desk`). Downgrade to `SocialPostCard` (official/PIB statement) or `NumberedCauseCards` if no real named quote exists.

## 3. Natural Hindi TTS Acronym Normalization
- For Gemini TTS (`Puck`, `1.00x`, NO `systemInstruction`, NO English direction prompts):
  - `tts_devanagari` must contain **zero Latin letters** and **zero Arabic digits**.
  - Normalize acronyms phonetically BEFORE stripping Latin/digits:
    - `T20I` -> `टी ट्वेंटी आई`, `T20` -> `टी ट्वेंटी` (NEVER `टी बीस` / `"T-bees"`!)
    - `ODI` -> `ओ डी आई`, `IPL` -> `आई पी एल`, `WTC` -> `डब्ल्यू टी सी`, `BCCI` -> `बी सी सी आई`, `ICC` -> `आई सी सी`
    - `UPI` -> `यू पी आई`, `RBI` -> `आर बी आई`, `GDP` -> `जी डी पी`, `GST` -> `जी एस टी`, `EMI` -> `ई एम आई`, `AI` -> `ए आई`
- Keep `caption_text` readable for viewers (joined acronyms like `यूपीआई`, `टी20`, and Arabic digits like `2026`, `25.47`).
