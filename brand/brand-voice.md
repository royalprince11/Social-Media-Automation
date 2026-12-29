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

## Narrative Arc (<= 58s) — Two Distinct Modes
Pick the mode that matches the topic (NEVER recycle one flat news-bulletin template):
- **Mode A — Explainer / Science / Tech / History (`Professor of How` + `FactTechz` style):**
  1. Open in the first **2s** with an unexpected visual curiosity hook or counter-intuitive question (NO `"Aaj hum baat karenge..."`, NO `"Kya aap jaante hain..."` spam).
  2. **Stop stat-dumping:** Dedicate **at least 50% of total runtime** to step-by-step `"kaise aur kyun?"` causal storytelling, inserting micro-cliffhangers every **6–8 seconds** to pull the viewer forward. Cap rapid-fire stat cards to concise anchor beats.
  3. Explain ONE physical mechanism via **1 crisp everyday analogy** + max 3 verified facts.
- **Mode B — Deep-Dive Incident / Geopolitics / Finance (`Nitish Rajput` style):**
  1. Sharp hook → concrete verified number/date → tight cause-and-effect chain → twist/real impact on the Indian viewer's wallet/phone/job → crisp takeaway.
- **CTA beat (`<= 3.5s`) + Mandatory Brand Outro (`2.0–2.5s`):** End narration on 1 sharp, opinion-splitting comment question (rotating CTA styles: cream poll slip, editorial verdict card, split headline card, or 2-door visual — never repeating 2 glowing doors every video), followed immediately by the animated **`Newspaper Exclusive` outro** (`<LiveEditionBrand showOutro={true} outroDurationSec={2.2} />`, cannot be omitted).

## Anti-Bot / AI-Tells Blacklist (from `ai-tells.md`)
- **Banned structures:** `"Not X. Y."` / `"It's not X, it's Y."`, negation lists (`"No X, no Y, no Z"`), colon reveals (`"The best part: ..."`), rhetorical self-labels (`"The result?"`, `"The catch?"`, `"Here's why this matters"`), uniform 12–18 word robotic rhythm.
- **Banned phrases:** `"Toh dosto"`, `"Kya aap jaante hain"`, `"Aaj hum baat karenge"`, `"Let's dive in"`, `"It's worth noting"`, `"Moreover"`, `"In conclusion"`, `"Ultimately"`, `"game-changer"`, `"ever-evolving landscape"`, `"experts agree"`, `"studies show"`, hype exclamation spam (`?!`).
- **Natural Hinglish voice pacing:** Vary sentence lengths deliberately (mix **4-word punches** with **12-word explanations**), use natural spoken contractions, clean TTS breath marks (`,`, `...`, `—`), and preserve `~120–180ms` natural micro-breaths (`trim_voice_pauses.py --keep 0.14`).

## Fact & Brand Integrity
- Always lock newspaper mastheads to **`NEWSPAPER EXCLUSIVE`**. Never invent fake publications or fake tweets.
- Only quote real named people from verified scraped articles. Never invent placeholder analysts or fake `"100%"` stats.
- Double-check current IST year/date before writing any timeline reference.
