"""Sync Boardroom audit bundles to Supabase Storage bucket `shorts-vault`."""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import httpx

from .brains import load_env

ROOT_DIR = Path(__file__).resolve().parent.parent
BOARDROOM_OUT = ROOT_DIR / "boardroom_output"
BUCKET = "shorts-vault"


def _sb_cfg(env: Dict[str, str]) -> Tuple[str, str]:
    url = (env.get("SUPABASE_URL") or "").strip().rstrip("/")
    key = (
        env.get("SUPABASE_SERVICE_ROLE_KEY")
        or env.get("SUPABASE_KEY")
        or env.get("SUPABASE_SECRET_KEY")
        or ""
    ).strip()
    return url, key


def _sb_put_json(url: str, key: str, obj_path: str, payload: Any) -> Tuple[bool, str]:
    clean = obj_path.lstrip("/")
    endpoint = f"{url}/storage/v1/object/{BUCKET}/{clean}"
    headers = {
        "apikey": key,
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json",
        "x-upsert": "true",
    }
    raw = json.dumps(payload, indent=2, ensure_ascii=False).encode("utf-8")
    last_err = "upload_failed"
    for method in ("POST", "PUT"):
        try:
            r = httpx.request(method, endpoint, headers=headers, content=raw, timeout=25)
            if r.status_code in (200, 201):
                return True, f"HTTP_{r.status_code}"
            last_err = f"{method}_HTTP_{r.status_code}:{r.text[:120]}"
        except Exception as exc:
            last_err = f"{method}_{type(exc).__name__}"
    return False, last_err


def _sb_get_json(url: str, key: str, obj_path: str) -> Optional[Any]:
    clean = obj_path.lstrip("/")
    endpoint = f"{url}/storage/v1/object/{BUCKET}/{clean}"
    headers = {"apikey": key, "Authorization": f"Bearer {key}"}
    try:
        r = httpx.get(endpoint, headers=headers, timeout=15)
        if r.status_code == 200:
            return r.json()
    except Exception:
        pass
    return None


def sync_audit_bundle(bundle_path: Optional[Path] = None) -> Tuple[bool, str]:
    env = load_env()
    url, key = _sb_cfg(env)
    if not url or not key:
        return False, "supabase_not_configured"

    if bundle_path is None:
        cands = sorted(BOARDROOM_OUT.glob("ed_*/audit_bundle.json"), key=lambda p: p.stat().st_mtime, reverse=True)
        if not cands:
            return False, "no_audit_bundle_found"
        bundle_path = cands[0]

    bp = Path(bundle_path)
    if not bp.is_file():
        return False, f"missing:{bp}"

    bundle = json.loads(bp.read_text(encoding="utf-8"))
    job_id = str(bundle.get("job_id") or bp.parent.name).strip()
    ok_b, info_b = _sb_put_json(url, key, f"boardroom/{job_id}/audit_bundle.json", bundle)
    if not ok_b:
        return False, f"bundle_upload:{info_b}"

    sup = bundle.get("supervisor") or {}
    entry = {
        "job_id": job_id,
        "section": bundle.get("section", "editorial_real_media"),
        "topic": bundle.get("topic", "Untitled"),
        "niche": bundle.get("niche", "editorial_real_media"),
        "created_at": bundle.get("created_at", ""),
        "elapsed_sec": bundle.get("elapsed_sec", 0),
        "winner": sup.get("winning_agent_id", ""),
        "beats_count": len(((sup.get("final_chapter") or {}).get("beats") or [])),
    }

    existing = _sb_get_json(url, key, "boardroom/index.json")
    idx_list: List[Dict[str, Any]] = existing if isinstance(existing, list) else []
    idx_list = [x for x in idx_list if isinstance(x, dict) and x.get("job_id") != job_id]
    idx_list.insert(0, entry)
    idx_list = idx_list[:40]

    ok_i, info_i = _sb_put_json(url, key, "boardroom/index.json", idx_list)
    if not ok_i:
        return False, f"index_upload:{info_i}"
    return True, f"synced:{job_id}"


if __name__ == "__main__":
    arg = Path(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].strip() else None
    ok, info = sync_audit_bundle(arg)
    print(f"[CLOUD_SYNC] ok={ok} | {info}")
    sys.exit(0 if ok else 1)