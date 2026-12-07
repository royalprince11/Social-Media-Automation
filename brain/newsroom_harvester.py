"""
V14.0 Departmental Autonomous Newsroom & Story-Pack Harvester.
Runs hourly across all 7 isolated niches:
  Dept 1: 4-Layer Rotating Discovery (Intel Bridge + Rotating Web Angles + Reddit Forums + Google Trends/YouTube)
  Dept 2: YouTube Rising Video & Audience Question Miner
  Dept 3: Niche Brain Quality Filter (Quality Over Quota — saves ONLY high-signal stories!)
  Dept 4: Multi-Source Media Harvester (YouTube clean 3-5s clips + 720p screenshots + multi-domain photos -> Telegram Vault)
  Dept 5: Story-Pack Archivist + Smart Urgency Auto-Scheduler (_story_packs/{niche}.json)
"""
from __future__ import annotations

import argparse
import html as _html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple
from urllib.parse import urlparse

import httpx

ROOT = Path(__file__).resolve().parents[1]
IST = timezone(timedelta(hours=5, minutes=30))
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"}
REDDIT_UA = {"User-Agent": "ShortsEmpireNewsroom/14.0 (autonomous research bot)"}

ALL_NICHES = (
    "breaking_news",
    "cricket_sports",
    "finance_business",
    "tech_ai",
    "india_geopolitics",
    "science_mystery",
    "history_untold",
)

# Rotating viral angles — changes EVERY HOUR so morning vs evening scans hit fresh domains & stories!
ROTATING_ANGLES = (
    "breakthrough", "controversy", "record", "secret", "crash", "leaked",
    "ban", "explained", "exposed", "shocking", "launch", "crisis",
)

NICHE_DYNAMIC_SEEDS: Dict[str, List[str]] = {
    "tech_ai": ["AI", "semiconductor", "OpenAI", "Nvidia", "smartphone India", "cybersecurity", "robotics", "Apple"],
    "finance_business": ["RBI", "stock market India", "startup India", "inflation India", "gold price", "IPO India", "economy"],
    "cricket_sports": ["India cricket", "BCCI", "IPL", "Virat Kohli", "Rohit Sharma", "ICC cricket", "Bumrah"],
    "india_geopolitics": ["India defence", "DRDO", "India China", "India diplomacy", "Indian Navy", "global oil", "ISRO defence"],
    "science_mystery": ["ISRO", "NASA discovery", "space", "deep ocean", "quantum physics", "mars mission", "asteroid"],
    "history_untold": ["archaeology India", "ancient discovery", "ASI excavation", "ancient empire", "historical mystery"],
    "breaking_news": ["India news", "Supreme Court India", "India economy", "world crisis", "India policy"],
}

NICHE_SUBREDDITS: Dict[str, List[str]] = {
    "tech_ai": ["technology", "artificial", "hardware"],
    "finance_business": ["IndiaInvestments", "business", "economics"],
    "cricket_sports": ["Cricket", "IPL"],
    "india_geopolitics": ["geopolitics", "IndianDefense", "worldnews"],
    "science_mystery": ["science", "space", "futurology"],
    "history_untold": ["history", "Archaeology", "ArtefactPorn"],
    "breaking_news": ["worldnews", "india", "news"],
}

BANNED_BORING_TERMS = (
    "saas seat pricing", "b2b billing", "horoscope", "rashifal", "dream11",
    "fantasy xi", "coupon code", "amazon sale deal", "sponsored", "webinar",
)

BANNED_IMG_DOMAINS = (
    "pinterest.", "ytimg.", "shutterstock.", "gettyimages.", "istockphoto.",
    "alamy.", "dreamstime.", "vecteezy.", "freepik.", "facebook.", "instagram.",
    "doubleclick.", "gravatar.", "pixel.",
)


def _load_dotenv() -> None:
    env_p = ROOT / ".env"
    if not env_p.is_file():
        return
    for ln in env_p.read_text(encoding="utf-8-sig", errors="ignore").splitlines():
        s = ln.strip()
        if s and not s.startswith("#") and "=" in s:
            k, v = s.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def _domain_of(url: str) -> str:
    try:
        d = urlparse(str(url or "")).netloc.lower()
        return d.replace("www.", "")
    except Exception:
        return ""


def _title_key(title: str) -> str:
    return re.sub(r"[^a-z0-9]", "", str(title or "").lower())[:48]


def _extract_tags(text: str, niche: str) -> List[str]:
    stop = {"the", "and", "for", "with", "from", "that", "this", "into", "over", "after", "amid", "says", "said", "will", "have", "news", "video", "today"}
    toks = [t for t in re.findall(r"[a-z0-9]{3,}", str(text or "").lower()) if t not in stop]
    return list(dict.fromkeys(toks[:8] + [niche]))[:10]


# =========================================================================
# DEPT 1: 4-LAYER ROTATING DISCOVERY (ZERO FIXED WEBSITES!)
# =========================================================================
def _discover_from_intel_bridge(niche: str) -> List[Dict[str, Any]]:
    """Layer 1A: Fixed bridge to hourly_scout.py's _state/intel_feed.json!"""
    from brain.story_packs import _sb_get_json
    out: List[Dict[str, Any]] = []
    for path in ("_state/intel_feed.json", "_state/hourly_intel_latest.json"):
        data = _sb_get_json(path)
        if not data:
            continue
        items = data if isinstance(data, list) else (data.get("clusters") or data.get("stories") or data.get("items") or [])
        for it in items:
            if not isinstance(it, dict):
                continue
            if str(it.get("niche") or "").lower() != niche:
                continue
            title = str(it.get("title") or "").strip()
            if len(title) < 14:
                continue
            out.append({
                "title": title[:145],
                "source_layer": "intel_cluster",
                "sources": list(it.get("sources") or ["IntelFeed"])[:5],
                "urls": [str(u) for u in (it.get("urls") or [it.get("url") or ""]) if u][:4],
                "image_urls": [str(u) for u in (it.get("image_urls") or []) if u][:5],
                "base_heat": float(it.get("heat_score") or 70.0),
            })
        if out:
            break
    return out[:8]


def _discover_rotating_web_news(niche: str, hour_ist: int) -> List[Dict[str, Any]]:
    """Layer 1B: Dual-engine (Google News RSS + Bing News RSS) hour-rotating discovery across diverse websites."""
    seeds = NICHE_DYNAMIC_SEEDS.get(niche, [niche])
    seed_a = seeds[hour_ist % len(seeds)]
    seed_b = seeds[(hour_ist + 3) % len(seeds)]
    angle_a = ROTATING_ANGLES[hour_ist % len(ROTATING_ANGLES)]

    queries = [
        (f"{seed_a} {angle_a}", "google"),
        (f"{seed_b}", "google"),
        (f"{seed_a} India", "bing"),
    ]

    out: List[Dict[str, Any]] = []
    seen_domains: Set[str] = set()
    seen_keys: Set[str] = set()
    try:
        with httpx.Client(timeout=11.0, headers=UA, follow_redirects=True) as client:
            for q, eng in queries:
                try:
                    if eng == "google":
                        r = client.get(
                            "https://news.google.com/rss/search",
                            params={"q": f"{q} when:5d", "hl": "en-IN", "gl": "IN", "ceid": "IN:en"},
                        )
                    else:
                        r = client.get(
                            "https://www.bing.com/news/search",
                            params={"q": q, "format": "rss", "mkt": "en-IN"},
                        )
                    if r.status_code != 200 or "<item>" not in r.text:
                        continue
                    root_el = ET.fromstring(r.text)
                    for item in root_el.findall(".//item")[:7]:
                        title = (item.findtext("title") or "").strip()
                        title = re.sub(r"\s+-\s+[^-]{2,40}$", "", title).strip()
                        link = (item.findtext("link") or "").strip()
                        src_el = item.find("source")
                        src_name = (src_el.text or "").strip() if src_el is not None and src_el.text else (_domain_of(link) or f"{eng.title()}News")
                        tk = _title_key(title)
                        if len(title) < 15 or not tk or tk in seen_keys:
                            continue
                        seen_keys.add(tk)
                        dom = src_name.lower()
                        fresh_bonus = 6.0 if dom not in seen_domains else 0.0
                        seen_domains.add(dom)
                        out.append({
                            "title": title[:145],
                            "source_layer": f"rotating_{eng}",
                            "sources": [src_name[:40]],
                            "urls": [link] if link else [],
                            "image_urls": [],
                            "base_heat": 65.0 + fresh_bonus,
                        })
                except Exception:
                    continue
    except Exception:
        pass
    return out[:14]



def _discover_reddit_early_signals(niche: str, hour_ist: int) -> List[Dict[str, Any]]:
    """Layer 1C: Early-signal forum discovery (Reddit Atom RSS + HackerNews Algolia Live API fallback)."""
    subs = NICHE_SUBREDDITS.get(niche, ["worldnews"])
    chosen_sub = subs[hour_ist % len(subs)]
    out: List[Dict[str, Any]] = []
    try:
        with httpx.Client(timeout=10.0, headers=UA, follow_redirects=True) as client:
            # Tier 1: Reddit Atom RSS (far more reliable than .json across IPs)
            r = client.get(f"https://www.reddit.com/r/{chosen_sub}/hot/.rss", params={"limit": "12"})
            if r.status_code == 200 and "<entry>" in r.text:
                root_el = ET.fromstring(r.text)
                ns = {"a": "http://www.w3.org/2005/Atom"}
                for ent in root_el.findall("a:entry", ns)[:10]:
                    title = (ent.findtext("a:title", default="", namespaces=ns) or "").strip()
                    link_el = ent.find("a:link", ns)
                    link = str(link_el.attrib.get("href") or "") if link_el is not None else ""
                    if len(title) < 18:
                        continue
                    out.append({
                        "title": title[:145],
                        "source_layer": f"reddit_r/{chosen_sub}",
                        "sources": [f"r/{chosen_sub}"],
                        "urls": [link] if link else [],
                        "image_urls": [],
                        "base_heat": 68.0,
                    })

            # Tier 2: HackerNews Algolia Live Trending API (always 200 OK, zero auth!)
            if len(out) < 3:
                seeds = NICHE_DYNAMIC_SEEDS.get(niche, [niche])
                hn_q = seeds[hour_ist % len(seeds)]
                hr = client.get(
                    "https://hn.algolia.com/api/v1/search",
                    params={"query": hn_q, "tags": "story", "hitsPerPage": "8"},
                )
                if hr.status_code == 200:
                    for hit in (hr.json().get("hits") or []):
                        title = str(hit.get("title") or "").strip()
                        pts = int(hit.get("points") or 0)
                        u = str(hit.get("url") or "")
                        if len(title) < 16 or pts < 25:
                            continue
                        out.append({
                            "title": title[:145],
                            "source_layer": "hackernews_early",
                            "sources": [_domain_of(u) or "HackerNews"],
                            "urls": [u] if u else [],
                            "image_urls": [],
                            "base_heat": min(88.0, 62.0 + (pts / 40.0)),
                        })
    except Exception:
        pass
    return out[:8]



def _discover_youtube_and_trends(niche: str) -> Tuple[List[Dict[str, Any]], List[str]]:
    """Layer 1D: Live YouTube weekly rising videos + Google Trends India spikes."""
    yt_cands: List[Dict[str, Any]] = []
    gtrends: List[str] = []
    try:
        from brain.spy_radar import fetch_google_trends_india, fetch_youtube_live_trending
        gtrends = fetch_google_trends_india(limit=8)
        for v in fetch_youtube_live_trending(niche, limit=5):
            title = str(v.get("title") or "").strip()
            views = int(v.get("views") or 0)
            vid = str(v.get("video_id") or "")
            if len(title) < 12 or not vid:
                continue
            yt_cands.append({
                "title": title[:145],
                "source_layer": "youtube_rising",
                "sources": [str(v.get("channel_handle") or "YouTube")],
                "urls": [f"https://www.youtube.com/watch?v={vid}"],
                "youtube_id": vid,
                "youtube_views": views,
                "image_urls": [],
                "base_heat": min(92.0, 62.0 + (views / 12000.0)),
            })
    except Exception:
        pass
    return yt_cands, gtrends


# =========================================================================
# DEPT 2 & 3: QUALITY FILTER + CROSS-CHECK + AUDIENCE QUESTION MINING
# =========================================================================
def _score_and_filter_candidates(
    niche: str,
    raw_cands: List[Dict[str, Any]],
    gtrends: List[str],
    existing_keys: Set[str],
    min_score: float = 62.0,
) -> List[Dict[str, Any]]:
    """
    Niche Brain Quality Filter (Quality Over Quota):
    - Clusters overlapping candidates across websites/Reddit/YouTube
    - Penalizes boring corporate/promo fluff
    - Boosts multi-source proof + Google Trend overlap + curiosity triggers
    - Drops everything below min_score (0 junk forced!).
    """
    from brain.niche_council import agent2_cross_check_topic

    gt_blob = " ".join(gtrends).lower()
    clusters: Dict[str, Dict[str, Any]] = {}
    for c in raw_cands:
        t = str(c.get("title") or "").strip()
        low = t.lower()
        if any(b in low for b in BANNED_BORING_TERMS):
            continue
        tk = _title_key(t)
        if not tk or tk in existing_keys:
            continue
        if tk not in clusters:
            clusters[tk] = {
                "title": t,
                "sources": list(c.get("sources") or []),
                "layers": [c.get("source_layer", "web")],
                "urls": list(c.get("urls") or []),
                "image_urls": list(c.get("image_urls") or []),
                "youtube_ids": [c["youtube_id"]] if c.get("youtube_id") else [],
                "base_heat": float(c.get("base_heat") or 60.0),
            }
        else:
            cl = clusters[tk]
            cl["sources"] = list(dict.fromkeys(cl["sources"] + list(c.get("sources") or [])))
            cl["layers"] = list(dict.fromkeys(cl["layers"] + [c.get("source_layer", "web")]))
            cl["urls"] = list(dict.fromkeys(cl["urls"] + list(c.get("urls") or [])))
            cl["image_urls"] = list(dict.fromkeys(cl["image_urls"] + list(c.get("image_urls") or [])))
            if c.get("youtube_id"):
                cl["youtube_ids"].append(c["youtube_id"])
            cl["base_heat"] = max(cl["base_heat"], float(c.get("base_heat") or 60.0)) + 8.0

    scored: List[Dict[str, Any]] = []
    curiosity_re = re.compile(r"\b(billion|crore|million|secret|ban|crash|record|breakthrough|shock|why|how|first|war|ai|launch|exposed|collapse|discovered|warning|india)\b", re.I)

    for cl in clusters.values():
        sc = cl["base_heat"]
        sc += min(18.0, (len(cl["sources"]) - 1) * 7.0)
        sc += min(12.0, (len(cl["layers"]) - 1) * 6.0)
        if curiosity_re.search(cl["title"]):
            sc += 7.0
        # Check Google Trends India spike overlap
        t_words = [w for w in re.findall(r"[a-z]{4,}", cl["title"].lower()) if w not in ("india", "with", "from", "that", "this")]
        if any(w in gt_blob for w in t_words[:5]):
            sc += 10.0

        if sc < min_score:
            continue

        # Multi-website cross-verification (Agent 2)
        cross = agent2_cross_check_topic(cl["title"], niche, limit=4)
        if len(cross) >= 2:
            sc = min(99.0, sc + 6.0)

        urgency = "breaking" if (sc >= 86.0 or niche == "breaking_news") else ("prime" if sc >= 72.0 else "evergreen")
        cl["trend_score"] = round(min(99.0, sc), 1)
        cl["urgency"] = urgency
        cl["verified_facts"] = [f"[{x['source']}] {x['headline']}" for x in cross[:4]] or [cl["title"]]
        # Audience question goldmine: derive crisp viewer curiosity questions from the story + sources
        cl["audience_questions"] = _build_audience_questions(cl["title"], cl["verified_facts"])
        scored.append(cl)

    scored.sort(key=lambda x: x["trend_score"], reverse=True)
    return scored


def _build_audience_questions(title: str, facts: List[str]) -> List[str]:
    """Extract real viewer questions from headline/video discussion angles (zero LLM credits)."""
    qs: List[str] = []
    for txt in [title] + list(facts or []):
        if "?" in txt:
            q_clean = txt.split("?")[0].strip()[-110:] + "?"
            if len(q_clean) >= 14:
                qs.append(q_clean)
    if not qs:
        core = " ".join(title.split()[:9])
        qs.append(f"What actually triggered '{core}' and how does it impact India?")
        qs.append("What are the verified numbers and hidden risks behind this move?")
    return list(dict.fromkeys(qs))[:3]


# =========================================================================
# DEPT 4: MULTI-SOURCE MEDIA HARVESTER (YT CLIPS + 720p SCREENSHOTS + PHOTOS)
# =========================================================================
def _find_matching_youtube_video(query: str) -> Optional[Tuple[str, str]]:
    """Find a top matching YouTube video ID & title for clean fair-use B-roll / screenshot harvesting."""
    q = re.sub(r"[^A-Za-z0-9\s\-]", " ", str(query or "")).strip()
    if len(q) < 4:
        return None
    try:
        hdrs = {**UA, "Accept-Language": "en-IN,en;q=0.9", "Cookie": "CONSENT=YES+cb.20260101-00-p0.en+FX+111"}
        with httpx.Client(timeout=10.0, headers=hdrs, follow_redirects=True) as client:
            r = client.get("https://www.youtube.com/results", params={"search_query": " ".join(q.split()[:6])})
            if r.status_code != 200:
                return None
            m = re.search(r'"videoRenderer":\{"videoId":"([a-zA-Z0-9_-]{11})"', r.text)
            if m:
                return m.group(1), q
    except Exception:
        pass
    return None


def _harvest_youtube_clip_and_screenshots(
    vid_id: str,
    tmp_dir: Path,
    ff: str,
) -> Tuple[Optional[Path], List[Path]]:
    """
    Download a short 10-second middle slice of a YouTube video (yt-dlp),
    cut a clean 4.5s muted fair-use B-roll clip (slightly scaled for framing safety)
    AND extract up to 2 crisp 720p screenshots!
    Falls back cleanly to YouTube HD thumbnail screenshot if yt-dlp is blocked on cloud IP.
    """
    clip_out: Optional[Path] = None
    shots_out: List[Path] = []
    yt_dlp = shutil.which("yt-dlp")

    if yt_dlp and vid_id:
        raw_p = tmp_dir / f"yt_{vid_id}.raw.mp4"
        try:
            dl = subprocess.run(
                [
                    yt_dlp, f"https://www.youtube.com/watch?v={vid_id}",
                    "-f", "bestvideo[height<=720][ext=mp4]/best[height<=720][ext=mp4]/best[height<=720]",
                    "--download-sections", "*15-26",
                    "--force-keyframes-at-cuts",
                    "--ffmpeg-location", str(Path(ff).parent),
                    "--no-playlist", "--no-warnings", "--socket-timeout", "10",
                    "-o", str(raw_p),
                ],
                capture_output=True, text=True, timeout=28,
            )
            actual = raw_p
            if not actual.is_file():
                ms = list(tmp_dir.glob(f"yt_{vid_id}.raw*"))
                if ms:
                    actual = ms[0]
            if dl.returncode == 0 and actual.is_file() and actual.stat().st_size > 40000:
                # 1. Cut clean 4.5s muted fair-use B-roll clip
                c_path = tmp_dir / f"yt_{vid_id}_cut.mp4"
                fr = subprocess.run(
                    [
                        ff, "-y", "-ss", "1.0", "-i", str(actual), "-t", "4.5", "-an", "-r", "30",
                        "-vf", "scale='min(960,iw)':-2,crop=iw*0.94:ih*0.94",
                        "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
                        "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(c_path),
                    ],
                    capture_output=True, text=True, timeout=25,
                )
                if fr.returncode == 0 and c_path.is_file() and c_path.stat().st_size > 35000:
                    clip_out = c_path

                # 2. Extract 2 crisp 720p screenshots at 2.5s and 6.5s
                for idx_s, ts in enumerate(("2.5", "6.5"), 1):
                    s_path = tmp_dir / f"yt_{vid_id}_shot{idx_s}.jpg"
                    subprocess.run(
                        [ff, "-y", "-ss", ts, "-i", str(actual), "-vframes", "1", "-vf", "scale='min(1280,iw)':-2", "-q:v", "2", str(s_path)],
                        capture_output=True, timeout=12,
                    )
                    if s_path.is_file() and s_path.stat().st_size > 12000:
                        shots_out.append(s_path)
        except Exception:
            pass
        finally:
            for p_tmp in tmp_dir.glob(f"yt_{vid_id}.raw*"):
                p_tmp.unlink(missing_ok=True)

    # Always guarantee at least 1 crisp HD YouTube keyframe/thumbnail screenshot if yt-dlp was blocked
    if not shots_out and vid_id:
        from brain.niche_council import _download_valid_photo
        for thumb_u in (
            f"https://i.ytimg.com/vi/{vid_id}/maxresdefault.jpg",
            f"https://i.ytimg.com/vi/{vid_id}/hqdefault.jpg",
        ):
            th_p = tmp_dir / f"yt_{vid_id}_thumb.jpg"
            if _download_valid_photo(thumb_u, th_p):
                shots_out.append(th_p)
                break

    return clip_out, shots_out


def harvest_story_packs_for_niche(niche: str, max_packs: int = 1) -> Dict[str, Any]:
    """
    Run the full 5-Department Hourly Newsroom Pipeline for ONE isolated niche.
    Produces 0..max_packs complete, arranged Story Packs stored in Telegram Vault + _story_packs/{niche}.json.
    """
    from brain.niche_council import (
        _download_valid_photo,
        _find_ffmpeg_bin,
        _harvest_one_mixkit_clip,
        _search_bing_photo_urls,
        load_niche_brain,
        save_niche_brain,
    )
    from brain.story_packs import clean_niche, load_story_packs, make_pack_id, upsert_story_pack
    from brain.telegram_vault import get_vault_channel_id, upload_asset_to_vault

    nk = clean_niche(niche)
    vcid = get_vault_channel_id()
    if not vcid:
        print(f"[Newsroom:{nk}] Telegram Vault Channel not bound -> skipping.")
        return {"niche": nk, "packs_created": 0, "assets_uploaded": 0, "reason": "no_vault"}

    hour_ist = datetime.now(IST).hour
    existing_packs = load_story_packs(nk)
    existing_keys = {_title_key(str(p.get("topic") or "")) for p in existing_packs}

    # Dept 1: 4-Layer Rotating Discovery
    cands: List[Dict[str, Any]] = []
    cands.extend(_discover_from_intel_bridge(nk))
    cands.extend(_discover_rotating_web_news(nk, hour_ist))
    cands.extend(_discover_reddit_early_signals(nk, hour_ist))
    yt_cands, gtrends = _discover_youtube_and_trends(nk)
    cands.extend(yt_cands)

    # Dept 2 & 3: Niche Brain Quality Filter (Quality Over Quota!)
    winners = _score_and_filter_candidates(nk, cands, gtrends, existing_keys, min_score=62.0)
    if not winners:
        print(f"[Newsroom:{nk}] Quality Filter: 0 high-signal fresh stories this hour (zero junk saved).")
        return {"niche": nk, "packs_created": 0, "assets_uploaded": 0, "candidates_scanned": len(cands)}

    ff = _find_ffmpeg_bin()
    brain = load_niche_brain(nk)
    packs_created = 0
    assets_uploaded = 0

    for win in winners[:max_packs]:
        topic = win["title"]
        pack_id = make_pack_id(nk, topic)
        tags = _extract_tags(topic, nk) + [pack_id]
        fact_summary = " | ".join(win["verified_facts"][:2])[:240]

        vault_clips: List[Dict[str, Any]] = []
        vault_screenshots: List[Dict[str, Any]] = []
        vault_photos: List[Dict[str, Any]] = []

        with tempfile.TemporaryDirectory(prefix=f"pack_{nk}_") as tmp_s:
            tmp_dir = Path(tmp_s)

            # 1. Harvest YouTube clean fair-use clip + 720p screenshots!
            yt_id = win["youtube_ids"][0] if win.get("youtube_ids") else ""
            if not yt_id:
                found_yt = _find_matching_youtube_video(topic)
                if found_yt:
                    yt_id = found_yt[0]
            if yt_id:
                yt_clip, yt_shots = _harvest_youtube_clip_and_screenshots(yt_id, tmp_dir, ff)
                if yt_clip and yt_clip.is_file():
                    up_c = upload_asset_to_vault(
                        file_path=yt_clip, niche=nk, media_type="video",
                        topic=f"[{pack_id}] {topic}", tags=tags + ["yt_clip"],
                        source_creator=f"YT:{yt_id}", verified_facts=fact_summary, quality_score=92,
                    )
                    if up_c:
                        vault_clips.append({"file_id": up_c["file_id"], "source": f"YT:{yt_id}", "type": "yt_cut"})
                        assets_uploaded += 1
                for idx_sh, sp_file in enumerate(yt_shots[:2], 1):
                    up_s = upload_asset_to_vault(
                        file_path=sp_file, niche=nk, media_type="photo",
                        topic=f"[{pack_id}] YT Frame #{idx_sh}: {topic}", tags=tags + ["yt_screenshot"],
                        source_creator=f"YT_FRAME:{yt_id}", verified_facts=fact_summary, quality_score=89,
                    )
                    if up_s:
                        vault_screenshots.append({"file_id": up_s["file_id"], "source": f"YT_FRAME:{yt_id}", "type": "screenshot"})
                        assets_uploaded += 1

            # 2. Ensure at least 1 HD moving B-roll clip via Mixkit if YouTube cut was unavailable
            if not vault_clips:
                mk_p = tmp_dir / f"{pack_id}_mixkit.mp4"
                src_mk = _harvest_one_mixkit_clip(nk, topic, mk_p)
                if src_mk and mk_p.is_file():
                    up_m = upload_asset_to_vault(
                        file_path=mk_p, niche=nk, media_type="video",
                        topic=f"[{pack_id}] B-Roll: {topic}", tags=tags + ["broll"],
                        source_creator=src_mk, verified_facts=fact_summary, quality_score=88,
                    )
                    if up_m:
                        vault_clips.append({"file_id": up_m["file_id"], "source": src_mk, "type": "broll"})
                        assets_uploaded += 1

            # 3. Harvest 2 real photos from DISTINCT websites (article images + Bing live images)
            photo_cands: List[Tuple[str, str]] = [(u, "Article") for u in (win.get("image_urls") or [])[:3]]
            photo_cands.extend(_search_bing_photo_urls(topic, limit=5))
            seen_doms: Set[str] = set()
            for idx_p, (pu, _pdesc) in enumerate(photo_cands):
                if len(vault_photos) >= 2:
                    break
                pdom = _domain_of(pu)
                if any(b in pu.lower() for b in BANNED_IMG_DOMAINS) or (pdom and pdom in seen_doms):
                    continue
                p_file = tmp_dir / f"{pack_id}_web_{idx_p}.jpg"
                if _download_valid_photo(pu, p_file):
                    up_p = upload_asset_to_vault(
                        file_path=p_file, niche=nk, media_type="photo",
                        topic=f"[{pack_id}] {topic}", tags=tags + ["web_photo"],
                        source_creator=pdom or "WEB", verified_facts=fact_summary, quality_score=87,
                    )
                    if up_p:
                        seen_doms.add(pdom)
                        vault_photos.append({"file_id": up_p["file_id"], "source": pdom or "WEB", "type": "web_photo"})
                        assets_uploaded += 1

        if not (vault_clips or vault_screenshots or vault_photos):
            continue

        # Dept 5: Save Organized Story Pack + Smart Scheduled Slot!
        pack = upsert_story_pack(
            nk,
            {
                "pack_id": pack_id,
                "niche": nk,
                "topic": topic,
                "urgency": win["urgency"],
                "trend_score": win["trend_score"],
                "discovery_layers": win["layers"],
                "sources": win["sources"][:5],
                "verified_facts": win["verified_facts"],
                "audience_questions": win["audience_questions"],
                "youtube_refs": [f"https://www.youtube.com/watch?v={y}" for y in win.get("youtube_ids") or ([yt_id] if yt_id else [])],
                "tags": tags,
                "vault_clips": vault_clips,
                "vault_screenshots": vault_screenshots,
                "vault_photos": vault_photos,
                "status": "ready",
            },
        )
        packs_created += 1
        print(
            f"[Newsroom-StoryPack:{nk}] READY {pack['pack_id']} (Score={pack['trend_score']}, Urgency={pack['urgency']}) | "
            f"Clips={len(vault_clips)} Shots={len(vault_screenshots)} Photos={len(vault_photos)} | "
            f"Scheduled={pack['scheduled_slot_ist']} | {topic[:58]}"
        )

        # Update niche brain verified facts cache
        brain["cross_checked_facts_cache"] = (brain.get("cross_checked_facts_cache") or [])[-12:] + [f"{topic} ({pack['pack_id']})"]
        brain["vault_harvests_total"] = int(brain.get("vault_harvests_total") or 0) + len(vault_clips) + len(vault_screenshots) + len(vault_photos)

    save_niche_brain(nk, brain)
    return {
        "niche": nk,
        "candidates_scanned": len(cands),
        "qualified": len(winners),
        "packs_created": packs_created,
        "assets_uploaded": assets_uploaded,
    }


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    _load_dotenv()
    ap = argparse.ArgumentParser(description="Shorts Empire V14.0 Autonomous Newsroom & Story-Pack Harvester")
    ap.add_argument("--all", action="store_true", help="Run 4-layer discovery & Story-Pack harvest across ALL 7 niches")
    ap.add_argument("--niche", type=str, default="", help="Run Story-Pack harvest for ONE niche")
    ap.add_argument("--max-packs", type=int, default=1, help="Max Story Packs per niche per hour")
    args = ap.parse_args()

    if args.niche:
        res = harvest_story_packs_for_niche(args.niche, max_packs=args.max_packs)
        print(f"[Newsroom Done] {res}")
    elif args.all:
        tot_p, tot_a = 0, 0
        for nk in ALL_NICHES:
            res = harvest_story_packs_for_niche(nk, max_packs=args.max_packs)
            tot_p += int(res.get("packs_created") or 0)
            tot_a += int(res.get("assets_uploaded") or 0)
        print(f"[Newsroom ALL 7 NICHES] StoryPacksCreated={tot_p} | VaultAssetsUploaded={tot_a}")
    else:
        ap.print_help()


if __name__ == "__main__":
    main()
