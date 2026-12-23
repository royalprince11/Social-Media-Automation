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

## 2. Viral Hook & Real-Fact Script Rules (10-11 beats, ~135-150 spoken words)
- **Beat 1 (0-3s):** Jump straight into a concrete score, rupee/dollar number, date, venue, decision, or tension point from verified scraped articles.
- **Real facts only:** Every stat, score, date, venue, player/official name, and quote must come directly from the scraped research bundle. Zero invented numbers, zero fabricated quotes.
- **Banned AI Filler:** NEVER use:
  - `"Sochiye, kya aapko pata hai..."` / `"क्या आपको पता है..."`
  - `"Every run matters"` / `"Captain's strategy will dictate"` / `"Game changer"`
  - Fake attributions like `"Chief Analyst"` or `"Experts say"` without a named person/report.

## 3. Natural Hindi TTS Acronym Normalization
- For Gemini TTS (`Puck`, `1.00x`, NO `systemInstruction`, NO English direction prompts):
  - `tts_devanagari` must contain **zero Latin letters** and **zero Arabic digits**.
  - Normalize acronyms phonetically BEFORE stripping Latin/digits:
    - `T20I` -> `टी ट्वेंटी आई`, `T20` -> `टी ट्वेंटी` (NEVER `टी बीस` / `"T-bees"`!)
    - `ODI` -> `ओ डी आई`, `IPL` -> `आई पी एल`, `WTC` -> `डब्ल्यू टी सी`, `BCCI` -> `बी सी सी आई`, `ICC` -> `आई सी सी`
    - `UPI` -> `यू पी आई`, `RBI` -> `आर बी आई`, `GDP` -> `जी डी पी`, `GST` -> `जी एस टी`, `EMI` -> `ई एम आई`, `AI` -> `ए आई`
- Keep `caption_text` readable for viewers (joined acronyms like `यूपीआई`, `टी20`, and Arabic digits like `2026`, `25.47`).
