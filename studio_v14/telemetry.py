"""Live pipeline telemetry emitter writing to Supabase `pipeline_events`.

Non-blocking by design: network or unmigrated-table errors print locally without
crashing renders, while successful writes power the Phase 3C real-time UI feed.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

import httpx

from boardroom_engine.brains import load_env
from boardroom_engine.cloud_sync import _sb_cfg

TABLE = "pipeline_events"
VALID_STAGES = {
    "queued",
    "research",
    "policy_check",
    "audio",
    "coding_tsx",
    "tsc_fix",
    "rendering",
    "qa",
    "packaging",
    "uploading",
    "done",
    "error",
}


def emit_event(
    queue_id: Optional[int],
    stage: str,
    progress_pct: int,
    message: str,
    *,
    job_id: str = "",
    env: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    """Emit one progress event to stdout and Supabase `pipeline_events`."""
    st = str(stage or "queued").strip().lower()
    if st not in VALID_STAGES:
        st = "error" if "err" in st or "fail" in st else "queued"
    pct = max(0, min(100, int(progress_pct)))
    msg = str(message or "").strip()[:500]
    qid_label = f"#{queue_id}" if queue_id else "#-"
    print(f"[EVENT] {qid_label} {st} {pct:3d}% | {msg}", flush=True)

    e = env if env is not None else load_env()
    url, key = _sb_cfg(e)
    if not url or not key:
        return {"ok": False, "error": "supabase_not_configured"}

    payload: Dict[str, Any] = {
        "queue_id": int(queue_id) if queue_id else None,
        "job_id": str(job_id or "")[:120] or None,
        "stage": st,
        "progress_pct": pct,
        "message": msg,
    }
    try:
        r = httpx.post(
            f"{url}/rest/v1/{TABLE}",
            headers={
                "apikey": key,
                "Authorization": f"Bearer {key}",
                "Content-Type": "application/json",
                "Prefer": "return=minimal",
            },
            json=payload,
            timeout=10.0,
        )
        if 200 <= r.status_code < 300:
            return {"ok": True}
        return {"ok": False, "error": f"HTTP_{r.status_code}:{r.text[:140]}"}
    except Exception as exc:
        return {"ok": False, "error": f"{type(exc).__name__}:{str(exc)[:100]}"}


def get_recent_events(
    queue_id: Optional[int] = None,
    limit: int = 30,
    *,
    env: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    """Fetch recent pipeline_events for status checks or UI debugging."""
    e = env if env is not None else load_env()
    url, key = _sb_cfg(e)
    if not url or not key:
        return {"ok": False, "error": "supabase_not_configured", "events": []}
    lim = max(1, min(100, int(limit)))
    q = f"order=created_at.desc&limit={lim}"
    if queue_id is not None:
        q = f"queue_id=eq.{int(queue_id)}&{q}"
    try:
        r = httpx.get(
            f"{url}/rest/v1/{TABLE}?{q}",
            headers={"apikey": key, "Authorization": f"Bearer {key}"},
            timeout=10.0,
        )
        if 200 <= r.status_code < 300:
            rows = r.json()
            return {"ok": True, "events": rows if isinstance(rows, list) else []}
        return {"ok": False, "error": f"HTTP_{r.status_code}:{r.text[:140]}", "events": []}
    except Exception as exc:
        return {"ok": False, "error": f"{type(exc).__name__}", "events": []}
