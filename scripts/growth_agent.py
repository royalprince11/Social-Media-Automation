"""Growth Agent — Analytics-driven niche mix & IST posting slot strategy (Phase v16).

Reads the last 14 days of `published_videos` and `episode_queue` from Supabase,
computes average views/engagement by niche and best IST posting hours, and saves
a compact strategy summary into `system_settings.growth_strategy_state`.

Default first-30-day mix (until real data shows a clear 3x+ winner):
  - 2 high-pull slots (top performing niche e.g. `cricket_sports` + explainer `india_stories`/`tech_ai`/`science_mystery`)
  - 1 trend/news slot (`breaking_news`/`india_geopolitics`/`finance_business`)
  - Default IST slots: ["09:00", "13:30", "19:30"]
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import httpx

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from boardroom_engine.brains import load_env  # noqa: E402
from boardroom_engine.cloud_sync import _sb_cfg  # noqa: E402

IST_TZ = timezone(timedelta(hours=5, minutes=30))
STRATEGY_KEY = "growth_strategy_state"
DEFAULT_SLOTS_IST: List[str] = ["09:00", "13:30", "19:30"]
DEFAULT_HIGH_PULL_POOL: Tuple[str, ...] = ("cricket_sports", "india_stories", "tech_ai", "science_mystery")
DEFAULT_NEWS_POOL: Tuple[str, ...] = ("breaking_news", "india_geopolitics", "finance_business")
MIN_SAMPLE_PER_NICHE = 3
WINNER_MULTIPLIER = 3.0


def _parse_iso_utc(raw: Any) -> Optional[datetime]:
    s = str(raw or "").strip()
    if not s:
        return None
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(s)
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except Exception:
        return None


def _sb_get(path_q: str, env: Dict[str, str]) -> Tuple[bool, Any]:
    url, key = _sb_cfg(env)
    if not (url and key):
        return False, []
    try:
        r = httpx.get(
            f"{url}/rest/v1/{path_q.lstrip('/')}",
            headers={"apikey": key, "Authorization": f"Bearer {key}"},
            timeout=15.0,
        )
        if 200 <= r.status_code < 300:
            return True, r.json()
    except Exception:
        pass
    return False, []


def _sb_upsert_setting(key_name: str, val: Dict[str, Any], env: Dict[str, str]) -> bool:
    url, key = _sb_cfg(env)
    if not (url and key):
        return False
    try:
        r = httpx.post(
            f"{url}/rest/v1/system_settings?on_conflict=key",
            headers={
                "apikey": key,
                "Authorization": f"Bearer {key}",
                "Content-Type": "application/json",
                "Prefer": "resolution=merge-duplicates",
            },
            json={"key": key_name, "value_json": val},
            timeout=15.0,
        )
        return 200 <= r.status_code < 300
    except Exception:
        return False


def compute_growth_strategy(
    published_videos: Sequence[Dict[str, Any]],
    queue_rows: Sequence[Dict[str, Any]],
    *,
    now_utc: Optional[datetime] = None,
    lookback_days: int = 14,
) -> Dict[str, Any]:
    """Pure strategy computation from `published_videos` + `episode_queue`."""
    now = now_utc or datetime.now(timezone.utc)
    cutoff = now - timedelta(days=max(1, int(lookback_days)))

    qid_to_niche: Dict[int, str] = {}
    for q in (queue_rows or []):
        if not isinstance(q, dict):
            continue
        try:
            qid = int(q.get("id") or 0)
        except Exception:
            qid = 0
        niche = str(q.get("niche") or "").strip().lower()
        if qid and niche:
            qid_to_niche[qid] = niche

    niche_buckets: Dict[str, Dict[str, float]] = {}
    hour_buckets: Dict[int, Dict[str, float]] = {}
    sample_videos = 0

    for v in (published_videos or []):
        if not isinstance(v, dict):
            continue
        pub_dt = _parse_iso_utc(v.get("published_at"))
        if pub_dt and pub_dt.astimezone(timezone.utc) < cutoff:
            continue
        views = max(0, int(v.get("views") or 0))
        eng = float(v.get("engagement_rate") or 0.0)
        qid = int(v.get("queue_id") or 0) if str(v.get("queue_id") or "").isdigit() else 0
        niche = str(v.get("niche") or qid_to_niche.get(qid) or "unknown").strip().lower() or "unknown"

        nb = niche_buckets.setdefault(niche, {"count": 0.0, "total_views": 0.0, "total_eng": 0.0})
        nb["count"] += 1.0
        nb["total_views"] += float(views)
        nb["total_eng"] += eng
        sample_videos += 1

        if pub_dt:
            h_ist = pub_dt.astimezone(IST_TZ).hour
            hb = hour_buckets.setdefault(h_ist, {"count": 0.0, "total_views": 0.0})
            hb["count"] += 1.0
            hb["total_views"] += float(views)

    avg_views_by_niche: Dict[str, Dict[str, Any]] = {}
    for nk, st in sorted(niche_buckets.items()):
        cnt = int(st["count"])
        avg_views_by_niche[nk] = {
            "count": cnt,
            "total_views": int(st["total_views"]),
            "avg_views": round(st["total_views"] / float(max(1, cnt)), 1),
            "avg_engagement": round(st["total_eng"] / float(max(1, cnt)), 2),
        }

    ranked_niches = sorted(
        [(nk, info) for nk, info in avg_views_by_niche.items() if nk != "unknown"],
        key=lambda kv: (kv[1]["avg_views"], kv[1]["avg_engagement"]),
        reverse=True,
    )

    best_ist_hours: List[Dict[str, Any]] = []
    for h_ist, st in hour_buckets.items():
        cnt = int(st["count"])
        best_ist_hours.append({
            "hour_ist": int(h_ist),
            "label_ist": f"{int(h_ist):02d}:00",
            "count": cnt,
            "avg_views": round(st["total_views"] / float(max(1, cnt)), 1),
        })
    best_ist_hours.sort(key=lambda x: (x["avg_views"], x["count"]), reverse=True)

    # Dynamic shift ONLY when real data shows a clear 3x+ winner with sufficient sample
    shift_reason = "default_first_30d_mix"
    recommended_slots_ist = list(DEFAULT_SLOTS_IST)
    qualified = [(nk, info) for nk, info in ranked_niches if info["count"] >= MIN_SAMPLE_PER_NICHE and info["avg_views"] > 0]
    top_high_pull = "cricket_sports"
    second_high_pull = "india_stories"
    trend_slot = "breaking_news"

    if len(qualified) >= 2:
        top_n, top_i = qualified[0]
        runner_n, runner_i = qualified[1]
        baseline = max(1.0, float(runner_i["avg_views"]))
        if float(top_i["avg_views"]) >= WINNER_MULTIPLIER * baseline:
            top_high_pull = top_n
            second_high_pull = runner_n if runner_n not in DEFAULT_NEWS_POOL else "tech_ai"
            shift_reason = f"dynamic_winner:{top_n}_{round(float(top_i['avg_views']) / baseline, 2)}x"
            qualified_hours = [h for h in best_ist_hours if h["count"] >= 2 and h["avg_views"] > 0]
            if len(qualified_hours) >= 2 and qualified_hours[0]["avg_views"] >= WINNER_MULTIPLIER * qualified_hours[-1]["avg_views"]:
                win_h = qualified_hours[0]["hour_ist"]
                win_lbl = f"{win_h:02d}:00"
                recommended_slots_ist = [win_lbl] + [s for s in DEFAULT_SLOTS_IST if s != win_lbl][:2]
                recommended_slots_ist.sort()
    elif ranked_niches:
        top_cand = ranked_niches[0][0]
        if top_cand in DEFAULT_HIGH_PULL_POOL:
            top_high_pull = top_cand
            second_high_pull = next((x for x in DEFAULT_HIGH_PULL_POOL if x != top_cand), "tech_ai")

    daily_mix = [
        {"slot": recommended_slots_ist[0], "bucket": "high_pull", "niche_priority": [top_high_pull, "tech_ai", "science_mystery"]},
        {"slot": recommended_slots_ist[1], "bucket": "high_pull", "niche_priority": [second_high_pull, "india_stories", "tech_ai"]},
        {"slot": recommended_slots_ist[2], "bucket": "trend_news", "niche_priority": [trend_slot, "india_geopolitics", "finance_business"]},
    ]

    return {
        "updated_at_utc": now.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "lookback_days": int(lookback_days),
        "sample_videos": sample_videos,
        "shift_reason": shift_reason,
        "recommended_slots_ist": recommended_slots_ist,
        "daily_mix": daily_mix,
        "avg_views_by_niche": avg_views_by_niche,
        "best_ist_hours": best_ist_hours[:6],
    }


def run_growth_analysis(env: Optional[Dict[str, str]] = None, *, dry_run: bool = False) -> Dict[str, Any]:
    """Fetch last 14 days from Supabase, compute growth strategy, and save into `system_settings`."""
    e = env if env is not None else load_env()
    cutoff_iso = (datetime.now(timezone.utc) - timedelta(days=14)).strftime("%Y-%m-%dT%H:%M:%SZ")
    ok_v, vids = _sb_get(
        f"published_videos?published_at=gte.{cutoff_iso}&select=id,queue_id,platform,views,likes,comments_count,engagement_rate,published_at,privacy_status&order=published_at.desc&limit=100",
        e,
    )
    ok_q, qrows = _sb_get(
        f"episode_queue?created_at=gte.{cutoff_iso}&select=id,niche,status,topic,created_at&order=id.desc&limit=120",
        e,
    )
    strategy = compute_growth_strategy(
        vids if (ok_v and isinstance(vids, list)) else [],
        qrows if (ok_q and isinstance(qrows, list)) else [],
    )
    saved = False
    if not dry_run:
        saved = _sb_upsert_setting(STRATEGY_KEY, strategy, e)
    return {"ok": True, "saved": saved, "strategy": strategy}


def main() -> int:
    ap = argparse.ArgumentParser(description="Growth Agent — 14-day niche/hour analytics & daily mix strategy")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    res = run_growth_analysis(dry_run=args.dry_run)
    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
