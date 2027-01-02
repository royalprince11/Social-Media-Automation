"""7-Agent Orchestrator & Live-Edited Telegram Progress Card (Phase v16).

Tracks 7 specialist roles per job with zero heavy dependencies:
  Super Brain -> Growth Agent -> Scout Agent -> Script Director ->
  Visual Producer -> Audio Engineer -> Boss QA & Publisher

- Maintains ONE live-edited Telegram message per job (`sendMessage` on start,
  `editMessageText` on updates; persists `progress_msg_id` in `episode_queue.seo_json`
  with `_state/progress_msgs.json` local fallback).
- Mirrors every transition into `pipeline_events`.
- Enforces quiet hours `23:00–06:00 IST` (`disable_notification=true` on edits,
  suppresses noisy pings, sends 1 quiet completion summary with Vault link).
"""
from __future__ import annotations

import json
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

import httpx

ROOT_DIR = Path(__file__).resolve().parent.parent
LOCAL_PROGRESS_FILE = ROOT_DIR / "_state" / "progress_msgs.json"
IST_TZ = timezone(timedelta(hours=5, minutes=30))

AGENTS: List[str] = [
    "Super Brain",
    "Growth Agent",
    "Scout Agent",
    "Script Director",
    "Visual Producer",
    "Audio Engineer",
    "Boss QA & Publisher",
]

_SHORT_LABELS: Dict[str, str] = {
    "Super Brain": "Brain",
    "Growth Agent": "Growth",
    "Scout Agent": "Scout",
    "Script Director": "Script",
    "Visual Producer": "Visual Producer",
    "Audio Engineer": "Audio",
    "Boss QA & Publisher": "QA",
}

_STATUS_ICON: Dict[str, str] = {
    "pending": "⏳",
    "active": "🔄",
    "done": "✅",
    "failed": "❌",
}


def is_quiet_hours_ist(now_utc: Optional[datetime] = None) -> bool:
    """True during 23:00–06:00 IST."""
    dt_ist = (now_utc or datetime.now(timezone.utc)).astimezone(IST_TZ)
    return dt_ist.hour >= 23 or dt_ist.hour < 6


def format_vault_link(vault_channel_id: str, vault_msg_id: Any) -> str:
    cid = str(vault_channel_id or "").strip()
    try:
        mid = int(vault_msg_id or 0)
    except Exception:
        mid = 0
    if cid.startswith("-100") and mid > 0:
        return f"https://t.me/c/{cid[4:]}/{mid}"
    return ""


def _load_local_msg_map() -> Dict[str, int]:
    if not LOCAL_PROGRESS_FILE.is_file():
        return {}
    try:
        d = json.loads(LOCAL_PROGRESS_FILE.read_text(encoding="utf-8"))
        return {str(k): int(v) for k, v in d.items()} if isinstance(d, dict) else {}
    except Exception:
        return {}


def _save_local_msg_id(queue_id: int, msg_id: int) -> None:
    try:
        LOCAL_PROGRESS_FILE.parent.mkdir(parents=True, exist_ok=True)
        mp = _load_local_msg_map()
        mp[str(int(queue_id))] = int(msg_id)
        # Keep only newest 60 entries
        if len(mp) > 60:
            keys = sorted(mp.keys(), key=lambda x: int(x) if x.isdigit() else 0)[-60:]
            mp = {k: mp[k] for k in keys}
        LOCAL_PROGRESS_FILE.write_text(json.dumps(mp, indent=2), encoding="utf-8")
    except Exception:
        pass


class AgentOrchestrator:
    """Stateful 7-agent pipeline tracker with single live-edited Telegram message."""

    def __init__(
        self,
        queue_id: int,
        topic: str,
        env: Dict[str, str],
        *,
        job_id: str = "",
        format_id: str = "format_b",
        emit_fn: Optional[Callable[..., Any]] = None,
        persist_fn: Optional[Callable[[int, Dict[str, Any], Dict[str, str]], bool]] = None,
        now_fn: Optional[Callable[[], datetime]] = None,
    ) -> None:
        self.queue_id = int(queue_id)
        self.topic = str(topic or f"Queue #{queue_id}").strip()[:110]
        self.env = env or {}
        self.job_id = str(job_id or "")
        self.format_id = str(format_id or "format_b")
        self._emit_fn = emit_fn
        self._persist_fn = persist_fn
        self._now_fn = now_fn or (lambda: datetime.now(timezone.utc))
        self.started_mono = time.monotonic()
        self.progress_msg_id: int = 0
        self.states: Dict[str, Dict[str, Any]] = {
            name: {"status": "pending", "started_mono": None, "elapsed_min": 0, "detail": ""}
            for name in AGENTS
        }

    def _tg_creds(self) -> tuple[str, str]:
        return (
            str(self.env.get("TELEGRAM_BOT_TOKEN") or "").strip(),
            str(self.env.get("TELEGRAM_CHAT_ID") or "").strip(),
        )

    def render_text(self) -> str:
        parts: List[str] = []
        for name in AGENTS:
            st = self.states[name]
            icon = _STATUS_ICON.get(st["status"], "⏳")
            lbl = _SHORT_LABELS.get(name, name)
            if st["status"] in ("done", "active", "failed"):
                mins = int(st.get("elapsed_min") or 0)
                if st["status"] == "active" and st.get("started_mono") is not None:
                    mins = max(mins, int((time.monotonic() - float(st["started_mono"])) // 60))
                seg = f"{icon} {lbl} ({mins}m)"
            else:
                seg = f"{icon} {lbl}"
            if st.get("detail") and st["status"] in ("active", "failed"):
                seg += f" [{str(st['detail'])[:36]}]"
            parts.append(seg)
        quiet_tag = " 🌙" if is_quiet_hours_ist(self._now_fn()) else ""
        return (
            f"🎬 #{self.queue_id} [{self.format_id}]{quiet_tag}\n"
            f"{self.topic}\n"
            + " → ".join(parts)
        )[:3800]

    def _emit_event(self, stage: str, progress_pct: int, agent_name: str, detail: str, elapsed_min: int) -> None:
        msg = f"[{agent_name}] ({elapsed_min}m) {detail}".strip()[:240]
        try:
            if self._emit_fn is not None:
                self._emit_fn(self.queue_id, stage, int(progress_pct), msg, job_id=self.job_id, env=self.env)
            else:
                from studio_v14.telemetry import emit_event
                emit_event(self.queue_id, stage, int(progress_pct), msg, job_id=self.job_id, env=self.env)
        except Exception:
            pass

    def _persist_msg_id(self, msg_id: int) -> None:
        _save_local_msg_id(self.queue_id, msg_id)
        try:
            if self._persist_fn is not None:
                self._persist_fn(self.queue_id, {"progress_msg_id": int(msg_id)}, self.env)
            else:
                from scripts.social_sync import persist_review_metadata
                persist_review_metadata(self.queue_id, {"progress_msg_id": int(msg_id)}, env=self.env)
        except Exception:
            pass

    def start(self, *, stage: str = "coding_tsx", progress_pct: int = 5) -> int:
        """Mark Super Brain active and create the single live-edited Telegram progress card."""
        self.states["Super Brain"]["status"] = "active"
        self.states["Super Brain"]["started_mono"] = time.monotonic()
        self._emit_event(stage, progress_pct, "Super Brain", f"Started {self.format_id}", 0)

        tok, cid = self._tg_creds()
        if not (tok and cid):
            return 0
        try:
            r = httpx.post(
                f"https://api.telegram.org/bot{tok}/sendMessage",
                json={
                    "chat_id": cid,
                    "text": self.render_text(),
                    "disable_web_page_preview": True,
                    "disable_notification": is_quiet_hours_ist(self._now_fn()),
                },
                timeout=15.0,
            )
            if r.status_code == 200 and (r.json() or {}).get("ok"):
                mid = int(((r.json().get("result") or {}).get("message_id") or 0))
                if mid > 0:
                    self.progress_msg_id = mid
                    self._persist_msg_id(mid)
                return mid
        except Exception:
            pass
        return 0

    def transition(
        self,
        agent_name: str,
        status: str,
        *,
        detail: str = "",
        stage: str = "coding_tsx",
        progress_pct: int = 0,
    ) -> bool:
        """Update agent status, mirror to `pipeline_events`, and edit the live Telegram card."""
        if agent_name not in self.states:
            return False
        st = self.states[agent_name]
        now_m = time.monotonic()
        if status == "active" and st.get("started_mono") is None:
            st["started_mono"] = now_m
        elif status in ("done", "failed") and st.get("started_mono") is not None:
            st["elapsed_min"] = max(0, int((now_m - float(st["started_mono"])) // 60))
        st["status"] = status
        st["detail"] = str(detail or "").strip()[:60]
        elapsed = int(st.get("elapsed_min") or 0)
        if status == "active" and st.get("started_mono") is not None:
            elapsed = max(0, int((now_m - float(st["started_mono"])) // 60))

        self._emit_event(stage, progress_pct, agent_name, st["detail"] or status, elapsed)

        tok, cid = self._tg_creds()
        if not (tok and cid):
            return False
        text = self.render_text()
        try:
            if not self.progress_msg_id:
                cached = _load_local_msg_map().get(str(self.queue_id), 0)
                if cached:
                    self.progress_msg_id = cached
            if self.progress_msg_id:
                r = httpx.post(
                    f"https://api.telegram.org/bot{tok}/editMessageText",
                    json={
                        "chat_id": cid,
                        "message_id": int(self.progress_msg_id),
                        "text": text,
                        "disable_web_page_preview": True,
                    },
                    timeout=15.0,
                )
                return r.status_code == 200 and bool((r.json() or {}).get("ok"))
            r = httpx.post(
                f"https://api.telegram.org/bot{tok}/sendMessage",
                json={
                    "chat_id": cid,
                    "text": text,
                    "disable_web_page_preview": True,
                    "disable_notification": True,
                },
                timeout=15.0,
            )
            if r.status_code == 200 and (r.json() or {}).get("ok"):
                self.progress_msg_id = int(((r.json().get("result") or {}).get("message_id") or 0))
                if self.progress_msg_id:
                    self._persist_msg_id(self.progress_msg_id)
                return True
        except Exception:
            pass
        return False

    def send_quiet_completion_summary(
        self,
        *,
        status_label: str = "DONE",
        vault_channel_id: str = "",
        vault_msg_id: Any = 0,
    ) -> bool:
        """Send a single quiet 1-line completion summary (with clickable t.me/c/... Vault link if available)."""
        tok, cid = self._tg_creds()
        if not (tok and cid):
            return False
        total_min = max(0, int((time.monotonic() - self.started_mono) // 60))
        vlink = format_vault_link(vault_channel_id, vault_msg_id)
        line = f"🌙 #{self.queue_id} [{status_label}] ({total_min}m) {self.topic[:75]}"
        if vlink:
            line += f" | Vault: {vlink}"
        try:
            r = httpx.post(
                f"https://api.telegram.org/bot{tok}/sendMessage",
                json={
                    "chat_id": cid,
                    "text": line,
                    "disable_web_page_preview": True,
                    "disable_notification": True,
                },
                timeout=15.0,
            )
            return r.status_code == 200 and bool((r.json() or {}).get("ok"))
        except Exception:
            return False
