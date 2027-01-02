"""Phase 2 Self-Healing Studio Watchdog (`Studio-Watchdog-5m`).

Runs every 5 minutes via Windows Task Scheduler (`pythonw.exe`, hidden, NO wake timer):
  1. Worker recovery: ensures `local_hybrid_worker.py` is running (`Run-Local-Worker-Studio`).
  2. Antigravity recovery: detects missing `Antigravity.exe` and refreshes stale `_state/agent_env.local`
     from newest TCP-reachable `daemon/hub_*.json` (1 deduped Telegram alert if unreachable > 15m).
  3. Stuck render killer: kills hung `ffmpeg.exe`, `chrome-headless-shell.exe`, or `blender.exe`
     running > 60m with zero output/log growth (or `claimed_local` heartbeat stale > 45m),
     releases/dead-letters job cleanly, and sends 1 Telegram alert.
  4. 15 GB disk & log guard: ONLY when `C:` free < 15 GB, removes temp/work folders strictly
     belonging to `published` or `rejected` jobs older than 3 days. Trims `data/local_worker.log`
     and `_state/watchdog.log` if > 20 MB. NEVER touches `scheduled`, `awaiting_approval`,
     `claimed_local`, or Evergreen Bank videos.

Safe dry-run mode: `python scripts/studio_watchdog.py --dry-run`
NEVER prints or logs API keys, tokens, or CSRF values.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from boardroom_engine.brains import load_env  # noqa: E402
from boardroom_engine.commander import send_telegram_alert  # noqa: E402
from scripts import local_hybrid_worker as lw  # noqa: E402
from studio_v14 import job_queue  # noqa: E402

WATCHDOG_LOG = ROOT_DIR / "_state" / "watchdog.log"
WATCHDOG_STATE = ROOT_DIR / "_state" / "watchdog_state.json"
WORKER_LOG = ROOT_DIR / "data" / "local_worker.log"
MAX_LOG_BYTES = 20 * 1024 * 1024
TRIM_KEEP_BYTES = 5 * 1024 * 1024
MIN_FREE_GB = 15.0
STUCK_RENDER_MIN = 60.0
STALE_CLAIM_MIN = 45.0
ALERT_DEDUPE_MIN = 15.0
CLEAN_AGE_DAYS = 3.0
ANTIGRAVITY_EXE = Path(os.environ.get("LOCALAPPDATA") or "") / "Programs" / "antigravity" / "Antigravity.exe"
_NO_WIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)
CLEANABLE_ROOTS = ("boardroom_output", "workspace", "v2_output", "v3_output")


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _log(msg: str) -> None:
    line = f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] {msg}\n"
    try:
        WATCHDOG_LOG.parent.mkdir(parents=True, exist_ok=True)
        with WATCHDOG_LOG.open("a", encoding="utf-8", errors="replace") as fh:
            fh.write(line)
    except Exception:
        pass
    try:
        if sys.stdout is not None:
            sys.stdout.write(line)
            sys.stdout.flush()
    except Exception:
        pass


def trim_log_if_oversized(log_path: Path, max_bytes: int = MAX_LOG_BYTES, keep_bytes: int = TRIM_KEEP_BYTES, *, dry_run: bool = False) -> Tuple[bool, int]:
    """Trim a log file to newest `keep_bytes` when it exceeds `max_bytes`."""
    p = Path(log_path)
    if not p.is_file():
        return False, 0
    size = p.stat().st_size
    if size <= max_bytes:
        return False, size
    if dry_run:
        return True, size
    try:
        with p.open("rb") as fh:
            fh.seek(max(0, size - keep_bytes))
            tail = fh.read()
        nl = tail.find(b"\n")
        if nl != -1 and nl + 1 < len(tail):
            tail = tail[nl + 1 :]
        p.write_bytes(tail)
        return True, len(tail)
    except OSError:
        return False, size


def _load_state() -> Dict[str, Any]:
    if WATCHDOG_STATE.is_file():
        try:
            obj = json.loads(WATCHDOG_STATE.read_text(encoding="utf-8"))
            if isinstance(obj, dict):
                return obj
        except Exception:
            pass
    return {}


def _save_state(st: Dict[str, Any]) -> None:
    try:
        WATCHDOG_STATE.parent.mkdir(parents=True, exist_ok=True)
        WATCHDOG_STATE.write_text(json.dumps(st, indent=2), encoding="utf-8")
    except Exception:
        pass


def _send_deduped_alert(state: Dict[str, Any], key: str, msg: str, env: Dict[str, str], *, cooldown_min: float = ALERT_DEDUPE_MIN, dry_run: bool = False) -> bool:
    alerts = state.setdefault("alerts", {})
    last_ts = float(alerts.get(key) or 0.0)
    now_ts = time.time()
    if (now_ts - last_ts) < cooldown_min * 60.0:
        return False
    if dry_run:
        _log(f"[DRY-RUN] Would alert ({key}): {msg}")
        return True
    ok, _ = send_telegram_alert(msg, env=env)
    if ok:
        alerts[key] = now_ts
    return bool(ok)


def _list_win_procs(filter_re: str) -> List[Dict[str, Any]]:
    if os.name != "nt":
        return []
    ps = (
        "Get-CimInstance Win32_Process -ErrorAction SilentlyContinue | "
        f"Where-Object {{ $_.Name -match '{filter_re}' -or $_.CommandLine -match '{filter_re}' }} | "
        "Select-Object ProcessId,Name,CommandLine,@{N='CreatedUnix';E={if($_.CreationDate){[int][double]::Parse((Get-Date $_.CreationDate -UFormat %s))}else{0}}} | "
        "ConvertTo-Json -Compress"
    )
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True, timeout=15, creationflags=_NO_WIN)
        raw = (r.stdout or "").strip()
        if not raw:
            return []
        data = json.loads(raw)
        return data if isinstance(data, list) else [data]
    except Exception:
        return []


def evaluate_stuck_render(
    procs: List[Dict[str, Any]],
    *,
    last_output_mtime: float,
    claimed_row: Optional[Dict[str, Any]] = None,
    now_unix: Optional[float] = None,
    stuck_min: float = STUCK_RENDER_MIN,
    blender_idle_min: float = 35.0,
    blender_max_runtime_min: float = 360.0,
    stale_claim_min: float = STALE_CLAIM_MIN,
) -> Dict[str, Any]:
    """Pure decision helper: blender kills ONLY on >35m zero-progress OR >360m (6h) safety ceiling; ffmpeg/chrome at 60m."""
    now = float(now_unix if now_unix is not None else time.time())
    hung_pids: List[int] = []
    target_names = {"ffmpeg.exe", "chrome-headless-shell.exe", "blender.exe"}
    idle_output_min = (now - float(last_output_mtime or 0.0)) / 60.0 if last_output_mtime else 9999.0

    for p in procs:
        nm = str(p.get("Name") or "").lower()
        if nm not in target_names:
            continue
        created = float(p.get("CreatedUnix") or 0.0)
        age_min = (now - created) / 60.0 if created > 0 else 0.0
        if nm == "blender.exe":
            if idle_output_min >= blender_idle_min or age_min >= blender_max_runtime_min:
                hung_pids.append(int(p.get("ProcessId") or 0))
        elif age_min >= stuck_min and idle_output_min >= stuck_min:
            hung_pids.append(int(p.get("ProcessId") or 0))

    stale_qid = 0
    if isinstance(claimed_row, dict) and str(claimed_row.get("status") or "") == "claimed_local":
        hb_raw = str(claimed_row.get("heartbeat_at") or claimed_row.get("claimed_at") or "").strip()
        if hb_raw:
            try:
                hb_dt = datetime.fromisoformat(hb_raw.replace("Z", "+00:00"))
                if hb_dt.tzinfo is None:
                    hb_dt = hb_dt.replace(tzinfo=timezone.utc)
                stale_min = (datetime.fromtimestamp(now, timezone.utc) - hb_dt.astimezone(timezone.utc)).total_seconds() / 60.0
                if stale_min >= stale_claim_min:
                    stale_qid = int(claimed_row.get("id") or 0)
            except Exception:
                pass
    return {
        "hung_pids": [x for x in hung_pids if x > 0],
        "stale_claimed_qid": stale_qid,
        "idle_output_min": round(idle_output_min, 1),
    }


def plan_disk_cleanup(
    free_gb: float,
    queue_rows: List[Dict[str, Any]],
    existing_dirs: List[Path],
    *,
    min_free_gb: float = MIN_FREE_GB,
    older_than_days: float = CLEAN_AGE_DAYS,
    now_utc: Optional[datetime] = None,
) -> List[Path]:
    """Pure planner returning ONLY temp dirs for published/rejected non-bank jobs older than 3 days."""
    if float(free_gb) >= float(min_free_gb):
        return []
    now = now_utc or _utc_now()
    cutoff = now - timedelta(days=older_than_days)
    safe_job_ids: set[str] = set()
    protected_job_ids: set[str] = set()

    for r in queue_rows:
        jid = str(r.get("job_id") or "").strip()
        if not jid:
            continue
        st = str(r.get("status") or "").strip().lower()
        seo = r.get("seo_json") if isinstance(r.get("seo_json"), dict) else {}
        if st in ("pending", "claimed_local", "claimed_gh", "awaiting_approval", "approved", "scheduled") or seo.get("is_evergreen_bank"):
            protected_job_ids.add(jid)
            continue
        if st in ("published", "rejected"):
            ref_raw = str(r.get("completed_at") or r.get("created_at") or "").strip()
            try:
                ref_dt = datetime.fromisoformat(ref_raw.replace("Z", "+00:00"))
                if ref_dt.tzinfo is None:
                    ref_dt = ref_dt.replace(tzinfo=timezone.utc)
                if ref_dt <= cutoff:
                    safe_job_ids.add(jid)
            except Exception:
                continue

    safe_job_ids -= protected_job_ids
    targets: List[Path] = []
    for d in existing_dirs:
        p = Path(d)
        if p.name in safe_job_ids:
            targets.append(p)
    return targets


def _newest_output_mtime() -> float:
    newest = WORKER_LOG.stat().st_mtime if WORKER_LOG.is_file() else 0.0
    for base_name in ("boardroom_output", "v3_output", "v2_output", "engines/blender_3d"):
        bp = ROOT_DIR / base_name
        if not bp.is_dir():
            continue
        try:
            base_depth = len(bp.parts)
            for cur_root, dirs, files in os.walk(bp):
                cp = Path(cur_root)
                if len(cp.parts) - base_depth >= 3:
                    dirs[:] = []
                try:
                    mt_d = cp.stat().st_mtime
                    if mt_d > newest:
                        newest = mt_d
                except OSError:
                    pass
                for fn in files:
                    try:
                        mt_f = (cp / fn).stat().st_mtime
                        if mt_f > newest:
                            newest = mt_f
                    except OSError:
                        pass
        except OSError:
            pass
    return newest


def run_watchdog(*, dry_run: bool = False) -> Dict[str, Any]:
    env = load_env()
    state = _load_state()
    actions: List[str] = []

    # 1. Trim oversized logs (> 20 MB)
    for lp in (WORKER_LOG, WATCHDOG_LOG):
        did_trim, new_sz = trim_log_if_oversized(lp, dry_run=dry_run)
        if did_trim:
            actions.append(f"trim_log:{lp.name}->{new_sz}")
            _log(f"Trimmed {lp.name} ({'dry-run' if dry_run else f'now {new_sz}B'})")

    # 2. Ensure local_hybrid_worker.py is running
    worker_procs = _list_win_procs("local_hybrid_worker")
    worker_running = any("local_hybrid_worker" in str(p.get("CommandLine") or "") for p in worker_procs)
    if not worker_running:
        if dry_run:
            actions.append("would_start_worker")
            _log("[DRY-RUN] Worker missing — would start Run-Local-Worker-Studio")
        else:
            try:
                subprocess.run(["powershell", "-NoProfile", "-Command", "Start-ScheduledTask -TaskName 'Run-Local-Worker-Studio'"], timeout=15, creationflags=_NO_WIN)
                actions.append("started_worker_schtask")
                _log("Worker missing — invoked Run-Local-Worker-Studio")
            except Exception as exc:
                _log(f"WARN schtask start failed: {type(exc).__name__}")
                pyw = r"C:\Python314\pythonw.exe"
                exe = pyw if Path(pyw).is_file() else sys.executable
                subprocess.Popen([exe, "scripts/local_hybrid_worker.py", "--watch"], cwd=str(ROOT_DIR), creationflags=_NO_WIN)
                actions.append("started_worker_fallback")

    # 3. Ensure Antigravity + reachable port in _state/agent_env.local
    ag_procs = _list_win_procs("^Antigravity")
    ag_running = len(ag_procs) > 0
    if not ag_running:
        if dry_run:
            actions.append("would_launch_antigravity")
        elif ANTIGRAVITY_EXE.is_file():
            try:
                subprocess.Popen([str(ANTIGRAVITY_EXE)], creationflags=_NO_WIN)
                actions.append("launched_antigravity")
                _log("Antigravity.exe missing — launched app")
            except Exception:
                pass
    env_ok, _child, env_reason = lw._resolve_agent_runtime_env(env)
    if env_ok:
        state["ag_unreachable_since"] = 0
        if env_reason.startswith("hub_discovered:"):
            actions.append(env_reason)
            _log(f"Refreshed agent_env.local via {env_reason}")
    else:
        since = float(state.get("ag_unreachable_since") or 0.0)
        if not since:
            since = time.time()
            state["ag_unreachable_since"] = since
        if (time.time() - since) >= ALERT_DEDUPE_MIN * 60.0:
            _send_deduped_alert(
                state,
                "ag_unreachable",
                f"⚠️ Watchdog: Antigravity unreachable > 15m ({env_reason}). Laptop/app check karo.",
                env,
                cooldown_min=60.0,
                dry_run=dry_run,
            )
            actions.append("alert_ag_unreachable")

    # 4. Stuck render killer & stale claimed_local release
    render_procs = _list_win_procs(r"^(ffmpeg|chrome-headless-shell|blender)\.exe$")
    claimed_row: Optional[Dict[str, Any]] = None
    ok_cl, _, cl_rows, _ = job_queue._rest_request(
        "GET", job_queue.TABLE,
        "status=eq.claimed_local&select=id,status,topic,retry_count,heartbeat_at,claimed_at&limit=1",
        env=env,
    )
    if ok_cl and isinstance(cl_rows, list) and cl_rows:
        claimed_row = cl_rows[0]
    stuck = evaluate_stuck_render(render_procs, last_output_mtime=_newest_output_mtime(), claimed_row=claimed_row)
    if stuck["hung_pids"] or stuck["stale_claimed_qid"]:
        if dry_run:
            actions.append(f"would_kill_stuck:{stuck}")
            _log(f"[DRY-RUN] Stuck render detected: {stuck}")
        else:
            for pid in stuck["hung_pids"]:
                subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True, creationflags=_NO_WIN)
            qid = int(stuck["stale_claimed_qid"] or (claimed_row.get("id") if claimed_row else 0) or 0)
            if qid:
                job_queue.mark_failed(qid, f"watchdog_stuck_render(idle={stuck['idle_output_min']}m)", release_to_pending=True, env=env)
            _send_deduped_alert(
                state,
                f"stuck_{qid}",
                f"🛠️ Watchdog killed hung render (pids={stuck['hung_pids']}, queue=#{qid or '-'}, idle={stuck['idle_output_min']}m) — released/dead-lettered cleanly.",
                env,
                cooldown_min=15.0,
            )
            actions.append(f"killed_stuck:{stuck}")
            _log(f"Killed stuck render: {stuck}")

    # 5. 15 GB disk guard (strictly published/rejected > 3d old, never scheduled/awaiting/bank)
    free_gb = shutil.disk_usage("C:\\").free / (1024 ** 3) if os.name == "nt" else shutil.disk_usage("/").free / (1024 ** 3)
    if free_gb < MIN_FREE_GB:
        ok_q, _, q_rows, _ = job_queue._rest_request(
            "GET", job_queue.TABLE,
            "select=id,job_id,status,seo_json,completed_at,created_at&limit=300",
            env=env,
        )
        cand_dirs: List[Path] = []
        for rn in CLEANABLE_ROOTS:
            rp = ROOT_DIR / rn
            if rp.is_dir():
                cand_dirs.extend([p for p in rp.iterdir() if p.is_dir()])
        to_del = plan_disk_cleanup(free_gb, q_rows if (ok_q and isinstance(q_rows, list)) else [], cand_dirs)
        for td in to_del:
            if dry_run:
                actions.append(f"would_delete:{td.name}")
            else:
                shutil.rmtree(td, ignore_errors=True)
                actions.append(f"deleted:{td.name}")
        _log(f"Disk guard C: free={free_gb:.1f}GB (<{MIN_FREE_GB}GB), targets={len(to_del)} dry_run={dry_run}")
    else:
        _log(f"OK | worker={worker_running} ag={ag_running} env={env_reason} free={free_gb:.1f}GB actions={len(actions)}")

    if not dry_run:
        _save_state(state)
    return {"ok": True, "worker_running": worker_running, "ag_running": ag_running, "env_reason": env_reason, "free_gb": round(free_gb, 1), "actions": actions}


def main() -> int:
    ap = argparse.ArgumentParser(description="Studio Watchdog (5m self-healing)")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    res = run_watchdog(dry_run=args.dry_run)
    print(json.dumps(res, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
