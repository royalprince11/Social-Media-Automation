"""Safe Hourly Creator Watchlist Scanner (V2 Intelligence — Part B).

Sources (100% official & cookie-free):
- YouTube: Official RSS feed `https://www.youtube.com/feeds/videos.xml?channel_id=UC...` (0 API quota).
- Instagram: Official Meta Graph API `business_discovery` (only if IG Business OAuth is connected).

NEVER copies scripts verbatim or re-uploads third-party media.
Any queued job is strictly marked as INSPIRATION ONLY for 100% original research & script.
NEVER prints secrets or tokens.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import httpx

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from boardroom_engine.brains import load_env  # noqa: E402
from boardroom_engine.commander import send_telegram_alert  # noqa: E402
from scripts.social_sync import _get_posting_policy, _sb_rest  # noqa: E402
from studio_v14 import job_queue  # noqa: E402

WATCHLIST_KEY = "creator_watchlist"
SEEN_KEY = "watchlist_seen"
SEEN_MAX = 300
MAX_AGE_HOURS = 48.0
GRAPH_VER = "v21.0"
ATOM_NS = {
    "atom": "http://www.w3.org/2005/Atom",
    "yt": "http://www.youtube.com/xml/schemas/2015",
    "media": "http://search.yahoo.com/mrss/",
}
VALID_NICHES = {
    "ai_tech", "geopolitics", "cricket_sports", "bollywood_ent",
    "finance_business", "breaking_disaster", "india_stories", "history_culture",
}


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _utc_iso(dt: Optional[datetime] = None) -> str:
    return (dt or _utc_now()).astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _parse_iso(ts: Any) -> Optional[datetime]:
    s = str(ts or "").strip()
    if not s:
        return None
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(s)
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except Exception:
        return None


def _get_gemini_keys(env: Dict[str, str]) -> List[str]:
    raw = ",".join(
        str(env.get(k) or "")
        for k in ("GEMINI_API_KEY", "GEMINI_API_KEYS", "GEMINI_API_KEY_2", "GEMINI_API_KEY_3")
    )
    out: List[str] = []
    seen = set()
    for tok in re.split(r"[\s,;]+", raw):
        k = tok.strip().strip('"').strip("'")
        if len(k) >= 16 and k not in seen:
            seen.add(k)
            out.append(k)
    return out


def _call_gemini_json(prompt: str, env: Dict[str, str]) -> Optional[Dict[str, Any]]:
    keys = _get_gemini_keys(env)
    if not keys:
        return None
    models = ("gemini-3.5-flash-lite", "gemini-flash-lite-latest", "gemini-flash-latest")
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.25, "maxOutputTokens": 500, "responseMimeType": "application/json"},
    }
    for model in models:
        for key in keys[:2]:
            try:
                r = httpx.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}",
                    json=payload,
                    timeout=18.0,
                )
                if r.status_code != 200:
                    continue
                parts = ((r.json().get("candidates") or [{}])[0].get("content") or {}).get("parts") or []
                raw = "".join(str(p.get("text") or "") for p in parts).strip()
                raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw, flags=re.I).strip()
                data = json.loads(raw)
                if isinstance(data, dict):
                    return data
            except Exception:
                continue
    return None


def _fetch_yt_transcript_snippet(video_id: str, max_chars: int = 900) -> str:
    vid = str(video_id or "").strip()
    if not vid:
        return ""
    try:
        from youtube_transcript_api import YouTubeTranscriptApi
        if hasattr(YouTubeTranscriptApi, "get_transcript"):
            rows = YouTubeTranscriptApi.get_transcript(vid, languages=["hi", "en", "en-IN"])
            txt = " ".join(str(r.get("text") or "") for r in rows)
        else:
            api = YouTubeTranscriptApi()
            fetched = api.fetch(vid, languages=["hi", "en", "en-IN"])
            txt = " ".join(str(getattr(item, "text", "") or "") for item in fetched)
        return re.sub(r"\s+", " ", txt).strip()[:max_chars]
    except Exception:
        return ""


def _parse_yt_rss(xml_text: str, cutoff_utc: datetime) -> List[Dict[str, str]]:
    items: List[Dict[str, str]] = []
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        return items
    for entry in root.findall("atom:entry", ATOM_NS):
        vid_el = entry.find("yt:videoId", ATOM_NS)
        title_el = entry.find("atom:title", ATOM_NS)
        pub_el = entry.find("atom:published", ATOM_NS)
        link_el = entry.find("atom:link", ATOM_NS)
        desc_el = entry.find("media:group/media:description", ATOM_NS)
        vid = str(vid_el.text or "").strip() if vid_el is not None else ""
        title = str(title_el.text or "").strip() if title_el is not None else ""
        pub_s = str(pub_el.text or "").strip() if pub_el is not None else ""
        dt = _parse_iso(pub_s)
        if not (vid and title and dt) or dt < cutoff_utc:
            continue
        url = str(link_el.attrib.get("href") or f"https://www.youtube.com/watch?v={vid}") if link_el is not None else f"https://www.youtube.com/watch?v={vid}"
        desc = str(desc_el.text or "").strip()[:500] if desc_el is not None else ""
        items.append({"uid": f"yt:{vid}", "video_id": vid, "title": title, "url": url, "desc": desc, "published_at": _utc_iso(dt)})
    return items


def _fetch_ig_business_media(ig_channel: Dict[str, Any], handle: str, cutoff_utc: datetime) -> Tuple[List[Dict[str, str]], str]:
    tok = str(ig_channel.get("access_token") or "").strip()
    ig_id = str(ig_channel.get("external_id") or "").strip()
    uname = re.sub(r"[^A-Za-z0-9._]", "", str(handle or "").lstrip("@"))
    if not (tok and ig_id and uname):
        return [], "ig_missing_creds"
    fields = f"business_discovery.username({uname}){{media.limit(5){{id,caption,media_type,permalink,timestamp}}}}"
    try:
        r = httpx.get(
            f"https://graph.facebook.com/{GRAPH_VER}/{ig_id}",
            params={"fields": fields, "access_token": tok},
            timeout=18.0,
        )
        if r.status_code != 200:
            return [], f"HTTP_{r.status_code}"
        media = (((r.json().get("business_discovery") or {}).get("media") or {}).get("data")) or []
        out: List[Dict[str, str]] = []
        for m in media:
            mid = str(m.get("id") or "").strip()
            dt = _parse_iso(m.get("timestamp"))
            if not (mid and dt) or dt < cutoff_utc:
                continue
            cap = re.sub(r"\s+", " ", str(m.get("caption") or "").strip())
            title = (cap[:120] or f"IG {m.get('media_type') or 'POST'} by @{uname}")
            out.append({
                "uid": f"ig:{mid}",
                "video_id": mid,
                "title": title,
                "url": str(m.get("permalink") or f"https://www.instagram.com/{uname}/"),
                "desc": cap[:500],
                "published_at": _utc_iso(dt),
            })
        return out, "ok"
    except Exception as exc:
        return [], type(exc).__name__


def _detect_niche_fb(text: str, default_niche: str = "") -> str:
    if default_niche in VALID_NICHES:
        return default_niche
    t = str(text or "").lower()
    if re.search(r"\b(isro|ai|openai|gemini|chip|gpu|tech|space|rocket|science|quantum)\b", t):
        return "ai_tech"
    if re.search(r"\b(rbi|sebi|upi|gdp|nifty|stock|finance|bank|tax|economy|startup)\b", t):
        return "finance_business"
    if re.search(r"\b(cricket|ipl|bcci|kohli|rohit|match|t20|odi)\b", t):
        return "cricket_sports"
    if re.search(r"\b(bollywood|film|movie|actor|box office|ott)\b", t):
        return "bollywood_ent"
    if re.search(r"\b(history|ancient|empire|temple|fort|heritage)\b", t):
        return "history_culture"
    if re.search(r"\b(china|pakistan|usa|border|army|navy|missile|diplomacy|defence)\b", t):
        return "geopolitics"
    return "india_stories"


def _evaluate_item(creator: Dict[str, Any], item: Dict[str, str], snippet: str, env: Dict[str, str]) -> Dict[str, Any]:
    handle = str(creator.get("handle") or "")
    pref_niche = str(creator.get("niche") or "")
    prompt = (
        "You evaluate newly uploaded creator videos for 'Newspaper Exclusive', an Indian Hindi/Hinglish Shorts explainer channel.\n"
        "NEVER copy the creator's title or script verbatim — propose a fresh, original news/explainer angle if relevant.\n"
        f"Creator: {handle} ({creator.get('platform')})\n"
        f"Title: {item['title']}\n"
        f"Description: {item['desc'][:350]}\n"
        f"Transcript snippet: {snippet[:700]}\n"
        "Return STRICT JSON ONLY:\n"
        '{"score": 1-10 number, "original_topic": "fresh non-clickbait news/explainer headline <= 110 chars", '
        '"hook_angle": "1-line curiosity angle (inspiration only)", '
        '"niche": "ai_tech|geopolitics|cricket_sports|bollywood_ent|finance_business|breaking_disaster|india_stories|history_culture", '
        '"is_promo_or_vlog": true/false, "reason": "short 1-line reason"}'
    )
    parsed = _call_gemini_json(prompt, env)
    if isinstance(parsed, dict):
        try:
            score = round(max(1.0, min(10.0, float(parsed.get("score") or 5.0))), 1)
        except Exception:
            score = 5.0
        is_promo = bool(parsed.get("is_promo_or_vlog"))
        niche = str(parsed.get("niche") or "").strip().lower()
        if niche not in VALID_NICHES:
            niche = _detect_niche_fb(f"{item['title']} {parsed.get('original_topic', '')}", pref_niche)
        decision = "skip" if is_promo or score < 5.0 else ("auto_queue" if score >= 7.5 else "alert_only")
        return {
            "score": score,
            "decision": decision,
            "original_topic": str(parsed.get("original_topic") or item["title"]).strip()[:160],
            "hook_angle": str(parsed.get("hook_angle") or "").strip()[:240],
            "niche": niche,
            "reason": str(parsed.get("reason") or "AI evaluated").strip()[:160],
        }
    return {
        "score": 5.0,
        "decision": "alert_only",
        "original_topic": item["title"][:160],
        "hook_angle": "",
        "niche": _detect_niche_fb(item["title"], pref_niche),
        "reason": "AI unavailable — alert only fallback",
    }


def _load_setting(key: str, default: Any, env: Dict[str, str]) -> Any:
    ok, _, rows, _ = _sb_rest("GET", f"system_settings?key=eq.{key}&select=value_json&limit=1", env=env)
    if ok and isinstance(rows, list) and rows and rows[0].get("value_json") is not None:
        return rows[0]["value_json"]
    return default


def _save_setting(key: str, val: Any, env: Dict[str, str]) -> bool:
    ok, _, _, _ = _sb_rest(
        "POST",
        "system_settings?on_conflict=key",
        prefer="resolution=merge-duplicates",
        body={"key": key, "value_json": val, "updated_at": _utc_iso()},
        env=env,
    )
    return bool(ok)


def run_scan(env: Dict[str, str], dry_run: bool = False) -> int:
    if not dry_run and job_queue.is_automation_paused(env=env):
        print("[WATCHLIST] automation_paused=true — skipping.", flush=True)
        return 0

    creators_raw = _load_setting(WATCHLIST_KEY, [], env)
    creators = [dict(c) for c in creators_raw if isinstance(c, dict) and c.get("handle")] if isinstance(creators_raw, list) else []
    if not creators:
        print("[WATCHLIST] Watchlist is empty — nothing to scan.", flush=True)
        return 0

    seen_raw = _load_setting(SEEN_KEY, [], env)
    seen_list: List[str] = [str(x) for x in seen_raw] if isinstance(seen_raw, list) else []
    seen_set = set(seen_list)

    ok_ig, _, ig_rows, _ = _sb_rest("GET", "channels?platform=eq.instagram&select=id,external_id,access_token,token_expires_at&limit=5", env=env)
    ig_channel = next((c for c in (ig_rows if ok_ig and isinstance(ig_rows, list) else []) if c.get("external_id") and c.get("access_token")), None)

    policy = _get_posting_policy(env, default_cap=1)
    rem_uploads = int(policy.get("remaining_uploads") or 0)
    cutoff_utc = _utc_now() - timedelta(hours=MAX_AGE_HOURS)
    queued_cnt = 0
    spotted_cnt = 0

    for c in creators:
        plat = str(c.get("platform") or "").strip().lower()
        handle = str(c.get("handle") or "").strip()
        new_items: List[Dict[str, str]] = []
        note = "ok"

        if plat == "youtube":
            cid = str(c.get("channel_id") or "").strip()
            if not cid:
                print(f"[WATCHLIST WARN] {handle}: missing channel_id — skipping.", flush=True)
                continue
            try:
                r = httpx.get(
                    f"https://www.youtube.com/feeds/videos.xml?channel_id={cid}",
                    headers={"User-Agent": "Mozilla/5.0 (compatible; ShortsEmpireRSS/2.0)"},
                    timeout=15.0,
                )
                if r.status_code == 200:
                    new_items = [it for it in _parse_yt_rss(r.text, cutoff_utc) if it["uid"] not in seen_set]
                    c["status"] = "active"
                else:
                    note = f"rss_HTTP_{r.status_code}"
            except Exception as exc:
                note = f"rss_exc:{type(exc).__name__}"
        elif plat == "instagram":
            if not ig_channel:
                c["status"] = "pending_ig_oauth"
                print(f"[WATCHLIST] Skipping IG {handle} (no connected IG Business channel).", flush=True)
                continue
            c["status"] = "active"
            fetched_ig, note = _fetch_ig_business_media(ig_channel, handle, cutoff_utc)
            new_items = [it for it in fetched_ig if it["uid"] not in seen_set]
        else:
            continue

        c["last_checked_at"] = _utc_iso()
        if note != "ok":
            print(f"[WATCHLIST WARN] {plat}:{handle} -> {note}", flush=True)
            continue

        # Process oldest-first so last_video_title ends up as newest
        for item in reversed(new_items[:4]):
            spotted_cnt += 1
            seen_list.append(item["uid"])
            seen_set.add(item["uid"])
            c["last_video_title"] = item["title"][:160]

            snippet = _fetch_yt_transcript_snippet(item["video_id"]) if plat == "youtube" else ""
            ev = _evaluate_item(c, item, snippet, env)
            decision = ev["decision"]
            can_queue = decision == "auto_queue" and bool(c.get("auto_queue", True)) and rem_uploads > 0

            print(
                f"[WATCHLIST] {handle} | score={ev['score']}/10 | dec={decision} | queue={can_queue} | {item['title'][:80]}",
                flush=True,
            )

            queued_id_txt = ""
            if can_queue and not dry_run:
                insp_note = (
                    "INSPIRATION ONLY — write 100% original script & verify facts independently. "
                    f"Do NOT copy title/script/media. Source inspiration: {handle} ({item['url']}). "
                    f"Hook angle: {ev['hook_angle']}. Reason: {ev['reason']}."
                )
                enq = job_queue.enqueue_job(
                    ev["original_topic"],
                    niche=ev["niche"],
                    source="github_cron",
                    job_type="create",
                    edit_instructions=insp_note,
                    runner_preference="auto",
                    env=env,
                )
                if enq.get("ok") and not enq.get("deduped"):
                    jid = int((enq.get("job") or {}).get("id") or 0)
                    queued_cnt += 1
                    rem_uploads = max(0, rem_uploads - 1)
                    queued_id_txt = f" -> Queued #{jid} (auto)"
                elif enq.get("deduped"):
                    queued_id_txt = " -> Already in queue (deduped)"
            elif decision == "auto_queue" and not bool(c.get("auto_queue", True)):
                queued_id_txt = " (auto_queue OFF)"
            elif decision == "auto_queue" and rem_uploads <= 0:
                queued_id_txt = " (quota ceiling reached)"

            if not dry_run and decision != "skip":
                short_title = item["title"][:95]
                msg_lines = [
                    f"👀 Watchlist: {handle} uploaded \"{short_title}\" | Score: {ev['score']}/10 | Decision: {decision}{queued_id_txt}",
                    f"Original Angle ({ev['niche']}): {ev['original_topic']}",
                ]
                if ev.get("hook_angle"):
                    msg_lines.append(f"Hook Idea: {ev['hook_angle']}")
                if ev.get("reason"):
                    msg_lines.append(f"Reason: {ev['reason']}")
                send_telegram_alert("\n".join(msg_lines), env=env)

    if not dry_run:
        _save_setting(WATCHLIST_KEY, creators, env)
        _save_setting(SEEN_KEY, seen_list[-SEEN_MAX:], env)

    print(f"[WATCHLIST DONE] creators={len(creators)} spotted={spotted_cnt} queued={queued_cnt} dry_run={dry_run}", flush=True)
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Safe hourly Creator Watchlist scanner")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    return run_scan(load_env(), dry_run=args.dry_run)


if __name__ == "__main__":
    raise SystemExit(main())
