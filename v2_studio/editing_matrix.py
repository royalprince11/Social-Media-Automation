"""
Anti-Copycat Modular Editing Matrix (V6):
Prevents repetitive AI-template fingerprints across YouTube Shorts / Instagram Reels.
Combines 6 Visual Architectures x 6 Palettes x 4 Caption Engines x 4 Motion Packs x 4 Header Styles
and persists recent layout history so consecutive videos NEVER look identical.
"""
from __future__ import annotations

import hashlib
import json
import os
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List

import httpx

ROOT = Path(__file__).resolve().parents[1]
HISTORY_PATH = ROOT / "brain_data" / "edit_history.json"
IST = timezone(timedelta(hours=5, minutes=30))

ARCHITECTURES = [
    "vox_editorial",
    "apple_bento",
    "newsroom_split",
    "noir_dossier",
    "fullbleed_kinetic",
    "modern_creator",
]

CAPTION_ENGINES = [
    "clean_stroke",
    "karaoke_bar",
    "floating_pill",
    "editorial_ribbon",
]

MOTION_PACKS = [
    "editorial_snap",
    "documentary_drift",
    "cyber_pulse",
    "brutalist_cut",
]

HEADER_STYLES = [
    "minimal_bar",
    "newsroom_ticker",
    "dossier_tab",
    "none_clean",
]

PALETTES = [
    "gold_obsidian",
    "vox_crimson",
    "cyan_indigo",
    "saffron_emerald",
    "lime_cobalt",
    "amber_ruby",
]

NICHE_PREFS: Dict[str, Dict[str, List[str]]] = {
    "breaking_news": {
        "architectures": ["newsroom_split", "vox_editorial", "fullbleed_kinetic", "modern_creator"],
        "palettes": ["vox_crimson", "saffron_emerald", "gold_obsidian", "amber_ruby"],
    },
    "finance_business": {
        "architectures": ["vox_editorial", "apple_bento", "modern_creator", "newsroom_split"],
        "palettes": ["gold_obsidian", "saffron_emerald", "cyan_indigo", "vox_crimson"],
    },
    "tech_ai": {
        "architectures": ["apple_bento", "fullbleed_kinetic", "modern_creator", "vox_editorial"],
        "palettes": ["cyan_indigo", "lime_cobalt", "gold_obsidian", "saffron_emerald"],
    },
    "india_geopolitics": {
        "architectures": ["newsroom_split", "noir_dossier", "vox_editorial", "fullbleed_kinetic"],
        "palettes": ["saffron_emerald", "amber_ruby", "vox_crimson", "gold_obsidian"],
    },
    "science_mystery": {
        "architectures": ["noir_dossier", "fullbleed_kinetic", "apple_bento", "modern_creator"],
        "palettes": ["cyan_indigo", "amber_ruby", "gold_obsidian", "lime_cobalt"],
    },
    "history_untold": {
        "architectures": ["vox_editorial", "noir_dossier", "fullbleed_kinetic", "modern_creator"],
        "palettes": ["amber_ruby", "vox_crimson", "gold_obsidian", "saffron_emerald"],
    },
    "cricket_sports": {
        "architectures": ["fullbleed_kinetic", "modern_creator", "newsroom_split", "apple_bento"],
        "palettes": ["lime_cobalt", "saffron_emerald", "cyan_indigo", "gold_obsidian"],
    },
}


def _load_history() -> List[Dict[str, Any]]:
    items: List[Dict[str, Any]] = []
    if HISTORY_PATH.is_file():
        try:
            d = json.loads(HISTORY_PATH.read_text(encoding="utf-8"))
            if isinstance(d, list):
                items = [x for x in d if isinstance(x, dict)]
        except Exception:
            pass
    if not items:
        sb_url = (os.getenv("SUPABASE_URL") or "").strip().rstrip("/")
        if sb_url:
            try:
                r = httpx.get(f"{sb_url}/storage/v1/object/public/shorts-vault/_state/edit_history.json", timeout=6.0)
                if r.status_code == 200 and isinstance(r.json(), list):
                    items = [x for x in r.json() if isinstance(x, dict)]
            except Exception:
                pass
    return items[-20:]


def _save_history(items: List[Dict[str, Any]]) -> None:
    HISTORY_PATH.parent.mkdir(parents=True, exist_ok=True)
    trimmed = items[-20:]
    HISTORY_PATH.write_text(json.dumps(trimmed, ensure_ascii=False, indent=2), encoding="utf-8")
    sb_url = (os.getenv("SUPABASE_URL") or "").strip().rstrip("/")
    sb_key = ((os.getenv("SUPABASE_SERVICE_ROLE_KEY") or "").strip() or (os.getenv("SUPABASE_KEY") or "").strip())
    if sb_url and sb_key:
        try:
            with httpx.Client(timeout=8.0) as client:
                client.post(
                    f"{sb_url}/storage/v1/object/shorts-vault/_state/edit_history.json",
                    headers={
                        "apikey": sb_key,
                        "Authorization": f"Bearer {sb_key}",
                        "Content-Type": "application/json",
                        "x-upsert": "true",
                    },
                    content=json.dumps(trimmed, ensure_ascii=False).encode("utf-8"),
                )
        except Exception:
            pass


def _pick_non_repeating(pool: List[str], recent: List[str], rng: random.Random) -> str:
    last_1 = set(recent[-1:])
    last_2 = set(recent[-2:])
    fresh2 = [x for x in pool if x not in last_2]
    if fresh2:
        return rng.choice(fresh2)
    fresh1 = [x for x in pool if x not in last_1]
    if fresh1:
        return rng.choice(fresh1)
    return rng.choice(pool)


def select_anti_repeat_edit_profile(
    topic: str,
    niche: str = "",
    style: str = "auto",
    persist: bool = True,
) -> Dict[str, Any]:
    """Choose a visually distinct modular editing DNA guaranteed not to repeat the previous Short."""
    history = _load_history()
    recent_archs = [str(h.get("architecture") or "") for h in history]
    recent_caps = [str(h.get("caption_engine") or "") for h in history]
    recent_mots = [str(h.get("motion_pack") or "") for h in history]
    recent_hdrs = [str(h.get("header_style") or "") for h in history]
    recent_pals = [str(h.get("palette") or "") for h in history]

    seed_str = f"{topic}|{niche}|{style}|{len(history)}|{datetime.now(IST).strftime('%Y%m%d%H%M%S')}"
    rng = random.Random(int(hashlib.sha256(seed_str.encode("utf-8")).hexdigest()[:12], 16))

    pref = NICHE_PREFS.get(niche, {})
    arch_pool = list(pref.get("architectures") or ARCHITECTURES)
    # Include all 6 architectures as fallback if recent history exhausted preferred 4
    full_arch_pool = arch_pool + [a for a in ARCHITECTURES if a not in arch_pool]

    architecture = _pick_non_repeating(arch_pool, recent_archs, rng)
    if recent_archs and architecture == recent_archs[-1]:
        architecture = _pick_non_repeating(full_arch_pool, recent_archs, rng)

    pal_pool = list(pref.get("palettes") or PALETTES)
    palette = _pick_non_repeating(pal_pool, recent_pals, rng)
    caption_engine = _pick_non_repeating(CAPTION_ENGINES, recent_caps, rng)
    motion_pack = _pick_non_repeating(MOTION_PACKS, recent_mots, rng)
    header_style = _pick_non_repeating(HEADER_STYLES, recent_hdrs, rng)

    # Ensure crisp readability on light-paper vox_editorial
    is_light_surface = architecture == "vox_editorial"
    profile = {
        "architecture": architecture,
        "palette": palette,
        "caption_engine": caption_engine,
        "motion_pack": motion_pack,
        "header_style": header_style,
        "is_light_surface": is_light_surface,
        "combo_id": f"{architecture}/{palette}/{caption_engine}/{motion_pack}/{header_style}",
        "created_at_ist": datetime.now(IST).isoformat(timespec="seconds"),
    }

    if persist:
        history.append({"topic": topic[:64], "niche": niche, **profile})
        _save_history(history)

    print(f"[V6-Matrix] Selected Anti-Copycat DNA -> {profile['combo_id']}")
    return profile
