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
OFFLINE_ALERT_COOLDOWN_SEC = 25 * 60  # 25 min so */30 GH cron jitter never skips a tick
OFFLINE_ALERT_PRUNE_HOURS = 72
AUTO_SLOTS_IST: Tuple[Tuple[int, int], ...] = (
    (8, 30),
    (11, 0),
    (13, 30),
    (16, 0),
    (19, 0),
    (21, 30),
)
AUTO_SLOT_SPACING_MIN = 120
DEADLINE_FALLBACK_WINDOW_MIN = 60.0
DEADLINE_OVERDUE_MAX_MIN = -180.0
PRE_WAKE_HOLD_START_MIN = 4 * 60       # 04:00 IST
PRE_WAKE_HOLD_END_MIN = 7 * 60 + 15    # 07:15 IST
OVERNIGHT_SLOT_MIN_IST = 7 * 60 + 30   # 07:30 IST (lets 07:00 AM wake beat 08:30 AM deadline)
QUIET_HOURS_END_HOUR_IST = 7           # 00:00-06:59 IST -> disable_notification=True
DEFAULT_AWAKE_WINDOWS_IST = "07:15-10:45,13:15-13:50,17:15-17:50,21:15-21:50"


def _parse_awake_windows_ist(env: Optional[Dict[str, str]] = None) -> List[Tuple[int, int]]:
    raw = str(
        (env or {}).get("WORKER_AWAKE_WINDOWS_IST")
        or os.environ.get("WORKER_AWAKE_WINDOWS_IST")
        or DEFAULT_AWAKE_WINDOWS_IST
    ).strip()
    out: List[Tuple[int, int]] = []
    for part in raw.split(","):
        m = re.match(r"^\s*(\d{1,2}):(\d{2})\s*-\s*(\d{1,2}):(\d{2})\s*$", part)
        if not m:
            continue
        s_min = int(m.group(1)) * 60 + int(m.group(2))
        e_min = int(m.group(3)) * 60 + int(m.group(4))
        if 0 <= s_min < e_min <= 24 * 60:
            out.append((s_min, e_min))
    if not out:
        return [(7 * 60 + 15, 10 * 60 + 45), (13 * 60 + 15, 13 * 60 + 50), (17 * 60 + 15, 17 * 60 + 50), (21 * 60 + 15, 21 * 60 + 50)]
    return sorted(out)


def _fmt_hhmm_12h(total_min: int) -> str:
    hh = (total_min // 60) % 24
    mm = total_min % 60
    suf = "AM" if hh < 12 else "PM"
    h12 = hh % 12 or 12
    return f"{h12:02d}:{mm:02d} {suf} IST"


def is_within_awake_window_ist(
    now_utc: Optional[datetime] = None,
    *,
    env: Optional[Dict[str, str]] = None,
) -> Tuple[bool, str]:
    """Return (is_awake_window, next_awake_ist_label) using IST planned laptop awake windows."""
    now = _parse_utc_dt(now_utc) or _utc_now()
    ist_now = now.astimezone(_get_tz("Asia/Kolkata"))
    cur_min = ist_now.hour * 60 + ist_now.minute
    windows = _parse_awake_windows_ist(env)
    for s_min, e_min in windows:
        if s_min <= cur_min < e_min:
            return True, f"ends {_fmt_hhmm_12h(e_min)}"
    for s_min, _ in windows:
        if s_min > cur_min:
            return False, _fmt_hhmm_12h(s_min)
    return False, f"tomorrow {_fmt_hhmm_12h(windows[0][0])}"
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
DUP_GUARD_STATUSES = ("pending", "claimed_local", "claimed_gh", "awaiting_approval", "scheduled", "published")
_TOPIC_STOPWORDS = {
    "a", "an", "the", "is", "are", "was", "were", "be", "been", "being",
    "in", "on", "at", "to", "for", "of", "and", "or", "but", "with", "from",
    "by", "as", "about", "into", "over", "after", "before", "how", "why",
    "what", "when", "where", "who", "this", "that", "these", "those", "it",
    "its", "new", "latest", "update", "updates", "news", "breaking", "report",
    "reports", "says", "said", "ka", "ki", "ke", "ko", "me", "mein", "se",
    "par", "pe", "hai", "hain", "tha", "thi", "kya", "kyu", "kyun", "aur",
    "ya", "bhi", "ne", "ho", "hua", "hui", "will", "can", "may", "now",
}


def slugify_topic(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", str(text or "").lower()).strip("-")
    return s[:64] or "untitled"


def normalize_topic_for_dedupe(text: str) -> Tuple[str, str, set[str]]:
    """Normalize headline for 7-day duplicate checks: strip publisher suffix, punctuation & stopwords."""
    raw = re.sub(r"\s+", " ", str(text or "")).strip()
    # Strip trailing publisher suffix after ' - ', ' | ', ' — ', ' – ' when short (<= 35 chars, <= 5 words)
    m = re.match(r"^(.+?)\s+(?:[-|—–])\s+([^-|—–]{2,35})$", raw)
    if m and len(m.group(1).split()) >= 3 and len(m.group(2).split()) <= 5:
        raw = m.group(1).strip()
    cleaned = re.sub(r"[^a-z0-9\u0900-\u097f\s]+", " ", raw.lower())
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    slug = re.sub(r"[^a-z0-9\u0900-\u097f]+", "-", cleaned).strip("-")[:64]
    tokens = {
        tok for tok in cleaned.split()
        if len(tok) >= 2 and tok not in _TOPIC_STOPWORDS
    }
    return cleaned, slug, tokens


def topic_token_jaccard(tokens_a: set[str], tokens_b: set[str]) -> float:
    if not tokens_a or not tokens_b:
        return 0.0
    union = tokens_a | tokens_b
    return (len(tokens_a & tokens_b) / len(union)) if union else 0.0


def is_duplicate_topic(
    topic_a: str,
    topic_b: str,
    *,
    threshold: float = 0.78,
    min_words: int = 3,
) -> bool:
    """True when normalized slugs match or meaningful token Jaccard >= threshold (min_words each)."""
    _, slug_a, tok_a = normalize_topic_for_dedupe(topic_a)
    _, slug_b, tok_b = normalize_topic_for_dedupe(topic_b)
    if slug_a and slug_b and slug_a == slug_b:
        return True
    if len(tok_a) >= min_words and len(tok_b) >= min_words:
        return topic_token_jaccard(tok_a, tok_b) >= threshold
    return False


def find_recent_duplicate_job(
    topic: str,
    *,
    days: int = 7,
    threshold: float = 0.78,
    min_words: int = 3,
    env: Optional[Dict[str, str]] = None,
) -> Optional[Dict[str, Any]]:
    """Return matching episode_queue row created within `days` ignoring failed/rejected rows."""
    cutoff_iso = _utc_iso(_utc_now() - timedelta(days=max(1, int(days))))
    st_csv = ",".join(DUP_GUARD_STATUSES)
    ok_d, _, rows, err_d = _rest_request(
        "GET",
        TABLE,
        f"job_type=eq.create&status=in.({st_csv})&created_at=gte.{quote(cutoff_iso)}"
        "&select=id,topic,topic_slug,status,runner_preference,niche,created_at&order=created_at.desc&limit=100",
        env=env,
    )
    if not ok_d or not isinstance(rows, list):
        return None
    _, target_slug, _ = normalize_topic_for_dedupe(topic)
    for row in rows:
        cand_topic = str(row.get("topic") or "")
        cand_slug = str(row.get("topic_slug") or "")
        if target_slug and cand_slug and target_slug == cand_slug:
            return row
        if is_duplicate_topic(topic, cand_topic, threshold=threshold, min_words=min_words):
            return row
    return None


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
        f"id=eq.{int(queue_id)}&select=id,topic,niche,status,runner_preference,job_type,target_job_id,retry_count,scheduled_for,created_at&limit=1",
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
        f"&select=id,topic,runner_preference,job_type,scheduled_for,created_at&order=created_at.asc&limit={lim}",
        env=env,
    )
    return rows if (ok and isinstance(rows, list)) else []


def _parse_utc_dt(raw: Any) -> Optional[datetime]:
    if isinstance(raw, datetime):
        return raw.astimezone(timezone.utc) if raw.tzinfo else raw.replace(tzinfo=timezone.utc)
    s = str(raw or "").strip()
    if not s:
        return None
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except Exception:
        return None


def normalize_offline_alert_state(
    raw_state: Any,
    *,
    now_utc: Optional[datetime] = None,
    active_pending_ids: Optional[set[str]] = None,
) -> Tuple[Dict[str, Any], bool]:
    """Normalize legacy flat {id: ts} or structured offline_alert_sent dict and prune >72h / non-pending entries."""
    now = _parse_utc_dt(now_utc) or _utc_now()
    dirty = False
    last_global: Optional[str] = None
    raw_jobs: Dict[str, Any] = {}

    if isinstance(raw_state, dict):
        if "jobs" in raw_state and isinstance(raw_state.get("jobs"), dict):
            lg = raw_state.get("last_global_alert_utc")
            if lg and _parse_utc_dt(lg) is not None:
                last_global = _utc_iso(_parse_utc_dt(lg))
            raw_jobs = dict(raw_state["jobs"])
        else:
            # Migrate legacy flat { "9": "2026-12-26T..." } format
            dirty = True
            for k, v in raw_state.items():
                if not str(k).isdigit():
                    continue
                dt_v = _parse_utc_dt(v)
                if dt_v is not None:
                    raw_jobs[str(k)] = {
                        "target_slot_utc": None,
                        "last_alert_utc": _utc_iso(dt_v),
                        "alert_count": 1,
                        "user_response": None,
                        "user_response_at_utc": None,
                    }
                    if not last_global or dt_v > (_parse_utc_dt(last_global) or datetime.min.replace(tzinfo=timezone.utc)):
                        last_global = _utc_iso(dt_v)
    elif raw_state is not None:
        dirty = True

    pruned_jobs: Dict[str, Dict[str, Any]] = {}
    max_age_sec = OFFLINE_ALERT_PRUNE_HOURS * 3600
    for k, entry in raw_jobs.items():
        key = str(k).strip()
        if not key.isdigit():
            dirty = True
            continue
        if active_pending_ids is not None and key not in active_pending_ids:
            dirty = True
            continue
        if not isinstance(entry, dict):
            dirty = True
            continue
        ts_candidates = [
            _parse_utc_dt(entry.get("last_alert_utc")),
            _parse_utc_dt(entry.get("user_response_at_utc")),
            _parse_utc_dt(entry.get("target_slot_utc")),
        ]
        valid_ts = [d for d in ts_candidates if d is not None]
        if valid_ts and (now - max(valid_ts)).total_seconds() > max_age_sec:
            dirty = True
            continue
        pruned_jobs[key] = {
            "target_slot_utc": _utc_iso(_parse_utc_dt(entry.get("target_slot_utc"))) if _parse_utc_dt(entry.get("target_slot_utc")) else None,
            "last_alert_utc": _utc_iso(_parse_utc_dt(entry.get("last_alert_utc"))) if _parse_utc_dt(entry.get("last_alert_utc")) else None,
            "alert_count": max(0, int(entry.get("alert_count") or 0)),
            "user_response": str(entry.get("user_response")).strip().lower() if entry.get("user_response") else None,
            "user_response_at_utc": _utc_iso(_parse_utc_dt(entry.get("user_response_at_utc"))) if _parse_utc_dt(entry.get("user_response_at_utc")) else None,
        }

    if last_global and (now - (_parse_utc_dt(last_global) or now)).total_seconds() > max_age_sec:
        last_global = None
        dirty = True

    return {"last_global_alert_utc": last_global, "jobs": pruned_jobs}, dirty


def get_occupied_publish_slots_utc(
    *,
    exclude_queue_ids: Optional[set[int]] = None,
    env: Optional[Dict[str, str]] = None,
) -> List[datetime]:
    """Read scheduled/approved/published episode timestamps from Supabase for 120-min spacing."""
    ok, _, rows, _ = _rest_request(
        "GET",
        TABLE,
        "status=in.(scheduled,approved,published)&select=id,status,scheduled_for,completed_at,created_at&order=id.desc&limit=60",
        env=env,
    )
    if not ok or not isinstance(rows, list):
        return []
    out: List[datetime] = []
    for r in rows:
        if exclude_queue_ids and int(r.get("id") or 0) in exclude_queue_ids:
            continue
        st = str(r.get("status") or "").lower()
        ref = r.get("scheduled_for") if st == "scheduled" else (r.get("completed_at") or r.get("scheduled_for") or r.get("created_at"))
        dt = _parse_utc_dt(ref)
        if dt is not None:
            out.append(dt)
    return out


def compute_target_slot_utc(
    job: Dict[str, Any],
    occupied_slots_utc: List[datetime],
    now_utc: Optional[datetime] = None,
    *,
    alert_state: Optional[Dict[str, Any]] = None,
) -> datetime:
    """Resolve target publish slot UTC: scheduled_for > cached target_slot_utc (<=6h stale) > next spaced AUTO IST slot."""
    now = _parse_utc_dt(now_utc) or _utc_now()
    # 1. Explicit scheduled_for takes priority
    sched_dt = _parse_utc_dt(job.get("scheduled_for"))
    if sched_dt is not None:
        return sched_dt

    # 2. Cached target_slot_utc in offline_alert_sent (prevents slot shifting every 30 min)
    qid_s = str(int(job.get("id") or 0)) if str(job.get("id") or "").isdigit() else ""
    cached_raw = None
    if isinstance(alert_state, dict) and qid_s:
        entry = (alert_state.get("jobs") or {}).get(qid_s)
        if isinstance(entry, dict):
            cached_raw = entry.get("target_slot_utc")
    cached_dt = _parse_utc_dt(cached_raw)
    if cached_dt is not None and (now - cached_dt).total_seconds() <= 6 * 3600:
        return cached_dt

    # 3. Earliest future AUTO IST slot >= now + 30 min (and >= 07:30 IST if currently in 00:00-07:15 IST overnight window)
    ist = _get_tz("Asia/Kolkata")
    now_ist = now.astimezone(ist)
    now_ist_min = now_ist.hour * 60 + now_ist.minute
    earliest_utc = now + timedelta(minutes=30)
    if now_ist_min < PRE_WAKE_HOLD_END_MIN:
        wake_buffer_ist = now_ist.replace(
            hour=OVERNIGHT_SLOT_MIN_IST // 60,
            minute=OVERNIGHT_SLOT_MIN_IST % 60,
            second=0,
            microsecond=0,
        )
        wake_buffer_utc = wake_buffer_ist.astimezone(timezone.utc)
        if wake_buffer_utc > earliest_utc:
            earliest_utc = wake_buffer_utc

    occ_utc = [_parse_utc_dt(x) for x in (occupied_slots_utc or [])]
    occ_clean = [d for d in occ_utc if d is not None]
    spacing_sec = AUTO_SLOT_SPACING_MIN * 60

    for day_off in range(10):
        day_ist = (now_ist + timedelta(days=day_off)).replace(second=0, microsecond=0)
        for hh, mm in AUTO_SLOTS_IST:
            cand_ist = day_ist.replace(hour=hh, minute=mm)
            cand_utc = cand_ist.astimezone(timezone.utc)
            if cand_utc < earliest_utc:
                continue
            if any(abs((cand_utc - o).total_seconds()) < spacing_sec for o in occ_clean):
                continue
            return cand_utc
    return now + timedelta(hours=2)


def _format_ist_slot_and_remaining(target_utc: datetime, now_utc: datetime) -> Tuple[str, str, float]:
    ist = _get_tz("Asia/Kolkata")
    t_ist = target_utc.astimezone(ist)
    n_ist = now_utc.astimezone(ist)
    time_part = t_ist.strftime("%I:%M %p").lstrip("0") or "12:00 AM"
    slot_label = f"{time_part} IST" if t_ist.date() == n_ist.date() else f"{t_ist.strftime('%d %b')}, {time_part} IST"
    minutes_left = (target_utc - now_utc).total_seconds() / 60.0
    if minutes_left < 0:
        over = int(round(abs(minutes_left)))
        h, m = divmod(over, 60)
        rem_label = f"overdue {h}h {m}m" if h else f"overdue {m}m"
    else:
        left = int(round(minutes_left))
        h, m = divmod(left, 60)
        rem_label = f"~{h}h {m}m left" if h else f"~{m}m left"
    return slot_label, rem_label, minutes_left


def _is_quiet_hours_ist(now_utc: datetime) -> bool:
    ist_now = now_utc.astimezone(_get_tz("Asia/Kolkata"))
    return 0 <= ist_now.hour < QUIET_HOURS_END_HOUR_IST


def _populate_and_sort_pending_targets(
    pending_jobs: List[Dict[str, Any]],
    occupied_slots_utc: List[datetime],
    now_utc: datetime,
    alert_state: Dict[str, Any],
) -> Tuple[List[Dict[str, Any]], bool]:
    """Attach/cache target_slot_utc for each pending job (120-min spaced) and sort by earliest deadline."""
    dirty = False
    jobs_map = alert_state.setdefault("jobs", {})
    occ_cursor = [d for d in (_parse_utc_dt(x) for x in occupied_slots_utc) if d is not None]
    enriched: List[Dict[str, Any]] = []

    for job in pending_jobs:
        qid = int(job.get("id") or 0)
        if not qid:
            continue
        key = str(qid)
        entry = jobs_map.get(key)
        if not isinstance(entry, dict):
            entry = {
                "target_slot_utc": None,
                "last_alert_utc": None,
                "alert_count": 0,
                "user_response": None,
                "user_response_at_utc": None,
            }
            jobs_map[key] = entry
            dirty = True

        target_utc = compute_target_slot_utc(job, occ_cursor, now_utc, alert_state=alert_state)
        target_iso = _utc_iso(target_utc)
        if entry.get("target_slot_utc") != target_iso:
            entry["target_slot_utc"] = target_iso
            dirty = True
        occ_cursor.append(target_utc)

        slot_label, rem_label, minutes_left = _format_ist_slot_and_remaining(target_utc, now_utc)
        enriched.append({
            **job,
            "id": qid,
            "target_slot_utc": target_utc,
            "target_slot_iso": target_iso,
            "slot_label": slot_label,
            "rem_label": rem_label,
            "minutes_left": minutes_left,
            "user_response": entry.get("user_response"),
        })

    enriched.sort(key=lambda x: (x["target_slot_utc"], str(x.get("created_at") or ""), int(x["id"])))
    return enriched, dirty


def _send_deadline_fallback_notice(
    job: Dict[str, Any],
    *,
    now_utc: datetime,
    env: Optional[Dict[str, str]] = None,
) -> bool:
    e = env if env is not None else load_env()
    tok = str(e.get("TELEGRAM_BOT_TOKEN") or os.environ.get("TELEGRAM_BOT_TOKEN") or "").strip()
    cid = str(e.get("TELEGRAM_CHAT_ID") or os.environ.get("TELEGRAM_CHAT_ID") or "").strip()
    if not (tok and cid):
        return False
    qid = int(job["id"])
    topic_clean = re.sub(r"\s+", " ", str(job.get("topic") or "Untitled")).strip()[:120]
    mins_left = int(round(float(job.get("minutes_left") or 0.0)))
    slot_lbl = str(job.get("slot_label") or "")
    if mins_left >= 0:
        msg = (
            f"⏰ 1-Hour Deadline Auto-Fallback: #{qid} ({topic_clean}) ke target slot ({slot_lbl}) mein sirf {mins_left}m bache hain "
            "aur laptop offline hai (Telegram pe koi reply nahi aaya). Upgraded GitHub Cloud 2D + Auto Vision QA start kar raha hoon..."
        )
    else:
        msg = (
            f"⏰ 1-Hour Deadline Auto-Fallback: #{qid} ({topic_clean}) ka target slot ({slot_lbl}) {abs(mins_left)}m overdue ho chuka hai "
            "aur laptop offline hai (Telegram pe koi reply nahi aaya). Upgraded GitHub Cloud 2D + Auto Vision QA start kar raha hoon..."
        )
    payload = {
        "chat_id": cid,
        "text": msg,
        "disable_web_page_preview": True,
        "disable_notification": _is_quiet_hours_ist(now_utc),
    }
    try:
        r = httpx.post(f"https://api.telegram.org/bot{tok}/sendMessage", json=payload, timeout=15.0)
        return r.status_code == 200 and bool((r.json() or {}).get("ok"))
    except Exception:
        return False


def send_offline_worker_alerts(
    pending_jobs: List[Dict[str, Any]],
    *,
    now_utc: Optional[datetime] = None,
    alert_state: Optional[Dict[str, Any]] = None,
    occupied_slots_utc: Optional[List[datetime]] = None,
    env: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    """Send 1 consolidated Telegram alert every ~25m for unacknowledged pending jobs when laptop worker is offline."""
    e = env if env is not None else load_env()
    now = _parse_utc_dt(now_utc) or _utc_now()
    active_ids = {str(int(j["id"])) for j in pending_jobs if str(j.get("id") or "").isdigit()}

    if alert_state is None:
        raw_state = get_setting(OFFLINE_ALERT_KEY, {}, env=e)
        state, dirty = normalize_offline_alert_state(raw_state, now_utc=now, active_pending_ids=active_ids)
    else:
        state, dirty = normalize_offline_alert_state(alert_state, now_utc=now, active_pending_ids=active_ids)

    occ = occupied_slots_utc if occupied_slots_utc is not None else get_occupied_publish_slots_utc(
        exclude_queue_ids={int(x) for x in active_ids}, env=e,
    )
    enriched, slot_dirty = _populate_and_sort_pending_targets(pending_jobs, occ, now, state)
    dirty = dirty or slot_dirty

    skipped_wait_local = [int(j["id"]) for j in enriched if j.get("user_response") == "wait_local"]
    unacked = [j for j in enriched if j.get("user_response") != "wait_local"]
    disable_notif = _is_quiet_hours_ist(now)
    in_awake, next_awake_lbl = is_within_awake_window_ist(now, env=e)
    if not in_awake:
        if dirty:
            set_setting(OFFLINE_ALERT_KEY, state, env=e)
        return {
            "ok": True,
            "sent": 0,
            "sent_ids": [],
            "skipped_wait_local_ids": skipped_wait_local,
            "hibernating": True,
            "next_awake_ist": next_awake_lbl,
            "disable_notification": disable_notif,
            "reason": "scheduled_hibernate",
            "alert_state": state,
        }

    if not unacked:
        if dirty:
            set_setting(OFFLINE_ALERT_KEY, state, env=e)
        return {
            "ok": True,
            "sent": 0,
            "sent_ids": [],
            "skipped_wait_local_ids": skipped_wait_local,
            "disable_notification": disable_notif,
            "reason": "no_unacknowledged_jobs",
            "alert_state": state,
        }

    # Global 25-minute cooldown for the consolidated digest message
    last_global_dt = _parse_utc_dt(state.get("last_global_alert_utc"))
    if last_global_dt is not None and (now - last_global_dt).total_seconds() < OFFLINE_ALERT_COOLDOWN_SEC:
        if dirty:
            set_setting(OFFLINE_ALERT_KEY, state, env=e)
        return {
            "ok": True,
            "sent": 0,
            "sent_ids": [],
            "skipped_wait_local_ids": skipped_wait_local,
            "disable_notification": disable_notif,
            "reason": "cooldown_25m",
            "alert_state": state,
        }

    tok = str(e.get("TELEGRAM_BOT_TOKEN") or os.environ.get("TELEGRAM_BOT_TOKEN") or "").strip()
    cid = str(e.get("TELEGRAM_CHAT_ID") or os.environ.get("TELEGRAM_CHAT_ID") or "").strip()
    if not (tok and cid):
        if dirty:
            set_setting(OFFLINE_ALERT_KEY, state, env=e)
        return {
            "ok": False,
            "sent": 0,
            "skipped": len(unacked),
            "skipped_wait_local_ids": skipped_wait_local,
            "disable_notification": disable_notif,
            "reason": "telegram_not_configured",
            "alert_state": state,
        }

    top = unacked[:5]
    lines = ["⏸️ Laptop worker offline hai — pending jobs waiting for Antigravity 3D:"]
    for item in top:
        topic_clean = re.sub(r"\s+", " ", str(item.get("topic") or "Untitled")).strip()[:80]
        lines.append(f"• #{item['id']} ({item['slot_label']} · {item['rem_label']}): {topic_clean}")
    if len(unacked) > 5:
        lines.append(f"...aur {len(unacked) - 5} aur pending job(s) queue mein hain.")
    lines.append("")
    lines.append("Laptop ON hai toh Desktop par Start-Studio-Worker.bat chalao.")
    lines.append("Laptop on nahi hua aur reply nahi aaya toh slot se 1h pehle GitHub Cloud 2D + Auto QA khud chal jayega.")

    urgent = unacked[0]
    urgent_id = int(urgent["id"])
    payload = {
        "chat_id": cid,
        "text": "\n".join(lines),
        "disable_web_page_preview": True,
        "disable_notification": disable_notif,
        "reply_markup": {
            "inline_keyboard": [
                [
                    {"text": f"⚡ Force Cloud 2D (#{urgent_id})", "callback_data": f"eq_force_gh:{urgent_id}"},
                    {"text": f"⏳ Wait for Laptop (#{urgent_id})", "callback_data": f"eq_wait_local:{urgent_id}"},
                ]
            ]
        },
    }
    sent_ok = False
    try:
        r = httpx.post(f"https://api.telegram.org/bot{tok}/sendMessage", json=payload, timeout=15.0)
        sent_ok = r.status_code == 200 and bool((r.json() or {}).get("ok"))
    except Exception:
        sent_ok = False

    if sent_ok:
        now_iso = _utc_iso(now)
        state["last_global_alert_utc"] = now_iso
        jobs_map = state.setdefault("jobs", {})
        for item in top:
            k = str(item["id"])
            ent = jobs_map.setdefault(k, {"target_slot_utc": item["target_slot_iso"], "alert_count": 0, "user_response": None, "user_response_at_utc": None})
            ent["last_alert_utc"] = now_iso
            ent["alert_count"] = int(ent.get("alert_count") or 0) + 1
        dirty = True

    if dirty:
        set_setting(OFFLINE_ALERT_KEY, state, env=e)
    return {
        "ok": True,
        "sent": 1 if sent_ok else 0,
        "sent_ids": [int(x["id"]) for x in top] if sent_ok else [],
        "urgent_queue_id": urgent_id,
        "skipped_wait_local_ids": skipped_wait_local,
        "disable_notification": disable_notif,
        "alert_state": state,
    }


def evaluate_gh_guard(
    *,
    force_run: bool = False,
    explicit_qid: str = "",
    explicit_topic: str = "",
    now_utc: Optional[datetime] = None,
    env: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    """Centralized GitHub Actions takeover guard honoring render_policy, 30m alerts & 1h deadline fallback."""
    e = env if env is not None else load_env()
    now = _parse_utc_dt(now_utc) or _utc_now()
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
        "deadline_fallback": False,
        "target_queue_id": "",
        "alert_summary": None,
    }
    if paused and not force_run:
        return {**base, "should_run": False, "reason": "automation_paused"}

    if qid_s.isdigit() and int(qid_s) > 0:
        row = get_job_row(int(qid_s), env=e)
        if row and str(row.get("runner_preference") or "").strip().lower() == "local":
            return {**base, "should_run": False, "reason": "explicit_job_locked_local"}
        return {**base, "should_run": True, "target_queue_id": qid_s, "reason": f"explicit_queue_id={qid_s}"}

    if force_run or topic_s:
        return {**base, "should_run": True, "reason": "explicit_force_or_topic"}

    elig_gh = has_eligible_pending_job("gh", github_only=True, env=e)
    if elig_gh.get("has_pending"):
        return {**base, "should_run": True, "github_only": True, "reason": f"explicit_github_pending({elig_gh.get('count', 0)})"}

    wstat = get_local_worker_status(max_age_seconds=240, env=e)
    base["local_worker"] = {k: wstat.get(k) for k in ("online", "reason", "age_sec", "antigravity_ready")}
    if wstat.get("online"):
        return {**base, "should_run": False, "reason": "local_worker_online"}

    ist_now = now.astimezone(_get_tz("Asia/Kolkata"))
    ist_min = ist_now.hour * 60 + ist_now.minute
    in_pre_wake_hold = PRE_WAKE_HOLD_START_MIN <= ist_min < PRE_WAKE_HOLD_END_MIN

    if render_policy == "local_only_default":
        waiting = get_pending_local_or_auto_jobs(env=e)
        base["waiting_local_auto_count"] = len(waiting)
        if not waiting:
            return {**base, "should_run": False, "reason": "local_only_default_no_pending"}

        active_ids = {str(int(j["id"])) for j in waiting if str(j.get("id") or "").isdigit()}
        raw_state = get_setting(OFFLINE_ALERT_KEY, {}, env=e)
        state, state_dirty = normalize_offline_alert_state(raw_state, now_utc=now, active_pending_ids=active_ids)
        occupied = get_occupied_publish_slots_utc(
            exclude_queue_ids={int(x) for x in active_ids}, env=e,
        )
        enriched, slot_dirty = _populate_and_sort_pending_targets(waiting, occupied, now, state)
        if state_dirty or slot_dirty:
            set_setting(OFFLINE_ALERT_KEY, state, env=e)

        unacked = [j for j in enriched if j.get("user_response") != "wait_local"]
        in_awake, next_awake_lbl = is_within_awake_window_ist(now, env=e)
        if not in_awake:
            return {
                **base,
                "should_run": False,
                "hibernating": True,
                "next_awake_ist": next_awake_lbl,
                "reason": f"scheduled_hibernate(next={next_awake_lbl})",
            }
        if in_pre_wake_hold:
            return {**base, "should_run": False, "reason": f"pre_wake_hold({ist_now.strftime('%H:%M')}_IST)"}

        urgent_due = next(
            (j for j in unacked if DEADLINE_OVERDUE_MAX_MIN <= float(j["minutes_left"]) <= DEADLINE_FALLBACK_WINDOW_MIN),
            None,
        )
        if urgent_due is not None:
            notice_sent = _send_deadline_fallback_notice(urgent_due, now_utc=now, env=e)
            qid_due = int(urgent_due["id"])
            return {
                **base,
                "should_run": True,
                "deadline_fallback": True,
                "target_queue_id": str(qid_due),
                "target_slot_utc": urgent_due["target_slot_iso"],
                "minutes_left": round(float(urgent_due["minutes_left"]), 1),
                "fallback_notice_sent": notice_sent,
                "reason": f"deadline_fallback_1h(qid={qid_due},left={round(float(urgent_due['minutes_left']), 1)}m)",
            }

        if unacked:
            base["alert_summary"] = send_offline_worker_alerts(
                waiting, now_utc=now, alert_state=state, occupied_slots_utc=occupied, env=e,
            )
            return {**base, "should_run": False, "reason": "local_only_default_waiting_for_laptop"}
        return {**base, "should_run": False, "reason": "all_pending_marked_wait_local"}

    elig = has_eligible_pending_job("gh", github_only=False, env=e)
    base["eligible_pending"] = elig
    if not elig.get("has_pending"):
        return {**base, "should_run": False, "reason": "no_eligible_pending"}

    if in_pre_wake_hold:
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
    in_awake, next_awake_lbl = is_within_awake_window_ist(env=env)
    if not isinstance(hb, dict) or not hb.get("last_seen_at_utc"):
        return {
            "online": False,
            "hibernating": not in_awake,
            "awake_window_active": in_awake,
            "next_awake_ist": next_awake_lbl,
            "reason": "no_heartbeat",
            "age_sec": None,
            "antigravity_ready": False,
            "heartbeat": None,
        }
    raw_ts = str(hb.get("last_seen_at_utc") or "").strip()
    try:
        dt = datetime.fromisoformat(raw_ts.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        age_sec = (_utc_now() - dt.astimezone(timezone.utc)).total_seconds()
    except Exception:
        return {
            "online": False,
            "hibernating": not in_awake,
            "awake_window_active": in_awake,
            "next_awake_ist": next_awake_lbl,
            "reason": "invalid_timestamp",
            "age_sec": None,
            "antigravity_ready": False,
            "heartbeat": hb,
        }

    ag_ready = bool(hb.get("antigravity_ready"))
    fresh = (-30.0 <= age_sec <= float(max_age_seconds))
    online = fresh and (ag_ready or not require_antigravity_ready)
    reason = "online" if online else ("stale_heartbeat" if not fresh else "antigravity_not_ready")
    return {
        "online": online,
        "hibernating": (not online) and (not in_awake),
        "awake_window_active": in_awake,
        "next_awake_ist": next_awake_lbl,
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

    pref = str(runner_preference or "").strip().lower()
    if force_gh:
        pref = "github"
    elif jtype == "edit_episode" and pref in ("", "auto"):
        # Keep edits strictly on local Antigravity 3D/2.5D unless explicitly overridden to github.
        pref = "local"
    elif pref not in VALID_PREFS:
        pref = "auto"

    clean_niche = re.sub(r"[^a-z0-9_]+", "_", str(niche or "breaking_news").lower()).strip("_") or "breaking_news"
    if clean_niche == "ai_tech":
        clean_niche = "tech_ai"
    clean_source = str(source or "local_cli").strip().lower()
    if clean_source not in VALID_SOURCES:
        clean_source = "local_cli"
    slug = slugify_topic(clean_topic)

    clean_target_id = str(target_job_id or "").strip()[:120]
    clean_edit_inst = str(edit_instructions or "").strip()[:2000]
    if jtype == "edit_episode" and clean_target_id.isdigit() and f"[PARENT:#{clean_target_id}]" not in clean_edit_inst.upper():
        clean_edit_inst = (f"[PARENT:#{clean_target_id}] " + clean_edit_inst).strip()[:2000]

    # 7-day duplicate guard only on fresh `create` jobs (ignores rejected/failed so retries work).
    if jtype == "create" and not allow_duplicate:
        dup_row = find_recent_duplicate_job(clean_topic, days=7, env=env)
        if dup_row:
            return {
                "ok": True,
                "deduped": True,
                "job": dup_row,
                "message": f"Already queued/published as #{dup_row.get('id')} ({dup_row.get('status')})",
            }

    payload: Dict[str, Any] = {
        "job_type": jtype,
        "target_job_id": clean_target_id or None,
        "edit_instructions": clean_edit_inst or None,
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


def get_job_priority_rank(row: Dict[str, Any]) -> int:
    """Strict claim priority: 0=breaking/urgent, 1=manual, 2=night_batch, 3=evergreen_bank."""
    niche = str(row.get("niche") or "").strip().lower()
    src = str(row.get("source") or "").strip().lower()
    jtype = str(row.get("job_type") or "create").strip().lower()
    einst = str(row.get("edit_instructions") or "").upper()
    seo = row.get("seo_json") if isinstance(row.get("seo_json"), dict) else {}
    if "[EVERGREEN_BANK]" in einst or bool(seo.get("is_evergreen_bank")):
        return 3
    if "[PRIORITY:BREAKING]" in einst or niche in ("breaking_news", "breaking_disaster"):
        return 0
    if "[PRIORITY:MANUAL]" in einst or jtype == "edit_episode" or src in ("telegram", "web_ui"):
        return 1
    if "[NIGHT_BATCH]" in einst or src == "github_cron":
        return 2
    return 1


def claim_next_job(
    runner_type: str,
    worker_id: str,
    *,
    target_queue_id: Optional[int] = None,
    respect_pause: bool = True,
    github_only: bool = False,
    allow_local_override: bool = False,
    env: Optional[Dict[str, str]] = None,
) -> Optional[Dict[str, Any]]:
    """Atomically claim one pending job matching runner_preference, priority rank & dead-letter cap."""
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
        if allow_local_override and target_queue_id is not None:
            allowed_prefs = "in.(auto,local,github)"
        else:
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
        query = f"status=eq.pending&runner_preference={allowed_prefs}&retry_count=lte.{MAX_RETRY_COUNT}&order={order}&limit=30"

    ok, _, candidates, err = _rest_request("GET", TABLE, query, env=env)
    if not ok:
        print(f"[JOB_QUEUE] claim scan failed: {err}", flush=True)
        return None
    if not isinstance(candidates, list) or not candidates:
        return None

    if target_queue_id is None:
        candidates = sorted(
            candidates,
            key=lambda c: (get_job_priority_rank(c), str(c.get("created_at") or ""), int(c.get("id") or 0)),
        )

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


def mark_qa_failed(
    queue_id: int,
    qa_report: Dict[str, Any],
    *,
    compliance_json: Optional[Dict[str, Any]] = None,
    env: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    """Block a QA-failed render from awaiting_approval / auto-approve (schema-safe: status='failed' + QA_FAILED)."""
    hard_failed = [str(x) for x in (qa_report.get("hard_failed") or [])]
    err_summary = "qa_failed:" + (", ".join(hard_failed) if hard_failed else "unspecified")
    merged_comp = dict(compliance_json or {})
    merged_comp["status"] = "QA_FAILED"
    merged_comp["qa_status"] = "qa_failed"
    merged_comp["qa_gate"] = qa_report
    return mark_failed(
        queue_id,
        err_summary[:1800],
        release_to_pending=False,
        compliance_status="QA_FAILED",
        compliance_json=merged_comp,
        env=env,
    )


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
