"""Fail-soft client for structured Telegram Media Vault Video Packs indexed in Supabase `vault_packs`.

Allows BOTH `scripts/gh_mini_agent.py` (Option 2) and local Antigravity runs (Option 1)
to pull Vision-verified photos + copyright-safe trimmed clips via Telegram Bot `getFile`
BEFORE falling back to live web scraping.
"""
from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

import httpx

ROOT_DIR = Path(__file__).resolve().parent.parent


def _cfg(env: Optional[Dict[str, str]] = None) -> Tuple[str, str, str]:
    e = env or {}
    import os
    url = (e.get("SUPABASE_URL") or os.getenv("SUPABASE_URL") or "").strip().rstrip("/")
    key = (
        e.get("SUPABASE_SERVICE_ROLE_KEY")
        or os.getenv("SUPABASE_SERVICE_ROLE_KEY")
        or e.get("SUPABASE_KEY")
        or os.getenv("SUPABASE_KEY")
        or ""
    ).strip()
    tg_tok = (e.get("TELEGRAM_BOT_TOKEN") or os.getenv("TELEGRAM_BOT_TOKEN") or "").strip()
    return url, key, tg_tok


def _toks(text: str) -> Set[str]:
    stop = {
        "the", "and", "for", "with", "from", "that", "this", "how", "why", "what", "who",
        "india", "indian", "new", "latest", "news", "update", "report", "2025", "2026", "2027",
    }
    return {w for w in re.findall(r"[a-z0-9]{3,}", str(text or "").lower()) if w not in stop}


def upsert_vault_pack(pack: Dict[str, Any], env: Optional[Dict[str, str]] = None) -> Tuple[bool, str]:
    """Insert/update one structured video pack in Supabase `vault_packs` (fail-soft if table missing)."""
    url, key, _ = _cfg(env)
    if not url or not key:
        return False, "supabase_not_configured"
    try:
        r = httpx.post(
            f"{url}/rest/v1/vault_packs?on_conflict=pack_code",
            headers={
                "apikey": key,
                "Authorization": f"Bearer {key}",
                "Content-Type": "application/json",
                "Prefer": "resolution=merge-duplicates,return=representation",
            },
            json={
                "pack_code": str(pack.get("pack_code") or "").strip(),
                "topic": str(pack.get("topic") or "").strip()[:240],
                "niche": str(pack.get("niche") or "breaking_disaster").strip(),
                "india_score": int(max(0, min(10, int(pack.get("india_score") or 0)))),
                "source_creator": str(pack.get("source_creator") or "")[:160],
                "video_style": str(pack.get("video_style") or pack.get("niche") or "")[:64],
                "facts_json": pack.get("facts_json") or [],
                "photos_json": pack.get("photos_json") or [],
                "clips_json": pack.get("clips_json") or [],
                "vault_chat_id": str(pack.get("vault_chat_id") or ""),
                "header_message_id": pack.get("header_message_id"),
                "status": str(pack.get("status") or "ready"),
            },
            timeout=12.0,
        )
        if r.status_code in (200, 201):
            return True, "ok"
        return False, f"HTTP_{r.status_code}:{r.text[:160]}"
    except Exception as exc:
        return False, f"{type(exc).__name__}:{str(exc)[:120]}"


def fetch_matching_vault_pack(
    topic: str,
    niche: str = "",
    *,
    min_overlap: float = 0.40,
    env: Optional[Dict[str, str]] = None,
) -> Optional[Dict[str, Any]]:
    """Find best matching `ready` pack in Supabase `vault_packs` (fail-soft -> None)."""
    url, key, _ = _cfg(env)
    if not url or not key or not str(topic or "").strip():
        return None
    try:
        r = httpx.get(
            f"{url}/rest/v1/vault_packs?status=eq.ready&select=*&order=created_at.desc&limit=40",
            headers={"apikey": key, "Authorization": f"Bearer {key}"},
            timeout=10.0,
        )
        if r.status_code != 200:
            return None
        rows = r.json()
        if not isinstance(rows, list) or not rows:
            return None
    except Exception:
        return None

    t_toks = _toks(topic)
    if not t_toks:
        return None
    best_row: Optional[Dict[str, Any]] = None
    best_sc = 0.0
    n_clean = str(niche or "").strip().lower()
    for row in rows:
        if not isinstance(row, dict):
            continue
        p_toks = _toks(str(row.get("topic") or ""))
        if not p_toks:
            continue
        ov = len(t_toks & p_toks) / float(max(1, min(len(t_toks), len(p_toks))))
        if n_clean and str(row.get("niche") or "").strip().lower() == n_clean:
            ov += 0.08
        if ov >= min_overlap and ov > best_sc:
            best_sc = ov
            best_row = row
    return best_row


def _tg_download_file(tg_tok: str, file_id: str, dest: Path, max_bytes: int = 18 * 1024 * 1024) -> bool:
    if not tg_tok or not file_id:
        return False
    try:
        meta = httpx.post(
            f"https://api.telegram.org/bot{tg_tok}/getFile",
            json={"file_id": file_id},
            timeout=15.0,
        )
        if meta.status_code != 200:
            return False
        res = (meta.json().get("result") or {})
        fp = str(res.get("file_path") or "").strip()
        fsize = int(res.get("file_size") or 0)
        if not fp or (fsize > 0 and fsize > max_bytes):
            return False
        dl = httpx.get(f"https://api.telegram.org/file/bot{tg_tok}/{fp}", timeout=45.0)
        if dl.status_code != 200 or len(dl.content) < 10000:
            return False
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(dl.content)
        return True
    except Exception:
        dest.unlink(missing_ok=True)
        return False


def download_pack_media(
    pack: Dict[str, Any],
    dest_dir: Path,
    *,
    env: Optional[Dict[str, str]] = None,
) -> Dict[str, List[Dict[str, Any]]]:
    """Download indexed photos & clips from Telegram Bot API using stored `file_id`s."""
    _, _, tg_tok = _cfg(env)
    out: Dict[str, List[Dict[str, Any]]] = {"photos": [], "clips": []}
    if not tg_tok or not isinstance(pack, dict):
        return out
    dest_dir.mkdir(parents=True, exist_ok=True)
    pub_prefix = f"episodes/{dest_dir.name}"

    for idx, ph in enumerate(pack.get("photos_json") or []):
        if not isinstance(ph, dict) or not ph.get("file_id"):
            continue
        fp = dest_dir / f"vault_photo_{idx+1:02d}.jpg"
        if _tg_download_file(tg_tok, str(ph["file_id"]), fp, max_bytes=10 * 1024 * 1024):
            sha = hashlib.sha256(fp.read_bytes()).hexdigest()[:16]
            out["photos"].append(
                {
                    "filename": fp.name,
                    "static_path": f"{pub_prefix}/{fp.name}",
                    "sha256": sha,
                    "vision_score": int(ph.get("score") or 8),
                    "source": str(ph.get("source") or "Vault Pack"),
                    "license": "vault_verified",
                    "caption": str(ph.get("caption") or "")[:120],
                    "url": f"tg://{ph['file_id']}",
                }
            )

    for idx, cl in enumerate(pack.get("clips_json") or []):
        if not isinstance(cl, dict) or not cl.get("file_id"):
            continue
        fp = dest_dir / f"vault_clip_{idx+1:02d}.mp4"
        if _tg_download_file(tg_tok, str(cl["file_id"]), fp, max_bytes=10 * 1024 * 1024):
            out["clips"].append(
                {
                    "filename": fp.name,
                    "static_path": f"{pub_prefix}/{fp.name}",
                    "duration_sec": float(cl.get("duration") or 5.0),
                    "source": str(cl.get("source") or "Vault Clip"),
                    "url": f"tg://{cl['file_id']}",
                }
            )
    return out


def mark_vault_pack_status(
    pack_id_or_code: Any,
    status: str = "used",
    *,
    env: Optional[Dict[str, str]] = None,
) -> bool:
    """Update vault_packs.status (`ready` | `used` | `archived`) fail-softly."""
    url, key, _ = _cfg(env)
    if not url or not key or not pack_id_or_code:
        return False
    st = status if status in ("ready", "used", "archived") else "used"
    filt = f"id=eq.{int(pack_id_or_code)}" if str(pack_id_or_code).isdigit() else f"pack_code=eq.{str(pack_id_or_code)}"
    try:
        r = httpx.patch(
            f"{url}/rest/v1/vault_packs?{filt}",
            headers={"apikey": key, "Authorization": f"Bearer {key}", "Content-Type": "application/json"},
            json={"status": st},
            timeout=10.0,
        )
        return r.status_code in (200, 204)
    except Exception:
        return False
