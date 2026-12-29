"""
Shorts Empire V18.2 — Permanent Unlimited Telegram Media Vault Archive
HARD LOCKED to Shorts Empire Media Vault (_state/tg_vault_config.json).
NEVER falls back to TELEGRAM_CHAT_ID (Shorts Empire Studio).
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import tempfile
import time
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import httpx

IST = timezone(timedelta(hours=5, minutes=30))
ARCHIVE_PATH = "_state/master_video_archive.json"
VAULT_CFG_PATH = "_state/tg_vault_config.json"


def _sb_cfg() -> Tuple[str, str]:
    url = (os.getenv("SUPABASE_URL") or "").strip().rstrip("/")
    key = (os.getenv("SUPABASE_SERVICE_ROLE_KEY") or os.getenv("SUPABASE_KEY") or "").strip()
    return url, key


def resolve_media_vault_target() -> Tuple[str, str, str]:
    """
    Resolve (bot_token, media_vault_channel_id, vault_title) with HARD SAFETY LOCK.
    Raises RuntimeError if it cannot confirm a dedicated Media Vault channel distinct from Studio chat.
    """
    tok = (os.getenv("TELEGRAM_BOT_TOKEN") or "").strip()
    studio_cid = (os.getenv("TELEGRAM_CHAT_ID") or "").strip()
    if not tok:
        raise RuntimeError("TELEGRAM_BOT_TOKEN missing")

    vault_cid = (os.getenv("TELEGRAM_VAULT_CHANNEL_ID") or "").strip()
    vault_title = "Shorts Empire Media Vault"

    sb_url, sb_key = _sb_cfg()
    if not vault_cid and sb_url and sb_key:
        try:
            r = httpx.get(
                f"{sb_url}/storage/v1/object/shorts-vault/{VAULT_CFG_PATH}?t={int(time.time())}",
                headers={"apikey": sb_key, "Authorization": f"Bearer {sb_key}"},
                timeout=8.0,
            )
            if r.status_code == 200:
                cfg = r.json()
                if isinstance(cfg, dict):
                    vault_cid = str(cfg.get("vault_channel_id") or cfg.get("channel_id") or cfg.get("chat_id") or "").strip()
                    vault_title = str(cfg.get("title") or cfg.get("channel_title") or vault_title).strip()
        except Exception:
            pass

    if not vault_cid:
        try:
            from brain.telegram_vault import get_vault_channel_id
            vault_cid = str(get_vault_channel_id() or "").strip()
        except Exception:
            pass

    if not vault_cid:
        raise RuntimeError("HARD LOCK ABORT: Media Vault channel ID not found in _state/tg_vault_config.json!")
    if studio_cid and vault_cid == studio_cid:
        raise RuntimeError(
            f"HARD LOCK ABORT: Resolved Vault ID ({vault_cid}) equals TELEGRAM_CHAT_ID (Shorts Empire Studio)! Refusing to spam Studio."
        )

    # Confirm actual Telegram channel metadata via getChat
    try:
        cr = httpx.post(f"https://api.telegram.org/bot{tok}/getChat", json={"chat_id": vault_cid}, timeout=8.0)
        if cr.status_code == 200 and cr.json().get("ok"):
            chat_obj = cr.json().get("result") or {}
            ctype = str(chat_obj.get("type") or "")
            vault_title = str(chat_obj.get("title") or vault_title)
            if ctype == "private":
                raise RuntimeError(f"HARD LOCK ABORT: Target {vault_cid} is a private DM chat, not Media Vault channel!")
    except RuntimeError:
        raise
    except Exception:
        pass

    return tok, vault_cid, vault_title


def load_master_archive() -> List[Dict[str, Any]]:
    sb_url, sb_key = _sb_cfg()
    if not (sb_url and sb_key):
        return []
    try:
        r = httpx.get(
            f"{sb_url}/storage/v1/object/shorts-vault/{ARCHIVE_PATH}?t={int(time.time())}",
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
        "version": "v18.2",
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


def _upload_mp4_to_media_vault(mp4_path: Path, topic: str, niche: str) -> Dict[str, Any]:
    if not mp4_path.is_file():
        return {}
    tok, vault_cid, vault_title = resolve_media_vault_target()
    cap = f"🎞️ VAULT ARCHIVE [{niche}]\n📌 {topic[:160]}\n📁 {mp4_path.name}"
    with httpx.Client(timeout=120.0) as client:
        with mp4_path.open("rb") as fh:
            r = client.post(
                f"https://api.telegram.org/bot{tok}/sendVideo",
                data={"chat_id": vault_cid, "caption": cap[:950], "supports_streaming": "true"},
                files={"video": (mp4_path.name, fh, "video/mp4")},
            )
    if r.status_code == 200 and r.json().get("ok"):
        res = r.json().get("result") or {}
        vid_obj = res.get("video") or res.get("document") or {}
        fid = str(vid_obj.get("file_id") or "")
        if fid:
            return {
                "tg_file_id": fid,
                "tg_message_id": int(res.get("message_id") or 0),
                "tg_channel_id": vault_cid,
                "tg_channel_title": vault_title,
            }
    print(f"[VideoArchive VAULT WARN] HTTP {r.status_code}: {r.text[:160]}")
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
    """Automatically saves every newly rendered MP4 into Shorts Empire Media Vault + Master Archive."""
    fname = local_mp4.name if (local_mp4 and local_mp4.is_file()) else Path(video_url).name
    tg_meta: Dict[str, Any] = {}
    if local_mp4 and local_mp4.is_file():
        try:
            tg_meta = _upload_mp4_to_media_vault(local_mp4, topic, niche)
        except Exception as exc:
            print(f"[VideoArchive VAULT LOCK] {exc}")
    entry = {
        "id": f"arc_{fname}",
        "filename": fname,
        "topic": str(topic or fname)[:180],
        "niche": str(niche or "general"),
        "video_url": str(video_url or ""),
        "qa_score": int(qa_score or 0),
        "draft_id": int(draft_id or 0),
        "status": "tg_archived" if tg_meta.get("tg_file_id") else "ready",
        "created_at": datetime.now(IST).isoformat(timespec="seconds"),
        **tg_meta,
    }
    cur = load_master_archive()
    cur = [x for x in cur if x.get("filename") != fname]
    cur.insert(0, entry)
    save_master_archive(cur)
    print(f"[VideoArchive V18.2 OK] '{fname}' -> {tg_meta.get('tg_channel_title', 'IndexOnly')} | Total={len(cur)}")
    return entry


def _sb_read_queue_seo(queue_id: int) -> Tuple[bool, Dict[str, Any]]:
    sb_url, sb_key = _sb_cfg()
    if not (sb_url and sb_key and queue_id):
        return False, {}
    try:
        r = httpx.get(
            f"{sb_url}/rest/v1/episode_queue?id=eq.{int(queue_id)}&select=seo_json&limit=1",
            headers={"apikey": sb_key, "Authorization": f"Bearer {sb_key}"},
            timeout=10.0,
        )
        if r.status_code == 200:
            rows = r.json()
            if isinstance(rows, list) and rows and isinstance(rows[0], dict):
                sj = rows[0].get("seo_json")
                return True, dict(sj) if isinstance(sj, dict) else {}
    except Exception:
        pass
    return False, {}


def _sb_write_queue_seo(queue_id: int, seo_obj: Dict[str, Any]) -> bool:
    sb_url, sb_key = _sb_cfg()
    if not (sb_url and sb_key and queue_id):
        return False
    try:
        r = httpx.patch(
            f"{sb_url}/rest/v1/episode_queue?id=eq.{int(queue_id)}",
            headers={"apikey": sb_key, "Authorization": f"Bearer {sb_key}", "Content-Type": "application/json"},
            json={"seo_json": seo_obj},
            timeout=10.0,
        )
        return 200 <= r.status_code < 300
    except Exception:
        return False


def _is_recent_iso(raw_iso: Any, max_age_sec: float = 300.0) -> bool:
    s = str(raw_iso or "").strip()
    if not s:
        return False
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        age = (datetime.now(timezone.utc) - dt.astimezone(timezone.utc)).total_seconds()
        return 0.0 <= age < float(max_age_sec)
    except Exception:
        return False


def archive_final_episode_to_vault(
    *,
    local_mp4: Path,
    queue_id: int,
    niche: str,
    topic: str,
    duration_sec: float = 0.0,
    job_id: str = "",
    tag: str = "#FINAL_VIDEO",
    existing_seo: Optional[Dict[str, Any]] = None,
    env: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    """Archive a completed final MP4 to TELEGRAM_VAULT_CHANNEL_ID with atomic DB lock + strict dedup."""
    e = env or {}
    vp = Path(local_mp4)
    if not vp.is_file():
        return {"ok": False, "error": "video_file_missing"}

    # Temporarily hydrate os.environ if caller passed env dict (never logs secrets)
    prev_env: Dict[str, Optional[str]] = {}
    for k in ("TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID", "TELEGRAM_VAULT_CHANNEL_ID", "SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY", "SUPABASE_KEY"):
        if e.get(k) and not os.getenv(k):
            prev_env[k] = None
            os.environ[k] = str(e[k]).strip()

    lock_owned = False
    upload_nonce = ""
    try:
        # 1. Re-fetch latest episode_queue.seo_json right before uploading (never trust stale caller copy!)
        seo_ok, latest_seo = _sb_read_queue_seo(queue_id) if queue_id else (False, {})
        if not seo_ok and isinstance(existing_seo, dict):
            latest_seo = dict(existing_seo)
        if latest_seo.get("vault_video_msg_id") or latest_seo.get("vault_video_file_id"):
            return {
                "ok": True,
                "skipped": "already_archived_in_seo",
                "vault_video_file_id": str(latest_seo.get("vault_video_file_id") or ""),
                "vault_video_msg_id": int(latest_seo.get("vault_video_msg_id") or 0),
                "vault_channel_id": str(latest_seo.get("vault_channel_id") or ""),
            }
        if _is_recent_iso(latest_seo.get("vault_upload_started_at"), max_age_sec=300.0):
            return {"ok": True, "skipped": "vault_upload_in_progress"}

        # 2. Check master archive index as secondary belt-and-suspenders dedup
        if queue_id:
            for arc in load_master_archive():
                if int(arc.get("draft_id") or 0) == int(queue_id) and arc.get("tg_file_id") and arc.get("tg_message_id"):
                    return {
                        "ok": True,
                        "skipped": "already_archived_in_master",
                        "vault_video_file_id": str(arc["tg_file_id"]),
                        "vault_video_msg_id": int(arc["tg_message_id"]),
                        "vault_channel_id": str(arc.get("tg_channel_id") or ""),
                    }

        # 3. Acquire atomic claim lock via nonce + verify ownership on re-read before sendVideo
        if queue_id and seo_ok:
            upload_nonce = uuid.uuid4().hex
            now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            claimed_seo = {**latest_seo, "vault_upload_started_at": now_iso, "vault_upload_nonce": upload_nonce}
            if not _sb_write_queue_seo(queue_id, claimed_seo):
                return {"ok": False, "error": "vault_lock_write_failed"}
            time.sleep(0.15)
            ver_ok, ver_seo = _sb_read_queue_seo(queue_id)
            if not ver_ok:
                return {"ok": False, "error": "vault_lock_verify_failed"}
            if ver_seo.get("vault_video_msg_id") or ver_seo.get("vault_video_file_id"):
                return {
                    "ok": True,
                    "skipped": "already_archived_race_won_by_other",
                    "vault_video_file_id": str(ver_seo.get("vault_video_file_id") or ""),
                    "vault_video_msg_id": int(ver_seo.get("vault_video_msg_id") or 0),
                    "vault_channel_id": str(ver_seo.get("vault_channel_id") or ""),
                }
            if str(ver_seo.get("vault_upload_nonce") or "") != upload_nonce:
                return {"ok": True, "skipped": "vault_lock_lost_to_other"}
            lock_owned = True
            latest_seo = ver_seo

        tok, vault_cid, vault_title = resolve_media_vault_target()
        dur_str = f"{float(duration_sec or 0.0):.1f}s" if duration_sec else "n/a"
        cap_tag = str(tag or "#FINAL_VIDEO").strip() or "#FINAL_VIDEO"
        cap = f"{cap_tag} | #{int(queue_id)} | {str(niche or 'general').strip()} | {str(topic or vp.name).strip()[:140]} | {dur_str}"
        data: Dict[str, str] = {"chat_id": vault_cid, "caption": cap[:950], "supports_streaming": "true"}
        if duration_sec and int(round(duration_sec)) > 0:
            data["duration"] = str(int(round(duration_sec)))
        with httpx.Client(timeout=120.0) as client:
            with vp.open("rb") as fh:
                r = client.post(
                    f"https://api.telegram.org/bot{tok}/sendVideo",
                    data=data,
                    files={"video": (vp.name, fh, "video/mp4")},
                )
        if r.status_code != 200 or not (r.json() or {}).get("ok"):
            return {"ok": False, "error": f"HTTP_{r.status_code}:{r.text[:140]}"}
        res = r.json().get("result") or {}
        vid_obj = res.get("video") or res.get("document") or {}
        fid = str(vid_obj.get("file_id") or "")
        mid = int(res.get("message_id") or 0)
        if not fid:
            return {"ok": False, "error": "missing_file_id"}

        uploaded_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        if queue_id and lock_owned:
            _, cur_seo = _sb_read_queue_seo(queue_id)
            done_seo = dict(cur_seo or latest_seo)
            done_seo.pop("vault_upload_started_at", None)
            done_seo.pop("vault_upload_nonce", None)
            done_seo["vault_video_file_id"] = fid
            done_seo["vault_video_msg_id"] = mid
            done_seo["vault_channel_id"] = vault_cid
            done_seo["vault_uploaded_at"] = uploaded_iso
            _sb_write_queue_seo(queue_id, done_seo)
            lock_owned = False  # Completed cleanly; do not clear in finally

        cur = load_master_archive()
        fname = f"{job_id}_{vp.name}" if job_id else vp.name
        cur = [x for x in cur if x.get("filename") != fname and int(x.get("draft_id") or -1) != int(queue_id or -2)]
        cur.insert(0, {
            "id": f"arc_q{queue_id}_{vp.name}" if queue_id else f"arc_{fname}",
            "filename": fname,
            "topic": str(topic or vp.name)[:180],
            "niche": str(niche or "general"),
            "draft_id": int(queue_id or 0),
            "duration_sec": round(float(duration_sec or 0.0), 2),
            "status": "tg_archived",
            "created_at": datetime.now(IST).isoformat(timespec="seconds"),
            "tg_file_id": fid,
            "tg_message_id": mid,
            "tg_channel_id": vault_cid,
            "tg_channel_title": vault_title,
        })
        save_master_archive(cur)
        return {
            "ok": True,
            "skipped": "",
            "vault_video_file_id": fid,
            "vault_video_msg_id": mid,
            "vault_channel_id": vault_cid,
            "vault_channel_title": vault_title,
        }
    except Exception as exc:
        return {"ok": False, "error": f"{type(exc).__name__}:{str(exc)[:140]}"}
    finally:
        # On failure/early exception, release lock ONLY if our nonce still owns it so retries succeed cleanly
        if lock_owned and queue_id and upload_nonce:
            try:
                ok_c, cur_seo = _sb_read_queue_seo(queue_id)
                if ok_c and str(cur_seo.get("vault_upload_nonce") or "") == upload_nonce:
                    cur_seo.pop("vault_upload_started_at", None)
                    cur_seo.pop("vault_upload_nonce", None)
                    _sb_write_queue_seo(queue_id, cur_seo)
            except Exception:
                pass
        for k, v in prev_env.items():
            if v is None:
                os.environ.pop(k, None)


def _parse_filename_meta(name: str) -> Tuple[str, str]:
    m = re.match(r"(\d{4})(\d{2})(\d{2})_(\d{2})(\d{2})(\d{2})_(?:r\d+_)?(.+)\.mp4$", name)
    if m:
        iso = f"{m.group(1)}-{m.group(2)}-{m.group(3)}T{m.group(4)}:{m.group(5)}:{m.group(6)}+05:30"
        title = m.group(7).replace("-", " ").replace("_", " ").strip().title()
        return title, iso
    return name.replace(".mp4", "").replace("-", " ").replace("_", " ").title(), ""


def sync_all_supabase_videos(backup_to_telegram: bool = False, max_tg_uploads: int = 5) -> Dict[str, Any]:
    """Recovers ALL MP4s from Supabase shorts-vault/videos/ and backs them up ONLY into Shorts Empire Media Vault."""
    sb_url, sb_key = _sb_cfg()
    if not (sb_url and sb_key):
        return {"ok": False, "error": "Supabase env missing"}

    vault_title = ""
    if backup_to_telegram:
        _, vault_cid, vault_title = resolve_media_vault_target()
        print(f"[MediaVault LOCK VERIFIED] Target='{vault_title}' ({vault_cid}) — Studio chat protected!")

    hdrs = {"apikey": sb_key, "Authorization": f"Bearer {sb_key}", "Content-Type": "application/json"}
    r = httpx.post(
        f"{sb_url}/storage/v1/object/list/shorts-vault",
        headers=hdrs,
        json={"prefix": "videos", "limit": 1000, "sortBy": {"column": "created_at", "order": "desc"}},
        timeout=15.0,
    )
    items = r.json() if r.status_code == 200 and isinstance(r.json(), list) else []
    existing = {str(x.get("filename") or ""): x for x in load_master_archive()}

    # First ensure all bucket items are registered in existing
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
        existing[nm] = cur_ent

    tg_uploaded = 0
    if backup_to_telegram and max_tg_uploads > 0:
        ordered = sorted(existing.values(), key=lambda x: str(x.get("created_at") or x.get("filename") or ""), reverse=True)
        for cur_ent in ordered:
            if tg_uploaded >= max_tg_uploads:
                break
            if cur_ent.get("tg_file_id"):
                continue
            nm = str(cur_ent.get("filename") or "")
            pub_url = str(cur_ent.get("video_url") or "")
            if not (nm and pub_url):
                continue
            try:
                vr = httpx.get(pub_url, timeout=60.0, follow_redirects=True)
                if vr.status_code == 200 and len(vr.content) > 50000:
                    with tempfile.TemporaryDirectory() as td:
                        tmp_f = Path(td) / nm
                        tmp_f.write_bytes(vr.content)
                        tg_m = _upload_mp4_to_media_vault(tmp_f, cur_ent["topic"], cur_ent.get("niche") or "archive")
                        if tg_m.get("tg_file_id"):
                            cur_ent.update(tg_m)
                            cur_ent["status"] = "tg_archived"
                            existing[nm] = cur_ent
                            tg_uploaded += 1
                            # Save incrementally after EACH upload so zero duplicates ever occur!
                            save_master_archive(list(existing.values()))
                            print(f"  [MediaVault {tg_uploaded}/{max_tg_uploads}] Stored '{nm}' -> {vault_title}!")
                            time.sleep(1.5)
            except Exception as exc:
                print(f"  [MediaVault WARN] {nm}: {exc}")

    all_vids = list(existing.values())
    ok = save_master_archive(all_vids)
    tg_total = sum(1 for x in all_vids if x.get("tg_file_id"))
    print(f"[VideoArchive V18.2 SYNC] Total={len(all_vids)} MP4s | MediaVaultPermanent={tg_total} (+{tg_uploaded} new) | Saved={ok}")
    return {"ok": ok, "total": len(all_vids), "tg_total": tg_total, "tg_uploaded_now": tg_uploaded, "vault_title": vault_title}


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="Shorts Empire V18.2 Media Vault Permanent Archive")
    ap.add_argument("--sync", action="store_true", help="Index all Supabase MP4s")
    ap.add_argument("--backup-tg", action="store_true", help="Backup unarchived MP4s ONLY into Shorts Empire Media Vault")
    ap.add_argument("--max-uploads", type=int, default=5, help="Max uploads per batch")
    args = ap.parse_args()
    sync_all_supabase_videos(backup_to_telegram=args.backup_tg, max_tg_uploads=args.max_uploads)


if __name__ == "__main__":
    main()
