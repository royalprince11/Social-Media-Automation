"""
Shared Studio Settings Cascade & Honest Credential Readiness Checks:
Universal Defaults -> Category/Niche Settings (7 built-in + custom categories) ->
Platform Config (YouTube Shorts & Instagram Reels) -> Per-Run / Per-Draft Overrides.
Persists to BOTH local SQLite/JSON and Supabase (`studio_settings` table + `shorts-vault/_state/studio_settings.json`).
"""
from __future__ import annotations

import copy
import json
import os
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import httpx

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "brain_data"
SETTINGS_LOCAL_PATH = DATA_DIR / "studio_settings.json"
IST = timezone(timedelta(hours=5, minutes=30))


def _sb_url() -> str:
    raw = (os.getenv("SUPABASE_URL") or "").strip().rstrip("/")
    return raw


def _sb_key() -> str:
    return ((os.getenv("SUPABASE_SERVICE_ROLE_KEY") or "").strip() or (os.getenv("SUPABASE_KEY") or "").strip())


def _sb_rest_headers(key: str, extra: Optional[Dict[str, str]] = None) -> Dict[str, str]:
    h = {"apikey": key, "Content-Type": "application/json"}
    if key.startswith("eyJ"):
        h["Authorization"] = f"Bearer {key}"
    if extra:
        h.update(extra)
    return h


def _sb_storage_headers(key: str, extra: Optional[Dict[str, str]] = None) -> Dict[str, str]:
    h = {"apikey": key, "Authorization": f"Bearer {key}", "Content-Type": "application/json"}
    if extra:
        h.update(extra)
    return h


DEFAULT_CATEGORIES: Dict[str, Dict[str, Any]] = {
    "finance_business": {
        "label": "Finance & Business",
        "enabled": True,
        "custom": False,
        "style": "finance_pro",
        "speaker": "shubh",
        "approval_mode": "approval_required",
        "schedule_slots_ist": ["09:00", "19:30"],
        "max_posts_per_day": 2,
        "auto_breaking": False,
        "yt_channel_label": "Finance & Business Shorts",
        "yt_category_id": "25",
        "yt_privacy": "unlisted",
        "yt_hashtags": ["#Shorts", "#FinanceIndia", "#BusinessCaseStudy"],
        "ig_account_handle": "",
        "ig_enabled": True,
        "yt_enabled": True,
        "keywords": "India economy, RBI, startups, corporate strategy, valuation",
    },
    "tech_ai": {
        "label": "Tech & AI",
        "enabled": True,
        "custom": False,
        "style": "tech_glass",
        "speaker": "aditya",
        "approval_mode": "approval_required",
        "schedule_slots_ist": ["12:30", "21:00"],
        "max_posts_per_day": 2,
        "auto_breaking": False,
        "yt_channel_label": "Tech & AI Studio",
        "yt_category_id": "28",
        "yt_privacy": "unlisted",
        "yt_hashtags": ["#Shorts", "#AI", "#TechIndia"],
        "ig_account_handle": "",
        "ig_enabled": True,
        "yt_enabled": True,
        "keywords": "OpenAI, Gemini, semiconductors, robotics, AI breakthroughs",
    },
    "india_geopolitics": {
        "label": "India & Geopolitics",
        "enabled": True,
        "custom": False,
        "style": "aevy_doc",
        "speaker": "shubh",
        "approval_mode": "approval_required",
        "schedule_slots_ist": ["18:30"],
        "max_posts_per_day": 1,
        "auto_breaking": False,
        "yt_channel_label": "India Geopolitics Desk",
        "yt_category_id": "25",
        "yt_privacy": "unlisted",
        "yt_hashtags": ["#Shorts", "#Geopolitics", "#India"],
        "ig_account_handle": "",
        "ig_enabled": True,
        "yt_enabled": True,
        "keywords": "India diplomacy, defense deals, corridors, trade routes",
    },
    "breaking_news": {
        "label": "Breaking News",
        "enabled": True,
        "custom": False,
        "style": "aevy_doc",
        "speaker": "aditya",
        "approval_mode": "approval_required",
        "schedule_slots_ist": ["08:30", "17:30"],
        "max_posts_per_day": 2,
        "auto_breaking": True,
        "yt_channel_label": "Breaking News Desk",
        "yt_category_id": "25",
        "yt_privacy": "unlisted",
        "yt_hashtags": ["#Shorts", "#BreakingNews", "#IndiaNews"],
        "ig_account_handle": "",
        "ig_enabled": True,
        "yt_enabled": True,
        "keywords": "Major policy shifts, breaking India updates, big announcements",
    },
    "cricket_sports": {
        "label": "Cricket & Sports",
        "enabled": True,
        "custom": False,
        "style": "viral_fast",
        "speaker": "rahul",
        "approval_mode": "approval_required",
        "schedule_slots_ist": ["16:00", "20:00"],
        "max_posts_per_day": 2,
        "auto_breaking": False,
        "yt_channel_label": "Cricket Tactical Studio",
        "yt_category_id": "17",
        "yt_privacy": "unlisted",
        "yt_hashtags": ["#Shorts", "#Cricket", "#IPL"],
        "ig_account_handle": "",
        "ig_enabled": True,
        "yt_enabled": True,
        "keywords": "BCCI, IPL, Indian Cricket Team, records, tactical moments",
    },
    "science_mystery": {
        "label": "Science & Mystery",
        "enabled": True,
        "custom": False,
        "style": "mystery_dark",
        "speaker": "shubh",
        "approval_mode": "approval_required",
        "schedule_slots_ist": ["11:00", "20:30"],
        "max_posts_per_day": 1,
        "auto_breaking": False,
        "yt_channel_label": "Science & Space Studio",
        "yt_category_id": "28",
        "yt_privacy": "unlisted",
        "yt_hashtags": ["#Shorts", "#ScienceFacts", "#Space"],
        "ig_account_handle": "",
        "ig_enabled": True,
        "yt_enabled": True,
        "keywords": "ISRO, NASA, space anomalies, physics mysteries, deep sea",
    },
    "history_untold": {
        "label": "History Untold",
        "enabled": True,
        "custom": False,
        "style": "mystery_dark",
        "speaker": "shubh",
        "approval_mode": "approval_required",
        "schedule_slots_ist": ["14:00"],
        "max_posts_per_day": 1,
        "auto_breaking": False,
        "yt_channel_label": "Untold History India",
        "yt_category_id": "27",
        "yt_privacy": "unlisted",
        "yt_hashtags": ["#Shorts", "#IndianHistory", "#UntoldHistory"],
        "ig_account_handle": "",
        "ig_enabled": True,
        "yt_enabled": True,
        "keywords": "Archaeology, ancient Indian kingdoms, forgotten inventions",
    },
}


DEFAULT_SETTINGS: Dict[str, Any] = {
    "version": 2,
    "updated_at": "",
    "universal": {
        "default_style": "aevy_doc",
        "default_speaker": "shubh",
        "default_pace": 1.06,
        "target_duration_sec": 52,
        "resolution": "1080x1920",
        "fps": 30,
        "research_freshness": "week",
        "approval_mode": "approval_required",
        "duplicate_guard_days": 30,
        "vision_gate_strict": True,
        "bgm_mix_gain": 0.85,
        "default_platforms": ["youtube", "instagram"],
        "fallback_policy": "Sarvam 402 -> Gemini Flash / Gemini Neural TTS -> Cloudflare Llama / FLUX",
    },
    "platforms": {
        "youtube": {
            "enabled": True,
            "default_privacy": "unlisted",
            "default_language": "hi",
            "self_declared_made_for_kids": False,
            "auto_upload_on_approved": True,
        },
        "instagram": {
            "enabled": True,
            "share_to_feed": True,
            "auto_upload_on_approved": True,
        },
    },
    "categories": copy.deepcopy(DEFAULT_CATEGORIES),
}


def slugify_category(raw: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "_", str(raw or "").strip().lower()).strip("_")
    aliases = {
        "facttechz": "science_mystery",
        "ai_hacks": "tech_ai",
        "news": "breaking_news",
    }
    if s in aliases:
        return aliases[s]
    return s[:48] or "breaking_news"


def deep_merge(base: Dict[str, Any], patch: Dict[str, Any]) -> Dict[str, Any]:
    out = copy.deepcopy(base)
    for k, v in (patch or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = deep_merge(out[k], v)
        else:
            out[k] = copy.deepcopy(v)
    return out


def ensure_settings_shape(raw: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    merged = deep_merge(DEFAULT_SETTINGS, raw if isinstance(raw, dict) else {})
    cats = merged.setdefault("categories", {})
    for k, dv in DEFAULT_CATEGORIES.items():
        if k not in cats or not isinstance(cats[k], dict):
            cats[k] = copy.deepcopy(dv)
        else:
            cats[k] = deep_merge(dv, cats[k])
    return merged


def resolve_effective_settings(
    settings: Dict[str, Any],
    niche: str,
    run_overrides: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Cascade: Universal -> Category -> Platform -> Per-Run Overrides."""
    cfg = ensure_settings_shape(settings)
    uni = cfg["universal"]
    plat = cfg["platforms"]
    cat_key = slugify_category(niche)
    cat = cfg["categories"].get(cat_key) or cfg["categories"].get(niche) or {
        "label": niche.replace("_", " ").title(),
        "style": uni.get("default_style", "aevy_doc"),
        "speaker": uni.get("default_speaker", "shubh"),
        "approval_mode": uni.get("approval_mode", "approval_required"),
        "yt_privacy": plat["youtube"].get("default_privacy", "unlisted"),
        "schedule_slots_ist": ["18:30"],
    }
    ov = {k: v for k, v in (run_overrides or {}).items() if v is not None and v != ""}

    style = str(ov.get("style") or "")
    if not style or style == "auto":
        style = str(cat.get("style") or uni.get("default_style") or "aevy_doc")
    speaker = str(ov.get("speaker") or cat.get("speaker") or uni.get("default_speaker") or "shubh")
    approval_mode = str(ov.get("approval_mode") or cat.get("approval_mode") or uni.get("approval_mode") or "approval_required")
    if approval_mode not in ("auto_publish", "approval_required", "draft_only"):
        approval_mode = "approval_required"
    yt_privacy = str(ov.get("yt_privacy") or cat.get("yt_privacy") or plat["youtube"].get("default_privacy") or "unlisted")
    if yt_privacy not in ("public", "unlisted", "private"):
        yt_privacy = "unlisted"

    platforms = ov.get("platforms")
    if not isinstance(platforms, list) or not platforms:
        platforms = []
        if plat["youtube"].get("enabled", True) and cat.get("yt_enabled", True):
            platforms.append("youtube")
        if plat["instagram"].get("enabled", True) and cat.get("ig_enabled", True):
            platforms.append("instagram")

    return {
        "category": cat_key,
        "category_label": str(cat.get("label") or cat_key),
        "style": style,
        "speaker": speaker,
        "pace": float(ov.get("pace") or uni.get("default_pace") or 1.06),
        "approval_mode": approval_mode,
        "yt_privacy": yt_privacy,
        "yt_category_id": str(cat.get("yt_category_id") or "25"),
        "yt_hashtags": list(cat.get("yt_hashtags") or ["#Shorts"]),
        "schedule_slots_ist": list(cat.get("schedule_slots_ist") or ["18:30"]),
        "max_posts_per_day": int(cat.get("max_posts_per_day") or 2),
        "duplicate_guard_days": int(uni.get("duplicate_guard_days") or 30),
        "platforms": platforms,
        "research_freshness": str(ov.get("research_freshness") or uni.get("research_freshness") or "week"),
    }


def check_platform_credentials(niche: str = "") -> Dict[str, Any]:
    """Honestly evaluate real env/OAuth token presence (NEVER pretends Connected)."""
    sfx = re.sub(r"[^A-Z0-9_]+", "_", str(niche or "").upper()).strip("_")

    yt_cid = (os.getenv("YT_CLIENT_ID") or "").strip()
    yt_sec = (os.getenv("YT_CLIENT_SECRET") or "").strip()
    yt_tok = (os.getenv(f"YT_REFRESH_TOKEN_{sfx}") or "").strip() if sfx else ""
    if not yt_tok:
        yt_tok = (os.getenv("YT_REFRESH_TOKEN") or "").strip()
    yt_missing = []
    if not yt_cid:
        yt_missing.append("YT_CLIENT_ID")
    if not yt_sec:
        yt_missing.append("YT_CLIENT_SECRET")
    if not yt_tok:
        yt_missing.append(f"YT_REFRESH_TOKEN (or YT_REFRESH_TOKEN_{sfx})" if sfx else "YT_REFRESH_TOKEN")

    ig_uid = (os.getenv(f"IG_USER_ID_{sfx}") or "").strip() if sfx else ""
    if not ig_uid:
        ig_uid = (os.getenv("IG_USER_ID") or "").strip()
    ig_tok = (os.getenv(f"IG_ACCESS_TOKEN_{sfx}") or "").strip() if sfx else ""
    if not ig_tok:
        ig_tok = (os.getenv("IG_ACCESS_TOKEN") or "").strip()
    ig_missing = []
    if not ig_uid:
        ig_missing.append(f"IG_USER_ID (or IG_USER_ID_{sfx})" if sfx else "IG_USER_ID")
    if not ig_tok:
        ig_missing.append(f"IG_ACCESS_TOKEN (or IG_ACCESS_TOKEN_{sfx})" if sfx else "IG_ACCESS_TOKEN")

    return {
        "youtube": {
            "configured": not yt_missing,
            "status": "Configured" if not yt_missing else "Token/Setup Needed",
            "missing": yt_missing,
        },
        "instagram": {
            "configured": not ig_missing,
            "status": "Configured" if not ig_missing else "Token/Setup Needed",
            "missing": ig_missing,
        },
    }


def load_studio_settings() -> Dict[str, Any]:
    """Load settings from Supabase Storage/Table first (so Web UI edits apply in CI!), then merge local cache."""
    cloud_raw: Optional[Dict[str, Any]] = None
    sb_u, sb_k = _sb_url(), _sb_key()
    if sb_u and sb_k:
        try:
            with httpx.Client(timeout=10.0) as client:
                r = client.get(
                    f"{sb_u}/rest/v1/studio_settings?id=eq.default&select=settings_json,updated_at",
                    headers=_sb_rest_headers(sb_k),
                )
                if r.status_code == 200 and isinstance(r.json(), list) and r.json():
                    sj = r.json()[0].get("settings_json")
                    if isinstance(sj, str):
                        sj = json.loads(sj)
                    if isinstance(sj, dict):
                        cloud_raw = sj
        except Exception:
            pass
        if cloud_raw is None:
            try:
                with httpx.Client(timeout=10.0) as client:
                    sr = client.get(f"{sb_u}/storage/v1/object/public/shorts-vault/_state/studio_settings.json")
                if sr.status_code == 200:
                    sj = sr.json()
                    if isinstance(sj, dict):
                        cloud_raw = sj
            except Exception:
                pass

    local_raw: Optional[Dict[str, Any]] = None
    if SETTINGS_LOCAL_PATH.is_file():
        try:
            local_raw = json.loads(SETTINGS_LOCAL_PATH.read_text(encoding="utf-8"))
        except Exception:
            local_raw = None

    chosen = cloud_raw or local_raw
    cfg = ensure_settings_shape(chosen)
    SETTINGS_LOCAL_PATH.parent.mkdir(parents=True, exist_ok=True)
    SETTINGS_LOCAL_PATH.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    return cfg


def save_studio_settings(settings: Dict[str, Any]) -> Dict[str, Any]:
    cfg = ensure_settings_shape(settings)
    cfg["updated_at"] = datetime.now(IST).isoformat(timespec="seconds")
    SETTINGS_LOCAL_PATH.parent.mkdir(parents=True, exist_ok=True)
    SETTINGS_LOCAL_PATH.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")

    sb_u, sb_k = _sb_url(), _sb_key()
    res = {"ok": True, "synced_storage": False, "synced_table": False, "error": ""}
    if not (sb_u and sb_k):
        res["error"] = "Supabase credentials missing"
        return res

    payload_bytes = json.dumps(cfg, ensure_ascii=False, indent=2).encode("utf-8")
    try:
        with httpx.Client(timeout=12.0) as client:
            st = client.post(
                f"{sb_u}/storage/v1/object/shorts-vault/_state/studio_settings.json",
                headers=_sb_storage_headers(sb_k, {"x-upsert": "true"}),
                content=payload_bytes,
            )
            res["synced_storage"] = st.status_code in (200, 201)
            if not res["synced_storage"]:
                res["error"] = f"Storage HTTP {st.status_code}: {st.text[:140]}"
            tr = client.post(
                f"{sb_u}/rest/v1/studio_settings?on_conflict=id",
                headers=_sb_rest_headers(sb_k, {"Prefer": "resolution=merge-duplicates,return=minimal"}),
                json=[{"id": "default", "settings_json": cfg, "updated_at": cfg["updated_at"]}],
            )
            res["synced_table"] = tr.status_code in (200, 201, 204)
    except Exception as exc:
        res["ok"] = False
        res["error"] = str(exc)[:180]
    res["ok"] = res["synced_storage"] or res["synced_table"]
    return res
