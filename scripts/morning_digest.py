"""Morning Trend Digest (03:00 IST), Auto-Pick (07:00 IST) & News Pulse (10:30/14:30/18:30 IST).

- `--mode send`      : Fetch top 8 viewer-first Indian trends (with age_hours), save to
                       `system_settings.morning_digest_state`, and send Telegram digest
                       with [1]-[8], [+ Add Topic], and [Auto-Pick] buttons.
- `--mode auto-pick` : If user has not filled today's cap by 07:00 IST, auto-enqueue
                       high-confidence topics (`viewer_score >= 7.5`, max 2 in morning
                       batch when `daily_post_cap == 'auto'`).
- `--mode pulse`     : Daytime breaking news pulse (`age_hours <= 8`, `viewer_score >= 7.5`,
                       deduped against today's queue/digest/pulses). Silent if 0 fresh
                       stories or YouTube quota ceiling is reached.
"""
from __future__ import annotations

import argparse
import json
import os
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
    _get_posting_policy,
    _parse_iso_utc,
    _sb_rest,
)
from scripts import topic_selector  # noqa: E402
from studio_v14 import job_queue  # noqa: E402

IST = timezone(timedelta(hours=5, minutes=30))
STATE_KEY = "morning_digest_state"
PULSE_STATE_KEY = "news_pulse_state"
PULSE_MAX_AGE_HOURS = 8.0
DIGEST_MAX_AGE_HOURS = float(os.environ.get("DIGEST_MAX_AGE_HOURS", "36") or 36.0)
_EVERGREEN_NICHES = {"science_mystery", "history_untold", "history_culture", "history_archive"}
HIGH_CONF_VIEWER_SCORE = 7.5
AUTO_MORNING_MAX_PICK = 2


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


def _load_state(env: Dict[str, str], key: str = STATE_KEY) -> Dict[str, Any]:
    ok, _, rows, _ = _sb_rest("GET", f"system_settings?key=eq.{key}&select=value_json&limit=1", env=env)
    if ok and isinstance(rows, list) and rows and isinstance(rows[0].get("value_json"), dict):
        return dict(rows[0]["value_json"])
    return {}


def _save_state(env: Dict[str, str], state: Dict[str, Any], key: str = STATE_KEY) -> bool:
    ok, code, _, err = _sb_rest(
        "POST",
        "system_settings?on_conflict=key",
        prefer="resolution=merge-duplicates",
        body={"key": key, "value_json": state},
        env=env,
    )
    if not ok:
        print(f"[DIGEST WARN] Could not save {key} (HTTP {code}): {err}", flush=True)
    return bool(ok)


def _norm_title_key(title: str) -> str:
    import re as _re
    return _re.sub(r"[^a-z0-9]+", " ", str(title or "").lower()).strip()[:96]


def _collect_today_seen_titles(env: Dict[str, str], today_dk: str) -> set:
    seen: set = set()
    ok, _, rows, _ = _sb_rest(
        "GET",
        "episode_queue?status=in.(pending,claimed_local,claimed_gh,awaiting_approval,approved,scheduled,published,completed)"
        "&select=topic,status,created_at&order=id.desc&limit=60",
        env=env,
    )
    if ok and isinstance(rows, list):
        for r in rows:
            st = str(r.get("status") or "")
            dt = _parse_iso_utc(r.get("created_at"))
            if st in ("pending", "claimed_local", "claimed_gh") or (dt and dt.astimezone(IST).strftime("%Y-%m-%d") == today_dk):
                nk = _norm_title_key(r.get("topic") or "")
                if nk:
                    seen.add(nk)
    ok_p, _, pv_rows, _ = _sb_rest(
        "GET",
        "published_videos?select=title,published_at&order=published_at.desc&limit=30",
        env=env,
    )
    if ok_p and isinstance(pv_rows, list):
        for v in pv_rows:
            dt = _parse_iso_utc(v.get("published_at"))
            if dt and dt.astimezone(IST).strftime("%Y-%m-%d") == today_dk:
                nk = _norm_title_key(v.get("title") or "")
                if nk:
                    seen.add(nk)
    md_st = _load_state(env, STATE_KEY)
    if md_st.get("date_ist") == today_dk:
        for t in (md_st.get("picked_topics") or []):
            nk = _norm_title_key(t)
            if nk:
                seen.add(nk)
        for c in (md_st.get("candidates") or []):
            if isinstance(c, dict):
                nk = _norm_title_key(c.get("title") or "")
                if nk:
                    seen.add(nk)
    p_st = _load_state(env, PULSE_STATE_KEY)
    if p_st.get("date_ist") == today_dk:
        for t in (p_st.get("sent_titles") or []) + (p_st.get("picked_topics") or []):
            nk = _norm_title_key(t)
            if nk:
                seen.add(nk)
    return seen


def _format_age(age_h: Any) -> str:
    try:
        if age_h is None:
            return "fresh"
        val = float(age_h)
        if val < 1.0:
            return f"{max(1, int(round(val * 60)))}m ago"
        return f"{val:.1f}h ago"
    except Exception:
        return "fresh"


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
    policy = _get_posting_policy(env, default_cap=1)
    cap = int(policy["daily_cap"])
    is_auto = policy["mode"] == "auto"
    already = _count_today_or_active_jobs(env, today_dk)
    if (not is_auto and already >= cap) and not dry_run:
        print(f"[DIGEST] Today already has {already}/{cap} active/created jobs — skipping.", flush=True)
        return 0
    if is_auto and int(policy["remaining_uploads"]) <= 0 and not dry_run:
        print(f"[DIGEST] Auto mode quota ceiling reached ({policy['yt_quota_used']}/{policy['yt_quota_soft_cap']}) — skipping.", flush=True)
        return 0

    raw_cands = fetch_indian_trends(limit=16, print_candidates=True)
    if not raw_cands:
        print("[DIGEST] No trend candidates found.", flush=True)
        return 0

    try:
        max_age_h = float(str(env.get("DIGEST_MAX_AGE_HOURS") or os.environ.get("DIGEST_MAX_AGE_HOURS") or DIGEST_MAX_AGE_HOURS))
    except Exception:
        max_age_h = DIGEST_MAX_AGE_HOURS

    cutoff_iso = (datetime.now(timezone.utc) - timedelta(days=7)).strftime("%Y-%m-%dT%H:%M:%SZ")
    recent_topics: List[str] = []
    ok_d, _, dup_rows, _ = _sb_rest(
        "GET",
        f"episode_queue?job_type=eq.create&status=in.({','.join(job_queue.DUP_GUARD_STATUSES)})"
        f"&created_at=gte.{cutoff_iso}&select=id,topic,status&order=created_at.desc&limit=100",
        env=env,
    )
    if ok_d and isinstance(dup_rows, list):
        recent_topics = [str(r.get("topic") or "") for r in dup_rows if r.get("topic")]

    filtered_cands: List[Dict[str, Any]] = []
    dropped_stale = 0
    dropped_dup = 0
    for c in raw_cands:
        title = str(c.get("title") or "").strip()
        niche_low = str(c.get("niche") or "").strip().lower()
        if not title:
            continue
        is_evergreen = (
            niche_low in _EVERGREEN_NICHES
            or any(kw in f"{niche_low} {title.lower()}" for kw in ("evergreen", "mystery", "untold"))
        )
        age_raw = c.get("age_hours")
        if age_raw is not None and not is_evergreen:
            try:
                if float(age_raw) > max_age_h:
                    dropped_stale += 1
                    continue
            except Exception:
                pass
        if recent_topics and any(job_queue.is_duplicate_topic(title, prev_t) for prev_t in recent_topics):
            dropped_dup += 1
            continue
        filtered_cands.append(c)

    print(f"[DIGEST] Freshness/7d-dedupe: kept={len(filtered_cands)} dropped_stale={dropped_stale} dropped_dup={dropped_dup} max_age_h={max_age_h}", flush=True)
    raw_cands = filtered_cands
    if not raw_cands:
        print("[DIGEST] All trend candidates were stale or duplicates — skipping.", flush=True)
        return 0

    try:
        from scripts.viral_brain import get_channel_feedback, rerank_topics_for_virality
        fb = get_channel_feedback(
            str(env.get("SUPABASE_URL") or ""),
            str(env.get("SUPABASE_SERVICE_ROLE_KEY") or env.get("SUPABASE_KEY") or ""),
        )
        raw_cands = rerank_topics_for_virality(raw_cands, feedback=fb)
        print(f"[DIGEST] Viral rerank applied ({fb.get('note', '')})", flush=True)
    except Exception as exc:
        print(f"[DIGEST WARN] Viral rerank skipped: {type(exc).__name__}", flush=True)

    items: List[Dict[str, Any]] = []
    for i, c in enumerate(raw_cands[:8], 1):
        items.append({
            "idx": i,
            "title": str(c.get("title") or "").strip()[:180],
            "niche": str(c.get("niche") or "breaking_news").strip(),
            "score": round(float(c.get("score") or 0.0), 1),
            "viewer_score": c.get("viewer_score"),
            "virality_score": c.get("virality_score"),
            "age_hours": c.get("age_hours"),
            "hook_angle": str(c.get("hook_angle") or "").strip()[:100],
        })

    try:
        _, slot_lbl = _compute_smart_slot_ist(env, use_jitter=False)
    except Exception:
        slot_lbl = f"{today_dk} 19:30 IST"

    cap_lbl = f"AUTO (ceiling {cap}/day, rem {policy['remaining_uploads']})" if is_auto else f"{cap}/day"
    lines = [
        f"☀️ MORNING TREND REPORT ({today_dk} · 03:00 IST)",
        f"Daily Cap: {cap_lbl} | Already queued: {already} | Next Peak Slot: ~{slot_lbl}",
        "",
        "Top 8 viewer-first topics (pick below):",
    ]
    for it in items:
        v_tag = f" | v={it['viewer_score']}" if it.get("viewer_score") is not None else ""
        age_tag = f" | {_format_age(it.get('age_hours'))}"
        lines.append(f"{it['idx']}. [{it['niche']}{v_tag}{age_tag}] {it['title']}")
        if it.get("hook_angle"):
            lines.append(f"   → {it['hook_angle']}")
    lines.extend([
        "",
        "⏰ 07:00 AM IST tak pick nahi kiya toh high-score topics auto-queue honge (Local-First 3D; offline rehne par har ~30 min alert aur target slot se 1h pehle no-reply hone par upgraded GitHub Cloud 2D + Auto QA).",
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
    policy = _get_posting_policy(env, default_cap=1)
    is_auto = policy["mode"] == "auto"
    cap = int(policy["daily_cap"])
    state = _load_state(env)
    same_day = state.get("date_ist") == today_dk
    if same_day and state.get("status") in ("done", "auto_picked"):
        print(f"[AUTO-PICK] Digest already resolved ({state.get('status')}) — skipping.", flush=True)
        return 0

    already = _count_today_or_active_jobs(env, today_dk)
    if is_auto:
        rem_q = int(policy["remaining_uploads"])
        needed = max(0, min(AUTO_MORNING_MAX_PICK - already, rem_q)) if rem_q > 0 else 0
    else:
        needed = max(0, cap - already)
    if needed == 0:
        print(f"[AUTO-PICK] Daily cap/morning limit already met ({already}/{cap}, mode={policy['mode']}) — skipping.", flush=True)
        if same_day and not dry_run:
            state["status"] = "done"
            _save_state(env, state)
        return 0

    pool = list(state.get("candidates") or []) if same_day else []
    if not pool:
        pool = fetch_indian_trends(limit=8, print_candidates=True)
    if not pool:
        print("[AUTO-PICK] No candidates available.", flush=True)
        return 0

    if is_auto:
        has_vs = any(c.get("viewer_score") is not None for c in pool)
        if has_vs:
            high_conf = [c for c in pool if c.get("viewer_score") is not None and float(c.get("viewer_score") or 0.0) >= HIGH_CONF_VIEWER_SCORE]
            pool = high_conf
            if not pool:
                print(f"[AUTO-PICK] Auto mode: 0 candidates with viewer_score >= {HIGH_CONF_VIEWER_SCORE} — waiting for daytime pulse.", flush=True)
                return 0

    picked_low = {str(t).strip().lower() for t in (state.get("picked_topics") or [])}
    # Fetch recent 20 jobs for geopolitics cooldown & load any fresh competitor candidate
    ok_rj, _, rj_rows, _ = _sb_rest(
        "GET",
        "episode_queue?select=id,job_type,topic,niche,status,created_at&order=id.desc&limit=20",
        env=env,
    )
    recent_jobs = rj_rows if (ok_rj and isinstance(rj_rows, list)) else []
    comp_pool: List[Dict[str, Any]] = []
    wl_cand_state = _load_state(env, "watchlist_latest_worthy")
    if isinstance(wl_cand_state, dict) and wl_cand_state.get("title"):
        w_dt = _parse_iso_utc(wl_cand_state.get("saved_at_utc"))
        if w_dt and (datetime.now(timezone.utc) - w_dt).total_seconds() <= 24 * 3600:
            comp_pool.append(wl_cand_state)

    own_pool = [c for c in pool if str(c.get("title") or "").strip() and str(c.get("title") or "").strip().lower() not in picked_low]
    queued_lines: List[str] = []
    new_ids: List[int] = list(state.get("picked_ids") or []) if same_day else []
    new_topics: List[str] = list(state.get("picked_topics") or []) if same_day else []

    for _ in range(needed):
        sel = topic_selector.select_next_topic(comp_pool, own_pool, recent_jobs=recent_jobs, cooldown_window=3)
        cand = sel.get("selected")
        if not cand:
            break
        tier = str(sel.get("tier") or "own_research")
        skip_reasons = [f"{s['title'][:36]}:{s['reason']}" for s in (sel.get("skipped") or [])]
        tier_tag = topic_selector.format_tier_tag(tier, skip_reasons)
        title = str(cand.get("original_topic") or cand.get("title") or "").strip()
        niche = str(cand.get("niche") or "breaking_news").strip()
        if not title:
            break
        comp_pool = [c for c in comp_pool if str(c.get("original_topic") or c.get("title") or "").strip().lower() != title.lower()]
        own_pool = [c for c in own_pool if str(c.get("title") or "").strip().lower() != title.lower()]
        if dry_run:
            queued_lines.append(f"• [DRY-RUN | {tier}] ({niche}) {title}")
            picked_low.add(title.lower())
            recent_jobs.insert(0, {"id": 0, "job_type": "create", "topic": title, "niche": niche, "status": "pending"})
            continue
        res = job_queue.enqueue_job(
            title,
            niche=niche,
            source="github_cron",
            job_type="create",
            edit_instructions=tier_tag,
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
            recent_jobs.insert(0, {"id": jid, "job_type": "create", "topic": title, "niche": niche, "status": "pending"})
            skip_note = f" (skipped geo: {skip_reasons[0]})" if skip_reasons else ""
            queued_lines.append(f"• #{jid} [{tier}] ({niche}) {title}{skip_note}")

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
            + "\n\nLocal-First 3D lock active: laptop wake par Antigravity run karega; offline rehne par har ~30 min alert aur target slot se 1h pehle no-reply hone par upgraded GitHub Cloud 2D + Auto QA chalega.",
        )
    else:
        print("[AUTO-PICK] No new unique topic enqueued.", flush=True)
    return 0


def run_pulse(env: Dict[str, str], dry_run: bool = False) -> int:
    """Daytime News Pulse (10:30, 14:30, 18:30 IST): alert ONLY on fresh high-score India stories."""
    if job_queue.is_automation_paused():
        print("[PULSE] automation_paused=true — skipping.", flush=True)
        return 0
    today_dk = _today_ist()
    policy = _get_posting_policy(env, default_cap=1)
    if int(policy["remaining_uploads"]) <= 0 and not dry_run:
        print(f"[PULSE] Quota/cap ceiling reached (mode={policy['mode']}, cap={policy['daily_cap']}, rem={policy['remaining_uploads']}) — staying silent.", flush=True)
        return 0

    seen_today = _collect_today_seen_titles(env, today_dk)
    raw_cands = fetch_indian_trends(limit=12, print_candidates=True)
    fresh: List[Dict[str, Any]] = []
    for c in (raw_cands or []):
        title = str(c.get("title") or "").strip()[:180]
        if not title:
            continue
        nk = _norm_title_key(title)
        if not nk or nk in seen_today:
            continue
        age_raw = c.get("age_hours")
        vs_raw = c.get("viewer_score")
        if age_raw is None or float(age_raw) > PULSE_MAX_AGE_HOURS:
            continue
        if vs_raw is None or float(vs_raw) < HIGH_CONF_VIEWER_SCORE:
            continue
        fresh.append({
            "title": title,
            "niche": str(c.get("niche") or "breaking_news").strip(),
            "score": round(float(c.get("score") or 0.0), 1),
            "viewer_score": round(float(vs_raw), 1),
            "age_hours": round(float(age_raw), 1),
            "hook_angle": str(c.get("hook_angle") or "").strip()[:100],
        })
        seen_today.add(nk)

    fresh.sort(key=lambda x: (x["viewer_score"], -x["age_hours"], x["score"]), reverse=True)
    top = fresh[:4]
    if not top:
        print(f"[PULSE] 0 fresh high-score stories (age<={PULSE_MAX_AGE_HOURS}h, v>={HIGH_CONF_VIEWER_SCORE}) — staying silent.", flush=True)
        return 0

    now_ist = datetime.now(IST).strftime("%H:%M IST")
    lines = [
        f"⚡ NEWS PULSE ({today_dk} · {now_ist}) — {len(top)} Fresh High-Impact Stor{'y' if len(top) == 1 else 'ies'}",
        f"Mode: {'AUTO' if policy['mode'] == 'auto' else str(policy['daily_cap']) + '/day'} | Rem Quota Slots: {policy['remaining_uploads']}",
        "",
    ]
    for i, it in enumerate(top, 1):
        lines.append(f"{i}. [{it['niche']} | v={it['viewer_score']} | {_format_age(it['age_hours'])}] {it['title']}")
        if it.get("hook_angle"):
            lines.append(f"   → {it['hook_angle']}")
    msg = "\n".join(lines)

    row1 = [{"text": str(i + 1), "callback_data": f"mp_pick:{i}"} for i in range(len(top))]
    kb = [row1, [{"text": "➕ Add Topic", "callback_data": "md_add:0"}]]

    if dry_run:
        print("\n--- DRY-RUN PULSE MESSAGE ---")
        print(msg)
        print("BUTTONS:", [[b["text"] for b in r] for r in kb])
        return 0

    prev_p = _load_state(env, PULSE_STATE_KEY)
    same_day = prev_p.get("date_ist") == today_dk
    sent_titles = list(prev_p.get("sent_titles") or []) if same_day else []
    picked_ids = list(prev_p.get("picked_ids") or []) if same_day else []
    picked_topics = list(prev_p.get("picked_topics") or []) if same_day else []
    for it in top:
        if it["title"] not in sent_titles:
            sent_titles.append(it["title"])
    pulse_state = {
        "date_ist": today_dk,
        "daily_cap": int(policy["daily_cap"]),
        "candidates": top,
        "sent_titles": sent_titles[-40:],
        "picked_ids": picked_ids,
        "picked_topics": picked_topics,
        "sent_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    _save_state(env, pulse_state, key=PULSE_STATE_KEY)
    ok = _tg_send(env, msg, reply_markup={"inline_keyboard": kb})
    print(f"[PULSE] Sent={ok} | fresh={len(top)} | rem_uploads={policy['remaining_uploads']}", flush=True)
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Morning Trend Digest, Auto-Pick & Daytime News Pulse")
    ap.add_argument("--mode", required=True, choices=["send", "auto-pick", "pulse"])
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    env = load_env()
    if args.mode == "send":
        return run_send(env, dry_run=args.dry_run)
    if args.mode == "pulse":
        return run_pulse(env, dry_run=args.dry_run)
    return run_auto_pick(env, dry_run=args.dry_run)


if __name__ == "__main__":
    raise SystemExit(main())
