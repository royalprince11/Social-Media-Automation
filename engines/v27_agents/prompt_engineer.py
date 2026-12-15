"""
Agent 1: Domain-Agnostic Prompt Engineer
Works for ANY field (Finance/Business, Tech/AI, Science/Space, Geopolitics, History, General).
Extracts verified metrics/entities/places and crafts tailored specs for Manim, Blender 3D, and FactTechz 2D.
"""
import re
from typing import Dict, List, Tuple

# Global 50+ City & Country Coordinates [lat, lon] for NASA 3D Earth & Glowing Tactical Maps
GLOBAL_GEO_DB: List[Tuple[str, str, Tuple[float, float]]] = [
    ("new delhi", "NEW DELHI", (28.61, 77.21)), ("delhi", "NEW DELHI", (28.61, 77.21)),
    ("mumbai", "MUMBAI", (19.08, 72.88)), ("bengaluru", "BENGALURU", (12.97, 77.59)),
    ("hyderabad", "HYDERABAD", (17.38, 78.48)), ("india", "INDIA", (21.50, 78.96)),
    ("bharat", "INDIA", (21.50, 78.96)), ("tokyo", "TOKYO", (35.69, 139.69)),
    ("japan", "JAPAN", (36.20, 138.25)), ("beijing", "BEIJING", (39.90, 116.40)),
    ("shanghai", "SHANGHAI", (31.23, 121.47)), ("china", "CHINA", (35.86, 104.20)),
    ("taiwan", "TAIWAN", (23.70, 121.00)), ("islamabad", "ISLAMABAD", (33.68, 73.05)),
    ("pakistan", "PAKISTAN", (30.37, 69.35)), ("singapore", "SINGAPORE", (1.35, 103.82)),
    ("indo-pacific", "INDO-PACIFIC", (14.00, 115.00)), ("south korea", "SOUTH KOREA", (35.91, 127.77)),
    ("seoul", "SEOUL", (37.57, 126.98)), ("washington", "WASHINGTON", (38.90, -77.03)),
    ("silicon valley", "SILICON VALLEY", (37.38, -122.08)), ("new york", "NEW YORK", (40.71, -74.00)),
    ("united states", "USA", (37.10, -95.70)), ("america", "USA", (37.10, -95.70)),
    ("usa", "USA", (37.10, -95.70)), ("london", "LONDON", (51.51, -0.13)),
    ("uk", "UK", (54.00, -2.00)), ("europe", "EUROPE", (50.10, 10.20)),
    ("germany", "GERMANY", (51.16, 10.45)), ("france", "FRANCE", (46.23, 2.21)),
    ("paris", "PARIS", (48.86, 2.35)), ("moscow", "MOSCOW", (55.75, 37.62)),
    ("russia", "RUSSIA", (61.52, 105.32)), ("dubai", "DUBAI", (25.20, 55.27)),
    ("uae", "UAE", (23.42, 53.85)), ("saudi arabia", "SAUDI ARABIA", (23.88, 45.08)),
    ("israel", "ISRAEL", (31.05, 34.85)), ("iran", "IRAN", (32.43, 53.69)),
    ("australia", "AUSTRALIA", (-25.27, 133.77)), ("canada", "CANADA", (56.13, -106.35)),
    ("brazil", "BRAZIL", (-14.23, -51.92)), ("africa", "AFRICA", (1.50, 17.50)),
    ("asia", "ASIA", (28.00, 100.60)), ("global", "GLOBAL", (20.00, 20.00)),
]

_STOP_ENTS = {
    "the", "and", "for", "with", "that", "this", "from", "into", "over", "after",
    "before", "when", "what", "why", "how", "more", "most", "very", "mein", "aur",
    "hai", "hain", "par", "nahi", "kya", "gaya", "gayi", "rank", "score", "index",
    "power", "report", "year", "saal", "place", "percent", "billion", "million", "crore",
}

_HINGLISH_WORDS = {
    "mein", "hai", "hain", "ki", "ka", "ke", "ko", "se", "par", "aur", "nahi",
    "kya", "gaya", "gayi", "diya", "sthan", "pichhe", "chhod", "aage", "bharat",
    "duniya", "sabse", "bada", "raha", "rahi", "hoga", "kiye", "liye", "pehle",
    "doosre", "teesre", "solahvein", "kshetra", "sanket", "ban", "ab", "sirf",
}


def detect_domain(topic: str, beats: List[Dict]) -> str:
    blob = (topic + " " + " ".join(str(b.get("caption_text") or "") for b in beats[:4])).lower()
    if re.search(r"\b(ai|llm|gpu|chip|nvidia|openai|apple|google|software|robot|quantum|semiconductor|algorithm|startup|tech|cyber)\b", blob):
        return "tech_ai"
    if re.search(r"\b(gdp|stock|market|ipo|rupee|dollar|rbi|fed|inflation|tax|bank|profit|revenue|bitcoin|crypto|economy|billion|trillion|invest|finance)\b", blob):
        return "finance_business"
    if re.search(r"\b(space|isro|nasa|mars|rocket|physics|dna|brain|body|health|climate|energy|nuclear|battery|science|planet|black hole)\b", blob):
        return "science_space"
    if re.search(r"\b(empire|ancient|king|war|century|history|dynasty|civilization|mughal|british|freedom|archaeology)\b", blob):
        return "history_culture"
    if re.search(r"\b(geopolitic|diplomacy|military|border|navy|indo-pacific|power index|nato|treaty|sanction|pakistan|china|russia|defense|missile)\b", blob):
        return "geopolitics"
    return "general"


def is_hinglish(text: str) -> bool:
    toks = re.findall(r"[a-z]+", (text or "").lower())
    return sum(1 for t in toks if t in _HINGLISH_WORDS) >= 2


def detect_places_with_coords(blob: str) -> List[Tuple[str, Tuple[float, float]]]:
    low = (blob or "").lower()
    hits = []
    for kw, label, ll in GLOBAL_GEO_DB:
        m = re.search(rf"\b{re.escape(kw)}\b", low)
        if m:
            hits.append((m.start(), label, ll))
    hits.sort(key=lambda x: x[0])
    out, seen = [], set()
    for _, lbl, ll in hits:
        if lbl not in seen:
            seen.add(lbl)
            out.append((lbl, ll))
    return out


def extract_domain_metrics(cleaned: List[Dict], topic: str) -> List[Dict]:
    """Extract (Entity, Value, Display) pairs for ANY domain (Tech, Finance, Science, Geopolitics, History)."""
    pat = re.compile(
        r"\b([A-Z][A-Za-z0-9\-]{1,16}(?:\s+[A-Z][A-Za-z0-9\-]{1,12})?)\b"
        r"[^.?!;\n]{0,36}?"
        r"([\$₹]?\d{1,4}(?:\.\d+)?(?:\s*(?:%|B|T|M|x|bn|tn|cr|km|GHz|nm))?)(?!\w)"
    )
    found = {}
    for b in cleaned:
        txt = f"{b.get('caption_text','')} | {b.get('card_headline','')} | {b.get('stat_label','')} {b.get('stat_value','')}"
        for m in pat.finditer(txt):
            raw_ent = m.group(1).strip()
            low_ent = raw_ent.lower()
            if low_ent in _STOP_ENTS or len(low_ent) < 2:
                continue
            ent = "INDIA" if low_ent == "bharat" else ("USA" if low_ent in ("united states", "america", "us") else raw_ent.upper()[:12])
            disp = m.group(2).strip().upper()
            num_m = re.search(r"\d+(?:\.\d+)?", disp)
            if not num_m:
                continue
            val = float(num_m.group(0))
            if 1990 <= val <= 2035 and val.is_integer() and disp.isdigit():
                continue
            if val <= 0 or val > 100000:
                continue
            if ent not in found or (float(found[ent][0]).is_integer() and not val.is_integer()):
                found[ent] = (val, disp)
    topic_up = (topic or "").upper()
    rows = [
        {"label": k, "value": v[0], "display": v[1], "highlight": (k in topic_up and idx == 0) or (k == "INDIA")}
        for idx, (k, v) in enumerate(sorted(found.items(), key=lambda kv: kv[1][0], reverse=True))
    ]
    if rows and not any(r["highlight"] for r in rows):
        rows[0]["highlight"] = True
    return rows


def extract_year_trend(cleaned: List[Dict]) -> List[Dict]:
    pts = {}
    pat = re.compile(r"\b(19\d\d|20\d\d)\b[^.?!;\n]{0,30}?\b([\$₹]?\d{1,4}(?:\.\d+)?%?)\b")
    for b in cleaned:
        for m in pat.finditer(str(b.get("caption_text") or "")):
            yr = m.group(1)
            raw_v = m.group(2)
            nm = re.search(r"\d+(?:\.\d+)?", raw_v)
            if nm:
                v = float(nm.group(0))
                if not (1900 <= v <= 2035 and v.is_integer()):
                    pts[yr] = (v, raw_v)
    return [{"label": y, "value": pts[y][0], "display": pts[y][1]} for y in sorted(pts.keys())]


def build_manim_brief(beat: Dict, domain: str, topic: str, metrics: List[Dict], trend: List[Dict], slot_idx: int) -> Dict:
    """Prompt Engineer designs a clean, tailored Manim 9:16 animation spec for this exact beat."""
    cap = str(beat.get("caption_text") or "")
    hl = str(beat.get("card_headline") or beat.get("stat_label") or "").strip()
    if not hl or is_hinglish(hl):
        words = [w for w in re.findall(r"[A-Za-z0-9%$₹#.]+", topic) if w.lower() not in _STOP_ENTS]
        hl = " ".join(words[:4]).upper() or "VISUAL BREAKDOWN"

    # Choose best visual template based on beat content
    if len(trend) >= 2 and re.search(r"\b(202[0-9]|growth|rise|jump|trend|shift|year|saal|badha)\b", cap, re.I):
        tmpl = "timeline_evolution"
    elif len(metrics) >= 2 and (slot_idx % 2 == 0 or re.search(r"\b(vs|ahead|rank|score|compare|more|less|billion|percent|top)\b", cap, re.I)):
        tmpl = "metric_compare"
    elif re.search(r"\b(vs|versus|compare|difference|before|after|old|new|drop|gain)\b", cap, re.I) and len(metrics) >= 2:
        tmpl = "split_versus"
    else:
        tmpl = "concept_flow"

    # Build 3 crisp English mechanism steps for concept_flow
    clean_chunks = [c.strip() for c in re.split(r"[,;—–\-]+", hl) if c.strip()]
    m_stat = str(beat.get("stat_value") or "").strip()
    m_lbl = str(beat.get("stat_label") or "").strip()
    steps = [
        {"tag": "01 CATALYST", "text": (clean_chunks[0] if clean_chunks else topic[:22]).upper()[:26]},
        {"tag": "02 MECHANISM", "text": (m_lbl if m_lbl and not is_hinglish(m_lbl) else f"{domain.replace('_', ' ')} SHIFT").upper()[:26]},
        {"tag": "03 RESULT", "text": (f"{m_stat} {m_lbl}".strip() if m_stat else "VERIFIED IMPACT").upper()[:26]},
    ]

    eyebrow_map = {
        "tech_ai": "TECH ARCHITECTURE",
        "finance_business": "MARKET MECHANICS",
        "science_space": "SCIENTIFIC MODEL",
        "history_culture": "HISTORICAL TIMELINE",
        "geopolitics": "STRATEGIC BREAKDOWN",
        "general": "VISUAL EXPLAINER",
    }
    return {
        "template": tmpl,
        "domain": domain,
        "eyebrow": eyebrow_map.get(domain, "VISUAL EXPLAINER"),
        "headline": hl.upper()[:28],
        "accent": "#FACC15",
        "secondary": "#38BDF8",
        "items": trend[:4] if tmpl == "timeline_evolution" else metrics[:4],
        "steps": steps,
        "left_title": metrics[1]["label"] if len(metrics) >= 2 else "BASELINE",
        "left_val": metrics[1]["display"] if len(metrics) >= 2 else "PRIOR",
        "right_title": metrics[0]["label"] if len(metrics) >= 1 else "LEADER",
        "right_val": metrics[0]["display"] if len(metrics) >= 1 else (m_stat or "PEAK"),
        "use_llm_manim": False,  # Deterministic zero-overlap studio templates by default for 100% reliability!
    }


def build_blender_brief(beat: Dict, tmpl: str, topic: str, metrics: List[Dict]) -> Dict:
    places = detect_places_with_coords(f"{beat.get('caption_text','')} {topic}")
    p1, ll1 = places[0] if len(places) >= 1 else ("NEW DELHI", (28.61, 77.21))
    p2, ll2 = next(((p, ll) for p, ll in places[1:] if p != p1), ("INDO-PACIFIC", (14.0, 115.0)))
    hl = str(beat.get("card_headline") or beat.get("stat_label") or topic[:22]).upper()[:22]
    if is_hinglish(hl):
        hl = f"{p1} SPOTLIGHT" if tmpl == "3d_nasa_globe" else "KEY RANKING"
    m_num = re.search(r"(?:rank\s*#?\d+|#\d+|[\$₹]?\d+(?:\.\d+)?%?)", f"{beat.get('stat_value','')} {beat.get('caption_text','')}", re.I)
    metric = (str(beat.get("stat_value") or "").strip() or (m_num.group(0).upper() if m_num else "3D INTEL"))[:14]
    items = metrics[:4] if len(metrics) >= 2 else [
        {"label": p1[:9], "value": 86, "display": metric, "highlight": True},
        {"label": p2[:9], "value": 64, "display": "PEER"},
        {"label": "GLOBAL", "value": 48, "display": "AVG"},
    ]
    return {
        "template": tmpl,
        "headline": hl,
        "subtitle": f"{p1} - {p2}",
        "metric": metric,
        "origin_ll": [ll1[0], ll1[1]],
        "dest_ll": [ll2[0], ll2[1]],
        "items": items,
    }
