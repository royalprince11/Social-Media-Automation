"""Morning Trend Digest (04:00 IST) & Auto-Pick (07:00 IST) — Patch 5B.

- `--mode send`      : Fetch top 8 viewer-first Indian trends, save to Supabase
                       `system_settings.morning_digest_state`, and send Telegram
                       digest with [1]-[8], [+ Add Topic], and [Auto-Pick] buttons.
- `--mode auto-pick` : If user has not filled today's `daily_post_cap` by 07:00 IST,
                       automatically enqueue the top-ranked topic(s) as `pending`
                       (`runner_preference=auto`) so 07:00 AM local wake (Antigravity)
                       can claim them first, with 07:15 AM GH fallback if offline.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List

import httpx

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from boardroom_engine.brains import load_env  # noqa: E402
from boardroom_engine.trends_radar import fetch_indian_trends  # noqa: E402
from scripts.social_sync import (  # noqa: E402
    _compute_smart_slot_ist,
    _get_daily_post_cap,
    _parse_iso_utc,
    _sb_rest,
)
from studio_v14 import job_queue  # noqa: E402

IST = timezone(timedelta(hours=5, minutes=30))
STATE_KEY = "morning_digest_state"


def _today_ist() -> str:
    return datetime.now(IST).strftime("%Y-%m-%d")


def _tg_send(env: Dict[str, str], text: str, reply_markup: Dict[str, Any] | None = None) -> bool:
    tok = str(env.get("TELEGRAM_BOT_TOKEN") or "").strip()
    cid = str(env.get("TELEGRAM_CHAT_ID") or "").strip()
    if not (tok and cid):
        print("[DIGEST WARN] Telegram credentials missing.", flush=True)
        return False
    payload: Dict[str, Any] = {
        "chat_id": cid,
        "text": text[:3950],
        "disable_web_page_preview": True,
    }
    if reply_markup:
        payload["reply_markup"] = reply_markup
    try:
        r = httpx.post(f"https://api.telegram.org/bot{tok}/sendMessage", json=payload, timeout=20.0)
        ok = r.status_code == 200 and bool(r.json().get("ok"))
        if not ok:
            print(f"[DIGEST WARN] Telegram HTTP {r.status_code}: {r.text[:180]}", flush=True)
        return ok
    except Exception as exc:
        print(f"[DIGEST WARN] Telegram send failed: {type(exc).__name__}", flush=True)
        return False


def _load_state(env: Dict[str, str]) -> Dict[str, Any]:
    ok, _, rows, _ = _sb_rest("GET", f"system_settings?key=eq.{STATE_KEY}&select=value_json&limit=1", env=env)
    if ok and isinstance(rows, list) and rows and isinstance(rows[0].get("value_json"), dict):
        return dict(rows[0]["value_json"])
    return {}


def _save_state(env: Dict[str, str], state: Dict[str, Any]) -> bool:
    ok, code, _, err = _sb_rest(
        "POST",
        "system_settings?on_conflict=key",
        prefer="resolution=merge-duplicates",
        body={"key": STATE_KEY, "value_json": state},
        env=env,
    )
    if not ok:
        print(f"[DIGEST WARN] Could not save state (HTTP {code}): {err}", flush=True)
    return bool(ok)


def _count_today_or_active_jobs(env: Dict[str, str], today_dk: str) -> int:
    ok, _, rows, _ = _sb_rest(
        "GET",
        "episode_queue?status=in.(pending,claimed_local,claimed_gh,awaiting_approval,approved,scheduled,published,completed)"
        "&select=id,status,job_type,created_at&order=id.desc&limit=40",
        env=env,
    )
    if not (ok and isinstance(rows, list)):
        return 0
    cnt = 0
    for r in rows:
        if str(r.get("job_type") or "create") != "create":
            continue
        st = str(r.get("status") or "")
        if st in ("pending", "claimed_local", "claimed_gh"):
            cnt += 1
            continue
        dt = _parse_iso_utc(r.get("created_at"))
        if dt and dt.astimezone(IST).strftime("%Y-%m-%d") == today_dk:
            cnt += 1
    return cnt


def run_send(env: Dict[str, str], dry_run: bool = False) -> int:
    if job_queue.is_automation_paused():
        print("[DIGEST] automation_paused=true — skipping.", flush=True)
        return 0
    today_dk = _today_ist()
    cap = _get_daily_post_cap(env, default_cap=1)
    already = _count_today_or_active_jobs(env, today_dk)
    if already >= cap and not dry_run:
        print(f"[DIGEST] Today already has {already}/{cap} active/created jobs — skipping.", flush=True)
        return 0

    raw_cands = fetch_indian_trends(limit=8, print_candidates=True)
    if not raw_cands:
        print("[DIGEST] No trend candidates found.", flush=True)
        return 0

    items: List[Dict[str, Any]] = []
    for i, c in enumerate(raw_cands[:8], 1):
        items.append({
            "idx": i,
            "title": str(c.get("title") or "").strip()[:180],
            "niche": str(c.get("niche") or "breaking_news").strip(),
            "score": round(float(c.get("score") or 0.0), 1),
            "viewer_score": c.get("viewer_score"),
            "age_hours": c.get("age_hours"),
            "hook_angle": str(c.get("hook_angle") or "").strip()[:100],
        })

    try:
        _, slot_lbl = _compute_smart_slot_ist(env, use_jitter=False)
    except Exception:
        slot_lbl = f"{today_dk} 19:30 IST"

    lines = [
        f"☀️ MORNING TREND REPORT ({today_dk} · 04:00 IST)",
        f"Daily Cap: {cap}/day | Already queued: {already} | Next Peak Slot: ~{slot_lbl}",
        "",
        "Top 8 viewer-first topics (pick below):",
    ]
    for it in items:
        v_tag = f" | v={it['viewer_score']}" if it.get("viewer_score") is not None else ""
        lines.append(f"{it['idx']}. [{it['niche']}{v_tag}] {it['title']}")
        if it.get("hook_angle"):
            lines.append(f"   → {it['hook_angle']}")
    lines.extend([
        "",
        "⏰ 07:00 AM IST tak pick nahi kiya toh top-ranked topic auto-queue ho jayega (07:00 AM laptop wake -> Antigravity, 07:15 AM tak offline raha toh GitHub fallback).",
    ])
    msg = "\n".join(lines)

    row1 = [{"text": str(i + 1), "callback_data": f"md_pick:{i}"} for i in range(min(4, len(items)))]
    row2 = [{"text": str(i + 1), "callback_data": f"md_pick:{i}"} for i in range(4, min(8, len(items)))]
    kb = [r for r in (row1, row2) if r]
    kb.append([
        {"text": "➕ Add Topic", "callback_data": "md_add:0"},
        {"text": "🤖 Auto-Pick Now", "callback_data": "md_auto:0"},
    ])

    if dry_run:
        print("\n--- DRY-RUN TELEGRAM MESSAGE ---")
        print(msg)
        print("BUTTONS:", [[b["text"] for b in r] for r in kb])
        return 0

    state = {
        "date_ist": today_dk,
        "status": "open",
        "daily_cap": cap,
        "slot_preview": slot_lbl,
        "picked_ids": [],
        "picked_topics": [],
        "candidates": items,
        "sent_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    _save_state(env, state)
    ok = _tg_send(env, msg, reply_markup={"inline_keyboard": kb})
    print(f"[DIGEST] Sent={ok} | candidates={len(items)} | cap={cap}", flush=True)
    return 0


def run_auto_pick(env: Dict[str, str], dry_run: bool = False) -> int:
    if job_queue.is_automation_paused():
        print("[AUTO-PICK] automation_paused=true — skipping.", flush=True)
        return 0
    today_dk = _today_ist()
    cap = _get_daily_post_cap(env, default_cap=1)
    state = _load_state(env)
    same_day = state.get("date_ist") == today_dk
    if same_day and state.get("status") in ("done", "auto_picked"):
        print(f"[AUTO-PICK] Digest already resolved ({state.get('status')}) — skipping.", flush=True)
        return 0

    already = _count_today_or_active_jobs(env, today_dk)
    needed = max(0, cap - already)
    if needed == 0:
        print(f"[AUTO-PICK] Daily cap already met ({already}/{cap}) — skipping.", flush=True)
        if same_day and not dry_run:
            state["status"] = "done"
            _save_state(env, state)
        return 0

    pool = list(state.get("candidates") or []) if same_day else []
    if not pool:
        pool = fetch_indian_trends(limit=6, print_candidates=True)
    if not pool:
        print("[AUTO-PICK] No candidates available.", flush=True)
        return 0

    picked_low = {str(t).strip().lower() for t in (state.get("picked_topics") or [])}
    queued_lines: List[str] = []
    new_ids: List[int] = list(state.get("picked_ids") or []) if same_day else []
    new_topics: List[str] = list(state.get("picked_topics") or []) if same_day else []

    for cand in pool:
        if len(queued_lines) >= needed:
            break
        title = str(cand.get("title") or "").strip()
        if not title or title.lower() in picked_low:
            continue
        niche = str(cand.get("niche") or "breaking_news").strip()
        if dry_run:
            queued_lines.append(f"• [DRY-RUN] ({niche}) {title}")
            picked_low.add(title.lower())
            continue
        res = job_queue.enqueue_job(
            title,
            niche=niche,
            source="morning_autopick",
            job_type="create",
            runner_preference="auto",
            env=env,
        )
        print("[AUTO-PICK] Enqueue:", json.dumps(res, ensure_ascii=False, default=str)[:260], flush=True)
        if res.get("ok") and not res.get("deduped"):
            jid = int((res.get("job") or {}).get("id") or 0)
            if jid:
                new_ids.append(jid)
            new_topics.append(title)
            picked_low.add(title.lower())
            queued_lines.append(f"• #{jid} ({niche}) {title}")

    if dry_run:
        print("\n".join(queued_lines) or "[AUTO-PICK] Nothing selected.")
        return 0

    if queued_lines:
        if same_day:
            state["status"] = "auto_picked"
            state["picked_ids"] = new_ids
            state["picked_topics"] = new_topics
            _save_state(env, state)
        _tg_send(
            env,
            "⏰ 07:00 AM IST Auto-Pick — Queued:\n"
            + "\n".join(queued_lines)
            + "\n\nLaptop wake par Antigravity run karega; 07:15 AM IST tak offline raha toh GitHub fallback chalega.",
        )
    else:
        print("[AUTO-PICK] No new unique topic enqueued.", flush=True)
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Morning Trend Digest & Auto-Pick")
    ap.add_argument("--mode", required=True, choices=["send", "auto-pick"])
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    env = load_env()
    if args.mode == "send":
        return run_send(env, dry_run=args.dry_run)
    return run_auto_pick(env, dry_run=args.dry_run)


if __name__ == "__main__":
    raise SystemExit(main())
