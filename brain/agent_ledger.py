"""
Shorts Empire V15.1 — Live 12-Agent Activity Ledger
Persists real timestamped actions of all 12 autonomous agents to Supabase Storage
(`shorts-vault/_state/agent_activity_feed.json`) so the Studio UI War Room displays
exact, transparent, real-time work logs (zero fake static counts).
"""
from __future__ import annotations

import json
import os
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import httpx

IST = timezone(timedelta(hours=5, minutes=30))
ROOT = Path(__file__).resolve().parent.parent

AGENT_CATALOG: List[Dict[str, str]] = [
    {"id": "A01", "name": "Radar & Trend Scout", "role": "Scans 25+ global/Indian RSS & HN feeds hourly"},
    {"id": "A02", "name": "Niche Strategist", "role": "Picks viral no-repeat angles per niche"},
    {"id": "A03", "name": "Media & Clip Harvester", "role": "Harvests fresh HD clips & photos into Vault"},
    {"id": "A04", "name": "Vision & Watermark Gate", "role": "Rejects mismatched, talking-head & watermarked media"},
    {"id": "A05", "name": "Hook & Script Director", "role": "Writes retention-engineered Hinglish scripts"},
    {"id": "A06", "name": "Stage-2 Fact Critic", "role": "Audits dates, numbers, acronyms & complete endings"},
    {"id": "A07", "name": "Google Neural Voice", "role": "Synthesizes crisp Devanagari Indian male audio"},
    {"id": "A08", "name": "Plot-God Cinema Editor", "role": "Composes SVG charts, 3D motion & bouncy captions"},
    {"id": "A09", "name": "SuperAgent Visual QA", "role": "Checks every beat frame & auto-heals weak visuals"},
    {"id": "A10", "name": "Autopilot Dispatcher", "role": "Auto-triggers due Story Packs & drains render queue"},
    {"id": "A11", "name": "Self-Learning Trainer", "role": "Extracts winning rules & updates niche brains"},
    {"id": "A12", "name": "Growth & Health Monitor", "role": "Syncs YT/IG views, Part-2 triggers & API health"},
]
AGENT_MAP = {a["id"]: a for a in AGENT_CATALOG}


def _ist_str() -> str:
    return datetime.now(IST).strftime("%d %b %Y, %I:%M %p IST")


def _sb_cfg() -> tuple[str, str]:
    url = (os.getenv("SUPABASE_URL") or "").strip().rstrip("/")
    key = (os.getenv("SUPABASE_SERVICE_ROLE_KEY") or os.getenv("SUPABASE_KEY") or "").strip()
    return url, key


def _default_state() -> Dict[str, Any]:
    agents = {}
    for a in AGENT_CATALOG:
        agents[a["id"]] = {
            "id": a["id"],
            "name": a["name"],
            "role": a["role"],
            "status": "idle",
            "last_run_ist": "",
            "last_niche": "all",
            "last_summary": "Waiting for next hourly/render cycle...",
            "runs_count": 0,
            "metrics": {},
        }
    return {"version": "v15.1", "updated_at": _ist_str(), "last_hourly_cycle_ist": "", "agents": agents, "events": []}


def load_agent_feed() -> Dict[str, Any]:
    base = _default_state()
    sb_url, sb_key = _sb_cfg()
    if sb_url and sb_key:
        try:
            r = httpx.get(
                f"{sb_url}/storage/v1/object/shorts-vault/_state/agent_activity_feed.json",
                headers={"apikey": sb_key, "Authorization": f"Bearer {sb_key}"},
                timeout=8.0,
            )
            if r.status_code == 200:
                data = r.json()
                if isinstance(data, dict):
                    merged_agents = dict(base["agents"])
                    for aid, ainfo in (data.get("agents") or {}).items():
                        if aid in merged_agents and isinstance(ainfo, dict):
                            merged_agents[aid] = {**merged_agents[aid], **ainfo}
                    base["agents"] = merged_agents
                    base["events"] = list(data.get("events") or [])[:80]
                    base["last_hourly_cycle_ist"] = str(data.get("last_hourly_cycle_ist") or "")
                    base["updated_at"] = str(data.get("updated_at") or base["updated_at"])
        except Exception:
            pass
    return base


def record_agent_event(
    agent_id: str,
    summary: str,
    status: str = "ok",
    niche: str = "all",
    metrics: Optional[Dict[str, Any]] = None,
    mark_hourly: bool = False,
) -> bool:
    """Fail-safe persistent logger for any of the 12 agents."""
    try:
        aid = str(agent_id or "A01").upper()
        meta = AGENT_MAP.get(aid, {"id": aid, "name": aid, "role": "Autonomous Agent"})
        now_ist = _ist_str()
        state = load_agent_feed()
        cur = state["agents"].get(aid, {"id": aid, "name": meta["name"], "role": meta["role"], "runs_count": 0})
        cur.update({
            "id": aid,
            "name": meta["name"],
            "role": meta["role"],
            "status": status,
            "last_run_ist": now_ist,
            "last_niche": niche,
            "last_summary": str(summary or "")[:240],
            "runs_count": int(cur.get("runs_count") or 0) + 1,
            "metrics": metrics or {},
        })
        state["agents"][aid] = cur
        ev = {
            "ts_ist": now_ist,
            "ts_unix": int(time.time()),
            "agent_id": aid,
            "agent_name": meta["name"],
            "niche": niche,
            "status": status,
            "summary": str(summary or "")[:240],
            "metrics": metrics or {},
        }
        state["events"] = ([ev] + list(state.get("events") or []))[:75]
        state["updated_at"] = now_ist
        if mark_hourly:
            state["last_hourly_cycle_ist"] = now_ist

        # Local mirror (best effort)
        try:
            loc = ROOT / "data" / "agent_activity_feed.json"
            loc.parent.mkdir(parents=True, exist_ok=True)
            loc.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass

        sb_url, sb_key = _sb_cfg()
        if not (sb_url and sb_key):
            return False
        raw = json.dumps(state, ensure_ascii=False).encode("utf-8")
        hdrs = {
            "apikey": sb_key,
            "Authorization": f"Bearer {sb_key}",
            "Content-Type": "application/json",
            "x-upsert": "true",
        }
        r = httpx.post(
            f"{sb_url}/storage/v1/object/shorts-vault/_state/agent_activity_feed.json",
            headers=hdrs,
            content=raw,
            timeout=10.0,
        )
        return r.status_code in (200, 201)
    except Exception as exc:
        print(f"[AgentLedger WARN] {exc}")
        return False
