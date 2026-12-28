"""Twice-daily concise Studio Status Report for Telegram (09:00 & 21:00 IST).

CLI:
  python scripts/daily_status_report.py [--dry-run] [--force]

Reads Supabase (`system_settings`, `episode_queue`, `published_videos`) and sends
1 compact summary message via Telegram with `system_settings.last_daily_report_slot`
deduplication (e.g. `2026-12-28_am` / `2026-12-28_pm`).
Fail-soft everywhere; NEVER prints or logs API keys, tokens, or secrets.
"""
from __future__ import annotations

import argparse
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import httpx

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from boardroom_engine.brains import load_env  # noqa: E402
from studio_v14 import job_queue  # noqa: E402

IST = timezone(timedelta(hours=5, minutes=30))
SLOT_KEY = "last_daily_report_slot"
WORKER_ONLINE_MAX_AGE_SEC = 240


def _parse_iso(raw: Any) -> Optional[datetime]:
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


def _short_title(text: Any, limit: int = 56) -> str:
    s = " ".join(str(text or "").split()).strip()
    return s if len(s) <= limit else s[: limit - 1].rstrip() + "…"


def _fmt_ist(dt_utc: datetime) -> str:
    t = dt_utc.astimezone(IST)
    return t.strftime("%d %b %I:%M %p IST").replace(" 0", " ")


def _current_slot_id(now_utc: datetime) -> str:
    now_ist = now_utc.astimezone(IST)
    suffix = "am" if now_ist.hour < 15 else "pm"
    return f"{now_ist.strftime('%Y-%m-%d')}_{suffix}"


def _sb_get(url: str, key: str, path: str) -> Tuple[bool, Any, str]:
    try:
        r = httpx.get(
            f"{url}/rest/v1/{path}",
            headers={"apikey": key, "Authorization": f"Bearer {key}"},
            timeout=15.0,
        )
        if 200 <= r.status_code < 300:
            return True, r.json(), ""
        return False, None, f"HTTP_{r.status_code}"
    except Exception as exc:
        return False, None, type(exc).__name__


def _send_tg(env: Dict[str, str], text: str) -> bool:
    tok = str(env.get("TELEGRAM_BOT_TOKEN") or "").strip()
    cid = str(env.get("TELEGRAM_CHAT_ID") or "").strip()
    if not (tok and cid):
        print("[DAILY-REPORT WARN] Telegram credentials missing.", flush=True)
        return False
    try:
        r = httpx.post(
            f"https://api.telegram.org/bot{tok}/sendMessage",
            json={"chat_id": cid, "text": text[:3900], "disable_web_page_preview": True},
            timeout=15.0,
        )
        return r.status_code == 200 and bool((r.json() or {}).get("ok"))
    except Exception as exc:
        print(f"[DAILY-REPORT WARN] Telegram send failed: {type(exc).__name__}", flush=True)
        return False


def build_report_text(env: Dict[str, str], now_utc: Optional[datetime] = None) -> Tuple[str, str]:
    now = now_utc or datetime.now(timezone.utc)
    now_ist = now.astimezone(IST)
    today_dk = now_ist.strftime("%Y-%m-%d")
    slot_id = _current_slot_id(now)

    url = str(env.get("SUPABASE_URL") or "").strip().rstrip("/")
    key = str(env.get("SUPABASE_SERVICE_ROLE_KEY") or env.get("SUPABASE_KEY") or "").strip()
    if not (url and key):
        return (
            f"📊 Daily Studio Report ({today_dk} · {now_ist.strftime('%I:%M %p IST')})\n"
            "Supabase credentials missing — cannot read live queue.",
            slot_id,
        )

    ok_q, eq_rows, err_q = _sb_get(
        url,
        key,
        "episode_queue?select=id,job_type,topic,niche,status,runner_preference,runner_used,"
        "compliance_status,scheduled_for,completed_at,error_log,created_at&order=id.desc&limit=100",
    )
    ok_p, pv_rows, _ = _sb_get(
        url,
        key,
        "published_videos?select=queue_id,title,privacy_status,published_at&order=published_at.desc&limit=40",
    )
    rows: List[Dict[str, Any]] = eq_rows if (ok_q and isinstance(eq_rows, list)) else []
    pvs: List[Dict[str, Any]] = pv_rows if (ok_p and isinstance(pv_rows, list)) else []

    paused = bool(job_queue.is_automation_paused(env=env))
    hb = job_queue.get_local_worker_status(WORKER_ONLINE_MAX_AGE_SEC, env=env)
    age_s = hb.get("age_sec")
    age_lbl = f"{int(round(float(age_s) / 60.0))}m ago" if age_s is not None else "no heartbeat"
    worker_lbl = f"ONLINE ({age_lbl})" if hb.get("online") else f"OFFLINE ({age_lbl})"

    # Posted today (IST) — merge published_videos & episode_queue.status='published'
    posted_today: List[str] = []
    seen_qids: set[int] = set()
    for v in pvs:
        dt = _parse_iso(v.get("published_at"))
        if dt and dt.astimezone(IST).strftime("%Y-%m-%d") == today_dk:
            priv = str(v.get("privacy_status") or "").lower()
            p_tag = " [PRIVATE]" if priv == "private" else ""
            qid_v = int(v["queue_id"]) if str(v.get("queue_id") or "").isdigit() else 0
            if qid_v:
                seen_qids.add(qid_v)
            prefix = f"#{qid_v} " if qid_v else ""
            posted_today.append(f"  • {prefix}{_short_title(v.get('title'))}{p_tag}")
    for r in rows:
        if str(r.get("status") or "").lower() != "published":
            continue
        qid = int(r.get("id") or 0)
        if qid in seen_qids:
            continue
        dt = _parse_iso(r.get("completed_at") or r.get("scheduled_for") or r.get("created_at"))
        if dt and dt.astimezone(IST).strftime("%Y-%m-%d") == today_dk:
            posted_today.append(f"  • #{qid} {_short_title(r.get('topic'))}")

    # Scheduled next 3
    scheduled_items: List[Tuple[datetime, Dict[str, Any]]] = []
    for r in rows:
        if str(r.get("status") or "").lower() != "scheduled":
            continue
        dt = _parse_iso(r.get("scheduled_for"))
        if dt is not None:
            scheduled_items.append((dt, r))
    scheduled_items.sort(key=lambda x: x[0])

    # Currently rendering / pending
    rendering = [r for r in rows if str(r.get("status") or "").lower() in ("claimed_local", "claimed_gh")]
    pending = [r for r in rows if str(r.get("status") or "").lower() == "pending"]

    # Needs attention: awaiting_approval, today's failed, or WARN compliance
    attn_lines: List[str] = []
    for r in rows:
        st = str(r.get("status") or "").lower()
        comp = str(r.get("compliance_status") or "").upper()
        qid = int(r.get("id") or 0)
        if st == "awaiting_approval":
            w_tag = f" [QA:{comp}]" if comp and comp != "PASS" else ""
            attn_lines.append(f"  • #{qid} awaiting_approval{w_tag}: {_short_title(r.get('topic'), 46)}")
        elif st == "failed":
            dt = _parse_iso(r.get("completed_at") or r.get("created_at"))
            if dt and dt.astimezone(IST).strftime("%Y-%m-%d") == today_dk:
                attn_lines.append(f"  • #{qid} failed: {_short_title(r.get('error_log') or r.get('topic'), 46)}")
        elif comp == "WARN" and st in ("scheduled", "approved", "pending"):
            attn_lines.append(f"  • #{qid} WARN ({st}): {_short_title(r.get('topic'), 46)}")

    head_tag = "Morning" if slot_id.endswith("_am") else "Evening"
    lines = [
        f"📊 {head_tag} Studio Report ({today_dk} · {now_ist.strftime('%I:%M %p IST').lstrip('0')})",
        f"🖥️ Worker: {worker_lbl} | Paused: {'YES' if paused else 'NO'}",
    ]
    if not ok_q:
        lines.append(f"⚠️ Queue read warning: {err_q}")

    lines.append(f"\n✅ Posted Today (IST): {len(posted_today)}")
    if posted_today:
        lines.extend(posted_today[:5])
    else:
        lines.append("  • None yet")

    lines.append(f"\n🗓️ Scheduled Next 3 ({len(scheduled_items)} total):")
    if scheduled_items:
        for dt, r in scheduled_items[:3]:
            lines.append(f"  • #{r.get('id')} [{_fmt_ist(dt)}] {_short_title(r.get('topic'), 44)}")
    else:
        lines.append("  • None scheduled")

    lines.append(f"\n⚙️ Rendering: {len(rendering)} | Pending: {len(pending)}")
    if rendering:
        lines.append("  • Active: " + ", ".join(f"#{r.get('id')} ({r.get('status')})" for r in rendering[:3]))

    lines.append(f"\n⚠️ Needs Attention ({len(attn_lines)}):")
    if attn_lines:
        lines.extend(attn_lines[:6])
    else:
        lines.append("  • All clear")

    return "\n".join(lines), slot_id


def main() -> int:
    ap = argparse.ArgumentParser(description="Send concise twice-daily Telegram studio status report")
    ap.add_argument("--dry-run", action="store_true", help="Print report only; no Telegram send or slot save")
    ap.add_argument("--force", action="store_true", help="Ignore last_daily_report_slot dedupe guard")
    args = ap.parse_args()

    env = load_env()
    now_utc = datetime.now(timezone.utc)
    slot_id = _current_slot_id(now_utc)

    if not args.dry_run and not args.force:
        last_slot = str(job_queue.get_setting(SLOT_KEY, "", env=env) or "").strip()
        if last_slot == slot_id:
            print(f"[DAILY-REPORT] Already sent for slot={slot_id} — skipping.", flush=True)
            return 0

    text, slot_id = build_report_text(env, now_utc=now_utc)
    if args.dry_run:
        print(f"[DAILY-REPORT DRY-RUN slot={slot_id}]")
        print(text)
        return 0

    sent = _send_tg(env, text)
    if sent:
        job_queue.set_setting(SLOT_KEY, slot_id, env=env)
    print(f"[DAILY-REPORT] slot={slot_id} sent={sent}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
