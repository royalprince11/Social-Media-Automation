"""Local Antigravity Hybrid Worker (Phase 3A — Full v15 Bespoke Mode).

Polls Supabase `episode_queue` (default every 120s, or `--once` for Windows Task Scheduler
wake runs) and dispatches BOTH `create` and `edit_episode` jobs to:
  C:\\Users\\Prince\\.gemini\\antigravity\\bin\\agentapi.bat new-conversation --model=pro

Safety guarantees:
- Respects `system_settings.automation_paused` kill-switch & `runner_preference` (`auto`/`local`).
- Single-job PID-aware lock file prevents two episodes colliding on Root.tsx or RAM.
- 3-minute background heartbeat daemon (`stale_minutes=40` dead-letter capped at retry_count<=2).
- Emits live progress events to Supabase `pipeline_events`.
- Writes UTF-8 prompt file & passes a clean single-line arg to avoid Windows .bat quoting bugs.
- ZERO getUpdates polling (Cloudflare webhook owns Telegram updates).
"""
from __future__ import annotations

import argparse
import ctypes
import json
import os
import re
import shutil
import socket
import ctypes
import os
import subprocess

_NO_WIN = getattr(subprocess, 'CREATE_NO_WINDOW', 0)


class _SYSTEM_POWER_STATUS(ctypes.Structure):
    _fields_ = [
        ('ACLineStatus', ctypes.c_ubyte),
        ('BatteryFlag', ctypes.c_ubyte),
        ('BatteryLifePercent', ctypes.c_ubyte),
        ('SystemStatusFlag', ctypes.c_ubyte),
        ('BatteryLifeTime', ctypes.c_ulong),
        ('BatteryFullLifeTime', ctypes.c_ulong),
    ]


def _get_battery_status():
    if os.name != 'nt':
        return (-1, True)
    try:
        st = _SYSTEM_POWER_STATUS()
        if ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(st)):
            on_ac = (st.ACLineStatus != 0)
            pct = int(st.BatteryLifePercent)
            return (-1 if pct == 255 else pct, on_ac)
    except Exception:
        pass
    return (-1, True)
import sys
import threading
import time
import traceback
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

import httpx

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from boardroom_engine.brains import load_env  # noqa: E402
from boardroom_engine.commander import send_telegram_alert, send_telegram_video_meta  # noqa: E402
from studio_v14 import job_queue, seo_packager  # noqa: E402
from studio_v14.telemetry import emit_event  # noqa: E402

AGENTAPI_BAT = Path(r"C:\Users\Prince\.gemini\antigravity\bin\agentapi.bat")
DAEMON_HUB_DIR = Path(r"C:\Users\Prince\.gemini\antigravity\daemon")
LOCK_FILE = ROOT_DIR / "data" / "local_hybrid_worker.lock"
WORKER_LOG_FILE = ROOT_DIR / "data" / "local_worker.log"
AGENT_ENV_FILE = ROOT_DIR / "_state" / "agent_env.local"
PROMPTS_DIR = ROOT_DIR / "data" / "worker_prompts"

DEFAULT_POLL_SEC = 120
WATCH_POLL_SEC = 45
WORKER_HEARTBEAT_SEC = 150  # 2.5 min (online threshold in Supabase/Cloudflare is 240s = 4 min)
SLEEP_BACKOFF_SEC = 20  # transient Wi-Fi / DNS reconnect grace after Windows Sleep
HEARTBEAT_SEC = 180
JOB_TIMEOUT_SEC = 21600  # 6h safety ceiling (NOT a target; jobs finish as soon as QA passes)
STALL_TIMEOUT_SEC = 2700  # 45m zero new frame/heartbeat/log growth triggers abort
META_POLL_SEC = 25
TERMINAL_OK_STATUSES = {"awaiting_approval", "approved", "scheduled", "published", "completed"}

OPTIONAL_SCHTASKS_CMD = (
    'schtasks /Create /TN "ShortsEmpireHybridWorker" /TR '
    '"\\"C:\\Python314\\python.exe\\" \\"'
    + str(ROOT_DIR / "scripts" / "local_hybrid_worker.py")
    + '\\" --once" /SC DAILY /ST 14:00 /RL LIMITED /F'
)


_LOG_LOCK = threading.Lock()


class _TeeStream:
    """Thread-safe stdout/stderr tee to data/local_worker.log (handles pythonw.exe where console stream is None)."""

    def __init__(self, orig_stream: Any, log_path: Path) -> None:
        self._orig = orig_stream
        self._log_path = log_path
        self._log_path.parent.mkdir(parents=True, exist_ok=True)
        self._need_ts = True

    def write(self, data: str) -> int:
        if not data:
            return 0
        txt = str(data)
        try:
            if self._orig is not None:
                self._orig.write(txt)
                self._orig.flush()
        except Exception:
            pass
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with _LOG_LOCK:
            try:
                with self._log_path.open("a", encoding="utf-8", errors="replace") as fh:
                    for chunk in txt.splitlines(keepends=True):
                        if self._need_ts and chunk.strip():
                            fh.write(f"[{ts}] {chunk}")
                        else:
                            fh.write(chunk)
                        self._need_ts = chunk.endswith("\n")
                    fh.flush()
            except Exception:
                pass
        return len(txt)

    def flush(self) -> None:
        try:
            if self._orig is not None:
                self._orig.flush()
        except Exception:
            pass


def _sanitize_call_text(message: str) -> str:
    """Clean plain-text message for Android TTS via MacroDroid (ASCII only, no URLs/tokens/markdown)."""
    s = str(message or "")
    s = re.sub(r"https?://\S+|www\.\S+", " ", s, flags=re.I)
    s = re.sub(r"\bBearer\s+\S+", " ", s, flags=re.I)
    s = re.sub(r"\b(?:sk-[A-Za-z0-9_-]*|ghp_[A-Za-z0-9_-]*|gho_[A-Za-z0-9_-]*|AIza[A-Za-z0-9_-]*)", " ", s)
    s = re.sub(r"[*_`#\[\]]", "", s)
    s = s.replace("\r", " ").replace("\n", " ")
    s = re.sub(r"[^\x20-\x7E]", "", s)
    s = re.sub(r"\s+", " ", s).strip()
    # Reserve 7 chars for "[CALL] " prefix so full message stays <= 180 chars.
    return s[:173].rstrip()


def send_call_alert(event: str, message: str, env: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
    """Fail-soft MacroDroid [CALL] plain-text Telegram trigger alert (zero third-party services)."""
    try:
        ev = str(event or "").strip().lower()
        eff_env = env if env is not None else load_env()

        def _cfg(name: str, default: str) -> str:
            if name in os.environ:
                return str(os.environ.get(name) or "")
            if isinstance(eff_env, dict) and name in eff_env:
                return str(eff_env.get(name) or "")
            return default

        enabled_raw = _cfg("MACRODROID_CALL_ALERTS", "true").strip().lower()
        if enabled_raw in {"false", "0", "no", "off"}:
            return {"ok": True, "sent": False, "reason": "disabled", "event": ev}

        events_raw = _cfg("MACRODROID_CALL_EVENTS", "crash,fail,ready").strip().lower()
        allowed = {tok.strip() for tok in events_raw.split(",") if tok.strip()}
        if "all" not in allowed and ev not in allowed:
            return {"ok": True, "sent": False, "reason": "event_filtered", "event": ev}

        clean = _sanitize_call_text(message)
        if not clean:
            return {"ok": True, "sent": False, "reason": "empty_message", "event": ev}

        full_text = f"[CALL] {clean}"[:180]
        ok, info = send_telegram_alert(full_text, env=eff_env)
        return {"ok": bool(ok), "sent": bool(ok), "event": ev, "text": full_text, "reason": str(info)}
    except Exception as exc:
        return {"ok": False, "sent": False, "reason": f"error:{type(exc).__name__}"}


def _install_file_logging() -> None:
    if not isinstance(sys.stdout, _TeeStream):
        sys.stdout = _TeeStream(sys.stdout, WORKER_LOG_FILE)  # type: ignore[assignment]
    if not isinstance(sys.stderr, _TeeStream):
        sys.stderr = _TeeStream(sys.stderr, WORKER_LOG_FILE)  # type: ignore[assignment]

    def _excepthook(exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        tb_txt = "".join(traceback.format_exception(exc_type, exc_val, exc_tb))
        print(f"[LOCAL-WORKER FATAL]\n{tb_txt}", flush=True)
        try:
            send_call_alert("crash", "Newspaper Exclusive worker crashed. Please check your laptop or Telegram.")
        except Exception:
            pass

    sys.excepthook = _excepthook
    if hasattr(threading, "excepthook"):
        def _thr_hook(args: Any) -> None:
            tb_txt = "".join(traceback.format_exception(args.exc_type, args.exc_value, args.exc_traceback))
            print(f"[LOCAL-WORKER THREAD-ERROR]\n{tb_txt}", flush=True)

        threading.excepthook = _thr_hook


def _read_agent_env_local() -> Dict[str, str]:
    """Read gitignored _state/agent_env.local (JSON or KEY=VALUE). Never prints values."""
    out: Dict[str, str] = {}
    if not AGENT_ENV_FILE.is_file():
        return out
    try:
        raw = AGENT_ENV_FILE.read_text(encoding="utf-8-sig", errors="ignore").strip()
        if not raw:
            return out
        if raw.startswith("{"):
            obj = json.loads(raw)
            if isinstance(obj, dict):
                for k in ("ANTIGRAVITY_LS_ADDRESS", "ANTIGRAVITY_CSRF_TOKEN", "ANTIGRAVITY_PROJECT_ID"):
                    v = str(obj.get(k) or "").strip()
                    if v:
                        out[k] = v
        else:
            for ln in raw.splitlines():
                s = ln.strip()
                if s and not s.startswith("#") and "=" in s:
                    k, v = s.split("=", 1)
                    kk = k.strip()
                    if kk in ("ANTIGRAVITY_LS_ADDRESS", "ANTIGRAVITY_CSRF_TOKEN", "ANTIGRAVITY_PROJECT_ID"):
                        vv = v.strip().strip('"').strip("'")
                        if vv:
                            out[kk] = vv
    except Exception:
        pass
    return out


def _persist_agent_env_local(addr: str, csrf: str, proj: str = "") -> None:
    """Atomically refresh gitignored _state/agent_env.local (UTF-8 no BOM, preserving project id)."""
    if not addr or not csrf:
        return
    try:
        import tempfile as _tf
        existing = _read_agent_env_local()
        eff_proj = str(proj or existing.get("ANTIGRAVITY_PROJECT_ID") or "outside-of-project").strip()
        AGENT_ENV_FILE.parent.mkdir(parents=True, exist_ok=True)
        payload: Dict[str, str] = {
            **existing,
            "ANTIGRAVITY_LS_ADDRESS": str(addr).strip(),
            "ANTIGRAVITY_CSRF_TOKEN": str(csrf).strip(),
            "ANTIGRAVITY_PROJECT_ID": eff_proj,
        }
        with _tf.NamedTemporaryFile(
            "w", dir=str(AGENT_ENV_FILE.parent), prefix=".agent_env.", suffix=".tmp",
            delete=False, encoding="utf-8",
        ) as fh:
            fh.write(json.dumps(payload, indent=2))
            tmp_path = Path(fh.name)
        os.replace(tmp_path, AGENT_ENV_FILE)
    except Exception:
        pass


def _discover_live_hub(timeout: float = 1.5) -> Optional[Tuple[str, str]]:
    """Scan daemon/hub_*.json newest-first for a TCP-reachable Antigravity hub. Never logs tokens."""
    if not DAEMON_HUB_DIR.is_dir():
        return None
    try:
        hub_files = sorted(DAEMON_HUB_DIR.glob("hub_*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
    except OSError:
        return None
    for hp in hub_files:
        try:
            obj = json.loads(hp.read_text(encoding="utf-8", errors="ignore"))
            if not isinstance(obj, dict):
                continue
            csrf = str(obj.get("csrfToken") or "").strip()
            if not csrf:
                continue
            # Match agent_env.local convention: httpPort first, then httpsPort if httpPort absent.
            for port_key in ("httpPort", "httpsPort"):
                raw_port = obj.get(port_key)
                if raw_port is None or str(raw_port).strip() == "":
                    continue
                port = int(raw_port)
                if not (1 <= port <= 65535):
                    continue
                addr = f"localhost:{port}"
                if _is_ls_reachable(addr, timeout=timeout):
                    return addr, csrf
        except Exception:
            continue
    return None


def _worker_id() -> str:
    return f"local:{socket.gethostname()}:{os.getpid()}"


def _is_pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    if os.name == "nt":
        PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
        STILL_ACTIVE = 259
        k32 = ctypes.windll.kernel32
        handle = k32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, int(pid))
        if not handle:
            return False
        try:
            code = ctypes.c_ulong(0)
            if k32.GetExitCodeProcess(handle, ctypes.byref(code)):
                return code.value == STILL_ACTIVE
            return True
        finally:
            k32.CloseHandle(handle)
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


class SingleJobLock:
    """PID-aware file lock preventing overlapping local Antigravity renders."""

    def __init__(self, path: Path = LOCK_FILE) -> None:
        self.path = path
        self.acquired = False

    def acquire(self) -> Tuple[bool, str]:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if self.path.exists():
            try:
                meta = json.loads(self.path.read_text(encoding="utf-8"))
                old_pid = int(meta.get("pid") or 0)
                if old_pid and old_pid != os.getpid() and _is_pid_alive(old_pid):
                    return False, f"locked_by_alive_pid_{old_pid} ({meta.get('started_at', '')})"
            except Exception:
                pass
            try:
                self.path.unlink(missing_ok=True)
            except OSError as exc:
                return False, f"stale_lock_remove_failed:{exc}"

        payload = {
            "pid": os.getpid(),
            "worker_id": _worker_id(),
            "started_at": datetime.now().isoformat(timespec="seconds"),
        }
        try:
            fd = os.open(str(self.path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump(payload, fh, indent=2)
            self.acquired = True
            return True, "acquired"
        except FileExistsError:
            return False, "lock_race_lost"
        except OSError as exc:
            return False, f"lock_error:{exc}"

    def release(self) -> None:
        if not self.acquired:
            return
        try:
            self.path.unlink(missing_ok=True)
        except OSError:
            pass
        self.acquired = False


class HeartbeatLoop:
    """Background daemon thread updating episode_queue.heartbeat_at every 3 min."""

    def __init__(self, queue_id: int, interval_sec: int = HEARTBEAT_SEC) -> None:
        self.queue_id = queue_id
        self.interval_sec = interval_sec
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True)

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        self._thread.join(timeout=5.0)

    def _run(self) -> None:
        while not self._stop.wait(self.interval_sec):
            try:
                ok = job_queue.update_heartbeat(self.queue_id)
                print(f"[LOCAL-WORKER] heartbeat queue_id={self.queue_id} ok={ok}", flush=True)
            except Exception as exc:
                print(f"[LOCAL-WORKER WARN] job heartbeat transient error: {type(exc).__name__} (will retry)", flush=True)


class WorkerHeartbeatDaemon:
    """Publishes laptop worker liveness into system_settings.local_worker_heartbeat every 150s."""

    def __init__(self, env: Dict[str, str], interval_sec: int = WORKER_HEARTBEAT_SEC) -> None:
        self.env = env
        self.interval_sec = interval_sec
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True)

    def beat_once(self) -> bool:
        try:
            env_ready, _, _ = _resolve_agent_runtime_env(self.env)
            res = job_queue.update_worker_heartbeat(env_ready, host=socket.gethostname(), pid=os.getpid(), env=self.env)
            ok = bool(res.get("ok"))
            print(f"[LOCAL-WORKER] worker_heartbeat ok={ok} antigravity_ready={env_ready}", flush=True)
            return ok
        except (httpx.HTTPError, OSError, socket.gaierror) as exc:
            print(f"[LOCAL-WORKER WARN] worker_heartbeat network blip ({type(exc).__name__}) — keeping alive.", flush=True)
            return False
        except Exception as exc:
            print(f"[LOCAL-WORKER WARN] worker_heartbeat error ({type(exc).__name__}) — keeping alive.", flush=True)
            return False

    def start(self) -> None:
        self.beat_once()
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        self._thread.join(timeout=5.0)

    def _run(self) -> None:
        while not self._stop.wait(self.interval_sec):
            self.beat_once()


def should_archive_evergreen_bank(
    comp_status: str,
    comp_json: Any,
    min_score: int = 85,
) -> Tuple[bool, str]:
    """Allow #EVERGREEN_BANK Vault archiving strictly iff Boss QA PASS + score >= min_score + 0 critical defects."""
    st = str(comp_status or "").strip().upper()
    if st != "PASS":
        return False, f"compliance_status:{st or 'missing'}"
    cj = comp_json if isinstance(comp_json, dict) else {}
    if cj.get("vision_qa_downgrade") or str(cj.get("qa_status") or "").strip().lower() == "qa_failed":
        return False, "qa_failed"
    score = cj.get("boss_qa_score")
    verdict = str(cj.get("verdict") or "").strip().upper()
    cdef = cj.get("critical_defects") if isinstance(cj.get("critical_defects"), list) else []
    for nested_k in ("boss_qa", "qa_gate"):
        sub = cj.get(nested_k)
        if isinstance(sub, dict):
            if score is None and sub.get("boss_qa_score") is not None:
                score = sub.get("boss_qa_score")
            if not verdict and sub.get("verdict"):
                verdict = str(sub.get("verdict") or "").strip().upper()
            if not cdef and isinstance(sub.get("critical_defects"), list):
                cdef = sub["critical_defects"]
    if verdict and verdict != "PASS":
        return False, f"verdict:{verdict}"
    if cdef:
        return False, f"critical_defects:{len(cdef)}"
    if score is None:
        return False, "missing_boss_qa_score"
    try:
        sc_i = int(round(float(score)))
    except Exception:
        return False, "invalid_boss_qa_score"
    if sc_i < int(min_score):
        return False, f"boss_qa_below_threshold:{sc_i}<{int(min_score)}"
    return True, f"boss_qa_pass:{sc_i}"


def ship_temp_video_and_buttons(
    queue_id: int,
    job_id: str,
    mp4_path: Path,
    title: str,
    env: Dict[str, str],
    *,
    force_resend: bool = False,
) -> Dict[str, Any]:
    """Deliver playable video (required), archive #FINAL_VIDEO to Vault (deduped), & send idempotent approval card."""
    out: Dict[str, Any] = {
        "bucket_ok": False,
        "bucket_info": "skipped",
        "video_ok": False,
        "buttons_ok": False,
        "vault_ok": False,
        "skipped": "",
    }
    row_seo: Dict[str, Any] = {}
    row_comp: Dict[str, Any] = {}
    row_comp_status = ""
    row_niche = "breaking_news"
    row_topic = str(title or "").strip()
    row_dur = 0.0
    row_status = ""
    row_einst = ""

    if queue_id:
        try:
            ok_r, _, rows, _ = job_queue._rest_request(
                "GET",
                job_queue.TABLE,
                f"id=eq.{int(queue_id)}&select=id,status,job_id,topic,niche,duration_sec,compliance_status,compliance_json,seo_json,edit_instructions&limit=1",
                env=env,
            )
            if ok_r and isinstance(rows, list) and rows:
                r0 = rows[0]
                row_status = str(r0.get("status") or "")
                row_niche = str(r0.get("niche") or row_niche)
                row_topic = str(r0.get("topic") or row_topic)
                row_dur = float(r0.get("duration_sec") or 0.0)
                row_comp_status = str(r0.get("compliance_status") or "").strip().upper()
                row_einst = str(r0.get("edit_instructions") or "")
                if isinstance(r0.get("seo_json"), dict):
                    row_seo = dict(r0["seo_json"])
                if isinstance(r0.get("compliance_json"), dict):
                    row_comp = dict(r0["compliance_json"])
                if not job_id and r0.get("job_id"):
                    job_id = str(r0["job_id"]).strip()
        except Exception as exc:
            print(f"[LOCAL-WORKER WARN] ship_meta row read failed: {type(exc).__name__}", flush=True)

    is_evergreen_bank = bool(row_seo.get("is_evergreen_bank")) or ("[EVERGREEN_BANK]" in row_einst.upper())

    # DB-backed idempotency guard: strictly send Ready for Review once per queue_id
    already_notified = bool(
        row_seo.get("review_notified_at")
        or row_seo.get("tg_review_msg_id")
        or row_comp.get("review_notified_at")
    )
    if already_notified and not force_resend:
        out["skipped"] = "already_review_notified"
        out["buttons_ok"] = True
        out["video_ok"] = bool(row_seo.get("tg_video_file_id") or row_seo.get("tg_video_msg_id"))
        print(f"[LOCAL-WORKER] Skipping duplicate Ready for Review for #{queue_id} (already notified).", flush=True)
        return out

    # Resolve valid final MP4 path (fallback to boardroom_output/<job_id>/*final*.mp4 if caller passed stale/missing path)
    resolved_mp4 = Path(mp4_path) if mp4_path else Path("")
    job_dir_hit: Optional[Path] = None
    if job_id:
        for _base in ("boardroom_output", "boardroom_out"):
            _cand_dir = ROOT_DIR / _base / str(job_id).strip()
            if _cand_dir.is_dir():
                job_dir_hit = _cand_dir
                break
    if (not resolved_mp4.is_file()) and job_dir_hit is not None:
        mp4_cands = [p for p in sorted(job_dir_hit.glob("*.mp4"), key=lambda x: x.stat().st_mtime, reverse=True) if "raw" not in p.name.lower()]
        if mp4_cands:
            resolved_mp4 = mp4_cands[0]

    # 1. Temp bucket upload for scheduled YouTube publishing
    if resolved_mp4.is_file():
        try:
            from scripts.social_sync import upload_temp_video_for_publish
            ok_tmp, tmp_info = upload_temp_video_for_publish(resolved_mp4, job_id, env=env)
            out["bucket_ok"] = bool(ok_tmp)
            out["bucket_info"] = str(tmp_info)[:120]
            print(f"[LOCAL-WORKER] rendered-videos upload ok={ok_tmp} info={out['bucket_info']}", flush=True)
        except Exception as exc:
            out["bucket_info"] = f"skipped:{type(exc).__name__}"
            print(f"[LOCAL-WORKER WARN] rendered-videos upload skipped: {out['bucket_info']}", flush=True)

    seo_fallback: Dict[str, Any] = {}
    if job_dir_hit is not None:
        for _sf in ("seo_package.json", "seo_pkg.json"):
            _sp = job_dir_hit / _sf
            if _sp.is_file():
                try:
                    _d = json.loads(_sp.read_text(encoding="utf-8"))
                    if isinstance(_d, dict) and (_d.get("yt_title") or _d.get("description")):
                        seo_fallback = _d
                        break
                except Exception:
                    pass

    # 2. Gate chapter_dossier Vault posting OFF by default (stops Vault spam)
    post_dossiers = str(env.get("VAULT_POST_DOSSIERS") or os.environ.get("VAULT_POST_DOSSIERS") or "false").strip().lower() in ("1", "true", "yes")
    if job_dir_hit is not None:
        try:
            from scripts.story_dossier import build_dossier_from_job_dir, publish_dossier_to_vault
            _dos_fp = job_dir_hit / "chapter_dossier.md"
            if _dos_fp.is_file():
                _dos_txt = _dos_fp.read_text(encoding="utf-8")
            else:
                _dos_fp, _dos_txt = build_dossier_from_job_dir(job_dir_hit, queue_id=queue_id, runner="antigravity_local", env=env)
            out["dossier_path"] = str(_dos_fp)
            if post_dossiers:
                ok_v, info_v = publish_dossier_to_vault(_dos_txt, env=env)
                out["dossier_vault_ok"] = bool(ok_v)
                out["dossier_vault_info"] = info_v
            else:
                out["dossier_vault_ok"] = False
                out["dossier_vault_info"] = "disabled_by_default"
        except Exception as dos_exc:
            out["dossier_vault_info"] = f"skipped:{type(dos_exc).__name__}"

    tok = str(env.get("TELEGRAM_BOT_TOKEN") or "").strip()
    cid = str(env.get("TELEGRAM_CHAT_ID") or "").strip()
    if not (queue_id and tok and cid):
        return out

    from scripts.social_sync import build_approval_card_payload, persist_review_metadata
    meta_patch: Dict[str, Any] = {}

    # Background Evergreen Bank renders: archive to Vault with #EVERGREEN_BANK ONLY if Boss QA passed!
    if is_evergreen_bank:
        try:
            bqa_min = int(job_queue.get_setting("boss_qa_min_score", 85, env=env) or 85)
        except Exception:
            bqa_min = 85
        bank_ok, bank_reason = should_archive_evergreen_bank(row_comp_status, row_comp, min_score=bqa_min)
        meta_patch["is_evergreen_bank"] = True
        meta_patch["origin"] = "evergreen_bank"
        meta_patch["bank_ready"] = bank_ok
        meta_patch["bank_gate_reason"] = bank_reason
        if resolved_mp4.is_file() and bank_ok:
            try:
                from brain.video_archive import archive_final_episode_to_vault
                v_res = archive_final_episode_to_vault(
                    local_mp4=resolved_mp4,
                    queue_id=queue_id,
                    niche=row_niche,
                    topic=row_topic,
                    duration_sec=row_dur,
                    job_id=job_id,
                    tag="#EVERGREEN_BANK",
                    existing_seo={**row_seo, **meta_patch},
                    env=env,
                )
                out["vault_ok"] = bool(v_res.get("ok"))
                out["vault_info"] = v_res.get("skipped") or v_res.get("error") or "archived"
                if v_res.get("vault_video_file_id"):
                    meta_patch["vault_video_file_id"] = v_res["vault_video_file_id"]
                if v_res.get("vault_video_msg_id"):
                    meta_patch["vault_video_msg_id"] = int(v_res["vault_video_msg_id"])
                if v_res.get("vault_channel_id"):
                    meta_patch["vault_channel_id"] = v_res["vault_channel_id"]
            except Exception as v_exc:
                out["vault_info"] = f"skipped:{type(v_exc).__name__}"
        else:
            out["vault_ok"] = False
            out["vault_info"] = f"skipped_boss_qa_gate:{bank_reason}"
            print(f"[LOCAL-WORKER] Skipping #EVERGREEN_BANK archive for #{queue_id} — {bank_reason}", flush=True)
        meta_patch["review_notified_at"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        persist_review_metadata(queue_id, meta_patch, env=env)
        out["skipped"] = "evergreen_bank_silent_archive" if bank_ok else "evergreen_bank_qa_blocked"
        out["buttons_ok"] = True
        print(f"[LOCAL-WORKER] Evergreen Bank #{queue_id} handled (bank_ok={bank_ok}, vault_ok={out['vault_ok']}).", flush=True)
        return out

    # 3. Require playable video delivery to bot chat BEFORE sending Approve buttons
    has_prior_video = bool(row_seo.get("tg_video_file_id") and row_seo.get("tg_video_msg_id"))
    if has_prior_video and not force_resend:
        out["video_ok"] = True
        out["video_info"] = "already_sent_in_bot_chat"
    elif resolved_mp4.is_file():
        mb = resolved_mp4.stat().st_size / (1024 * 1024)
        _bqa_sc = row_comp.get("boss_qa_score")
        _qa_lbl = f"{int(round(float(_bqa_sc)))}/100 {row_comp_status or 'REVIEW'}" if _bqa_sc is not None else (row_comp_status or "REVIEW")
        vcap = f"[LOCAL v16] #{queue_id} | {str(title or row_topic)[:170]}\n{row_dur:.1f}s | {mb:.1f} MB | Boss QA: {_qa_lbl}"
        ok_vid, vid_info, vid_meta = send_telegram_video_meta(
            resolved_mp4, caption=vcap, env=env, width=1080, height=1920, duration=int(round(row_dur)),
        )
        out["video_ok"] = bool(ok_vid)
        out["video_info"] = vid_info
        if ok_vid and vid_meta:
            if vid_meta.get("file_id"):
                meta_patch["tg_video_file_id"] = vid_meta["file_id"]
            if vid_meta.get("message_id"):
                meta_patch["tg_video_msg_id"] = int(vid_meta["message_id"])
            persist_review_metadata(queue_id, meta_patch, env=env)
        else:
            err_txt = f"video_send_failed:{vid_info}"
            out["error"] = err_txt
            print(f"[LOCAL-WORKER ERROR] Refusing to send Approve buttons for #{queue_id}: {err_txt}", flush=True)
            emit_event(queue_id, "error", 95, f"Blocked Approve buttons — {err_txt}", job_id=job_id, env=env)
            send_telegram_alert(f"⚠️ Queue #{queue_id}: video upload fail hua ({err_txt}) — Approve buttons rok diye gaye hain.", env=env)
            return out
    else:
        err_txt = f"video_file_missing:{resolved_mp4}"
        out["error"] = err_txt
        print(f"[LOCAL-WORKER ERROR] Refusing to send Approve buttons for #{queue_id}: {err_txt}", flush=True)
        emit_event(queue_id, "error", 95, f"Blocked Approve buttons — {err_txt}", job_id=job_id, env=env)
        send_telegram_alert(f"⚠️ Queue #{queue_id}: final MP4 nahi mila — Approve buttons rok diye gaye hain.", env=env)
        return out

    # 4. Archive final QA-passed MP4 to TELEGRAM_VAULT_CHANNEL_ID (deduped)
    if resolved_mp4.is_file() and row_comp_status not in ("QA_FAILED", "BLOCK"):
        try:
            from brain.video_archive import archive_final_episode_to_vault
            v_res = archive_final_episode_to_vault(
                local_mp4=resolved_mp4,
                queue_id=queue_id,
                niche=row_niche,
                topic=row_topic,
                duration_sec=row_dur,
                job_id=job_id,
                existing_seo={**row_seo, **meta_patch},
                env=env,
            )
            out["vault_ok"] = bool(v_res.get("ok"))
            out["vault_info"] = v_res.get("skipped") or v_res.get("error") or "archived"
            if v_res.get("vault_video_file_id"):
                meta_patch["vault_video_file_id"] = v_res["vault_video_file_id"]
            if v_res.get("vault_video_msg_id"):
                meta_patch["vault_video_msg_id"] = int(v_res["vault_video_msg_id"])
            if v_res.get("vault_channel_id"):
                meta_patch["vault_channel_id"] = v_res["vault_channel_id"]
        except Exception as v_exc:
            out["vault_info"] = f"skipped:{type(v_exc).__name__}"
            print(f"[LOCAL-WORKER WARN] Vault final archive skipped: {out['vault_info']}", flush=True)

    # 5. Send unified Ready for Review card strictly once & stamp review_notified_at
    try:
        _card = build_approval_card_payload(
            queue_id,
            title=str(title or row_topic),
            seo=seo_fallback or None,
            runner="antigravity_local",
            job_id=job_id,
            env=env,
        )
        if isinstance(_card, dict) and isinstance(_card.get("text"), str):
            try:
                from scripts.viral_brain import sanitize_public_caption
                _card = {**_card, "text": sanitize_public_caption(_card["text"])}
            except Exception:
                pass
        r = httpx.post(
            f"https://api.telegram.org/bot{tok}/sendMessage",
            json={"chat_id": cid, "disable_web_page_preview": True, **_card},
            timeout=15.0,
        )
        rj = r.json() if r.status_code == 200 else {}
        out["buttons_ok"] = bool(r.status_code == 200 and rj.get("ok"))
        if out["buttons_ok"]:
            msg_id = int(((rj.get("result") or {}).get("message_id") or 0))
            meta_patch["review_notified_at"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            if msg_id:
                meta_patch["tg_review_msg_id"] = msg_id
            persist_review_metadata(queue_id, meta_patch, env=env)
            if not row_status or row_status == "awaiting_approval":
                send_call_alert(
                    "ready",
                    f"Queue {queue_id} is ready for review. Please open Telegram to approve or reject.",
                    env=env,
                )
    except Exception as exc:
        out["buttons_error"] = type(exc).__name__
    return out


def build_episode_prompt(
    job: Dict[str, Any],
    approval_mode: str = "approve_first",
    *,
    qa_fix_instructions: Optional[list[str]] = None,
    retry_attempt: int = 0,
    failing_beats: Optional[list[int]] = None,
) -> str:
    qid = job.get("id", 0)
    jtype = str(job.get("job_type") or "create").strip().lower()
    topic = str(job.get("topic") or "").strip()
    niche = str(job.get("niche") or "breaking_news").strip()
    target_job_id = str(job.get("target_job_id") or "").strip()
    edit_instructions = str(job.get("edit_instructions") or "").strip()
    final_status = "approved" if approval_mode == "auto_publish" else "awaiting_approval"
    ist_now = datetime.now(timezone(timedelta(hours=5, minutes=30)))
    cur_date_ist = ist_now.strftime("%Y-%m-%d")
    cur_year = ist_now.year

    retry_banner = ""
    if retry_attempt > 0 and (qa_fix_instructions or failing_beats):
        beat_scope = f"ONLY BEAT(S) {failing_beats}" if failing_beats else "ONLY FAILED ITEMS"
        fix_lines = "\n".join(f"  - {str(fx).strip()}" for fx in (qa_fix_instructions or [])[:8] if str(fx).strip())
        retry_banner = (
            f"🎯 TARGETED BOSS QA BEAT-LEVEL RETRY ({retry_attempt}/2) — FIX {beat_scope}:\n"
            f"{fix_lines}\n"
            f"Preserve all already-passing beats (do NOT rebuild the entire episode!), re-run scripts/qa_gate.py, update compliance.json + qa_gate_report.json, and re-complete queue #{qid}.\n\n"
        )

    if jtype == "edit_episode":
        return f"""{retry_banner}AUTONOMOUS HYBRID WORKER EDIT ASSIGNMENT (queue_id={qid}, job_type=edit_episode)

Workspace: {ROOT_DIR}
Target Job ID: {target_job_id}
Topic: {topic}
Niche: {niche}
Current Date (IST): {cur_date_ist} (Year: {cur_year})
Requested Edit Instructions:
{edit_instructions}

Runner Tag: [LOCAL v16]
Target Final Queue Status: {final_status} (approval_mode={approval_mode})

Channel Brand: @newspaper.exclusive (Professor of How / FactTechz style, 1 Analogy + Max 3 Facts, avoid repeating the last 2 visual themes, CTA <= 3.5s with rotated backdrop + mandatory animated `LiveEditionBrand` Newspaper Exclusive outro 2.0-2.5s).
STRICT INTEGRITY LOCKS:
- Date Lock: Current IST date is {cur_date_ist} ({cur_year}). NEVER output past years (2024, 2025) unless explicitly quoting a historical date from verified scraped articles.
- Zero Fabricated Tweets/Quotes/Stats: Only use SocialPostCard if a real verified tweet/post URL exists in scraped sources; only use NewspaperQuote with a real named person & quote from scraped articles (ban Rajeev Sharma, Anil Kumar, Amit Verma, Priya Singh, John Doe, Expert Panel, Analysts); never invent fake "100%" stats.
- Masthead Lock: Always use "NEWSPAPER EXCLUSIVE" — never invent fake publication mastheads.
- Visual Uniqueness: STRICTLY zero duplicate photo or cutout reuse across beats.

MANDATORY INSTRUCTIONS:
0. V2 BRAIN & VISUAL PIVOT (READ FIRST):
   - Read `brand/brand-voice.md`, `brand/editing-style.md`, `brand/sound-rules.md`, `brand/review-checklist.md`, `memory/learnings.md`, and `memory/learnings_live.md` (if present) FIRST.
   - Read the parent episode folder & inspect extracted frames of the parent video FIRST, list the exact faulty beat(s), fix ONLY the flagged issue(s) surgically, and preserve existing approved scenes/quality.
   - If regenerating voiceover, preserve varied 4-word/12-word rhythm & banned AI-tells rules (`.agents/skills/copywriting/references/ai-tells.md`), and run `python scripts/trim_voice_pauses.py --in "<voice.mp3>" --out "<voice_tight.mp3>" --min-silence 0.35 --keep 0.14` (`~120-180ms` natural micro-breaths). If replacing weak visuals, prefer `scripts/fetch_3d_still.py`, Blender 5.3.1 EEVEE (`engines/blender_studio/blender_bridge.py:resolve_blender_binary`), or verified India-accurate photos (ZERO foreign stock).
1. Locate existing episode files under `boardroom_output/{target_job_id}/` and `engines/remotion_studio/src/episodes/` (do NOT recreate unrelated beats or change working scenes!).
2. Apply ONLY the exact edits requested above while keeping `studio_v14/EPISODE_DESIGN_RULES.md` intact (zero SaaS cards, zero dev/QA text, pure Devanagari `tts_devanagari` if audio changes, `1.00x` Puck, never send `systemInstruction` or English style prompts).
3. Run `studio_v14/compliance_agent.py` (`evaluate_compliance(...)`) on the updated script + sources.
   - If `BLOCK`, do 1 auto-rewrite; if still `BLOCK`, stop and call `job_queue.py fail {qid} --error "compliance_BLOCK:..."` + send honest Telegram alert.
4. Re-compile (`npx --no-install tsc --noEmit` -> exit 0), re-render `1080x1920 @ 30fps`, re-mux master WAV & compress with ffmpeg (`-c:v libx264 -crf 24 -preset medium -movflags +faststart -c:a aac -b:a 128k`, target `8-14 MB`, hard cap `18 MB`), extract `start+5f` & `mid-beat` JPGs for modified beats, inspect via `read_file`, and run Boss QA (`python scripts/qa_gate.py --mp4 "<final_mp4_path>" --tsx "<episode_tsx>" --voice-sec <voice_sec> --sources "boardroom_output/<job_id>/sources_used.txt" --dossier "boardroom_output/<job_id>/chapter_dossier.md" --niche "{niche}" --report-out "boardroom_output/<job_id>/qa_gate_report.json"`). Merge Boss QA fields (`boss_qa_score`, `subscores`, `critical_defects`, `warnings`, `fix_instructions`, `benchmark_refs`, `verdict`) into `compliance.json`.
5. Run `studio_v14/seo_packager.py` (`extract_cover_frame`, `upload_cover_to_supabase`, `build_seo_package`, `cleanup_old_assets(keep_latest=3)`).
6. Update `sources_used.txt`, emit telemetry events (`studio_v14/telemetry.py`), sync Supabase (`boardroom_engine/cloud_sync.py`), and generate local `chapter_dossier.md` (`python scripts/story_dossier.py --job-dir "boardroom_output/<job_id>" --queue-id {qid} --runner antigravity_local --no-vault`).
7. Finalize Supabase queue row:
   python studio_v14/job_queue.py complete {qid} --status {final_status} --runner antigravity_local --job-id <job_id> --mb <size_mb> --sec <duration_sec> --cover-url "<url>" --compliance-status "<PASS|WARN|QA_FAILED>" --seo-file "<seo_package.json>" --compliance-file "<compliance.json>"
8. **DO NOT** run `--ship-meta`, `send_telegram_video`, or `archive_final_episode_to_vault` manually! Stop cleanly after Step 7 — `local_hybrid_worker.py` (`execute_one_job`) is the **SINGLE authoritative shipper**.
"""

    return f"""{retry_banner}AUTONOMOUS HYBRID WORKER EPISODE ASSIGNMENT (queue_id={qid}, job_type=create)

Workspace: {ROOT_DIR}
Topic: {topic}
Niche: {niche}
Current Date (IST): {cur_date_ist} (Year: {cur_year})
Runner Tag: [LOCAL v16]
Target Final Queue Status: {final_status} (approval_mode={approval_mode})

CHANNEL IDENTITY & EDITORIAL RULES (@newspaper.exclusive - Instagram Reels & YouTube Shorts):
- Date Lock: Current IST date is {cur_date_ist} (Year: {cur_year}). NEVER output past years (2024, 2025) unless explicitly quoting a verified historical event date from scraped articles.
- Masthead Lock: Always lock newspaper mastheads to `"NEWSPAPER EXCLUSIVE"` — NEVER invent fake publication names.
- Zero Fabricated Tweets, Quotes, or Filler Stats: NEVER invent fake `@GoI_MeitY` / official tweets (only use `SocialPostCard` if an actual verified tweet/post exists in scraped sources). Only use `NewspaperQuote` with a real named person & quote present in verified scraped articles (strictly ban placeholder names like `Rajeev Sharma`, `Anil Kumar`, `Amit Verma`, `Priya Singh`, `John Doe`, `Expert Panel`, `Technology Analyst`, `Analysts`). Reject fake `"100%"` filler stats unless explicitly backed by scraped sources.
- Strict Visual Uniqueness: ZERO duplicate photo or cutout reuse across beats — every beat with a photo or cutout MUST use a unique filename/asset.
- V16 CINEMA ENGINE, SCRIPT, VOICE & HARD VISUAL BANS (PRIORITY):
  * **JSON-Driven Composition & Full-Bleed Lock:** Prefer `V16CinemaEpisode` (`engines/remotion_studio/src/v16_cinema/`) driven purely by `timeline.json` (`scripts/media_waterfall.py:validate_v16_timeline()`), ALWAYS using `<OffthreadVideo>` (never `<Video>`), locked dark-charcoal/yellow Newspaper Exclusive theme, and locked animated `LiveEditionBrand` outro (`1.8-2.5s`, default `2.2s`). **Reserve `DashedMediaCard` strictly for `format_a`!** For `format_b` and `format_c_tech`, render primary visuals **100% full-bleed (`FullBleedCinemaStage`, edge-to-edge 1080x1920)** with Ken Burns / camera-drift parallax — NEVER shrink beats into a tilted box with dead black borders!
  * **Runtimes, Hook & Exact Analogy Match:** Target `50-80s` (`format_a` / `format_c_tech`) or `90-130s` (`format_b`; `<85s` blocked by QA!). Mandatory **Question / Shock / Alert hook** inside `0-3s`. Max **4-5 anchor numbers**. Every beat's image/video MUST depict the **exact analogy or object spoken** (e.g., if narration says `"scooter vs racing bike"`, fetch/generate scooter vs racing bike — NOT a generic server rack!).
  * **Natural Spoken Hinglish Bans:** Strictly ban `"Aaj hum baat karenge"`, `"Kya aap jaante hain"`, `"pratishat"`, `"satah"`, `"thos partein"`, `"shulk"`, `"shunya atirikt"`, `"संकट"/"sankat"` (`mushkil`/`problem`), `"नलियों"/"naliyon"` (`pipes`), `"प्राथमिकता"/"prathmikta"` (`priority`), `"कमेंट करें"/"comment karein"` (`comment mein batao`).
  * **Scratch Procedural Blender 3D Permanently Banned + `3D VIEW` Badge Lock:** NEVER write scratch procedural `bpy` hero objects from cubes/cylinders/spheres/rings! Waterfall: (a) Real high-detail `.glb` (`fetch_3d_asset.py`) -> `cycles_cinema_preset.py` + `render_lookdev_frame()`, (b) else photorealistic AI 3D cutaway/octane-render still + `v3_studio/depth3d_engine.py` parallax (`badge="AI IMAGE"`). **Display `3D VIEW` badge ONLY on verified `.glb` 3D renders or real I2V clips — NEVER on static photos or plain `depth3d`!**
  * **Hard Visual Bans:** NO Blender-coded rigged human acting, NO heavy CPU fire/smoke/liquid/cloth sims, NO frozen/static Wikimedia/stock photos, NO constant small bottom subtitles (use word-synced `KineticImpactText` only), NO moving-object tracking on shaky viral clips.
  * **Continuous Dual-Persona Voice & Dark/Cinematic BGM Mix:** Build **3-4 flowing narrative paragraphs** (`v2_studio/voice_engine.py:build_continuous_paragraphs`), select persona via `resolve_voice_persona()`, preserve `trim_voice_pauses.py` (`120-160ms` micro-breaths, `15-25ms` micro-crossfades), pick dark/cinematic/tech-thriller BGM via `scripts/audio_mixer.py:select_bgm_track(format_id, niche)` (NO soft lofi/elevator tracks for `format_b`/`format_c_tech`!), and mix via `scripts/audio_mixer.py` (Narrator `-14 LUFS`, soundbite `-15 LUFS`, meme `-16 LUFS`, SFX `-18 LUFS`, BGM `-28 LUFS` under voice / `-18 LUFS` swell, `150ms` mute crossfade).
  * **Combined Media Quota:** Keep `real_media_pct + depth3d_pct + real_3d_pct >= 80%` (`scripts/media_waterfall.py`).
- V2.1 BRAIN & AUTHENTIC NEWSPAPER MIX (READ FIRST — overrides dark AI-heavy habits):
  1. Read `brand/brand-voice.md`, `brand/editing-style.md`, `brand/sound-rules.md`, `brand/review-checklist.md`, `memory/learnings.md`, and `memory/learnings_live.md` (if present) FIRST.
  2. Apply **5-Hooks-Pick-1** (draft 5 hooks for first 1.5s, score 1-10, use only #1). For breaking news/geopolitics/finance: **45-55% real verified editorial photos & video clips** (cream/off-white cutout frames, torn/taped edges, shutter flashes, stamps, real face photos for quoted public figures — never plain initials like `SN`, and NEVER wrong-entity photos like NSE for NPCI/UPI!) + crisp 2D/3D data cards. For explainer/evergreen niches (`tech_ai`, `science_mystery`, `history_untold`, `india_stories`, `evergreen_bank`): **40-50% of total video duration MUST be REAL animated 3D** (see `PRIMITIVE_3D_BAN` below!) + verified real photos/clips (max 2 consecutive AI stills; static AI stills do NOT count as 3D!).
  3. Always run `python scripts/trim_voice_pauses.py --in "<voice.mp3>" --out "<voice_tight.mp3>" --min-silence 0.35 --keep 0.14` (`120-180ms` natural micro-breaths) on narration audio before muxing.
- Local Motion-Design Upgrades (LOCAL ONLY — never used in GitHub Cloud 2D): For physics-heavy finance/tech beats (falling coins/chips/blocks), use `engines/remotion_studio/src/studio_kit/DeterministicPhysics.tsx` (`@react-three/rapier` frame-locked via `useCurrentFrame()`).
  Reference `.agents/skills/video-shotcraft/SKILL.md` for extra shot-card motion-graphic polish, and optionally run `python scripts/bgm_beats.py --audio <bgm.mp3> --out <beats.json>` for subtle BGM beat markers (never altering Hindi voiceover pacing).
- Marketing Skills for Hook/Title/Caption Polish: Reference `.agents/skills/` (`copywriting`, `copy-editing`, `content-strategy`, `social`, `marketing-psychology`) when drafting hooks, titles, captions, and comment-driving CTAs.
- PHASE 2 3D DIRECTOR RULES (LOCAL 3D ONLY — crisp, readable in 3s with sound off, fast on i5 CPU/iGPU):
  * No boxy primitives for real objects: NEVER hand-code complex objects (vehicles, buildings, people, organs, gold bars, vaults, planes, phones) out of raw `BoxGeometry`/`SphereGeometry`. First run `python scripts/fetch_3d_asset.py --query "<object>" --out-dir <episode_public_assets>` and load with `GlbProp` (auto-scaled). If unavailable, use sleek beveled/procedural geometry or a verified full-bleed editorial photo instead.
  * Always use `StudioStage`: Wrap 3D scenes in `engines/remotion_studio/src/studio_kit/StudioStage.tsx` (`editorial_dark` / `studio_warm` / `vault_gold` / `clean_cyclorama`) instead of hand-coding raw flat lights.
  * ExplainerKit3D + Mute-Test Blueprint: For every 3D beat, pick **1 clear visual metaphor** using `ExplainerKit3D.tsx` (`CutawayReveal3D`, `ExplodedView3D`, `ScaleCompare3D`, `FlowStream3D`, `CalloutPin3D`) + optional `DeterministicPhysics.tsx`. Before each 3D beat in code, write a 1-line comment: `// MUTE-TEST: <Hero> | <Action> | <What viewer understands in 3s with sound off>`.
  * i5 CPU/iGPU speed guard: Keep `dpr={{1}}`, `frames={{1}}` on `<Environment>`/`<ContactShadows>` unless the hero moves across the floor, and keep `enableBloom={{false}}` unless truly needed for 1 short hero beat.
- PHASE 3.1 `PRIMITIVE_3D_BAN`, REAL 3D DURATION QUOTA, 9:16 FRAMING & TYPOGRAPHY (HARD GATE):
  * **Real 3D duration quota:** For `tech_ai`, `science_mystery`, `history_untold`, `india_stories` (engineering/explainer), and `evergreen_bank`, **40-50% of total video duration** MUST be **REAL animated 3D** (NOT 15%!). Static/flat AI images (e.g., `VISUAL METAPHOR · 3D`) **NEVER** count toward the 3D quota!
  * **Hard `PRIMITIVE_3D_BAN`:** NEVER build "toy-box / flat-slab 3D" made solely of bare colored `RoundedBox` plates + floating spheres/dots or empty boxes + torus rings! Every 3D beat MUST use one of these 3 tiers:
    1. **Blender 5.3 EEVEE** (`resolve_blender_binary()` -> `engines/blender_bin/blender-5.3.1-windows-x64/blender.exe`) rendering **real GLB models** (`scripts/fetch_3d_asset.py` / `v3_studio/glb_asset_fetcher.py`) or rich `v3_studio/blender_diorama_v11.py` / `v3_studio/blender_scene_coder_v11.py` scenes with studio HDRI, PBR materials, contact shadows, and **active camera orbit/dolly/zoom**.
    2. **Remotion R3F/Three.js** with loaded GLB meshes or `studio_kit` data rigs (`BarChart3D`, `RealGlobeArc`, `VerticalCrossSection`, `WaffleGrid3D`) — NEVER bare flat slabs.
    3. **High-res 3D isometric/cutaway keyframe + `v3_studio/depth3d_engine.py` parallax** (`models_cache/depth_anything_v2_small`) with animated glowing flow paths, arrows, particles, and callout pins (or `external_kits/claude-animation-skills/skills/zach-d-films/` / `vox/`).
  * **9:16 Vertical Fill & Live Motion:** 3D subject + lit studio floor/environment MUST fill **>= 65-75% of the `1080x1920` vertical frame** (NO tiny `1080x1100` box with `>30%` dead black void at the bottom!). Every 2D photo card must have live motion (Ken Burns zoom/pan, highlight sweep, or stamp pop — zero frozen stills).
  * **Mobile Typography & Emoji Fix:** **BAN raw Unicode flag emojis** (like `🇮🇳`, which breaks into `IN` in headless Chrome!) — use inline SVG flags or clean pill badges (`INDIA`). Enforce minimum callout font size **`>= 26px`** at `1080x1920` on 3D beats so labels stay legible on phones.
  * **Causal Storytelling (No Stat-Dumping):** Spend **>= 50% of runtime** on step-by-step `"kaise aur kyun?"` causal storytelling (*Professor of How* / *FactTechz* style, micro-cliffhangers every 6-8s). Cap rapid-fire stat cards to concise anchors.
- PHASE 3 SCRIPTWRITING & NATURAL VOICE PACING (ZERO BOT FEEL — read `brand/brand-voice.md` & `.agents/skills/copywriting/references/ai-tells.md`):
  * **Mode A — Explainer / Science / Tech / History (`science_mystery`, `tech_ai`, `history_untold`, `india_stories`, `evergreen_bank` — `Professor of How` + `FactTechz` style):** Open with a punchy, unexpected **question or visual curiosity hook** inside the first 2 seconds. Build step-by-step `"lekin aisa hota kyun hai?"` micro-cliffhangers every 6-8 seconds.
  * **Mode B — Deep-Dive Incident / Geopolitics / Finance (`breaking_news`, `breaking_disaster`, `india_geopolitics`, `finance_business`, `crime_investigation` — `Nitish Rajput` style):** Sharp hook -> concrete number/date -> cause-and-effect chain -> twist/real impact on the viewer -> crisp takeaway.
  * **AI-Tells Hard Ban List:** NEVER use `"Dekhiye"`, `"Namaskar"`, `"Aaj hum baat karenge"`, `"Kya aap jaante hain..."`, `"Toh dosto"`, negative-parallelism reveals (`"Not X. Y."` / `"It's not X, it's Y"`), negation lists (`"No X, no Y, no Z."`), rhetorical labels (`"The result? ..."`, `"The catch? ..."`), colon reveals (`"Here's the secret: ..."`), reflexive threes, flat textbook prose, or exaggerated hype words.
  * **Natural Hinglish Voice Pacing:** Mix crisp 4-word punches with 12-word explanations, natural spoken contractions, and clean punctuation breath cues (`,`, `...`, `—`). Always trim silence with `python scripts/trim_voice_pauses.py --in "<voice.mp3>" --out "<voice_tight.mp3>" --min-silence 0.35 --keep 0.14` (preserves `~120-180ms` natural micro-breaths — never clip tight like a robot!).
- PHASE 3 REAL 3D EXPLAINER TOOLKIT (LOCAL ONLY):
  * Use Blender 5.3.1 EEVEE via shared resolver (`engines/blender_studio/blender_bridge.py:resolve_blender_binary()` + `engines/blender_3d/renderer.py`), `ExplainerKit3D.tsx`, `ThreeStudioRig.tsx`, `R3F3DStage.tsx`, `StudioStage.tsx`, `BarChart3D`, `RealGlobeArc`, `VerticalCrossSection`, `WaffleGrid3D`, `v3_studio/depth3d_engine.py`, `maplibre-gl`, and `external_kits/claude-animation-skills/skills/zach-d-films/` (plus `vox/`, `kurzgesagt/`, `map-route/`). Keep breaking news, geopolitics, and finance anchored in real verified entity-matched photos & evidence docs (NEVER NSE for NPCI/UPI!).
- VIRALITY & RETENTION RULES (STRICT — overrides generic templates):
  * Ban boring openings: NEVER start voiceover with `"Dekhiye"`, `"Namaskar"`, or `"Aaj hum baat karenge"`. First **1.5 seconds** MUST be a sharp question, number shock, or personal-stakes hook.
  * Natural spoken Hinglish/Hindi: Use everyday words (`tariff`, `interim deal` / `antarim deal` — NEVER mistranslate as `aantarik`, `extra`, `tax`). Ban stiff textbook/DD-News words (`shulk`, `shunya atirikt`, `va`, `chinta ka vishay`).
  * Fast visual cuts + mandatory animated outro: Max **2.5-3.0s** per static camera/slide (zero 4-5s frozen frames). Keep the CTA card concise (**<= 3.5s**) and **rotate CTA backdrops** (`cream_poll_slip`, `editorial_verdict_card`, `split_headline_card`, `two_door_visual` — NEVER reuse 2 glowing doors every video). ALWAYS mount `<LiveEditionBrand showOutro={{true}} outroDurationSec={{2.2}} />` (`2.0-2.5s`) after the CTA/voiceover finishes — it CANNOT be omitted!
  * 3D Variety Lock: Max **1** bar-chart / cylinder / turntable 3D scene per video. Do NOT repeat spinning-cylinder + dashed-arc layouts across beats. Mix: real fetched `.glb` prop (`fetch_3d_asset.py`), `CutawayReveal3D` / `ExplodedView3D`, full-bleed verified editorial photo/B-roll, and bold kinetic typography.
- Tone & Pacing: Professor of How / FactTechz clarity + Shubhankar Mishra (News Book) conversational Hindi storytelling.
- Spoken Delivery (Human Touch, NO Flat News Bulletin): Write like you are explaining an intense story to a friend over chai - natural, warm, grounded North Indian (subtle UP-Bihar cadence, STRICTLY Hindi, NO Bhojpuri). NEVER start with a dry headline drop or filler opener. After the sharp 1.5s hook, use crisp conversational pivots in Devanagari such as: 'Ab zara sochiye...', 'Kahani mein asli mod yahin se aata hai...', 'Matlab saaf hai...'. Keep sentences short with natural spoken pauses (`...` and `,`) so TTS breathes like a real narrator.
- 1 Analogy + Max 3 Facts Rule: Explain ONE core mechanism clearly using a relatable everyday analogy (e.g., UPI ID vs ATM PIN). NO jargon dumps or 9-topic headline lists. Explain WHY/HOW it works or matters to an Indian viewer.
- Fact & Visual Accuracy: Double-check all numbers and chart percentages (peak-to-trough drop must match displayed price). Never show mismatched hardware/visuals (e.g., no classical supercomputers for quantum computing). Double-check tricky Hindi TTS words in `tts_devanagari` for natural pronunciation.
- Anti-Repetition Theme Rotation: NEVER reuse the same dark-slate/orange-cyan rounded card layout or color palette from the last 2 entries in `studio_v14/recent_styles.json`. Rotate across distinct aesthetics (Editorial Broadsheet Cream & Ink, Obsidian Gold, Midnight Blueprint, Crimson Breaking).
- Subtle Branding + Mandatory Animated Outro (NO static corner watermark):
  * Brief gliding pill at 0:01-0:04 & 1 mid-video beat: `LIVE EDITION | @newspaper.exclusive`
  * Subtle diegetic header/footer inside newspaper clippings, dossier cards, or phone mockups
  * Final beat ends on a punchy 1-line opinion-splitting comment question (`<= 3.5s`, rotating CTA style: cream poll slip / verdict card / split headline / 2-door visual) followed immediately by the mandatory animated **`<LiveEditionBrand showOutro={{true}} outroDurationSec={{2.2}} />`** Newspaper Exclusive outro (`2.0-2.5s`).

MANDATORY INSTRUCTIONS:
1. Read and follow EVERY step in:
   - studio_v14/BUILD_EPISODE_PLAYBOOK.md
   - studio_v14/EPISODE_DESIGN_RULES.md
   - studio_v14/recent_styles.json (rotate opening_hook_prop & 3D primitive combo)
2. 100% ZERO-COST stack only (NEVER use or suggest Sarvam, ElevenLabs, Pexels, Pixabay, or Firecrawl).
3. Emit live stage events via `studio_v14.telemetry.emit_event({qid}, stage, pct, msg)` during research, policy_check, audio, coding_tsx, tsc_fix, rendering, qa, packaging, uploading.
4. Run 5-agent disjoint research (`research_only=True`) -> `winner_bundle.json` (0 duplicate scrapes, `A5_verifier` drops `<2`).
5. Check `brain/vault_client.py` (`fetch_matching_vault_pack` / `download_pack_media`) FIRST for verified photos & clips, then supplement with live verified photos + clean `rembg` cutouts (inspect every image/cutout via `read_file`; reject watermarked/stock agencies).
6. Run `studio_v14.compliance_agent.evaluate_compliance(...)` BEFORE rendering:
   - If `BLOCK`, run 1 automatic rewrite (`rewrite_script_for_compliance`); if still `BLOCK`, stop, call `job_queue.py fail {qid} --error "compliance_BLOCK:..."`, and send an honest Telegram alert.
7. Pure `1.00x` `Puck` Hindi audio (`<= 58.0s`) using the 4-part viral retention arc (Hook 0-3s -> Stakes 3-12s -> Escalation/Twist 12-38s -> Payoff & Closing CTA):
   - `tts_devanagari`: 0 Latin letters, 0 Arabic digits. NEVER send `systemInstruction` or English style prompts to Gemini TTS.
   - `caption_text`: readable Arabic digits + joined Devanagari acronyms.
8. MANDATORY V2.1 AUTHENTIC NEWSPAPER HYBRID EPISODE: Build bespoke TSX episode matching one of the 8 theme packs (`ai_tech`, `geopolitics`, `cricket_sports`, `bollywood_ent`, `finance_business`, `breaking_disaster`, `india_stories`, `history_culture`):
   - **45-55% Real Verified Editorial Photos & Video Clips** (real people, CEOs, ministers, Indian shops/streets/Parliament/RBI, Media Vault clips) in crisp cream newspaper cutout frames, shutter flashes, bold stamps, and real face photos for quoted figures (never initials like `SN`).
   - **20-25% Crisp 2D/Isometric Motion Graphics & Data Cards** (alternate light cream newspaper beats with dark charcoal beats for punchy contrast).
   - **15-20% MAX AI Editorial 3D Stills** (`scripts/fetch_3d_still.py`) — abstract/unphotographable metaphors ONLY, never >2 consecutive AI stills, never for real places/people.
   - **Real 3D Quota (Explainer/Evergreen) vs Real Photo Mix (News):** For explainer/evergreen niches (`tech_ai`, `science_mystery`, `history_untold`, `india_stories`, `evergreen_bank`), **40-50% of video duration MUST be REAL animated 3D** (Blender GLB/diorama, R3F GLB/data rigs, or `depth3d_engine.py` parallax — static AI stills do NOT count, `PRIMITIVE_3D_BAN` strictly enforced!). For news/finance/geopolitics, anchor in **45-55% entity-verified editorial photos & clips** (never wrong-entity buildings like NSE for NPCI/UPI, never initials like `SN`).
   - Blend cleanly with crisp 2D editorial beats, real `VideoClipBeat`s (4-6s trimmed muted MP4s), `SocialPostCard`s, continuous Ken Burns motion on EVERY photo beat (max 2.5-3.0s per static camera/slide), concise CTA card (`<= 3.5s`, rotating backdrop style), AND ALWAYS mount `<LiveEditionBrand showOutro={{true}} outroDurationSec={{2.2}} />` (`2.0-2.5s` animated Newspaper Exclusive outro, cannot be omitted).
   - **Self-Improving Flywheel:** Reuse `src/studio_kit/` helpers (`AdaptiveCaptions`, `SegmentedProgress`, `StudioSfxTrigger`, `VideoClipBeat`, `NumberedCauseCards`, `MapPinPolaroid`, `AccountabilityStack`, `LiveEditionBrand`, `DiegeticMasthead`) without mutating `StudioKitEpisode.tsx` for one-off episodes. Zero SaaS boxes, zero dev/QA text, opens alive on frame 0-5.
9. Compile (`npx --no-install tsc --noEmit` -> exit 0), render `1080x1920 @ 30fps`, mux master WAV & compress with ffmpeg (`-c:v libx264 -crf 24 -preset medium -movflags +faststart -c:a aac -b:a 128k`, target `8-14 MB`, hard cap `18 MB` to protect Supabase/Telegram quota).
10. Boss QA Gate (`scripts/qa_gate.py`) + Top-30 Visual Benchmarking + dual-frame inspection:
    Run `python scripts/qa_gate.py --mp4 "<final_mp4_path>" --tsx "<episode_tsx>" --timeline "boardroom_output/<job_id>/timeline.json" --queue-id {qid} --voice-sec <voice_sec> --sources "boardroom_output/<job_id>/sources_used.txt" --dossier "boardroom_output/<job_id>/chapter_dossier.md" --audit "boardroom_output/<job_id>/audit_bundle.json" --niche "{niche}" {"--evergreen " if "[EVERGREEN_BANK]" in edit_instructions.upper() else ""}--report-out "boardroom_output/<job_id>/qa_gate_report.json"` AND inspect extracted `start+5f`, `mid-beat`, and final `2.5s` JPGs via `read_file`.
    Merge the Boss QA summary (`qa_status`, `verdict`, `boss_qa_score`, `boss_qa_min_score`, `subscores`, `critical_defects`, `warnings`, `fix_instructions`, `benchmark_refs`) directly into `compliance.json`!
    If Boss QA flags ANY fatal code (`WRONG_ENTITY_PHOTO`, `PRIMITIVE_3D_REJECT`, `DEAD_BLACK_VOID`, `LOW_REAL_3D_RATIO`, `BROKEN_EMOJI_OR_TINY_TEXT`) or `boss_qa_score < boss_qa_min_score`, fix cleanly before finalizing or finalize honestly as `WARN`/`QA_FAILED` so `local_hybrid_worker.py` triggers targeted self-fix retries (NEVER fake `PASS`!).
11. Run `studio_v14.seo_packager`: `extract_cover_frame`, `upload_cover_to_supabase`, `build_seo_package`, and `cleanup_old_assets(keep_latest=3)`.
12. Write `sources_used.txt`, save `compliance.json` (with Boss QA fields!), prepend entry to `studio_v14/recent_styles.json` (max 5), sync Supabase (`boardroom_engine/cloud_sync.py`).
13. Generate local `chapter_dossier.md` (`python scripts/story_dossier.py --job-dir "boardroom_output/<job_id>" --queue-id {qid} --runner antigravity_local --no-vault`).
14. Finalize Supabase queue row:
    python studio_v14/job_queue.py complete {qid} --status {final_status} --runner antigravity_local --job-id <job_id> --mb <size_mb> --sec <duration_sec> --cover-url "<url>" --compliance-status "<PASS|WARN|QA_FAILED>" --seo-file "<seo_package.json>" --compliance-file "<compliance.json>"
15. **DO NOT** run `--ship-meta`, `send_telegram_video`, or `archive_final_episode_to_vault` manually! Stop cleanly after Step 14 — `local_hybrid_worker.py` (`execute_one_job`) is the **SINGLE authoritative shipper** (prevents duplicate Telegram Vault uploads and handles Boss QA retries + final card delivery once!).
"""


def _write_prompt_file(queue_id: int, prompt_text: str) -> Path:
    PROMPTS_DIR.mkdir(parents=True, exist_ok=True)
    p = PROMPTS_DIR / f"queue_{queue_id}.md"
    p.write_text(prompt_text, encoding="utf-8")
    return p


def _extract_conversation_id(stdout: str) -> str:
    s = str(stdout or "").strip()
    if not s:
        return ""
    try:
        obj = json.loads(s)
        for key in ("conversation_id", "conversationId", "id"):
            if obj.get(key):
                return str(obj[key]).strip()
    except Exception:
        pass
    m = re.search(r"([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})", s, re.I)
    if m:
        return m.group(1)
    m2 = re.search(r"conversation[_ ]?id[\"'\s:=]+([A-Za-z0-9_-]{8,80})", s, re.I)
    return m2.group(1) if m2 else ""


def _build_launch_cmd(queue_id: int, prompt_file: Path, topic: str, job_type: str = "create") -> list[str]:
    tag = "edit" if job_type == "edit_episode" else "v15"
    safe_title = re.sub(r"[^A-Za-z0-9 _-]+", "", f"{tag} q{queue_id} {topic}")[:56].strip() or f"{tag}-q{queue_id}"
    one_line = (
        f"Read and execute the full assignment in {prompt_file} inside workspace {ROOT_DIR}. "
        f"When done, finalize episode_queue id {queue_id}."
    )
    model = str(os.environ.get("ANTIGRAVITY_MODEL") or "pro").strip() or "pro"
    return [str(AGENTAPI_BAT), "new-conversation", f"--model={model}", f"--title={safe_title}", one_line]


def _check_queue_row_status(queue_id: int) -> str:
    ok, _, data, _ = job_queue._rest_request("GET", job_queue.TABLE, f"id=eq.{int(queue_id)}&select=status&limit=1")
    if ok and isinstance(data, list) and data:
        return str(data[0].get("status") or "")
    return ""


def _parse_ls_host_port(addr: str) -> Optional[Tuple[str, int]]:
    """Parse ANTIGRAVITY_LS_ADDRESS ('host:port', '[::1]:port', or URL) into (host, port)."""
    raw = str(addr or "").strip()
    if not raw:
        return None
    if "://" in raw:
        raw = raw.split("://", 1)[1]
    raw = raw.split("/", 1)[0].strip()
    if raw.startswith("["):
        end_br = raw.find("]")
        if end_br == -1 or end_br + 1 >= len(raw) or raw[end_br + 1] != ":":
            return None
        host = raw[1:end_br].strip()
        port_s = raw[end_br + 2 :].strip()
    elif ":" in raw:
        host, port_s = raw.rsplit(":", 1)
        host = host.strip()
        port_s = port_s.strip()
    else:
        return None
    if not host or not port_s.isdigit():
        return None
    port = int(port_s)
    if not (1 <= port <= 65535):
        return None
    return host, port


def _is_ls_reachable(addr: str, timeout: float = 1.5) -> bool:
    """Quick TCP reachability check so stale ports never claim jobs or burn retries."""
    hp = _parse_ls_host_port(addr)
    if hp is None:
        return False
    host, port = hp
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def _resolve_agent_runtime_env(env: Dict[str, str]) -> Tuple[bool, Dict[str, str], str]:
    """Resolve Antigravity env vars with TCP reachability check and hub_*.json auto-discovery.

    Order:
      1. Live process os.environ (persists atomically to _state/agent_env.local only if reachable)
      2. Gitignored _state/agent_env.local (re-read fresh from disk on every call)
      3. .env (load_env())
      4. Newest TCP-reachable daemon/hub_*.json (updates _state/agent_env.local atomically)
    Never prints or logs tokens/secrets.
    """
    child_env = os.environ.copy()
    live_addr = str(child_env.get("ANTIGRAVITY_LS_ADDRESS") or "").strip()
    live_csrf = str(child_env.get("ANTIGRAVITY_CSRF_TOKEN") or "").strip()
    live_proj = str(child_env.get("ANTIGRAVITY_PROJECT_ID") or "").strip()
    if live_addr and live_csrf and _is_ls_reachable(live_addr, timeout=1.5):
        _persist_agent_env_local(live_addr, live_csrf, live_proj)
        return True, child_env, "antigravity_env_ready"

    cached = _read_agent_env_local()
    cand_addr = str(cached.get("ANTIGRAVITY_LS_ADDRESS") or env.get("ANTIGRAVITY_LS_ADDRESS") or "").strip()
    cand_csrf = str(cached.get("ANTIGRAVITY_CSRF_TOKEN") or env.get("ANTIGRAVITY_CSRF_TOKEN") or "").strip()
    cand_proj = str(cached.get("ANTIGRAVITY_PROJECT_ID") or env.get("ANTIGRAVITY_PROJECT_ID") or "").strip()
    if cand_addr and cand_csrf and _is_ls_reachable(cand_addr, timeout=1.5):
        child_env["ANTIGRAVITY_LS_ADDRESS"] = cand_addr
        child_env["ANTIGRAVITY_CSRF_TOKEN"] = cand_csrf
        if cand_proj:
            child_env["ANTIGRAVITY_PROJECT_ID"] = cand_proj
        return True, child_env, "antigravity_env_ready"

    hub_hit = _discover_live_hub(timeout=1.5)
    if hub_hit is not None:
        hub_addr, hub_csrf = hub_hit
        _persist_agent_env_local(hub_addr, hub_csrf, cand_proj or live_proj)
        child_env["ANTIGRAVITY_LS_ADDRESS"] = hub_addr
        child_env["ANTIGRAVITY_CSRF_TOKEN"] = hub_csrf
        eff_proj = cand_proj or live_proj or str(cached.get("ANTIGRAVITY_PROJECT_ID") or "")
        if eff_proj:
            child_env["ANTIGRAVITY_PROJECT_ID"] = eff_proj
        return True, child_env, f"hub_discovered:{hub_addr}"

    if not (cand_addr or live_addr) or not (cand_csrf or live_csrf):
        missing = [
            name
            for name, ok in (("ANTIGRAVITY_LS_ADDRESS", bool(cand_addr or live_addr)), ("ANTIGRAVITY_CSRF_TOKEN", bool(cand_csrf or live_csrf)))
            if not ok
        ]
        return False, child_env, f"missing:{','.join(missing)}"
    return False, child_env, f"unreachable:{cand_addr or live_addr or 'no_hub_reachable'}"


def _actionable_missing_env_msg(reason: str) -> str:
    return (
        f"Antigravity agentapi unreachable ({reason}). "
        "Start local_hybrid_worker.py from an Antigravity IDE terminal (which auto-sets "
        "ANTIGRAVITY_LS_ADDRESS and ANTIGRAVITY_CSRF_TOKEN), or add them to .env, "
        "or switch the job to runner_preference='github' to render on GitHub Actions."
    )


def evaluate_activity_timeout(
    elapsed_sec: float,
    idle_activity_sec: float,
    *,
    safety_ceiling_sec: float = JOB_TIMEOUT_SEC,
    stall_timeout_sec: float = STALL_TIMEOUT_SEC,
) -> Tuple[bool, str]:
    """Pure timeout decision: abort ONLY on safety ceiling (6h / format ceiling) OR true stall (>45m idle)."""
    if float(elapsed_sec) >= float(safety_ceiling_sec):
        return True, f"safety_ceiling_exceeded({int(elapsed_sec)}s>={int(safety_ceiling_sec)}s)"
    if float(idle_activity_sec) >= float(stall_timeout_sec):
        return True, f"stall_no_progress({int(idle_activity_sec)}s>={int(stall_timeout_sec)}s)"
    return False, "active"


def _latest_job_activity_mtime() -> float:
    newest = WORKER_LOG_FILE.stat().st_mtime if WORKER_LOG_FILE.is_file() else 0.0
    for rel in ("boardroom_output", "v3_output", "engines/blender_3d"):
        bp = ROOT_DIR / rel
        if not bp.is_dir():
            continue
        try:
            base_depth = len(bp.parts)
            for cur_root, dirs, files in os.walk(bp):
                cp = Path(cur_root)
                if len(cp.parts) - base_depth >= 3:
                    dirs[:] = []
                for fn in files:
                    try:
                        mt = (cp / fn).stat().st_mtime
                        if mt > newest:
                            newest = mt
                    except OSError:
                        pass
        except OSError:
            pass
    return newest


def cleanup_heavy_intermediates(job_dir: Path, *, dry_run: bool = False) -> Dict[str, Any]:
    """Remove heavy frame dumps & raw_video.mp4 after safe upload or terminal fail, preserving final MP4/dossier/logs."""
    jd = Path(job_dir)
    removed_dirs: list[str] = []
    removed_files: list[str] = []
    if not jd.is_dir():
        return {"ok": True, "removed_dirs": removed_dirs, "removed_files": removed_files}

    keep_names = {"qa_gate_report.json", "compliance.json", "seo_package.json", "chapter_dossier.md", "sources_used.txt", "audit_bundle.json", "timings.json", "cover.jpg"}
    for child in list(jd.iterdir()):
        low = child.name.lower()
        if child.is_dir() and any(low.startswith(pref) or pref in low for pref in ("frames", "cycles_frames", "png_frames", "_render_tmp")):
            if not dry_run:
                shutil.rmtree(child, ignore_errors=True)
            removed_dirs.append(child.name)
        elif child.is_file():
            if low in keep_names or low.endswith("_final.mp4") or low.endswith(".log"):
                continue
            if low == "raw_video.mp4" or low.endswith(".exr"):
                if not dry_run:
                    try:
                        child.unlink(missing_ok=True)
                    except OSError:
                        pass
                removed_files.append(child.name)
    return {"ok": True, "removed_dirs": removed_dirs, "removed_files": removed_files}


def _poll_agent_until_done(
    conv_id: str,
    queue_id: int,
    child_env: Optional[Dict[str, str]] = None,
    timeout_sec: int = JOB_TIMEOUT_SEC,
    *,
    stall_sec: int = STALL_TIMEOUT_SEC,
    orchestrator: Any = None,
    activity_fn: Any = None,
) -> Tuple[str, str]:
    start_mono = time.monotonic()
    last_activity_mono = start_mono
    act_fn = activity_fn or _latest_job_activity_mtime
    last_mtime = float(act_fn() or 0.0)
    last_card_refresh = start_mono
    last_state = "running"

    while True:
        now_m = time.monotonic()
        elapsed = now_m - start_mono
        cur_mtime = float(act_fn() or 0.0)
        if cur_mtime > last_mtime:
            last_mtime = cur_mtime
            last_activity_mono = now_m

        q_status = _check_queue_row_status(queue_id)
        if q_status in TERMINAL_OK_STATUSES:
            return "completed", f"queue_status={q_status}"
        if q_status == "failed":
            return "failed", "queue_marked_failed"

        should_abort, abort_reason = evaluate_activity_timeout(
            elapsed,
            now_m - last_activity_mono,
            safety_ceiling_sec=timeout_sec,
            stall_timeout_sec=stall_sec,
        )
        if should_abort:
            return "timeout", f"{abort_reason}_last={last_state}"

        try:
            res = subprocess.run(
                [str(AGENTAPI_BAT), "get-conversation-metadata", conv_id],
                env=child_env,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=30,
                creationflags=_NO_WIN,
            )
            raw = (res.stdout or "") + "\n" + (res.stderr or "")
            if res.returncode == 0:
                low = raw.lower()
                if any(k in low for k in ('"state": "idle"', '"status": "idle"', '"run_state": "idle"', '"completed"', "status: idle")):
                    q_status = _check_queue_row_status(queue_id)
                    if q_status in TERMINAL_OK_STATUSES:
                        return "completed", f"queue_status={q_status}"
                    return "idle_without_complete", f"conv={conv_id}_idle_qstatus={q_status or 'unknown'}"
                if any(k in low for k in ('"state": "failed"', '"state": "error"', '"status": "error"')):
                    return "agent_error", raw[:260]
                last_state = "running"
            else:
                last_state = f"meta_rc_{res.returncode}"
        except Exception as exc:
            last_state = f"meta_exc_{type(exc).__name__}"

        if orchestrator is not None and (now_m - last_card_refresh) >= 120.0:
            last_card_refresh = now_m
            try:
                orchestrator.transition("Visual Producer", "active", detail=f"{int(elapsed // 60)}m elapsed", stage="rendering", progress_pct=min(85, 25 + int(elapsed // 60)))
            except Exception:
                pass

        time.sleep(META_POLL_SEC)


class _KeepSystemAwake:
    """Keep Windows awake during active renders while allowing the display to turn off."""

    ES_CONTINUOUS = 0x80000000
    ES_SYSTEM_REQUIRED = 0x00000001

    def __init__(self) -> None:
        self._active = False

    def __enter__(self) -> "_KeepSystemAwake":
        if os.name == "nt":
            try:
                import ctypes

                ctypes.windll.kernel32.SetThreadExecutionState(
                    self.ES_CONTINUOUS | self.ES_SYSTEM_REQUIRED
                )
                self._active = True
                print("[LOCAL-WORKER] Sleep-inhibit ON (ES_SYSTEM_REQUIRED; screen may turn off)", flush=True)
            except Exception as exc:
                print(f"[LOCAL-WORKER WARN] Sleep-inhibit unavailable: {type(exc).__name__}", flush=True)
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        if self._active:
            try:
                import ctypes

                ctypes.windll.kernel32.SetThreadExecutionState(self.ES_CONTINUOUS)
                print("[LOCAL-WORKER] Sleep-inhibit OFF", flush=True)
            except Exception:
                pass
            self._active = False


def _inspect_boss_qa_after_complete(queue_id: int, env: Dict[str, str]) -> Dict[str, Any]:
    """Read Boss QA status, score, retry count, failing beats, and fix instructions after an Antigravity render completes."""
    res: Dict[str, Any] = {
        "passed": True,
        "retry_count": 0,
        "fix_instructions": [],
        "failing_beats": [],
        "reason": "ok",
        "job_id": "",
        "topic": "",
        "already_notified": False,
        "score": None,
    }
    try:
        bqa_min = int(job_queue.get_setting("boss_qa_min_score", 85, env=env) or 85)
    except Exception:
        bqa_min = 85
    try:
        ok_r, _, rows, _ = job_queue._rest_request(
            "GET",
            job_queue.TABLE,
            f"id=eq.{int(queue_id)}&select=job_id,topic,compliance_status,compliance_json,seo_json&limit=1",
            env=env,
        )
        if not (ok_r and isinstance(rows, list) and rows):
            return res
        row0 = rows[0]
        comp_st = str(row0.get("compliance_status") or "").strip().upper()
        comp_j = row0.get("compliance_json") if isinstance(row0.get("compliance_json"), dict) else {}
        seo_j = row0.get("seo_json") if isinstance(row0.get("seo_json"), dict) else {}
        res["job_id"] = str(row0.get("job_id") or "").strip()
        res["topic"] = str(row0.get("topic") or "").strip()
        res["retry_count"] = int(seo_j.get("boss_qa_retry_count") or 0)
        res["already_notified"] = bool(seo_j.get("review_notified_at") or seo_j.get("tg_review_msg_id"))
        res["score"] = comp_j.get("boss_qa_score")

        passed, reason = should_archive_evergreen_bank(comp_st, comp_j, min_score=bqa_min)
        # Do not force retry loops on legacy jobs lacking Boss QA score unless explicitly marked QA_FAILED / defects
        if not passed and reason == "missing_boss_qa_score" and comp_st == "PASS":
            res["passed"] = True
            res["reason"] = "legacy_pass_no_score"
            return res
        res["passed"] = passed
        res["reason"] = reason
        fixes: list[str] = []
        fbeats: list[int] = []
        for src in (comp_j, comp_j.get("boss_qa"), comp_j.get("qa_gate")):
            if isinstance(src, dict):
                for fb in (src.get("failing_beats") or []):
                    try:
                        fbi = int(fb)
                        if 1 <= fbi <= 40 and fbi not in fbeats:
                            fbeats.append(fbi)
                    except Exception:
                        pass
                for fx in (src.get("fix_instructions") or []):
                    s = str(fx).strip()
                    if s and s not in fixes:
                        fixes.append(s)
                if not fixes:
                    for df in (src.get("critical_defects") or []):
                        s = str(df).strip()
                        if s and s not in fixes:
                            fixes.append(f"Fix defect: {s}")
        if not fixes and not passed:
            fixes.append(f"Fix Boss QA failure ({reason}) and re-run scripts/qa_gate.py.")
        res["fix_instructions"] = fixes[:8]
        res["failing_beats"] = sorted(fbeats)[:10]
    except Exception as exc:
        print(f"[LOCAL-WORKER WARN] Boss QA inspect skipped: {type(exc).__name__}", flush=True)
    return res


def execute_one_job(job: Dict[str, Any], env: Dict[str, str]) -> int:
    qid = int(job["id"])
    jtype = str(job.get("job_type") or "create")
    topic = str(job.get("topic") or "Untitled")
    niche = str(job.get("niche") or "breaking_news")
    approval_mode = job_queue.get_approval_mode(env=env)
    is_evergreen = "[EVERGREEN_BANK]" in str(job.get("edit_instructions") or "").upper() or (
        isinstance(job.get("seo_json"), dict) and bool(job["seo_json"].get("is_evergreen_bank"))
    )

    from scripts.agent_orchestrator import AgentOrchestrator, is_quiet_hours_ist
    from scripts.format_router import count_heavy_used_today_ist, get_max_heavy_per_day, route_job_format

    quiet_now = is_quiet_hours_ist()
    heavy_today = 0
    try:
        ok_ht, _, ht_rows, _ = job_queue._rest_request("GET", job_queue.TABLE, "select=id,status,created_at,seo_json,edit_instructions&order=id.desc&limit=40", env=env)
        if ok_ht and isinstance(ht_rows, list):
            heavy_today = count_heavy_used_today_ist(ht_rows, exclude_queue_id=qid)
    except Exception:
        pass
    gs_state = job_queue.get_setting("growth_strategy_state", None, env=env)
    routed = route_job_format(
        topic,
        niche,
        heavy_used_today=heavy_today,
        max_heavy_per_day=get_max_heavy_per_day(env, default=1),
        growth_strategy=gs_state if isinstance(gs_state, dict) else None,
    )
    format_ceiling_sec = int(routed.get("ceiling_sec") or JOB_TIMEOUT_SEC)
    try:
        from scripts.social_sync import persist_review_metadata
        persist_review_metadata(qid, {"format_id": routed["format_id"], "format_ceiling_sec": format_ceiling_sec}, env=env)
    except Exception:
        pass

    orch = AgentOrchestrator(qid, topic, env, format_id=routed["format_id"])
    print(f"[LOCAL-WORKER] Claimed queue_id={qid} ({jtype}/{routed['niche']}/{routed['format_id']}) ceiling={format_ceiling_sec}s quiet={quiet_now} topic={topic}", flush=True)
    orch.start(stage="coding_tsx", progress_pct=5)

    hb = HeartbeatLoop(qid, interval_sec=HEARTBEAT_SEC)
    with _KeepSystemAwake():
        hb.start()
        try:
            if not AGENTAPI_BAT.is_file():
                msg = f"[LOCAL v16] agentapi.bat missing at {AGENTAPI_BAT}. Releasing #{qid} for GH fallback."
                job_queue.mark_failed(qid, "agentapi_bat_missing", release_to_pending=True, env=env)
                orch.transition("Super Brain", "failed", detail="agentapi missing", stage="error", progress_pct=0)
                if not quiet_now:
                    send_telegram_alert(msg, env=env)
                return 1

            env_ready, child_env, env_reason = _resolve_agent_runtime_env(env)
            if not env_ready:
                action_msg = _actionable_missing_env_msg(env_reason)
                print(f"[LOCAL-WORKER] {action_msg}", flush=True)
                job_queue.mark_failed(qid, env_reason, release_to_pending=True, env=env)
                orch.transition("Super Brain", "failed", detail=env_reason[:40], stage="error", progress_pct=0)
                if not quiet_now:
                    send_telegram_alert(f"[LOCAL v16] #{qid} re-queued: {action_msg}", env=env)
                return 1

            orch.transition("Super Brain", "done", detail=routed["format_id"], stage="research", progress_pct=8)
            orch.transition("Growth Agent", "done", detail=f"slots={','.join(routed['recommended_slots_ist'])}", stage="research", progress_pct=10)
            orch.transition("Scout Agent", "done", detail="verified", stage="research", progress_pct=12)

            try:
                from scripts.viral_brain import sync_learnings_to_md
                sync_res = sync_learnings_to_md(
                    str(env.get("SUPABASE_URL") or ""),
                    str(env.get("SUPABASE_SERVICE_ROLE_KEY") or env.get("SUPABASE_KEY") or ""),
                    out_path=str(ROOT_DIR / "memory" / "learnings_live.md"),
                )
                print(f"[LOCAL-WORKER] learnings_live sync ok={sync_res.get('ok')} count={sync_res.get('count', 0)}", flush=True)
            except Exception as sync_exc:
                print(f"[LOCAL-WORKER WARN] learnings_live sync skipped: {type(sync_exc).__name__}", flush=True)

            max_boss_qa_retries = 2
            qa_fix_instructions: Optional[list[str]] = None
            qa_failing_beats: list[int] = []
            retry_attempt = 0

            while True:
                prompt_file = _write_prompt_file(
                    qid,
                    build_episode_prompt(
                        job,
                        approval_mode=approval_mode,
                        qa_fix_instructions=qa_fix_instructions,
                        retry_attempt=retry_attempt,
                        failing_beats=qa_failing_beats,
                    ),
                )
                cmd = _build_launch_cmd(qid, prompt_file, topic, job_type=jtype)
                if retry_attempt == 0:
                    if not is_quiet_hours_ist():
                        send_telegram_alert(
                            f"[LOCAL v16] Started queue #{qid} ({jtype}/{routed['format_id']})\nTopic: {topic}\nNiche: {routed['niche']}\nApproval: {approval_mode}",
                            env=env,
                        )
                else:
                    if not is_quiet_hours_ist():
                        send_telegram_alert(
                            f"[LOCAL v16] Boss QA self-fix retry {retry_attempt}/{max_boss_qa_retries} for #{qid}\nFixes: {'; '.join((qa_fix_instructions or [])[:3])[:260]}",
                            env=env,
                        )

                try:
                    proc = subprocess.run(cmd, cwd=str(ROOT_DIR), env=child_env, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=90, creationflags=_NO_WIN)
                except Exception as exc:
                    reason = f"agentapi_launch_exception:{type(exc).__name__}:{str(exc)[:180]}"
                    job_queue.mark_failed(qid, reason, release_to_pending=True, env=env)
                    orch.transition("Script Director", "failed", detail="launch exc", stage="error", progress_pct=10)
                    if not (is_quiet_hours_ist() and is_evergreen):
                        send_telegram_alert(f"[LOCAL v16] Desktop app unreachable for #{qid}: {reason}. Re-queued.", env=env)
                    return 1

                combined = ((proc.stdout or "") + "\n" + (proc.stderr or "")).strip()
                if proc.returncode != 0:
                    reason = f"agentapi_rc_{proc.returncode}:{combined[:240]}"
                    job_queue.mark_failed(qid, reason, release_to_pending=True, env=env)
                    orch.transition("Script Director", "failed", detail=f"rc_{proc.returncode}", stage="error", progress_pct=10)
                    if not (is_quiet_hours_ist() and is_evergreen):
                        send_telegram_alert(f"[LOCAL v16] Launch failed for #{qid}: {reason}. Re-queued.", env=env)
                    return 1

                conv_id = _extract_conversation_id(combined)
                if not conv_id:
                    reason = f"no_conversation_id_parsed:{combined[:220]}"
                    job_queue.mark_failed(qid, reason, release_to_pending=True, env=env)
                    orch.transition("Script Director", "failed", detail="no conv id", stage="error", progress_pct=10)
                    if not (is_quiet_hours_ist() and is_evergreen):
                        send_telegram_alert(f"[LOCAL v16] Could not parse conversation_id for #{qid}: {reason}", env=env)
                    return 1

                orch.transition("Script Director", "done", detail=f"attempt {retry_attempt}", stage="coding_tsx", progress_pct=18)
                orch.transition("Visual Producer", "active", detail=f"{routed['format_id']}", stage="rendering", progress_pct=25)
                outcome, detail = _poll_agent_until_done(
                    conv_id,
                    qid,
                    child_env=child_env,
                    timeout_sec=format_ceiling_sec,
                    stall_sec=STALL_TIMEOUT_SEC,
                    orchestrator=orch,
                )
                print(f"[LOCAL-WORKER] Finished queue_id={qid} attempt={retry_attempt} outcome={outcome} detail={detail}", flush=True)

                if outcome == "timeout":
                    _cur_st = ""
                    try:
                        _u = str(env.get("SUPABASE_URL") or "").strip().rstrip("/")
                        _k = str(env.get("SUPABASE_SERVICE_ROLE_KEY") or env.get("SUPABASE_KEY") or "").strip()
                        if _u and _k:
                            _cr = httpx.get(f"{_u}/rest/v1/episode_queue?id=eq.{qid}&select=status&limit=1", headers={"apikey": _k, "Authorization": f"Bearer {_k}"}, timeout=10.0)
                            if _cr.status_code == 200 and _cr.json():
                                _cur_st = str(_cr.json()[0].get("status") or "")
                    except Exception:
                        pass
                    if _cur_st in TERMINAL_OK_STATUSES:
                        outcome = "completed"
                    else:
                        job_queue.mark_failed(qid, f"timeout:{detail}", release_to_pending=False, env=env)
                        orch.transition("Visual Producer", "failed", detail="stall/ceiling", stage="error", progress_pct=50)
                        if not (is_quiet_hours_ist() and is_evergreen):
                            send_telegram_alert(f"[LOCAL v16] Timeout/Stall on #{qid} ({topic}): {detail}. conv={conv_id}.", env=env)
                            send_call_alert("fail", f"Queue {qid} failed while rendering. Please check Telegram for details.", env=env)
                        return 1

                if outcome != "completed":
                    job_queue.mark_failed(qid, f"{outcome}:{detail}", release_to_pending=False, env=env)
                    orch.transition("Visual Producer", "failed", detail=outcome[:30], stage="error", progress_pct=50)
                    if not (is_quiet_hours_ist() and is_evergreen):
                        send_telegram_alert(f"[LOCAL v16] Stopped without completion on #{qid} ({topic}): {outcome} ({detail})", env=env)
                        send_call_alert("fail", f"Queue {qid} failed while rendering. Please check Telegram for details.", env=env)
                    return 1

                orch.transition("Visual Producer", "done", detail="rendered", stage="qa", progress_pct=78)
                orch.transition("Audio Engineer", "done", detail="muxed", stage="qa", progress_pct=84)
                orch.transition("Boss QA & Publisher", "active", detail="checking", stage="qa", progress_pct=90)

                qa_chk = _inspect_boss_qa_after_complete(qid, env)
                if (not qa_chk["passed"]) and (not qa_chk["already_notified"]) and max(retry_attempt, qa_chk["retry_count"]) < max_boss_qa_retries:
                    retry_attempt = max(retry_attempt, qa_chk["retry_count"]) + 1
                    qa_fix_instructions = qa_chk["fix_instructions"]
                    qa_failing_beats = list(qa_chk.get("failing_beats") or [])
                    try:
                        from scripts.social_sync import persist_review_metadata
                        persist_review_metadata(qid, {"boss_qa_retry_count": retry_attempt, "last_failing_beats": qa_failing_beats}, env=env)
                    except Exception:
                        pass
                    job_queue._rest_request(
                        "PATCH",
                        job_queue.TABLE,
                        f"id=eq.{qid}",
                        body={"status": "claimed_local", "heartbeat_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")},
                        env=env,
                    )
                    print(f"[LOCAL-WORKER] Boss QA failed ({qa_chk['reason']}, beats={qa_failing_beats}) — triggering targeted beat-level retry {retry_attempt}/{max_boss_qa_retries}", flush=True)
                    continue

                if not qa_chk["passed"]:
                    # Exhausted beat-level retries: hold awaiting_approval with bank_ready=False and exact defect log
                    try:
                        from scripts.social_sync import persist_review_metadata
                        persist_review_metadata(
                            qid,
                            {
                                "bank_ready": False,
                                "qa_hold_reason": str(qa_chk.get("reason") or "qa_failed")[:240],
                                "defect_log": list(qa_chk.get("fix_instructions") or [])[:6],
                                "last_failing_beats": list(qa_chk.get("failing_beats") or []),
                            },
                            env=env,
                        )
                    except Exception:
                        pass

                ship_res: Dict[str, Any] = {}
                if not qa_chk["already_notified"]:
                    ship_res = ship_temp_video_and_buttons(qid, qa_chk["job_id"], Path(""), qa_chk["topic"] or topic, env)
                orch.transition("Boss QA & Publisher", "done", detail="PASS" if qa_chk["passed"] else "HOLD", stage="done", progress_pct=100)

                # Cleanup heavy intermediate Cycles/PNG dumps & raw_video.mp4 after safe upload
                if qa_chk.get("job_id") and (ship_res.get("vault_ok") or ship_res.get("bucket_ok") or qa_chk["already_notified"]):
                    jdir = ROOT_DIR / "boardroom_output" / str(qa_chk["job_id"]).strip()
                    if jdir.is_dir():
                        cleanup_heavy_intermediates(jdir)

                if is_quiet_hours_ist():
                    v_cid = str(env.get("TELEGRAM_VAULT_CHANNEL_ID") or "")
                    v_mid = 0
                    try:
                        ok_s, _, sr, _ = job_queue._rest_request("GET", job_queue.TABLE, f"id=eq.{qid}&select=seo_json&limit=1", env=env)
                        if ok_s and isinstance(sr, list) and sr and isinstance(sr[0].get("seo_json"), dict):
                            v_cid = str(sr[0]["seo_json"].get("vault_channel_id") or v_cid)
                            v_mid = int(sr[0]["seo_json"].get("vault_video_msg_id") or 0)
                    except Exception:
                        pass
                    orch.send_quiet_completion_summary(
                        status_label="PASS" if qa_chk["passed"] else "HOLD",
                        vault_channel_id=v_cid,
                        vault_msg_id=v_mid,
                    )
                seo_packager.cleanup_old_assets(keep_latest=3)
                return 0
        except Exception as exc:
            tb_txt = traceback.format_exc()
            print(f"[LOCAL-WORKER CRASH] queue_id={qid}\n{tb_txt}", flush=True)
            reason = f"local_worker_crash:{type(exc).__name__}:{str(exc)[:220]}"
            try:
                job_queue.mark_failed(qid, reason, release_to_pending=True, env=env)
            except Exception:
                pass
            try:
                send_telegram_alert(f"[LOCAL v16] Worker crash on #{qid} ({topic}): {reason}. Released cleanly.", env=env)
                send_call_alert("crash", "Newspaper Exclusive worker crashed. Please check your laptop or Telegram.", env=env)
            except Exception:
                pass
            return 1
        finally:
            hb.stop()


def print_optional_schtasks_note() -> None:
    print("\n--- OPTIONAL WINDOWS WAKE TASK (NOT AUTO-REGISTERED) ---")
    print("Run once in cmd/PowerShell if you want daily 14:00 IST wake runs:")
    print(f"  {OPTIONAL_SCHTASKS_CMD}")
    print("Then in Task Scheduler -> ShortsEmpireHybridWorker -> Properties -> Conditions ->")
    print("  [x] Wake the computer to run this task  (enable 'Allow wake timers' when plugged in under Power Options).")
    print("--------------------------------------------------------\n")


def run_dry_run(env: Dict[str, str]) -> int:
    sb_ok, sb_info = job_queue.is_configured(env)
    bat_ok = AGENTAPI_BAT.is_file()
    lock = SingleJobLock()
    lock_ok, lock_info = lock.acquire()
    if lock_ok:
        lock.release()

    cleanup_preview = seo_packager.cleanup_old_assets(keep_latest=3, dry_run=True)
    sample_create = {"id": 0, "job_type": "create", "topic": "DRY RUN: India Semiconductor Fab 2026", "niche": "tech_ai"}
    sample_edit = {
        "id": 0,
        "job_type": "edit_episode",
        "target_job_id": "ed_20261221_upi_canada_bespoke",
        "topic": "India Canada UPI Edit",
        "niche": "finance_policy",
        "edit_instructions": "Make Beat 03 headline larger and add warmer scrim behind Beat 01 title.",
    }
    env_ready, child_env, env_reason = _resolve_agent_runtime_env(env)
    w_stat = job_queue.get_local_worker_status(env=env) if sb_ok else {"online": False, "reason": "no_supabase"}
    agy_found = bool(shutil.which("agy"))
    print("[LOCAL-WORKER DRY-RUN]")
    print(f"  worker_id      : {_worker_id()}")
    print(f"  supabase_cfg   : {'OK' if sb_ok else 'MISSING'} ({sb_info})")
    print(f"  worker_hb      : online={w_stat.get('online')} reason={w_stat.get('reason')} age_sec={w_stat.get('age_sec')}")
    print(f"  agentapi_bat   : {'OK' if bat_ok else 'MISSING'} ({AGENTAPI_BAT})")
    print(f"  ls_env_ready   : {'OK' if env_ready else 'MISSING'} (addr_set={bool(child_env.get('ANTIGRAVITY_LS_ADDRESS'))}, csrf_set={bool(child_env.get('ANTIGRAVITY_CSRF_TOKEN'))}, reason={env_reason})")
    print(f"  agy_cli_path   : {'FOUND' if agy_found else 'NOT_IN_PATH'}")
    print(f"  lock_test      : {'OK' if lock_ok else 'FAIL'} ({lock_info})")
    if not env_ready:
        print(f"  NOTE           : {_actionable_missing_env_msg(env_reason)}")
    print(f"  tg_configured  : {'OK' if (env.get('TELEGRAM_BOT_TOKEN') and env.get('TELEGRAM_CHAT_ID')) else 'MISSING'}")
    print(f"  cleanup_dryrun : would_prune_dirs={len(cleanup_preview['removed_dirs'])} files={len(cleanup_preview['removed_files'])}")
    print(f"  create_cmd     : {_build_launch_cmd(0, PROMPTS_DIR / 'dry_create.md', sample_create['topic'], 'create')}")
    print(f"  edit_cmd       : {_build_launch_cmd(0, PROMPTS_DIR / 'dry_edit.md', sample_edit['topic'], 'edit_episode')}")
    print("\n--- CREATE PROMPT PREVIEW (FIRST 12 LINES) ---")
    print("\n".join(build_episode_prompt(sample_create).splitlines()[:12]))
    print("\n--- EDIT PROMPT PREVIEW (FIRST 10 LINES) ---")
    print("\n".join(build_episode_prompt(sample_edit).splitlines()[:10]))
    print_optional_schtasks_note()
    return 0 if (bat_ok and lock_ok) else 1


def circuit_breaker_backoff_sec(consecutive_failures: int) -> int:
    """Exponential backoff after 3+ consecutive API/Supabase/network errors (5m -> 15m -> 30m)."""
    n = int(consecutive_failures or 0)
    if n < 3:
        return 0
    if n == 3:
        return 300
    if n == 4:
        return 900
    return 1800


def _get_idle_seconds() -> float:
    if os.name != "nt":
        return 0.0
    try:
        class _LASTINPUTINFO(ctypes.Structure):
            _fields_ = [("cbSize", ctypes.c_uint), ("dwTime", ctypes.c_uint)]
        lii = _LASTINPUTINFO()
        lii.cbSize = ctypes.sizeof(_LASTINPUTINFO)
        if ctypes.windll.user32.GetLastInputInfo(ctypes.byref(lii)):
            ms = (ctypes.windll.kernel32.GetTickCount() - lii.dwTime) & 0xFFFFFFFF
            return float(ms) / 1000.0
    except Exception:
        pass
    return 0.0


def is_within_night_batch_ist(now_dt: Optional[datetime] = None, window_cfg: Optional[Dict[str, str]] = None) -> bool:
    ist_tz = timezone(timedelta(hours=5, minutes=30))
    now_ist = (now_dt or datetime.now(timezone.utc)).astimezone(ist_tz)
    cfg = window_cfg if isinstance(window_cfg, dict) else {"start": "22:00", "end": "06:00"}
    def _hm(s: Any, fb: int) -> int:
        m = re.match(r"^\s*(\d{1,2}):(\d{2})\s*$", str(s or ""))
        return (int(m.group(1)) * 60 + int(m.group(2))) if m else fb
    start_m = _hm(cfg.get("start"), 22 * 60)
    end_m = _hm(cfg.get("end"), 6 * 60)
    cur_m = now_ist.hour * 60 + now_ist.minute
    if start_m > end_m:
        return cur_m >= start_m or cur_m < end_m
    return start_m <= cur_m < end_m


def should_trigger_evergreen_bank(
    *,
    on_ac: bool,
    paused: bool,
    higher_priority_pending: int,
    idle_sec: float,
    bank_count: int,
    bank_cap: int = 30,
    idle_minutes: float = 10.0,
) -> bool:
    """Strictly allow Evergreen Bank render ONLY on AC + unpaused + idle>=10m + empty higher priorities + count<cap."""
    return (
        bool(on_ac)
        and (not bool(paused))
        and int(higher_priority_pending or 0) == 0
        and float(idle_sec or 0.0) >= float(idle_minutes) * 60.0
        and int(bank_count or 0) < int(bank_cap or 30)
    )


EVERGREEN_TOPIC_POOL: list[Tuple[str, str]] = [
    ("How India's UPI handles 500 million transactions a day in 2 seconds", "tech_ai"),
    ("Inside the engineering of India's Chenab Rail Bridge (world's highest)", "india_stories"),
    ("Why submarine internet cables never break under ocean pressure", "tech_ai"),
    ("The untold 1971 operation behind INS Vikrant in the Bay of Bengal", "history_untold"),
    ("How ISRO slingshots spacecraft to Mars using almost zero fuel", "science_mystery"),
    ("Why the Strait of Hormuz controls India's petrol price", "india_geopolitics"),
    ("How a single bug in 1996 destroyed the $500M Ariane 5 rocket", "history_untold"),
    ("How India's Aadhaar biometric deduplication checks 1.4 billion records", "tech_ai"),
    ("Why airplanes fly in curved arcs instead of straight lines on maps", "science_mystery"),
    ("The hidden psychology behind how UPI QR scams trick educated users", "finance_business"),
    ("How gold bars stay locked in RBI's high-security vaults", "finance_business"),
    ("Why Japan's bullet trains almost never derail during earthquakes", "tech_ai"),
    ("How deep-sea oil rigs survive 100-foot cyclone waves", "india_stories"),
    ("The secret engineering behind Delhi Metro's underground tunneling", "india_stories"),
    ("How GPS satellites measure your exact location to within 3 meters", "tech_ai"),
    ("Why containers transformed world trade more than airplanes", "finance_business"),
    ("The 2004 Indian Ocean tsunami: how pressure sensors now save lives", "history_untold"),
    ("How modern ATM cash cassettes foil theft with ink bombs", "finance_business"),
    ("Why lithium batteries suddenly catch fire (thermal runaway explained)", "science_mystery"),
    ("How India built its nuclear-powered submarine INS Arihant", "india_geopolitics"),
    ("Why ancient stepwells in Rajasthan stay 10 degrees cooler in summer", "history_untold"),
    ("How semiconductor lithography prints transistors smaller than a virus", "tech_ai"),
    ("Why the Rupee-Dollar exchange rate moves every second", "finance_business"),
    ("How Konkan Railway carved 91 tunnels through the Western Ghats", "india_stories"),
    ("The Bermuda Triangle myth vs real oceanic methane and weather science", "science_mystery"),
    ("How satellite radar detects illegal oil spills across entire oceans", "science_mystery"),
    ("Why airports paint runways with exact magnetic compass numbers", "tech_ai"),
    ("How India's FASTag lane scans moving cars at 60 km/h", "india_stories"),
    ("Why skyscraper tuned mass dampers stop towers from swaying", "science_mystery"),
    ("How central banks fight inflation without crashing jobs", "finance_business"),
]


def count_evergreen_runs_today_ist(rows: Any, *, now_utc: Optional[datetime] = None) -> int:
    """Count today's IST evergreen runs (completed + failed/timeout + active) to protect weekly quota."""
    ist_tz = timezone(timedelta(hours=5, minutes=30))
    today_dk = (now_utc or datetime.now(timezone.utc)).astimezone(ist_tz).strftime("%Y-%m-%d")
    cnt = 0
    for r in (rows if isinstance(rows, list) else []):
        if not isinstance(r, dict):
            continue
        seo = r.get("seo_json") if isinstance(r.get("seo_json"), dict) else {}
        einst = str(r.get("edit_instructions") or "").upper()
        if not (bool(seo.get("is_evergreen_bank")) or "[EVERGREEN_BANK]" in einst):
            continue
        raw_ts = str(r.get("created_at") or r.get("completed_at") or "").strip()
        if not raw_ts:
            continue
        try:
            dt = datetime.fromisoformat(raw_ts.replace("Z", "+00:00"))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            if dt.astimezone(ist_tz).strftime("%Y-%m-%d") == today_dk:
                cnt += 1
        except Exception:
            continue
    return cnt


def _maybe_enqueue_evergreen_or_night_batch(env: Dict[str, str]) -> Optional[Dict[str, Any]]:
    """Run Night Batch scan (22:00-06:00 IST) or enqueue 1 Evergreen Bank topic when strictly idle on AC."""
    _pct, on_ac = _get_battery_status()
    if not on_ac:
        return None
    if job_queue.is_automation_paused(env=env):
        return None
    ok_open, _, open_rows, _ = job_queue._rest_request(
        "GET", job_queue.TABLE,
        "status=in.(pending,claimed_local,claimed_gh)&select=id,status,source,niche,edit_instructions,seo_json&limit=50",
        env=env,
    )
    if not ok_open:
        return None
    rows = open_rows if isinstance(open_rows, list) else []
    higher_cnt = sum(1 for r in rows if job_queue.get_job_priority_rank(r) < 3)
    if higher_cnt > 0:
        return None

    # Night batch window check (triggers watchlist_scanner once every 2h if next 2 days aren't full)
    nb_win = job_queue.get_setting("night_batch_window_ist", {"start": "22:00", "end": "06:00"}, env=env)
    if is_within_night_batch_ist(window_cfg=nb_win if isinstance(nb_win, dict) else None):
        last_nb = str(job_queue.get_setting("last_night_batch_utc", "", env=env) or "")
        should_nb = True
        if last_nb:
            try:
                dt_nb = datetime.fromisoformat(last_nb.replace("Z", "+00:00"))
                if dt_nb.tzinfo is None:
                    dt_nb = dt_nb.replace(tzinfo=timezone.utc)
                should_nb = (datetime.now(timezone.utc) - dt_nb).total_seconds() >= 7200
            except Exception:
                pass
        if should_nb:
            try:
                job_queue.set_setting("last_night_batch_utc", datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), env=env)
                from scripts import watchlist_scanner
                watchlist_scanner.run_scan(env, dry_run=False)
                print("[LOCAL-WORKER] Night Batch RSS scan complete.", flush=True)
            except Exception as nb_exc:
                print(f"[LOCAL-WORKER WARN] Night Batch skipped: {type(nb_exc).__name__}", flush=True)

    # Anytime Evergreen Bank check (AC + unpaused + idle>=10m + count<30)
    try:
        bank_cap = int(job_queue.get_setting("evergreen_bank_cap", 30, env=env) or 30)
    except Exception:
        bank_cap = 30
    try:
        idle_min = float(job_queue.get_setting("evergreen_idle_minutes", 10, env=env) or 10)
    except Exception:
        idle_min = 10.0

    try:
        daily_bk_cap = int(job_queue.get_setting("evergreen_daily_render_cap", 2, env=env) or 2)
    except Exception:
        daily_bk_cap = 2
    ok_day, _, day_rows, _ = job_queue._rest_request(
        "GET", job_queue.TABLE,
        "select=id,status,created_at,completed_at,seo_json,edit_instructions&order=id.desc&limit=80",
        env=env,
    )
    if ok_day and count_evergreen_runs_today_ist(day_rows) >= max(0, daily_bk_cap):
        print(f"[LOCAL-WORKER] Quota shield: evergreen_daily_render_cap ({daily_bk_cap}) reached today.", flush=True)
        return None

    ok_bk, _, bk_rows, _ = job_queue._rest_request(
        "GET", job_queue.TABLE,
        "status=in.(pending,claimed_local,awaiting_approval)&select=id,topic,seo_json,edit_instructions&limit=100",
        env=env,
    )
    if not ok_bk:
        return None
    bk_list = bk_rows if isinstance(bk_rows, list) else []
    bank_count = sum(
        1 for r in bk_list
        if (isinstance(r.get("seo_json"), dict) and r["seo_json"].get("is_evergreen_bank"))
        or "[EVERGREEN_BANK]" in str(r.get("edit_instructions") or "").upper()
    )
    idle_sec = _get_idle_seconds()
    if not should_trigger_evergreen_bank(
        on_ac=on_ac, paused=False, higher_priority_pending=higher_cnt,
        idle_sec=idle_sec, bank_count=bank_count, bank_cap=bank_cap, idle_minutes=idle_min,
    ):
        return None

    # Already has a pending evergreen_bank job? Claim it directly instead of enqueueing another!
    pending_bk = any("[EVERGREEN_BANK]" in str(r.get("edit_instructions") or "").upper() and r.get("status") == "pending" for r in bk_list)
    if pending_bk:
        return None
    ok_all, _, hist_rows, _ = job_queue._rest_request("GET", job_queue.TABLE, "select=id,topic,niche,status&order=id.desc&limit=150", env=env)
    hist_list = [x for x in (hist_rows or []) if isinstance(x, dict)]
    seen_topics = [str(x.get("topic") or "") for x in hist_list]
    recent_15 = [
        x for x in hist_list
        if str(x.get("status") or "").strip().lower() in ("published", "scheduled", "awaiting_approval", "claimed_local")
    ][:15]
    from scripts.topic_selector import pick_diverse_evergreen_topic
    picked = pick_diverse_evergreen_topic(
        EVERGREEN_TOPIC_POOL,
        recent_15,
        cooldown_window=10,
        seen_topics=seen_topics,
        dup_checker=job_queue.is_duplicate_topic,
    )
    if picked:
        cand_topic, cand_niche = picked
        enq = job_queue.enqueue_job(
            cand_topic,
            niche=cand_niche,
            source="local_cli",
            job_type="create",
            edit_instructions="[EVERGREEN_BANK] Timeless explainer for backup Vault bank (Professor of How 3D / FactTechz style).",
            runner_preference="local",
            allow_duplicate=False,
            env=env,
        )
        if enq.get("ok") and not enq.get("deduped"):
            print(f"[LOCAL-WORKER] Evergreen Bank ({bank_count + 1}/{bank_cap}) queued [{cand_niche}]: {cand_topic}", flush=True)
            return enq.get("job")
    return None


def main() -> int:
    ap = argparse.ArgumentParser(description="Local Antigravity Hybrid Worker (Heartbeat Laptop-First)")
    ap.add_argument("--once", action="store_true")
    ap.add_argument("--watch", action="store_true", help="Continuous 45s polling with 150s worker heartbeat & sleep/resume resilience")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--interval", type=int, default=DEFAULT_POLL_SEC)
    ap.add_argument("--ship-meta", type=int, default=0, help="Upload MP4 to rendered-videos (non-fatal) + send Telegram inline buttons for queue_id")
    ap.add_argument("--job-id", default="")
    ap.add_argument("--mp4", default="")
    ap.add_argument("--title", default="")
    args = ap.parse_args()
    if not args.dry_run and not args.ship_meta:
        _install_file_logging()

    env = load_env()
    if args.ship_meta:
        res = ship_temp_video_and_buttons(args.ship_meta, args.job_id, Path(args.mp4), args.title, env)
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0
    if args.dry_run:
        return run_dry_run(env)

    sb_ok, sb_info = job_queue.is_configured(env)
    if not sb_ok:
        print(f"[LOCAL-WORKER] Supabase not configured: {sb_info}", flush=True)
        return 1

    wid = _worker_id()
    poll_sec = WATCH_POLL_SEC if args.watch else max(30, args.interval)
    print(f"[LOCAL-WORKER] Starting worker={wid} once={args.once} watch={args.watch} poll={poll_sec}s hb={WORKER_HEARTBEAT_SEC}s", flush=True)

    whb = WorkerHeartbeatDaemon(env, interval_sec=WORKER_HEARTBEAT_SEC)
    if args.once:
        whb.beat_once()
    else:
        whb.start()

    consecutive_failures = 0
    try:
        while True:
            lock = SingleJobLock()
            ok_lock, lock_info = lock.acquire()
            if not ok_lock:
                print(f"[LOCAL-WORKER] Busy: {lock_info}", flush=True)
                if args.once:
                    return 0
                time.sleep(poll_sec)
                continue

            try:
                rel = job_queue.release_stale_claims(stale_minutes=40, env=env)
                if rel.get("released") or rel.get("dead_lettered"):
                    print(f"[LOCAL-WORKER] Stale maintenance: {rel}", flush=True)

                env_ready, _, env_reason = _resolve_agent_runtime_env(env)
                if not env_ready:
                    print(f"[LOCAL-WORKER] Skipping claim — {_actionable_missing_env_msg(env_reason)}", flush=True)
                    if args.once:
                        return 1
                else:
                    try:
                        min_batt = int(str(env.get("LOCAL_MIN_BATTERY_PCT") or os.environ.get("LOCAL_MIN_BATTERY_PCT") or "30").strip())
                    except Exception:
                        min_batt = 30
                    batt_pct, on_ac = _get_battery_status()
                    if (not on_ac) and (0 <= batt_pct < min_batt):
                        print(f"[LOCAL-WORKER] Low battery ({batt_pct}%, unplugged < {min_batt}%) - skipping claim.", flush=True)
                        job = None
                    else:
                        job = job_queue.claim_next_job("local", wid, env=env)
                        if not job and not args.once:
                            _maybe_enqueue_evergreen_or_night_batch(env)
                            job = job_queue.claim_next_job("local", wid, env=env)
                    consecutive_failures = 0
                    if not job:
                        print("[LOCAL-WORKER] No claimable pending jobs (or automation_paused=true).", flush=True)
                        if args.once:
                            return 0
                    else:
                        rc = execute_one_job(job, env)
                        if args.once:
                            return rc
            except (httpx.HTTPError, OSError, socket.gaierror) as net_exc:
                consecutive_failures += 1
                backoff = circuit_breaker_backoff_sec(consecutive_failures) or SLEEP_BACKOFF_SEC
                print(f"[LOCAL-WORKER WARN] Transient network drop #{consecutive_failures} ({type(net_exc).__name__}: {str(net_exc)[:120]}) — retrying in {backoff}s.", flush=True)
                if args.once:
                    return 1
                time.sleep(backoff)
                continue
            except Exception as loop_exc:
                consecutive_failures += 1
                backoff = circuit_breaker_backoff_sec(consecutive_failures) or SLEEP_BACKOFF_SEC
                print(f"[LOCAL-WORKER WARN] Poll loop exception #{consecutive_failures} ({type(loop_exc).__name__}) — backoff {backoff}s\n{traceback.format_exc()}", flush=True)
                if args.once:
                    return 1
                time.sleep(backoff)
                continue
            finally:
                lock.release()

            time.sleep(poll_sec)
    finally:
        if not args.once:
            whb.stop()


if __name__ == "__main__":
    raise SystemExit(main())
