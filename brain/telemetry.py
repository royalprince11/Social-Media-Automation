"""
Live Pipeline Telemetry Tracker ("Exact Kab Kya Ho Ra Hai"):
Tracks exact phase/step transitions, IST timestamps, trigger source, fallbacks used,
rolling logs, and syncs live to Supabase Storage (`_state/live_telemetry.json`),
`pipeline_runs` (when table exists), `studio_jobs` (`status` + `error_message`),
and local `brain_data/live_telemetry.json`.
"""
from __future__ import annotations

import json
import os
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import httpx

ROOT = Path(__file__).resolve().parents[1]
LOCAL_TELEMETRY_PATH = ROOT / "brain_data" / "live_telemetry.json"
IST = timezone(timedelta(hours=5, minutes=30))

PIPELINE_PHASES = [
    ("radar_scan", "Radar Scan"),
    ("playbook_training", "Playbook Training"),
    ("research", "Live Research"),
    ("script_critic", "Script & Critic"),
    ("voice_tts", "Voiceover TTS"),
    ("visuals_gate", "Visuals & VisionGate"),
    ("remotion_render", "Remotion 9:16 Render"),
    ("supabase_sync", "Supabase Sync"),
    ("schedule_publish", "Approval / Schedule / Publish"),
]


def ist_iso() -> str:
    return datetime.now(IST).isoformat(timespec="seconds")


def ist_clock() -> str:
    return datetime.now(IST).strftime("%I:%M:%S %p IST")


class LiveTelemetryTracker:
    def __init__(
        self,
        *,
        action: str = "auto_render",
        niche: str = "",
        topic: str = "",
        style: str = "auto",
        trigger_source: str = "cli",
        job_id: str = "",
        github_run_id: str = "",
    ):
        self.sb_url = (os.getenv("SUPABASE_URL") or "").strip().rstrip("/")
        self.sb_key = ((os.getenv("SUPABASE_SERVICE_ROLE_KEY") or "").strip() or (os.getenv("SUPABASE_KEY") or "").strip())
        self.run_id = job_id or f"run_{datetime.now(IST).strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}"
        self.job_id = str(job_id or "").strip()
        self.github_run_id = str(github_run_id or os.getenv("GITHUB_RUN_NUMBER") or os.getenv("GITHUB_RUN_ID") or "").strip()

        now = ist_iso()
        self.state: Dict[str, Any] = {
            "run_id": self.run_id,
            "job_id": self.job_id,
            "github_run_id": self.github_run_id,
            "trigger_source": trigger_source,
            "action": action,
            "niche": niche,
            "topic": topic,
            "style": style,
            "status": "running",
            "current_phase": PIPELINE_PHASES[0][0],
            "current_step": "Initializing pipeline...",
            "started_at_ist": now,
            "updated_at_ist": now,
            "finished_at_ist": "",
            "fallbacks_used": [],
            "phases": {
                k: {"label": lbl, "status": "pending", "detail": "", "at_ist": ""}
                for k, lbl in PIPELINE_PHASES
            },
            "outputs": {},
            "error_message": "",
            "logs": [],
        }
        self._flush()

    def log(self, message: str) -> None:
        line = f"[{ist_clock()}] {message}"
        logs = self.state.setdefault("logs", [])
        logs.append(line)
        if len(logs) > 45:
            del logs[: len(logs) - 45]

    def note_fallback(self, reason: str) -> None:
        r = str(reason or "").strip()
        if r and r not in self.state["fallbacks_used"]:
            self.state["fallbacks_used"].append(r)

    def set_phase(
        self,
        phase_key: str,
        step_msg: str,
        status: str = "running",
        *,
        topic: str = "",
        style: str = "",
        fallback: str = "",
        extra: Optional[Dict[str, Any]] = None,
    ) -> None:
        now = ist_iso()
        if topic:
            self.state["topic"] = topic
        if style:
            self.state["style"] = style
        if fallback:
            self.note_fallback(fallback)
        if isinstance(extra, dict):
            self.state["outputs"].update(extra)

        order = [k for k, _ in PIPELINE_PHASES]
        if phase_key in self.state["phases"]:
            if status == "running" and phase_key in order:
                pos = order.index(phase_key)
                for prev_k in order[:pos]:
                    if self.state["phases"][prev_k]["status"] == "running":
                        self.state["phases"][prev_k]["status"] = "completed"
                        self.state["phases"][prev_k]["at_ist"] = self.state["phases"][prev_k]["at_ist"] or now
            self.state["phases"][phase_key]["status"] = status
            self.state["phases"][phase_key]["detail"] = step_msg[:180]
            self.state["phases"][phase_key]["at_ist"] = now

        self.state["current_phase"] = phase_key
        self.state["current_step"] = step_msg[:220]
        self.state["updated_at_ist"] = now
        self.log(f"{phase_key}: {step_msg[:160]}")
        self._flush()

    def finish(
        self,
        ok: bool,
        *,
        summary: str = "",
        error_message: str = "",
        outputs: Optional[Dict[str, Any]] = None,
    ) -> None:
        now = ist_iso()
        if isinstance(outputs, dict):
            self.state["outputs"].update(outputs)
        self.state["status"] = "completed" if ok else "failed"
        self.state["finished_at_ist"] = now
        self.state["updated_at_ist"] = now
        cur = self.state.get("current_phase")
        if ok:
            if cur in self.state["phases"]:
                self.state["phases"][cur]["status"] = "completed"
                self.state["phases"][cur]["at_ist"] = now
            self.state["current_step"] = summary or "Completed cleanly"
            self.log(f"DONE: {self.state['current_step']}")
        else:
            err = str(error_message or summary or "Pipeline failed")[:450]
            self.state["error_message"] = err
            self.state["current_step"] = f"Failed at {cur}: {err[:160]}"
            if cur in self.state["phases"]:
                self.state["phases"][cur]["status"] = "failed"
                self.state["phases"][cur]["detail"] = err[:180]
                self.state["phases"][cur]["at_ist"] = now
            self.log(f"FAILED ({cur}): {err[:200]}")
        self._flush()

    def _flush(self) -> None:
        LOCAL_TELEMETRY_PATH.parent.mkdir(parents=True, exist_ok=True)
        existing_runs: List[Dict[str, Any]] = []
        if LOCAL_TELEMETRY_PATH.is_file():
            try:
                old = json.loads(LOCAL_TELEMETRY_PATH.read_text(encoding="utf-8"))
                existing_runs = [r for r in (old.get("runs") or []) if isinstance(r, dict) and r.get("run_id") != self.run_id]
            except Exception:
                existing_runs = []

        creds = None
        creds_by_cat: Dict[str, Any] = {}
        try:
            from brain.studio_config import check_platform_credentials, load_studio_settings

            c = check_platform_credentials(self.state.get("niche") or "")
            creds = {
                "youtube": {"configured": bool((c.get("youtube") or {}).get("configured")), "scope": (c.get("youtube") or {}).get("scope", "none")},
                "instagram": {"configured": bool((c.get("instagram") or {}).get("configured")), "scope": (c.get("instagram") or {}).get("scope", "none")},
            }
            cats = load_studio_settings().get("categories") or {}
            for slug in cats.keys():
                cc = check_platform_credentials(slug)
                creds_by_cat[slug] = {
                    "youtube": {"configured": bool((cc.get("youtube") or {}).get("configured")), "scope": (cc.get("youtube") or {}).get("scope", "none")},
                    "instagram": {"configured": bool((cc.get("instagram") or {}).get("configured")), "scope": (cc.get("instagram") or {}).get("scope", "none")},
                }
            self.state["credentials"] = creds
            self.state["credentials_by_category"] = creds_by_cat
        except Exception:
            creds = None

        bundle = {
            "updated_at_ist": self.state["updated_at_ist"],
            "active_run": self.state if self.state["status"] == "running" else None,
            "latest_run": self.state,
            "credentials": creds,
            "credentials_by_category": creds_by_cat,
            "runs": ([self.state] + existing_runs)[:25],
        }
        LOCAL_TELEMETRY_PATH.write_text(json.dumps(bundle, ensure_ascii=False, indent=2), encoding="utf-8")

        if not (self.sb_url and self.sb_key):
            return

        # Keep recent cloud runs cleanly merged without clobbering parallel cloud entries
        try:
            with httpx.Client(timeout=10.0) as client:
                gr = client.get(f"{self.sb_url}/storage/v1/object/public/shorts-vault/_state/live_telemetry.json")
                if gr.status_code == 200 and isinstance(gr.json(), dict):
                    cloud_runs = [
                        r for r in (gr.json().get("runs") or [])
                        if isinstance(r, dict) and r.get("run_id") != self.run_id
                    ]
                    if len(cloud_runs) > len(existing_runs):
                        bundle["runs"] = ([self.state] + cloud_runs)[:25]
                st_headers = {
                    "apikey": self.sb_key,
                    "Authorization": f"Bearer {self.sb_key}",
                    "Content-Type": "application/json",
                    "x-upsert": "true",
                }
                client.post(
                    f"{self.sb_url}/storage/v1/object/shorts-vault/_state/live_telemetry.json",
                    headers=st_headers,
                    content=json.dumps(bundle, ensure_ascii=False).encode("utf-8"),
                )

                # Update studio_jobs when triggered with a job_id
                if self.job_id:
                    rest_h = {"apikey": self.sb_key, "Content-Type": "application/json"}
                    if self.sb_key.startswith("eyJ"):
                        rest_h["Authorization"] = f"Bearer {self.sb_key}"
                    job_patch: Dict[str, Any] = {
                        "status": "running" if self.state["status"] == "running" else self.state["status"],
                        "updated_at": datetime.now(timezone.utc).isoformat(),
                    }
                    if self.github_run_id:
                        job_patch["github_run_id"] = self.github_run_id
                    if self.state["status"] == "failed":
                        job_patch["error_message"] = self.state.get("error_message", "")[:480]
                    elif self.state["status"] == "completed":
                        job_patch["error_message"] = ""
                    else:
                        job_patch["error_message"] = f"[{self.state['current_phase']}] {self.state['current_step']}"[:220]
                    client.patch(
                        f"{self.sb_url}/rest/v1/studio_jobs?id=eq.{self.job_id}",
                        headers=rest_h,
                        json=job_patch,
                    )

                # Optionally upsert into pipeline_runs if SQL migration was applied
                pr_headers = {"apikey": self.sb_key, "Content-Type": "application/json", "Prefer": "resolution=merge-duplicates,return=minimal"}
                if self.sb_key.startswith("eyJ"):
                    pr_headers["Authorization"] = f"Bearer {self.sb_key}"
                client.post(
                    f"{self.sb_url}/rest/v1/pipeline_runs?on_conflict=run_id",
                    headers=pr_headers,
                    json=[{
                        "run_id": self.run_id,
                        "job_id": self.job_id or None,
                        "github_run_id": self.github_run_id,
                        "trigger_source": self.state["trigger_source"],
                        "action": self.state["action"],
                        "niche": self.state["niche"],
                        "topic": self.state["topic"],
                        "style": self.state["style"],
                        "status": self.state["status"],
                        "current_phase": self.state["current_phase"],
                        "current_step": self.state["current_step"],
                        "payload_json": self.state,
                        "updated_at": datetime.now(timezone.utc).isoformat(),
                    }],
                )
        except Exception:
            pass
