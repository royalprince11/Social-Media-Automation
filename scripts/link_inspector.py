"""Direct YouTube / Instagram Link Inspector (V2 Intelligence — Part B).

Inspects a user-dropped YouTube or Instagram video/reel URL (NO cookies, NO scraping bots),
extracts metadata + optional YT captions, generates a 100% ORIGINAL inspiration brief via AI,
enqueues a fresh Newspaper Exclusive `create` job (`runner_preference="auto"`), and notifies Telegram.

NEVER copies scripts verbatim or re-uploads third-party media.
NEVER prints secrets or tokens.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import parse_qs, urlparse

import httpx

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from boardroom_engine.brains import load_env  # noqa: E402
from boardroom_engine.commander import send_telegram_alert  # noqa: E402
from studio_v14 import job_queue  # noqa: E402

VALID_NICHES = {
    "tech_ai", "ai_tech", "geopolitics", "india_geopolitics", "cricket_sports", "bollywood_ent",
    "finance_business", "breaking_disaster", "india_stories", "history_culture", "history_untold",
    "science_mystery",
}


def _normalize_niche(raw: str) -> str:
    n = str(raw or "").strip().lower()
    if n == "ai_tech":
        return "tech_ai"
    return n


def detect_platform_and_id(url: str) -> Tuple[str, str]:
    u = str(url or "").strip()
    try:
        p = urlparse(u)
    except Exception:
        return "", ""
    host = re.sub(r"^(?:www\.|m\.)", "", (p.netloc or "").lower())
    path = p.path or ""
    if host == "youtu.be":
        vid = path.strip("/").split("/")[0]
        return ("youtube", vid) if vid else ("", "")
    if "youtube.com" in host:
        if path.startswith("/shorts/"):
            vid = path.split("/shorts/", 1)[1].split("/")[0]
            return ("youtube", vid) if vid else ("", "")
        qs = parse_qs(p.query or "")
        vid = (qs.get("v") or [""])[0]
        return ("youtube", vid) if vid else ("", "")
    if "instagram.com" in host:
        m = re.match(r"^/(reel|p)/([A-Za-z0-9_-]+)", path)
        if m:
            return "instagram", m.group(2)
    return "", ""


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
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.3, "maxOutputTokens": 650, "responseMimeType": "application/json"},
    }
    for model in ("gemini-3.5-flash-lite", "gemini-flash-lite-latest", "gemini-flash-latest"):
        for key in keys[:2]:
            try:
                r = httpx.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}",
                    json=payload,
                    timeout=20.0,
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


def _run_yt_dlp_meta(url: str) -> Tuple[Optional[Dict[str, Any]], str]:
    try:
        r = subprocess.run(
            ["yt-dlp", "--dump-json", "--no-download", "--no-playlist", url],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=45,
        )
        if r.returncode == 0 and (r.stdout or "").strip():
            first_line = r.stdout.strip().splitlines()[0]
            data = json.loads(first_line)
            if isinstance(data, dict):
                return data, "ok"
        err = ((r.stderr or "") + " " + (r.stdout or "")).strip()[:240]
        return None, err or f"rc_{r.returncode}"
    except FileNotFoundError:
        return None, "yt_dlp_not_installed"
    except Exception as exc:
        return None, type(exc).__name__


def _fetch_yt_oembed(url: str) -> Optional[Dict[str, Any]]:
    try:
        r = httpx.get("https://www.youtube.com/oembed", params={"url": url, "format": "json"}, timeout=12.0)
        if r.status_code == 200:
            d = r.json()
            if isinstance(d, dict) and d.get("title"):
                return {
                    "title": str(d.get("title") or ""),
                    "uploader": str(d.get("author_name") or ""),
                    "description": "",
                }
    except Exception:
        pass
    return None


def _fetch_yt_captions(video_id: str, max_chars: int = 1600) -> str:
    if not video_id:
        return ""
    try:
        from youtube_transcript_api import YouTubeTranscriptApi
        if hasattr(YouTubeTranscriptApi, "get_transcript"):
            rows = YouTubeTranscriptApi.get_transcript(video_id, languages=["hi", "en", "en-IN"])
            txt = " ".join(str(r.get("text") or "") for r in rows)
        else:
            api = YouTubeTranscriptApi()
            fetched = api.fetch(video_id, languages=["hi", "en", "en-IN"])
            txt = " ".join(str(getattr(item, "text", "") or "") for item in fetched)
        return re.sub(r"\s+", " ", txt).strip()[:max_chars]
    except Exception:
        return ""


def _detect_niche_fb(text: str) -> str:
    t = str(text or "").lower()
    if re.search(r"\b(isro|ai|openai|gemini|chip|gpu|tech|space|rocket|science|quantum)\b", t):
        return "tech_ai"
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


def _analyze_link_with_ai(platform: str, url: str, meta: Dict[str, Any], captions: str, env: Dict[str, str]) -> Dict[str, Any]:
    title = str(meta.get("title") or "").strip()[:220]
    uploader = str(meta.get("uploader") or meta.get("channel") or "").strip()[:80]
    desc = str(meta.get("description") or "").strip()[:700]
    prompt = (
        "Analyze this third-party video link as INSPIRATION ONLY for 'Newspaper Exclusive', an original Indian Hindi/Hinglish Shorts channel.\n"
        "STRICT COPYRIGHT RULE: Do NOT copy sentences or scripts verbatim. Produce a fresh, independently researched topic angle.\n"
        f"Platform: {platform}\nCreator: {uploader}\nURL: {url}\nTitle: {title}\nDescription: {desc}\nCaptions snippet: {captions[:1200]}\n"
        "Return STRICT JSON ONLY:\n"
        '{"original_topic": "fresh accurate headline <= 120 chars", '
        '"niche": "ai_tech|geopolitics|cricket_sports|bollywood_ent|finance_business|breaking_disaster|india_stories|history_culture", '
        '"viral_score": 1-10 number, "hook_style": "short style note", '
        '"key_points": ["3-5 factual angles to verify independently"], '
        '"inspiration_brief": "2-line original storytelling brief"}'
    )
    parsed = _call_gemini_json(prompt, env)
    if isinstance(parsed, dict):
        try:
            vs = round(max(1.0, min(10.0, float(parsed.get("viral_score") or 7.0))), 1)
        except Exception:
            vs = 7.0
        niche = _normalize_niche(str(parsed.get("niche") or ""))
        if niche not in VALID_NICHES:
            niche = _detect_niche_fb(f"{title} {parsed.get('original_topic', '')}")
        niche = _normalize_niche(niche)
        kpts = [str(k).strip()[:160] for k in (parsed.get("key_points") or []) if str(k).strip()][:5]
        return {
            "original_topic": str(parsed.get("original_topic") or title or "Inspected Topic").strip()[:180],
            "niche": niche,
            "viral_score": vs,
            "hook_style": str(parsed.get("hook_style") or "Curiosity explainer hook").strip()[:120],
            "key_points": kpts,
            "inspiration_brief": str(parsed.get("inspiration_brief") or "").strip()[:400],
        }
    return {
        "original_topic": (title or f"Topic inspired by {platform} video")[:180],
        "niche": _detect_niche_fb(f"{title} {desc}"),
        "viral_score": 6.5,
        "hook_style": "Curiosity explainer hook",
        "key_points": [title[:120]] if title else [],
        "inspiration_brief": "Research facts independently and write a 100% original Hindi Short.",
    }


def inspect_url(url: str, env: Dict[str, str], dry_run: bool = False) -> int:
    plat, vid_id = detect_platform_and_id(url)
    if not plat:
        msg = "⚠️ Supported link nahi laga. YouTube (watch/shorts/youtu.be) ya Instagram (reel/p) link bhejo."
        print(msg, flush=True)
        if not dry_run:
            send_telegram_alert(msg, env=env)
        return 0

    meta, err_info = _run_yt_dlp_meta(url)
    captions = _fetch_yt_captions(vid_id) if plat == "youtube" else ""

    if meta is None and plat == "youtube":
        meta = _fetch_yt_oembed(url)
        if meta:
            print("[LINK-INSPECT] yt-dlp unavailable/throttled — used official YouTube oEmbed fallback.", flush=True)

    if meta is None:
        if plat == "instagram":
            friendly = (
                "🔒 Instagram ne bina login ke is Reel/Post ka metadata block kar diya "
                "(Meta login wall — hum cookies/passwords store nahi karte).\n\n"
                "Bas 1-line topic summary reply kar do (e.g. 'ISRO new rocket test angle'), "
                "main turant original video queue kar dunga!"
            )
            print(f"[LINK-INSPECT] IG blocked ({err_info[:120]}) — asked user for 1-line summary.", flush=True)
            if not dry_run:
                send_telegram_alert(friendly, env=env)
            return 0
        fail_msg = f"⚠️ YouTube link scan fail hua ({err_info[:140]}). 1-line topic summary reply kar do, main queue kar dunga."
        print(f"[LINK-INSPECT] {fail_msg}", flush=True)
        if not dry_run:
            send_telegram_alert(fail_msg, env=env)
        return 0

    analysis = _analyze_link_with_ai(plat, url, meta, captions, env)
    kp_txt = "; ".join(analysis["key_points"])
    insp_note = (
        "INSPIRATION ONLY — write 100% original script & verify facts independently. "
        f"Source ref ({plat}): {url}. "
        f"Hook style: {analysis['hook_style']}. "
        f"Key angles: {kp_txt}. "
        f"Brief: {analysis['inspiration_brief']}"
    )

    if dry_run:
        print(json.dumps({"platform": plat, "video_id": vid_id, "analysis": analysis, "meta_title": meta.get("title")}, indent=2, ensure_ascii=False))
        return 0

    enq = job_queue.enqueue_job(
        analysis["original_topic"],
        niche=analysis["niche"],
        source="telegram",
        job_type="create",
        edit_instructions=insp_note[:1900],
        runner_preference="auto",
        env=env,
    )
    if enq.get("ok"):
        jid = int((enq.get("job") or {}).get("id") or 0)
        ded_note = " (pehle se queue mein tha)" if enq.get("deduped") else ""
        confirm = (
            f"🎬 Link Scanned! Topic: {analysis['original_topic']} | "
            f"Score: {analysis['viral_score']}/10 | Niche: {analysis['niche']} | "
            f"Queued as #{jid} (runner=auto){ded_note}."
        )
        if analysis["hook_style"]:
            confirm += f"\nHook Style: {analysis['hook_style']}"
        send_telegram_alert(confirm, env=env)
        print(confirm, flush=True)
        return 0

    err_msg = f"❌ Link scan ho gaya par queue fail hua: {enq.get('error') or 'unknown'}"
    send_telegram_alert(err_msg, env=env)
    print(err_msg, flush=True)
    return 1


def main() -> int:
    ap = argparse.ArgumentParser(description="Direct YouTube/Instagram Link Inspector")
    ap.add_argument("--url", required=True)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    return inspect_url(args.url, load_env(), dry_run=args.dry_run)


if __name__ == "__main__":
    raise SystemExit(main())
