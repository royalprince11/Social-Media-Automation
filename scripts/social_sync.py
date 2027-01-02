"""Social Publisher, Analytics Sync, Ranking & Comment Automation (Phase 3B).

100% ZERO-COST lightweight worker designed to run every 2-3 hours on GitHub Actions
(no Remotion/Chromium needed — minimal Actions minutes!) or locally.

Verified API Contracts:
- YouTube Data API v3:
  * Resumable upload: POST https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status
  * Synthetic-media disclosure: `status.containsSyntheticMedia` (bool)
  * Stats: GET https://www.googleapis.com/youtube/v3/videos?part=statistics&id=...
  * Comments: GET /youtube/v3/commentThreads?part=snippet&videoId=...
  * Reply: POST /youtube/v3/comments?part=snippet (`snippet.parentId`, `snippet.textOriginal`)
  * Quota guard: warns/stops safely at 8,200 / 10,000 daily units.
- Instagram Graph API v21.0:
  * Long-lived refresh (<10 days left): GET /v21.0/oauth/access_token?grant_type=fb_exchange_token&fb_exchange_token=...
  * Reels container: POST /v21.0/{ig-id}/media (`media_type=REELS`, `video_url`, `caption`, `share_to_feed=true`)
  * Poll: GET /v21.0/{container-id}?fields=status_code,status -> POST /v21.0/{ig-id}/media_publish (`creation_id`)
  * Stats: GET /v21.0/{media-id}?fields=like_count,comments_count,permalink (+ best-effort /insights)
  * Comments: GET /v21.0/{media-id}/comments & POST /v21.0/{comment-id}/replies (`message`)
- Temp MP4 Transport:
  * Supabase Storage bucket `rendered-videos` (`<job_id>.mp4`), auto-deleted after publishing!

NEVER logs OAuth tokens or secrets.
"""
from __future__ import annotations

import argparse
import json
import random
import re
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import quote

import httpx

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from boardroom_engine.brains import call_agent_json, load_env  # noqa: E402
from boardroom_engine.cloud_sync import _sb_cfg  # noqa: E402
from boardroom_engine.commander import send_telegram_alert  # noqa: E402
from studio_v14 import job_queue  # noqa: E402
from studio_v14.telemetry import emit_event  # noqa: E402

GRAPH_VER = "v21.0"
TEMP_VIDEO_BUCKET = "rendered-videos"
YT_DAILY_QUOTA_SOFT_CAP = 8200
YT_COST_UPLOAD = 1600
YT_COST_COMMENT_REPLY = 50
YT_COST_LIST = 1


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _utc_iso(dt: Optional[datetime] = None) -> str:
    return (dt or _utc_now()).astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _sb_rest(method: str, path_query: str, *, body: Any = None, prefer: str = "", timeout: float = 20.0, env: Optional[Dict[str, str]] = None) -> Tuple[bool, int, Any, str]:
    e = env if env is not None else load_env()
    url, key = _sb_cfg(e)
    if not url or not key:
        return False, 0, None, "supabase_not_configured"
    headers = {"apikey": key, "Authorization": f"Bearer {key}", "Content-Type": "application/json"}
    if prefer:
        headers["Prefer"] = prefer
    try:
        r = httpx.request(method, f"{url}/rest/v1/{path_query.lstrip('/')}", headers=headers, json=body, timeout=timeout)
        data: Any = None
        if r.text.strip():
            try:
                data = r.json()
            except Exception:
                data = r.text[:240]
        if 200 <= r.status_code < 300:
            return True, r.status_code, data, ""
        return False, r.status_code, data, f"HTTP_{r.status_code}:{str(r.text)[:180]}"
    except Exception as exc:
        return False, 0, None, f"{type(exc).__name__}"


# ---------------------------------------------------------------------------
# Temporary Supabase Storage MP4 Transfer (`rendered-videos` bucket)
# ---------------------------------------------------------------------------
def upload_temp_video_for_publish(mp4_path: Path, job_id: str, *, env: Optional[Dict[str, str]] = None) -> Tuple[bool, str]:
    """Upload MP4 to Supabase `rendered-videos` bucket for cloud publishing; returns public URL."""
    e = env if env is not None else load_env()
    url, key = _sb_cfg(e)
    if not url or not key or not Path(mp4_path).is_file():
        return False, "missing_supabase_or_mp4"
    obj = f"{job_id}.mp4"
    endpoint = f"{url}/storage/v1/object/{TEMP_VIDEO_BUCKET}/{obj}"
    try:
        with Path(mp4_path).open("rb") as fh:
            r = httpx.post(
                endpoint,
                headers={"apikey": key, "Authorization": f"Bearer {key}", "Content-Type": "video/mp4", "x-upsert": "true"},
                content=fh.read(),
                timeout=120.0,
            )
        if r.status_code in (200, 201):
            return True, f"{url}/storage/v1/object/public/{TEMP_VIDEO_BUCKET}/{obj}"
        return False, f"HTTP_{r.status_code}:{r.text[:140]}"
    except Exception as exc:
        return False, type(exc).__name__


def delete_temp_video(job_id: str, *, env: Optional[Dict[str, str]] = None) -> bool:
    """Auto-delete published MP4 from `rendered-videos` bucket to stay well inside free-tier storage."""
    e = env if env is not None else load_env()
    url, key = _sb_cfg(e)
    if not url or not key or not job_id:
        return False
    try:
        r = httpx.delete(
            f"{url}/storage/v1/object/{TEMP_VIDEO_BUCKET}/{job_id}.mp4",
            headers={"apikey": key, "Authorization": f"Bearer {key}"},
            timeout=20.0,
        )
        try:
            delete_render_bundle(job_id, env=e)
        except Exception:
            pass
        return r.status_code in (200, 204, 404)
    except Exception:
        return False


def _safe_bundle_obj(job_id: str) -> str:
    sid = re.sub(r"[^A-Za-z0-9_.-]", "_", str(job_id or "").strip())
    return f"bundles/{sid}.zip" if sid else ""


def upload_render_bundle(zip_path: Path, job_id: str, *, env: Optional[Dict[str, str]] = None, max_mb: float = 45.0) -> Tuple[bool, str]:
    """Upload StudioKit render bundle zip for single-beat surgical edits (non-fatal)."""
    e = env if env is not None else load_env()
    url, key = _sb_cfg(e)
    zp = Path(zip_path)
    obj = _safe_bundle_obj(job_id)
    if not (url and key and obj and zp.is_file()):
        return False, "missing_supabase_or_bundle"
    size_b = zp.stat().st_size
    if size_b > int(max_mb * 1024 * 1024):
        return False, f"bundle_too_large:{size_b / (1024*1024):.1f}MB"
    endpoint = f"{url}/storage/v1/object/{TEMP_VIDEO_BUCKET}/{obj}"
    data = zp.read_bytes()
    last_err = "unknown"
    for ctype in ("application/zip", "application/octet-stream"):
        try:
            r = httpx.post(
                endpoint,
                headers={"apikey": key, "Authorization": f"Bearer {key}", "Content-Type": ctype, "x-upsert": "true"},
                content=data,
                timeout=120.0,
            )
            if r.status_code in (200, 201):
                return True, f"{obj} ({size_b / (1024*1024):.1f}MB)"
            last_err = f"HTTP_{r.status_code}:{r.text[:140]}"
            if r.status_code not in (400, 415):
                break
        except Exception as exc:
            last_err = type(exc).__name__
            break
    return False, last_err


def download_render_bundle(job_id: str, dest_zip: Path, *, env: Optional[Dict[str, str]] = None) -> bool:
    """Download saved StudioKit render bundle zip for surgical edit."""
    e = env if env is not None else load_env()
    url, key = _sb_cfg(e)
    obj = _safe_bundle_obj(job_id)
    if not (url and key and obj):
        return False
    try:
        r = httpx.get(
            f"{url}/storage/v1/object/authenticated/{TEMP_VIDEO_BUCKET}/{obj}",
            headers={"apikey": key, "Authorization": f"Bearer {key}"},
            timeout=120.0,
        )
        if r.status_code == 200 and r.content:
            dp = Path(dest_zip)
            dp.parent.mkdir(parents=True, exist_ok=True)
            dp.write_bytes(r.content)
            return True
        return False
    except Exception:
        return False


def delete_render_bundle(job_id: str, *, env: Optional[Dict[str, str]] = None) -> bool:
    """Auto-delete render bundle zip from `rendered-videos` bucket."""
    e = env if env is not None else load_env()
    url, key = _sb_cfg(e)
    obj = _safe_bundle_obj(job_id)
    if not (url and key and obj):
        return False
    try:
        r = httpx.delete(
            f"{url}/storage/v1/object/{TEMP_VIDEO_BUCKET}/{obj}",
            headers={"apikey": key, "Authorization": f"Bearer {key}"},
            timeout=20.0,
        )
        return r.status_code in (200, 204, 404)
    except Exception:
        return False


def _temp_video_public_url(job_id: str, env: Dict[str, str]) -> str:
    url, _ = _sb_cfg(env)
    return f"{url}/storage/v1/object/public/{TEMP_VIDEO_BUCKET}/{job_id}.mp4" if (url and job_id) else ""


# ---------------------------------------------------------------------------
# YouTube Daily Quota Ledger (`system_settings`)
# ---------------------------------------------------------------------------
def _get_yt_quota(env: Dict[str, str]) -> int:
    today = _utc_now().strftime("%Y-%m-%d")
    saved_date = str(job_queue.get_setting("yt_daily_quota_date", "", env=env) or "")
    if saved_date != today:
        job_queue.set_setting("yt_daily_quota_date", today, env=env)
        job_queue.set_setting("yt_daily_quota_used", 0, env=env)
        return 0
    return int(job_queue.get_setting("yt_daily_quota_used", 0, env=env) or 0)


def _add_yt_quota(cost: int, env: Dict[str, str]) -> int:
    cur = _get_yt_quota(env)
    nxt = cur + int(cost)
    job_queue.set_setting("yt_daily_quota_used", nxt, env=env)
    return nxt


# ---------------------------------------------------------------------------
# Token Auto-Refresh (YouTube on-demand, Instagram < 10 days to expiry)
# ---------------------------------------------------------------------------
def _refresh_youtube_token(channel: Dict[str, Any], env: Dict[str, str]) -> Optional[str]:
    exp_s = str(channel.get("token_expires_at") or "")
    if channel.get("access_token") and exp_s:
        try:
            exp_dt = datetime.fromisoformat(exp_s.replace("Z", "+00:00"))
            if exp_dt - _utc_now() > timedelta(minutes=5):
                return str(channel["access_token"])
        except Exception:
            pass
    cid = str(env.get("YT_CLIENT_ID") or "").strip()
    csec = str(env.get("YT_CLIENT_SECRET") or "").strip()
    rt = str(channel.get("refresh_token") or "").strip()
    if not (cid and csec and rt):
        return None
    try:
        r = httpx.post(
            "https://oauth2.googleapis.com/token",
            data={"client_id": cid, "client_secret": csec, "refresh_token": rt, "grant_type": "refresh_token"},
            timeout=20.0,
        )
        if r.status_code != 200:
            return None
        d = r.json()
        tok = str(d.get("access_token") or "")
        if not tok:
            return None
        exp = _utc_iso(_utc_now() + timedelta(seconds=int(d.get("expires_in") or 3500)))
        _sb_rest("PATCH", f"channels?id=eq.{channel['id']}", body={"access_token": tok, "token_expires_at": exp, "updated_at": _utc_iso()}, env=env)
        channel["access_token"] = tok
        channel["token_expires_at"] = exp
        return tok
    except Exception:
        return None


def _refresh_instagram_token_if_due(channel: Dict[str, Any], env: Dict[str, str]) -> Optional[str]:
    tok = str(channel.get("access_token") or "").strip()
    if not tok:
        return None
    exp_s = str(channel.get("token_expires_at") or "")
    needs_refresh = False
    if exp_s:
        try:
            exp_dt = datetime.fromisoformat(exp_s.replace("Z", "+00:00"))
            if exp_dt - _utc_now() < timedelta(days=10):
                needs_refresh = True
        except Exception:
            pass
    if not needs_refresh:
        return tok
    app_id = str(env.get("META_APP_ID") or env.get("FB_APP_ID") or "").strip()
    app_sec = str(env.get("META_APP_SECRET") or env.get("FB_APP_SECRET") or "").strip()
    if not (app_id and app_sec):
        return tok  # Keep using current valid token if app secret isn't present in CI
    try:
        r = httpx.get(
            f"https://graph.facebook.com/{GRAPH_VER}/oauth/access_token",
            params={"grant_type": "fb_exchange_token", "client_id": app_id, "client_secret": app_sec, "fb_exchange_token": tok},
            timeout=20.0,
        )
        if r.status_code == 200:
            d = r.json()
            new_tok = str(d.get("access_token") or "")
            if new_tok:
                exp = _utc_iso(_utc_now() + timedelta(seconds=int(d.get("expires_in") or 60 * 86400)))
                _sb_rest("PATCH", f"channels?id=eq.{channel['id']}", body={"access_token": new_tok, "token_expires_at": exp, "updated_at": _utc_iso()}, env=env)
                channel["access_token"] = new_tok
                channel["token_expires_at"] = exp
                return new_tok
    except Exception:
        pass
    return tok


# ---------------------------------------------------------------------------
# Payload Builders (Exported for Dry-Run & Unit Checks)
# ---------------------------------------------------------------------------
_PUBLIC_DEBUG_LINE_RE = re.compile(
    r"^\s*(?:JOB_ID|JOB\s+ID|RUNNER|TOPIC|NICHE_WORLD|COMPLIANCE|RENDER_MODE|TEMPLATES_USED|"
    r"USED_MEDIA_COUNT|VISION_QA|DURATION_SEC|RENDER|DEBUG|QUEUE_ID|ERROR_LOG|"
    r"LOCAL_WORKER|CLIP_CREDIT|SHA256|PHOTO_ASPECT|VERIFIED\s+SOURCES\s*&\s*ASSET\s+LOG|"
    r"SOURCES\s+USED|EPISODE|PALETTE\s*/\s*STYLE\s*ROTATION|DATE\s+LOCK|LLM_CHECKED|"
    r"LOCAL\s+3D)\s*[:=]|"
    r"^\s*(?:VERIFIED\s+SOURCES\s*&\s*ASSET\s+LOG|SOURCES\s+USED)\s*$",
    re.I,
)
_PUBLIC_DEBUG_INLINE_RE = re.compile(
    r"(?:\b(?:JOB_ID|JOB\s+ID|VISION_QA|RENDER|RENDER_MODE|TEMPLATES_USED|USED_MEDIA_COUNT|"
    r"DURATION_SEC|QUEUE_ID|LLM_CHECKED)\s*[:=]\s*[^|\n]*|"
    r"\b(?:VERIFIED\s+SOURCES\s*&\s*ASSET\s+LOG|SOURCES\s+USED|Palette\s*/\s*Style\s*Rotation|"
    r"Date\s+Lock|LOCAL\s+3D)\b[^|\n]*|"
    r"\b\d+\s*frames\b|\b\d+\s*fps\b|\bscore\s+\d+\s*/\s*100\b)",
    re.I,
)
_INTERNAL_ID_TOKEN_RE = re.compile(r"\b(?:ed_gh|ed_surg|ed_\d{8})[A-Za-z0-9_-]*\b", re.I)
_BAD_OUTLET_NAME_RE = re.compile(
    r"(?:verified\s+sources|asset\s+log|sources\s+used|episode|queue_id|job\s*id|"
    r"\b\d+\s*frames\b|\b\d+\s*fps\b|score\s+\d+|llm_checked|local\s+3d|palette|"
    r"style\s+rotation|date\s+lock|=|"
    r"^(?:puck|kore|aoede|charon|fenrir|orus|zephyr)$)",
    re.I,
)


def sanitize_yt_text(text: str, *, max_len: int = 4900) -> str:
    """Convert ASCII arrows/comparisons to Unicode and strip remaining < or > (prevents YT HTTP 400)."""
    s = str(text or "")
    s = s.replace("->", "→").replace("<-", "←").replace("<=", "≤").replace(">=", "≥")
    s = s.replace("<", "").replace(">", "")
    lines = [re.sub(r"[ \t]{2,}", " ", ln).rstrip() for ln in s.splitlines()]
    out = re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()
    return out[:max_len]


def _sanitize_public_description(desc: str, *, strip_trailing_hashtags: bool = False) -> str:
    """Strip JOB_ID/VISION_QA/RENDER/asset-log debug tokens (and optionally trailing hashtag lines) from descriptions."""
    lines: List[str] = []
    for raw in str(desc or "").splitlines():
        st = raw.strip()
        if st.upper().startswith("PHOTOS_USED:"):
            break
        if _PUBLIC_DEBUG_LINE_RE.match(st):
            continue
        cleaned = _PUBLIC_DEBUG_INLINE_RE.sub("", raw).rstrip()
        cleaned = re.sub(r"\|\s*\|", "|", cleaned).strip()
        if st and not cleaned.strip(" |-•"):
            continue
        lines.append(cleaned)
    # Remove dangling empty "Verified Sources:" header when all source lines were debug tokens
    compact: List[str] = []
    for idx, ln in enumerate(lines):
        if ln.strip().lower() in ("verified sources:", "sources:"):
            nxt = ""
            for j in range(idx + 1, len(lines)):
                if lines[j].strip():
                    nxt = lines[j].strip()
                    break
            nxt_toks = nxt.split()
            if not nxt or (nxt_toks and all(t.startswith("#") for t in nxt_toks)):
                continue
        compact.append(ln)
    if strip_trailing_hashtags:
        while compact:
            tail = compact[-1].strip()
            if not tail:
                compact.pop()
                continue
            toks = tail.split()
            if toks and all(t.startswith("#") for t in toks):
                compact.pop()
                continue
            break
    return sanitize_yt_text("\n".join(compact), max_len=4900)


def build_youtube_video_metadata(seo: Dict[str, Any], compliance: Dict[str, Any], *, is_verified_app: bool = False, requested_privacy: str = "public") -> Dict[str, Any]:
    privacy = requested_privacy if is_verified_app else "private"
    tags = [str(t).lstrip("#") for t in (seo.get("yt_hashtags") or ["#Shorts"]) if str(t).strip()][:10]
    clean_title = sanitize_yt_text(str(seo.get("yt_title") or "Short Update"), max_len=90)
    clean_desc = _sanitize_public_description(str(seo.get("description") or ""))[:4900]
    return {
        "snippet": {
            "title": clean_title,
            "description": clean_desc,
            "tags": tags,
            "categoryId": "25",
        },
        "status": {
            "privacyStatus": privacy,
            "selfDeclaredMadeForKids": False,
            "containsSyntheticMedia": bool(compliance.get("requires_synthetic_disclosure", True)),
        },
    }


def compute_engagement_and_ranks(rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    by_ch: Dict[str, List[Dict[str, Any]]] = {}
    for r in rows:
        views = int(r.get("views") or 0)
        likes = int(r.get("likes") or 0)
        comments = int(r.get("comments_count") or 0)
        r["engagement_rate"] = round(((likes + comments) / float(max(1, views))) * 100.0, 2)
        ck = str(r.get("channel_id") or r.get("platform") or "default")
        by_ch.setdefault(ck, []).append(r)
    for grp in by_ch.values():
        grp.sort(key=lambda x: (int(x.get("views") or 0), float(x.get("engagement_rate") or 0.0)), reverse=True)
        for idx, item in enumerate(grp, 1):
            item["rank_position"] = idx
    return rows


def classify_comment_heuristic(text: str) -> Tuple[str, str]:
    t = str(text or "").strip().lower()
    if any(k in t for k in ("http://", "https://", "free money", "telegram link", "whatsapp +", "dm for promo")):
        return "spam", ""
    if any(k in t for k in ("fake", "bakwas", "worst", "scam", "lies", "fraud", "unsub", "hate", "bekar")):
        return "negative", "Thanks for sharing your view — we cite verified sources in the description and always welcome factual corrections."
    if "?" in t or any(k in t for k in ("how ", "why ", "when ", "kaise", "kya ", "kab ", "source")):
        return "question", "Great question! Full cited sources are in the description — let us know if you want a deep-dive Short on this next!"
    if any(k in t for k in ("great", "nice", "awesome", "superb", "love", "amazing", "best", "mast", "shandar", "op ", "good info")):
        return "positive", "Thank you so much for watching! More crisp data-backed Shorts coming up."
    return "neutral", "Thanks for watching and dropping a comment!"


# [PATCH] Growth Brain helpers: generic comment filter, daily cap & smart IST scheduler
_IST_TZ = timezone(timedelta(hours=5, minutes=30))
_GENERIC_COMMENT_RE = re.compile(
    r"^(nice|good|great|awesome|super|superb|mast|best|op|wow|ok|okay|first|1st|fire|love|lit|bro|bhai|sir|thanks|thank you|thx|tq|true|sahi|correct|agree|yes|no|hmm|wow bro|nice video|good video|great video|good info|nice info|informative|well said|amazing|fantastic|cool|legend|king|jai hind)$",
    re.I,
)
MAX_AUTO_REPLIES_PER_RUN = 5


def _is_generic_short_comment(text: str) -> bool:
    t = str(text or "").strip()
    if not t or "?" in t:
        return False
    words = re.findall(r"[A-Za-z0-9\u0900-\u097F]+", t)
    if not words:
        return True  # emoji/punctuation only
    joined = " ".join(words).lower()
    if len(words) <= 2 and (_GENERIC_COMMENT_RE.match(joined) or all(_GENERIC_COMMENT_RE.match(w) for w in words)):
        return True
    return len(words) == 1 and len(words[0]) <= 3


MIN_POST_SPACING_MIN = 120
AUTO_MODE_MAX_CAP = 8
AUTO_MODE_WINDOWS_IST = [(8, 30), (11, 0), (13, 30), (16, 0), (19, 0), (21, 30)]


def _get_yt_soft_cap(env: Dict[str, str]) -> int:
    try:
        env_sc = int(str(env.get("YT_DAILY_QUOTA_SOFT_CAP") or "").strip())
        if env_sc >= YT_COST_UPLOAD:
            return env_sc
    except Exception:
        pass
    return YT_DAILY_QUOTA_SOFT_CAP


def _get_posting_policy(env: Dict[str, str], default_cap: int = 1) -> Dict[str, Any]:
    """Return dynamic posting policy supporting `daily_post_cap = 'auto'` and legacy integer caps."""
    raw_val: Any = None
    ok, _, rows, _ = _sb_rest("GET", "system_settings?key=eq.daily_post_cap&select=value_json&limit=1", env=env)
    if ok and isinstance(rows, list) and rows:
        raw_val = rows[0].get("value_json")
    if raw_val is None or str(raw_val).strip() == "":
        env_val = str(env.get("DAILY_POST_CAP") or "").strip()
        raw_val = env_val if env_val else default_cap

    is_auto = isinstance(raw_val, str) and raw_val.strip().lower() == "auto"
    soft_cap = _get_yt_soft_cap(env)
    used_quota = 0
    try:
        used_quota = _get_yt_quota(env)
    except Exception:
        used_quota = 0
    remaining_quota = max(0, soft_cap - used_quota)
    quota_remaining_uploads = min(AUTO_MODE_MAX_CAP, remaining_quota // YT_COST_UPLOAD)

    published_today = 0
    try:
        published_today = _count_published_today_ist(env)
    except Exception:
        published_today = 0

    if is_auto:
        daily_cap = min(AUTO_MODE_MAX_CAP, published_today + quota_remaining_uploads)
        return {
            "mode": "auto",
            "raw_value": "auto",
            "daily_cap": int(daily_cap),
            "published_today": int(published_today),
            "remaining_uploads": int(quota_remaining_uploads),
            "yt_quota_used": int(used_quota),
            "yt_quota_soft_cap": int(soft_cap),
            "min_spacing_min": MIN_POST_SPACING_MIN,
        }

    fixed_cap = default_cap
    try:
        n = int(raw_val)
        if 1 <= n <= 10:
            fixed_cap = n
    except Exception:
        pass
    rem_fixed = max(0, min(fixed_cap - published_today, quota_remaining_uploads))
    return {
        "mode": "fixed",
        "raw_value": int(fixed_cap),
        "daily_cap": int(fixed_cap),
        "published_today": int(published_today),
        "remaining_uploads": int(rem_fixed),
        "yt_quota_used": int(used_quota),
        "yt_quota_soft_cap": int(soft_cap),
        "min_spacing_min": MIN_POST_SPACING_MIN,
    }


def _get_daily_post_cap(env: Dict[str, str], default_cap: int = 1) -> int:
    """Backward-compatible helper returning the effective integer ceiling (dynamic when 'auto')."""
    return int(_get_posting_policy(env, default_cap=default_cap)["daily_cap"])


def _compute_smart_slot_ist(
    env: Dict[str, str],
    *,
    skip_today: bool = False,
    exclude_qid: int = 0,
    use_jitter: bool = True,
    urgent: bool = False,
) -> Tuple[str, str]:
    now_utc = _utc_now()
    policy = _get_posting_policy(env, default_cap=1)
    cap = int(policy["daily_cap"])
    is_auto = policy["mode"] == "auto"
    spacing_sec = int(policy["min_spacing_min"]) * 60
    day_counts: Dict[str, set] = {}
    occupied_utc: List[datetime] = []
    past_post_times: List[datetime] = []

    def _add_day(dt_utc: Optional[datetime], key: str) -> None:
        if not dt_utc:
            return
        dk = dt_utc.astimezone(_IST_TZ).strftime("%Y-%m-%d")
        day_counts.setdefault(dk, set()).add(key)

    ok_e, _, eq_rows, _ = _sb_rest(
        "GET",
        "episode_queue?status=in.(scheduled,approved,published)&select=id,status,scheduled_for,completed_at,created_at&order=id.desc&limit=60",
        env=env,
    )
    if ok_e and isinstance(eq_rows, list):
        for r in eq_rows:
            if exclude_qid and int(r.get("id") or 0) == exclude_qid:
                continue
            st = str(r.get("status") or "")
            ref = r.get("scheduled_for") if st == "scheduled" else (r.get("completed_at") or r.get("scheduled_for") or r.get("created_at"))
            dt = _parse_iso_utc(ref)
            if dt:
                _add_day(dt, f"q:{r['id']}")
                occupied_utc.append(dt)
                if st in ("published", "approved"):
                    past_post_times.append(dt)

    ok_p, _, pv_rows, _ = _sb_rest(
        "GET",
        "published_videos?select=queue_id,published_at,engagement_rate&order=published_at.desc&limit=50",
        env=env,
    )
    best_hour: Optional[int] = None
    if ok_p and isinstance(pv_rows, list):
        h_stats: Dict[int, List[float]] = {}
        for v in pv_rows:
            dt = _parse_iso_utc(v.get("published_at"))
            if not dt:
                continue
            if exclude_qid and int(v.get("queue_id") or 0) == exclude_qid:
                continue
            if v.get("queue_id"):
                _add_day(dt, f"q:{v['queue_id']}")
            occupied_utc.append(dt)
            past_post_times.append(dt)
            h = dt.astimezone(_IST_TZ).hour
            h_stats.setdefault(h, []).append(float(v.get("engagement_rate") or 0.0))
        if len(pv_rows) >= 5 and h_stats:
            best_hour = max(h_stats.keys(), key=lambda h: sum(h_stats[h]) / max(1, len(h_stats[h])))

    today_dk = now_utc.astimezone(_IST_TZ).strftime("%Y-%m-%d")
    if urgent and not skip_today and cap > 0 and len(day_counts.get(today_dk, set())) < cap:
        imm_utc = now_utc + timedelta(minutes=2)
        last_post_ok = (not past_post_times) or all((imm_utc - dt).total_seconds() >= spacing_sec for dt in past_post_times if dt <= imm_utc)
        no_conflict = all(abs((odt - imm_utc).total_seconds()) >= spacing_sec for odt in occupied_utc)
        if last_post_ok and no_conflict:
            return _utc_iso(imm_utc), imm_utc.astimezone(_IST_TZ).strftime("%Y-%m-%d %H:%M IST")

    effective_day_cap = max(1, cap)
    start_off = 1 if skip_today else 0
    for day_off in range(start_off, 10):
        base_ist = (now_utc + timedelta(days=day_off)).astimezone(_IST_TZ)
        dk = base_ist.strftime("%Y-%m-%d")
        if day_off == 0 and cap <= 0:
            continue
        if len(day_counts.get(dk, set())) >= effective_day_cap:
            continue
        is_wknd = base_ist.weekday() >= 5
        if is_auto:
            windows = list(AUTO_MODE_WINDOWS_IST)
        else:
            windows = [(19, 30), (10, 30), (21, 15), (14, 0)] if is_wknd else [(19, 30), (21, 0), (8, 30), (13, 0)]
        if best_hour is not None:
            windows.sort(key=lambda w: abs(w[0] - best_hour))
        for hh, mm in windows:
            jitter_min = random.randint(-12, 18) if use_jitter else 0
            jitter_sec = random.randint(0, 49) if use_jitter else 0
            cand_ist = base_ist.replace(hour=hh, minute=mm, second=0, microsecond=0) + timedelta(minutes=jitter_min, seconds=jitter_sec)
            cand_utc = cand_ist.astimezone(timezone.utc)
            if cand_utc < now_utc + timedelta(minutes=20):
                continue
            if any(abs((odt - cand_utc).total_seconds()) < spacing_sec for odt in occupied_utc):
                continue
            return _utc_iso(cand_utc), cand_ist.strftime("%Y-%m-%d %H:%M IST")

    fb = now_utc + timedelta(hours=2)
    return _utc_iso(fb), fb.astimezone(_IST_TZ).strftime("%Y-%m-%d %H:%M IST")


def _count_published_today_ist(env: Dict[str, str]) -> int:
    today_dk = _utc_now().astimezone(_IST_TZ).strftime("%Y-%m-%d")
    seen = set()
    ok_p, _, pv_rows, _ = _sb_rest(
        "GET",
        "published_videos?select=queue_id,published_at&order=published_at.desc&limit=30",
        env=env,
    )
    if ok_p and isinstance(pv_rows, list):
        for v in pv_rows:
            dt = _parse_iso_utc(v.get("published_at"))
            if dt and dt.astimezone(_IST_TZ).strftime("%Y-%m-%d") == today_dk:
                seen.add(f"q:{v.get('queue_id') or v.get('published_at')}")
    ok_e, _, eq_rows, _ = _sb_rest(
        "GET",
        "episode_queue?status=eq.published&select=id,completed_at,created_at&order=id.desc&limit=20",
        env=env,
    )
    if ok_e and isinstance(eq_rows, list):
        for r in eq_rows:
            dt = _parse_iso_utc(r.get("completed_at") or r.get("created_at"))
            if dt and dt.astimezone(_IST_TZ).strftime("%Y-%m-%d") == today_dk:
                seen.add(f"q:{r['id']}")
    return len(seen)


def _last_published_utc(env: Dict[str, str]) -> Optional[datetime]:
    cands: List[datetime] = []
    ok_p, _, pv_rows, _ = _sb_rest("GET", "published_videos?select=published_at&order=published_at.desc&limit=5", env=env)
    if ok_p and isinstance(pv_rows, list):
        for v in pv_rows:
            dt = _parse_iso_utc(v.get("published_at"))
            if dt:
                cands.append(dt)
    ok_e, _, eq_rows, _ = _sb_rest("GET", "episode_queue?status=eq.published&select=completed_at&order=completed_at.desc&limit=5", env=env)
    if ok_e and isinstance(eq_rows, list):
        for r in eq_rows:
            dt = _parse_iso_utc(r.get("completed_at"))
            if dt:
                cands.append(dt)
    return max(cands) if cands else None


def _load_local_seo_fallback(job_id: str) -> Dict[str, Any]:
    jid = str(job_id or "").strip()
    if not jid:
        return {}
    for base_name in ("boardroom_output", "boardroom_out"):
        jdir = ROOT_DIR / base_name / jid
        if not jdir.is_dir():
            continue
        for fname in ("seo_package.json", "seo_pkg.json"):
            fp = jdir / fname
            if fp.is_file():
                try:
                    data = json.loads(fp.read_text(encoding="utf-8"))
                    if isinstance(data, dict) and (data.get("yt_title") or data.get("description")):
                        return data
                except Exception:
                    continue
    return {}


def format_instagram_caption(seo: Dict[str, Any], topic: str = "") -> str:
    """Build clean copy-ready Instagram Reels caption (strips raw long URLs, keeps source names)."""
    s = seo if isinstance(seo, dict) else {}
    hook = re.sub(r"\s+", " ", str(s.get("yt_title") or topic or "").strip())
    raw_desc = str(s.get("description") or "").strip()

    body_lines: List[str] = []
    source_names: List[str] = []
    seen_src: set = set()
    section = "body"
    for ln in raw_desc.splitlines():
        st = ln.strip()
        low = st.lower()
        if low.startswith("disclosures:"):
            section = "disc"
            continue
        if low.startswith("verified sources:") or low.startswith("sources:"):
            section = "src"
            continue
        if section == "body":
            if not st:
                continue
            # Drop pure hashtag tail lines
            tokens = st.split()
            if tokens and all(t.startswith("#") for t in tokens):
                continue
            cleaned = re.sub(r"https?://\S+", "", st)
            cleaned = re.sub(r"\s{2,}", " ", cleaned).strip(" -|•")
            if cleaned:
                body_lines.append(cleaned)
        elif section == "src":
            if not st or st == "...":
                continue
            # Stop collecting sources when hashtag tail begins!
            tokens = st.split()
            if tokens and all(t.startswith("#") for t in tokens):
                section = "tags"
                continue
            if st.upper().startswith("PHOTOS_USED:") or _PUBLIC_DEBUG_LINE_RE.match(st):
                continue
            # Strip any inline debug tokens, hashtags, and internal job IDs before extracting publisher name
            no_dbg = _PUBLIC_DEBUG_INLINE_RE.sub("", st)
            no_dbg = re.sub(r"#\S+", "", no_dbg)
            no_dbg = _INTERNAL_ID_TOKEN_RE.sub("", no_dbg).strip()
            if not no_dbg:
                continue
            # Extract publisher name from patterns like "- Reuters: https://..." or "- photo_01.jpg (Wikimedia Commons): https://..."
            item = re.sub(r"^[-•*]\s*", "", no_dbg)
            paren_m = re.search(r"\(([^()]{2,48})\)", item)
            name = ""
            if paren_m and not re.search(r"https?://", paren_m.group(1)):
                name = paren_m.group(1).strip()
            else:
                no_url = re.sub(r"https?://\S+", "", item).strip(" :-–—|")
                name = no_url.split(":")[0].strip(" -–—|")
            if (
                name
                and len(name) >= 2
                and "#" not in name
                and not _PUBLIC_DEBUG_LINE_RE.match(name + ":")
                and not _BAD_OUTLET_NAME_RE.search(name)
                and not _INTERNAL_ID_TOKEN_RE.search(name)
                and not re.search(r"\.(jpg|jpeg|png|webp|mp4)$", name, re.I)
            ):
                lk = name.lower()
                if lk not in seen_src:
                    seen_src.add(lk)
                    source_names.append(name[:40])
                    if len(source_names) >= 5:
                        continue

    body = "\n".join(body_lines).strip()
    body = re.sub(r"https?://\S+", "", body)
    body = re.sub(r"(?i)#shorts?\b", "", body)
    body = sanitize_yt_text(body, max_len=900)

    tags_raw = s.get("ig_hashtags") if isinstance(s.get("ig_hashtags"), list) and s.get("ig_hashtags") else (s.get("yt_hashtags") if isinstance(s.get("yt_hashtags"), list) else [])
    tags = [
        str(t).strip() for t in tags_raw
        if str(t).strip().startswith("#") and str(t).strip().lower() not in ("#shorts", "#short")
    ][:12]
    if not tags:
        tags = ["#Reels", "#ReelsIndia", "#India", "#HindiReels"]

    parts: List[str] = []
    if hook:
        parts.append(re.sub(r"(?i)#shorts?\b", "", hook).strip())
    if body and body.lower() != hook.lower():
        parts.append(body)
    if source_names:
        parts.append("Sources: " + ", ".join(source_names))
    if bool(s.get("requires_synthetic_disclosure", True)):
        parts.append("ℹ️ AI-assisted voice & motion graphics | Facts verified.")
    parts.append(" ".join(tags))
    out = "\n\n".join(p for p in parts if p).strip()
    return out[:2100]


# [PATCH] DB-backed idempotency metadata merge for episode_queue.seo_json
def persist_review_metadata(queue_id: int, fields: Dict[str, Any], env: Optional[Dict[str, str]] = None) -> bool:
    if not queue_id or not isinstance(fields, dict) or not fields:
        return False
    e = env if env is not None else load_env()
    try:
        ok_g, _, rows, _ = _sb_rest("GET", f"episode_queue?id=eq.{int(queue_id)}&select=seo_json&limit=1", env=e)
        base = rows[0].get("seo_json") if (ok_g and isinstance(rows, list) and rows and isinstance(rows[0].get("seo_json"), dict)) else {}
        merged = {**base, **{k: v for k, v in fields.items() if v is not None}}
        ok_p, _, _, _ = _sb_rest(
            "PATCH",
            f"episode_queue?id=eq.{int(queue_id)}",
            body={"seo_json": merged},
            env=e,
        )
        return bool(ok_p)
    except Exception:
        return False


# [PATCH] V2 Core: Unified Telegram approval card with separate YT/IG copy, First Comment & auto-schedule preview
def build_approval_card_payload(
    queue_id: int,
    *,
    title: str = "",
    seo: Optional[Dict[str, Any]] = None,
    runner: str = "",
    job_id: str = "",
    env: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    e = env if env is not None else load_env()
    seo_obj: Dict[str, Any] = dict(seo) if isinstance(seo, dict) else {}
    topic_fb = str(title or "").strip()
    runner_lbl = str(runner or "").strip()
    jid = str(job_id or "").strip()
    niche = ""
    comp_status = ""
    comp_obj: Dict[str, Any] = {}

    if queue_id:
        try:
            ok_q, _, rows, _ = _sb_rest(
                "GET",
                f"episode_queue?id=eq.{int(queue_id)}&select=seo_json,topic,runner_used,job_id,niche,compliance_status,compliance_json&limit=1",
                env=e,
            )
            if ok_q and isinstance(rows, list) and rows:
                row0 = rows[0]
                if not seo_obj.get("description") and isinstance(row0.get("seo_json"), dict):
                    merged = dict(row0["seo_json"])
                    merged.update({k: v for k, v in seo_obj.items() if v})
                    seo_obj = merged
                if not topic_fb:
                    topic_fb = str(row0.get("topic") or "").strip()
                if not runner_lbl:
                    runner_lbl = str(row0.get("runner_used") or "").strip()
                if not jid:
                    jid = str(row0.get("job_id") or "").strip()
                niche = str(row0.get("niche") or "").strip().lower()
                comp_status = str(row0.get("compliance_status") or "").strip().upper()
                if isinstance(row0.get("compliance_json"), dict):
                    comp_obj = dict(row0["compliance_json"])
        except Exception:
            pass

    if (not seo_obj.get("description") or not seo_obj.get("yt_title")) and jid:
        local_seo = _load_local_seo_fallback(jid)
        if local_seo:
            merged = dict(local_seo)
            merged.update({k: v for k, v in seo_obj.items() if v})
            seo_obj = merged

    yt_title = str(seo_obj.get("yt_title") or topic_fb or f"Queue #{queue_id}").strip()
    desc = _sanitize_public_description(str(seo_obj.get("description") or "").strip(), strip_trailing_hashtags=True)
    yt_tags_raw = seo_obj.get("yt_hashtags") if isinstance(seo_obj.get("yt_hashtags"), list) else []
    dedup_yt_tags: List[str] = []
    seen_yt_tags: set = set()
    for _t in yt_tags_raw:
        _ts = str(_t).strip()
        if not _ts:
            continue
        _lk = _ts.lower()
        if _lk not in seen_yt_tags:
            seen_yt_tags.add(_lk)
            dedup_yt_tags.append(_ts)
            if len(dedup_yt_tags) >= 10:
                break
    tags_line = " ".join(dedup_yt_tags) or "#Shorts"
    ig_caption = format_instagram_caption(seo_obj, topic=yt_title)
    first_comment = str(seo_obj.get("pinned_comment_question") or "").strip()

    runner_badge = runner_lbl or "unknown"
    if runner_lbl == "antigravity_local":
        runner_badge = "LOCAL v15"
    elif runner_lbl == "github_mini_agent":
        runner_badge = "GH FALLBACK"

    policy = _get_posting_policy(e, default_cap=1)
    is_urgent = niche in ("breaking_news", "breaking_disaster")
    mode_tag = "Mode: AUTO" if policy["mode"] == "auto" else f"Mode: {policy['daily_cap']}/day"
    try:
        _, slot_lbl = _compute_smart_slot_ist(e, exclude_qid=int(queue_id), use_jitter=False, urgent=is_urgent)
        slot_line = f"~{slot_lbl} ({mode_tag}, ceiling {policy['daily_cap']}/day, spacing 120m)"
    except Exception:
        slot_line = f"Next optimal IST slot ({mode_tag})"

    yt_priv_line = "🔒 YouTube: Private (YT Studio mein Public flip karna padega)"
    ig_status_line = "📱 Instagram: Manual Reel needed (copy caption above)"
    try:
        ok_c, _, chs, _ = _sb_rest("GET", "channels?select=platform,is_verified_app", env=e)
        if ok_c and isinstance(chs, list):
            for ch in chs:
                plat = str(ch.get("platform") or "").lower()
                if plat == "youtube" and bool(ch.get("is_verified_app")):
                    yt_priv_line = "🌐 YouTube: Public (verified app)"
                elif plat == "instagram":
                    ig_status_line = "✅ Instagram: Connected (auto-Reel on publish)"
    except Exception:
        pass

    ig_block = ig_caption[:950] + ("..." if len(ig_caption) > 950 else "")
    fc_line = f"💬 First Comment:\n{first_comment[:240]}" if first_comment else "💬 First Comment: (none)"

    # Boss QA summary line (score + top defects/warnings so user sees why it held or passed)
    bqa_score = comp_obj.get("boss_qa_score")
    bqa_verdict = str(comp_obj.get("verdict") or comp_status or "").strip().upper()
    if bqa_score is None and isinstance(comp_obj.get("boss_qa"), dict):
        bqa_score = comp_obj["boss_qa"].get("boss_qa_score")
        bqa_verdict = str(comp_obj["boss_qa"].get("verdict") or bqa_verdict).strip().upper()
    bqa_defects = [str(x).strip() for x in (comp_obj.get("critical_defects") or []) if str(x).strip()][:3]
    bqa_warns = [str(x).strip() for x in (comp_obj.get("warnings") or []) if str(x).strip()][:2]
    bqa_lines: List[str] = []
    if bqa_score is not None:
        bqa_lines.append(f"🧠 Boss QA: {int(round(float(bqa_score)))}/100 ({bqa_verdict or 'REVIEW'})")
    elif comp_status:
        bqa_lines.append(f"🧠 QA Status: {comp_status}")
    for _df in bqa_defects:
        bqa_lines.append(f"  • Defect: {_df[:120]}")
    if not bqa_defects:
        for _wn in bqa_warns:
            bqa_lines.append(f"  • Note: {_wn[:110]}")
    bqa_block = "\n".join(bqa_lines)

    def _assemble(desc_limit: int) -> str:
        d_txt = (desc[:desc_limit].rstrip() + "...") if len(desc) > desc_limit else (desc or "(description pending)")
        parts = [
            f"📋 Queue #{queue_id} — Ready for Review [{runner_badge}]",
        ]
        if bqa_block:
            parts.append(bqa_block)
        parts.extend([
            "",
            f"▶️ YouTube Title: {yt_title}",
            f"📝 YT Description:\n{d_txt}",
            f"🏷️ YT Hashtags: {tags_line}",
            "",
            f"📸 Instagram Caption (Copy-Ready):\n{ig_block}",
            "",
            fc_line,
            "",
            "🕒 Auto-Schedule Preview:",
            f"• ✅ Approve & Auto-Post → {slot_line}",
            "• ⚡ Post Now → Turant upload override",
            yt_priv_line,
            ig_status_line,
        ])
        return "\n".join(parts)

    text = _assemble(900)
    if len(text) > 3900:
        over = len(text) - 3880
        text = _assemble(max(180, 900 - over))
    if len(text) > 3900:
        text = text[:3897] + "..."

    return {
        "text": text,
        "reply_markup": {
            "inline_keyboard": [
                [
                    {"text": "✅ Approve & Auto-Post", "callback_data": f"eq_approve:{queue_id}"},
                    {"text": "⚡ Post Now", "callback_data": f"eq_post_now:{queue_id}"},
                ],
                [
                    {"text": "✏️ Edit Caption", "callback_data": f"eq_cap:{queue_id}"},
                    {"text": "🛠️ Request Edit", "callback_data": f"eq_edit:{queue_id}"},
                ],
                [
                    {"text": "❌ Reject", "callback_data": f"eq_reject:{queue_id}"},
                ],
            ]
        },
    }


def _is_own_channel_comment(channel: Dict[str, Any], author_name: str = "", author_channel_id: str = "") -> bool:
    ext_id = str(channel.get("external_id") or "").strip()
    if ext_id and author_channel_id and author_channel_id.strip() == ext_id:
        return True
    acc = re.sub(r"[^a-z0-9]", "", str(channel.get("account_name") or "").lstrip("@").lower())
    auth = re.sub(r"[^a-z0-9]", "", str(author_name or "").lstrip("@").lower())
    return bool(acc and auth and acc == auth)


def _classify_comment_ai(text: str, env: Dict[str, str], *, video_title: str = "", pinned_question: str = "") -> Tuple[str, str]:
    h_sent, h_reply = classify_comment_heuristic(text)
    if h_sent == "spam" or _is_generic_short_comment(text):  # [PATCH] skip_generic_comment_ai
        return h_sent, ""
    try:
        _ctx_parts = []
        if video_title:
            _ctx_parts.append(f'Video Title: "{video_title[:140]}"')
        if pinned_question:
            _ctx_parts.append(f'Pinned Question Asked by Channel: "{pinned_question[:220]}"')
        _ctx_block = ("\n".join(_ctx_parts) + "\n") if _ctx_parts else ""
        parsed, _meta = call_agent_json(
            "A3_narrative",
            "You are the channel owner replying as Newspaper Exclusive (an Indian visual explainer channel) — NEVER reply as if you are a viewer. Classify the viewer comment and write a natural, varied, conversational reply (<= 160 chars). Short comments like 'Within 5 days' or 'Yes' may be direct answers to the pinned question — always use the video title and pinned question as context, and never scold a viewer for a short or incomplete comment. Avoid robotic templates, excessive emojis, or claiming a 60-second duration. Return strict JSON.",
            f'{_ctx_block}Viewer Comment: "{str(text)[:350]}"\nReturn {{"sentiment":"positive|question|negative|spam|neutral","reply":"natural Hinglish/English reply matching commenter language"}}',
            env=env,
            max_tokens=220,
        )
        if isinstance(parsed, dict):
            sent = str(parsed.get("sentiment") or h_sent).lower()
            if sent in ("positive", "question", "negative", "spam", "neutral"):
                return sent, "" if sent == "spam" else str(parsed.get("reply") or h_reply)[:240]
    except Exception:
        pass
    return h_sent, h_reply


# ---------------------------------------------------------------------------
# 1. Publish / Schedule Worker
# ---------------------------------------------------------------------------
def _upload_youtube_resumable(channel: Dict[str, Any], mp4_bytes: bytes, seo: Dict[str, Any], compliance: Dict[str, Any], env: Dict[str, str]) -> Tuple[bool, Dict[str, Any], str]:
    used = _get_yt_quota(env)
    if used + YT_COST_UPLOAD > YT_DAILY_QUOTA_SOFT_CAP:
        return False, {}, f"yt_quota_guard_exceeded ({used}/{YT_DAILY_QUOTA_SOFT_CAP})"
    tok = _refresh_youtube_token(channel, env)
    if not tok:
        return False, {}, "yt_token_refresh_failed"
    is_ver = bool(channel.get("is_verified_app", False))
    meta = build_youtube_video_metadata(seo, compliance, is_verified_app=is_ver, requested_privacy="public")
    try:
        init_r = httpx.post(
            "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
            headers={
                "Authorization": f"Bearer {tok}",
                "Content-Type": "application/json; charset=UTF-8",
                "X-Upload-Content-Length": str(len(mp4_bytes)),
                "X-Upload-Content-Type": "video/mp4",
            },
            json=meta,
            timeout=30.0,
        )
        loc = init_r.headers.get("location")
        if init_r.status_code not in (200, 201) or not loc:
            return False, {}, f"yt_init_HTTP_{init_r.status_code}:{init_r.text[:160]}"
        put_r = httpx.put(loc, headers={"Content-Type": "video/mp4"}, content=mp4_bytes, timeout=240.0)
        if put_r.status_code not in (200, 201):
            return False, {}, f"yt_put_HTTP_{put_r.status_code}:{put_r.text[:160]}"
        _add_yt_quota(YT_COST_UPLOAD, env)
        vid = str(put_r.json().get("id") or "")
        return True, {"video_id": vid, "url": f"https://youtube.com/shorts/{vid}", "privacy": meta["status"]["privacyStatus"]}, ""
    except Exception as exc:
        return False, {}, f"yt_upload_exc:{type(exc).__name__}"


def _upload_instagram_reel(channel: Dict[str, Any], video_url: str, seo: Dict[str, Any], env: Dict[str, str]) -> Tuple[bool, Dict[str, Any], str]:
    tok = _refresh_instagram_token_if_due(channel, env)
    ig_id = str(channel.get("external_id") or "").strip()
    if not (tok and ig_id and video_url):
        return False, {}, "ig_missing_token_id_or_url"
    caption = format_instagram_caption(seo)
    try:
        cr = httpx.post(
            f"https://graph.facebook.com/{GRAPH_VER}/{ig_id}/media",
            data={"media_type": "REELS", "video_url": video_url, "caption": caption, "share_to_feed": "true", "access_token": tok},
            timeout=30.0,
        )
        cd = cr.json()
        if cr.status_code != 200 or not cd.get("id"):
            return False, {}, f"ig_container_HTTP_{cr.status_code}:{str(cd)[:160]}"
        cid = str(cd["id"])
        import time
        status = "IN_PROGRESS"
        for _ in range(12):
            time.sleep(5)
            pr = httpx.get(f"https://graph.facebook.com/{GRAPH_VER}/{cid}", params={"fields": "status_code,status", "access_token": tok}, timeout=20.0)
            status = str((pr.json() if pr.status_code == 200 else {}).get("status_code") or "")
            if status in ("FINISHED", "PUBLISHED"):
                break
            if status in ("ERROR", "EXPIRED"):
                return False, {}, f"ig_transcode_{status}"
        if status not in ("FINISHED", "PUBLISHED"):
            return False, {}, f"ig_timeout_status_{status}"
        pub = httpx.post(f"https://graph.facebook.com/{GRAPH_VER}/{ig_id}/media_publish", data={"creation_id": cid, "access_token": tok}, timeout=30.0)
        pd = pub.json()
        if pub.status_code != 200 or not pd.get("id"):
            return False, {}, f"ig_publish_HTTP_{pub.status_code}:{str(pd)[:160]}"
        mid = str(pd["id"])
        return True, {"video_id": mid, "url": f"https://www.instagram.com/reel/{mid}/", "privacy": "public"}, ""
    except Exception as exc:
        return False, {}, f"ig_upload_exc:{type(exc).__name__}"


def _get_approval_mode_raw(env: Dict[str, str]) -> str:
    ok, _, rows, _ = _sb_rest("GET", "system_settings?key=eq.approval_mode&select=value_json&limit=1", env=env)
    if ok and isinstance(rows, list) and rows:
        val = rows[0].get("value_json")
        if isinstance(val, str):
            return val.strip().lower()
    return "approve_first"


def _parse_iso_utc(ts: Any) -> Optional[datetime]:
    txt = str(ts or "").strip()
    if not txt:
        return None
    if txt.endswith("Z"):
        txt = txt[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(txt)
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except Exception:
        return None


def _auto_promote_timed_out_approvals(env: Dict[str, str]) -> List[int]:
    """In approve_with_timeout mode, auto-approve PASS (>=90) items after 30m (breaking) or 120m (normal)."""
    if _get_approval_mode_raw(env) != "approve_with_timeout":
        return []
    ok_c, _, channels, _ = _sb_rest("GET", "channels?select=id&limit=1", env=env)
    if not (ok_c and isinstance(channels, list) and channels):
        return []
    ok, _, rows, _ = _sb_rest(
        "GET",
        "episode_queue?status=eq.awaiting_approval&compliance_status=eq.PASS&order=created_at.asc&limit=10",
        env=env,
    )
    if not (ok and isinstance(rows, list) and rows):
        return []
    now_dt = _utc_now()
    promoted: List[int] = []
    for j in rows:
        qid = int(j.get("id") or 0)
        if not qid:
            continue
        cj = j.get("compliance_json") if isinstance(j.get("compliance_json"), dict) else {}
        try:
            score = float(cj.get("score") if cj.get("score") is not None else 0)
        except Exception:
            score = 0.0
        if score < 90.0:
            continue
        ref_dt = _parse_iso_utc(j.get("completed_at") or j.get("created_at"))
        if not ref_dt:
            continue
        niche = str(j.get("niche") or "").strip().lower()
        wait_min = 30 if niche in ("breaking_news", "breaking_disaster") else 120
        elapsed_min = (now_dt - ref_dt).total_seconds() / 60.0
        if elapsed_min < wait_min:
            continue
        is_breaking = niche in ("breaking_news", "breaking_disaster")  # [PATCH] smart_promote_slot
        if is_breaking:
            p_body, p_note = {"status": "approved"}, "auto-approved (breaking)"
        else:
            s_iso, s_lbl = _compute_smart_slot_ist(env, exclude_qid=qid)
            p_body, p_note = {"status": "scheduled", "scheduled_for": s_iso}, f"auto-scheduled for {s_lbl}"
        ok_p, _, _, _ = _sb_rest(
            "PATCH",
            f"episode_queue?id=eq.{qid}&status=eq.awaiting_approval",
            body=p_body,
            env=env,
        )
        if ok_p:
            promoted.append(qid)
            try:
                send_telegram_alert(
                    f"[AUTO-POST TIMEOUT] Queue #{qid} ({str(j.get('topic') or '')[:90]}) "
                    f"{p_note} after {int(elapsed_min)}m (PASS, score {int(score)}).",
                    env=env,
                )
            except Exception:
                pass
    return promoted


def _post_youtube_first_comment(channel: Dict[str, Any], video_id: str, comment_text: str, env: Dict[str, str]) -> Tuple[bool, str]:
    """Post top-level first comment on YouTube via official Data API v3 (`youtube.force-ssl`). Fail-soft."""
    txt = str(comment_text or "").strip()[:800]
    vid = str(video_id or "").strip()
    if not (txt and vid):
        return False, "empty"
    if _get_yt_quota(env) + YT_COST_COMMENT_REPLY > _get_yt_soft_cap(env):
        return False, "yt_quota_guard"
    tok = _refresh_youtube_token(channel, env)
    if not tok:
        return False, "yt_token_missing"
    try:
        chk = httpx.get(
            "https://www.googleapis.com/youtube/v3/commentThreads",
            params={"part": "snippet", "videoId": vid, "maxResults": 10},
            headers={"Authorization": f"Bearer {tok}"},
            timeout=15.0,
        )
        if chk.status_code == 200:
            _add_yt_quota(YT_COST_LIST, env)
            norm_target = re.sub(r"\s+", " ", txt.lower())
            for it in (chk.json().get("items") or []):
                sn = ((it.get("snippet") or {}).get("topLevelComment") or {}).get("snippet") or {}
                existing_txt = re.sub(r"\s+", " ", str(sn.get("textOriginal") or "").lower()).strip()
                if _is_own_channel_comment(channel, str(sn.get("authorDisplayName") or ""), str((sn.get("authorChannelId") or {}).get("value") or "")):
                    if existing_txt == norm_target or "?" in existing_txt:
                        return True, "already_posted"
        r = httpx.post(
            "https://www.googleapis.com/youtube/v3/commentThreads?part=snippet",
            headers={"Authorization": f"Bearer {tok}", "Content-Type": "application/json"},
            json={"snippet": {"videoId": vid, "topLevelComment": {"snippet": {"textOriginal": txt}}}},
            timeout=15.0,
        )
        if r.status_code in (200, 201):
            _add_yt_quota(YT_COST_COMMENT_REPLY, env)
            return True, "posted"
        return False, f"HTTP_{r.status_code}"
    except Exception as exc:
        return False, type(exc).__name__


def _post_instagram_first_comment(channel: Dict[str, Any], media_id: str, comment_text: str, env: Dict[str, str]) -> Tuple[bool, str]:
    """Post top-level first comment on Instagram Reel via official Graph API. Fail-soft."""
    txt = str(comment_text or "").strip()[:800]
    mid = str(media_id or "").strip()
    if not (txt and mid):
        return False, "empty"
    tok = _refresh_instagram_token_if_due(channel, env)
    if not tok:
        return False, "ig_token_missing"
    try:
        chk = httpx.get(
            f"https://graph.facebook.com/{GRAPH_VER}/{mid}/comments",
            params={"fields": "id,text,username", "limit": 10, "access_token": tok},
            timeout=15.0,
        )
        if chk.status_code == 200:
            norm_target = re.sub(r"\s+", " ", txt.lower())
            for it in (chk.json().get("data") or []):
                existing_txt = re.sub(r"\s+", " ", str(it.get("text") or "").lower()).strip()
                if _is_own_channel_comment(channel, str(it.get("username") or "")) and (existing_txt == norm_target or "?" in existing_txt):
                    return True, "already_posted"
        r = httpx.post(
            f"https://graph.facebook.com/{GRAPH_VER}/{mid}/comments",
            data={"message": txt, "access_token": tok},
            timeout=15.0,
        )
        if r.status_code == 200:
            return True, "posted"
        return False, f"HTTP_{r.status_code}"
    except Exception as exc:
        return False, type(exc).__name__


def _send_telegram_ig_publish_kit(
    qid: Any,
    topic: str,
    mp4_bytes: bytes,
    seo: Dict[str, Any],
    env: Dict[str, str],
) -> Dict[str, Any]:
    """Send playable MP4 + optional Vault link + 1-tap Instagram caption after YouTube publish."""
    import os as _os

    token = str(env.get("TELEGRAM_BOT_TOKEN") or _os.environ.get("TELEGRAM_BOT_TOKEN") or "").strip()
    chat_id = str(env.get("TELEGRAM_CHAT_ID") or _os.environ.get("TELEGRAM_CHAT_ID") or "").strip()
    vault_id = str(env.get("TELEGRAM_VAULT_CHANNEL_ID") or _os.environ.get("TELEGRAM_VAULT_CHANNEL_ID") or "").strip()
    if not token or not chat_id:
        return {"ok": False, "reason": "missing_tg_creds"}

    base = f"https://api.telegram.org/bot{token}"
    seo_d = seo if isinstance(seo, dict) else {}
    v_msg = seo_d.get("vault_video_msg_id")
    vault_link = f"https://t.me/c/{vault_id[4:]}/{v_msg}" if (vault_id.startswith("-100") and v_msg) else ""
    short_topic = str(topic or "").replace("\n", " ").strip()[:180]
    cap_parts = [f"IG Reel Ready - #{qid}", short_topic]
    if vault_link:
        cap_parts.append(f"Vault: {vault_link}")
    cap_parts.append("Save to Gallery & copy caption below.")
    vid_cap = "\n".join(p for p in cap_parts if p)[:1000]

    sent_via = ""
    try:
        if mp4_bytes and len(mp4_bytes) <= 49 * 1024 * 1024:
            r = httpx.post(
                f"{base}/sendVideo",
                data={"chat_id": chat_id, "caption": vid_cap, "supports_streaming": "true"},
                files={"video": (f"short_{qid}.mp4", mp4_bytes, "video/mp4")},
                timeout=120.0,
            )
            if r.status_code == 200 and r.json().get("ok"):
                sent_via = "sendVideo"
            else:
                print(f"[SOCIAL SYNC WARN] IG kit sendVideo HTTP {r.status_code}", flush=True)

        if not sent_via and vault_id and v_msg:
            r = httpx.post(
                f"{base}/copyMessage",
                json={"chat_id": chat_id, "from_chat_id": vault_id, "message_id": int(v_msg), "caption": vid_cap},
                timeout=30.0,
            )
            if r.status_code == 200 and r.json().get("ok"):
                sent_via = "copyMessage"

        try:
            ig_cap = str(format_instagram_caption(seo_d, short_topic) or "").strip()
        except Exception:
            ig_cap = ""
        if not ig_cap:
            title = str(seo_d.get("yt_title") or short_topic).strip()
            desc = str(seo_d.get("description") or "").strip()
            tags = seo_d.get("ig_hashtags") or ""
            if isinstance(tags, list):
                tags = " ".join(str(t) for t in tags if t)
            ig_cap = "\n\n".join(x for x in (title, desc, str(tags).strip()) if x)

        if ig_cap:
            httpx.post(
                f"{base}/sendMessage",
                json={"chat_id": chat_id, "text": ig_cap[:3900], "disable_web_page_preview": True},
                timeout=30.0,
            )
        elif vault_link and not sent_via:
            httpx.post(
                f"{base}/sendMessage",
                json={"chat_id": chat_id, "text": f"IG Reel #{qid} Vault: {vault_link}", "disable_web_page_preview": True},
                timeout=30.0,
            )
        first_q = str(seo_d.get("pinned_comment_question") or "").strip()
        if first_q:
            httpx.post(
                f"{base}/sendMessage",
                json={
                    "chat_id": chat_id,
                    "text": f"💬 First comment (copy):\n{first_q[:500]}",
                    "disable_web_page_preview": True,
                },
                timeout=30.0,
            )
        return {"ok": bool(sent_via or ig_cap), "sent_via": sent_via or "text_only", "first_comment_sent": bool(first_q)}
    except Exception as exc:
        print(f"[SOCIAL SYNC WARN] IG kit failed for #{qid}: {type(exc).__name__}", flush=True)
        return {"ok": False, "error": type(exc).__name__}


def maybe_send_private_video_call_alarm(
    queue_id: int,
    video_id: str,
    seo_obj: Optional[Dict[str, Any]],
    env: Dict[str, str],
    *,
    now_utc: Optional[datetime] = None,
    max_alerts: int = 3,
    cooldown_min: float = 30.0,
) -> Dict[str, Any]:
    """Emit MacroDroid [CALL] alarm for private YT uploads (quiet hours 23-06 IST, max 3/video)."""
    now = now_utc or _utc_now()
    seo_d = seo_obj if isinstance(seo_obj, dict) else {}
    try:
        from scripts.agent_orchestrator import is_quiet_hours_ist
        if is_quiet_hours_ist(now):
            return {"sent": False, "reason": "quiet_hours_ist"}
    except Exception:
        pass
    if seo_d.get("private_call_alarm_acked"):
        return {"sent": False, "reason": "already_acked"}
    cnt = int(seo_d.get("private_call_alarm_count") or 0)
    if cnt >= int(max_alerts):
        return {"sent": False, "reason": f"cap_reached({cnt}/{max_alerts})"}
    last_dt = _parse_iso_utc(seo_d.get("private_call_alarm_last_utc"))
    if last_dt is not None and (now - last_dt.astimezone(timezone.utc)).total_seconds() < float(cooldown_min) * 60.0:
        return {"sent": False, "reason": "cooldown"}
    try:
        from scripts.local_hybrid_worker import send_call_alert
        res = send_call_alert(
            "ready",
            f"YouTube queue {queue_id} uploaded as private. Please open Studio and set it public.",
            env=env,
        )
        sent = bool(res.get("sent"))
    except Exception:
        sent = False
    if sent and queue_id:
        persist_review_metadata(
            int(queue_id),
            {
                "private_call_alarm_count": cnt + 1,
                "private_call_alarm_last_utc": _utc_iso(now),
                "private_call_alarm_vid": str(video_id or ""),
            },
            env=env,
        )
    return {"sent": sent, "count": cnt + (1 if sent else 0), "reason": "sent" if sent else "send_failed"}


def run_publish_due(env: Dict[str, str]) -> Dict[str, Any]:
    promoted_ids = _auto_promote_timed_out_approvals(env)
    if promoted_ids:
        print(f"[SOCIAL SYNC] Auto-promoted timed-out PASS jobs: {promoted_ids}", flush=True)
    now_iso = _utc_iso()
    ok, _, jobs, err = _sb_rest(
        "GET",
        f"episode_queue?or=(status.eq.approved,and(status.eq.scheduled,scheduled_for.lte.{quote(now_iso)}))&order=created_at.asc&limit=5",
        env=env,
    )
    if not ok:
        return {"ok": False, "error": err, "published": 0}
    jobs = jobs if isinstance(jobs, list) else []
    if not jobs:
        return {"ok": True, "published": 0, "note": "no_due_jobs"}

    ok_c, _, channels, _ = _sb_rest("GET", "channels?select=*", env=env)
    channels = channels if (ok_c and isinstance(channels, list)) else []
    if not channels:
        return {"ok": True, "published": 0, "note": "no_connected_channels"}

    policy = _get_posting_policy(env, default_cap=1)
    daily_cap = int(policy["daily_cap"])
    published_today = int(policy["published_today"])
    last_pub_utc = _last_published_utc(env)
    spacing_sec = int(policy["min_spacing_min"]) * 60
    pub_count = 0
    for j in jobs:
        qid = int(j["id"])
        job_id = str(j.get("job_id") or "")
        if not job_id:
            continue
        if str(j.get("status") or "") == "scheduled" and published_today >= daily_cap:
            sched_dt = _parse_iso_utc(j.get("scheduled_for"))
            overdue_min = ((_utc_now() - sched_dt).total_seconds() / 60.0) if sched_dt else 0.0
            next_iso, next_lbl = _compute_smart_slot_ist(env, skip_today=True, exclude_qid=qid)
            _sb_rest("PATCH", f"episode_queue?id=eq.{qid}", body={"scheduled_for": next_iso}, env=env)
            ov_tag = f" [overdue {int(overdue_min)}m]" if overdue_min >= 120 else ""
            print(f"[SOCIAL SYNC] Daily cap ({published_today}/{daily_cap}, mode={policy['mode']}) reached{ov_tag} — rolled #{qid} to {next_lbl}.", flush=True)
            continue
        if str(j.get("status") or "") == "scheduled" and last_pub_utc and (_utc_now() - last_pub_utc).total_seconds() < spacing_sec:
            nxt_utc = last_pub_utc + timedelta(seconds=spacing_sec)
            nxt_iso = _utc_iso(nxt_utc)
            nxt_lbl = nxt_utc.astimezone(_IST_TZ).strftime("%Y-%m-%d %H:%M IST")
            _sb_rest("PATCH", f"episode_queue?id=eq.{qid}", body={"scheduled_for": nxt_iso}, env=env)
            print(f"[SOCIAL SYNC] Anti-spam {policy['min_spacing_min']}m spacing — deferred #{qid} to {nxt_lbl}.", flush=True)
            continue
        video_url = _temp_video_public_url(job_id, env)
        seo = j.get("seo_json") if isinstance(j.get("seo_json"), dict) else {"yt_title": j.get("topic", "Short")}
        comp = j.get("compliance_json") if isinstance(j.get("compliance_json"), dict) else {"requires_synthetic_disclosure": True}
        mp4_bytes = b""
        if any(c.get("platform") == "youtube" for c in channels):
            vr = httpx.get(video_url, follow_redirects=True, timeout=120.0)
            if vr.status_code == 200:
                mp4_bytes = vr.content

        any_ok = False
        first_comment_posted = False
        errs: List[str] = []
        pub_links: List[str] = []  # [PATCH] pub_alert_links
        first_q = str(seo.get("pinned_comment_question") or "").strip()
        for ch in channels:
            if j.get("channel_id") and int(ch["id"]) != int(j["channel_id"]):
                continue
            plat = str(ch.get("platform") or "")
            if plat == "youtube":
                if not mp4_bytes:
                    errs.append("yt:temp_mp4_missing_in_rendered_videos_bucket")
                    continue
                ok_u, meta, e_u = _upload_youtube_resumable(ch, mp4_bytes, seo, comp, env)
            elif plat == "instagram":
                ok_u, meta, e_u = _upload_instagram_reel(ch, video_url, seo, env)
            else:
                continue
            if ok_u:
                any_ok = True
                pub_links.append(f"• {plat.upper()} [{str(meta.get('privacy') or 'unknown').upper()}]: {meta.get('url') or ''}")
                _sb_rest(
                    "POST",
                    "published_videos?on_conflict=platform,platform_video_id",
                    prefer="resolution=merge-duplicates",
                    body={
                        "queue_id": qid,
                        "channel_id": ch["id"],
                        "platform": plat,
                        "platform_video_id": meta["video_id"],
                        "title": str(seo.get("yt_title") or j.get("topic") or "")[:200],
                        "url": meta["url"],
                        "privacy_status": meta["privacy"],
                        "published_at": _utc_iso(),
                        "last_synced_at": _utc_iso(),
                    },
                    env=env,
                )
                if first_q:
                    try:
                        if plat == "youtube":
                            is_priv_yt = str(meta.get("privacy") or "").lower() == "private"
                            fc_ok, fc_st = _post_youtube_first_comment(ch, str(meta["video_id"]), first_q, env)
                            if fc_ok:
                                first_comment_posted = True
                                persist_review_metadata(qid, {"yt_first_comment_posted": True, "yt_first_comment_pending": False}, env=env)
                            else:
                                # Keep pending whenever YT is private or rejects comment temporarily
                                if is_priv_yt or fc_st in ("HTTP_403", "HTTP_400", "HTTP_404", "HTTP_401"):
                                    persist_review_metadata(qid, {"yt_first_comment_pending": True, "yt_first_comment_posted": False}, env=env)
                                print(f"[SOCIAL SYNC WARN] First comment skipped ({plat}): {fc_st}", flush=True)
                        else:
                            fc_ok, fc_st = _post_instagram_first_comment(ch, str(meta["video_id"]), first_q, env)
                            if fc_ok:
                                first_comment_posted = True
                            else:
                                print(f"[SOCIAL SYNC WARN] First comment skipped ({plat}): {fc_st}", flush=True)
                    except Exception as fc_exc:
                        print(f"[SOCIAL SYNC WARN] First comment exc ({plat}): {type(fc_exc).__name__}", flush=True)
            else:
                errs.append(f"{plat}:{e_u}")

        if any_ok:
            pub_count += 1
            published_today += 1
            last_pub_utc = _utc_now()
            _sb_rest("PATCH", f"episode_queue?id=eq.{qid}", body={"status": "published", "error_log": "; ".join(errs) or None}, env=env)
            delete_temp_video(job_id, env=env)
            emit_event(qid, "done", 100, f"Published queue #{qid} & cleaned temp MP4", job_id=job_id, env=env)
            _links_txt = ("\n" + "\n".join(pub_links)) if pub_links else ""
            _priv_warn = "\n⚠️ YouTube Private hai — YT Studio mein flip karo (unverified OAuth app)." if any("YOUTUBE [PRIVATE]" in _x for _x in pub_links) else ""
            _fc_note = "\n💬 First comment posted (YT Studio/IG mein pin aur like kar dena — APIs support nahi karti)" if first_comment_posted else ""
            send_telegram_alert(f"✅ Published queue #{qid}: {str(j.get('topic') or '')[:120]}{_links_txt}{_priv_warn}{_fc_note}" + (f"\nNotes: {'; '.join(errs)}" if errs else ""), env=env)
            if any("YOUTUBE [PRIVATE]" in _x for _x in pub_links):
                maybe_send_private_video_call_alarm(qid, "", seo, env)
            if not any("INSTAGRAM [" in _x for _x in pub_links):
                _send_telegram_ig_publish_kit(qid, str(j.get("topic") or ""), mp4_bytes, seo, env)
        elif errs:
            short_err = "; ".join(errs)[:240]
            _sb_rest("PATCH", f"episode_queue?id=eq.{qid}", body={"error_log": "; ".join(errs)[:600]}, env=env)
            send_telegram_alert(f"❌ Publish failed #{qid}: {short_err}", env=env)
    return {"ok": True, "published": pub_count}


# ---------------------------------------------------------------------------
# 2. Analytics & Ranking Sync
# ---------------------------------------------------------------------------
def run_analytics_sync(env: Dict[str, str]) -> Dict[str, Any]:
    ok_c, _, channels, _ = _sb_rest("GET", "channels?select=*", env=env)
    ch_map = {int(c["id"]): c for c in (channels if ok_c and isinstance(channels, list) else []) if c.get("id") is not None}
    ok_v, _, vids, err = _sb_rest("GET", "published_videos?select=*&order=published_at.desc&limit=40", env=env)
    if not ok_v:
        return {"ok": False, "error": err}
    vids = vids if isinstance(vids, list) else []
    if not vids:
        return {"ok": True, "synced": 0}

    # YouTube stats batch per channel
    yt_groups: Dict[int, List[Dict[str, Any]]] = {}
    for v in vids:
        if v.get("platform") == "youtube" and v.get("channel_id") in ch_map:
            yt_groups.setdefault(int(v["channel_id"]), []).append(v)
    deferred_comments_posted = 0
    for cid, grp in yt_groups.items():
        tok = _refresh_youtube_token(ch_map[cid], env)
        if not tok:
            continue
        ids = ",".join(str(x["platform_video_id"]) for x in grp[:40])
        r = httpx.get("https://www.googleapis.com/youtube/v3/videos", params={"part": "statistics,status", "id": ids}, headers={"Authorization": f"Bearer {tok}"}, timeout=20.0)
        if r.status_code == 200:
            _add_yt_quota(YT_COST_LIST, env)
            item_map = {it["id"]: it for it in (r.json().get("items") or [])}
            for x in grp:
                it = item_map.get(x["platform_video_id"]) or {}
                st = it.get("statistics") or {}
                if st:
                    x["views"] = int(st.get("viewCount") or 0)
                    x["likes"] = int(st.get("likeCount") or 0)
                    x["comments_count"] = int(st.get("commentCount") or 0)
                priv_now = str((it.get("status") or {}).get("privacyStatus") or "").strip().lower()
                if priv_now:
                    x["privacy_status"] = priv_now
                # Deferred first-comment auto-post once video flips private -> public (or re-ring private [CALL] alarm max 3)
                qid_v = int(x.get("queue_id") or 0)
                if priv_now == "private" and qid_v:
                    ok_qp, _, qrp, _ = _sb_rest("GET", f"episode_queue?id=eq.{qid_v}&select=seo_json&limit=1", env=env)
                    seo_qp = qrp[0].get("seo_json") if (ok_qp and isinstance(qrp, list) and qrp and isinstance(qrp[0].get("seo_json"), dict)) else {}
                    maybe_send_private_video_call_alarm(qid_v, str(x["platform_video_id"]), seo_qp, env)
                elif priv_now == "public" and qid_v:
                    ok_q, _, qr, _ = _sb_rest("GET", f"episode_queue?id=eq.{qid_v}&select=seo_json&limit=1", env=env)
                    seo_q = qr[0].get("seo_json") if (ok_q and isinstance(qr, list) and qr and isinstance(qr[0].get("seo_json"), dict)) else {}
                    pq = str(seo_q.get("pinned_comment_question") or "").strip()
                    if seo_q.get("yt_first_comment_pending") and not seo_q.get("yt_first_comment_posted") and pq:
                        fc_ok, fc_st = _post_youtube_first_comment(ch_map[cid], str(x["platform_video_id"]), pq, env)
                        if fc_ok:
                            deferred_comments_posted += 1
                            persist_review_metadata(qid_v, {"yt_first_comment_posted": True, "yt_first_comment_pending": False}, env=env)
                            send_telegram_alert(f"💬 First comment posted on public YT #{qid_v}: {x.get('url') or ''}\n{pq[:200]}", env=env)
                        elif fc_st in ("HTTP_401", "HTTP_403"):
                            if not seo_q.get("yt_first_comment_auth_alerted"):
                                persist_review_metadata(qid_v, {"yt_first_comment_auth_alerted": True}, env=env)
                                send_telegram_alert(
                                    f"⚠️ YT first-comment auth fail #{qid_v} ({fc_st}): reconnect YouTube OAuth with youtube.force-ssl scope.",
                                    env=env,
                                )
                        else:
                            print(f"[SOCIAL SYNC WARN] Deferred YT first comment #{qid_v}: {fc_st}", flush=True)

    # Instagram stats
    for v in vids:
        if v.get("platform") == "instagram" and v.get("channel_id") in ch_map:
            ch = ch_map[int(v["channel_id"])]
            tok = _refresh_instagram_token_if_due(ch, env)
            if not tok:
                continue
            mid = v["platform_video_id"]
            r = httpx.get(f"https://graph.facebook.com/{GRAPH_VER}/{mid}", params={"fields": "like_count,comments_count", "access_token": tok}, timeout=15.0)
            if r.status_code == 200:
                d = r.json()
                v["likes"] = int(d.get("like_count") or v.get("likes") or 0)
                v["comments_count"] = int(d.get("comments_count") or v.get("comments_count") or 0)
            ir = httpx.get(f"https://graph.facebook.com/{GRAPH_VER}/{mid}/insights", params={"metric": "plays,reach", "access_token": tok}, timeout=15.0)
            if ir.status_code == 200:
                for m in (ir.json().get("data") or []):
                    if m.get("name") in ("plays", "reach") and m.get("values"):
                        v["views"] = max(int(v.get("views") or 0), int(m["values"][0].get("value") or 0))

    compute_engagement_and_ranks(vids)
    for v in vids:
        patch_body: Dict[str, Any] = {
            "views": int(v.get("views") or 0),
            "likes": int(v.get("likes") or 0),
            "comments_count": int(v.get("comments_count") or 0),
            "engagement_rate": float(v.get("engagement_rate") or 0.0),
            "rank_position": v.get("rank_position"),
            "last_synced_at": _utc_iso(),
        }
        if v.get("privacy_status"):
            patch_body["privacy_status"] = str(v["privacy_status"]).strip().lower()
        _sb_rest(
            "PATCH",
            f"published_videos?id=eq.{v['id']}",
            body=patch_body,
            env=env,
        )
    try:
        from scripts.growth_agent import run_growth_analysis
        run_growth_analysis(env=env)
    except Exception as ga_exc:
        print(f"[SOCIAL SYNC WARN] growth_agent skipped: {type(ga_exc).__name__}", flush=True)
    return {"ok": True, "synced": len(vids), "deferred_comments_posted": deferred_comments_posted}


# ---------------------------------------------------------------------------
# 3. Comments Sync, Sentiment Classification & Safe Auto-Reply
# ---------------------------------------------------------------------------
def run_comments_sync(env: Dict[str, str]) -> Dict[str, Any]:
    ok_c, _, channels, _ = _sb_rest("GET", "channels?select=*", env=env)
    ch_map = {int(c["id"]): c for c in (channels if ok_c and isinstance(channels, list) else []) if c.get("id") is not None}
    ok_v, _, vids, _ = _sb_rest("GET", "published_videos?select=channel_id,platform,platform_video_id,title,queue_id&order=published_at.desc&limit=15", env=env)
    vids = vids if (ok_v and isinstance(vids, list)) else []
    pinned_q_cache: Dict[int, str] = {}
    fetched = 0

    for v in vids:
        ch = ch_map.get(int(v.get("channel_id") or 0))
        if not ch:
            continue
        plat = str(v.get("platform") or "")
        vid_id = str(v.get("platform_video_id") or "")
        vid_title = str(v.get("title") or "").strip()
        vid_qid = int(v.get("queue_id") or 0)
        vid_pinned_q = ""
        if vid_qid:
            if vid_qid not in pinned_q_cache:
                _ok_q, _, _qr, _ = _sb_rest("GET", f"episode_queue?id=eq.{vid_qid}&select=seo_json&limit=1", env=env)
                _pq = ""
                if _ok_q and isinstance(_qr, list) and _qr and isinstance(_qr[0].get("seo_json"), dict):
                    _pq = str(_qr[0]["seo_json"].get("pinned_comment_question") or "").strip()
                pinned_q_cache[vid_qid] = _pq
            vid_pinned_q = pinned_q_cache[vid_qid]
        vid_live_q = ""
        new_rows: List[Dict[str, str]] = []
        if plat == "youtube":
            tok = _refresh_youtube_token(ch, env)
            if not tok:
                continue
            r = httpx.get(
                "https://www.googleapis.com/youtube/v3/commentThreads",
                params={"part": "snippet", "videoId": vid_id, "maxResults": 15},
                headers={"Authorization": f"Bearer {tok}"},
                timeout=15.0,
            )
            if r.status_code == 200:
                _add_yt_quota(YT_COST_LIST, env)
                for it in (r.json().get("items") or []):
                    tl = (it.get("snippet") or {}).get("topLevelComment") or {}
                    sn = tl.get("snippet") or {}
                    if tl.get("id") and sn.get("textOriginal"):
                        _auth = str(sn.get("authorDisplayName") or "")
                        _ach = str((sn.get("authorChannelId") or {}).get("value") or "")
                        _txt = str(sn["textOriginal"])
                        if _is_own_channel_comment(ch, _auth, _ach):
                            if "?" in _txt and not vid_live_q:
                                vid_live_q = _txt.replace("\n", " ").strip()[:240]
                            continue
                        new_rows.append({"cid": str(tl["id"]), "author": _auth, "text": _txt})
        elif plat == "instagram":
            tok = _refresh_instagram_token_if_due(ch, env)
            if not tok:
                continue
            r = httpx.get(f"https://graph.facebook.com/{GRAPH_VER}/{vid_id}/comments", params={"fields": "id,text,username", "access_token": tok}, timeout=15.0)
            if r.status_code == 200:
                for it in (r.json().get("data") or []):
                    if it.get("id") and it.get("text"):
                        _auth = str(it.get("username") or "")
                        _txt = str(it["text"])
                        if _is_own_channel_comment(ch, _auth):
                            if "?" in _txt and not vid_live_q:
                                vid_live_q = _txt.replace("\n", " ").strip()[:240]
                            continue
                        new_rows.append({"cid": str(it["id"]), "author": _auth, "text": _txt})

        for nr in new_rows:
            exists, _, ex_rows, _ = _sb_rest("GET", f"comments_inbox?platform_comment_id=eq.{quote(nr['cid'])}&select=id&limit=1", env=env)
            if exists and isinstance(ex_rows, list) and ex_rows:
                continue
            sent, draft = _classify_comment_ai(nr["text"], env, video_title=vid_title, pinned_question=(vid_live_q or vid_pinned_q))
            _sb_rest(
                "POST",
                "comments_inbox",
                body={
                    "channel_id": ch["id"],
                    "platform_video_id": vid_id,
                    "platform_comment_id": nr["cid"],
                    "author_name": nr["author"][:120],
                    "comment_text": nr["text"][:1000],
                    "sentiment": sent,
                    "ai_draft_reply": draft[:500] or None,
                    "reply_status": "ignored" if sent == "spam" else "pending",
                },
                env=env,
            )
            fetched += 1

    # Post approved replies (or positive/question if channel.auto_reply_comments == True)
    ok_p, _, inbox, _ = _sb_rest("GET", "comments_inbox?reply_status=in.(approved,pending)&select=*&order=fetched_at.asc&limit=30", env=env)
    replied = 0
    auto_replied = 0  # [PATCH] stagger_comment_replies
    now_utc_cm = _utc_now()
    for cm in (inbox if ok_p and isinstance(inbox, list) else []):
        ch = ch_map.get(int(cm.get("channel_id") or 0))
        reply_txt = str(cm.get("ai_draft_reply") or "").strip()
        if not ch or not reply_txt:
            continue
        if _is_own_channel_comment(ch, str(cm.get("author_name") or "")):
            continue
        is_auto_ok = cm.get("reply_status") == "pending" and cm.get("sentiment") in ("positive", "question") and bool(ch.get("auto_reply_comments"))
        if cm.get("reply_status") != "approved" and not is_auto_ok:
            continue
        if is_auto_ok:
            if auto_replied >= MAX_AUTO_REPLIES_PER_RUN:
                continue
            if _is_generic_short_comment(str(cm.get("comment_text") or "")):
                continue
            f_dt = _parse_iso_utc(cm.get("fetched_at"))
            if f_dt:
                wait_m = 12 + (int(cm.get("id") or 0) * 7) % 24  # 12-35 min deterministic stagger
                if (now_utc_cm - f_dt).total_seconds() < wait_m * 60:
                    continue
        if replied > 0:
            time.sleep(random.uniform(4.0, 12.0))
        plat = str(ch.get("platform") or "")
        if plat == "youtube":
            if _get_yt_quota(env) + YT_COST_COMMENT_REPLY > YT_DAILY_QUOTA_SOFT_CAP:
                break
            tok = _refresh_youtube_token(ch, env)
            if not tok:
                continue
            r = httpx.post(
                "https://www.googleapis.com/youtube/v3/comments?part=snippet",
                headers={"Authorization": f"Bearer {tok}", "Content-Type": "application/json"},
                json={"snippet": {"parentId": cm["platform_comment_id"], "textOriginal": reply_txt}},
                timeout=15.0,
            )
            if r.status_code in (200, 201):
                _add_yt_quota(YT_COST_COMMENT_REPLY, env)
                _sb_rest("PATCH", f"comments_inbox?id=eq.{cm['id']}", body={"reply_status": "replied", "replied_at": _utc_iso()}, env=env)
                replied += 1
                if is_auto_ok:
                    auto_replied += 1
        elif plat == "instagram":
            tok = _refresh_instagram_token_if_due(ch, env)
            if not tok:
                continue
            r = httpx.post(f"https://graph.facebook.com/{GRAPH_VER}/{cm['platform_comment_id']}/replies", data={"message": reply_txt, "access_token": tok}, timeout=15.0)
            if r.status_code == 200:
                _sb_rest("PATCH", f"comments_inbox?id=eq.{cm['id']}", body={"reply_status": "replied", "replied_at": _utc_iso()}, env=env)
                replied += 1
                if is_auto_ok:
                    auto_replied += 1
    return {"ok": True, "fetched_new": fetched, "replied": replied, "auto_replied": auto_replied}


def run_dry_run(env: Dict[str, str]) -> int:
    print("[SOCIAL-SYNC DRY-RUN — Phase 3B]")
    url, key = _sb_cfg(env)
    print(f"  supabase_cfg   : {'OK' if (url and key) else 'MISSING'}")
    print(f"  yt_oauth_env   : {'OK' if (env.get('YT_CLIENT_ID') and env.get('YT_CLIENT_SECRET')) else 'MISSING (optional until OAuth setup)'}")
    print(f"  meta_oauth_env : {'OK' if ((env.get('META_APP_ID') or env.get('FB_APP_ID')) and (env.get('META_APP_SECRET') or env.get('FB_APP_SECRET'))) else 'MISSING (optional until OAuth setup)'}")
    print(f"  temp_bucket    : {TEMP_VIDEO_BUCKET}")
    print(f"  quota_soft_cap : {YT_DAILY_QUOTA_SOFT_CAP} / 10000")

    sample_meta = build_youtube_video_metadata(
        {"yt_title": "RBI Digital Rupee Pilot 2026", "description": "Sources cited.", "yt_hashtags": ["#Shorts", "#RBI"]},
        {"requires_synthetic_disclosure": True},
        is_verified_app=False,
        requested_privacy="public",
    )
    assert sample_meta["status"]["containsSyntheticMedia"] is True
    assert sample_meta["status"]["privacyStatus"] == "private"
    print(f"  yt_meta_check  : OK (containsSyntheticMedia=True, unverified_privacy=private)")

    ranked = compute_engagement_and_ranks([
        {"channel_id": 1, "views": 1000, "likes": 80, "comments_count": 20},
        {"channel_id": 1, "views": 5000, "likes": 250, "comments_count": 50},
    ])
    top = next(x for x in ranked if x["rank_position"] == 1)
    assert top["views"] == 5000 and top["engagement_rate"] == 6.0
    print(f"  rank_math_chk  : OK (top_views={top['views']}, eng={top['engagement_rate']}%)")

    s_pos, _ = classify_comment_heuristic("Awesome video bhai!")
    s_spam, _ = classify_comment_heuristic("Join https://spam.example free money!")
    assert s_pos == "positive" and s_spam == "spam"
    print(f"  sentiment_chk  : OK (pos={s_pos}, spam={s_spam})")

    ig_cap = format_instagram_caption(
        {
            "yt_title": "UPI Crosses Record Volume",
            "description": "NPCI data shows strong digital payments growth.\nDisclosures:\n• AI voice\nVerified Sources:\n- Reuters: https://www.reuters.com/world/india/example-long-url\n- photo_01.jpg (Wikimedia Commons): https://commons.wikimedia.org/wiki/File:X.jpg\n#Shorts #UPI",
            "ig_hashtags": ["#Reels", "#UPI", "#India"],
            "requires_synthetic_disclosure": True,
        }
    )
    assert "https://" not in ig_cap and "Reuters" in ig_cap and "#Reels" in ig_cap
    print(f"  ig_caption_chk : OK (len={len(ig_cap)}, urls_stripped=True)")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Social Sync, Publish, Analytics & Comments Worker (Phase 3B)")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--mode", default="all", choices=["all", "publish", "publish_due", "analytics", "comments"])
    args = ap.parse_args()
    env = load_env()
    if args.dry_run:
        return run_dry_run(env)

    out: Dict[str, Any] = {}
    if args.mode in ("all", "publish", "publish_due"):
        out["publish"] = run_publish_due(env)
    if args.mode in ("all", "analytics"):
        out["analytics"] = run_analytics_sync(env)
    if args.mode in ("all", "comments"):
        out["comments"] = run_comments_sync(env)
    print(json.dumps(out, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
