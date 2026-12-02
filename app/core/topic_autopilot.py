import json
import logging
import os
import re
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import httpx

log = logging.getLogger(__name__)

HISTORY_PATH = Path("data/topic_history.json")

MODE_RSS_QUERIES = {
    "facttechz": [
        "NASA OR ISRO OR space discovery OR physics mystery",
        "deep ocean OR earth science OR human brain scientific breakthrough",
    ],
    "ai_hacks": [
        "AI model release OR OpenAI OR Anthropic OR Google Gemini OR NVIDIA AI",
        "free AI tool OR coding agent OR automation workflow breakthrough",
    ],
    "news": [
        "India economy OR RBI OR UPI OR semiconductor OR ISRO major update",
        "India geopolitics OR global tech policy breaking impact",
    ],
}

EVERGREEN_BACKUP = {
    "facttechz": [
        "Why Deep Sea Submarines Implode Faster Than Your Brain Can Feel Pain",
        "Why Time Runs Faster on Mount Everest Than at Sea Level",
        "How Voyager 1 Still Sends Data From 24 Billion Kilometers Away",
        "Why Antarctica Has a Blood Red Waterfall That Never Freezes",
        "Why the Ocean Floor Is Less Mapped Than the Surface of Mars",
    ],
    "ai_hacks": [
        "How Autonomous AI Coding Agents Debug Entire Repositories in Minutes",
        "Why Open-Weight AI Models Are Disrupting Paid Cloud Subscriptions",
        "How Long-Context 1M Token AI Models Process Entire Codebases Locally",
    ],
    "news": [
        "How India UPI Cross-Border Payments Are Expanding Across Global Markets",
        "Why India Semiconductor Mission Is Reshaping Global Chip Supply Chains",
    ],
}


def _norm_key(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", str(text or "").lower()).strip()


def load_topic_history() -> List[Dict[str, str]]:
    if not HISTORY_PATH.is_file():
        return []
    try:
        data = json.loads(HISTORY_PATH.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except Exception:
        return []


def record_topic_used(topic: str, mode: str, source: str = "autopilot") -> None:
    HISTORY_PATH.parent.mkdir(parents=True, exist_ok=True)
    hist = load_topic_history()
    norm = _norm_key(topic)
    if any(_norm_key(h.get("topic", "")) == norm for h in hist[-80:]):
        return
    hist.append({
        "topic": topic.strip(),
        "mode": mode,
        "source": source,
        "used_at_utc": datetime.now(timezone.utc).isoformat(),
    })
    HISTORY_PATH.write_text(json.dumps(hist[-120:], ensure_ascii=False, indent=2), encoding="utf-8")


def _is_recent_duplicate(candidate: str, history: List[Dict[str, str]]) -> bool:
    c_words = set(_norm_key(candidate).split())
    if len(c_words) < 3:
        return True
    for row in history[-60:]:
        h_words = set(_norm_key(row.get("topic", "")).split())
        if not h_words:
            continue
        overlap = len(c_words & h_words) / max(1, min(len(c_words), len(h_words)))
        if overlap >= 0.65:
            return True
    return False


def _fetch_google_news_rss(query: str, limit: int = 8) -> List[Dict[str, Any]]:
    q = urllib.parse.quote_plus(query)
    url = f"https://news.google.com/rss/search?q={q}&hl=en-IN&gl=IN&ceid=IN:en"
    out: List[Dict[str, Any]] = []
    try:
        with httpx.Client(timeout=12.0, follow_redirects=True, headers={"User-Agent": "Mozilla/5.0"}) as client:
            r = client.get(url)
            if r.status_code != 200:
                return []
        root = ET.fromstring(r.text)
        for item in root.findall(".//item")[:limit]:
            raw_title = (item.findtext("title") or "").strip()
            clean_title = re.sub(r"\s+-\s+[^-]+$", "", raw_title).strip()
            link = (item.findtext("link") or "").strip()
            if len(clean_title) >= 20:
                out.append({"title": clean_title, "url": link, "source": "google_news_rss", "score": 82.0})
    except Exception as exc:
        log.warning("[TopicAutopilot] Google News RSS failed (%s): %s", query[:30], exc)
    return out


def _fetch_hackernews_ai(limit: int = 10) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    ai_kw = re.compile(r"\b(ai|llm|gpt|claude|gemini|nvidia|agent|model|open[- ]source|robot|chip|gpu)\b", re.I)
    try:
        with httpx.Client(timeout=10.0) as client:
            ids = client.get("https://hacker-news.firebaseio.com/v0/topstories.json").json()[:30]
            for sid in ids:
                if len(out) >= limit:
                    break
                item = client.get(f"https://hacker-news.firebaseio.com/v0/item/{sid}.json").json() or {}
                title = str(item.get("title") or "").strip()
                score = int(item.get("score") or 0)
                if title and score >= 80 and ai_kw.search(title):
                    out.append({
                        "title": title,
                        "url": str(item.get("url") or f"https://news.ycombinator.com/item?id={sid}"),
                        "source": "hackernews_top",
                        "score": min(99.0, 70.0 + score / 15.0),
                    })
    except Exception as exc:
        log.warning("[TopicAutopilot] HackerNews fetch failed: %s", exc)
    return out


def _sharpen_explainer_angle(raw_title: str, mode: str) -> str:
    """Turn a raw news/RSS headline into a crisp, factual explainer topic (never clickbait gibberish)."""
    s_key = (os.getenv("SARVAM_API_KEY") or "").strip()
    if not s_key:
        return raw_title
    prompt = (
        f"Convert this live headline into ONE crisp, factual English YouTube Shorts explainer topic title "
        f"(8-14 words, no clickbait emojis, preserve the exact real entity/discovery/company name, mode={mode}).\n"
        f"Headline: {raw_title}\n"
        f"Return ONLY the single topic title line."
    )
    try:
        with httpx.Client(
            timeout=12.0,
            headers={"api-subscription-key": s_key, "Content-Type": "application/json"},
        ) as client:
            r = client.post(
                "https://api.sarvam.ai/v1/chat/completions",
                json={
                    "model": "sarvam-105b-conversations",
                    "messages": [{"role": "user", "content": prompt}],
                    "temperature": 0.3,
                    "max_tokens": 60,
                },
            )
            if r.status_code == 200:
                txt = (r.json().get("choices", [{}])[0].get("message", {}).get("content") or "").strip()
                txt = txt.splitlines()[0].strip(" \"'`-•*")
                if 18 <= len(txt) <= 115:
                    return txt
    except Exception:
        pass
    return raw_title


def pick_fresh_topic(content_mode: str = "facttechz", channel_id: str = "channel_04", record: bool = False) -> Dict[str, Any]:
    mode = (content_mode or "facttechz").strip().lower()
    if mode not in MODE_RSS_QUERIES:
        mode = "facttechz"
    history = load_topic_history()
    candidates: List[Dict[str, Any]] = []

    # 1. Free YouTube Public Atom RSS Outliers (0 quota, 0 yt-dlp)
    try:
        from app.core.viral_youtube_radar import ViralYouTubeRadar
        scan = ViralYouTubeRadar.scan(mode=mode, max_channels=12, max_age_days=14, top_n=10, resolve_missing=False)
        for it in (scan.get("items") or []):
            t = str(it.get("title") or "").strip()
            if len(t) >= 18:
                candidates.append({
                    "title": t,
                    "url": str(it.get("url") or ""),
                    "source": f"youtube_rss:{it.get('channel_name', '')}",
                    "score": float(it.get("viral_score") or 75.0),
                })
    except Exception as exc:
        log.warning("[TopicAutopilot] ViralYouTubeRadar skipped: %s", exc)

    # 2. HackerNews Top AI/Tech stories for ai_hacks
    if mode == "ai_hacks":
        candidates.extend(_fetch_hackernews_ai(limit=8))

    # 3. Free Google News India RSS (mode-specific credible topics)
    for q in MODE_RSS_QUERIES[mode]:
        candidates.extend(_fetch_google_news_rss(q, limit=6))

    # Sort highest score first & drop duplicates
    candidates.sort(key=lambda x: float(x.get("score") or 0), reverse=True)
    for cand in candidates:
        title = cand["title"]
        if _is_recent_duplicate(title, history):
            continue
        angle = _sharpen_explainer_angle(title, mode)
        if record:
            record_topic_used(angle, mode, cand["source"])
        return {
            "topic": angle,
            "raw_headline": title,
            "source": cand["source"],
            "source_url": cand.get("url", ""),
            "score": cand.get("score", 80.0),
        }

    # Offline evergreen rotation (also deduplicated)
    backups = EVERGREEN_BACKUP.get(mode, EVERGREEN_BACKUP["facttechz"])
    for b in backups:
        if not _is_recent_duplicate(b, history):
            if record:
                record_topic_used(b, mode, "evergreen_backup")
            return {"topic": b, "raw_headline": b, "source": "evergreen_backup", "source_url": "", "score": 70.0}

    chosen = backups[datetime.now(timezone.utc).timetuple().tm_yday % len(backups)]
    return {"topic": chosen, "raw_headline": chosen, "source": "evergreen_rotate", "source_url": "", "score": 70.0}
