# Sound Rules — Voice-First Polish

Goal: Clean, punchy mobile-speaker audio that keeps retention high from 0.0s to the final loop cut.

## 1. Voiceover Cleanup (Mandatory)
- Always run `scripts/trim_voice_pauses.py` on generated narration audio before muxing:
  ```
  python scripts/trim_voice_pauses.py --in "<voice.mp3>" --out "<voice_tight.mp3>" --min-silence 0.35 --keep 0.14 --threshold -38dB
  ```
- Trims long dead air while preserving natural micro-breaths (`~120–180ms`, default `--keep 0.14` = `140ms`) and consonant tails — NEVER clip below `120ms` or speech sounds robotic.
- **Natural Hinglish Voice Pacing:** Write with varied sentence lengths (mix sharp 4-word punches with 12-word explanations), natural spoken contractions, and clean punctuation (`,`, `...`, `—`) so Gemini TTS breathes like a real narrator.
- If the script returns `{"ok": false, "fallback": "kept_original"}`, keep the original track intact — never ship clipped speech.

## 2. Mix Hierarchy
1. **Voiceover (Loudest / Dominant):** Clear, centered, zero echo, `1.00x` `Puck` natural pace. NEVER send `systemInstruction` or English style prompts to Gemini TTS.
2. **BGM (Subtle Bed Only):** Ducked well underneath speech so every Hindi/English syllable cuts through cleanly on phone speakers. Optionally run `scripts/bgm_beats.py --audio <bgm.mp3> --out <beats.json>` for subtle visual pulse alignment (never bend voiceover pacing to music).
3. **SFX (Short, Crisp Punctuation):**
   - Subtle whoosh on major beat transitions.
   - Clean pop / tick on callout pins, headline reveals, and shock numbers.
   - Light tension riser before the mid-video twist.
   - Never stack loud SFX directly over key numbers or proper nouns.

## 3. Opening & Ending Tail
- Voice starts immediately on frame 0–4 (no 1s silent intro gap).
- Ending leaves only a crisp **0.3–0.5s** tail after the final comment question so the Short loops tightly.
