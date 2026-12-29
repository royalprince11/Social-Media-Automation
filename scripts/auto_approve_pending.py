"""Hands-off auto-approve timeout helper invoked inside the */30 autopilot cron.

Checks `episode_queue` for `status = 'awaiting_approval'` older than
`system_settings.auto_approve_after_minutes` (default 60; 0 disables):
  - Strictly ONLY auto-approves compliance/QA `PASS` jobs (NEVER `WARN` / `FAIL` / `BLOCK`).
  - Respects `daily_post_cap` (default 2) and reuses `social_sync._compute_smart_slot_ist`
    for exact peak-slot & 120-min spacing.
  - Uses conditional PATCH (`status=eq.awaiting_approval`) so concurrent Telegram Reject wins.
  - Sends a crisp Telegram confirmation with the scheduled IST time.
"""
from __future__ import annotations

import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import httpx

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from boardroom_engine.brains import load_env  # noqa: E402
from scripts.social_sync import (  # noqa: E402
    _compute_smart_slot_ist,
    _get_posting_policy,
    _parse_iso_utc,
    _sb_rest,
)
from studio_v14 import job_queue  # noqa: E402

DEFAULT_TIMEOUT_MIN = 60
DEFAULT_CAP = 2


def _get_timeout_minutes(env: Dict[str, str]) -> int:
    raw = job_queue.get_setting("auto_approve_after_minutes", DEFAULT_TIMEOUT_MIN, env=env)
    if raw is None or str(raw).strip() == "":
        return DEFAULT_TIMEOUT_MIN
    try:
        val = int(raw)
        return max(0, val)
    except Exception:
        return DEFAULT_TIMEOUT_MIN


def _is_strict_qa_pass(row: Dict[str, Any]) -> bool:
    if str(row.get("status") or "").strip().lower() in ("qa_failed", "failed", "rejected"):
        return False
    st = str(row.get("compliance_status") or "").strip().upper()
    if st != "PASS":
        return False
    comp_json = row.get("compliance_json")
    if isinstance(comp_json, dict):
        if comp_json.get("vision_qa_downgrade"):
            return False
        if str(comp_json.get("qa_status") or "").strip().lower() == "qa_failed":
            return False
        qa_gate = comp_json.get("qa_gate")
        if isinstance(qa_gate, dict) and qa_gate.get("ok") is False:
            return False
        inner_st = str(comp_json.get("status") or "").strip().upper()
        if inner_st and inner_st != "PASS":
            return False
    return True


EDIT_LOCK_STATUSES = ("pending", "claimed_local", "claimed_gh", "awaiting_approval", "failed", "scheduled")


def find_blocking_edit_job(row: Dict[str, Any], edit_rows: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """Return a newer active/pending edit_episode row referencing `row` (prevents auto-approving stale parent)."""
    qid = int(row.get("id") or 0)
    if not qid or not edit_rows:
        return None
    job_id = str(row.get("job_id") or "").strip()
    slug = str(row.get("topic_slug") or "").strip().lower()
    parent_dt = _parse_iso_utc(row.get("created_at"))
    parent_tag_re = re.compile(rf"\[PARENT:#{qid}\]", re.I)

    for er in edit_rows:
        eid = int(er.get("id") or 0)
        if not eid or eid == qid:
            continue
        est = str(er.get("status") or "").strip().lower()
        if est not in EDIT_LOCK_STATUSES:
            continue
        edit_dt = _parse_iso_utc(er.get("created_at"))
        is_newer = (eid > qid) or (parent_dt is not None and edit_dt is not None and edit_dt >= parent_dt)
        if not is_newer:
            continue
        t_id = str(er.get("target_job_id") or "").strip()
        e_inst = str(er.get("edit_instructions") or "")
        e_slug = str(er.get("topic_slug") or "").strip().lower()
        if t_id and (t_id == str(qid) or (job_id and t_id == job_id)):
            return er
        if parent_tag_re.search(e_inst):
            return er
        if slug and e_slug and e_slug == slug and eid > qid:
            return er
    return None


def _send_tg_note(env: Dict[str, str], text: str) -> bool:
    tok = str(env.get("TELEGRAM_BOT_TOKEN") or "").strip()
    cid = str(env.get("TELEGRAM_CHAT_ID") or "").strip()
    if not (tok and cid):
        return False
    try:
        r = httpx.post(
            f"https://api.telegram.org/bot{tok}/sendMessage",
            json={"chat_id": cid, "text": text, "disable_web_page_preview": True},
            timeout=15.0,
        )
        return r.status_code == 200 and bool((r.json() or {}).get("ok"))
    except Exception:
        return False


def run_auto_approve(
    env: Optional[Dict[str, str]] = None,
    *,
    now_utc: Optional[datetime] = None,
    dry_run: bool = False,
) -> Dict[str, Any]:
    e = env if env is not None else load_env()
    now = now_utc or datetime.now(timezone.utc)

    if job_queue.is_automation_paused(env=e):
        return {"ok": True, "approved": [], "skipped": [], "reason": "automation_paused"}

    timeout_min = _get_timeout_minutes(e)
    if timeout_min <= 0:
        return {"ok": True, "approved": [], "skipped": [], "reason": "auto_approve_disabled"}

    ok, _, rows, err = _sb_rest(
        "GET",
        "episode_queue?status=eq.awaiting_approval"
        "&select=id,job_id,topic,topic_slug,niche,status,compliance_status,compliance_json,seo_json,edit_instructions,completed_at,created_at"
        "&order=completed_at.asc&limit=40",
        env=e,
    )
    if not ok or not isinstance(rows, list):
        return {"ok": False, "approved": [], "skipped": [], "reason": f"queue_read_failed:{err}"}
    if not rows:
        return {"ok": True, "approved": [], "skipped": [], "reason": "none_awaiting_approval"}

    ok_e, _, edit_rows_raw, _ = _sb_rest(
        "GET",
        f"episode_queue?job_type=eq.edit_episode&status=in.({','.join(EDIT_LOCK_STATUSES)})"
        "&select=id,target_job_id,edit_instructions,topic_slug,status,created_at&order=id.desc&limit=50",
        env=e,
    )
    edit_rows: List[Dict[str, Any]] = edit_rows_raw if (ok_e and isinstance(edit_rows_raw, list)) else []

    policy = _get_posting_policy(e, default_cap=DEFAULT_CAP)
    rem_slots = int(policy.get("remaining_uploads") or 0)
    daily_cap = int(policy.get("daily_cap") or DEFAULT_CAP)

    approved: List[Dict[str, Any]] = []
    skipped: List[Dict[str, Any]] = []

    for row in rows:
        qid = int(row.get("id") or 0)
        if not qid:
            continue
        if rem_slots <= 0:
            skipped.append({"id": qid, "reason": f"daily_post_cap_reached({daily_cap})"})
            continue

        ref_dt = _parse_iso_utc(row.get("completed_at") or row.get("created_at"))
        if ref_dt is None:
            skipped.append({"id": qid, "reason": "missing_timestamp"})
            continue
        age_min = (now - ref_dt.astimezone(timezone.utc)).total_seconds() / 60.0
        if age_min < float(timeout_min):
            skipped.append({"id": qid, "reason": f"age_{round(age_min, 1)}m_lt_{timeout_min}m"})
            continue

        if not _is_strict_qa_pass(row):
            skipped.append({"id": qid, "reason": f"compliance_not_pass:{row.get('compliance_status')}"})
            continue

        _seo_obj = row.get("seo_json") if isinstance(row.get("seo_json"), dict) else {}
        _einst_s = str(row.get("edit_instructions") or "").upper()
        if bool(_seo_obj.get("is_evergreen_bank")) or "[EVERGREEN_BANK]" in _einst_s:
            skipped.append({"id": qid, "reason": "evergreen_bank_hold"})
            continue

        blocking_edit = find_blocking_edit_job(row, edit_rows)
        if blocking_edit:
            edit_id = int(blocking_edit.get("id") or 0)
            print(f"[AUTO-APPROVE] Skipping #{qid} — active/pending edit #{edit_id} exists ({blocking_edit.get('status')})", flush=True)
            skipped.append({"id": qid, "reason": f"active_edit_exists:#{edit_id}"})
            continue

        niche = str(row.get("niche") or "").strip().lower()
        is_urgent = niche in ("breaking_news", "breaking_disaster")
        slot_iso, slot_lbl = _compute_smart_slot_ist(e, exclude_qid=qid, urgent=is_urgent)

        if dry_run:
            approved.append({"id": qid, "scheduled_for": slot_iso, "slot_lbl": slot_lbl, "dry_run": True})
            rem_slots -= 1
            continue

        ok_p, _, patched, err_p = _sb_rest(
            "PATCH",
            f"episode_queue?id=eq.{qid}&status=eq.awaiting_approval",
            body={"status": "scheduled", "scheduled_for": slot_iso},
            prefer="return=representation",
            env=e,
        )
        if ok_p and isinstance(patched, list) and patched:
            topic_clean = str(row.get("topic") or f"Queue #{qid}").strip()[:110]
            _send_tg_note(
                e,
                f"✅ Auto-approved #{qid} after {timeout_min}m (QA PASS) → scheduled for {slot_lbl}\n📌 {topic_clean}",
            )
            approved.append({"id": qid, "scheduled_for": slot_iso, "slot_lbl": slot_lbl})
            rem_slots -= 1
        else:
            skipped.append({"id": qid, "reason": f"patch_skipped:{err_p or 'status_changed'}"})

    return {
        "ok": True,
        "timeout_min": timeout_min,
        "daily_cap": daily_cap,
        "approved": approved,
        "skipped": skipped,
    }


def main() -> int:
    res = run_auto_approve(dry_run=("--dry-run" in sys.argv))
    print("[AUTO-APPROVE]", json.dumps(res, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
