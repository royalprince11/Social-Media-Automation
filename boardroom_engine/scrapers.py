"""13-Source Cloud-Native Multi-Scraper Suite (Bot-UA Fixed, Retries, og:image & Real Video Clips)."""
from __future__ import annotations

import hashlib
import html
import re
import subprocess
import sys
import time
import urllib.parse
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, as_completed
from io import BytesIO
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

import httpx
from PIL import Image

from .niche_sources import (
    extract_domain,
    get_niche_source_config,
    get_skipped_domains,
    get_skipped_rss,
)

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

# Open APIs (Wikipedia/Wikimedia/Archive/Openverse/LOC) REQUIRE a descriptive bot UA
BOT_UA = "ShortsEmpireStudio/1.0 (https://github.com/royalprince11/Social-Media-Automation)"
# News article HTML / og:image fetching uses a standard browser UA
BROWSER_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"

BOT_UA_HOSTS = (
    "wikipedia.org", "wikimedia.org", "upload.wikimedia.org",
    "archive.org", "openverse.org", "loc.gov", "nasa.gov",
)

BLOCKED_DOMAINS = (
    "shutterstock.com", "gettyimages.com", "istockphoto.com", "alamy.com",
    "dreamstime.com", "123rf.com", "depositphotos.com", "vecteezy.com",
    "ftcdn.net", "stock.adobe.com", "ytimg.com", "i.ytimg.com", "ebayimg.com",
    "pinterest.com", "pinimg.com", "tiktok.com", "facebook.com", "fbcdn.net",
    "fbsbx.com", "lookaside.fbsbx", "instagram.com", "cdninstagram.com",
    "clipart", "freepik.com", "canstockphoto", "bigstockphoto", "vectorstock",
    "favicon", "sprite", "logo", "avatar", "emoji", ".svg", "wsbradio.com",
    "stick2hockey.com", "doubleclick", "googlesyndication", "news.google.com",
    "sb.scorecardresearch.com", "pixel.", "spacer.", "scribdassets.com",
)

STOP_WORDS = {
    "how", "why", "what", "when", "where", "were", "was", "the", "and", "for", "with",
    "from", "into", "that", "this", "saved", "underground", "history", "archival",
    "facts", "timeline", "news", "report", "details", "real", "photos", "photo",
    "footage", "full", "story", "explained", "statistics", "numbers", "data",
    "verified", "unknown", "documentary", "photographs", "archive", "image", "images",
}


def is_historical_topic(topic: str) -> bool:
    """Return True for historical topics (past years/events) vs current/trending news."""
    from datetime import datetime
    cur_y = datetime.now().year
    low = str(topic or "").lower()
    if any(w in low for w in ("history", "ancient", "empire", "dynasty", "colonial", "world war", "ww1", "ww2", "freedom struggle", "archival")):
        return True
    years = [int(y) for y in re.findall(r"\b(1[0-9]{3}|20[0-2][0-9])\b", low)]
    return bool(years and max(years) <= cur_y - 2)


def extract_video_keyframe(mp4_path: Path, out_jpg: Path, seek_sec: float = 2.0) -> bool:
    """Extract a single frame from a downloaded MP4 so Vision QA can reject irrelevant clips."""
    if not mp4_path.is_file() or mp4_path.stat().st_size < 20_000:
        return False
    out_jpg.parent.mkdir(parents=True, exist_ok=True)
    for ts in (seek_sec, 0.8):
        try:
            subprocess.run(
                ["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{ts:.1f}", "-i", str(mp4_path), "-frames:v", "1", "-q:v", "3", str(out_jpg)],
                timeout=15,
                check=True,
            )
            if out_jpg.is_file() and out_jpg.stat().st_size > 4_000:
                return True
        except Exception:
            out_jpg.unlink(missing_ok=True)
    return False


def _clean_text(s: str) -> str:
    s = html.unescape(re.sub(r"<[^>]+>", " ", str(s or "")))
    return re.sub(r"\s+", " ", s).strip()


def _is_clean_media_url(url: str) -> bool:
    u = (url or "").strip().lower()
    if not u.startswith(("http://", "https://")):
        return False
    return not any(b in u for b in BLOCKED_DOMAINS)


def _ua_for_url(url: str) -> str:
    u = (url or "").lower()
    return BOT_UA if any(h in u for h in BOT_UA_HOSTS) else BROWSER_UA


def _short_keywords(topic: str, max_words: int = 4) -> str:
    core = re.split(r"[:|\-–—]", str(topic or ""))[0]
    toks = [w for w in re.findall(r"[A-Za-z0-9]+", core) if len(w) > 2 and w.lower() not in STOP_WORDS]
    return " ".join(toks[:max_words]) or topic[:40]


def _broad_subject_keywords(topic: str) -> str:
    """Drop 4-digit years and take 2-3 core nouns for high-recall Wikimedia/Archive/Openverse hits."""
    core = re.sub(r"\b(?:19|20)\d{2}\b", " ", str(topic or ""))
    toks = [w for w in re.findall(r"[A-Za-z]+", core) if len(w) > 2 and w.lower() not in STOP_WORDS]
    return " ".join(toks[-2:] if len(toks) >= 2 else toks[:2]) or _short_keywords(topic, 2)


def extract_og_image(article_url: str, title: str = "") -> Optional[Dict[str, Any]]:
    """Pull high-res og:image / twitter:image from a credible news article."""
    if not _is_clean_media_url(article_url):
        return None
    try:
        r = httpx.get(article_url, headers={"User-Agent": BROWSER_UA}, follow_redirects=True, timeout=7)
        if r.status_code != 200 or "html" not in r.headers.get("content-type", "").lower():
            return None
        head = r.text[:25000]
        patterns = (
            r'<meta[^>]+property=["\']og:image(?::secure_url)?["\'][^>]+content=["\']([^"\']+)["\']',
            r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+property=["\']og:image(?::secure_url)?["\']',
            r'<meta[^>]+name=["\']twitter:image(?::src)?["\'][^>]+content=["\']([^"\']+)["\']',
            r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+name=["\']twitter:image(?::src)?["\']',
        )
        for pat in patterns:
            m = re.search(pat, head, re.I)
            if m:
                cand = urllib.parse.urljoin(str(r.url), html.unescape(m.group(1).strip()))
                if _is_clean_media_url(cand):
                    host = urllib.parse.urlparse(cand).netloc
                    return {"source": f"og_image:{host}", "url": cand, "title": title[:80], "media_type": "photo"}
    except Exception:
        pass
    return None


def fetch_article_fulltext(url: str, max_chars: int = 900) -> str:
    if not url or not url.startswith("http") or "news.google.com" in url:
        return ""
    try:
        r = httpx.get(url, headers={"User-Agent": BROWSER_UA}, follow_redirects=True, timeout=8)
        if r.status_code != 200 or "html" not in r.headers.get("content-type", "").lower():
            return ""
        raw_html = r.text
        try:
            import trafilatura
            ext = trafilatura.extract(raw_html, include_comments=False, include_tables=False)
            if ext and len(ext.strip()) > 120:
                return _clean_text(ext)[:max_chars]
        except Exception:
            pass
        cleaned = re.sub(r"(?is)<(script|style|noscript|nav|header|footer|aside).*?</\1>", " ", raw_html)
        paras = [_clean_text(p) for p in re.findall(r"(?is)<p[^>]*>(.*?)</p>", cleaned)]
        return " ".join(p for p in paras if len(p) >= 60)[:max_chars]
    except Exception:
        return ""


# ==================== TEXT / FACT / NEWS SCRAPERS ====================

def scrape_tavily(
    query: str,
    env: Dict[str, str],
    max_results: int = 6,
    days: Optional[int] = None,
    include_domains: Optional[List[str]] = None,
) -> Dict[str, Any]:
    key = env.get("TAVILY_API_KEY", "").strip()
    if not key:
        return {"source": "tavily", "articles": [], "images": []}
    skipped = get_skipped_domains()
    clean_include: List[str] = []
    if include_domains:
        for d in include_domains:
            dom = extract_domain(d)
            if dom and dom not in skipped and dom not in clean_include:
                clean_include.append(dom)

    def _run_tv(use_domains: Optional[List[str]]) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
        payload: Dict[str, Any] = {
            "api_key": key,
            "query": query,
            "search_depth": "advanced",
            "include_images": True,
            "max_results": max_results,
            "topic": "news" if days else None,
            "days": days,
            "include_domains": use_domains[:20] if use_domains else None,
            "exclude_domains": sorted(skipped)[:25] if skipped else None,
        }
        r = httpx.post(
            "https://api.tavily.com/search",
            json={k: v for k, v in payload.items() if v is not None},
            timeout=18,
        )
        if r.status_code != 200:
            return [], []
        data = r.json()
        arts = [
            {"source": "tavily", "title": _clean_text(x.get("title")), "url": x.get("url", ""), "snippet": _clean_text(x.get("content"))[:450], "date": x.get("published_date", "")}
            for x in (data.get("results") or [])
            if extract_domain(x.get("url", "")) not in skipped
        ]
        imgs = []
        for im in (data.get("images") or []):
            u = im.get("url") if isinstance(im, dict) else str(im or "")
            if _is_clean_media_url(u) and extract_domain(u) not in skipped:
                imgs.append({"source": "tavily_news", "url": u, "title": query[:80], "media_type": "photo"})
        return arts, imgs

    try:
        arts, imgs = _run_tv(clean_include or None)
        if clean_include and len(arts) < 2:
            broad_arts, broad_imgs = _run_tv(None)
            arts = _dedup_by_url(arts + broad_arts)[:max_results]
            imgs = _dedup_by_url(imgs + broad_imgs)
        return {"source": "tavily", "articles": arts, "images": imgs}
    except Exception:
        return {"source": "tavily", "articles": [], "images": []}


def scrape_curated_rss_feeds(
    query: str,
    rss_feeds: List[str],
    max_results: int = 4,
    skipped_domains: Optional[Set[str]] = None,
) -> List[Dict[str, Any]]:
    """Fetch curated verified direct RSS feeds while auto-skipping 403/paywalled sources."""
    if not rss_feeds:
        return []
    skipped = skipped_domains if skipped_domains is not None else get_skipped_domains()
    skipped_rss = get_skipped_rss()
    kw_tokens = {w.lower() for w in re.findall(r"[A-Za-z0-9]{3,}", query or "") if w.lower() not in STOP_WORDS}
    out: List[Dict[str, Any]] = []
    for feed_url in rss_feeds[:4]:
        if feed_url in skipped_rss or extract_domain(feed_url) in skipped:
            continue
        try:
            r = httpx.get(feed_url, headers={"User-Agent": BROWSER_UA}, follow_redirects=True, timeout=6)
            if r.status_code in (401, 402, 403) or r.status_code != 200:
                continue
            root = ET.fromstring(r.text)
            items = root.findall(".//item") or root.findall(".//{http://www.w3.org/2005/Atom}entry")
            for item in items[:15]:
                title = _clean_text(item.findtext("title") or item.findtext("{http://www.w3.org/2005/Atom}title", ""))
                link = item.findtext("link") or ""
                if not link:
                    link_el = item.find("{http://www.w3.org/2005/Atom}link")
                    if link_el is not None:
                        link = link_el.attrib.get("href", "")
                desc = _clean_text(item.findtext("description") or item.findtext("{http://www.w3.org/2005/Atom}summary", ""))[:300]
                pub = item.findtext("pubDate") or item.findtext("{http://www.w3.org/2005/Atom}updated", "")
                if not link or extract_domain(link) in skipped:
                    continue
                blob_low = f"{title} {desc}".lower()
                if kw_tokens and not any(tok in blob_low for tok in kw_tokens):
                    continue
                out.append({
                    "source": "curated_rss",
                    "title": title,
                    "url": link,
                    "snippet": desc,
                    "date": pub,
                })
                if len(out) >= max_results:
                    return out
        except Exception:
            continue
    return out


def scrape_google_news_rss(
    query: str,
    max_results: int = 8,
    recency: str = "",
    include_domains: Optional[List[str]] = None,
    rss_feeds: Optional[List[str]] = None,
) -> List[Dict[str, Any]]:
    skipped = get_skipped_domains()
    out: List[Dict[str, Any]] = []

    def _fetch_gn(q_str: str, limit: int) -> List[Dict[str, Any]]:
        try:
            q = urllib.parse.quote_plus(q_str.strip())
            url = f"https://news.google.com/rss/search?q={q}&hl=en-IN&gl=IN&ceid=IN:en"
            r = httpx.get(url, headers={"User-Agent": BROWSER_UA}, follow_redirects=True, timeout=10)
            if r.status_code != 200:
                return []
            root = ET.fromstring(r.text)
            rows: List[Dict[str, Any]] = []
            for item in root.findall(".//item"):
                link = item.findtext("link", "")
                if extract_domain(link) in skipped:
                    continue
                rows.append({
                    "source": "google_news_rss",
                    "title": _clean_text(item.findtext("title", "")),
                    "url": link,
                    "snippet": _clean_text(item.findtext("description", ""))[:300],
                    "date": item.findtext("pubDate", ""),
                })
                if len(rows) >= limit:
                    break
            return rows
        except Exception:
            return []

    if include_domains:
        clean_inc = [extract_domain(d) for d in include_domains if extract_domain(d) and extract_domain(d) not in skipped][:5]
        if clean_inc:
            site_clause = " OR ".join(f"site:{d}" for d in clean_inc)
            out.extend(_fetch_gn(f"{query} ({site_clause}) {recency}", max_results))

    if rss_feeds and len(out) < max_results:
        out.extend(scrape_curated_rss_feeds(query, rss_feeds, max_results=max(2, max_results // 2), skipped_domains=skipped))

    if len(out) < max(2, max_results // 2):
        out.extend(_fetch_gn(f"{query} {recency}", max_results))

    return _dedup_by_url(out)[:max_results]


def scrape_gdelt_news(query: str, max_results: int = 6) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    try:
        r = httpx.get(
            "https://api.gdeltproject.org/api/v2/doc/doc",
            params={"query": _short_keywords(query, 3), "mode": "ArtList", "maxrecords": max_results, "format": "json"},
            headers={"User-Agent": BOT_UA},
            timeout=6,
        )
        if r.status_code != 200:
            return [], []
        arts, imgs = [], []
        for a in (r.json().get("articles") or [])[:max_results]:
            arts.append({
                "source": "gdelt_news",
                "title": _clean_text(a.get("title")),
                "url": a.get("url", ""),
                "snippet": f"{a.get('domain', '')} | {a.get('seendate', '')}",
                "date": a.get("seendate", ""),
            })
            sim = str(a.get("socialimage") or "").strip()
            if _is_clean_media_url(sim):
                imgs.append({"source": f"gdelt:{a.get('domain','news')}", "url": sim, "title": _clean_text(a.get("title")), "media_type": "photo"})
        return arts, imgs
    except Exception:
        return [], []


def scrape_wikipedia(query: str) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    try:
        short_q = _short_keywords(query, 5)
        r = httpx.get(
            "https://en.wikipedia.org/w/api.php",
            params={"action": "query", "list": "search", "srsearch": short_q, "srlimit": 5, "format": "json"},
            headers={"User-Agent": BOT_UA},
            timeout=10,
        )
        if r.status_code != 200:
            return [], []
        arts, imgs = [], []
        for hit in ((r.json().get("query") or {}).get("search") or [])[:4]:
            title = hit.get("title", "")
            arts.append({
                "source": "wikipedia",
                "title": title,
                "url": f"https://en.wikipedia.org/wiki/{urllib.parse.quote(title.replace(' ', '_'))}",
                "snippet": _clean_text(hit.get("snippet", ""))[:420],
                "date": hit.get("timestamp", ""),
            })
            sr = httpx.get(
                f"https://en.wikipedia.org/api/rest_v1/page/summary/{urllib.parse.quote(title)}",
                headers={"User-Agent": BOT_UA},
                timeout=8,
            )
            if sr.status_code == 200:
                sd = sr.json()
                if sd.get("extract"):
                    arts[-1]["snippet"] = _clean_text(sd["extract"])[:520]
                orig = (sd.get("originalimage") or {}).get("source") or (sd.get("thumbnail") or {}).get("source") or ""
                if _is_clean_media_url(orig):
                    imgs.append({"source": "wikipedia_lead", "url": orig, "title": title, "media_type": "photo"})
        return arts, imgs
    except Exception:
        return [], []


def scrape_reddit_public(query: str, limit: int = 5) -> List[Dict[str, Any]]:
    try:
        r = httpx.get(
            "https://www.reddit.com/search.json",
            params={"q": _short_keywords(query, 4), "sort": "relevance", "limit": limit},
            headers={"User-Agent": BOT_UA},
            timeout=8,
        )
        if r.status_code != 200:
            return []
        return [
            {
                "source": f"reddit:r/{(c.get('data') or {}).get('subreddit', 'all')}",
                "title": _clean_text((c.get("data") or {}).get("title")),
                "url": f"https://www.reddit.com{(c.get('data') or {}).get('permalink', '')}",
                "snippet": _clean_text((c.get("data") or {}).get("selftext", ""))[:300] or f"Score: {(c.get('data') or {}).get('score', 0)}",
                "date": str((c.get("data") or {}).get("created_utc", "")),
            }
            for c in ((r.json().get("data") or {}).get("children") or [])[:limit]
        ]
    except Exception:
        return []


def scrape_hn_algolia(query: str, limit: int = 4) -> List[Dict[str, Any]]:
    try:
        r = httpx.get(
            "https://hn.algolia.com/api/v1/search",
            params={"query": _short_keywords(query, 3), "tags": "story", "hitsPerPage": limit},
            timeout=8,
        )
        if r.status_code != 200:
            return []
        return [
            {
                "source": "hackernews",
                "title": _clean_text(h.get("title")),
                "url": h.get("url") or f"https://news.ycombinator.com/item?id={h.get('objectID','')}",
                "snippet": f"Points: {h.get('points', 0)} | Comments: {h.get('num_comments', 0)}",
                "date": h.get("created_at", ""),
            }
            for h in (r.json().get("hits") or [])[:limit]
        ]
    except Exception:
        return []


def scrape_duckduckgo_instant(query: str) -> List[Dict[str, Any]]:
    try:
        r = httpx.get(
            "https://api.duckduckgo.com/",
            params={"q": _short_keywords(query, 4), "format": "json", "no_html": 1, "skip_disambig": 1},
            headers={"User-Agent": BOT_UA},
            timeout=8,
        )
        if r.status_code != 200:
            return []
        d = r.json()
        out = []
        if d.get("AbstractText"):
            out.append({"source": "duckduckgo", "title": d.get("Heading") or query, "url": d.get("AbstractURL", ""), "snippet": _clean_text(d["AbstractText"])[:420], "date": ""})
        return out
    except Exception:
        return []


# ==================== REAL PHOTO & ARCHIVAL VIDEO CLIP SCRAPERS ====================

def _wikimedia_query(gsrsearch: str, limit: int, thumb_w: Optional[int] = 1280) -> Dict[str, Any]:
    params: Dict[str, Any] = {
        "action": "query", "generator": "search", "gsrnamespace": 6,
        "gsrsearch": gsrsearch, "gsrlimit": limit, "prop": "imageinfo",
        "iiprop": "url|mime|size", "format": "json",
    }
    if thumb_w:
        params["iiurlwidth"] = thumb_w
    for attempt in range(2):
        try:
            r = httpx.get("https://commons.wikimedia.org/w/api.php", params=params, headers={"User-Agent": BOT_UA}, timeout=12)
            if r.status_code != 200:
                return {}
            data = r.json()
            err = data.get("error") or {}
            if err.get("code") == "cirrussearch-too-busy-error" and attempt == 0:
                time.sleep(0.8)
                continue
            return data
        except Exception:
            if attempt == 0:
                time.sleep(0.5)
    return {}


def scrape_wikimedia_photos(query: str, limit: int = 8) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for q_try in (_short_keywords(query, 3), _broad_subject_keywords(query)):
        if not q_try:
            continue
        data = _wikimedia_query(q_try, limit, thumb_w=1280)
        for p in ((data.get("query") or {}).get("pages") or {}).values():
            ii = (p.get("imageinfo") or [{}])[0]
            if str(ii.get("mime", "")).lower() not in ("image/jpeg", "image/png", "image/webp"):
                continue
            u = (ii.get("thumburl") or ii.get("url") or "").strip()
            if _is_clean_media_url(u):
                out.append({"source": "wikimedia_commons", "url": u, "title": _clean_text(p.get("title", "")), "media_type": "photo"})
        if len(out) >= 3:
            break
    return out[:limit]


def scrape_wikimedia_videos(query: str, limit: int = 5) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for q_try in (_short_keywords(query, 3), _broad_subject_keywords(query)):
        if not q_try:
            continue
        data = _wikimedia_query(f"{q_try} filetype:video", limit, thumb_w=None)
        for p in ((data.get("query") or {}).get("pages") or {}).values():
            ii = (p.get("imageinfo") or [{}])[0]
            mime = str(ii.get("mime", "")).lower()
            if not mime.startswith("video/"):
                continue
            u = (ii.get("url") or "").strip()
            if _is_clean_media_url(u):
                out.append({"source": "wikimedia_video", "url": u, "title": _clean_text(p.get("title", "")), "mime": mime, "media_type": "video_clip"})
        if out:
            break
    return out[:limit]


def scrape_internet_archive_media(query: str, limit: int = 5) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    clips, photos = [], []
    short_q = _short_keywords(query, 3)
    broad_q = _broad_subject_keywords(query)
    try:
        for q_try in (short_q, broad_q):
            if not q_try:
                continue
            rv = httpx.get(
                "https://archive.org/advancedsearch.php",
                params={"q": f"({q_try}) AND mediatype:(movies)", "fl[]": ["identifier", "title", "date"], "rows": limit, "output": "json"},
                headers={"User-Agent": BOT_UA},
                timeout=12,
            )
            if rv.status_code == 200:
                docs = ((rv.json().get("response") or {}).get("docs") or [])[:limit]
                for doc in docs:
                    ident = doc.get("identifier", "")
                    if ident:
                        clips.append({
                            "source": "internet_archive_video",
                            "identifier": ident,
                            "url": f"https://archive.org/details/{ident}",
                            "thumb_url": f"https://archive.org/services/img/{ident}",
                            "title": _clean_text(doc.get("title", ident)),
                            "date": str(doc.get("date", "")),
                            "media_type": "video_clip",
                        })
                if clips:
                    break
        for q_try in (short_q, broad_q):
            if not q_try:
                continue
            ri = httpx.get(
                "https://archive.org/advancedsearch.php",
                params={"q": f"({q_try}) AND mediatype:(image)", "fl[]": ["identifier", "title", "date"], "rows": limit, "output": "json"},
                headers={"User-Agent": BOT_UA},
                timeout=12,
            )
            if ri.status_code == 200:
                for doc in ((ri.json().get("response") or {}).get("docs") or [])[:limit]:
                    ident = doc.get("identifier", "")
                    if ident:
                        photos.append({
                            "source": "internet_archive_img",
                            "url": f"https://archive.org/services/img/{ident}",
                            "title": _clean_text(doc.get("title", ident)),
                            "date": str(doc.get("date", "")),
                            "media_type": "photo",
                        })
                if photos:
                    break
    except Exception:
        pass
    return clips, photos


def scrape_openverse_photos(query: str, limit: int = 8) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for q_try in (_short_keywords(query, 3), _broad_subject_keywords(query)):
        if not q_try:
            continue
        try:
            r = httpx.get(
                "https://api.openverse.org/v1/images/",
                params={"q": q_try, "page_size": limit},
                headers={"User-Agent": BOT_UA},
                timeout=10,
            )
            if r.status_code == 200:
                for it in (r.json().get("results") or [])[:limit]:
                    u = str(it.get("url") or "").strip()
                    if _is_clean_media_url(u):
                        out.append({"source": f"openverse:{it.get('source','cc')}", "url": u, "title": _clean_text(it.get("title", query)), "media_type": "photo"})
                if len(out) >= 3:
                    break
        except Exception:
            pass
    return out[:limit]


def scrape_loc_archival(query: str, limit: int = 5) -> List[Dict[str, Any]]:
    try:
        r = httpx.get(
            "https://www.loc.gov/photos/",
            params={"q": _broad_subject_keywords(query), "fo": "json", "c": limit},
            headers={"User-Agent": BOT_UA},
            timeout=10,
        )
        if r.status_code != 200:
            return []
        out = []
        for it in (r.json().get("results") or [])[:limit]:
            urls = it.get("image_url") or []
            u = next((x for x in urls if isinstance(x, str) and x.startswith("http")), "")
            if _is_clean_media_url(u):
                out.append({"source": "library_of_congress", "url": u, "title": _clean_text(it.get("title", query)), "media_type": "photo"})
        return out
    except Exception:
        return []


def scrape_nasa_media(query: str, limit: int = 4) -> List[Dict[str, Any]]:
    try:
        r = httpx.get(
            "https://images-api.nasa.gov/search",
            params={"q": _broad_subject_keywords(query), "media_type": "image", "page_size": limit},
            headers={"User-Agent": BOT_UA},
            timeout=8,
        )
        if r.status_code != 200:
            return []
        out = []
        for it in ((r.json().get("collection") or {}).get("items") or [])[:limit]:
            links = it.get("links") or []
            u = next((x.get("href") for x in links if isinstance(x, dict) and x.get("href")), "")
            title = ((it.get("data") or [{}])[0]).get("title", query)
            if _is_clean_media_url(u):
                out.append({"source": "nasa_archive", "url": u, "title": _clean_text(title), "media_type": "photo"})
        return out
    except Exception:
        return []


def _dedup_by_url_removed_unused():
    pass


def harvest_topic_bundle(
    topic: str,
    focus_queries: List[str],
    env: Dict[str, str],
    agent_focus: str = "general",
    niche: str = "",
) -> Dict[str, Any]:
    """Run all 13 cloud-native scrapers in parallel + enrich with og:image & full-text extraction."""
    q_primary = (focus_queries[0] if focus_queries else topic).strip()
    q_secondary = (focus_queries[1] if len(focus_queries) > 1 else topic).strip()
    short_kw = _short_keywords(topic, 4)

    src_cfg = get_niche_source_config(niche=niche, topic=topic)
    inc_domains = src_cfg.get("include_domains") or None
    rss_feeds = src_cfg.get("rss_feeds") or None

    articles: List[Dict[str, Any]] = []
    photos: List[Dict[str, Any]] = []
    clips: List[Dict[str, Any]] = []
    source_counts: Dict[str, int] = {}

    _recent_days = None if is_historical_topic(topic) else 120
    _rss_rec = "" if is_historical_topic(topic) else "when:120d"
    tasks = {
        "tavily": lambda: scrape_tavily(q_primary, env, max_results=6, days=_recent_days, include_domains=inc_domains),
        "google_news_rss": lambda: scrape_google_news_rss(short_kw, max_results=6, recency=_rss_rec, include_domains=inc_domains, rss_feeds=rss_feeds),
        "gdelt": lambda: scrape_gdelt_news(short_kw, max_results=6),
        "wikipedia": lambda: scrape_wikipedia(short_kw),
        "reddit": lambda: scrape_reddit_public(short_kw, limit=4),
        "hackernews": lambda: scrape_hn_algolia(short_kw, limit=3),
        "duckduckgo": lambda: scrape_duckduckgo_instant(short_kw),
        "wikimedia_photos": lambda: scrape_wikimedia_photos(short_kw, limit=8),
        "wikimedia_videos": lambda: scrape_wikimedia_videos(short_kw, limit=4),
        "internet_archive": lambda: scrape_internet_archive_media(short_kw, limit=5),
        "openverse": lambda: scrape_openverse_photos(q_secondary, limit=8),
        "loc": lambda: scrape_loc_archival(short_kw, limit=4),
        "nasa": lambda: scrape_nasa_media(short_kw, limit=3),
    }

    with ThreadPoolExecutor(max_workers=10) as pool:
        futs = {pool.submit(fn): name for name, fn in tasks.items()}
        for fut in as_completed(futs):
            name = futs[fut]
            try:
                res = fut.result()
                if name == "tavily":
                    articles.extend(res["articles"])
                    photos.extend(res["images"])
                    source_counts[name] = len(res["articles"]) + len(res["images"])
                elif name in ("gdelt", "wikipedia"):
                    a, p = res
                    articles.extend(a)
                    photos.extend(p)
                    source_counts[name] = len(a) + len(p)
                elif name == "internet_archive":
                    c, p = res
                    clips.extend(c)
                    photos.extend(p)
                    source_counts[name] = len(c) + len(p)
                elif name == "wikimedia_videos":
                    clips.extend(res)
                    source_counts[name] = len(res)
                elif name in ("wikimedia_photos", "openverse", "loc", "nasa"):
                    photos.extend(res)
                    source_counts[name] = len(res)
                else:
                    articles.extend(res)
                    source_counts[name] = len(res)
            except Exception:
                source_counts[name] = 0

    dedup_arts = _dedup_by_url(articles)[:24]

    # Pull og:image from top 5 non-Google news articles in parallel for authentic editorial photos
    og_targets = [a for a in dedup_arts if a.get("source") in ("tavily", "gdelt_news") and "news.google.com" not in a.get("url", "")][:5]
    if og_targets:
        with ThreadPoolExecutor(max_workers=5) as pool:
            og_futs = [pool.submit(extract_og_image, a["url"], a.get("title", "")) for a in og_targets]
            og_hits = 0
            for fut in as_completed(og_futs):
                im = fut.result()
                if im:
                    photos.insert(0, im)
                    og_hits += 1
            source_counts["og_image_extract"] = og_hits

    # Enrich top 2 articles with full-text body
    for a in og_targets[:2]:
        if len(a.get("snippet", "")) < 450:
            full_txt = fetch_article_fulltext(a["url"], max_chars=750)
            if len(full_txt) > len(a.get("snippet", "")):
                a["snippet"] = full_txt

    return {
        "queries_used": [q_primary, q_secondary, short_kw],
        "niche_key": src_cfg.get("niche_key", ""),
        "include_domains_count": len(src_cfg.get("include_domains") or []),
        "rss_feeds_count": len(src_cfg.get("rss_feeds") or []),
        "excluded_domains_count": len(src_cfg.get("exclude_domains") or []),
        "include_domains": (src_cfg.get("include_domains") or [])[:20],
        "rss_feeds": (src_cfg.get("rss_feeds") or [])[:12],
        "source_counts": source_counts,
        "articles": dedup_arts,
        "photos": _dedup_by_url(photos)[:30],
        "clips": _dedup_by_url(clips)[:12],
    }


def harvest_agent_slice(
    topic: str,
    focus_queries: List[str],
    env: Dict[str, str],
    allowed_scrapers: Tuple[str, ...],
    niche: str = "",
) -> Dict[str, Any]:
    """
    Option A Disjoint Harvester: Executes ONLY the scrapers exclusively owned by ONE agent
    so each of the 13 cloud-native scrapers runs at most ONCE per topic across the boardroom.
    """
    q_primary = (focus_queries[0] if focus_queries else topic).strip()
    q_secondary = (focus_queries[1] if len(focus_queries) > 1 else topic).strip()
    short_kw = _short_keywords(topic, 4)

    src_cfg = get_niche_source_config(niche=niche, topic=topic)
    inc_domains = src_cfg.get("include_domains") or None
    rss_feeds = src_cfg.get("rss_feeds") or None

    articles: List[Dict[str, Any]] = []
    photos: List[Dict[str, Any]] = []
    clips: List[Dict[str, Any]] = []
    source_counts: Dict[str, int] = {}
    scrapers_executed: List[str] = []

    _recent_days = None if is_historical_topic(topic) else 120
    _rss_rec = "" if is_historical_topic(topic) else "when:120d"

    all_tasks = {
        "tavily": lambda: scrape_tavily(q_primary, env, max_results=6, days=_recent_days, include_domains=inc_domains),
        "google_news_rss": lambda: scrape_google_news_rss(short_kw, max_results=6, recency=_rss_rec, include_domains=inc_domains, rss_feeds=rss_feeds),
        "gdelt": lambda: scrape_gdelt_news(short_kw, max_results=6),
        "wikipedia": lambda: scrape_wikipedia(short_kw),
        "reddit": lambda: scrape_reddit_public(short_kw, limit=4),
        "hackernews": lambda: scrape_hn_algolia(short_kw, limit=3),
        "duckduckgo": lambda: scrape_duckduckgo_instant(short_kw),
        "wikimedia_photos": lambda: scrape_wikimedia_photos(short_kw, limit=8),
        "wikimedia_videos": lambda: scrape_wikimedia_videos(short_kw, limit=4),
        "internet_archive": lambda: scrape_internet_archive_media(short_kw, limit=5),
        "openverse": lambda: scrape_openverse_photos(q_secondary, limit=8),
        "loc": lambda: scrape_loc_archival(short_kw, limit=4),
        "nasa": lambda: scrape_nasa_media(short_kw, limit=3),
    }
    tasks = {k: all_tasks[k] for k in allowed_scrapers if k in all_tasks}
    scrapers_executed = list(tasks.keys())

    if tasks:
        with ThreadPoolExecutor(max_workers=min(4, len(tasks))) as pool:
            futs = {pool.submit(fn): name for name, fn in tasks.items()}
            for fut in as_completed(futs):
                name = futs[fut]
                try:
                    res = fut.result()
                    if name == "tavily":
                        articles.extend(res["articles"])
                        photos.extend(res["images"])
                        source_counts[name] = len(res["articles"]) + len(res["images"])
                    elif name in ("gdelt", "wikipedia"):
                        a, p = res
                        articles.extend(a)
                        photos.extend(p)
                        source_counts[name] = len(a) + len(p)
                    elif name == "internet_archive":
                        c, p = res
                        clips.extend(c)
                        photos.extend(p)
                        source_counts[name] = len(c) + len(p)
                    elif name == "wikimedia_videos":
                        clips.extend(res)
                        source_counts[name] = len(res)
                    elif name in ("wikimedia_photos", "openverse", "loc", "nasa"):
                        photos.extend(res)
                        source_counts[name] = len(res)
                    else:
                        articles.extend(res)
                        source_counts[name] = len(res)
                except Exception:
                    source_counts[name] = 0

    dedup_arts = _dedup_by_url(articles)[:18]

    # Run og:image + full-text enrichment ONLY in the breaking-news owner slice (tavily/gdelt)
    if "tavily" in tasks or "gdelt" in tasks:
        og_targets = [
            a for a in dedup_arts
            if a.get("source") in ("tavily", "gdelt_news") and "news.google.com" not in a.get("url", "")
        ][:5]
        if og_targets:
            with ThreadPoolExecutor(max_workers=4) as pool:
                og_futs = [pool.submit(extract_og_image, a["url"], a.get("title", "")) for a in og_targets]
                og_hits = 0
                for fut in as_completed(og_futs):
                    im = fut.result()
                    if im:
                        photos.insert(0, im)
                        og_hits += 1
                source_counts["og_image_extract"] = og_hits
            for a in og_targets[:2]:
                if len(a.get("snippet", "")) < 450:
                    full_txt = fetch_article_fulltext(a["url"], max_chars=750)
                    if len(full_txt) > len(a.get("snippet", "")):
                        a["snippet"] = full_txt

    return {
        "queries_used": [q_primary, q_secondary, short_kw],
        "scrapers_executed": scrapers_executed,
        "niche_key": src_cfg.get("niche_key", ""),
        "include_domains_count": len(src_cfg.get("include_domains") or []),
        "rss_feeds_count": len(src_cfg.get("rss_feeds") or []),
        "excluded_domains_count": len(src_cfg.get("exclude_domains") or []),
        "include_domains": (src_cfg.get("include_domains") or [])[:20],
        "rss_feeds": (src_cfg.get("rss_feeds") or [])[:12],
        "source_counts": source_counts,
        "articles": dedup_arts,
        "photos": _dedup_by_url(photos)[:24],
        "clips": _dedup_by_url(clips)[:10],
    }


def _normalize_media_url_key(url: str) -> str:
    """Strip resize/query params & CDN width prefixes so resized duplicates collapse cleanly."""
    try:
        p = urllib.parse.urlparse(str(url or "").strip())
        host = p.netloc.lower()
        if host.startswith("www."):
            host = host[4:]
        path = re.sub(r"/\d+px-", "/", p.path.lower())
        path = re.sub(r"-\d{3,4}x\d{3,4}(?=\.[a-z]+$)", "", path)
        return f"{host}{path}"
    except Exception:
        return str(url or "").strip().lower()


def _dedup_by_url(items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    seen: Set[str] = set()
    out: List[Dict[str, Any]] = []
    for it in items:
        u = (it.get("url") or "").strip()
        if not u:
            continue
        k = _normalize_media_url_key(u)
        if k not in seen:
            seen.add(k)
            out.append(it)
    return out


def fetch_beat_media_candidates(
    query: str,
    env: Dict[str, str],
    niche: str = "",
    topic: str = "",
) -> Dict[str, List[Dict[str, Any]]]:
    """Targeted per-beat re-scrape so every beat gets its own subject-specific photos & CC-safe clips."""
    q = (query or "").strip()
    if len(q) < 3:
        return {"photos": [], "clips": []}
    src_cfg = get_niche_source_config(niche=niche, topic=topic or q)
    inc_domains = src_cfg.get("include_domains") or None
    photos: List[Dict[str, Any]] = []
    clips: List[Dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=6) as pool:
        f_tv = pool.submit(scrape_tavily, q, env, 4, None, inc_domains)
        f_wm = pool.submit(scrape_wikimedia_photos, q, 6)
        f_wmv = pool.submit(scrape_wikimedia_videos, q, 4)
        f_ov = pool.submit(scrape_openverse_photos, q, 6)
        f_wp = pool.submit(scrape_wikipedia, q)
        f_ia = pool.submit(scrape_internet_archive_media, q, 4)

        tv = f_tv.result()
        photos.extend(tv.get("images") or [])
        for a in (tv.get("articles") or [])[:2]:
            og = extract_og_image(a.get("url", ""), a.get("title", ""))
            if og:
                photos.insert(0, og)
        _, wp_imgs = f_wp.result()
        photos.extend(wp_imgs)
        photos.extend(f_wm.result())
        photos.extend(f_ov.result())
        clips.extend(f_wmv.result())
        ia_c, ia_p = f_ia.result()
        clips.extend(ia_c)
        photos.extend(ia_p)

    return {"photos": _dedup_by_url(photos)[:18], "clips": _dedup_by_url(clips)[:10]}


def _compute_dhash_pair(img: Image.Image) -> Tuple[int, int]:
    """Return (full_64bit_dhash, center_80pct_64bit_dhash) to catch cropped/resized duplicates."""
    def _dh(im_in: Image.Image) -> int:
        g = im_in.convert("L").resize((9, 8), Image.Resampling.LANCZOS)
        px = list(g.get_flattened_data() if hasattr(g, "get_flattened_data") else g.getdata())
        bits = 0
        for r in range(8):
            ro = r * 9
            for c in range(8):
                bits = (bits << 1) | (1 if px[ro + c] > px[ro + c + 1] else 0)
        return bits

    w, h = img.size
    mx, my = int(w * 0.10), int(h * 0.10)
    cropped = img.crop((mx, my, max(mx + 16, w - mx), max(my + 16, h - my)))
    return _dh(img), _dh(cropped)


def download_verified_photo(
    url: str,
    out_jpg: Path,
    used_hashes: Set[str],
    min_side: int = 560,
    used_dhashes: Optional[List[Tuple[int, int]]] = None,
    dhash_threshold: int = 11,
) -> Tuple[bool, str]:
    if not _is_clean_media_url(url):
        return False, "blocked_domain"
    norm_key = _normalize_media_url_key(url)
    if norm_key in used_hashes:
        return False, "duplicate_url_norm"
    try:
        r = httpx.get(url, headers={"User-Agent": _ua_for_url(url)}, follow_redirects=True, timeout=12)
        if r.status_code != 200 or len(r.content) < 12_000:
            return False, f"http_{r.status_code}_small"
        h = hashlib.sha256(r.content).hexdigest()
        if h in used_hashes:
            return False, "duplicate_sha256"
        with Image.open(BytesIO(r.content)) as im:
            im = im.convert("RGB")
            w, h_px = im.size
            if w < min_side or h_px < int(min_side * 0.55):
                return False, f"low_res_{w}x{h_px}"
            full_dh, ctr_dh = _compute_dhash_pair(im)
            if used_dhashes is not None:
                for p_full, p_ctr in used_dhashes:
                    if (full_dh ^ p_full).bit_count() <= dhash_threshold or (ctr_dh ^ p_ctr).bit_count() <= dhash_threshold:
                        return False, "duplicate_dhash"
            out_jpg.parent.mkdir(parents=True, exist_ok=True)
            im.save(out_jpg, "JPEG", quality=92)
            used_hashes.add(h)
            used_hashes.add(norm_key)
            if used_dhashes is not None:
                used_dhashes.append((full_dh, ctr_dh))
            return True, f"ok_{w}x{h_px}"
    except Exception as exc:
        return False, type(exc).__name__


def _resolve_archive_mp4_url(identifier: str) -> Optional[str]:
    try:
        r = httpx.get(f"https://archive.org/metadata/{urllib.parse.quote(identifier)}/files", headers={"User-Agent": BOT_UA}, timeout=10)
        if r.status_code != 200:
            return None
        files = r.json().get("result") or []
        cands = []
        for f in files:
            name = str(f.get("name") or "")
            if name.lower().endswith(".mp4"):
                sz = int(f.get("size") or 0)
                if 200_000 <= sz <= 45_000_000:
                    cands.append((sz, name))
        if not cands:
            return None
        cands.sort(key=lambda x: x[0])
        chosen = cands[0][1]
        return f"https://archive.org/download/{urllib.parse.quote(identifier)}/{urllib.parse.quote(chosen)}"
    except Exception:
        return None


def _find_ffmpeg_bin() -> str:
    import shutil as _sh
    for cand in (_sh.which("ffmpeg"), r"C:\ffmpeg\bin\ffmpeg.exe", r"C:\Program Files\ffmpeg\bin\ffmpeg.exe"):
        if cand and Path(cand).is_file():
            return str(cand)
    return "ffmpeg"


def _validate_clip_mp4(mp4_path: Path, min_height: int = 400) -> Tuple[bool, str, float]:
    """Verify real video stream (>=400p), non-black/non-white mid-frame brightness, and duration."""
    if not mp4_path.is_file() or mp4_path.stat().st_size < 45_000:
        return False, "too_small", 0.0
    ff = _find_ffmpeg_bin()
    ffprobe = ff.replace("ffmpeg.exe", "ffprobe.exe") if ff.lower().endswith("ffmpeg.exe") else (ff.replace("ffmpeg", "ffprobe") if ff != "ffmpeg" else "ffprobe")
    dur = 0.0
    w, h = 0, 0
    try:
        pr = subprocess.run(
            [ffprobe, "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height,duration", "-of", "json", str(mp4_path)],
            capture_output=True, text=True, timeout=8,
        )
        if pr.returncode == 0 and pr.stdout.strip():
            import json as _jj
            st = ((_jj.loads(pr.stdout).get("streams") or [{}])[0])
            w = int(st.get("width") or 0)
            h = int(st.get("height") or 0)
            dur = float(st.get("duration") or 0.0)
            if h < min_height or w < 300:
                return False, f"low_res_{w}x{h}", dur
    except Exception:
        pass
    tmp_kf = mp4_path.with_suffix(".chk.jpg")
    try:
        seek_t = max(0.3, min(2.0, dur * 0.4)) if dur > 0 else 1.0
        if extract_video_keyframe(mp4_path, tmp_kf, seek_sec=seek_t):
            with Image.open(tmp_kf) as im:
                g = im.convert("L").resize((64, 64))
                vals = list(g.get_flattened_data() if hasattr(g, "get_flattened_data") else g.getdata())
                mean_b = sum(vals) / max(1, len(vals))
                if mean_b < 14.0 or mean_b > 246.0:
                    return False, f"bad_brightness_{mean_b:.0f}", dur
        else:
            return False, "no_keyframe", dur
    finally:
        tmp_kf.unlink(missing_ok=True)
    return True, f"ok_{w}x{h}", dur


def _stream_download_limited(url: str, dst: Path, max_bytes: int = 18 * 1024 * 1024, max_sec: float = 18.0, ua: str = "") -> Tuple[bool, str]:
    t0 = time.monotonic()
    got = 0
    try:
        with httpx.Client(follow_redirects=True, timeout=httpx.Timeout(12.0, connect=7.0, read=10.0), headers={"User-Agent": ua or BOT_UA}) as client:
            with client.stream("GET", url) as r:
                if r.status_code != 200:
                    return False, f"http_{r.status_code}"
                cl = int(r.headers.get("content-length") or 0)
                if cl and cl > max_bytes:
                    return False, f"too_large_{cl}"
                with dst.open("wb") as fh:
                    for ck in r.iter_bytes(chunk_size=131072):
                        got += len(ck)
                        if got > max_bytes or (time.monotonic() - t0) > max_sec:
                            return False, "cap_exceeded"
                        fh.write(ck)
        if got < 45_000:
            dst.unlink(missing_ok=True)
            return False, "tiny_file"
        return True, f"ok_{got}"
    except Exception as exc:
        dst.unlink(missing_ok=True)
        return False, type(exc).__name__


def _transcode_silent_h264(src: Path, out_mp4: Path, duration_sec: float = 6.0, seek_sec: float = 1.0) -> bool:
    ff = _find_ffmpeg_bin()
    try:
        r = subprocess.run(
            [
                ff, "-y", "-loglevel", "error",
                "-ss", f"{max(0.0, seek_sec):.1f}", "-t", f"{duration_sec:.1f}",
                "-i", str(src),
                "-an", "-r", "30",
                "-vf", "scale='min(1280,iw)':-2,format=yuv420p",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "22",
                "-movflags", "+faststart",
                str(out_mp4),
            ],
            capture_output=True, text=True, timeout=20,
        )
        return r.returncode == 0 and out_mp4.is_file() and out_mp4.stat().st_size > 45_000
    except Exception:
        out_mp4.unlink(missing_ok=True)
        return False


def _download_yt_cc_clip(query: str, out_mp4: Path, duration_sec: float = 6.0) -> Tuple[bool, str, Dict[str, Any]]:
    """Strictly Creative Commons (CC-BY) / Official Public Agency YouTube clip trimmer via yt-dlp."""
    import json as _jj
    import shutil as _sh
    yt_bin = _sh.which("yt-dlp")
    if not yt_bin:
        return False, "yt_dlp_missing", {}
    q_clean = re.sub(r"[^A-Za-z0-9\s\-]", " ", str(query or "")).strip()
    if len(q_clean) < 3:
        return False, "short_query", {}
    ff = _find_ffmpeg_bin()
    # Public agency/institutional channels whose public releases are safe editorial b-roll
    public_agencies = ("nasa", "isro", "esa", "pib india", "sansad tv", "dd news", "mygov india", "noaa")
    try:
        # Use YouTube's Creative Commons filter URL (sp=EgIwAQ%253D%253D) strictly
        cc_url = f"https://www.youtube.com/results?search_query={urllib.parse.quote_plus(q_clean)}&sp=EgIwAQ%253D%253D"
        mr = subprocess.run(
            [yt_bin, cc_url, "--flat-playlist", "--dump-json", "--playlist-end", "6", "--no-warnings", "--socket-timeout", "8"],
            capture_output=True, text=True, timeout=16,
        )
        cand_urls: List[str] = []
        if mr.returncode == 0 and mr.stdout.strip():
            for ln in mr.stdout.strip().splitlines()[:6]:
                try:
                    info = _jj.loads(ln)
                    vid = info.get("id") or ""
                    if vid:
                        cand_urls.append(f"https://www.youtube.com/watch?v={vid}")
                except Exception:
                    continue
        if not cand_urls:
            return False, "no_cc_results", {}

        for v_url in cand_urls[:3]:
            try:
                ir = subprocess.run(
                    [yt_bin, v_url, "--dump-json", "--skip-download", "--no-warnings", "--socket-timeout", "8"],
                    capture_output=True, text=True, timeout=14,
                )
                if ir.returncode != 0 or not ir.stdout.strip():
                    continue
                meta = _jj.loads(ir.stdout.splitlines()[0])
                lic = str(meta.get("license") or "").strip()
                uploader = str(meta.get("uploader") or meta.get("channel") or "").strip()
                dur = float(meta.get("duration") or 0.0)
                if meta.get("is_live") or dur < 12 or dur > 1200:
                    continue
                is_cc = "creative commons" in lic.lower() or "reuse allowed" in lic.lower()
                is_agency = any(pa in uploader.lower() for pa in public_agencies)
                if not is_cc and not is_agency:
                    continue
                start_s = int(max(6, min(dur * 0.25, dur - duration_sec - 2)))
                end_s = int(min(dur - 1, start_s + duration_sec + 1.5))
                tmp_raw = out_mp4.with_suffix(".ccraw.mp4")
                try:
                    dr = subprocess.run(
                        [
                            yt_bin, v_url,
                            "-f", "bestvideo[height<=720][ext=mp4]/best[height<=720][ext=mp4]/best[height<=720]",
                            "--download-sections", f"*{start_s}-{end_s}",
                            "--force-keyframes-at-cuts",
                            "--max-filesize", "18M",
                            "--ffmpeg-location", str(Path(ff).parent) if Path(ff).is_file() else ff,
                            "--no-playlist", "--no-warnings", "--socket-timeout", "10",
                            "-o", str(tmp_raw),
                        ],
                        capture_output=True, text=True, timeout=20,
                    )
                    actual = tmp_raw
                    if not actual.is_file():
                        hits = list(out_mp4.parent.glob(f"{out_mp4.stem}.ccraw*"))
                        if hits:
                            actual = hits[0]
                    if dr.returncode != 0 or not actual.is_file() or actual.stat().st_size > 18 * 1024 * 1024:
                        continue
                    if _transcode_silent_h264(actual, out_mp4, duration_sec=duration_sec, seek_sec=0.0):
                        ok_v, v_msg, v_dur = _validate_clip_mp4(out_mp4)
                        if ok_v:
                            lic_tag = lic or ("Public Agency" if is_agency else "CC-BY")
                            return True, f"yt_cc:{uploader[:20]}", {
                                "provider": "youtube_cc",
                                "url": v_url,
                                "license": lic_tag,
                                "uploader": uploader,
                                "duration_sec": round(v_dur or duration_sec, 2),
                                "check": v_msg,
                            }
                        out_mp4.unlink(missing_ok=True)
                finally:
                    for fp in out_mp4.parent.glob(f"{out_mp4.stem}.ccraw*"):
                        fp.unlink(missing_ok=True)
            except Exception:
                continue
        return False, "cc_candidates_failed", {}
    except Exception as exc:
        return False, f"yt_cc_err:{type(exc).__name__}", {}


def download_real_video_clip_with_meta(
    query: str,
    out_mp4: Path,
    duration_sec: float = 6.0,
    archive_clips: Optional[List[Dict[str, Any]]] = None,
) -> Tuple[bool, str, Dict[str, Any]]:
    """
    100% Zero-Cost, Copyright-Safe Clip Pipeline (max 18MB, max 20s per clip):
      1. NASA/ESA public domain clips (for space/science queries)
      2. Wikimedia Commons Video API (CC/Public Domain .webm/.ogv/.mp4)
      3. Internet Archive movies (short smart seek, 18MB/20s cap)
      4. yt-dlp strictly Creative Commons (CC-BY) / Official Public Agency releases
    Never downloads copyrighted creator videos or uses Pexels/Pixabay.
    """
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    reject_log: List[str] = []

    # 1. NASA public domain streaming clips (space/rocket/science/earth)
    try:
        from v2_studio.visual_engine import _fetch_nasa_video_clip
        ok_n, _land_n, badge_n = _fetch_nasa_video_clip(query, out_mp4, duration_sec=duration_sec)
        if ok_n:
            ok_v, v_msg, v_dur = _validate_clip_mp4(out_mp4)
            if ok_v:
                return True, f"nasa:{badge_n}", {
                    "provider": "nasa_public_domain",
                    "url": "https://images.nasa.gov/",
                    "license": "Public Domain (NASA)",
                    "duration_sec": round(v_dur or duration_sec, 2),
                    "check": v_msg,
                }
            out_mp4.unlink(missing_ok=True)
            reject_log.append(f"nasa:{v_msg}")
    except Exception as exc:
        reject_log.append(f"nasa:{type(exc).__name__}")

    # 2. Wikimedia Commons Videos (direct CC/PD URLs from harvest or fresh search)
    wm_list = [cl for cl in (archive_clips or []) if cl.get("source") == "wikimedia_video" and cl.get("url")]
    if not wm_list:
        wm_list = scrape_wikimedia_videos(query, limit=4)
    for cl in wm_list[:3]:
        u = str(cl.get("url") or "").strip()
        tmp_wm = out_mp4.with_suffix(".wmraw")
        try:
            ok_dl, dl_msg = _stream_download_limited(u, tmp_wm, max_bytes=18 * 1024 * 1024, max_sec=18.0, ua=BOT_UA)
            if not ok_dl:
                reject_log.append(f"wm:{dl_msg}")
                continue
            if _transcode_silent_h264(tmp_wm, out_mp4, duration_sec=duration_sec, seek_sec=1.5) or _transcode_silent_h264(tmp_wm, out_mp4, duration_sec=duration_sec, seek_sec=0.0):
                ok_v, v_msg, v_dur = _validate_clip_mp4(out_mp4)
                if ok_v:
                    return True, f"wikimedia:{str(cl.get('title',''))[:24]}", {
                        "provider": "wikimedia_commons",
                        "url": u,
                        "license": "CC / Public Domain (Wikimedia Commons)",
                        "title": str(cl.get("title") or ""),
                        "duration_sec": round(v_dur or duration_sec, 2),
                        "check": v_msg,
                    }
                out_mp4.unlink(missing_ok=True)
                reject_log.append(f"wm:{v_msg}")
        finally:
            tmp_wm.unlink(missing_ok=True)

    # 3. Internet Archive movies (smart short seek 3s -> 0s, 20s hard timeout)
    ia_list = [cl for cl in (archive_clips or []) if cl.get("identifier")]
    for cl in ia_list[:3]:
        ident = str(cl.get("identifier") or "").strip()
        mp4_url = _resolve_archive_mp4_url(ident)
        if not mp4_url:
            reject_log.append(f"ia:{ident[:14]}:no_mp4")
            continue
        ff = _find_ffmpeg_bin()
        try:
            for seek_s in (4.0, 0.5):
                r = subprocess.run(
                    [
                        ff, "-y", "-loglevel", "error",
                        "-user_agent", BOT_UA,
                        "-rw_timeout", "10000000",
                        "-ss", f"{seek_s:.1f}", "-t", f"{duration_sec:.1f}",
                        "-i", mp4_url,
                        "-an", "-r", "30",
                        "-vf", "scale='min(1280,iw)':-2,format=yuv420p",
                        "-c:v", "libx264", "-preset", "veryfast", "-crf", "22",
                        "-movflags", "+faststart",
                        str(out_mp4),
                    ],
                    capture_output=True, text=True, timeout=20,
                )
                if r.returncode == 0 and out_mp4.is_file() and out_mp4.stat().st_size <= 18 * 1024 * 1024:
                    ok_v, v_msg, v_dur = _validate_clip_mp4(out_mp4)
                    if ok_v:
                        return True, f"archive_mp4:{ident[:24]}", {
                            "provider": "internet_archive",
                            "url": f"https://archive.org/details/{ident}",
                            "stream_url": mp4_url,
                            "license": "Public Domain / Archive.org",
                            "duration_sec": round(v_dur or duration_sec, 2),
                            "check": v_msg,
                        }
                    out_mp4.unlink(missing_ok=True)
                    reject_log.append(f"ia:{v_msg}")
        except Exception as exc:
            out_mp4.unlink(missing_ok=True)
            reject_log.append(f"ia:{type(exc).__name__}")

    # 4. yt-dlp strictly Creative Commons / Public Agency releases
    ok_cc, cc_msg, cc_meta = _download_yt_cc_clip(query, out_mp4, duration_sec=duration_sec)
    if ok_cc:
        return True, cc_msg, cc_meta
    reject_log.append(f"yt_cc:{cc_msg}")

    return False, ";".join(reject_log[:6]) or "no_clip_found", {"rejected": reject_log[:6]}


def download_real_video_clip(
    query: str,
    out_mp4: Path,
    duration_sec: float = 6.0,
    archive_clips: Optional[List[Dict[str, Any]]] = None,
) -> Tuple[bool, str]:
    """Backwards-compatible wrapper around download_real_video_clip_with_meta."""
    ok, info, _ = download_real_video_clip_with_meta(query, out_mp4, duration_sec=duration_sec, archive_clips=archive_clips)
    return ok, info