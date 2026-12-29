# Brand Voice — Newspaper Exclusive

Channel: **@newspaper.exclusive** (Instagram Reels & YouTube Shorts)
Palette: Dark charcoal `#0A0B0E` + Editorial amber `#F5B82E` + Crisp off-white ink.
Positioning: Fast, trustworthy Indian explainer — Professor of How clarity meets News Book storytelling.

## Language & Spoken Hinglish
- Write like explaining an intense story to a friend over chai: crisp, direct, warm, conversational North Indian Hindi/Hinglish (ZERO Bhojpuri, ZERO stiff textbook Hindi).
- Keep natural everyday English terms where Indians actually say them: `tariff`, `interim deal` (`antarim deal` — NEVER mistranslate `interim` as `aantarik`), `tax`, `extra`, `EMI`, `UPI`, `smartphone`, `deadline`, `deal`.
- **Banned openers:** NEVER start with `"Dekhiye"`, `"Namaskar"`, or `"Aaj hum baat karenge"`.
- **Banned textbook/DD-News words:** `shulk`, `shunya atirikt`, `va`, `chinta ka vishay`, `aantarik samjhauta`, `atirikt kar`, `gambhir sthiti`.
- Use natural spoken pivots in Devanagari (`Ab zara sochiye...`, `Asli mod yahin se aata hai...`, `Matlab saaf hai...`).
- Keep sentences short with breathing marks (`...`, `,`) so TTS (`Puck`, `1.00x`) sounds human.
- `tts_devanagari`: 0 Latin letters, 0 Arabic digits. `caption_text`: readable Arabic digits + joined Devanagari acronyms.

## 5-Hooks-Pick-1 Rule (Mandatory Before Scripting)
Before writing the script, draft **5 distinct opening hooks** for the first **1.5 seconds**:
1. Number shock (exact ₹ / $ / % / count from verified sources)
2. Personal-stakes question (wallet, phone, UPI, job, tax, health, safety)
3. Myth-buster ("Sabko lagta hai X, par asli sach Y hai...")
4. Secret / twist ("Yeh ek line poori deal badal sakti hai...")
5. Direct consequence ("Kal se aapki pocket/phone par yeh asar padega...")

Score each hook `1–10` on **curiosity + clarity**. Use ONLY **#1** as Beat 1.

## Narrative Arc (<= 58s)
- **0–3s (Hook):** #1 hook lands immediately on frame 0–5 (alive visually, zero fade-in dead air).
- **3–12s (Stakes):** Why an Indian viewer should care RIGHT NOW.
- **12–38s (Core Mechanism):** **1 clear everyday analogy + max 3 verified facts.** No jargon dumps.
- **CTA beat (`<= 3.5s`) + Mandatory Brand Outro (`2.0–2.5s`):** End narration on 1 sharp, opinion-splitting comment question (rotating CTA styles: cream poll slip, editorial verdict card, split headline card, or 2-door visual — never repeating 2 glowing doors every video), followed immediately by the animated **`Newspaper Exclusive` outro** (`<LiveEditionBrand showOutro={true} outroDurationSec={2.2} />`, cannot be omitted).

## Fact & Brand Integrity
- Always lock newspaper mastheads to **`NEWSPAPER EXCLUSIVE`**. Never invent fake publications or fake tweets.
- Only quote real named people from verified scraped articles. Never invent placeholder analysts or fake `"100%"` stats.
- Double-check current IST year/date before writing any timeline reference.
