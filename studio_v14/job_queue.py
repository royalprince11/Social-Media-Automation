"""Shared Supabase FIFO queue & settings client for Phase 3A Automation.

Zero double renders, zero git merge conflicts:
- Reuses Supabase credentials convention from `boardroom_engine/cloud_sync.py`.
- Atomic conditional PATCH (?id=eq.<id>&status=eq.pending) guarantees one winner.
- Respects `system_settings.automation_paused`, `runner_preference`, slug dedupe,
  heartbeat leases (`stale_minutes=40`), and dead-letter cap (`retry_count <= 2`).
"""
from __future__ import annotations

import argparse
import json
import os
import re
import socket
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import quote

import httpx

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from boardroom_engine.brains import load_env  # noqa: E402
from boardroom_engine.cloud_sync import _sb_cfg  # noqa: E402
from studio_v14.telemetry import emit_event, get_recent_events  # noqa: E402

TABLE = "episode_queue"
SETTINGS_TABLE = "system_settings"
WORKER_HEARTBEAT_KEY = "local_worker_heartbeat"
DEFAULT_WORKER_ONLINE_MAX_AGE_SEC = 240  # 4 min threshold
MAX_RETRY_COUNT = 2  # retry_count allowed: 0, 1, 2 (3rd failure dead-letters as `failed`)

VALID_JOB_TYPES = {"create", "edit_episode"}
VALID_SOURCES = {"telegram", "github_cron", "web_ui", "local_cli"}
VALID_PREFS = {"auto", "local", "github"}
VALID_RENDER_POLICIES = {"local_only_default", "hybrid_auto"}
OFFLINE_ALERT_KEY = "offline_alert_sent"
OFFLINE_ALERT_COOLDOWN_SEC = 6 * 3600
VALID_STATUSES = {
    "pending",
    "claimed_local",
    "claimed_gh",
    "awaiting_approval",
    "approved",
    "scheduled",
    "published",
    "rejected",
    "completed",
    "failed",
}
DONE_TODAY_STATUSES = ("awaiting_approval", "approved", "scheduled", "published", "completed")
DEDUPE_STATUSES = ("pending", "claimed_local", "claimed_gh", "awaiting_approval", "approved", "scheduled", "published", "completed")


def slugify_topic(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", str(text or "").lower()).strip("-")
    return s[:64] or "untitled"


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _utc_iso(dt: Optional[datetime] = None) -> str:
    return (dt or _utc_now()).astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _get_tz(tz_name: str = "Asia/Kolkata") -> Any:
    try:
        from zoneinfo import ZoneInfo

        return ZoneInfo(tz_name)
    except Exception:
        if tz_name in ("Asia/Kolkata", "IST"):
            return timezone(timedelta(hours=5, minutes=30))
        return timezone.utc


def _headers(key: str, prefer: str = "") -> Dict[str, str]:
    h = {
        "apikey": key,
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json",
    }
    if prefer:
        h["Prefer"] = prefer
    return h


def is_configured(env: Optional[Dict[str, str]] = None) -> Tuple[bool, str]:
    e = env if env is not None else load_env()
    url, key = _sb_cfg(e)
    if not url:
        return False, "SUPABASE_URL missing"
    if not key:
        return False, "SUPABASE_SERVICE_ROLE_KEY missing"
    return True, f"{url}/rest/v1/{TABLE}"


def _rest_request(
    method: str,
    table: str,
    query: str,
    *,
    body: Optional[Any] = None,
    prefer: str = "",
    timeout: float = 15.0,
    env: Optional[Dict[str, str]] = None,
) -> Tuple[bool, int, Any, str]:
    e = env if env is not None else load_env()
    url, key = _sb_cfg(e)
    if not url or not key:
        return False, 0, None, "supabase_not_configured"
    endpoint = f"{url}/rest/v1/{table}" + (f"?{query}" if query else "")
    try:
        r = httpx.request(method, endpoint, headers=_headers(key, prefer=prefer), json=body, timeout=timeout)
        data: Any = None
        if r.text.strip():
            try:
                data = r.json()
            except Exception:
                data = r.text[:400]
        if 200 <= r.status_code < 300:
            return True, r.status_code, data, ""
        return False, r.status_code, data, f"HTTP_{r.status_code}:{str(r.text)[:240]}"
    except Exception as exc:
        return False, 0, None, f"{type(exc).__name__}:{str(exc)[:160]}"


def get_setting(key: str, default: Any = None, *, env: Optional[Dict[str, str]] = None) -> Any:
    ok, _, rows, _ = _rest_request("GET", SETTINGS_TABLE, f"key=eq.{quote(key)}&select=value_json&limit=1", env=env)
    if ok and isinstance(rows, list) and rows:
        return rows[0].get("value_json", default)
    return default


def set_setting(key: str, value: Any, *, env: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
    ok, _, data, err = _rest_request(
        "POST",
        SETTINGS_TABLE,
        "on_conflict=key",
        body={"key": key, "value_json": value, "updated_at": _utc_iso()},
        prefer="resolution=merge-duplicates,return=representation",
        env=env,
    )
    if not ok:
        return {"ok": False, "error": err}
    return {"ok": True, "setting": data[0] if isinstance(data, list) and data else data}


def is_automation_paused(env: Optional[Dict[str, str]] = None) -> bool:
    val = get_setting("automation_paused", False, env=env)
    if isinstance(val, bool):
        return val
    return str(val).strip().lower() in ("true", "1", "yes")


def get_approval_mode(env: Optional[Dict[str, str]] = None) -> str:
    val = str(get_setting("approval_mode", "approve_first", env=env) or "approve_first").strip().lower()
    return val if val in ("approve_first", "auto_publish", "draft_only") else "approve_first"


def get_render_policy(env: Optional[Dict[str, str]] = None) -> str:
    """Return routing policy: 'local_only_default' (strict default) or 'hybrid_auto'."""
    val = str(get_setting("render_policy", "local_only_default", env=env) or "local_only_default").strip().lower()
    return val if val in VALID_RENDER_POLICIES else "local_only_default"


def get_job_row(queue_id: int, *, env: Optional[Dict[str, str]] = None) -> Optional[Dict[str, Any]]:
    ok, _, rows, _ = _rest_request(
        "GET",
        TABLE,
        f"id=eq.{int(queue_id)}&select=id,topic,niche,status,runner_preference,job_type,target_job_id,retry_count&limit=1",
        env=env,
    )
    if ok and isinstance(rows, list) and rows:
        return rows[0]
    return None


def get_pending_local_or_auto_jobs(limit: int = 15, *, env: Optional[Dict[str, str]] = None) -> List[Dict[str, Any]]:
    lim = max(1, min(30, int(limit)))
    ok, _, rows, _ = _rest_request(
        "GET",
        TABLE,
        f"status=eq.pending&runner_preference=in.(auto,local)&retry_count=lte.{MAX_RETRY_COUNT}"
        f"&select=id,topic,runner_preference,job_type,created_at&order=created_at.asc&limit={lim}",
        env=env,
    )
    return rows if (ok and isinstance(rows, list)) else []


def send_offline_worker_alerts(pending_jobs: List[Dict[str, Any]], *, env: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
    """Send at most ONE Telegram alert per pending local/auto job per 6h when laptop worker is offline."""
    e = env if env is not None else load_env()
    tok = str(e.get("TELEGRAM_BOT_TOKEN") or os.environ.get("TELEGRAM_BOT_TOKEN") or "").strip()
    cid = str(e.get("TELEGRAM_CHAT_ID") or os.environ.get("TELEGRAM_CHAT_ID") or "").strip()
    if not (tok and cid):
        return {"ok": False, "sent": 0, "skipped": len(pending_jobs), "reason": "telegram_not_configured"}

    raw_state = get_setting(OFFLINE_ALERT_KEY, {}, env=e)
    alerts: Dict[str, str] = dict(raw_state) if isinstance(raw_state, dict) else {}
    now = _utc_now()

    # Prune stale alert markers older than 7 days so settings row stays compact.
    pruned: Dict[str, str] = {}
    for k, ts_s in alerts.items():
        try:
            dt = datetime.fromisoformat(str(ts_s).replace("Z", "+00:00"))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            if (now - dt.astimezone(timezone.utc)).total_seconds() < 7 * 86400:
                pruned[str(k)] = str(ts_s)
        except Exception:
            continue
    alerts = pruned

    sent_ids: List[int] = []
    skipped_ids: List[int] = []
    dirty = False
    for job in pending_jobs:
        if len(sent_ids) >= 3:
            break
        qid = int(job.get("id") or 0)
        if not qid:
            continue
        key = str(qid)
        prev_s = alerts.get(key)
        if prev_s:
            try:
                prev_dt = datetime.fromisoformat(str(prev_s).replace("Z", "+00:00"))
                if prev_dt.tzinfo is None:
                    prev_dt = prev_dt.replace(tzinfo=timezone.utc)
                if (now - prev_dt.astimezone(timezone.utc)).total_seconds() < OFFLINE_ALERT_COOLDOWN_SEC:
                    skipped_ids.append(qid)
                    continue
            except Exception:
                pass

        topic_clean = re.sub(r"\s+", " ", str(job.get("topic") or "Untitled")).strip()[:140]
        msg = (
            f"⏸️ Laptop worker offline hai — #{qid} ({topic_clean}) waiting for Antigravity 3D.\n"
            "Laptop ON hai toh Desktop par Start-Studio-Worker.bat chalao."
        )
        payload = {
            "chat_id": cid,
            "text": msg,
            "disable_web_page_preview": True,
            "reply_markup": {
                "inline_keyboard": [
                    [
                        {"text": "⚡ Force Cloud 2D", "callback_data": f"eq_force_gh:{qid}"},
                        {"text": "⏳ Wait for Laptop", "callback_data": f"eq_wait_local:{qid}"},
                    ]
                ]
            },
        }
        try:
            r = httpx.post(f"https://api.telegram.org/bot{tok}/sendMessage", json=payload, timeout=15.0)
            if r.status_code == 200 and bool((r.json() or {}).get("ok")):
                alerts[key] = _utc_iso(now)
                sent_ids.append(qid)
                dirty = True
            else:
                skipped_ids.append(qid)
        except Exception:
            skipped_ids.append(qid)

    if dirty:
        set_setting(OFFLINE_ALERT_KEY, alerts, env=e)
    return {"ok": True, "sent": len(sent_ids), "sent_ids": sent_ids, "skipped_ids": skipped_ids}


def evaluate_gh_guard(
    *,
    force_run: bool = False,
    explicit_qid: str = "",
    explicit_topic: str = "",
    env: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    """Centralized GitHub Actions takeover guard honoring render_policy & strict local lock."""
    e = env if env is not None else load_env()
    rel_local = release_stale_claims(stale_minutes=20, runner_status_filter="claimed_local", env=e)
    rel_gh = release_stale_claims(stale_minutes=40, runner_status_filter="claimed_gh", env=e)
    paused = is_automation_paused(env=e)
    render_policy = get_render_policy(env=e)
    qid_s = str(explicit_qid or "").strip()
    topic_s = str(explicit_topic or "").strip()

    base: Dict[str, Any] = {
        "paused": paused,
        "render_policy": render_policy,
        "stale_local": rel_local,
        "stale_gh": rel_gh,
        "github_only": False,
        "alert_summary": None,
    }
    if paused and not force_run:
        return {**base, "should_run": False, "reason": "automation_paused"}

    if qid_s.isdigit() and int(qid_s) > 0:
        row = get_job_row(int(qid_s), env=e)
        if row and str(row.get("runner_preference") or "").strip().lower() == "local":
            return {**base, "should_run": False, "reason": "explicit_job_locked_local"}
        return {**base, "should_run": True, "reason": f"explicit_queue_id={qid_s}"}

    if force_run or topic_s:
        return {**base, "should_run": True, "reason": "explicit_force_or_topic"}

    elig_gh = has_eligible_pending_job("gh", github_only=True, env=e)
    if elig_gh.get("has_pending"):
        return {**base, "should_run": True, "github_only": True, "reason": f"explicit_github_pending({elig_gh.get('count', 0)})"}

    wstat = get_local_worker_status(max_age_seconds=240, env=e)
    base["local_worker"] = {k: wstat.get(k) for k in ("online", "reason", "age_sec", "antigravity_ready")}
    if wstat.get("online"):
        return {**base, "should_run": False, "reason": "local_worker_online"}

    if render_policy == "local_only_default":
        waiting = get_pending_local_or_auto_jobs(env=e)
        base["waiting_local_auto_count"] = len(waiting)
        if waiting:
            base["alert_summary"] = send_offline_worker_alerts(waiting, env=e)
        return {**base, "should_run": False, "reason": "local_only_default_never_auto_cloud"}

    elig = has_eligible_pending_job("gh", github_only=False, env=e)
    base["eligible_pending"] = elig
    if not elig.get("has_pending"):
        return {**base, "should_run": False, "reason": "no_eligible_pending"}

    ist_now = datetime.now(timezone(timedelta(hours=5, minutes=30)))
    ist_min = ist_now.hour * 60 + ist_now.minute
    if 240 <= ist_min < 435:
        return {**base, "should_run": False, "reason": f"pre_wake_hold({ist_now.strftime('%H:%M')}_IST)"}

    return {**base, "should_run": True, "reason": "hybrid_auto_takeover"}


def update_worker_heartbeat(
    antigravity_ready: bool,
    *,
    host: str = "",
    pid: int = 0,
    env: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    """Upsert lightweight laptop worker heartbeat inside system_settings (no extra table)."""
    payload = {
        "last_seen_at_utc": _utc_iso(),
        "host": str(host or socket.gethostname())[:80],
        "antigravity_ready": bool(antigravity_ready),
        "pid": int(pid or os.getpid()),
    }
    res = set_setting(WORKER_HEARTBEAT_KEY, payload, env=env)
    return {"ok": bool(res.get("ok")), "heartbeat": payload, "error": res.get("error", "")}


def get_local_worker_status(
    max_age_seconds: int = DEFAULT_WORKER_ONLINE_MAX_AGE_SEC,
    *,
    require_antigravity_ready: bool = True,
    env: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    """Return structured laptop worker liveness check from system_settings.local_worker_heartbeat."""
    hb = get_setting(WORKER_HEARTBEAT_KEY, None, env=env)
    if not isinstance(hb, dict) or not hb.get("last_seen_at_utc"):
        return {"online": False, "reason": "no_heartbeat", "age_sec": None, "antigravity_ready": False, "heartbeat": None}
    raw_ts = str(hb.get("last_seen_at_utc") or "").strip()
    try:
        dt = datetime.fromisoformat(raw_ts.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        age_sec = (_utc_now() - dt.astimezone(timezone.utc)).total_seconds()
    except Exception:
        return {"online": False, "reason": "invalid_timestamp", "age_sec": None, "antigravity_ready": False, "heartbeat": hb}

    ag_ready = bool(hb.get("antigravity_ready"))
    fresh = (-30.0 <= age_sec <= float(max_age_seconds))
    online = fresh and (ag_ready or not require_antigravity_ready)
    reason = "online" if online else ("stale_heartbeat" if not fresh else "antigravity_not_ready")
    return {
        "online": online,
        "reason": reason,
        "age_sec": round(age_sec, 1),
        "antigravity_ready": ag_ready,
        "host": str(hb.get("host") or ""),
        "pid": hb.get("pid"),
        "last_seen_at_utc": raw_ts,
        "heartbeat": hb,
    }


def is_local_worker_online(
    max_age_seconds: int = DEFAULT_WORKER_ONLINE_MAX_AGE_SEC,
    *,
    require_antigravity_ready: bool = True,
    env: Optional[Dict[str, str]] = None,
) -> bool:
    return bool(
        get_local_worker_status(
            max_age_seconds=max_age_seconds,
            require_antigravity_ready=require_antigravity_ready,
            env=env,
        ).get("online")
    )


def has_eligible_pending_job(runner_type: str = "gh", *, github_only: bool = False, env: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
    """Lightweight check whether any pending job exists for runner_type ('gh' or 'local')."""
    rt = str(runner_type or "gh").strip().lower()
    if rt in ("local", "antigravity_local"):
        allowed_prefs = "in.(auto,local)"
    else:
        allowed_prefs = "eq.github" if github_only else "in.(auto,github)"
    query = (
        f"status=eq.pending&runner_preference={allowed_prefs}&retry_count=lte.{MAX_RETRY_COUNT}"
        "&select=id,topic,runner_preference,job_type,edit_instructions,created_at&order=runner_preference.desc,created_at.asc&limit=15"
    )
    ok, _, rows, err = _rest_request("GET", TABLE, query, env=env)
    if not ok:
        return {"ok": False, "has_pending": False, "count": 0, "jobs": [], "error": err}
    items = rows if isinstance(rows, list) else []
    # [PATCH] skip_gh_local_edits
    if rt not in ("local", "antigravity_local"):
        _filtered = []
        for _it in items:
            _jt = str(_it.get("job_type") or "create").lower()
            _rp = str(_it.get("runner_preference") or "auto").lower()
            _ei = str(_it.get("edit_instructions") or "")
            if _jt == "edit_episode" and (
                _rp != "github" or re.search(r"\b(three\.?js|webgl|3d|blender|r3f|geometry)\b", _ei, re.I)
            ):
                continue
            _filtered.append(_it)
        items = _filtered
    return {"ok": True, "has_pending": len(items) > 0, "count": len(items), "jobs": items}


def enqueue_job(
    topic: str,
    niche: str = "breaking_news",
    source: str = "local_cli",
    *,
    job_type: str = "create",
    target_job_id: str = "",
    edit_instructions: str = "",
    channel_id: Optional[int] = None,
    runner_preference: str = "auto",
    force_gh: bool = False,
    allow_duplicate: bool = False,
    env: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    clean_topic = re.sub(r"\s+", " ", str(topic or "")).strip()[:220]
    if len(clean_topic) < 4:
        return {"ok": False, "error": "topic_too_short"}

    jtype = str(job_type or "create").strip().lower()
    if jtype not in VALID_JOB_TYPES:
        jtype = "create"

    pref = str(runner_preference or "auto").strip().lower()
    if force_gh:
        pref = "github"
    if pref not in VALID_PREFS:
        pref = "auto"

    clean_niche = re.sub(r"[^a-z0-9_]+", "_", str(niche or "breaking_news").lower()).strip("_") or "breaking_news"
    clean_source = str(source or "local_cli").strip().lower()
    if clean_source not in VALID_SOURCES:
        clean_source = "local_cli"
    slug = slugify_topic(clean_topic)

    # Dedupe only fresh `create` jobs (`edit_episode` is intentionally allowed on an existing episode).
    if jtype == "create" and not allow_duplicate:
        st_csv = ",".join(DEDUPE_STATUSES)
        ok_d, _, rows, err_d = _rest_request(
            "GET",
            TABLE,
            f"topic_slug=eq.{quote(slug)}&job_type=eq.create&status=in.({st_csv})&order=created_at.desc&limit=1",
            env=env,
        )
        if not ok_d:
            return {"ok": False, "error": f"dedupe_check_failed:{err_d}"}
        if isinstance(rows, list) and rows:
            return {"ok": True, "deduped": True, "job": rows[0]}

    payload: Dict[str, Any] = {
        "job_type": jtype,
        "target_job_id": str(target_job_id or "")[:120] or None,
        "edit_instructions": str(edit_instructions or "")[:2000] or None,
        "topic": clean_topic,
        "topic_slug": slug,
        "niche": clean_niche,
        "channel_id": int(channel_id) if channel_id else None,
        "status": "pending",
        "source": clean_source,
        "runner_preference": pref,
        "retry_count": 0,
    }
    ok, _, data, err = _rest_request("POST", TABLE, "", body=payload, prefer="return=representation", env=env)
    if not ok:
        return {"ok": False, "error": err}
    row = data[0] if isinstance(data, list) and data else data
    if isinstance(row, dict) and row.get("id"):
        emit_event(int(row["id"]), "queued", 0, f"Queued ({jtype}, pref={pref}): {clean_topic[:90]}", env=env)
    return {"ok": True, "deduped": False, "job": row}


def claim_next_job(
    runner_type: str,
    worker_id: str,
    *,
    target_queue_id: Optional[int] = None,
    respect_pause: bool = True,
    github_only: bool = False,
    env: Optional[Dict[str, str]] = None,
) -> Optional[Dict[str, Any]]:
    """Atomically claim one pending job matching runner_preference & dead-letter cap."""
    if respect_pause and is_automation_paused(env=env):
        print("[JOB_QUEUE] automation_paused=true — refusing claim.", flush=True)
        return None

    rt = str(runner_type or "").strip().lower()
    if rt in ("local", "antigravity_local", "claimed_local"):
        target_status = "claimed_local"
        runner_used = "antigravity_local"
        allowed_prefs = "in.(auto,local)"
        order = "runner_preference.desc,created_at.asc"  # 'local' before 'auto'
    elif rt in ("gh", "github", "github_mini_agent", "claimed_gh"):
        target_status = "claimed_gh"
        runner_used = "github_mini_agent"
        allowed_prefs = "eq.github" if github_only else "in.(auto,github)"
        order = "runner_preference.desc,created_at.asc"  # 'github' before 'auto'
    else:
        raise ValueError(f"Unsupported runner_type: {runner_type}")

    if target_queue_id is not None:
        query = (
            f"id=eq.{int(target_queue_id)}&status=eq.pending"
            f"&runner_preference={allowed_prefs}&retry_count=lte.{MAX_RETRY_COUNT}&limit=1"
        )
    else:
        query = f"status=eq.pending&runner_preference={allowed_prefs}&retry_count=lte.{MAX_RETRY_COUNT}&order={order}&limit=12"

    ok, _, candidates, err = _rest_request("GET", TABLE, query, env=env)
    if not ok:
        print(f"[JOB_QUEUE] claim scan failed: {err}", flush=True)
        return None
    if not isinstance(candidates, list) or not candidates:
        return None

    now_iso = _utc_iso()
    for cand in candidates:
        qid = cand.get("id")
        if qid is None:
            continue
        ok_p, _, updated, err_p = _rest_request(
            "PATCH",
            TABLE,
            f"id=eq.{int(qid)}&status=eq.pending",
            body={
                "status": target_status,
                "claimed_by": str(worker_id or rt)[:120],
                "claimed_at": now_iso,
                "heartbeat_at": now_iso,
                "runner_used": runner_used,
            },
            prefer="return=representation",
            env=env,
        )
        if not ok_p:
            print(f"[JOB_QUEUE] claim patch error id={qid}: {err_p}", flush=True)
            continue
        if isinstance(updated, list) and updated:
            return updated[0]
    return None


def update_heartbeat(queue_id: int, *, env: Optional[Dict[str, str]] = None) -> bool:
    ok, _, data, err = _rest_request(
        "PATCH",
        TABLE,
        f"id=eq.{int(queue_id)}&status=in.(claimed_local,claimed_gh)",
        body={"heartbeat_at": _utc_iso()},
        prefer="return=representation",
        env=env,
    )
    if not ok:
        print(f"[JOB_QUEUE] heartbeat failed id={queue_id}: {err}", flush=True)
        return False
    return isinstance(data, list) and len(data) > 0


def release_stale_claims(
    stale_minutes: int = 40,
    *,
    runner_status_filter: Optional[str] = None,
    env: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    """Reset stale claimed rows back to pending, or dead-letter to failed if retry_count > MAX_RETRY_COUNT."""
    mins = max(5, int(stale_minutes))
    cutoff = _utc_iso(_utc_now() - timedelta(minutes=mins))
    st_filter = (
        f"status=eq.{runner_status_filter}"
        if runner_status_filter in ("claimed_local", "claimed_gh")
        else "status=in.(claimed_local,claimed_gh)"
    )
    or_filter = f"or=(heartbeat_at.lt.{quote(cutoff)},and(heartbeat_at.is.null,claimed_at.lt.{quote(cutoff)}))"
    ok, _, stale_rows, err = _rest_request(
        "GET",
        TABLE,
        f"{st_filter}&{or_filter}&select=id,retry_count,claimed_by",
        env=env,
    )
    if not ok:
        return {"ok": False, "released": 0, "dead_lettered": 0, "error": err}
    rows = stale_rows if isinstance(stale_rows, list) else []
    released_ids: List[int] = []
    dead_ids: List[int] = []
    for r in rows:
        qid = int(r["id"])
        next_retry = int(r.get("retry_count") or 0) + 1
        if next_retry > MAX_RETRY_COUNT:
            ok_d, _, _, _ = _rest_request(
                "PATCH",
                TABLE,
                f"id=eq.{qid}&status=in.(claimed_local,claimed_gh)",
                body={
                    "status": "failed",
                    "retry_count": next_retry,
                    "error_log": f"dead_letter_stale_after_{next_retry}_attempts@{_utc_iso()}",
                },
                env=env,
            )
            if ok_d:
                dead_ids.append(qid)
                emit_event(qid, "error", 0, f"Dead-lettered after stale claim #{next_retry}", env=env)
        else:
            ok_r, _, _, _ = _rest_request(
                "PATCH",
                TABLE,
                f"id=eq.{qid}&status=in.(claimed_local,claimed_gh)",
                body={
                    "status": "pending",
                    "retry_count": next_retry,
                    "claimed_by": None,
                    "claimed_at": None,
                    "heartbeat_at": None,
                    "error_log": f"stale_claim_released_retry_{next_retry}@{_utc_iso()}",
                },
                env=env,
            )
            if ok_r:
                released_ids.append(qid)
                emit_event(qid, "queued", 0, f"Stale claim released (retry {next_retry}/{MAX_RETRY_COUNT})", env=env)
    return {"ok": True, "released": len(released_ids), "dead_lettered": len(dead_ids), "released_ids": released_ids, "dead_ids": dead_ids}


def get_today_activity(tz: str = "Asia/Kolkata", *, env: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
    zone = _get_tz(tz)
    now_local = _utc_now().astimezone(zone)
    day_start_utc = _utc_iso(now_local.replace(hour=0, minute=0, second=0, microsecond=0).astimezone(timezone.utc))
    done_csv = ",".join(DONE_TODAY_STATUSES)

    ok_a, _, active_rows, err_a = _rest_request(
        "GET",
        TABLE,
        "status=in.(claimed_local,claimed_gh)&select=id,topic,status,claimed_by,heartbeat_at,claimed_at&order=claimed_at.asc",
        env=env,
    )
    ok_c, _, comp_rows, err_c = _rest_request(
        "GET",
        TABLE,
        f"status=in.({done_csv})&completed_at=gte.{quote(day_start_utc)}&select=id,topic,status,runner_used,job_id,completed_at&order=completed_at.desc",
        env=env,
    )
    if not ok_a or not ok_c:
        return {
            "ok": False,
            "error": "; ".join(x for x in (err_a, err_c) if x),
            "day_start_utc": day_start_utc,
            "active": [],
            "completed_today": [],
            "has_completed_or_active": False,
        }
    active = active_rows if isinstance(active_rows, list) else []
    completed = comp_rows if isinstance(comp_rows, list) else []
    return {
        "ok": True,
        "tz": tz,
        "day_start_utc": day_start_utc,
        "active": active,
        "completed_today": completed,
        "has_completed_or_active": bool(active or completed),
    }


def has_completed_or_active_today(tz: str = "Asia/Kolkata", *, env: Optional[Dict[str, str]] = None) -> bool:
    info = get_today_activity(tz=tz, env=env)
    if not info.get("ok"):
        print(f"[JOB_QUEUE] WARN today check failed: {info.get('error')}", flush=True)
        return False
    return bool(info.get("has_completed_or_active"))


def finalize_job(
    queue_id: int,
    *,
    status: str = "awaiting_approval",
    runner_used: str = "antigravity_local",
    job_id: str = "",
    mp4_size_mb: float = 0.0,
    duration_sec: float = 0.0,
    cover_frame_url: str = "",
    seo_json: Optional[Dict[str, Any]] = None,
    compliance_status: str = "",
    compliance_json: Optional[Dict[str, Any]] = None,
    env: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    st = status if status in VALID_STATUSES else "awaiting_approval"
    now_iso = _utc_iso()
    body: Dict[str, Any] = {
        "status": st,
        "runner_used": str(runner_used)[:80],
        "job_id": str(job_id or "")[:120] or None,
        "mp4_size_mb": round(float(mp4_size_mb or 0.0), 2),
        "duration_sec": round(float(duration_sec or 0.0), 2),
        "cover_frame_url": str(cover_frame_url or "")[:500] or None,
        "seo_json": seo_json,
        "compliance_status": str(compliance_status or "")[:20] or None,
        "compliance_json": compliance_json,
        "completed_at": now_iso,
        "heartbeat_at": now_iso,
        "error_log": None,
    }
    ok, _, data, err = _rest_request("PATCH", TABLE, f"id=eq.{int(queue_id)}", body=body, prefer="return=representation", env=env)
    if not ok:
        return {"ok": False, "error": err}
    emit_event(int(queue_id), "done", 100, f"Finalized status={st} ({mp4_size_mb:.1f} MB, {duration_sec:.1f}s)", job_id=job_id, env=env)
    return {"ok": True, "job": data[0] if isinstance(data, list) and data else data}


def mark_completed(
    queue_id: int,
    runner_used: str,
    job_id: str,
    mp4_size_mb: float = 0.0,
    duration_sec: float = 0.0,
    *,
    env: Optional[Dict[str, str]] = None,
    **kwargs: Any,
) -> Dict[str, Any]:
    return finalize_job(
        queue_id,
        status=kwargs.pop("status", "completed"),
        runner_used=runner_used,
        job_id=job_id,
        mp4_size_mb=mp4_size_mb,
        duration_sec=duration_sec,
        cover_frame_url=kwargs.pop("cover_frame_url", ""),
        seo_json=kwargs.pop("seo_json", None),
        compliance_status=kwargs.pop("compliance_status", ""),
        compliance_json=kwargs.pop("compliance_json", None),
        env=env,
    )


def mark_failed(
    queue_id: int,
    error_log: str,
    *,
    release_to_pending: bool = False,
    compliance_status: str = "",
    compliance_json: Optional[Dict[str, Any]] = None,
    env: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    ok_g, _, rows, _ = _rest_request("GET", TABLE, f"id=eq.{int(queue_id)}&select=retry_count&limit=1", env=env)
    cur_retry = int(rows[0].get("retry_count") or 0) if (ok_g and isinstance(rows, list) and rows) else 0
    next_retry = cur_retry + 1 if release_to_pending else cur_retry
    can_retry = release_to_pending and (next_retry <= MAX_RETRY_COUNT)

    body: Dict[str, Any] = {
        "status": "pending" if can_retry else "failed",
        "retry_count": next_retry,
        "error_log": str(error_log or "unknown_error")[:1800],
        "heartbeat_at": None if can_retry else _utc_iso(),
    }
    if can_retry:
        body["claimed_by"] = None
        body["claimed_at"] = None
    if compliance_status:
        body["compliance_status"] = compliance_status
    if compliance_json is not None:
        body["compliance_json"] = compliance_json

    ok, _, data, err = _rest_request("PATCH", TABLE, f"id=eq.{int(queue_id)}", body=body, prefer="return=representation", env=env)
    if not ok:
        return {"ok": False, "error": err}
    stage = "queued" if can_retry else "error"
    emit_event(int(queue_id), stage, 0, f"{'Re-queued' if can_retry else 'Failed'}: {str(error_log)[:220]}", env=env)
    return {"ok": True, "job": data[0] if isinstance(data, list) and data else data, "requeued": can_retry}


def get_queue_status(limit: int = 12, *, env: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
    lim = max(1, min(50, int(limit)))
    ok, _, rows, err = _rest_request(
        "GET",
        TABLE,
        f"select=id,job_type,topic,niche,status,source,runner_preference,retry_count,runner_used,compliance_status,created_at,completed_at,error_log&order=created_at.desc&limit={lim}",
        env=env,
    )
    if not ok:
        return {"ok": False, "error": err, "counts": {}, "recent": []}
    counts: Dict[str, int] = {k: 0 for k in sorted(VALID_STATUSES)}
    ok_cnt, _, all_status, _ = _rest_request("GET", TABLE, "select=status&order=created_at.desc&limit=300", env=env)
    if ok_cnt and isinstance(all_status, list):
        for r in all_status:
            st = str(r.get("status") or "")
            counts[st] = counts.get(st, 0) + 1
    return {
        "ok": True,
        "automation_paused": is_automation_paused(env=env),
        "approval_mode": get_approval_mode(env=env),
        "render_policy": get_render_policy(env=env),
        "counts": counts,
        "recent": rows if isinstance(rows, list) else [],
    }


def _main() -> int:
    ap = argparse.ArgumentParser(description="Shared Supabase Phase 3A episode_queue CLI")
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("status")
    sub.add_parser("worker-status")
    sub.add_parser("check-today")
    sub.add_parser("pause")
    sub.add_parser("resume")

    p_ev = sub.add_parser("events")
    p_ev.add_argument("--queue-id", type=int, default=0)
    p_ev.add_argument("--limit", type=int, default=20)

    p_enq = sub.add_parser("enqueue")
    p_enq.add_argument("topic")
    p_enq.add_argument("--niche", default="breaking_news")
    p_enq.add_argument("--source", default="local_cli")
    p_enq.add_argument("--job-type", default="create", choices=["create", "edit_episode"])
    p_enq.add_argument("--target-job-id", default="")
    p_enq.add_argument("--edit-instructions", default="")
    p_enq.add_argument("--pref", default="auto", choices=["auto", "local", "github"])

    p_rel = sub.add_parser("release-stale")
    p_rel.add_argument("--minutes", type=int, default=40)

    p_done = sub.add_parser("complete")
    p_done.add_argument("queue_id", type=int)
    p_done.add_argument("--status", default="awaiting_approval")
    p_done.add_argument("--runner", default="antigravity_local")
    p_done.add_argument("--job-id", required=True)
    p_done.add_argument("--mb", type=float, default=0.0)
    p_done.add_argument("--sec", type=float, default=0.0)
    p_done.add_argument("--cover-url", default="")
    p_done.add_argument("--compliance-status", default="")
    p_done.add_argument("--seo-file", default="")
    p_done.add_argument("--compliance-file", default="")

    p_fail = sub.add_parser("fail")
    p_fail.add_argument("queue_id", type=int)
    p_fail.add_argument("--error", required=True)
    p_fail.add_argument("--release", action="store_true")

    args = ap.parse_args()
    if args.cmd == "status":
        out = get_queue_status()
    elif args.cmd == "worker-status":
        ws = get_local_worker_status()
        out = {"ok": True, **ws}
    elif args.cmd == "check-today":
        out = get_today_activity()
    elif args.cmd == "pause":
        out = set_setting("automation_paused", True)
    elif args.cmd == "resume":
        out = set_setting("automation_paused", False)
    elif args.cmd == "events":
        out = get_recent_events(queue_id=(args.queue_id or None), limit=args.limit)
    elif args.cmd == "enqueue":
        out = enqueue_job(
            args.topic,
            niche=args.niche,
            source=args.source,
            job_type=args.job_type,
            target_job_id=args.target_job_id,
            edit_instructions=args.edit_instructions,
            runner_preference=args.pref,
        )
    elif args.cmd == "release-stale":
        out = release_stale_claims(stale_minutes=args.minutes)
    elif args.cmd == "complete":
        seo_obj = json.loads(Path(args.seo_file).read_text(encoding="utf-8")) if (args.seo_file and Path(args.seo_file).is_file()) else None
        comp_obj = json.loads(Path(args.compliance_file).read_text(encoding="utf-8")) if (args.compliance_file and Path(args.compliance_file).is_file()) else None
        out = finalize_job(
            args.queue_id,
            status=args.status,
            runner_used=args.runner,
            job_id=args.job_id,
            mp4_size_mb=args.mb,
            duration_sec=args.sec,
            cover_frame_url=args.cover_url,
            seo_json=seo_obj,
            compliance_status=args.compliance_status,
            compliance_json=comp_obj,
        )
    elif args.cmd == "fail":
        out = mark_failed(args.queue_id, args.error, release_to_pending=args.release)
    else:
        return 2
    print(json.dumps(out, indent=2, ensure_ascii=False))
    return 0 if out.get("ok", False) else 1


if __name__ == "__main__":
    raise SystemExit(_main())
