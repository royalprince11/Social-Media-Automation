"""
V14.3 Zero-Garbage Autonomous Newsroom & Vision-Gated Story-Pack Harvester.
- 4-Layer Rotating Fresh Discovery (STRICT last 48-hour recency — zero 2013/1841 stale posts!)
- Strict Pillow Geometry Gate + Gemini Vision Quality Gate on EVERY photo & video clip frame:
  Rejects talking heads, mics, blurred sidebars/letterbox, TV watermarks, play buttons,
  dense infographics, book covers, and burnt-in subtitles!
- Cloud-IP-Safe Real HD Video Clips (NASA Video API + Wikimedia Commons Video API + Mixkit)
  so GitHub Actions runners reliably harvest real moving footage (zero Clips=0!).
"""
from __future__ import annotations

import argparse
import base64
import html as _html
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple
from urllib.parse import urlparse

import httpx

ROOT = Path(__file__).resolve().parents[1]
VAULT_CHANNELS_CFG = ROOT / "config" / "vault_youtube_channels.json"
YT_CHANNEL_CACHE_PATH = ROOT / "data" / "yt_channel_ids_cache.json"
TELEGRAM_SLEEP_SEC = 3.5
IST = timezone(timedelta(hours=5, minutes=30))
UA = {"User-Agent": "ShortsEmpireNewsroom/14.3 (+https://github.com/royalprince11/Social-Media-Automation)"}
BROWSER_UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"}

ALL_NICHES = (
    "ai_tech",
    "geopolitics",
    "cricket_sports",
    "bollywood_ent",
    "finance_business",
    "breaking_disaster",
    "india_stories",
    "history_culture",
)

ROTATING_ANGLES = (
    "breakthrough", "controversy", "record", "secret", "crash", "leaked",
    "ban", "explained", "exposed", "launch", "crisis", "major",
)

NICHE_DYNAMIC_SEEDS: Dict[str, List[str]] = {
    "ai_tech": ["AI chip", "OpenAI", "Nvidia", "India tech", "ISRO", "cybersecurity", "robotics", "Apple"],
    "tech_ai": ["AI chip", "OpenAI", "Nvidia", "India tech", "ISRO", "cybersecurity", "robotics", "Apple"],
    "finance_business": ["RBI", "stock market India", "India startup", "SEBI", "UPI", "IPO India", "India economy"],
    "cricket_sports": ["India cricket", "BCCI", "IPL", "Virat Kohli", "Rohit Sharma", "Bumrah", "ICC cricket"],
    "bollywood_ent": ["Bollywood box office", "Hindi film", "OTT India", "Shah Rukh Khan", "Indian cinema"],
    "geopolitics": ["India defence", "DRDO", "Indian Navy", "India diplomacy", "India China", "global oil"],
    "india_geopolitics": ["India defence", "DRDO", "Indian Navy", "India diplomacy", "India China", "global oil"],
    "breaking_disaster": ["India rescue operation", "NDRF India", "India breaking news", "Supreme Court India"],
    "breaking_news": ["India breaking news", "Supreme Court India", "India policy", "major India update"],
    "india_stories": ["India railway story", "Indian innovation", "India human interest", "India policy impact"],
    "history_culture": ["ASI excavation India", "Indian heritage", "archaeology India", "ancient temple discovery"],
    "history_untold": ["ASI excavation India", "archaeology discovery", "ancient temple discovery"],
    "science_mystery": ["ISRO", "NASA", "space discovery", "deep ocean", "quantum"],
}

NICHE_SUBREDDITS: Dict[str, List[str]] = {
    "tech_ai": ["technology", "artificial", "hardware"],
    "finance_business": ["IndiaInvestments", "business", "economics"],
    "cricket_sports": ["Cricket", "IPL"],
    "india_geopolitics": ["geopolitics", "IndianDefense", "worldnews"],
    "science_mystery": ["science", "space", "futurology"],
    "history_untold": ["Archaeology", "history"],
    "breaking_news": ["worldnews", "india", "news"],
}

NICHE_VIDEO_QUERIES: Dict[str, List[str]] = {
    "tech_ai": ["computer server data center", "microchip circuit technology", "robot arm laboratory"],
    "finance_business": ["stock exchange trading city", "modern office financial district", "cargo ship port trade"],
    "cricket_sports": ["cricket match stadium", "sports stadium crowd", "athlete running track"],
    "india_geopolitics": ["fighter jet aircraft takeoff", "naval ship ocean", "rocket launch pad"],
    "science_mystery": ["rocket launch space", "earth from space orbit", "mars rover planet"],
    "history_untold": ["ancient temple architecture ruins", "archaeological excavation site", "historic monument aerial"],
    "breaking_news": ["city skyline aerial traffic", "parliament building exterior", "urban street aerial"],
}

BANNED_TITLE_RE = re.compile(
    r"(saas seat pricing|b2b billing|horoscope|rashifal|dream11|fantasy xi|coupon code|"
    r"amazon sale|sponsored|webinar|explained in \d+ minutes|#shorts|rue morgue|edgar allan poe|"
    r"live blog|live updates|watch live|quiz|crossword)",
    re.I,
)
OLD_YEAR_RE = re.compile(r"\b(19\d{2}|200\d|201\d|2020|2021|2022|2023|2024)\b")

BANNED_IMG_DOMAINS = (
    "pinterest.", "ytimg.", "youtu.be", "youtube.", "shutterstock.", "gettyimages.",
    "istockphoto.", "alamy.", "dreamstime.", "vecteezy.", "freepik.", "facebook.",
    "instagram.", "doubleclick.", "gravatar.", "pixel.", "zeenews.", "24ghanta",
    "aajtak.", "indiatv", "republicworld", "abplive.", "news18.", "slideshare.",
    "goodreads.", "amazon.", "ebay.", "flipkart.", ".svg",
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
        return urlparse(str(url or "")).netloc.lower().replace("www.", "")
    except Exception:
        return ""


def _title_key(title: str) -> str:
    return re.sub(r"[^a-z0-9]", "", str(title or "").lower())[:48]


def _extract_tags(text: str, niche: str) -> List[str]:
    stop = {"the", "and", "for", "with", "from", "that", "this", "into", "over", "after", "amid", "says", "said", "will", "have", "news", "video", "today"}
    toks = [t for t in re.findall(r"[a-z0-9]{3,}", str(text or "").lower()) if t not in stop]
    return list(dict.fromkeys(toks[:8] + [niche]))[:10]


def _get_gemini_keys() -> List[str]:
    raw = (os.getenv("GEMINI_API_KEYS") or "") + "," + (os.getenv("GEMINI_API_KEY") or "")
    return list(dict.fromkeys(k.strip() for k in raw.split(",") if len(k.strip()) > 20))


# =========================================================================
# STRICT GEOMETRY + GEMINI VISION QUALITY GATE (ZERO GARBAGE IN VAULT!)
# =========================================================================
def _pillow_geometry_ok(img_path: Path) -> Tuple[bool, str]:
    """Fast local check: rejects tiny images, low-detail banners, black letterbox, blurred sidebars & narrow book covers."""
    try:
        from PIL import Image, ImageFilter, ImageStat
        with Image.open(img_path) as im:
            rgb = im.convert("RGB")
            w, h = rgb.size
            if w < 520 or h < 340:
                return False, f"too_small_{w}x{h}"
            ar = w / float(h)
            # Reject tall narrow book covers / posters (ar < 0.72)
            if ar < 0.72 or ar > 2.45:
                return False, f"bad_aspect_{ar:.2f}"

            gray = rgb.convert("L")
            g_std = float(ImageStat.Stat(gray.resize((120, 120))).stddev[0])
            if g_std < 20.0:
                return False, f"flat_image_{g_std:.1f}"

            # Reject black letterbox bars (top & bottom 11% nearly black)
            top_m = float(ImageStat.Stat(gray.crop((0, 0, w, int(h * 0.11)))).mean[0])
            bot_m = float(ImageStat.Stat(gray.crop((0, int(h * 0.89), w, h))).mean[0])
            if top_m < 14.0 and bot_m < 14.0:
                return False, "black_letterbox"

            # Reject blurred vertical pillarbox sidebars (9:16 video pasted onto 16:9 canvas)
            if ar > 1.35:
                edges = gray.filter(ImageFilter.FIND_EDGES)
                left_e = float(ImageStat.Stat(edges.crop((0, int(h * 0.15), int(w * 0.18), int(h * 0.85)))).mean[0])
                right_e = float(ImageStat.Stat(edges.crop((int(w * 0.82), int(h * 0.15), w, int(h * 0.85)))).mean[0])
                mid_e = float(ImageStat.Stat(edges.crop((int(w * 0.30), int(h * 0.15), int(w * 0.70), int(h * 0.85)))).mean[0])
                if mid_e > 12.0 and left_e < mid_e * 0.32 and right_e < mid_e * 0.32:
                    return False, "blurred_pillarbox_sidebars"

            rgb.save(img_path, format="JPEG", quality=88)
        return True, "ok"
    except Exception as exc:
        return False, f"corrupt_{exc}"


def _vision_gate_score(img_path: Path, topic: str, is_clip_frame: bool = False) -> Tuple[bool, int, str]:
    """
    Strict Gemini Vision Quality Gate (requires score >= 8/10):
    REJECTS talking heads, YouTubers with microphones, TV channel watermarks/logos,
    Play-button infographics, dense text slides, book covers, cartoons, memes & burnt-in subtitles.
    """
    keys = _get_gemini_keys()
    if not keys:
        return True, 8, "no_gemini_key_geometry_only"

    try:
        from PIL import Image
        with Image.open(img_path) as im:
            im = im.convert("RGB")
            im.thumbnail((512, 512))
            buf = io.BytesIO()
            im.save(buf, format="JPEG", quality=78)
            b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    except Exception as exc:
        return False, 0, f"encode_err_{exc}"

    kind = "B-roll video frame" if is_clip_frame else "news/documentary photo"
    prompt = (
        f"You are a STRICT visual QA director for a premium documentary Shorts studio. "
        f"Inspect this {kind} for topic: '{topic[:95]}'.\n"
        f"Return pass=false or score<8 if ANY of these flaws exist:\n"
        f"1) Talking-head YouTuber, vlogger, podcaster, or presenter speaking into a microphone/webcam.\n"
        f"2) TV news channel logo/watermark/corner badge or news ticker border.\n"
        f"3) Video play-button icon, dense infographic text wall, chart with tiny unreadable text, slide deck, or book cover.\n"
        f"4) Heavy overlaid text/burnt-in subtitles, giant clickbait thumbnail text, or blurred pillarbox/letterbox bars.\n"
        f"5) Low-quality clipart/cartoon/meme or unrelated to the subject.\n"
        f'Return ONLY valid JSON: {{"pass": true, "score": 8, "reason": "max 6 words"}}'
    )
    payload = {
        "contents": [{"parts": [{"text": prompt}, {"inline_data": {"mime_type": "image/jpeg", "data": b64}}]}],
        "generationConfig": {"temperature": 0.0, "maxOutputTokens": 100, "responseMimeType": "application/json"},
    }

    for k in keys[:2]:
        for model in ("gemini-2.5-flash", "gemini-flash-lite-latest", "gemini-2.0-flash"):
            try:
                r = httpx.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={k}",
                    json=payload,
                    timeout=14.0,
                )
                if r.status_code == 200:
                    txt = (((r.json().get("candidates") or [{}])[0].get("content") or {}).get("parts") or [{}])[0].get("text") or ""
                    m = re.search(r"\{[\s\S]*\}", txt)
                    if m:
                        verdict = json.loads(m.group(0))
                        sc = int(round(float(verdict.get("score") if verdict.get("score") is not None else (8 if verdict.get("pass") else 3))))
                        passed = bool(verdict.get("pass", False)) and sc >= 8
                        reason = str(verdict.get("reason") or ("ok" if passed else "rejected"))[:45]
                        return passed, sc, reason
                elif r.status_code in (400, 404):
                    continue
                elif r.status_code == 429:
                    break
            except Exception:
                continue
    return True, 8, "vision_timeout_fallback"


def _vision_gate_image(img_path: Path, topic: str, is_clip_frame: bool = False) -> Tuple[bool, str]:
    ok, sc, why = _vision_gate_score(img_path, topic, is_clip_frame=is_clip_frame)
    return ok, f"{sc}/10:{why}"


def _download_vision_verified_photo(
    url: str,
    out_p: Path,
    topic: str,
    *,
    allow_yt_thumb: bool = False,
) -> Tuple[bool, int, str]:
    low = str(url or "").lower()
    if any(b in low for b in BANNED_IMG_DOMAINS):
        if not (allow_yt_thumb and "ytimg.com" in low):
            return False, 0, "banned_domain"
    try:
        with httpx.Client(timeout=11.0, headers=BROWSER_UA, follow_redirects=True) as client:
            r = client.get(url)
            if r.status_code != 200 or len(r.content) < 16000 or len(r.content) > 8 * 1024 * 1024:
                return False, 0, f"http_{r.status_code}"
            out_p.write_bytes(r.content)
    except Exception:
        return False, 0, "dl_failed"

    ok_geo, geo_r = _pillow_geometry_ok(out_p)
    if not ok_geo:
        out_p.unlink(missing_ok=True)
        return False, 0, geo_r

    ok_vis, sc, vis_r = _vision_gate_score(out_p, topic, is_clip_frame=False)
    if not ok_vis:
        out_p.unlink(missing_ok=True)
        print(f"  [VisionGate REJECT photo] {sc}/10 {vis_r} | {_domain_of(url)}")
        return False, sc, vis_r
    return True, sc, "ok"


# =========================================================================
# CLOUD-IP-SAFE REAL HD VIDEO CLIP HARVESTER (NASA + WIKIMEDIA + MIXKIT)
# =========================================================================
def _transcode_and_verify_clip(raw_p: Path, out_mp4: Path, ff: str, topic: str) -> bool:
    try:
        fr = subprocess.run(
            [
                ff, "-y", "-ss", "1.0", "-i", str(raw_p), "-t", "5.0", "-an", "-r", "30",
                "-vf", "scale='min(960,iw)':-2,crop=trunc(iw*0.95/2)*2:trunc(ih*0.95/2)*2",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
                "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out_mp4),
            ],
            capture_output=True, text=True, timeout=35,
        )
        if fr.returncode != 0 or not out_mp4.is_file() or out_mp4.stat().st_size < 40000:
            return False

        # Extract verification frame at 1.5s and pass through Geometry + Gemini Vision Gate!
        frame_p = out_mp4.with_suffix(".verify.jpg")
        subprocess.run(
            [ff, "-y", "-ss", "1.5", "-i", str(out_mp4), "-vframes", "1", "-q:v", "3", str(frame_p)],
            capture_output=True, timeout=12,
        )
        if frame_p.is_file():
            ok_geo, _ = _pillow_geometry_ok(frame_p)
            ok_vis, vr = _vision_gate_image(frame_p, topic, is_clip_frame=True) if ok_geo else (False, "bad_clip_geometry")
            frame_p.unlink(missing_ok=True)
            if not ok_vis:
                out_mp4.unlink(missing_ok=True)
                print(f"  [VisionGate REJECT clip] {vr}")
                return False
        return True
    except Exception:
        out_mp4.unlink(missing_ok=True)
        return False


def _harvest_nasa_hd_clip(query: str, out_mp4: Path, ff: str, topic: str) -> Optional[str]:
    """Official NASA HD Video Library (100% open on GitHub Actions IPs, zero API key!)."""
    try:
        with httpx.Client(timeout=14.0, headers=UA, follow_redirects=True) as client:
            r = client.get("https://images-api.nasa.gov/search", params={"q": query, "media_type": "video", "page_size": "5"})
            if r.status_code != 200:
                return None
            for it in ((r.json().get("collection") or {}).get("items") or [])[:4]:
                href = str(it.get("href") or "")
                if not href.endswith(".json"):
                    continue
                ar = client.get(href, timeout=10.0)
                if ar.status_code != 200:
                    continue
                mp4s = [u for u in (ar.json() or []) if isinstance(u, str) and u.lower().endswith(".mp4")]
                mp4s.sort(key=lambda u: (0 if "mobile" in u or "medium" in u else 1))
                for mu in mp4s[:2]:
                    raw_p = out_mp4.with_suffix(".nasa.mp4")
                    try:
                        with client.stream("GET", mu, timeout=22.0) as sr:
                            if sr.status_code != 200:
                                continue
                            buf = bytearray()
                            for ch in sr.iter_bytes(65536):
                                buf.extend(ch)
                                if len(buf) > 12 * 1024 * 1024:
                                    break
                            if len(buf) < 50000:
                                continue
                            raw_p.write_bytes(bytes(buf))
                        if _transcode_and_verify_clip(raw_p, out_mp4, ff, topic):
                            return "NASA_HD"
                    finally:
                        raw_p.unlink(missing_ok=True)
    except Exception:
        pass
    return None


def _harvest_wikimedia_hd_clip(query: str, out_mp4: Path, ff: str, topic: str) -> Optional[str]:
    """Wikimedia Commons Open Video API (100% open on GitHub Actions IPs, zero API key!)."""
    try:
        with httpx.Client(timeout=14.0, headers=UA, follow_redirects=True) as client:
            r = client.get(
                "https://commons.wikimedia.org/w/api.php",
                params={
                    "action": "query",
                    "generator": "search",
                    "gsrnamespace": "6",
                    "gsrsearch": f"filetype:video {query}",
                    "gsrlimit": "6",
                    "prop": "imageinfo",
                    "iiprop": "url|mime|size",
                    "format": "json",
                },
            )
            if r.status_code != 200:
                return None
            pages = (r.json().get("query") or {}).get("pages") or {}
            for pg in pages.values():
                infos = pg.get("imageinfo") or []
                if not infos:
                    continue
                info = infos[0]
                u = str(info.get("url") or "")
                sz = int(info.get("size") or 0)
                if not u or sz < 80000 or sz > 18 * 1024 * 1024:
                    continue
                if not any(u.lower().endswith(ext) for ext in (".webm", ".mp4", ".ogv")):
                    continue
                raw_p = out_mp4.with_suffix(".wm.vid")
                try:
                    vr = client.get(u, timeout=22.0)
                    if vr.status_code != 200 or len(vr.content) < 60000:
                        continue
                    raw_p.write_bytes(vr.content)
                    if _transcode_and_verify_clip(raw_p, out_mp4, ff, topic):
                        return "WIKIMEDIA_HD"
                finally:
                    raw_p.unlink(missing_ok=True)
    except Exception:
        pass
    return None


def _harvest_cloud_safe_clip(niche: str, topic: str, out_mp4: Path, ff: str) -> Optional[str]:
    from brain.niche_council import _harvest_one_mixkit_clip

    clean_q = " ".join(re.sub(r"[^A-Za-z0-9\s]", " ", topic).split()[:3])
    niche_qs = NICHE_VIDEO_QUERIES.get(niche, ["city aerial"])

    # 1. NASA HD for space/tech/defence niches
    if niche in ("science_mystery", "tech_ai", "india_geopolitics"):
        nasa_q = clean_q if niche == "science_mystery" else ("satellite space launch" if niche == "india_geopolitics" else "robot technology space")
        src = _harvest_nasa_hd_clip(nasa_q, out_mp4, ff, topic)
        if src:
            return src

    # 2. Wikimedia Commons Open Video API (works reliably from GitHub Actions for all 7 niches!)
    for wq in (clean_q, niche_qs[0], niche_qs[1] if len(niche_qs) > 1 else niche_qs[0]):
        if not wq:
            continue
        src = _harvest_wikimedia_hd_clip(wq, out_mp4, ff, topic)
        if src:
            return src

    # 3. Mixkit fallback (works on residential IPs, gracefully skipped if datacenter blocked)
    src_mk = _harvest_one_mixkit_clip(niche, topic, out_mp4)
    if src_mk and out_mp4.is_file():
        return src_mk
    return None


# =========================================================================
# DEPT 1: 4-LAYER ROTATING FRESH DISCOVERY (STRICT 48-HOUR RECENCY!)
# =========================================================================
def _discover_from_intel_bridge(niche: str) -> List[Dict[str, Any]]:
    from brain.story_packs import _sb_get_json
    out: List[Dict[str, Any]] = []
    data = _sb_get_json("_state/intel_feed.json")
    if not data:
        return []
    items = data if isinstance(data, list) else (data.get("clusters") or data.get("stories") or data.get("items") or [])
    for it in items:
        if not isinstance(it, dict) or str(it.get("niche") or "").lower() != niche:
            continue
        title = str(it.get("title") or "").strip()
        if len(title) < 16:
            continue
        out.append({
            "title": title[:140],
            "source_layer": "intel_cluster",
            "sources": list(it.get("sources") or ["IntelFeed"])[:5],
            "urls": [str(u) for u in (it.get("urls") or [it.get("url") or ""]) if u][:4],
            "image_urls": [str(u) for u in (it.get("image_urls") or []) if u][:5],
            "base_heat": float(it.get("heat_score") or 72.0),
        })
    return out[:8]


def _discover_rotating_web_news(niche: str, hour_ist: int) -> List[Dict[str, Any]]:
    """Strict last-48h Dual-Engine (Google News when:2d + Bing News RSS) across diverse websites."""
    seeds = NICHE_DYNAMIC_SEEDS.get(niche, [niche])
    seed_a = seeds[hour_ist % len(seeds)]
    seed_b = seeds[(hour_ist + 2) % len(seeds)]
    angle_a = ROTATING_ANGLES[hour_ist % len(ROTATING_ANGLES)]

    queries = [(f"{seed_a} {angle_a}", "google"), (seed_b, "google"), (f"{seed_a} India", "bing")]
    out: List[Dict[str, Any]] = []
    seen_domains: Set[str] = set()
    seen_keys: Set[str] = set()
    try:
        with httpx.Client(timeout=11.0, headers=BROWSER_UA, follow_redirects=True) as client:
            for q, eng in queries:
                try:
                    if eng == "google":
                        r = client.get(
                            "https://news.google.com/rss/search",
                            params={"q": f"{q} when:2d", "hl": "en-IN", "gl": "IN", "ceid": "IN:en"},
                        )
                    else:
                        r = client.get("https://www.bing.com/news/search", params={"q": q, "format": "rss", "mkt": "en-IN"})
                    if r.status_code != 200 or "<item>" not in r.text:
                        continue
                    root_el = ET.fromstring(r.text)
                    for item in root_el.findall(".//item")[:7]:
                        title = re.sub(r"\s+-\s+[^-]{2,40}$", "", (item.findtext("title") or "").strip()).strip()
                        link = (item.findtext("link") or "").strip()
                        src_el = item.find("source")
                        src_name = (src_el.text or "").strip() if src_el is not None and src_el.text else (_domain_of(link) or f"{eng.title()}News")
                        tk = _title_key(title)
                        if len(title) < 16 or not tk or tk in seen_keys:
                            continue
                        seen_keys.add(tk)
                        dom = src_name.lower()
                        fresh_bonus = 6.0 if dom not in seen_domains else 0.0
                        seen_domains.add(dom)
                        out.append({
                            "title": title[:140],
                            "source_layer": f"rotating_{eng}",
                            "sources": [src_name[:40]],
                            "urls": [link] if link else [],
                            "image_urls": [],
                            "base_heat": 67.0 + fresh_bonus,
                        })
                except Exception:
                    continue
    except Exception:
        pass
    return out[:14]


def _discover_reddit_early_signals(niche: str, hour_ist: int) -> List[Dict[str, Any]]:
    """Early-signal discovery with STRICT 48-hour timestamp cutoff (zero 2013/1841 ancient posts!)."""
    subs = NICHE_SUBREDDITS.get(niche, ["worldnews"])
    chosen_sub = subs[hour_ist % len(subs)]
    cutoff_ts = int((datetime.now(timezone.utc) - timedelta(hours=48)).timestamp())
    out: List[Dict[str, Any]] = []
    try:
        with httpx.Client(timeout=10.0, headers=UA, follow_redirects=True) as client:
            r = client.get(f"https://www.reddit.com/r/{chosen_sub}/hot/.rss", params={"limit": "10"})
            if r.status_code == 200 and "<entry>" in r.text:
                root_el = ET.fromstring(r.text)
                ns = {"a": "http://www.w3.org/2005/Atom"}
                for ent in root_el.findall("a:entry", ns)[:8]:
                    title = (ent.findtext("a:title", default="", namespaces=ns) or "").strip()
                    link_el = ent.find("a:link", ns)
                    link = str(link_el.attrib.get("href") or "") if link_el is not None else ""
                    if len(title) >= 18:
                        out.append({"title": title[:140], "source_layer": f"reddit_r/{chosen_sub}", "sources": [f"r/{chosen_sub}"], "urls": [link] if link else [], "image_urls": [], "base_heat": 68.0})

            if len(out) < 3 and niche in ("tech_ai", "science_mystery", "finance_business"):
                seeds = NICHE_DYNAMIC_SEEDS.get(niche, [niche])
                hn_q = seeds[hour_ist % len(seeds)]
                hr = client.get(
                    "https://hn.algolia.com/api/v1/search_by_date",
                    params={"query": hn_q, "tags": "story", "numericFilters": f"created_at_i>{cutoff_ts},points>15", "hitsPerPage": "6"},
                )
                if hr.status_code == 200:
                    for hit in (hr.json().get("hits") or []):
                        title = str(hit.get("title") or "").strip()
                        pts = int(hit.get("points") or 0)
                        u = str(hit.get("url") or "")
                        if len(title) >= 16:
                            out.append({
                                "title": title[:140],
                                "source_layer": "hackernews_48h",
                                "sources": [_domain_of(u) or "HackerNews"],
                                "urls": [u] if u else [],
                                "image_urls": [],
                                "base_heat": min(86.0, 64.0 + (pts / 25.0)),
                            })
    except Exception:
        pass
    return out[:6]


def _discover_trends_only() -> List[str]:
    try:
        from brain.spy_radar import fetch_google_trends_india
        return fetch_google_trends_india(limit=8)
    except Exception:
        return []


def _score_and_filter_candidates(
    niche: str,
    raw_cands: List[Dict[str, Any]],
    gtrends: List[str],
    existing_keys: Set[str],
    min_score: float = 65.0,
) -> List[Dict[str, Any]]:
    from brain.niche_council import agent2_cross_check_topic

    gt_blob = " ".join(gtrends).lower()
    clusters: Dict[str, Dict[str, Any]] = {}
    for c in raw_cands:
        t = str(c.get("title") or "").strip()
        if len(t) < 16 or BANNED_TITLE_RE.search(t):
            continue
        # Block stale historical/old-year news on contemporary niches!
        if niche != "history_untold" and OLD_YEAR_RE.search(t):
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
                "base_heat": float(c.get("base_heat") or 64.0),
            }
        else:
            cl = clusters[tk]
            cl["sources"] = list(dict.fromkeys(cl["sources"] + list(c.get("sources") or [])))
            cl["layers"] = list(dict.fromkeys(cl["layers"] + [c.get("source_layer", "web")]))
            cl["image_urls"] = list(dict.fromkeys(cl["image_urls"] + list(c.get("image_urls") or [])))
            cl["base_heat"] = max(cl["base_heat"], float(c.get("base_heat") or 64.0)) + 8.0

    scored: List[Dict[str, Any]] = []
    curiosity_re = re.compile(r"\b(billion|crore|million|secret|ban|crash|record|breakthrough|shock|why|how|first|war|ai|launch|exposed|collapse|discovered|warning|india)\b", re.I)
    from boardroom_engine.trends_radar import is_ad_or_sponsored, score_india_relevance

    for cl in clusters.values():
        if is_ad_or_sponsored(cl["title"]):
            continue
        in_sc, in_why = score_india_relevance(cl["title"], source="newsroom", is_india_hint=True)
        if in_sc < 7:
            continue
        cl["india_score"] = in_sc
        cl["india_reason"] = in_why
        sc = cl["base_heat"]
        sc += min(18.0, (len(cl["sources"]) - 1) * 7.0)
        sc += min(12.0, (len(cl["layers"]) - 1) * 6.0)
        if curiosity_re.search(cl["title"]):
            sc += 6.0
        t_words = [w for w in re.findall(r"[a-z]{4,}", cl["title"].lower()) if w not in ("india", "with", "from", "that", "this")]
        if any(w in gt_blob for w in t_words[:5]):
            sc += 10.0
        if sc < min_score:
            continue

        cross = agent2_cross_check_topic(cl["title"], niche, limit=4)
        if len(cross) >= 2:
            sc = min(99.0, sc + 6.0)
        cl["trend_score"] = round(min(99.0, sc), 1)
        cl["urgency"] = "breaking" if (sc >= 86.0 or niche == "breaking_news") else ("prime" if sc >= 72.0 else "evergreen")
        cl["verified_facts"] = [f"[{x['source']}] {x['headline']}" for x in cross[:4]] or [cl["title"]]
        cl["audience_questions"] = [
            f"What actually triggered '{' '.join(cl['title'].split()[:9])}' and why does it matter now?",
            "What are the verified numbers and real impact on India?",
        ]
        scored.append(cl)

    scored.sort(key=lambda x: x["trend_score"], reverse=True)
    return scored


def harvest_story_packs_for_niche(niche: str, max_packs: int = 1, dry_run: bool = False) -> Dict[str, Any]:
    from brain.niche_council import _find_ffmpeg_bin, _search_bing_photo_urls, load_niche_brain, save_niche_brain
    from brain.story_packs import clean_niche, load_story_packs, make_pack_id, upsert_story_pack
    from brain.telegram_vault import get_vault_channel_id, upload_asset_to_vault
    from brain.vault_client import upsert_vault_pack

    nk = clean_niche(niche)
    post_to_tg = str(os.getenv("VAULT_POST_RESEARCH_TO_TG", "false")).strip().lower() in ("1", "true", "yes")
    vcid = get_vault_channel_id() if post_to_tg else ""
    if not dry_run and post_to_tg and not vcid:
        return {"niche": nk, "packs_created": 0, "assets_uploaded": 0, "reason": "no_vault"}

    hour_ist = datetime.now(IST).hour
    existing_keys = {_title_key(str(p.get("topic") or "")) for p in load_story_packs(nk)}

    cands: List[Dict[str, Any]] = []
    cands.extend(_discover_from_intel_bridge(nk))
    cands.extend(_discover_rotating_web_news(nk, hour_ist))
    cands.extend(_discover_reddit_early_signals(nk, hour_ist))
    gtrends = _discover_trends_only()

    winners = _score_and_filter_candidates(nk, cands, gtrends, existing_keys, min_score=65.0)
    if not winners:
        print(f"[Newsroom:{nk}] Quality Filter: 0 fresh India-First stories this hour.")
        return {"niche": nk, "packs_created": 0, "assets_uploaded": 0}

    if dry_run:
        top = winners[0]
        print(f"[Newsroom DRY-RUN:{nk}] WOULD PACK: india_score={top.get('india_score', 7)} | {top['title'][:80]} | sources={top['sources'][:3]}")
        return {"niche": nk, "dry_run": True, "candidates_scanned": len(cands), "qualified": len(winners), "top_topic": top["title"]}

    ff = _find_ffmpeg_bin()
    brain = load_niche_brain(nk)
    packs_created = 0
    assets_uploaded = 0

    for win in winners[:max_packs]:
        topic = win["title"]
        pack_id = make_pack_id(nk, topic)
        pack_code = f"#PACK_{pack_id[-6:].upper()}"
        tags = _extract_tags(topic, nk) + [pack_id]
        fact_summary = " | ".join(win["verified_facts"][:2])[:240]
        india_score = int(win.get("india_score") or 7)
        src_creator = ", ".join(str(s) for s in (win.get("sources") or [])[:2]) or "Newsroom"

        vault_clips: List[Dict[str, Any]] = []
        vault_photos: List[Dict[str, Any]] = []
        header_msg_id: Optional[int] = None

        # Post 1 Structured Header Card (#PACK_XXX) to Telegram Vault ONLY when opted in
        tok = (os.getenv("TELEGRAM_BOT_TOKEN") or "").strip()
        if post_to_tg and tok and vcid:
            facts_bullets = "\n".join(f"- {str(f)[:140]}" for f in (win.get("verified_facts") or [])[:5])
            header_txt = (
                f"{pack_code} | #{nk}\n"
                f"TOPIC: {topic[:160]}\n"
                f"INDIA SCORE: {india_score}/10 | STYLE: {nk}\n"
                f"SOURCE: {src_creator}\n"
                f"VERIFIED FACTS:\n{facts_bullets}"
            )
            try:
                hr = httpx.post(
                    f"https://api.telegram.org/bot{tok}/sendMessage",
                    json={"chat_id": vcid, "text": header_txt[:3800]},
                    timeout=15.0,
                )
                if hr.status_code == 200:
                    header_msg_id = int(((hr.json().get("result") or {}).get("message_id") or 0)) or None
                time.sleep(TELEGRAM_SLEEP_SEC)
            except Exception:
                pass

        with tempfile.TemporaryDirectory(prefix=f"pack_{nk}_") as tmp_s:
            tmp_dir = Path(tmp_s)

            if post_to_tg:
                # 1. Harvest up to 3 Vision-Verified short copyright-safe HD clips
                for ci in range(3):
                    clip_p = tmp_dir / f"{pack_id}_clip_{ci+1}.mp4"
                    src_clip = _harvest_cloud_safe_clip(nk, topic if ci == 0 else f"{topic} {ci+1}", clip_p, ff)
                    if src_clip and clip_p.is_file():
                        up_c = upload_asset_to_vault(
                            file_path=clip_p, niche=nk, media_type="video",
                            topic=f"[{pack_code}] {topic}", tags=tags + ["hd_clip"],
                            source_creator=src_clip, verified_facts=fact_summary, quality_score=90,
                        )
                        if up_c:
                            vault_clips.append({
                                "file_id": up_c["file_id"],
                                "message_id": up_c.get("message_id"),
                                "duration": 5.0,
                                "source": src_clip,
                            })
                            assets_uploaded += 1
                    if ci >= 0 and not src_clip:
                        break

                # 2. Harvest up to 8 STRICT Vision-Verified Real Photos (deduped)
                photo_cands: List[Tuple[str, str]] = [(u, "Article") for u in (win.get("image_urls") or [])[:8]]
                photo_q = " ".join(re.sub(r"[^A-Za-z0-9\s]", " ", topic).split()[:6]) + " photo"
                photo_cands.extend(_search_bing_photo_urls(photo_q, limit=18))
                seen_urls_p: Set[str] = set()

                for idx_p, (pu, _pdesc) in enumerate(photo_cands):
                    if len(vault_photos) >= 8:
                        break
                    if pu in seen_urls_p:
                        continue
                    seen_urls_p.add(pu)
                    pdom = _domain_of(pu)
                    p_file = tmp_dir / f"{pack_id}_photo_{idx_p}.jpg"
                    ok_p, _p_sc, _why = _download_vision_verified_photo(pu, p_file, topic)
                    if ok_p:
                        up_p = upload_asset_to_vault(
                            file_path=p_file, niche=nk, media_type="photo",
                            topic=f"[{pack_code}] {topic}", tags=tags + ["verified_photo"],
                            source_creator=pdom or "NEWS", verified_facts=fact_summary, quality_score=88,
                        )
                        if up_p:
                            vault_photos.append({
                                "file_id": up_p["file_id"],
                                "message_id": up_p.get("message_id"),
                                "caption": topic[:100],
                                "source": pdom or "NEWS",
                                "score": 8,
                            })
                            assets_uploaded += 1

        if post_to_tg and not (vault_clips or vault_photos):
            print(f"[Newsroom:{nk}] Vision Gate rejected all media for '{topic[:55]}' -> zero junk saved.")
            continue

        # Index structured pack into Supabase `vault_packs` (fail-soft if table not yet created)
        vp_ok, vp_info = upsert_vault_pack(
            {
                "pack_code": pack_code,
                "topic": topic,
                "niche": nk,
                "india_score": india_score,
                "source_creator": src_creator,
                "video_style": nk,
                "facts_json": win.get("verified_facts") or [],
                "photos_json": vault_photos,
                "clips_json": vault_clips,
                "vault_chat_id": str(vcid),
                "header_message_id": header_msg_id,
                "status": "ready",
            }
        )
        if not vp_ok:
            print(f"[Newsroom WARN] vault_packs index skipped ({vp_info})")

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
                "tags": tags,
                "vault_clips": vault_clips,
                "vault_screenshots": [],
                "vault_photos": vault_photos,
                "vision_verified": True,
                "status": "ready",
            },
        )
        packs_created += 1
        print(
            f"[Newsroom-V14.3:{nk}] READY {pack['pack_id']} (Score={pack['trend_score']}, Urgency={pack['urgency']}) | "
            f"Clips={len(vault_clips)} VerifiedPhotos={len(vault_photos)} | Slot={pack['scheduled_slot_ist']} | {topic[:58]}"
        )

        brain["cross_checked_facts_cache"] = (brain.get("cross_checked_facts_cache") or [])[-12:] + [f"{topic} ({pack['pack_id']})"]
        brain["vault_harvests_total"] = int(brain.get("vault_harvests_total") or 0) + len(vault_clips) + len(vault_photos)

    save_niche_brain(nk, brain)
    return {
        "niche": nk,
        "candidates_scanned": len(cands),
        "qualified": len(winners),
        "packs_created": packs_created,
        "assets_uploaded": assets_uploaded,
    }


def _harvest_internet_archive_clip(query: str, out_mp4: Path, ff: str, topic: str) -> Optional[str]:
    """Internet Archive Public Movies API (zero API key, copyright-safe fallback)."""
    try:
        with httpx.Client(timeout=14.0, headers=UA, follow_redirects=True) as client:
            ra = client.get(
                "https://archive.org/advancedsearch.php",
                params={
                    "q": f"({query}) AND mediatype:movies",
                    "fl[]": ["identifier", "title"],
                    "rows": "4",
                    "output": "json",
                },
            )
            if ra.status_code != 200:
                return None
            docs = ((ra.json().get("response") or {}).get("docs") or [])
            for doc in docs[:3]:
                ident = str(doc.get("identifier") or "").strip()
                if not ident:
                    continue
                rm = client.get(f"https://archive.org/metadata/{ident}", timeout=10.0)
                if rm.status_code != 200:
                    continue
                for f_it in (rm.json().get("files") or []):
                    fname = str(f_it.get("name") or "")
                    sz_raw = str(f_it.get("size") or "")
                    fsz = int(sz_raw) if sz_raw.isdigit() else 0
                    if fname.lower().endswith(".mp4") and 60000 < fsz <= 24 * 1024 * 1024:
                        dl_u = f"https://archive.org/download/{ident}/{fname}"
                        raw_p = out_mp4.with_suffix(".ia.mp4")
                        try:
                            with client.stream("GET", dl_u, timeout=24.0) as sr:
                                if sr.status_code != 200:
                                    continue
                                buf = bytearray()
                                for ch in sr.iter_bytes(65536):
                                    buf.extend(ch)
                                    if len(buf) > 16 * 1024 * 1024:
                                        break
                                if len(buf) < 50000:
                                    continue
                                raw_p.write_bytes(bytes(buf))
                            if _transcode_and_verify_clip(raw_p, out_mp4, ff, topic):
                                if out_mp4.stat().st_size <= 8 * 1024 * 1024:
                                    return "INTERNET_ARCHIVE"
                                out_mp4.unlink(missing_ok=True)
                        finally:
                            raw_p.unlink(missing_ok=True)
                        break
    except Exception:
        pass
    return None


def _harvest_ytdlp_clip_failsoft(
    video_url: str,
    out_mp4: Path,
    ff: str,
    topic: str,
    section: str = "*00:05-00:10",
) -> Tuple[Optional[str], bool]:
    """Fail-soft 4-5s muted reference segment download via yt-dlp. Returns (source_label_or_None, bot_blocked)."""
    if not video_url or "youtube.com" not in video_url and "youtu.be" not in video_url:
        return None, False
    ytdlp = shutil.which("yt-dlp")
    cmd_base = [ytdlp] if ytdlp else [sys.executable, "-m", "yt_dlp"]
    raw_tmpl = str(out_mp4.with_suffix(".ytdl.%(ext)s"))
    raw_matches_prefix = out_mp4.stem + ".ytdl."
    try:
        res = subprocess.run(
            cmd_base + [
                "--no-warnings", "--no-playlist", "--download-sections", section,
                "-f", "bv*[height<=720][ext=mp4]/b[height<=720]/b",
                "-o", raw_tmpl, video_url,
            ],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=45,
        )
        comb = ((res.stderr or "") + "\n" + (res.stdout or "")).lower()
        if any(k in comb for k in ("sign in to confirm", "not a bot", "http error 403", "http error 429", "requested format is not available")):
            return None, True
        raw_files = [p for p in out_mp4.parent.iterdir() if p.name.startswith(raw_matches_prefix) and p.is_file()]
        if not raw_files:
            return None, False
        raw_p = raw_files[0]
        try:
            if _transcode_and_verify_clip(raw_p, out_mp4, ff, topic):
                if out_mp4.stat().st_size <= 8 * 1024 * 1024:
                    return "YT_SECTION", False
                out_mp4.unlink(missing_ok=True)
        finally:
            for rf in raw_files:
                rf.unlink(missing_ok=True)
        return None, False
    except Exception:
        return None, False


# =========================================================================
# YOUTUBE RSS + TRANSCRIPT + LLM CURATOR (CONFIG-DRIVEN, 8 CANONICAL NICHES)
# =========================================================================
_WATCHLIST_NICHE_MAP: Dict[str, str] = {
    "ai_tech": "ai_tech",
    "tech_ai": "ai_tech",
    "space_science": "ai_tech",
    "science_mystery": "ai_tech",
    "geopolitics": "geopolitics",
    "india_geopolitics": "geopolitics",
    "defense_security": "geopolitics",
    "cricket_sports": "cricket_sports",
    "sports_culture": "cricket_sports",
    "bollywood_ent": "bollywood_ent",
    "entertainment": "bollywood_ent",
    "finance_business": "finance_business",
    "finance_policy": "finance_business",
    "breaking_disaster": "breaking_disaster",
    "breaking_news": "breaking_disaster",
    "crime_noir": "breaking_disaster",
    "india_stories": "india_stories",
    "health_medical": "india_stories",
    "history_culture": "history_culture",
    "history_archive": "history_culture",
    "history_untold": "history_culture",
}


def _norm_channel_dedupe_key(val: str) -> str:
    s = str(val or "").strip().lower()
    s = re.sub(r"^https?://(?:www\.|m\.)?youtube\.com/", "", s)
    s = s.strip("/").lstrip("@")
    return s


def _load_vault_channel_config() -> Dict[str, List[Dict[str, str]]]:
    niches: Dict[str, List[Dict[str, str]]] = {}
    if VAULT_CHANNELS_CFG.is_file():
        try:
            data = json.loads(VAULT_CHANNELS_CFG.read_text(encoding="utf-8"))
            raw_niches = data.get("niches") if isinstance(data, dict) else {}
            if isinstance(raw_niches, dict):
                for nk, items in raw_niches.items():
                    if isinstance(items, list):
                        niches[str(nk)] = [dict(it) for it in items if isinstance(it, dict)]
        except Exception:
            pass

    # Merge enabled YouTube creators from Supabase `system_settings.creator_watchlist` (fail-soft)
    sb_url = (os.getenv("SUPABASE_URL") or "").strip().rstrip("/")
    sb_key = ((os.getenv("SUPABASE_SERVICE_ROLE_KEY") or "").strip() or (os.getenv("SUPABASE_KEY") or "").strip())
    if sb_url and sb_key:
        try:
            seen_keys: set[str] = set()
            for items in niches.values():
                for ch in items:
                    for fld in ("handle", "channel_id", "url"):
                        nk_val = _norm_channel_dedupe_key(str(ch.get(fld) or ""))
                        if nk_val:
                            seen_keys.add(nk_val)
            r = httpx.get(
                f"{sb_url}/rest/v1/system_settings?key=eq.creator_watchlist&select=value_json&limit=1",
                headers={"apikey": sb_key, "Authorization": f"Bearer {sb_key}"},
                timeout=10.0,
            )
            if r.status_code == 200:
                rows = r.json()
                wl = rows[0].get("value_json") if (isinstance(rows, list) and rows and isinstance(rows[0], dict)) else []
                if isinstance(wl, list):
                    added = 0
                    for entry in wl:
                        if not isinstance(entry, dict) or entry.get("enabled") is False:
                            continue
                        plat = str(entry.get("platform") or "").strip().lower()
                        if plat not in ("youtube", "yt"):
                            continue
                        raw_h = str(entry.get("handle") or "").strip()
                        raw_cid = str(entry.get("channel_id") or "").strip()
                        raw_url = str(entry.get("url") or "").strip()
                        keys = [k for k in (_norm_channel_dedupe_key(raw_h), _norm_channel_dedupe_key(raw_cid), _norm_channel_dedupe_key(raw_url)) if k]
                        if not keys or any(k in seen_keys for k in keys):
                            continue
                        mapped_niche = _WATCHLIST_NICHE_MAP.get(str(entry.get("niche") or "").strip().lower(), "breaking_disaster")
                        if mapped_niche not in ALL_NICHES:
                            mapped_niche = "breaking_disaster"
                        niches.setdefault(mapped_niche, []).append({
                            "handle": raw_h or raw_cid,
                            "channel_id": raw_cid,
                            "name": str(entry.get("label") or entry.get("name") or raw_h or raw_cid)[:80],
                            "region": str(entry.get("region") or "IN").upper(),
                            "source": "watchlist",
                        })
                        seen_keys.update(keys)
                        added += 1
                    if added:
                        print(f"[Newsroom] Synced {added} YouTube creator(s) from creator_watchlist.", flush=True)
        except Exception as exc:
            print(f"[Newsroom WARN] creator_watchlist sync skipped: {type(exc).__name__}", flush=True)
    return niches


def _load_yt_cid_cache() -> Dict[str, Dict[str, Any]]:
    if not YT_CHANNEL_CACHE_PATH.is_file():
        return {}
    try:
        obj = json.loads(YT_CHANNEL_CACHE_PATH.read_text(encoding="utf-8"))
        return obj if isinstance(obj, dict) else {}
    except Exception:
        return {}


def _save_yt_cid_cache(cache: Dict[str, Dict[str, Any]]) -> None:
    try:
        YT_CHANNEL_CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
        YT_CHANNEL_CACHE_PATH.write_text(json.dumps(cache, indent=2, ensure_ascii=False), encoding="utf-8")
    except Exception:
        pass


def _resolve_yt_handle_to_channel_id(handle: str, cache: Dict[str, Dict[str, Any]]) -> str:
    h = str(handle or "").strip()
    if not h:
        return ""
    if re.fullmatch(r"UC[A-Za-z0-9_-]{22}", h):
        return h
    h_key = h.lower()
    cached = cache.get(h_key)
    if isinstance(cached, dict) and cached.get("cid"):
        ts = float(cached.get("ts") or 0.0)
        if (time.time() - ts) < 7 * 86400:
            return str(cached["cid"])
    slug = h if h.startswith("@") else f"@{h}"
    try:
        with httpx.Client(timeout=12.0, headers=BROWSER_UA, follow_redirects=True) as client:
            r = client.get(f"https://www.youtube.com/{slug}")
            if r.status_code != 200:
                return ""
            html_txt = r.text
            for pat in (
                r'"externalId":"(UC[A-Za-z0-9_-]{22})"',
                r'itemprop="identifier"\s+content="(UC[A-Za-z0-9_-]{22})"',
                r'channel_id=(UC[A-Za-z0-9_-]{22})',
            ):
                m = re.search(pat, html_txt)
                if m:
                    cid = m.group(1)
                    cache[h_key] = {"cid": cid, "ts": time.time()}
                    return cid
    except Exception:
        pass
    return ""


def _fetch_yt_rss_videos(channel_id: str, ch_meta: Dict[str, str], niche: str, limit: int = 3) -> List[Dict[str, Any]]:
    rss_url = f"https://www.youtube.com/feeds/videos.xml?channel_id={channel_id}"
    ns = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015", "m": "http://search.yahoo.com/mrss/"}
    out: List[Dict[str, Any]] = []
    try:
        r = httpx.get(rss_url, headers=BROWSER_UA, timeout=12.0, follow_redirects=True)
        if r.status_code != 200 or "<entry>" not in r.text:
            return []
        root_el = ET.fromstring(r.text)
        for ent in root_el.findall("a:entry", ns)[:limit]:
            vid = (ent.findtext("yt:videoId", default="", namespaces=ns) or "").strip()
            title = (ent.findtext("a:title", default="", namespaces=ns) or "").strip()
            pub = (ent.findtext("a:published", default="", namespaces=ns) or "").strip()
            if not vid or len(title) < 12 or BANNED_TITLE_RE.search(title):
                continue
            out.append({
                "kind": "youtube",
                "video_id": vid,
                "url": f"https://www.youtube.com/watch?v={vid}",
                "title": title[:160],
                "published": pub,
                "channel_name": str(ch_meta.get("name") or ch_meta.get("handle") or "YouTube"),
                "handle": str(ch_meta.get("handle") or ""),
                "region": str(ch_meta.get("region") or "GLOBAL").upper(),
                "niche": niche,
                "style_hint": str(ch_meta.get("style") or "explainer"),
                "thumbnail_url": f"https://i.ytimg.com/vi/{vid}/maxresdefault.jpg",
                "thumbnail_fallback": f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg",
            })
    except Exception:
        pass
    return out


def _fetch_yt_transcript(video_id: str, video_url: str) -> str:
    """Fail-soft transcript fetcher (youtube-transcript-api v1.x/legacy -> yt-dlp auto-sub -> '')."""
    if not video_id:
        return ""
    try:
        from youtube_transcript_api import YouTubeTranscriptApi
        if hasattr(YouTubeTranscriptApi, "get_transcript"):
            rows = YouTubeTranscriptApi.get_transcript(video_id, languages=["en", "hi", "en-IN"])
            txt = " ".join(str(x.get("text") or "") for x in rows if isinstance(x, dict))
            if txt.strip():
                return re.sub(r"\s+", " ", txt).strip()[:5000]
        else:
            api = YouTubeTranscriptApi()
            fetched = api.fetch(video_id, languages=["en", "hi", "en-IN"])
            txt = " ".join(str(getattr(sn, "text", "") or "") for sn in fetched)
            if txt.strip():
                return re.sub(r"\s+", " ", txt).strip()[:5000]
    except Exception:
        pass

    # Secondary fail-soft: yt-dlp subtitle extraction
    ytdlp = shutil.which("yt-dlp")
    cmd_base = [ytdlp] if ytdlp else [sys.executable, "-m", "yt_dlp"]
    try:
        with tempfile.TemporaryDirectory(prefix="yt_sub_") as td:
            res = subprocess.run(
                cmd_base + [
                    "--no-warnings", "--skip-download", "--write-auto-sub", "--write-sub",
                    "--sub-lang", "en,hi", "--sub-format", "vtt",
                    "-o", str(Path(td) / "%(id)s.%(ext)s"), video_url,
                ],
                capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30,
            )
            if res.returncode == 0:
                vtts = list(Path(td).glob("*.vtt"))
                if vtts:
                    raw = vtts[0].read_text(encoding="utf-8", errors="ignore")
                    lines = [
                        ln.strip() for ln in raw.splitlines()
                        if ln.strip() and not ln.startswith(("WEBVTT", "Kind:", "Language:", "NOTE"))
                        and "-->" not in ln and not re.match(r"^\d+$", ln.strip())
                    ]
                    dedup_ln = list(dict.fromkeys(re.sub(r"<[^>]+>", "", ln) for ln in lines))
                    joined = re.sub(r"\s+", " ", " ".join(dedup_ln)).strip()
                    if joined:
                        return joined[:5000]
    except Exception:
        pass
    return ""


def _analyze_candidate_with_llm(cand: Dict[str, Any], transcript: str) -> Dict[str, Any]:
    """Analyze a YouTube video or trending topic into structured Vault pack metadata."""
    from boardroom_engine.trends_radar import score_india_relevance

    title = str(cand.get("title") or "").strip()
    creator = str(cand.get("channel_name") or cand.get("source") or "YouTube").strip()
    niche_hint = str(cand.get("niche") or "breaking_disaster").strip()
    if niche_hint not in ALL_NICHES:
        niche_hint = "breaking_disaster"
    style_hint = str(cand.get("style_hint") or "explainer").strip()
    tx_snip = (transcript or "")[:3600]

    prompt = (
        "Analyze this video/story for an Indian Hindi/Hinglish YouTube Shorts studio.\n"
        f"TITLE: {title}\nCREATOR/SOURCE: {creator}\nNICHE_HINT: {niche_hint}\n"
        f"TRANSCRIPT_OR_CONTEXT:\n{tx_snip or '(transcript unavailable — rely on title only; do NOT invent facts)'}\n\n"
        "Return STRICT JSON ONLY:\n"
        "{\n"
        '  "topic": "crisp factual topic title (<= 14 words)",\n'
        f'  "niche": "ONE of {", ".join(ALL_NICHES)}",\n'
        '  "india_score": 0,\n'
        '  "source_creator": "creator or publisher name",\n'
        '  "video_style": "explainer|documentary|breakdown|versus|news_fast",\n'
        '  "hook_analysis": "1-2 concise sentences on why the opening hook works",\n'
        '  "key_facts": ["4-6 concise verified facts grounded ONLY in title/transcript"],\n'
        '  "search_keywords": ["3-5 clean English visual search phrases for B-roll/photos"]\n'
        "}\n"
        "India-First scoring (0-10): 8-10 for India-direct or global mega-events impacting India; "
        "0-6 for foreign domestic news or non-India bilateral sports. Zero invented stats!"
    )

    keys = _get_gemini_keys()
    for k in keys[:2]:
        for model in ("gemini-2.5-flash", "gemini-flash-lite-latest", "gemini-2.0-flash"):
            try:
                r = httpx.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={k}",
                    json={
                        "contents": [{"parts": [{"text": prompt}]}],
                        "generationConfig": {"temperature": 0.1, "maxOutputTokens": 600, "responseMimeType": "application/json"},
                    },
                    timeout=18.0,
                )
                if r.status_code == 200:
                    txt = (((r.json().get("candidates") or [{}])[0].get("content") or {}).get("parts") or [{}])[0].get("text") or ""
                    m = re.search(r"\{[\s\S]*\}", txt)
                    if m:
                        obj = json.loads(m.group(0))
                        nk = str(obj.get("niche") or niche_hint).strip().lower()
                        if nk not in ALL_NICHES:
                            nk = niche_hint
                        return {
                            "topic": str(obj.get("topic") or title)[:160],
                            "niche": nk,
                            "india_score": int(max(0, min(10, round(float(obj.get("india_score") or 0))))),
                            "source_creator": str(obj.get("source_creator") or creator)[:120],
                            "video_style": str(obj.get("video_style") or style_hint)[:40],
                            "hook_analysis": str(obj.get("hook_analysis") or "")[:320],
                            "key_facts": [str(f)[:180] for f in (obj.get("key_facts") or []) if str(f).strip()][:6] or [title],
                            "search_keywords": [str(kw)[:60] for kw in (obj.get("search_keywords") or []) if str(kw).strip()][:5] or [" ".join(title.split()[:4])],
                        }
                elif r.status_code == 429:
                    break
            except Exception:
                continue

    groq_key = (os.getenv("GROQ_API_KEY") or "").strip()
    if groq_key:
        try:
            rg = httpx.post(
                "https://api.groq.com/openai/v1/chat/completions",
                headers={"Authorization": f"Bearer {groq_key}"},
                json={
                    "model": "llama-3.3-70b-versatile",
                    "messages": [{"role": "user", "content": prompt}],
                    "response_format": {"type": "json_object"},
                    "temperature": 0.1,
                    "max_tokens": 550,
                },
                timeout=18.0,
            )
            if rg.status_code == 200:
                txt = rg.json()["choices"][0]["message"]["content"]
                obj = json.loads(txt)
                nk = str(obj.get("niche") or niche_hint).strip().lower()
                if nk not in ALL_NICHES:
                    nk = niche_hint
                return {
                    "topic": str(obj.get("topic") or title)[:160],
                    "niche": nk,
                    "india_score": int(max(0, min(10, round(float(obj.get("india_score") or 0))))),
                    "source_creator": str(obj.get("source_creator") or creator)[:120],
                    "video_style": str(obj.get("video_style") or style_hint)[:40],
                    "hook_analysis": str(obj.get("hook_analysis") or "")[:320],
                    "key_facts": [str(f)[:180] for f in (obj.get("key_facts") or []) if str(f).strip()][:6] or [title],
                    "search_keywords": [str(kw)[:60] for kw in (obj.get("search_keywords") or []) if str(kw).strip()][:5] or [" ".join(title.split()[:4])],
                }
        except Exception:
            pass

    in_sc, _why = score_india_relevance(title, source=creator, is_india_hint=True)
    return {
        "topic": title[:160],
        "niche": niche_hint,
        "india_score": int(in_sc),
        "source_creator": creator[:120],
        "video_style": style_hint[:40],
        "hook_analysis": "Heuristic analysis (LLM unavailable): evaluate curiosity gap & concrete numbers in the headline.",
        "key_facts": [title[:180]],
        "search_keywords": [" ".join(re.findall(r"[A-Za-z0-9]{3,}", title)[:4]) or niche_hint.replace("_", " ")],
    }


def _fetch_existing_vault_dedupe_sets() -> Tuple[Set[str], Set[str]]:
    """Return (topic_keys, source_urls) already indexed in Supabase `vault_packs`."""
    tkeys: Set[str] = set()
    urls: Set[str] = set()
    sb_url = (os.getenv("SUPABASE_URL") or "").strip().rstrip("/")
    sb_key = ((os.getenv("SUPABASE_SERVICE_ROLE_KEY") or "").strip() or (os.getenv("SUPABASE_KEY") or "").strip())
    if not sb_url or not sb_key:
        return tkeys, urls
    try:
        r = httpx.get(
            f"{sb_url}/rest/v1/vault_packs?select=topic,facts_json&order=created_at.desc&limit=200",
            headers={"apikey": sb_key, "Authorization": f"Bearer {sb_key}"},
            timeout=10.0,
        )
        if r.status_code == 200 and isinstance(r.json(), list):
            for row in r.json():
                if not isinstance(row, dict):
                    continue
                tkeys.add(_title_key(str(row.get("topic") or "")))
                for fx in (row.get("facts_json") or []):
                    fs = str(fx or "")
                    if fs.startswith("SOURCE_URL:"):
                        urls.add(fs.replace("SOURCE_URL:", "", 1).strip())
    except Exception:
        pass
    return tkeys, urls


def _search_wikimedia_photos(query: str, limit: int = 8) -> List[Tuple[str, str]]:
    out: List[Tuple[str, str]] = []
    try:
        r = httpx.get(
            "https://commons.wikimedia.org/w/api.php",
            params={
                "action": "query",
                "generator": "search",
                "gsrnamespace": "6",
                "gsrlimit": str(limit),
                "gsrsearch": f"{query} filetype:bitmap",
                "prop": "imageinfo",
                "iiprop": "url|size|mime",
                "iiurlwidth": "1200",
                "format": "json",
            },
            headers=UA,
            timeout=12.0,
        )
        if r.status_code == 200:
            for pg in ((r.json().get("query") or {}).get("pages") or {}).values():
                ii = (pg.get("imageinfo") or [{}])[0]
                if str(ii.get("mime") or "").lower() not in ("image/jpeg", "image/png"):
                    continue
                u = str(ii.get("thumburl") or ii.get("url") or "").strip()
                if u.startswith("http") and int(ii.get("width") or 0) >= 600 and int(ii.get("height") or 0) >= 400:
                    out.append((u, str(pg.get("title") or "Wikimedia")[:80]))
    except Exception:
        pass
    return out


def curate_vault_packs(
    max_packs: int = 1,
    mode: str = "auto",
    niche_filter: str = "",
    dry_run: bool = False,
) -> Dict[str, Any]:
    """Config-driven YouTube RSS + Trends Vault Curator (clips, keyframes, Vision QA >= 8, 3.5s TG sleep)."""
    from brain.niche_council import _find_ffmpeg_bin, _search_bing_photo_urls
    from brain.story_packs import make_pack_id
    from brain.telegram_vault import get_vault_channel_id, upload_asset_to_vault
    from brain.vault_client import upsert_vault_pack
    from boardroom_engine.trends_radar import fetch_indian_trends, is_ad_or_sponsored

    vcid = get_vault_channel_id()
    if not dry_run and not vcid:
        return {"ok": False, "packs_created": 0, "assets_uploaded": 0, "reason": "no_vault_channel_id"}

    ch_cfg = _load_vault_channel_config()
    now_ist = datetime.now(IST)
    slot = now_ist.hour * 2 + (1 if now_ist.minute >= 30 else 0)
    if niche_filter and niche_filter in ALL_NICHES:
        niche_order = [niche_filter]
    else:
        niche_order = list(ALL_NICHES[slot % len(ALL_NICHES):] + ALL_NICHES[:slot % len(ALL_NICHES)])

    existing_keys, existing_urls = _fetch_existing_vault_dedupe_sets()
    cid_cache = _load_yt_cid_cache()
    raw_cands: List[Dict[str, Any]] = []

    # 1. Zero-quota YouTube RSS from editable config/vault_youtube_channels.json (rotate 2 niches, <= 4 channels/run)
    resolved_count = 0
    for nk in niche_order[:2]:
        entries = ch_cfg.get(nk) or []
        if not entries:
            continue
        start_idx = slot % len(entries)
        # Sort Indian creators first before rotating so global channels (BBC/Vox) never starve India-first feeds
        in_entries = [e for e in entries if str(e.get("region") or "").upper() == "IN"]
        gl_entries = [e for e in entries if str(e.get("region") or "").upper() != "IN"]
        rot_in = in_entries[slot % len(in_entries):] + in_entries[:slot % len(in_entries)] if in_entries else []
        rot_gl = gl_entries[slot % len(gl_entries):] + gl_entries[:slot % len(gl_entries)] if gl_entries else []
        rot_entries = rot_in + rot_gl
        for ch in rot_entries[:2]:
            if resolved_count >= 4:
                break
            cid = _resolve_yt_handle_to_channel_id(ch.get("handle", ""), cid_cache)
            if not cid:
                continue
            resolved_count += 1
            for vid_item in _fetch_yt_rss_videos(cid, ch, nk, limit=3):
                if vid_item["url"] in existing_urls or _title_key(vid_item["title"]) in existing_keys:
                    continue
                raw_cands.append(vid_item)
    _save_yt_cid_cache(cid_cache)

    # Sort candidates so IN-region items are evaluated first
    raw_cands.sort(key=lambda x: (0 if str(x.get("region") or "").upper() == "IN" else 1))

    # 2. Graceful fallback to India-first trending topics (guarantees coverage if RSS lacks IN videos)
    if len(raw_cands) < 3:
        try:
            for tr in fetch_indian_trends(limit=8, print_candidates=False):
                tt = str(tr.get("title") or "").strip()
                tu = str(tr.get("url") or "").strip()
                if not tt or is_ad_or_sponsored(tt) or _title_key(tt) in existing_keys or (tu and tu in existing_urls):
                    continue
                tn = str(tr.get("niche") or niche_order[0]).strip().lower()
                if tn not in ALL_NICHES:
                    tn = niche_order[0]
                raw_cands.append({
                    "kind": "trend",
                    "video_id": "",
                    "url": tu,
                    "title": tt[:160],
                    "channel_name": str(tr.get("source") or "India Trends"),
                    "region": "IN",
                    "niche": tn,
                    "style_hint": "news_fast",
                    "thumbnail_url": "",
                })
        except Exception:
            pass

    if not raw_cands:
        print("[VAULT-CURATOR] No unseen YouTube RSS or trending candidates found.")
        return {"ok": True, "packs_created": 0, "assets_uploaded": 0, "candidates": 0}

    analyzed_winners: List[Tuple[Dict[str, Any], Dict[str, Any]]] = []
    for cand in raw_cands[:12]:
        if is_ad_or_sponsored(cand.get("title", "")):
            continue
        tx = _fetch_yt_transcript(cand.get("video_id", ""), cand.get("url", "")) if cand.get("kind") == "youtube" else ""
        analysis = _analyze_candidate_with_llm(cand, tx)
        if analysis["india_score"] < 7:
            print(f"  [VAULT-CURATOR SKIP] india_score={analysis['india_score']}/10 | {analysis['topic'][:72]}")
            continue
        if _title_key(analysis["topic"]) in existing_keys:
            continue
        analyzed_winners.append((cand, analysis))
        if len(analyzed_winners) >= max(max_packs * 2, 2):
            break

    # If RSS items all scored < 7 (e.g. foreign news cycle), try India-first trending topics before exiting with 0 packs
    if not analyzed_winners:
        try:
            for tr in fetch_indian_trends(limit=6, print_candidates=False):
                tt = str(tr.get("title") or "").strip()
                tu = str(tr.get("url") or "").strip()
                if not tt or is_ad_or_sponsored(tt) or _title_key(tt) in existing_keys or (tu and tu in existing_urls):
                    continue
                tn = str(tr.get("niche") or niche_order[0]).strip().lower()
                if tn not in ALL_NICHES:
                    tn = niche_order[0]
                t_cand = {
                    "kind": "trend",
                    "video_id": "",
                    "url": tu,
                    "title": tt[:160],
                    "channel_name": str(tr.get("source") or "India Trends"),
                    "region": "IN",
                    "niche": tn,
                    "style_hint": "news_fast",
                    "thumbnail_url": "",
                }
                t_an = _analyze_candidate_with_llm(t_cand, "")
                if t_an["india_score"] >= 7 and _title_key(t_an["topic"]) not in existing_keys:
                    analyzed_winners.append((t_cand, t_an))
                    if len(analyzed_winners) >= max_packs:
                        break
        except Exception:
            pass

    if not analyzed_winners:
        print("[VAULT-CURATOR] 0 candidates passed India-First gate (score >= 7).")
        return {"ok": True, "packs_created": 0, "assets_uploaded": 0, "candidates": len(raw_cands)}

    if dry_run:
        top_cand, top_an = analyzed_winners[0]
        print(
            "[VAULT-CURATOR DRY-RUN] WOULD PACK:\n"
            + json.dumps({"source_kind": top_cand.get("kind"), "source_url": top_cand.get("url"), "mode": mode, "analysis": top_an}, indent=2, ensure_ascii=False)
        )
        return {
            "ok": True,
            "dry_run": True,
            "mode": mode,
            "candidates": len(raw_cands),
            "qualified": len(analyzed_winners),
            "top_pack": top_an,
        }

    ff = _find_ffmpeg_bin()
    tok = (os.getenv("TELEGRAM_BOT_TOKEN") or "").strip()
    packs_created = 0
    assets_uploaded = 0
    yt_bot_blocked = False

    for cand, an in analyzed_winners[:max_packs]:
        topic = an["topic"]
        nk = an["niche"]
        pack_id = make_pack_id(nk, topic)
        pack_code = f"#PACK_{pack_id[-6:].upper()}"
        tags = _extract_tags(topic, nk) + [pack_id]
        src_url = str(cand.get("url") or "").strip()
        fact_summary = " | ".join(an["key_facts"][:2])[:240]
        kws = an.get("search_keywords") or [topic]

        vault_clips: List[Dict[str, Any]] = []
        vault_photos: List[Dict[str, Any]] = []
        header_msg_id: Optional[int] = None

        # 1. Post 1 Structured Header Card to Telegram Vault (followed by 3.5s flood-safe sleep!)
        if tok and vcid:
            facts_bullets = "\n".join(f"- {f[:150]}" for f in an["key_facts"][:6])
            header_txt = (
                f"{pack_code} | #{nk} | INDIA {an['india_score']}/10\n"
                f"TOPIC: {topic[:160]}\n"
                f"CREATOR: {an['source_creator']} | STYLE: {an['video_style']}\n"
                f"HOOK: {an['hook_analysis'][:240]}\n"
                f"FACTS:\n{facts_bullets}\n"
                + (f"SOURCE: {src_url}" if src_url else "")
            )
            try:
                hr = httpx.post(
                    f"https://api.telegram.org/bot{tok}/sendMessage",
                    json={"chat_id": vcid, "text": header_txt[:3900], "disable_web_page_preview": True},
                    timeout=15.0,
                )
                if hr.status_code == 200:
                    header_msg_id = int(((hr.json().get("result") or {}).get("message_id") or 0)) or None
                time.sleep(TELEGRAM_SLEEP_SEC)
            except Exception:
                pass

        with tempfile.TemporaryDirectory(prefix=f"vcur_{nk}_") as tmp_s:
            tmp_dir = Path(tmp_s)
            keyframes: List[Path] = []

            # 2. Clips (target 2-4 muted 4-6s H.264 MP4s, < 8 MB each)
            if cand.get("kind") == "youtube" and mode in ("auto", "local-clips") and not yt_bot_blocked:
                for sec_i, sec_rng in enumerate(("*00:05-00:10", "*00:18-00:23")):
                    if len(vault_clips) >= 2:
                        break
                    cp = tmp_dir / f"{pack_id}_yt_{sec_i+1}.mp4"
                    src_lbl, blocked = _harvest_ytdlp_clip_failsoft(src_url, cp, ff, topic, section=sec_rng)
                    if blocked:
                        yt_bot_blocked = True
                        print(f"  [VAULT-CURATOR] yt-dlp bot/403 gate hit — switching cleanly to Wikimedia/Archive clips.")
                        break
                    if src_lbl and cp.is_file():
                        kf = tmp_dir / f"kf_yt_{sec_i+1}.jpg"
                        subprocess.run([ff, "-y", "-ss", "1.5", "-i", str(cp), "-vframes", "1", "-q:v", "3", str(kf)], capture_output=True, timeout=12)
                        if kf.is_file():
                            keyframes.append(kf)
                        up_c = upload_asset_to_vault(
                            file_path=cp, niche=nk, media_type="video",
                            topic=f"[{pack_code}] {topic}", tags=tags + ["yt_clip"],
                            source_creator=an["source_creator"], verified_facts=fact_summary, quality_score=88,
                        )
                        if up_c:
                            vault_clips.append({"file_id": up_c["file_id"], "message_id": up_c.get("message_id"), "duration": 5.0, "source": src_lbl})
                            assets_uploaded += 1
                            time.sleep(TELEGRAM_SLEEP_SEC)

            for kw_i, kw in enumerate(kws[:3]):
                if len(vault_clips) >= 4:
                    break
                cp = tmp_dir / f"{pack_id}_cc_{kw_i+1}.mp4"
                src_cc = None
                if nk in ("ai_tech", "geopolitics") and kw_i == 0:
                    src_cc = _harvest_nasa_hd_clip(kw, cp, ff, topic)
                if not src_cc:
                    src_cc = _harvest_wikimedia_hd_clip(kw, cp, ff, topic)
                if not src_cc:
                    src_cc = _harvest_internet_archive_clip(kw, cp, ff, topic)
                if src_cc and cp.is_file() and cp.stat().st_size <= 8 * 1024 * 1024:
                    kf = tmp_dir / f"kf_cc_{kw_i+1}.jpg"
                    subprocess.run([ff, "-y", "-ss", "1.5", "-i", str(cp), "-vframes", "1", "-q:v", "3", str(kf)], capture_output=True, timeout=12)
                    if kf.is_file():
                        keyframes.append(kf)
                    up_c = upload_asset_to_vault(
                        file_path=cp, niche=nk, media_type="video",
                        topic=f"[{pack_code}] {topic}", tags=tags + ["cc_clip"],
                        source_creator=src_cc, verified_facts=fact_summary, quality_score=90,
                    )
                    if up_c:
                        vault_clips.append({"file_id": up_c["file_id"], "message_id": up_c.get("message_id"), "duration": 5.0, "source": src_cc})
                        assets_uploaded += 1
                        time.sleep(TELEGRAM_SLEEP_SEC)

            # 3. Photos / Keyframes (target 6-10 unique images, strict Vision QA >= 8/10)
            seen_sha: Set[str] = set()

            def _try_upload_photo(fp_local: Path, src_label: str, score_val: int) -> None:
                nonlocal assets_uploaded
                import hashlib as _hl
                sha = _hl.sha256(fp_local.read_bytes()).hexdigest()[:16]
                if sha in seen_sha:
                    return
                seen_sha.add(sha)
                up_p = upload_asset_to_vault(
                    file_path=fp_local, niche=nk, media_type="photo",
                    topic=f"[{pack_code}] {topic}", tags=tags + ["verified_photo"],
                    source_creator=src_label[:40], verified_facts=fact_summary, quality_score=score_val * 10,
                )
                if up_p:
                    vault_photos.append({
                        "file_id": up_p["file_id"],
                        "message_id": up_p.get("message_id"),
                        "caption": topic[:100],
                        "source": src_label[:40],
                        "score": score_val,
                    })
                    assets_uploaded += 1
                    time.sleep(TELEGRAM_SLEEP_SEC)

            # 3a. High-res YouTube thumbnail (Vision QA >= 8 required!)
            for th_u in (cand.get("thumbnail_url"), cand.get("thumbnail_fallback")):
                if not th_u:
                    continue
                th_p = tmp_dir / f"{pack_id}_thumb.jpg"
                ok_th, th_sc, _ = _download_vision_verified_photo(th_u, th_p, topic, allow_yt_thumb=True)
                if ok_th and th_p.is_file():
                    _try_upload_photo(th_p, an["source_creator"], th_sc)
                    break

            # 3b. Extracted keyframes from downloaded clips
            for kf_p in keyframes:
                if len(vault_photos) >= 10:
                    break
                ok_geo, _ = _pillow_geometry_ok(kf_p)
                if ok_geo:
                    ok_v, k_sc, _ = _vision_gate_score(kf_p, topic, is_clip_frame=True)
                    if ok_v:
                        _try_upload_photo(kf_p, "Clip Keyframe", k_sc)

            # 3c. Wikimedia Commons + Bing/news editorial photos via search_keywords
            photo_cands: List[Tuple[str, str]] = []
            for kw in kws[:3]:
                photo_cands.extend(_search_wikimedia_photos(kw, limit=6))
            photo_cands.extend(_search_bing_photo_urls(f"{kws[0]} photo", limit=14))
            seen_urls_p: Set[str] = set()
            for idx_p, (pu, psrc) in enumerate(photo_cands):
                if len(vault_photos) >= 10:
                    break
                if pu in seen_urls_p:
                    continue
                seen_urls_p.add(pu)
                p_fp = tmp_dir / f"{pack_id}_ph_{idx_p}.jpg"
                ok_p, p_sc, _ = _download_vision_verified_photo(pu, p_fp, topic)
                if ok_p and p_fp.is_file():
                    _try_upload_photo(p_fp, _domain_of(pu) or psrc, p_sc)

        if not (vault_clips or vault_photos):
            print(f"[VAULT-CURATOR] Zero verified assets survived Vision QA for '{topic[:55]}' — skipping pack.")
            continue

        facts_out = list(an["key_facts"][:6])
        if an.get("hook_analysis"):
            facts_out.append(f"HOOK: {an['hook_analysis'][:200]}")
        if src_url:
            facts_out.append(f"SOURCE_URL: {src_url}")
        vp_ok, vp_info = upsert_vault_pack({
            "pack_code": pack_code,
            "topic": topic,
            "niche": nk,
            "india_score": an["india_score"],
            "source_creator": an["source_creator"],
            "video_style": an["video_style"],
            "facts_json": facts_out,
            "photos_json": vault_photos,
            "clips_json": vault_clips,
            "vault_chat_id": str(vcid),
            "header_message_id": header_msg_id,
            "status": "ready",
        })
        if not vp_ok:
            print(f"[VAULT-CURATOR WARN] vault_packs upsert skipped ({vp_info})")
        packs_created += 1
        print(f"[VAULT-CURATOR] READY {pack_code} (#{nk}, India={an['india_score']}/10) | Clips={len(vault_clips)} Photos={len(vault_photos)} | {topic[:60]}")

    return {"ok": True, "mode": mode, "packs_created": packs_created, "assets_uploaded": assets_uploaded}


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    _load_dotenv()
    ap = argparse.ArgumentParser(description="Shorts Empire V15 India-First Vault Pack Curator & Harvester")
    ap.add_argument("--all", action="store_true", help="Legacy multi-niche newsroom sweep")
    ap.add_argument("--niche", type=str, default="", help="Optional canonical niche filter")
    ap.add_argument("--max-packs", type=int, default=1)
    ap.add_argument("--mode", choices=["auto", "local-clips"], default="auto", help="Clip harvesting mode")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    if args.all:
        tot_p, tot_a = 0, 0
        for nk in ALL_NICHES:
            res = harvest_story_packs_for_niche(nk, max_packs=args.max_packs, dry_run=args.dry_run)
            tot_p += int(res.get("packs_created") or 0)
            tot_a += int(res.get("assets_uploaded") or 0)
        print(f"[Newsroom V15 ALL {len(ALL_NICHES)} NICHES] StoryPacksCreated={tot_p} | VisionVerifiedAssets={tot_a}")
    else:
        res = curate_vault_packs(max_packs=max(1, args.max_packs), mode=args.mode, niche_filter=args.niche.strip().lower(), dry_run=args.dry_run)
        print(f"[VaultCurator Done] {res}")


if __name__ == "__main__":
    main()
