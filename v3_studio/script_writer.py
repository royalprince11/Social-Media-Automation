"""
V3 Studio 2-Pass Top-0.01% Universal Script Writer & Story-Driven Visual Director
- Works for ANY domain (zero hardcoded niche templates!).
- Zero forced 3D / map / chart quotas: every beat gets the single visual that serves that exact line best.
- Pass 1: Master Documentary Storyteller (Hook -> Setup -> Twist -> Mechanism -> Proof -> Mic-Drop).
- Pass 2: Ruthless Editor + Math Verifier + Indian Hinglish / Devanagari Pronunciation Lock (fixes CUDA->क्यूडा etc.).
"""
import json
import re
import unicodedata
from typing import Dict, List, Tuple

from .config import call_gemini_json

# Technical & global pronunciation fixes so Hindi TTS NEVER misreads loanwords (e.g. CUDA != कूड़ा!)
DEVANAGARI_PRONUNCIATION_FIXES = [
    (r"कूड़ा", "क्यूडा"),
    (r"कूड़ा", "क्यूडा"),
    (r"\bCUDA\b", "क्यूडा"),
    (r"\bNvidia\b", "एनवीडिया"),
    (r"\bNVIDIA\b", "एनवीडिया"),
    (r"\bAMD\b", "एएमडी"),
    (r"\bIntel\b", "इंटेल"),
    (r"\bTSMC\b", "टीएसएमसी"),
    (r"\bOpenAI\b", "ओपन एआई"),
    (r"\bGPU\b", "जीपीयू"),
    (r"\bCPU\b", "सीपीयू"),
    (r"\bAI\b", "एआई"),
    (r"\bLLM\b", "एलएलएम"),
    (r"\bIPO\b", "आईपीओ"),
    (r"\bGDP\b", "जीडीपी"),
    (r"\bRBI\b", "आरबीआई"),
    (r"\bSEBI\b", "सेबी"),
    (r"\bNASA\b", "नासा"),
    (r"\bISRO\b", "इसरो"),
    (r"\bNATO\b", "नेटो"),
    (r"\bCEO\b", "सीईओ"),
    (r"\bUSA\b", "अमेरिका"),
    (r"\bUS\b", "अमेरिका"),
    (r"\bUK\b", "यूके"),
    (r"\bAPI\b", "एपीआई"),
    (r"\bSaaS\b", "सैस"),
    (r"\bEV\b", "ईवी"),
    (r"\b5G\b", "फाइव जी"),
]

VALID_VISUAL_NEEDS = (
    "real_media",        # Verified real photo or HD footage (default for real-world subjects)
    "data_graphic",      # Dark obsidian leaderboard / bar_compare / trend_line (ONLY with verified numbers)
    "mechanism_diagram", # Clean Manim vector flow (ONLY when explaining HOW/WHY — 3 distinct steps)
    "geo_map",           # Glowing tactical map (ONLY when topic is genuinely geographic)
    "hero_3d",           # Purposeful high-craft 3D (ONLY if 3D genuinely elevates the beat; can be 0!)
    "editorial_quote",   # Verified Tier-1 press headline highlight (max 1 per Short)
)

BANNED_PLACEHOLDERS = ("KEY METRIC", "VERIFIED DATA", "VERIFIED IMPACT", "TIMELESS PAST", "FOLLOWERS", "PLACEHOLDER")


def _clean_caption_text(txt: str) -> str:
    s = re.sub(r"\s+", " ", (txt or "").strip())
    # Fix doubled syllable stutter typos like "Prprasiddh" -> "Prasiddh"
    s = re.sub(r"\b([A-Za-z]{2})\1([a-z]{3,})\b", r"\1\2", s, flags=re.I)
    return s


def _apply_pronunciation_lock(dev_text: str) -> str:
    s = unicodedata.normalize("NFC", (dev_text or "").strip())
    s = s.replace("\u0915\u0942\u0921\u093c\u093e", "\u0915\u094d\u092f\u0942\u0921\u093e")
    s = s.replace("\u0915\u0942\u095c\u093e", "\u0915\u094d\u092f\u0942\u0921\u093e")
    for pat, repl in DEVANAGARI_PRONUNCIATION_FIXES:
        s = re.sub(pat, repl, s, flags=re.I)
    return s


def _audit_script_deterministic(plan: Dict, factsheet: Dict) -> Tuple[List[str], Dict]:
    """Deterministic perfection checks: Beat 1 hook, math sanity, no placeholders, no duplicate steps, no forced maps."""
    issues: List[str] = []
    beats = plan.get("beats") or []
    is_geo = bool(factsheet.get("is_geographic"))

    if not (7 <= len(beats) <= 11):
        issues.append(f"Beat count {len(beats)} outside ideal 7-11 range")

    total_words = 0
    prev_visual = ""
    eq_count = 0
    h3d_count = 0

    for idx, b in enumerate(beats):
        b["beat_id"] = idx + 1
        b["caption_text"] = _clean_caption_text(b.get("caption_text") or "")
        b["tts_devanagari"] = _apply_pronunciation_lock(b.get("tts_devanagari") or "")
        words = b["caption_text"].split()
        total_words += len(words)

        if len(words) < 5 or len(words) > 22:
            issues.append(f"Beat {idx+1} word count={len(words)} (target 8-18 words)")

        # Check Devanagari purity (allow digits/punctuation, warn if stray long English words remain)
        stray_en = re.findall(r"\b[A-Za-z]{3,}\b", b["tts_devanagari"])
        if stray_en:
            issues.append(f"Beat {idx+1} tts_devanagari contains Roman words: {stray_en[:3]}")

        vneed = str(b.get("visual_need") or "real_media").strip().lower()
        if vneed not in VALID_VISUAL_NEEDS:
            vneed = "real_media"

        # Beat 1 MUST always be clean real_media under the Hook Badge (zero graphic overlap!)
        if idx == 0 and vneed != "real_media":
            vneed = "real_media"

        # Non-geographic stories NEVER get geo_map
        if vneed == "geo_map" and not is_geo:
            vneed = "real_media"

        # Editorial quote max 1
        if vneed == "editorial_quote":
            eq_count += 1
            if eq_count > 1:
                vneed = "real_media"

        # Hero 3D max 2 (never forced — 0 is completely fine!)
        if vneed == "hero_3d":
            h3d_count += 1
            if h3d_count > 2:
                vneed = "real_media"

        # Validate data_graphic math & points
        if vneed == "data_graphic":
            dg = b.get("data_graphic") or {}
            pts = dg.get("points") or []
            if len(pts) < 2:
                issues.append(f"Beat {idx+1} data_graphic has <2 points -> downgraded to real_media")
                vneed = "real_media"
            else:
                # Catch broken "Total" bars where sum of earlier items != Total
                labels = [str(p.get("label") or "").strip().lower() for p in pts]
                if "total" in labels and len(pts) >= 3:
                    ti = labels.index("total")
                    try:
                        others_sum = sum(float(pts[k]["value"]) for k in range(len(pts)) if k != ti)
                        tot_v = float(pts[ti]["value"])
                        if abs(others_sum - tot_v) > max(1.0, tot_v * 0.08):
                            pts.pop(ti)  # Remove mismatched Total bar cleanly!
                    except Exception:
                        pass
                dg["points"] = pts
                b["data_graphic"] = dg

        # Validate mechanism_diagram has 3 genuinely DISTINCT steps
        if vneed == "mechanism_diagram":
            md = b.get("mechanism_diagram") or {}
            steps = md.get("steps") or []
            texts = [str(st.get("text") or "").strip().upper() for st in steps if isinstance(st, dict)]
            if len(texts) != 3 or len(set(texts)) != 3 or any(t in BANNED_PLACEHOLDERS or len(t) < 4 for t in texts):
                issues.append(f"Beat {idx+1} mechanism_diagram steps invalid/duplicate -> downgraded to real_media")
                vneed = "real_media"

        # Scrub banned placeholder strings
        for fld in ("lower_third_tag", "headline", "eyebrow"):
            if str(b.get(fld) or "").strip().upper() in BANNED_PLACEHOLDERS:
                b[fld] = ""

        # Never repeat the exact same coded graphic back-to-back
        if vneed in ("data_graphic", "mechanism_diagram", "hero_3d", "geo_map") and vneed == prev_visual:
            vneed = "real_media"

        b["visual_need"] = vneed
        prev_visual = vneed

    # Ban cheap engagement-bait endings
    if beats:
        last_low = beats[-1]["caption_text"].lower()
        if any(bad in last_low for bad in ("comment mein", "comments mein", "like share", "subscribe", "aapki kya raay")):
            issues.append("Final beat uses generic engagement bait instead of a mic-drop takeaway")

    if total_words < 95 or total_words > 185:
        issues.append(f"Total word count={total_words} (ideal 115-155 words for 38-48s Short)")

    plan["total_words"] = total_words
    plan["beats"] = beats
    return issues, plan


def write_v3_script(factsheet: Dict) -> Dict:
    """2-Pass Top-0.01% Universal Script Writer + Ruthless Fact/Craft Critic."""
    topic = factsheet["topic"]
    domain = factsheet.get("domain", "general")
    is_geo = bool(factsheet.get("is_geographic"))

    sys_writer = (
        "You are the Head Writer & Visual Director of a TOP 0.01% YouTube Shorts / Instagram Reels documentary channel "
        "(combining Johnny Harris's storytelling clarity, Vox's visual restraint, and FactTechz's crisp Hinglish pacing).\n\n"
        "CORE PHILOSOPHY:\n"
        "- NEVER force 3D, maps, or charts where the story doesn't need them. Every visual must EARN its screen time.\n"
        "- Use ONLY facts and numbers from the provided FactSheet. ZERO invented figures, ZERO LinkedIn followers.\n\n"
        "STORYTELLING RULES (PEAK RETENTION):\n"
        "1. Write 8 to 9 tight beats (~120 to 150 spoken Hinglish words total -> crisp 40-46 second Short).\n"
        "2. BEAT 1 (HOOK, 8-12 words): Open on the CRAZY PARADOX, SHOCKING STAKE, or UNEXPECTED TWIST — NEVER a boring news anchor intro!\n"
        "3. BODY (Beats 2-7): Escalate naturally in conversational Indian Hinglish (Setup -> Tension/Twist -> Hidden Mechanism -> Hard Proof).\n"
        "4. FINAL BEAT (MIC-DROP ENDING, 9-14 words): End on a sharp, complete, memorable insight. NEVER say 'comment mein batao' or 'like share subscribe'.\n"
        "5. CAPTION & VOICE PARITY:\n"
        "   - `caption_text`: Conversational Roman Hinglish using clean digits ('88%', '$115.8B', '2026'). NEVER spell out numbers as Hindi words.\n"
        "   - `tts_devanagari`: Exact same spoken sentence word-for-word in 100% PURE Devanagari script (ZERO Roman A-Z letters!). "
        "Write English/tech loanwords accurately in Devanagari phonetics (e.g., CUDA -> 'क्यूडा', Nvidia -> 'एनवीडिया', AI -> 'एआई', GPU -> 'जीपीयू').\n\n"
        "STORY-DRIVEN VISUAL DIRECTOR RULES:\n"
        "Choose the SINGLE best `visual_need` per beat strictly from:\n"
        "- `real_media`: Verified real-world photo or HD footage (ALWAYS use on Beat 1 Hook, and whenever showing real people, buildings, factories, cities, products). Provide exact `media_query`, `must_show`, `must_not_show` (ban rival brands/wrong subjects!), and crisp 2-3 word English `lower_third_tag`.\n"
        "- `data_graphic`: ONLY when the beat explicitly discusses verified numbers/rankings/trends. Provide `data_graphic`: {\"chart_type\": \"leaderboard\"|\"bar_compare\"|\"trend_line\", \"title\": \"MAX 26 CHARS\", \"unit\": \"%|$B|pts\", \"points\": [{\"label\":\"SHORT\",\"value\":88.0,\"display\":\"88%\",\"highlight\":true}]}. Math MUST be 100% consistent!\n"
        "- `mechanism_diagram`: ONLY when explaining HOW/WHY a system works (max 1-2 beats). Provide `mechanism_diagram`: {\"title\": \"MAX 24 CHARS\", \"steps\": [{\"tag\":\"01 CAUSE\",\"text\":\"MAX 22 CHARS\"},{\"tag\":\"02 SHIFT\",\"text\":\"DIFFERENT TEXT\"},{\"tag\":\"03 RESULT\",\"text\":\"DIFFERENT TEXT\"}]}. All 3 steps MUST be genuinely DIFFERENT!\n"
        "- `geo_map`: ONLY if `is_geographic` is true and beat involves countries/regions/routes (max 1 beat). Provide `map_from`, `map_to`, `map_label`.\n"
        "- `hero_3d`: OPTIONAL (0 to 2 beats max — use 0 if the topic is stronger without 3D!). ONLY when a 3D Earth/globe (`3d_nasa_globe`) or 3D hardware/architectural visual (`3d_silicon_chip` or `3d_glass_monolith`) genuinely elevates that beat.\n"
        "- `editorial_quote`: OPTIONAL (max 1 beat) ONLY when citing a verified Tier-1 headline/report from the FactSheet.\n\n"
        "RETURN STRICTLY VALID JSON:\n"
        "{\n"
        '  "title": "Punchy video title",\n'
        '  "hook_top": "MAX 16 CHARS ENGLISH",\n'
        '  "hook_accent": "MAX 18 CHARS ENGLISH",\n'
        '  "accent_mood": "cyan_tech|gold_geo|emerald_finance|amber_story",\n'
        '  "beats": [\n'
        "    {\n"
        '      "beat_id": 1,\n'
        '      "role": "hook|setup|twist|mechanism|proof|impact|ending",\n'
        '      "caption_text": "...",\n'
        '      "tts_devanagari": "...",\n'
        '      "visual_need": "real_media",\n'
        '      "visual_rationale": "1 short line explaining WHY this visual fits this exact sentence",\n'
        '      "media_query": "concrete English search query",\n'
        '      "must_show": "exact physical subject",\n'
        '      "must_not_show": ["banned rival/wrong object"],\n'
        '      "lower_third_tag": "2-3 WORD ENGLISH TAG",\n'
        '      "source_credit": "Exact Publisher",\n'
        '      "hero_3d_template": "",\n'
        '      "map_from": "",\n'
        '      "map_to": "",\n'
        '      "data_graphic": {},\n'
        '      "mechanism_diagram": {},\n'
        '      "editorial_quote": {}\n'
        "    }\n"
        "  ]\n"
        "}"
    )

    user_writer = (
        f"TOPIC: {topic}\nDOMAIN: {domain}\nIS_GEOGRAPHIC: {is_geo}\n\n"
        f"VERIFIED FACTSHEET JSON:\n{json.dumps(factsheet, ensure_ascii=False, indent=2)}"
    )

    print(f"[V3-Script] Pass 1: Drafting top-0.01% story-driven script ({domain})...")
    draft, m1 = call_gemini_json(sys_writer, user_writer, temperature=0.35, max_tokens=4000)
    issues, draft = _audit_script_deterministic(draft, factsheet)

    # Pass 2: Ruthless 0.01% Editorial Critic & Fact/Pronunciation Polish
    sys_critic = (
        "You are a ruthless Top-0.01% Documentary Editor auditing a Hinglish YouTube Short script.\n"
        "Check EVERY beat against the FactSheet and fix ALL flaws:\n"
        "1. Strengthen Beat 1 Hook if it sounds flat or generic — make it impossible to scroll past in 2 seconds.\n"
        "2. Verify every number/chart matches the FactSheet 100% with valid arithmetic.\n"
        "3. Fix any unnatural Hinglish or inaccurate Devanagari phonetics (ZERO Roman A-Z in `tts_devanagari`; CUDA='क्यूडा', Nvidia='एनवीडिया', etc.).\n"
        "4. Ensure every `mechanism_diagram` has 3 completely distinct, punchy English steps (<=22 chars each).\n"
        "5. Ensure the ending is a true mic-drop insight, never engagement bait.\n"
        "Return ONLY valid JSON: {\"editor_score\": 92, \"improvements_made\": [\"...\"], \"polished_plan\": { <full updated script JSON> }}"
    )
    user_critic = (
        f"DETERMINISTIC ISSUES FLAGGED: {issues}\n\n"
        f"FACTSHEET:\n{json.dumps(factsheet, ensure_ascii=False)}\n\n"
        f"DRAFT SCRIPT:\n{json.dumps(draft, ensure_ascii=False)}"
    )

    print("[V3-Script] Pass 2: Running Ruthless Editorial, Math & Pronunciation Critic...")
    try:
        crit, m2 = call_gemini_json(sys_critic, user_critic, temperature=0.2, max_tokens=4200)
        polished = crit.get("polished_plan") if isinstance(crit, dict) and isinstance(crit.get("polished_plan"), dict) else draft
        issues2, final_plan = _audit_script_deterministic(polished, factsheet)
        editor_score = int(crit.get("editor_score") or 90)
        improvements = crit.get("improvements_made") or []
    except Exception as exc:
        print(f"  [V3-Script WARN] Pass-2 critic skipped ({str(exc)[:90]}), keeping Pass-1 audited draft.")
        final_plan = draft
        issues2 = issues
        editor_score = 84
        improvements = []
        m2 = "pass1_only"

    final_plan["topic"] = topic
    final_plan["domain"] = domain
    final_plan["is_geographic"] = is_geo
    final_plan["_script_meta"] = {
        "writer_model": m1,
        "critic_model": m2,
        "editor_score": editor_score,
        "improvements": improvements,
        "remaining_flags": issues2,
        "visual_mix": _count_mix(final_plan.get("beats") or []),
    }
    return final_plan


def _count_mix(beats: List[Dict]) -> Dict[str, int]:
    mix: Dict[str, int] = {}
    for b in beats:
        k = str(b.get("visual_need") or "real_media")
        mix[k] = mix.get(k, 0) + 1
    return mix
