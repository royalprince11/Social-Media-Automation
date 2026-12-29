"""Agent 0 — Master Automation Commander (Self-Healing SRE + Full Access + 2-Way Telegram HQ)."""
from __future__ import annotations

import json
import traceback
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import httpx

from .brains import call_agent_json, load_env
from .engine_3d_parked import get_parked_3d_manifest

ROOT_DIR = Path(__file__).resolve().parent.parent
STATE_FILE = ROOT_DIR / "boardroom_output" / "commander_state.json"


def _load_state() -> Dict[str, Any]:
    if STATE_FILE.is_file():
        try:
            return json.loads(STATE_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"incidents": [], "last_health": {}, "last_runs": []}


def _save_state(state: Dict[str, Any]) -> None:
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    state["updated_at"] = datetime.now().isoformat(timespec="seconds")
    state["incidents"] = (state.get("incidents") or [])[-30:]
    state["last_runs"] = (state.get("last_runs") or [])[-20:]
    STATE_FILE.write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")


def send_telegram_alert(text: str, env: Optional[Dict[str, str]] = None) -> Tuple[bool, str]:
    """Send real-time status, failure report, or interactive reply to Prince on Telegram."""
    env = env or load_env()
    tok = env.get("TELEGRAM_BOT_TOKEN", "").strip()
    cid = env.get("TELEGRAM_CHAT_ID", "").strip()
    if not tok or not cid:
        return False, "telegram_not_configured"
    try:
        r = httpx.post(
            f"https://api.telegram.org/bot{tok}/sendMessage",
            json={"chat_id": cid, "text": text[:3900], "disable_web_page_preview": True},
            timeout=15,
        )
        if r.status_code == 200 and r.json().get("ok"):
            return True, "sent"
        return False, f"HTTP_{r.status_code}:{r.text[:100]}"
    except Exception as exc:
        return False, type(exc).__name__


def send_telegram_video_meta(
    video_path: Any,
    caption: str = "",
    env: Optional[Dict[str, str]] = None,
    width: int = 1080,
    height: int = 1920,
    duration: int = 0,
    chat_id_override: str = "",
) -> Tuple[bool, str, Dict[str, Any]]:
    """Upload a rendered MP4 to Telegram via sendVideo (<= 50 MB) and return (ok, info, {file_id, message_id})."""
    from pathlib import Path as _P
    env = env or load_env()
    tok = env.get("TELEGRAM_BOT_TOKEN", "").strip()
    cid = str(chat_id_override or env.get("TELEGRAM_CHAT_ID", "")).strip()
    if not tok or not cid:
        return False, "telegram_not_configured", {}
    vp = _P(video_path)
    if not vp.is_file():
        return False, "video_file_missing", {}
    mb = vp.stat().st_size / (1024 * 1024)
    if mb > 49.5:
        return False, f"file_too_large_{mb:.1f}MB_limit_50MB", {}
    data = {
        "chat_id": cid,
        "caption": str(caption or "")[:1020],
        "supports_streaming": "true",
        "width": str(int(width)),
        "height": str(int(height)),
    }
    if duration and int(duration) > 0:
        data["duration"] = str(int(duration))
    try:
        with vp.open("rb") as fh:
            r = httpx.post(
                f"https://api.telegram.org/bot{tok}/sendVideo",
                data=data,
                files={"video": (vp.name, fh, "video/mp4")},
                timeout=httpx.Timeout(120.0, connect=15.0, write=120.0, read=60.0),
            )
        if r.status_code == 200 and r.json().get("ok"):
            res = r.json().get("result") or {}
            vid_obj = res.get("video") or res.get("document") or {}
            meta = {
                "file_id": str(vid_obj.get("file_id") or ""),
                "message_id": int(res.get("message_id") or 0),
                "chat_id": cid,
            }
            return True, f"sent_{mb:.1f}MB", meta
        return False, f"HTTP_{r.status_code}:{r.text[:140]}", {}
    except Exception as exc:
        return False, type(exc).__name__, {}


def send_telegram_video(
    video_path: Any,
    caption: str = "",
    env: Optional[Dict[str, str]] = None,
    width: int = 1080,
    height: int = 1920,
    duration: int = 0,
) -> Tuple[bool, str]:
    """Upload a rendered MP4 directly to Telegram via Bot API sendVideo (<= 50 MB limit)."""
    ok, info, _meta = send_telegram_video_meta(
        video_path, caption=caption, env=env, width=width, height=height, duration=duration
    )
    return ok, info


def run_full_health_check(env: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
    """Probe all cloud-native brains, scrapers, TTS, Telegram, and 3D parked isolation."""
    env = env or load_env()
    checks: Dict[str, Dict[str, Any]] = {}

    # 1. Gemini LLM + TTS key check
    gkey = env.get("GEMINI_API_KEY", "").strip()
    try:
        r = httpx.get(f"https://generativelanguage.googleapis.com/v1beta/models/gemini-3-flash-preview?key={gkey}", timeout=10)
        checks["gemini_primary"] = {"ok": r.status_code == 200, "detail": f"HTTP {r.status_code}"}
    except Exception as e:
        checks["gemini_primary"] = {"ok": False, "detail": type(e).__name__}

    # 2. Groq
    try:
        r = httpx.get("https://api.groq.com/openai/v1/models", headers={"Authorization": f"Bearer {env.get('GROQ_API_KEY','')}"}, timeout=10)
        checks["groq_fast_pool"] = {"ok": r.status_code == 200, "detail": f"HTTP {r.status_code}"}
    except Exception as e:
        checks["groq_fast_pool"] = {"ok": False, "detail": type(e).__name__}

    # 3. FreeModel.in
    try:
        r = httpx.get("https://freemodel.in/v1/models", headers={"Authorization": f"Bearer {env.get('FREEMODEL_API_KEY','')}"}, timeout=10)
        checks["freemodel_frontier"] = {"ok": r.status_code == 200, "detail": f"HTTP {r.status_code}"}
    except Exception as e:
        checks["freemodel_frontier"] = {"ok": False, "detail": type(e).__name__}

    # 4. OpenRouter
    try:
        r = httpx.get("https://openrouter.ai/api/v1/models", headers={"Authorization": f"Bearer {env.get('OPENROUTER_API_KEY','')}"}, timeout=10)
        checks["openrouter_backup"] = {"ok": r.status_code == 200, "detail": f"HTTP {r.status_code}"}
    except Exception as e:
        checks["openrouter_backup"] = {"ok": False, "detail": type(e).__name__}

    # 5. Telegram Bot
    tok = env.get("TELEGRAM_BOT_TOKEN", "").strip()
    try:
        r = httpx.get(f"https://api.telegram.org/bot{tok}/getMe", timeout=10)
        uname = ((r.json().get("result") or {}).get("username") or "bot") if r.status_code == 200 else f"HTTP {r.status_code}"
        checks["telegram_hq"] = {"ok": r.status_code == 200, "detail": f"@{uname}"}
    except Exception as e:
        checks["telegram_hq"] = {"ok": False, "detail": type(e).__name__}

    # 6. Tavily + 3D Parked isolation
    checks["tavily_search"] = {"ok": bool(env.get("TAVILY_API_KEY")), "detail": "configured" if env.get("TAVILY_API_KEY") else "missing"}
    m3d = get_parked_3d_manifest()
    checks["3d_section_isolated"] = {"ok": not m3d["mixed_with_editorial"], "detail": f"{m3d['total_existing_modules']}/7 parked"}

    healthy = sum(1 for v in checks.values() if v["ok"])
    report = {
        "checked_at": datetime.now().isoformat(timespec="seconds"),
        "score": f"{healthy}/{len(checks)}",
        "all_ok": healthy == len(checks),
        "checks": checks,
    }
    st = _load_state()
    st["last_health"] = report
    _save_state(st)
    return report


def diagnose_and_report_incident(
    stage: str,
    error_text: str,
    context: Optional[Dict[str, Any]] = None,
    notify_telegram: bool = True,
    actual_auto_action: str = "",
) -> Dict[str, Any]:
    """Use Commander's top-tier brain to diagnose failures honestly (ZERO invented auto-actions)."""
    env = load_env()
    real_action = str(actual_auto_action or "").strip() or "None — manual or next-run retry required"
    sys_p = (
        "You are Agent 0 — Master Automation Commander (SRE) for Prince's autonomous Editorial Video Studio. "
        "Diagnose the failure concisely in plain Hinglish/English. Classify severity (LOW/MED/HIGH/CRITICAL), "
        "quote the exact HTTP status/model/exception from the error, and state whether human action is needed. "
        "STRICT HONESTY RULE: Do NOT invent fallback models, local Llama instances, cooldown timers, or actions "
        "that were not actually run. Never claim an auto-action was executed. Return JSON ONLY."
    )
    usr_p = (
        f"STAGE: {stage}\nERROR:\n{error_text[:2000]}\n"
        f"ACTUAL EXECUTED ACTION: {real_action}\n"
        f"CONTEXT: {json.dumps(context or {}, ensure_ascii=False)[:1200]}\n"
        'Return JSON: {"severity": "HIGH", "root_cause": "exact error/HTTP/model", '
        '"needs_human": true, "telegram_summary": "short honest Hinglish summary"}'
    )
    try:
        diag, brain = call_agent_json("agent_6_supervisor", sys_p, usr_p, env=env, max_tokens=550, temperature=0.1)
    except Exception:
        diag = {
            "severity": "HIGH",
            "root_cause": error_text[:240],
            "needs_human": True,
            "telegram_summary": f"Stage [{stage}] me error aaya: {error_text[:260]}",
        }
        brain = {"provider": "fallback", "model": "rule_based"}

    incident = {
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "stage": stage,
        "severity": diag.get("severity", "HIGH"),
        "root_cause": diag.get("root_cause", "") or error_text[:240],
        "auto_action": real_action,
        "needs_human": bool(diag.get("needs_human", True)),
        "brain": brain,
        "raw_error": error_text[:600],
    }
    st = _load_state()
    st.setdefault("incidents", []).append(incident)
    _save_state(st)

    if notify_telegram:
        msg = (
            f"[COMMANDER ALERT · {incident['severity']}]\n"
            f"Stage: {stage}\n"
            f"Summary: {diag.get('telegram_summary', incident['root_cause'])}\n"
            f"Error: {str(incident['root_cause'])[:320]}\n"
            f"Auto-Action: {real_action}\n"
            f"Human Needed: {'YES' if incident['needs_human'] else 'NO'}"
        )
        send_telegram_alert(msg, env=env)
    return incident


def _truncate_clean(text: str, limit: int = 500) -> str:
    s = " ".join(str(text or "").split())
    if len(s) <= limit:
        return s
    cut = s[:limit]
    for sep in (". ", "। ", "! ", "? ", "; ", ", "):
        pos = cut.rfind(sep)
        if pos >= int(limit * 0.55):
            return cut[: pos + 1].strip()
    sp = cut.rfind(" ")
    return (cut[:sp] if sp > 0 else cut).strip() + "..."


def _format_agents_summary(bundle: Dict[str, Any]) -> str:
    ags = list(bundle.get("agents") or [])
    ok_cnt = sum(1 for a in ags if a.get("status") == "SUCCESS")
    lines = [f"Agents OK: {ok_cnt}/{len(ags)}"]
    for a in ags:
        aid = str(a.get("agent_id") or "?").replace("agent_", "A")
        if a.get("status") == "SUCCESS":
            br = a.get("brain") or {}
            lines.append(f"  - {aid}: OK ({br.get('provider','?')}:{br.get('model','?')}, {a.get('elapsed_sec','?')}s)")
        else:
            err = _truncate_clean(str(a.get("error") or "failed"), 95)
            lines.append(f"  - {aid}: FAIL ({err})")
    return "\n".join(lines)


def run_supervised_boardroom(topic: str, niche: str = "editorial_real_media") -> Dict[str, Any]:
    """Run the 6-Agent Boardroom under Agent 0 Commander supervision with live Telegram reporting."""
    from .boardroom import run_boardroom_session

    env = load_env()
    send_telegram_alert(f"[COMMANDER] Editorial Boardroom started\nTopic: {topic}\nSection: Real-Media Editorial (Zero 3D)", env=env)
    try:
        bundle = run_boardroom_session(topic, niche=niche)
        sup = bundle.get("supervisor") or {}
        st = _load_state()
        st.setdefault("last_runs", []).append({
            "job_id": bundle["job_id"],
            "topic": topic,
            "winner": sup.get("winning_agent_id"),
            "elapsed_sec": bundle.get("elapsed_sec"),
            "timings": bundle.get("stage_timings") or {},
            "status": "OK",
        })
        _save_state(st)
        try:
            from .cloud_sync import sync_audit_bundle
            ok_sync, sync_info = sync_audit_bundle(ROOT_DIR / "boardroom_output" / bundle["job_id"] / "audit_bundle.json")
            print(f"[COMMANDER] Supabase sync -> ok={ok_sync} ({sync_info})", flush=True)
        except Exception as sync_exc:
            print(f"[COMMANDER] Supabase sync skipped: {sync_exc}", flush=True)
        tm = bundle.get("stage_timings") or {}
        t_line = (
            f"Timings: S1 agents={tm.get('stage1_agents_sec','?')}s | "
            f"S2 sup={tm.get('stage2_supervisor_sec','?')}s | "
            f"S3 media/QA={tm.get('stage3_media_qa_sec','?')}s"
        )
        verdict = _truncate_clean(str(sup.get("executive_verdict") or ""), 500)
        send_telegram_alert(
            f"[COMMANDER] Boardroom DONE in {bundle.get('elapsed_sec')}s\n"
            f"Job: {bundle['job_id']}\n"
            f"{t_line}\n"
            f"{_format_agents_summary(bundle)}\n"
            f"Winner: {sup.get('winning_agent_id')}\n"
            f"Verdict: {verdict}",
            env=env,
        )
        return bundle
    except Exception:
        tb = traceback.format_exc()
        diagnose_and_report_incident("boardroom_session", tb, {"topic": topic, "niche": niche}, notify_telegram=True)
        raise


def handle_commander_chat(user_message: str, env: Optional[Dict[str, str]] = None) -> str:
    """2-way conversational handler (works from Telegram webhook OR Web UI Commander Console)."""
    env = env or load_env()
    msg = (user_message or "").strip()
    low = msg.lower()
    if low in ("/health", "health", "status", "/status"):
        rep = run_full_health_check(env)
        lines = [f"[COMMANDER HEALTH: {rep['score']}]"]
        for k, v in rep["checks"].items():
            lines.append(f"- {k}: {'OK' if v['ok'] else 'FAIL'} ({v['detail']})")
        return "\n".join(lines)

    st = _load_state()
    sys_p = (
        "You are Agent 0 — Master Automation Commander for Prince's Studio. "
        "Reply in natural, direct Romanized Hindi/Hinglish. You have full access to system health, recent runs, "
        "incidents, 6-Agent Boardroom, 13 scrapers, and the parked 3D Explainer section. Return JSON: {\"reply\": \"string\"}."
    )
    usr_p = (
        f"USER MESSAGE: {msg}\n\n"
        f"LATEST SYSTEM STATE:\n{json.dumps(st, ensure_ascii=False)[:4000]}"
    )
    try:
        res, _ = call_agent_json("agent_6_supervisor", sys_p, usr_p, env=env, max_tokens=900, temperature=0.3)
        return str(res.get("reply") or "Commander online hai. Koi specific check chalana hai?")
    except Exception as exc:
        return f"Commander active hai, lekin LLM reply fail hua ({type(exc).__name__}). /health bhejo live status ke liye."


if __name__ == "__main__":
    import argparse
    env = load_env()
    ap = argparse.ArgumentParser(description="Agent 0 Commander — Supervised Editorial Boardroom")
    ap.add_argument("topic", nargs="*", help="Optional explicit topic (omit with --from-trends)")
    ap.add_argument("--ping-telegram", action="store_true", help="Run health check and ping Telegram")
    ap.add_argument("--from-trends", action="store_true", help="Pick top fresh Indian trending topic automatically")
    ap.add_argument("--trend-index", type=int, default=0, help="Which ranked candidate from --from-trends to pick (default 0)")
    ap.add_argument("--niche", default="", help="Optional niche filter (e.g. finance_business, tech_ai, breaking_news)")
    args = ap.parse_args()

    if args.ping_telegram:
        rep = run_full_health_check(env)
        lines = [f"[COMMANDER AGENT 0 ONLINE] Health {rep['score']}"]
        for k, v in rep["checks"].items():
            lines.append(f"- {k}: {'OK' if v['ok'] else 'FAIL'} ({v['detail']})")
        ok, info = send_telegram_alert("\n".join(lines), env=env)
        print(f"[HEALTH] {rep['score']} | Telegram alert -> ok={ok} ({info})")
        for k, v in rep["checks"].items():
            print(f"  {k:22s}: {'OK' if v['ok'] else 'FAIL'} ({v['detail']})")
    elif args.from_trends:
        from .trends_radar import fetch_indian_trends
        cands = fetch_indian_trends(niche=args.niche, limit=12, print_candidates=True)
        if not cands:
            raise SystemExit("[TRENDS ERROR] No fresh Indian trending candidates found.")
        pick_i = max(0, min(len(cands) - 1, int(args.trend_index)))
        picked = cands[pick_i]
        print(
            f"\n[TRENDS SELECTED] idx={pick_i} | niche={picked['niche']} | source={picked['source']} "
            f"| score={picked['score']} | age={picked['age_hours']}h\n  TOPIC: {picked['title']}\n",
            flush=True,
        )
        run_supervised_boardroom(picked["title"], niche=args.niche or picked["niche"])
    elif args.topic:
        run_supervised_boardroom(" ".join(args.topic), niche=args.niche or "editorial_real_media")
    else:
        print(json.dumps(run_full_health_check(env), indent=2))