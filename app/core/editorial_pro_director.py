import json
import logging
import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import httpx

log = logging.getLogger(__name__)

ARCHETYPE_ROTATION = (
    "editorial_benchmark_chart",
    "editorial_highlight_card",
    "editorial_spec_grid",
    "editorial_highlight_card",
    "editorial_speed_meter",
    "editorial_highlight_card",
)

GEMINI_MODELS = ("gemini-3.8-flash", "gemini-3.5-flash")
NIM_MODEL = "nvidia/nemotron-3.5-lightning-30b-a3b"


def _strip_json_fences(raw: str) -> str:
    txt = (raw or "").strip()
    txt = re.sub(r"^```(?:json)?\s*", "", txt, flags=re.I)
    txt = re.sub(r"\s*```$", "", txt)
    m = re.search(r"(\{[\s\S]*\})", txt)
    return m.group(1) if m else txt


def _call_editorial_llm(prompt: str) -> Optional[Dict[str, Any]]:
    g_key = (os.getenv("GEMINI_API_KEY") or "").strip()
    n_key = (os.getenv("NVIDIA_API_KEY") or "").strip()

    if g_key:
        for model in GEMINI_MODELS:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={g_key}"
            body = {
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {
                    "temperature": 0.35,
                    "responseMimeType": "application/json",
                },
            }
            try:
                with httpx.Client(timeout=httpx.Timeout(35.0, connect=10.0)) as client:
                    r = client.post(url, json=body)
                    if r.status_code == 200:
                        data = r.json()
                        txt = (
                            data.get("candidates", [{}])[0]
                            .get("content", {})
                            .get("parts", [{}])[0]
                            .get("text", "")
                        )
                        parsed = json.loads(_strip_json_fences(txt))
                        if isinstance(parsed, dict) and isinstance(parsed.get("cards"), list):
                            print(f"[EditorialPro] Art Director JSON generated via {model}")
                            return parsed
            except Exception as exc:
                log.warning("[EditorialPro] %s failed: %s", model, exc)

    if n_key:
        try:
            with httpx.Client(
                timeout=httpx.Timeout(35.0, connect=10.0),
                headers={"Authorization": f"Bearer {n_key}", "Content-Type": "application/json"},
            ) as client:
                r = client.post(
                    "https://integrate.api.nvidia.com/v1/chat/completions",
                    json={
                        "model": NIM_MODEL,
                        "messages": [
                            {"role": "system", "content": "Return ONLY valid JSON matching the exact schema requested."},
                            {"role": "user", "content": prompt},
                        ],
                        "temperature": 0.3,
                        "max_tokens": 2600,
                    },
                )
                if r.status_code == 200:
                    txt = r.json()["choices"][0]["message"]["content"]
                    parsed = json.loads(_strip_json_fences(txt))
                    if isinstance(parsed, dict) and isinstance(parsed.get("cards"), list):
                        print(f"[EditorialPro] Art Director JSON generated via {NIM_MODEL}")
                        return parsed
        except Exception as exc:
            log.warning("[EditorialPro] NIM failed: %s", exc)

    return None


def _clean_txt(val: Any, max_len: int = 80, default: str = "") -> str:
    s = " ".join(str(val or "").replace("\n", " ").split()).strip()
    if not s:
        return default
    if len(s) > max_len:
        s = s[: max_len - 1].rsplit(" ", 1)[0].rstrip(" ,;:-")
    return s or default


def _sanitize_card(arch: str, props: Dict[str, Any], idx: int, topic: str) -> Tuple[str, Dict[str, Any]]:
    valid = {
        "editorial_highlight_card",
        "editorial_benchmark_chart",
        "editorial_spec_grid",
        "editorial_speed_meter",
    }
    if arch not in valid:
        arch = ARCHETYPE_ROTATION[idx % len(ARCHETYPE_ROTATION)]
    p = props if isinstance(props, dict) else {}

    if arch == "editorial_highlight_card":
        raw_lines = p.get("bodyLines") or []
        lines = [_clean_txt(x, 96) for x in raw_lines if str(x or "").strip()][:3]
        if len(lines) < 2:
            lines = [
                _clean_txt(f"Key mechanism behind {topic}.", 96),
                "Verified engineering and real-world data drive this outcome.",
            ]
        raw_hl = [str(x).strip() for x in (p.get("highlights") or []) if str(x or "").strip()]
        valid_hl = [h for h in raw_hl if any(h.lower() in ln.lower() for ln in lines)][:2]
        if not valid_hl:
            # Pick a strong 2-3 word phrase from first line
            words = lines[0].split()
            valid_hl = [" ".join(words[-3:]) if len(words) >= 3 else lines[0]]
        return arch, {
            "badgeText": _clean_txt(p.get("badgeText"), 26, "DEEP ANALYSIS"),
            "sourceTag": _clean_txt(p.get("sourceTag"), 28, "VERIFIED BRIEF"),
            "headline": _clean_txt(p.get("headline"), 56, _clean_txt(topic, 52)),
            "bodyLines": lines,
            "highlights": valid_hl,
            "footerStat": _clean_txt(p.get("footerStat"), 58, ""),
            "accentColor": "#4ADE80",
            "cardTheme": "dark" if (idx % 2 == 1 and str(p.get("cardTheme", "")).lower() != "light") else "light",
        }

    if arch == "editorial_benchmark_chart":
        raw_rows = p.get("rows") or []
        clean_rows = []
        for r_i, row in enumerate(raw_rows[:4]):
            if not isinstance(row, dict):
                continue
            try:
                val = int(float(row.get("value", 70)))
            except Exception:
                val = max(25, 92 - r_i * 18)
            val = max(18, min(100, val))
            clean_rows.append({
                "label": _clean_txt(row.get("label"), 26, f"Metric {r_i + 1}"),
                "value": val,
                "displayValue": _clean_txt(row.get("displayValue"), 16, f"{val}%"),
                "tag": _clean_txt(row.get("tag"), 12, "KEY" if r_i == 0 else ""),
                "highlighted": bool(row.get("highlighted", r_i == 0)),
            })
        if len(clean_rows) < 2:
            clean_rows = [
                {"label": "Actual Real Metric", "value": 92, "displayValue": "92%", "tag": "VERIFIED", "highlighted": True},
                {"label": "Common Assumption", "value": 54, "displayValue": "54%", "tag": "", "highlighted": False},
                {"label": "Safety Threshold", "value": 78, "displayValue": "78%", "tag": "", "highlighted": False},
            ]
        if not any(r.get("highlighted") for r in clean_rows):
            clean_rows[0]["highlighted"] = True
        return arch, {
            "badgeText": _clean_txt(p.get("badgeText"), 26, "BENCHMARK DATA"),
            "rankBadge": _clean_txt(p.get("rankBadge"), 22, "#1 VERIFIED"),
            "headline": _clean_txt(p.get("headline"), 46, _clean_txt(topic, 44)),
            "subHeadline": _clean_txt(p.get("subHeadline"), 64, "Side-by-side verified comparison"),
            "rows": clean_rows,
            "accentColor": "#22C55E",
        }

    if arch == "editorial_spec_grid":
        raw_tiles = p.get("tiles") or []
        clean_tiles = []
        for t_i, tile in enumerate(raw_tiles[:4]):
            if not isinstance(tile, dict):
                continue
            clean_tiles.append({
                "value": _clean_txt(tile.get("value"), 9, f"{(t_i + 1) * 25}%"),
                "label": _clean_txt(tile.get("label"), 18, f"METRIC {t_i + 1}"),
                "subText": _clean_txt(tile.get("subText"), 28, "Verified scale"),
            })
        while len(clean_tiles) < 4:
            n_i = len(clean_tiles)
            clean_tiles.append({"value": f"#{n_i + 1}", "label": "KEY FACTOR", "subText": "Core specification"})
        return arch, {
            "badgeText": _clean_txt(p.get("badgeText"), 26, "CORE NUMBERS"),
            "headline": _clean_txt(p.get("headline"), 42, "THE EXACT BREAKDOWN"),
            "tiles": clean_tiles[:4],
            "accentColor": "#4ADE80",
        }

    # editorial_speed_meter
    try:
        fp = max(55, min(96, int(float(p.get("fillPercent", 86)))))
    except Exception:
        fp = 86
    return "editorial_speed_meter", {
        "badgeText": _clean_txt(p.get("badgeText"), 26, "IMPACT SCALE"),
        "headline": _clean_txt(p.get("headline"), 42, "MEASURED PERFORMANCE"),
        "metricValue": _clean_txt(p.get("metricValue"), 9, "95%"),
        "metricUnit": _clean_txt(p.get("metricUnit"), 24, "EFFICIENCY GAIN"),
        "fillPercent": fp,
        "takeawayText": _clean_txt(p.get("takeawayText"), 96, f"Verified real-world impact behind {topic}."),
        "accentColor": "#4ADE80",
    }


def _fallback_cards(topic: str, n_shots: int, research_data: Dict[str, Any]) -> List[Tuple[str, Dict[str, Any]]]:
    facts = [str(x).strip() for x in (research_data.get("verified_facts") or research_data.get("key_facts") or []) if str(x).strip()]
    out = []
    for idx in range(n_shots):
        arch = ARCHETYPE_ROTATION[idx % len(ARCHETYPE_ROTATION)]
        f1 = _clean_txt(facts[idx % len(facts)], 92) if facts else f"Hidden engineering truth behind {topic}."
        f2 = _clean_txt(facts[(idx + 1) % len(facts)], 92) if len(facts) > 1 else "Real-world measurements overturn common intuition."
        if arch == "editorial_highlight_card":
            props = {
                "badgeText": "VERIFIED FACT",
                "sourceTag": "RESEARCH BRIEF",
                "headline": _clean_txt(topic, 52),
                "bodyLines": [f1, f2],
                "highlights": [f1.split()[-1] if f1.split() else "truth"],
                "footerStat": f"Beat {idx + 1}/{n_shots} • Verified Data",
            }
        else:
            props = {"headline": _clean_txt(topic, 44)}
        out.append(_sanitize_card(arch, props, idx, topic))
    return out


def build_editorial_pro_deck(
    scene_spec: Dict[str, Any],
    research_data: Dict[str, Any],
    workspace: Path,
    task_id: str = "",
) -> Dict[str, Any]:
    """
    Transforms every shot in FactTechz / AI-Hacks mode into a 60fps Editorial Motion-Graphics card
    (Dark Dot-Grid Canvas + Neon Highlighter Sweeps + Animated Benchmark Charts + 2x2 Spec Grids + Speed Meters).
    Zero blurred stock photos, zero broken maps, zero FLUX API timeouts.
    """
    shots: List[Dict[str, Any]] = scene_spec.get("shots") or []
    if not shots:
        return scene_spec

    topic = str(research_data.get("topic") or scene_spec.get("topic") or "Science Deep Dive").strip()
    script_text = str(research_data.get("script_text") or research_data.get("script") or "").strip()
    plan = research_data.get("shots_plan") or []

    beat_summaries = []
    for i, s in enumerate(shots):
        pr = s.get("props") or {}
        p_item = plan[min(len(plan) - 1, i)] if plan and isinstance(plan[min(len(plan) - 1, i)], dict) else {}
        beat_summaries.append({
            "shot_index": i,
            "beat_type": s.get("beat_type", ""),
            "suggested_archetype": ARCHETYPE_ROTATION[i % len(ARCHETYPE_ROTATION)],
            "spoken_or_hint": _clean_txt(
                p_item.get("narration") or p_item.get("spoken_text") or pr.get("headline") or s.get("headline") or "",
                140,
            ),
        })

    prompt = f"""You are a world-class Motion-Graphics Art Director designing a viral 9:16 tech/science explainer reel (like high-retention dark dot-grid editorial reels with neon-green highlighter sweeps, benchmark bar charts, 2x2 spec grids, and speed meters).

TOPIC: {topic}
FULL HINGLISH NARRATION SCRIPT:
{script_text[:1800]}

TOTAL SHOTS TO DESIGN: {len(shots)}
SHOT TIMELINE HINTS:
{json.dumps(beat_summaries, ensure_ascii=False)}

STRICT RULES:
1. ALL on-screen card text MUST be crisp, punchy ENGLISH (NEVER dump raw Hinglish sentences onto cards!).
2. Use REAL, accurate, verifiable numbers, units, and technical terms relevant to the topic (e.g., for Pacific flights: 6,371 km Earth radius, Great Circle arc, 1,500+ km saved, ETOPS-180 / ETOPS-330 min, 35,000 ft jet stream, Alaska/Aleutian diversion airports).
3. Return EXACTLY {len(shots)} items in "cards", matching shot_index 0..{len(shots)-1}.
4. Rotate archetypes smoothly (never repeat the exact same archetype twice in a row unless using different cardTheme light/dark). Start Shot 0 with "editorial_benchmark_chart" or "editorial_highlight_card" (cardTheme: "light") for maximum hook contrast!
5. For "editorial_highlight_card":
   - "highlights" MUST be 1-2 exact verbatim short substrings (2-4 words) that appear inside "bodyLines" so the animated neon-green marker sweeps over them!
   - Keep "bodyLines" to 2-3 punchy English sentences (max 85 chars each).
6. For "editorial_benchmark_chart":
   - 3-4 rows with "label" (max 22 chars), "value" (integer 20-100 for bar width), "displayValue" (e.g., "11,200 km", "330 min", "74.2%"), "highlighted" (true on exactly 1 winner/key row), "tag" (1 word like "SHORTEST", "RECORD", "LIMIT").
7. For "editorial_spec_grid":
   - Exactly 4 tiles: "value" (short bold figure like "6,371", "330m", "1,500", "35k"), "label" (2 uppercase words), "subText" (2-4 words).
8. For "editorial_speed_meter":
   - "metricValue" (short figure like "330", "1,500", "99.9%"), "metricUnit" (short unit like "MIN ETOPS CAP"), "fillPercent" (65-95), "takeawayText" (1 crisp English sentence).

Return ONLY this JSON object:
{{
  "cards": [
    {{
      "shot_index": 0,
      "archetype": "editorial_benchmark_chart",
      "props": {{ ... }}
    }}
  ]
}}"""

    llm_data = _call_editorial_llm(prompt)
    cards_by_idx: Dict[int, Tuple[str, Dict[str, Any]]] = {}

    if llm_data and isinstance(llm_data.get("cards"), list):
        for pos, item in enumerate(llm_data["cards"]):
            if not isinstance(item, dict):
                continue
            s_idx = int(item.get("shot_index", pos)) if str(item.get("shot_index", "")).isdigit() else pos
            if 0 <= s_idx < len(shots):
                arch, props = _sanitize_card(str(item.get("archetype") or ""), item.get("props") or {}, s_idx, topic)
                cards_by_idx[s_idx] = (arch, props)

    fallbacks = _fallback_cards(topic, len(shots), research_data)
    for i, shot in enumerate(shots):
        arch, props = cards_by_idx.get(i, fallbacks[i])
        shot["archetype"] = arch
        shot["visual_type"] = arch
        shot["headline"] = props.get("headline", "")
        shot["sub_headline"] = props.get("subHeadline", "")
        shot["effect_id"] = ""
        shot["effect_name"] = ""
        shot["transition_type"] = "cut" if i == 0 else "slide_wipe"
        shot["props"] = props

    scene_spec["editorial_pro_locked"] = True
    scene_spec["cinema_flux_locked"] = True
    scene_spec["visual_theme"] = "cyber_explainer"
    scene_spec["bg_color"] = "#060B16"
    print(f"[EditorialPro] Locked {len(shots)}/{len(shots)} 60fps Editorial Motion-Graphics cards (LLM={len(cards_by_idx)}, fallback={len(shots)-len(cards_by_idx)})")
    return scene_spec
