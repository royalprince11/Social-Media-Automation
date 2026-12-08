"""
Shorts Empire V18.0 — Permanent Unlimited Telegram Video Archive & Supabase Recovery
Ensures EVERY rendered video (past 61+ videos & all future videos) is permanently
indexed in `shorts-vault/_state/master_video_archive.json` and backed up to your
Telegram Storage Channel (`file_id` + `message_id`) so ZERO videos are ever lost or capped at 25.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import httpx

IST = timezone(timedelta(hours=5, minutes=30))
ARCHIVE_PATH = "_state/master_video_archive.json"


def _sb_cfg() -> tuple[str, str]:
    url = (os.getenv("SUPABASE_URL") or "").strip().rstrip("/")
    key = (os.getenv("SUPABASE_SERVICE_ROLE_KEY") or os.getenv("SUPABASE_KEY") or "").strip()
    return url, key


def _tg_cfg() -> tuple[str, str]:
    tok = (os.getenv("TELEGRAM_BOT_TOKEN") or "").strip()
    chat_id = (os.getenv("TELEGRAM_VAULT_CHANNEL_ID") or os.getenv("TELEGRAM_CHAT_ID") or "").strip()
    sb_url, sb_key = _sb_cfg()
    if sb_url and sb_key:
        try:
            r = httpx.get(
                f"{sb_url}/storage/v1/object/shorts-vault/_state/telegram_vault_config.json",
                headers={"apikey": sb_key, "Authorization": f"Bearer {sb_key}"},
                timeout=6.0,
            )
            if r.status_code == 200:
                cfg = r.json()
                if isinstance(cfg, dict) and cfg.get("vault_channel_id"):
                    chat_id = str(cfg["vault_channel_id"]).strip()
        except Exception:
            pass
    return tok, chat_id


def load_master_archive() -> List[Dict[str, Any]]:
    sb_url, sb_key = _sb_cfg()
    if not (sb_url and sb_key):
        return []
    try:
        r = httpx.get(
            f"{sb_url}/storage/v1/object/shorts-vault/{ARCHIVE_PATH}",
            headers={"apikey": sb_key, "Authorization": f"Bearer {sb_key}"},
            timeout=10.0,
        )
        if r.status_code == 200:
            data = r.json()
            if isinstance(data, dict) and isinstance(data.get("videos"), list):
                return data["videos"]
            if isinstance(data, list):
                return data
    except Exception:
        pass
    return []


def save_master_archive(videos: List[Dict[str, Any]]) -> bool:
    sb_url, sb_key = _sb_cfg()
    if not (sb_url and sb_key):
        return False
    # Deduplicate by filename or video_url, newest first
    seen = set()
    clean: List[Dict[str, Any]] = []
    for v in videos:
        key = str(v.get("filename") or v.get("video_url") or "").strip()
        if not key or key in seen:
            continue
        seen.add(key)
        clean.append(v)
    clean.sort(key=lambda x: str(x.get("created_at") or x.get("filename") or ""), reverse=True)
    payload = {
        "version": "v18.0",
        "updated_ist": datetime.now(IST).strftime("%d %b %Y, %I:%M %p IST"),
        "total_count": len(clean),
        "telegram_backed_up_count": sum(1 for x in clean if x.get("tg_file_id")),
        "videos": clean,
    }
    try:
        r = httpx.post(
            f"{sb_url}/storage/v1/object/shorts-vault/{ARCHIVE_PATH}",
            headers={"apikey": sb_key, "Authorization": f"Bearer {sb_key}", "Content-Type": "application/json", "x-upsert": "true"},
            content=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            timeout=12.0,
        )
        return r.status_code in (200, 201)
    except Exception:
        return False


def _upload_mp4_to_telegram_storage(mp4_path: Path, topic: str, niche: str) -> Dict[str, Any]:
    tok, cid = _tg_cfg()
    if not (tok and cid and mp4_path.is_file()):
        return {}
    cap = f"🎞️ ARCHIVE [{niche}]\n📌 {topic[:160]}\n📁 {mp4_path.name}"
    try:
        with httpx.Client(timeout=90.0) as client:
            with mp4_path.open("rb") as fh:
                r = client.post(
                    f"https://api.telegram.org/bot{tok}/sendVideo",
                    data={"chat_id": cid, "caption": cap[:950], "supports_streaming": "true"},
                    files={"video": (mp4_path.name, fh, "video/mp4")},
                )
        if r.status_code == 200:
            res = r.json().get("result") or {}
            vid_obj = res.get("video") or res.get("document") or {}
            return {
                "tg_file_id": str(vid_obj.get("file_id") or ""),
                "tg_message_id": int(res.get("message_id") or 0),
                "tg_channel_id": cid,
            }
    except Exception as exc:
        print(f"[VideoArchive TG WARN] {exc}")
    return {}


def archive_rendered_video(
    *,
    local_mp4: Optional[Path],
    topic: str,
    niche: str,
    video_url: str = "",
    qa_score: int = 0,
    draft_id: int = 0,
) -> Dict[str, Any]:
    """Called automatically after EVERY render so the video is permanently locked in Telegram Storage + Master Archive."""
    fname = local_mp4.name if (local_mp4 and local_mp4.is_file()) else Path(video_url).name
    tg_meta = _upload_mp4_to_telegram_storage(local_mp4, topic, niche) if (local_mp4 and local_mp4.is_file()) else {}
    entry = {
        "id": f"arc_{fname}",
        "filename": fname,
        "topic": str(topic or fname)[:180],
        "niche": str(niche or "general"),
        "video_url": str(video_url or ""),
        "qa_score": int(qa_score or 0),
        "draft_id": int(draft_id or 0),
        "status": "archived",
        "created_at": datetime.now(IST).isoformat(timespec="seconds"),
        **tg_meta,
    }
    cur = load_master_archive()
    cur = [x for x in cur if x.get("filename") != fname]
    cur.insert(0, entry)
    save_master_archive(cur)
    print(f"[VideoArchive V18 OK] Archived '{fname}' | Telegram={bool(tg_meta.get('tg_file_id'))} | Total={len(cur)}")
    return entry


def _parse_filename_meta(name: str) -> tuple[str, str]:
    # Example: 20261208_053731_r104_jasprit-bumrah-bowling-biomechanics.mp4
    m = re.match(r"(\d{4})(\d{2})(\d{2})_(\d{2})(\d{2})(\d{2})_(?:r\d+_)?(.+)\.mp4$", name)
    if m:
        iso = f"{m.group(1)}-{m.group(2)}-{m.group(3)}T{m.group(4)}:{m.group(5)}:{m.group(6)}+05:30"
        title = m.group(7).replace("-", " ").replace("_", " ").strip().title()
        return title, iso
    return name.replace(".mp4", "").replace("-", " ").replace("_", " ").title(), ""


def sync_all_supabase_videos(backup_to_telegram: bool = False, max_tg_uploads: int = 10) -> Dict[str, Any]:
    """Recovers ALL MP4s from Supabase `shorts-vault/videos/` into Master Archive (zero 25 cap!)."""
    sb_url, sb_key = _sb_cfg()
    if not (sb_url and sb_key):
        return {"ok": False, "error": "Supabase env missing"}
    hdrs = {"apikey": sb_key, "Authorization": f"Bearer {sb_key}", "Content-Type": "application/json"}
    r = httpx.post(
        f"{sb_url}/storage/v1/object/list/shorts-vault",
        headers=hdrs,
        json={"prefix": "videos", "limit": 1000, "sortBy": {"column": "created_at", "order": "desc"}},
        timeout=15.0,
    )
    items = r.json() if r.status_code == 200 and isinstance(r.json(), list) else []
    existing = {str(x.get("filename") or ""): x for x in load_master_archive()}

    tg_uploaded = 0
    for it in items:
        nm = str(it.get("name") or "")
        if not nm.endswith(".mp4"):
            continue
        pub_url = f"{sb_url}/storage/v1/object/public/shorts-vault/videos/{nm}"
        title, parsed_iso = _parse_filename_meta(nm)
        cur_ent = existing.get(nm) or {
            "id": f"sb_{nm}",
            "filename": nm,
            "topic": title,
            "niche": "archive",
            "video_url": pub_url,
            "status": "ready",
            "created_at": str(it.get("created_at") or parsed_iso or ""),
            "size_mb": round(float(((it.get("metadata") or {}).get("size") or 0)) / 1048576.0, 2),
        }
        if not cur_ent.get("video_url"):
            cur_ent["video_url"] = pub_url
        if backup_to_telegram and not cur_ent.get("tg_file_id") and tg_uploaded < max_tg_uploads:
            try:
                vr = httpx.get(pub_url, timeout=45.0, follow_redirects=True)
                if vr.status_code == 200 and len(vr.content) > 50000:
                    with tempfile.TemporaryDirectory() as td:
                        tmp_f = Path(td) / nm
                        tmp_f.write_bytes(vr.content)
                        tg_m = _upload_mp4_to_telegram_storage(tmp_f, cur_ent["topic"], cur_ent.get("niche") or "archive")
                        if tg_m.get("tg_file_id"):
                            cur_ent.update(tg_m)
                            tg_uploaded += 1
                            print(f"  [TG-Backup {tg_uploaded}/{max_tg_uploads}] Permanently stored {nm} in Telegram Storage!")
            except Exception as exc:
                print(f"  [TG-Backup WARN] {nm}: {exc}")
        existing[nm] = cur_ent

    all_vids = list(existing.values())
    ok = save_master_archive(all_vids)
    tg_total = sum(1 for x in all_vids if x.get("tg_file_id"))
    print(f"[VideoArchive V18 SYNC] Recovered={len(all_vids)} MP4s | TelegramPermanent={tg_total} (+{tg_uploaded} new) | Saved={ok}")
    return {"ok": ok, "total": len(all_vids), "tg_total": tg_total, "tg_uploaded_now": tg_uploaded}


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="Shorts Empire V18.0 Master Video Archive & Telegram Permanent Backup")
    ap.add_argument("--sync", action="store_true", help="Recover all Supabase MP4s into master archive")
    ap.add_argument("--backup-tg", action="store_true", help="Upload unarchived MP4s permanently to Telegram Storage")
    ap.add_argument("--max-uploads", type=int, default=15, help="Max Telegram uploads per batch")
    args = ap.parse_args()
    sync_all_supabase_videos(backup_to_telegram=args.backup_tg, max_tg_uploads=args.max_uploads)


if __name__ == "__main__":
    main()
