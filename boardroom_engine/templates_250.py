"""300 Real Multi-Category Editorial Templates backed by Remotion `V2ShortStudio` (Zero 3D Mix).

Combines:
  - 6 real V2StudioComposition architectures
  - 10 real V2StudioComposition HD color palettes
  - 5 curated (caption_engine, motion_pack) pairings
  = 300 genuinely distinct readymade video-level templates (ED-001 .. ED-300),
plus 28 pure-editorial shot archetypes (strictly excluding 3D blender/manim/three_d)
and custom template persistence for the Studio UI.
"""
from __future__ import annotations

import colorsys
import hashlib
import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from PIL import Image

ROOT_DIR = Path(__file__).resolve().parent.parent
CUSTOM_TEMPLATES_PATH = ROOT_DIR / "boardroom_output" / "custom_templates.json"

# 3D archetypes strictly forbidden in the Editorial Real-Media section
FORBIDDEN_3D_ARCHETYPES = frozenset({
    "blender_3d_scene", "manim_explainer", "three_d_explainer", "three_d_globe",
})

# 28 real pure-editorial shot archetypes supported by V2StudioComposition.tsx
EDITORIAL_ARCHETYPES_V2: List[str] = [
    "real_video", "real_photo", "headline_cutout", "editorial_highlight",
    "news_collage", "web_evidence", "proof_card", "brand_collage",
    "map_zoom", "stat_card", "split_compare", "spec_grid",
    "timeline_reveal", "cinematic_scene", "speedometer_gauge", "flow_blueprint",
    "spotlight_anatomy", "world_clock", "calendar_blocks", "radar_sim",
    "nation_nodes", "true_chart", "tier_scale", "concept_vs",
    "ai_search_highlight", "donut_breakdown", "horizontal_bar_vs", "ranked_table_zoom",
    "hand_date_circle", "report_bars_zoom",
    "vintage_front_page", "newspaper_stack_spread", "folded_newspaper_stack",
]

# Archetypes that can cleanly render rich data/UI even without a standalone photo
DATA_CAPABLE_ARCHETYPES = frozenset({
    "stat_card", "split_compare", "spec_grid", "timeline_reveal", "map_zoom",
    "speedometer_gauge", "flow_blueprint", "world_clock", "calendar_blocks",
    "true_chart", "tier_scale", "concept_vs", "donut_breakdown",
    "horizontal_bar_vs", "ranked_table_zoom", "hand_date_circle", "report_bars_zoom",
})

ARCHITECTURES_V2: List[Dict[str, str]] = [
    {"id": "vox_editorial", "label": "Vox Editorial", "category": "Explainer & Docu"},
    {"id": "apple_bento", "label": "Apple Bento Glass", "category": "Tech & Modern"},
    {"id": "newsroom_split", "label": "Newsroom Split", "category": "Breaking News"},
    {"id": "noir_dossier", "label": "Noir Dossier", "category": "Investigative"},
    {"id": "fullbleed_kinetic", "label": "Full-Bleed Kinetic", "category": "Viral Reels"},
    {"id": "modern_creator", "label": "Modern Creator", "category": "Creator & Story"},
]

PALETTES_V2: List[Dict[str, str]] = [
    {"id": "gold_obsidian", "label": "Gold Obsidian", "accent": "#F59E0B", "secondary": "#FDE68A", "mood": "historical_docu", "grad": "linear-gradient(135deg,#0f172a,#291d0a 58%,#090a0f)"},
    {"id": "vox_crimson", "label": "Vox Crimson", "accent": "#EF4444", "secondary": "#FCA5A5", "mood": "breaking_news", "grad": "linear-gradient(135deg,#180c14,#3f0d19 58%,#09080c)"},
    {"id": "cyan_indigo", "label": "Cyan Indigo", "accent": "#38BDF8", "secondary": "#818CF8", "mood": "tech_science", "grad": "linear-gradient(135deg,#0b132b,#1c2541 58%,#050914)"},
    {"id": "saffron_emerald", "label": "Saffron Emerald", "accent": "#FF9933", "secondary": "#10B981", "mood": "india_story", "grad": "linear-gradient(135deg,#241508,#141820 55%,#082014)"},
    {"id": "lime_cobalt", "label": "Lime Cobalt", "accent": "#84CC16", "secondary": "#3B82F6", "mood": "geopolitics", "grad": "linear-gradient(135deg,#091226,#102a43 58%,#07140a)"},
    {"id": "amber_ruby", "label": "Amber Ruby", "accent": "#FB923C", "secondary": "#F43F5E", "mood": "human_story", "grad": "linear-gradient(135deg,#241208,#3b0d1e 58%,#0f0708)"},
    {"id": "warm_terracotta", "label": "Warm Terracotta", "accent": "#EA580C", "secondary": "#FDBA74", "mood": "archival_press", "grad": "linear-gradient(135deg,#26160d,#432011 58%,#120a06)"},
    {"id": "violet_cyber", "label": "Violet Cyber", "accent": "#A78BFA", "secondary": "#22D3EE", "mood": "ai_future", "grad": "linear-gradient(135deg,#130d26,#28184f 58%,#080512)"},
    {"id": "emerald_vault", "label": "Emerald Vault", "accent": "#10B981", "secondary": "#6EE7B7", "mood": "finance_econ", "grad": "linear-gradient(135deg,#071a17,#0a2e25 58%,#040c0a)"},
    {"id": "parchment_bronze", "label": "Parchment Bronze", "accent": "#D97706", "secondary": "#FEF3C7", "mood": "investigative", "grad": "linear-gradient(135deg,#261c11,#3d2c19 58%,#140e08)"},
]

STYLE_COMBOS: List[Dict[str, str]] = [
    {"code": "C1", "caption_engine": "clean_stroke", "motion_pack": "editorial_snap", "label": "Crisp Stroke · Snap"},
    {"code": "C2", "caption_engine": "karaoke_bar", "motion_pack": "documentary_drift", "label": "Karaoke Bar · Drift"},
    {"code": "C3", "caption_engine": "floating_pill", "motion_pack": "editorial_snap", "label": "Floating Pill · Snap"},
    {"code": "C4", "caption_engine": "editorial_ribbon", "motion_pack": "brutalist_cut", "label": "Editorial Ribbon · Cut"},
    {"code": "C5", "caption_engine": "karaoke_bar", "motion_pack": "cyber_pulse", "label": "Karaoke Bar · Pulse"},
]

SLOT_TO_ARCHETYPES: Dict[str, List[str]] = {
    "hook": ["headline_cutout", "real_video", "real_photo"],
    "news": ["news_collage", "real_video", "editorial_highlight", "web_evidence"],
    "archival": ["real_photo", "news_collage", "hand_date_circle", "proof_card"],
    "proof": ["proof_card", "web_evidence", "editorial_highlight", "real_photo"],
    "data": ["stat_card", "horizontal_bar_vs", "true_chart", "report_bars_zoom"],
    "compare": ["split_compare", "concept_vs", "horizontal_bar_vs"],
    "timeline": ["timeline_reveal", "calendar_blocks", "hand_date_circle"],
    "geo": ["map_zoom", "nation_nodes", "real_photo"],
    "quote": ["editorial_highlight", "proof_card", "real_photo"],
    "outro": ["headline_cutout", "real_photo", "editorial_highlight"],
}


def build_300_template_catalog() -> List[Dict[str, Any]]:
    catalog: List[Dict[str, Any]] = []
    idx = 1
    for arch in ARCHITECTURES_V2:
        for pal in PALETTES_V2:
            for combo in STYLE_COMBOS:
                catalog.append({
                    "template_id": f"ED-{idx:03d}",
                    "title": f"{arch['label']} · {pal['label']} ({combo['label']})",
                    "category": arch["category"],
                    "mood": pal["mood"],
                    "architecture": arch["id"],
                    "palette_id": pal["id"],
                    "caption_engine": combo["caption_engine"],
                    "motion_pack": combo["motion_pack"],
                    "gradient_css": pal["grad"],
                    "palette": {
                        "accent": pal["accent"],
                        "secondary": pal["secondary"],
                        "highlight_bg": pal["accent"],
                        "highlight_text": "#090D16",
                        "banner_bg": "rgba(9,13,22,0.84)",
                        "text": "#F8FAFC",
                    },
                    "is_custom": False,
                })
                idx += 1
    return catalog


TEMPLATE_CATALOG_300: List[Dict[str, Any]] = build_300_template_catalog()
TEMPLATE_CATALOG_250: List[Dict[str, Any]] = TEMPLATE_CATALOG_300


def load_custom_templates() -> List[Dict[str, Any]]:
    if not CUSTOM_TEMPLATES_PATH.is_file():
        return []
    try:
        data = json.loads(CUSTOM_TEMPLATES_PATH.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except Exception:
        return []


def save_custom_template(tpl: Dict[str, Any]) -> Dict[str, Any]:
    items = load_custom_templates()
    tid = str(tpl.get("template_id") or f"CUST-{len(items)+1:03d}").strip()
    clean = {
        "template_id": tid,
        "title": str(tpl.get("title") or tid).strip(),
        "category": str(tpl.get("category") or "Custom").strip(),
        "mood": str(tpl.get("mood") or "historical_docu").strip(),
        "architecture": str(tpl.get("architecture") or "vox_editorial").strip(),
        "palette_id": str(tpl.get("palette_id") or "gold_obsidian").strip(),
        "caption_engine": str(tpl.get("caption_engine") or "clean_stroke").strip(),
        "motion_pack": str(tpl.get("motion_pack") or "editorial_snap").strip(),
        "gradient_css": str(tpl.get("gradient_css") or PALETTES_V2[0]["grad"]).strip(),
        "is_custom": True,
    }
    items = [x for x in items if x.get("template_id") != tid]
    items.insert(0, clean)
    CUSTOM_TEMPLATES_PATH.parent.mkdir(parents=True, exist_ok=True)
    CUSTOM_TEMPLATES_PATH.write_text(json.dumps(items, indent=2, ensure_ascii=False), encoding="utf-8")
    return clean


# 5 genuinely distinct master layout styles (replacing 300 blue-box color-swaps)
MASTER_STYLE_PRESETS: Dict[str, Dict[str, Any]] = {
    "newspaper_cream": {
        "master_style": "newspaper_cream",
        "architecture": "vox_editorial",
        "palette_id": "vox_crimson",
        "is_light_surface": True,
        "header_style": "newsroom_ticker",
        "caption_engine": "editorial_ribbon",
        "motion_pack": "editorial_snap",
        "effect_rotation": ["torn_paper", "magnifying_reveal", "fullbleed_depth", "diagonal_split", "kinetic_type", "parallax_cutout"],
    },
    "newspaper_noir": {
        "master_style": "newspaper_noir",
        "architecture": "noir_dossier",
        "palette_id": "gold_obsidian",
        "is_light_surface": False,
        "header_style": "dossier_tab",
        "caption_engine": "karaoke_bar",
        "motion_pack": "documentary_drift",
        "effect_rotation": ["evidence_pin", "spotlight_focus", "torn_paper", "magnifying_reveal", "fullbleed_depth", "kinetic_type"],
    },
    "docu_kinetic": {
        "master_style": "docu_kinetic",
        "architecture": "fullbleed_kinetic",
        "palette_id": "cyan_indigo",
        "is_light_surface": False,
        "header_style": "minimal_bar",
        "caption_engine": "clean_stroke",
        "motion_pack": "cyber_pulse",
        "effect_rotation": ["fullbleed_depth", "parallax_cutout", "spotlight_focus", "magnifying_reveal", "kinetic_type", "diagonal_split"],
    },
    "briefing_finance": {
        "master_style": "briefing_finance",
        "architecture": "newsroom_split",
        "palette_id": "emerald_vault",
        "is_light_surface": True,
        "header_style": "editorial_rule",
        "caption_engine": "editorial_ribbon",
        "motion_pack": "editorial_snap",
        "effect_rotation": ["diagonal_split", "magnifying_reveal", "fullbleed_depth", "kinetic_type", "parallax_cutout", "torn_paper"],
    },
    "pulse_sports": {
        "master_style": "pulse_sports",
        "architecture": "modern_creator",
        "palette_id": "amber_ruby",
        "is_light_surface": False,
        "header_style": "minimal_bar",
        "caption_engine": "floating_pill",
        "motion_pack": "brutalist_cut",
        "effect_rotation": ["spotlight_focus", "diagonal_split", "fullbleed_depth", "parallax_cutout", "kinetic_type", "magnifying_reveal"],
    },
}

NICHE_DEFAULT_ARCH: Dict[str, Tuple[str, str]] = {
    "tech_ai": ("fullbleed_kinetic", "violet_cyber"),
    "ai_future": ("fullbleed_kinetic", "violet_cyber"),
    "tech_science": ("fullbleed_kinetic", "cyan_indigo"),
    "space_science": ("fullbleed_kinetic", "cyan_indigo"),
    "science_mystery": ("fullbleed_kinetic", "cyan_indigo"),
    "health_medical": ("fullbleed_kinetic", "lime_cobalt"),
    "health_brain": ("fullbleed_kinetic", "lime_cobalt"),
    "sports_win": ("modern_creator", "amber_ruby"),
    "cricket_sports": ("modern_creator", "amber_ruby"),
    "sports": ("modern_creator", "amber_ruby"),
    "finance_econ": ("newsroom_split", "emerald_vault"),
    "finance_business": ("newsroom_split", "emerald_vault"),
    "historical_docu": ("vox_editorial", "parchment_bronze"),
    "history_untold": ("vox_editorial", "parchment_bronze"),
    "archival_press": ("vox_editorial", "vox_crimson"),
    "crime": ("noir_dossier", "gold_obsidian"),
    "crime_scam": ("noir_dossier", "gold_obsidian"),
    "crime_mystery": ("noir_dossier", "gold_obsidian"),
    "investigative": ("noir_dossier", "gold_obsidian"),
    "geopolitics": ("noir_dossier", "lime_cobalt"),
    "india_geopolitics": ("noir_dossier", "lime_cobalt"),
    "breaking_news": ("vox_editorial", "vox_crimson"),
    "india_story": ("vox_editorial", "saffron_emerald"),
    "human_story": ("vox_editorial", "warm_terracotta"),
}

_NICHE_TO_MASTER: Dict[str, str] = {
    "tech_ai": "docu_kinetic",
    "ai_future": "docu_kinetic",
    "tech_science": "docu_kinetic",
    "space_science": "docu_kinetic",
    "science_mystery": "docu_kinetic",
    "health_medical": "docu_kinetic",
    "health_brain": "docu_kinetic",
    "sports_win": "pulse_sports",
    "cricket_sports": "pulse_sports",
    "sports": "pulse_sports",
    "finance_econ": "briefing_finance",
    "finance_business": "briefing_finance",
    "historical_docu": "newspaper_cream",
    "history_untold": "newspaper_cream",
    "archival_press": "newspaper_cream",
    "breaking_news": "newspaper_cream",
    "india_story": "newspaper_cream",
    "human_story": "newspaper_cream",
    "crime": "newspaper_noir",
    "crime_scam": "newspaper_noir",
    "crime_mystery": "newspaper_noir",
    "investigative": "newspaper_noir",
    "geopolitics": "newspaper_noir",
    "india_geopolitics": "newspaper_noir",
}

_CREAM_TRIGGER_RE = re.compile(r"\b(warns|sebi|cautions|ban|rbi|court|verdict|rule|rules|tax|budget|launch|policy|parliament|bill|archive|history)\b", re.I)
_NOIR_TRIGGER_RE = re.compile(r"\b(scam|fraud|crime|murder|arrest|heist|spy|espionage|war|missile|mafia|cartel|laundering|exposed|secret|conspiracy)\b", re.I)


def resolve_master_style(canonical_niche: str, topic: str = "") -> str:
    t = str(topic or "")
    if _NOIR_TRIGGER_RE.search(t):
        return "newspaper_noir"
    if _CREAM_TRIGGER_RE.search(t):
        return "newspaper_cream"
    return _NICHE_TO_MASTER.get(str(canonical_niche or "").strip().lower(), "docu_kinetic")

_TOPIC_PROFILE_RULES: Tuple[Tuple[str, re.Pattern[str]], ...] = (
    ("space_science", re.compile(r"\b(space|nasa|isro|rocket|gaganyaan|chandrayaan|mars|moon|galaxy|black hole|james webb|telescope|astronomy|orbit|satellite|asteroid|exoplanet|cosmos|universe|quantum|cern|relativity)\b", re.I)),
    ("health_medical", re.compile(r"\b(health|brain|sleep|dopamine|neuron|neuroscience|heart|medical|doctor|disease|cancer|dna|diet|fitness|muscle|mental|stress|cortisol|longevity|hospital|medicine|organ)\b", re.I)),
    ("sports_win", re.compile(r"\b(cricket|ipl|bcci|kohli|rohit|dhoni|bumrah|world cup|fifa|champions league|olympics|medal|stadium|tournament|match|goal|wicket|tennis|formula 1|f1|athlete|sports)\b", re.I)),
    ("crime_mystery", re.compile(r"\b(crime|scam|fraud|murder|arrest|heist|cartel|mafia|gangster|prison|trial|forensic|cbi|enforcement directorate|money laundering|espionage|conspiracy|mystery|noir|exposed)\b", re.I)),
    ("finance_econ", re.compile(r"\b(rbi|repo rate|inflation|stock|nifty|sensex|fed|bank|loan|emi|rupee|dollar|gdp|tax|budget|investment|tariff|economy|market|ipo|crypto|bitcoin|profit|revenue|crore|billion)\b", re.I)),
    ("tech_ai", re.compile(r"\b(ai|artificial intelligence|llm|gpt|gemini|claude|openai|nvidia|gpu|chip|semiconductor|tsmc|apple|iphone|android|software|robot|humanoid|cyber|algorithm|coding|server|data center|app)\b", re.I)),
    ("historical_docu", re.compile(r"\b(history|historical|ancient|empire|mughal|maratha|british|colonial|dynasty|treaty|freedom|rescue|archival|archive|untold|century|18\d\d|19\d\d)\b", re.I)),
)


def _resolve_canonical_mood(mood: str, topic: str) -> str:
    """Resolve generic/overlapping mood + topic keywords into a distinct visual niche key."""
    m = str(mood or "").strip().lower()
    t = str(topic or "").strip()
    if m in ("space_science", "science_mystery", "health_medical", "health_brain", "sports_win", "cricket_sports", "sports", "crime", "crime_scam", "crime_mystery", "finance_econ", "finance_business", "historical_docu", "history_untold", "tech_ai", "ai_future"):
        if m == "tech_science" and t:
            pass
        else:
            return m
    if t:
        for niche_key, pat in _TOPIC_PROFILE_RULES:
            if pat.search(t):
                return niche_key
    return m or "breaking_news"


def pick_video_profile(mood: str, topic: str = "", template_id: str = "") -> Dict[str, Any]:
    """Pick a complete V2ShortStudio edit profile (by explicit ID or topic-adaptive distinct niche)."""
    all_tpls = load_custom_templates() + TEMPLATE_CATALOG_300
    if template_id:
        for t in all_tpls:
            if t.get("template_id") == template_id:
                return dict(t)
    canonical = _resolve_canonical_mood(mood, topic)
    pref = NICHE_DEFAULT_ARCH.get(canonical) or NICHE_DEFAULT_ARCH.get(str(mood or "").strip().lower())
    cands = [t for t in TEMPLATE_CATALOG_300 if pref and t["architecture"] == pref[0] and t["palette_id"] == pref[1]]
    if not cands:
        cands = [t for t in TEMPLATE_CATALOG_300 if t["mood"] == canonical] or TEMPLATE_CATALOG_300
    h = int(hashlib.sha256(f"{topic}:{canonical}".encode("utf-8", errors="ignore")).hexdigest()[:8], 16)
    picked = dict(cands[h % len(cands)])
    picked["canonical_niche"] = canonical
    ms = resolve_master_style(canonical, topic=topic)
    picked["master_style"] = ms
    picked["is_light_surface"] = bool(MASTER_STYLE_PRESETS[ms]["is_light_surface"])
    picked["effect_rotation"] = list(MASTER_STYLE_PRESETS[ms]["effect_rotation"])
    return picked


def sanitize_archetype(raw: str, slot: str = "proof", shot_index: int = 0) -> str:
    a = str(raw or "").strip().lower()
    if a in EDITORIAL_ARCHETYPES_V2 and a not in FORBIDDEN_3D_ARCHETYPES:
        return a
    pool = SLOT_TO_ARCHETYPES.get(slot, ["real_photo", "editorial_highlight"])
    return pool[shot_index % len(pool)]


def _rgb_to_hex(rgb: Tuple[int, int, int]) -> str:
    return "#{:02X}{:02X}{:02X}".format(*[max(0, min(255, int(c))) for c in rgb])


def extract_adaptive_gradient_palette(image_path: Path, fallback_palette: Dict[str, str]) -> Dict[str, Any]:
    if not image_path or not image_path.is_file():
        return {"palette": fallback_palette, "gradient_css": PALETTES_V2[0]["grad"], "photo_luma": 0.3}
    try:
        with Image.open(image_path) as im:
            rgb_sm = im.convert("RGB").resize((64, 64))
            pixels = list(rgb_sm.get_flattened_data() if hasattr(rgb_sm, "get_flattened_data") else rgb_sm.getdata())
        avg_r = sum(p[0] for p in pixels) / len(pixels)
        avg_g = sum(p[1] for p in pixels) / len(pixels)
        avg_b = sum(p[2] for p in pixels) / len(pixels)
        luma = (0.299 * avg_r + 0.587 * avg_g + 0.114 * avg_b) / 255.0
        best_rgb = (245, 158, 11)
        best_score = -1.0
        for r, g, b in pixels[::4]:
            _, s, v = colorsys.rgb_to_hsv(r / 255.0, g / 255.0, b / 255.0)
            sc = s * (1.0 - abs(v - 0.65))
            if sc > best_score and s > 0.25 and v > 0.25:
                best_score = sc
                best_rgb = (r, g, b)
        bh, bs, bv = colorsys.rgb_to_hsv(best_rgb[0] / 255.0, best_rgb[1] / 255.0, best_rgb[2] / 255.0)
        acc_hex = _rgb_to_hex(tuple(int(c * 255) for c in colorsys.hsv_to_rgb(bh, min(0.92, max(0.55, bs)), max(0.82, bv))))
        sec_hex = _rgb_to_hex(tuple(int(c * 255) for c in colorsys.hsv_to_rgb((bh + 0.08) % 1.0, max(0.35, bs * 0.6), 0.94)))
        dr, dg, db = tuple(int(c * 255) for c in colorsys.hsv_to_rgb(bh, min(0.45, bs * 0.6), 0.10))
        mid_a = 0.78 if luma > 0.55 else 0.62
        return {
            "photo_luma": round(luma, 3),
            "gradient_css": f"linear-gradient(180deg, rgba({dr},{dg},{db},0.20) 0%, rgba({dr},{dg},{db},{mid_a:.2f}) 60%, rgba({dr},{dg},{db},0.96) 100%)",
            "palette": {
                "accent": acc_hex, "secondary": sec_hex, "highlight_bg": acc_hex,
                "highlight_text": "#090D16", "banner_bg": f"rgba({dr},{dg},{db},0.86)", "text": "#F8FAFC",
            },
        }
    except Exception:
        return {"palette": fallback_palette, "gradient_css": PALETTES_V2[0]["grad"], "photo_luma": 0.35}


def pick_template_for_shot(
    slot: str,
    mood: str,
    shot_index: int,
    image_path: Optional[Path] = None,
    requested_archetype: str = "",
) -> Dict[str, Any]:
    """Return shot-level template metadata synced to a real V2ShortStudio archetype."""
    cands = [t for t in TEMPLATE_CATALOG_300 if t["mood"] == mood] or TEMPLATE_CATALOG_300
    chosen = dict(cands[shot_index % len(cands)])
    chosen["archetype"] = sanitize_archetype(requested_archetype, slot=slot, shot_index=shot_index)
    chosen["slot"] = slot
    if image_path and image_path.is_file():
        adapted = extract_adaptive_gradient_palette(image_path, chosen["palette"])
        chosen["adaptive_palette"] = adapted["palette"]
        chosen["adaptive_gradient_css"] = adapted["gradient_css"]
        chosen["photo_luma"] = adapted["photo_luma"]
    else:
        chosen["adaptive_palette"] = chosen["palette"]
        chosen["adaptive_gradient_css"] = chosen["gradient_css"]
        chosen["photo_luma"] = 0.3
    return chosen