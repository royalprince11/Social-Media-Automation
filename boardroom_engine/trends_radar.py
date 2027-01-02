"""Indian Live Trends Radar — Connects existing SQLite/YouTube RSS radar + live India RSS into Boardroom."""
from __future__ import annotations

import json
import re
import sqlite3
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple
from urllib.parse import quote_plus

import httpx

from .niche_sources import NICHE_SOURCES, extract_domain, get_skipped_rss, infer_niche_key

ROOT_DIR = Path(__file__).resolve().parent.parent
BRAIN_DB = ROOT_DIR / "brain_data" / "brain_memory.db"
HOURLY_CACHE = ROOT_DIR / "data" / "hourly_trends_cache.json"
BOARDROOM_OUT = ROOT_DIR / "boardroom_output"

UA = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Accept-Language": "en-IN,en;q=0.9",
}
YT_NS = {
    "atom": "http://www.w3.org/2005/Atom",
    "yt": "http://www.youtube.com/xml/schemas/2015",
    "media": "http://search.yahoo.com/mrss/",
}

_INDIA_BOOST_RE = re.compile(
    r"\b(india|indian|bharat|delhi|mumbai|bengaluru|bangalore|chennai|kolkata|hyderabad|pune|ahmedabad|gujarat|up|"
    r"maharashtra|bihar|bengal|kerala|rajasthan|tamil nadu|karnataka|rbi|sebi|isro|drdo|upi|gst|nifty|sensex|"
    r"bse|nse|rupee|crore|lakh|modi|parliament|lok sabha|rajya sabha|supreme court|ipl|bcci|kohli|rohit|bumrah|"
    r"tata|reliance|infosys|tcs|swiggy|zomato|zepto|flipkart|air india|indigo|vande bharat|railways|aadhaar|"
    r"epfo|npci|dgca|trai|meity|pmo|nirmala|sitharaman|jai shankar|jaishankar|iit|iim|chandrayaan|gaganyaan)\b|₹",
    re.I,
)
_NOISE_TITLE_RE = re.compile(
    r"\b(horoscope|zodiac|rashifal|live blog|live updates|quiz|crossword|weather today|gold rate today|"
    r"silver rate today|petrol price today|diesel price today|sensex today live|nifty today live|"
    r"watch live|highlights:|full match|dream11|fantasy team|promo|teaser|trailer|"
    r"commentary|scorecard|live score|ball[- ]by[- ]ball|playing xi|playing 11|pitch report|"
    r"match prediction|auction price|points table|where to watch|live streaming|head to head)\b",
    re.I,
)
_AD_SPONSORED_RE = re.compile(
    r"\b(sponsored|advertisement|advertorial|paid partnership|partner content|promoted post|"
    r"brand post|press release|pr wire|affiliate|promo code|discount code|coupon code|use code|"
    r"giveaway|limited[- ]time offer|helps us grow|helps you grow|our ideas into|buy now|shop now|"
    r"order now|sign up free|book a demo|start free trial|get started today|learn more at|"
    r"click the link|link in bio|download now|upgrade now|save up to|flat \d+% off|lowest price|"
    r"best price|unleash your|power your|reimagine your|elevate your|transform your business|"
    r"next level|built for pros|made for creators|designed to help you|introducing the all[- ]new|"
    r"dell pro precision)\b|^\s*the [a-z0-9 ]{2,32} helps (?:us|you|teams|businesses)\b",
    re.I,
)


_NON_INDIA_BILATERAL_RE = re.compile(
    r"\b(?:aus|australia|eng|england|sa|south africa|nz|new zealand|pak|pakistan|sl|sri lanka|"
    r"wi|west indies|ban|bangladesh|zim|zimbabwe|afg|afghanistan|ire|ireland|sco|scotland)"
    r"\s+(?:vs?\.?|v)\s+"
    r"(?:aus|australia|eng|england|sa|south africa|nz|new zealand|pak|pakistan|sl|sri lanka|"
    r"wi|west indies|ban|bangladesh|zim|zimbabwe|afg|afghanistan|ire|ireland|sco|scotland)\b",
    re.I,
)
_GLOBAL_INDIA_IMPACT_RE = re.compile(
    r"\b(world cup|icc|champions trophy|wtc|olympics?|openai|chatgpt|gemini|claude|anthropic|"
    r"nvidia|apple|iphone|google|microsoft|meta|tesla|spacex|nasa|us tariff|trump tariff|fed rate|"
    r"crude oil|brent|opec|dollar|rupee|bitcoin|semiconductor|tsmc|ai launch|gpt[- ]?5|gpt[- ]?4)\b",
    re.I,
)


def score_india_relevance(title: str, source: str = "", is_india_hint: bool = False) -> Tuple[int, str]:
    """Hard India-First Audience Gate (0-10 score; auto-reject < 7)."""
    t = str(title or "").strip()
    if not t or is_ad_or_sponsored(t):
        return 0, "ad_or_empty"
    has_india = bool(_INDIA_BOOST_RE.search(t)) or bool(re.search(r"\b(ind|india|team india|bharat|bcci|ipl)\b", t, re.I))
    # Hard reject non-India bilateral sports (e.g., AUS v ENG, SA v NZ regular series)
    if _NON_INDIA_BILATERAL_RE.search(t) and not has_india:
        if not re.search(r"\b(world cup|icc knockout|final|semi[- ]?final|wtc|champions trophy)\b", t, re.I):
            return 2, "non_india_bilateral_sport"
    if has_india:
        return 10, "india_direct"
    if _GLOBAL_INDIA_IMPACT_RE.search(t):
        return 8, "global_mega_event_india_impact"
    src_low = str(source or "").lower()
    if is_india_hint and ("google_news_in" in src_low or "yt_india" in src_low):
        if re.search(r"\b(senate|governor|nfl|nba|mlb|nhl|afl|nrl|premier league|la liga|bundesliga|uk parliament|brexit|mayor of)\b", t, re.I):
            return 3, "foreign_domestic_no_india_angle"
        return 7, "india_trending_feed"
    return 4, "no_india_angle"


def is_ad_or_sponsored(text: str) -> bool:
    """Block promotional taglines, ads, sponsored posts, and first-person brand copy."""
    t = str(text or "").strip()
    if not t:
        return True
    if _AD_SPONSORED_RE.search(t):
        return True
    if re.search(r"\b(we help|helps us|our mission|our vision|our product|our brand)\b", t, re.I):
        return True
    return False
_LOW_VIRAL_LOCAL_RE = re.compile(
    r"\b(water supply disruption|power cut|power outage|traffic advisory|passes away at|dies at \d+|"
    r"cremation|funeral|obituary|shares in focus|bonus issue|stock to watch|stocks to buy|price target|"
    r"brokerage view|buy or sell|q[1-4] results|dividend record date|dividend|buyback|stock split|general manager|zonal office|"
    r"felicitated|inaugurates workshop|awareness camp)\b",
    re.I,
)
_HIGH_VIRAL_SHORTS_RE = re.compile(
    r"\b(isro|drdo|coast guard|indian navy|air force|missile|warship|patrol vessel|submarine|satellite|"
    r"rocket|indigenous|commissioned|commissions|supreme court|parliament|rbi|sebi|upi|scam|fraud|arrest|"
    r"verdict|ai|chip|semiconductor|quantum|record|historic|first-ever|ban|probe|rescue|mystery|bullet train|"
    r"vande bharat|tariff|sanction|cyber|hack|breach|crash|space|chandrayaan|gaganyaan|defence|defense|radar)\b",
    re.I,
)
_BAD_PAST_TOPICS = (
    "quantum computer", "quantum computing", "bitcoin crashes below", "theranos", "james webb", "rbi repo rate latest update december",
    "raniganj 1989", "1983 cricket world cup",
)


def _slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", str(text or "").lower()).strip("-")[:36]


def _token_set(text: str) -> Set[str]:
    stop = {"the", "and", "for", "with", "from", "that", "this", "how", "why", "what", "who", "india", "indian", "new", "latest", "news", "says", "over", "after", "into", "amid", "will", "has", "have", "are", "was"}
    return {w for w in re.findall(r"[a-z0-9]{3,}", str(text or "").lower()) if w not in stop}


def _collect_existing_topics() -> Tuple[Set[str], List[Set[str]]]:
    slugs: Set[str] = set()
    token_lists: List[Set[str]] = []
    if BOARDROOM_OUT.is_dir():
        for d in BOARDROOM_OUT.glob("ed_*"):
            if not d.is_dir():
                continue
            parts = d.name.split("_", 3)
            if len(parts) >= 4:
                slugs.add(parts[3])
            bp = d / "audit_bundle.json"
            if bp.is_file():
                try:
                    t = str(json.loads(bp.read_text(encoding="utf-8")).get("topic") or "")
                    if t:
                        slugs.add(_slugify(t))
                        token_lists.append(_token_set(t))
                except Exception:
                    pass
    # [PATCH] supabase_queue_dedup
    try:
        import os
        _sb_url = os.environ.get('SUPABASE_URL', '').strip().rstrip('/')
        _sb_key = (os.environ.get('SUPABASE_SERVICE_ROLE_KEY', '') or os.environ.get('SUPABASE_KEY', '')).strip()
        if not (_sb_url and _sb_key) and (ROOT_DIR / '.env').is_file():
            for _ln in (ROOT_DIR / '.env').read_text(encoding='utf-8', errors='ignore').splitlines():
                _s = _ln.strip()
                if _s and not _s.startswith('#') and '=' in _s:
                    _k, _v = _s.split('=', 1)
                    _k, _v = _k.strip(), _v.strip().strip('"').strip("'")
                    if _k == 'SUPABASE_URL' and not _sb_url:
                        _sb_url = _v.rstrip('/')
                    elif _k in ('SUPABASE_SERVICE_ROLE_KEY', 'SUPABASE_KEY') and not _sb_key:
                        _sb_key = _v
        if _sb_url and _sb_key:
            _res = httpx.get(
                f'{_sb_url}/rest/v1/episode_queue?select=topic,topic_slug,status&order=id.desc&limit=100',
                headers={'apikey': _sb_key, 'Authorization': f'Bearer {_sb_key}'},
                timeout=6.0,
            )
            if _res.status_code == 200:
                for _row in _res.json():
                    if str(_row.get('status') or '').lower() == 'failed':
                        continue
                    _sl = str(_row.get('topic_slug') or '').strip()
                    _tp = str(_row.get('topic') or '').strip()
                    if _sl:
                        slugs.add(_sl[:36])
                    if _tp:
                        slugs.add(_slugify(_tp))
                        token_lists.append(_token_set(_tp))
    except Exception:
        pass
    for bt in _BAD_PAST_TOPICS:
        token_lists.append(_token_set(bt))
    return slugs, token_lists


def _is_duplicate_topic(title: str, existing_slugs: Set[str], existing_tokens: List[Set[str]]) -> bool:
    sl = _slugify(title)
    if not sl:
        return True
    if sl in existing_slugs:
        return True
    for es in existing_slugs:
        if len(sl) >= 18 and len(es) >= 18 and (sl[:22] == es[:22]):
            return True
    toks = _token_set(title)
    if len(toks) < 2:
        return False
    for prev in existing_tokens:
        if not prev:
            continue
        ov = len(toks & prev) / float(max(1, min(len(toks), len(prev))))
        if ov >= 0.65:
            return True
    return False


def _clean_headline_title(title: str) -> str:
    t = re.sub(r"\s+", " ", str(title or "")).strip()
    t = re.sub(r"\s+[-|–]\s+(?:The Hindu|Indian Express|Livemint|Mint|NDTV|Times of India|Hindustan Times|Economic Times|Moneycontrol|Business Standard|Reuters|BBC|ANI|PTI|India Today|Firstpost|News18|CNBC[- ]TV18|Scroll|WION|ET)\b.*$", "", t, flags=re.I).strip()
    return t.strip(" -–|:")


def _age_hours(ts_str: str) -> float:
    s = str(ts_str or "").strip()
    if not s:
        return 72.0
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return max(0.2, (datetime.now(timezone.utc) - dt).total_seconds() / 3600.0)
    except Exception:
        pass
    try:
        from email.utils import parsedate_to_datetime
        dt = parsedate_to_datetime(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return max(0.2, (datetime.now(timezone.utc) - dt).total_seconds() / 3600.0)
    except Exception:
        return 72.0


def _read_local_brain_trends(max_age_days: float = 10.0) -> List[Dict[str, Any]]:
    items: List[Dict[str, Any]] = []
    if BRAIN_DB.is_file():
        try:
            con = sqlite3.connect(str(BRAIN_DB))
            con.row_factory = sqlite3.Row
            # 1. Watchlist viral outliers (recent high-velocity Indian YouTube ideas)
            rows = con.execute(
                "SELECT title, url, niche, channel_handle, outlier_score, views_per_hour, published_at "
                "FROM viral_outliers ORDER BY published_at DESC LIMIT 60"
            ).fetchall()
            for r in rows:
                age_h = _age_hours(str(r["published_at"] or ""))
                if age_h > max_age_days * 24:
                    continue
                t = _clean_headline_title(str(r["title"] or ""))
                if len(t) >= 22:
                    items.append({
                        "title": t,
                        "url": str(r["url"] or ""),
                        "source": f"brain_yt:{r['channel_handle']}",
                        "niche": str(r["niche"] or ""),
                        "age_hours": round(age_h, 1),
                        "heat": min(10.0, float(r["outlier_score"] or 1.0) * 1.8),
                        "is_india": bool(_INDIA_BOOST_RE.search(t)) or str(r["niche"] or "") in ("breaking_news", "india_geopolitics", "cricket_sports"),
                    })
            # 2. Intel feed
            irows = con.execute(
                "SELECT title, url, niche, region, heat_score, published_at, scraped_at "
                "FROM intel_feed ORDER BY scraped_at DESC LIMIT 60"
            ).fetchall()
            for r in irows:
                age_h = _age_hours(str(r["published_at"] or r["scraped_at"] or ""))
                if age_h > max_age_days * 24:
                    continue
                t = _clean_headline_title(str(r["title"] or ""))
                if len(t) >= 22:
                    items.append({
                        "title": t,
                        "url": str(r["url"] or ""),
                        "source": f"brain_intel:{r['region']}",
                        "niche": str(r["niche"] or ""),
                        "age_hours": round(age_h, 1),
                        "heat": min(10.0, float(r["heat_score"] or 1.0) * 1.5),
                        "is_india": str(r["region"] or "").upper() in ("IN", "INDIA") or bool(_INDIA_BOOST_RE.search(t)),
                    })
            con.close()
        except Exception:
            pass

    if HOURLY_CACHE.is_file():
        try:
            cache = json.loads(HOURLY_CACHE.read_text(encoding="utf-8"))
            c_age = _age_hours(str(cache.get("last_refreshed_iso") or ""))
            if c_age <= min(48.0, max_age_days * 24):  # [PATCH] cap_hourly_cache_48h
                for it in (cache.get("items") or [])[:40]:
                    t = _clean_headline_title(str(it.get("title") or ""))
                    if len(t) >= 22:
                        items.append({
                            "title": t,
                            "url": str(it.get("url") or ""),
                            "source": "hourly_trends_cache",
                            "niche": str(it.get("niche") or ""),
                            "age_hours": round(c_age, 1),
                            "heat": 3.0,
                            "is_india": bool(_INDIA_BOOST_RE.search(t)),
                        })
        except Exception:
            pass
    return items


def _fetch_rss_feed(url: str, source_tag: str, niche_hint: str = "", limit: int = 8) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    try:
        r = httpx.get(url, headers=UA, follow_redirects=True, timeout=8.0)
        if r.status_code != 200 or not r.text.strip():
            return []
        root = ET.fromstring(r.text)
        # YouTube Atom feed
        if "<feed" in r.text[:400]:
            for entry in root.findall("atom:entry", YT_NS)[:limit]:
                title = _clean_headline_title(entry.findtext("atom:title", default="", namespaces=YT_NS))
                pub = entry.findtext("atom:published", default="", namespaces=YT_NS)
                link_el = entry.find("atom:link", YT_NS)
                link = link_el.attrib.get("href", "") if link_el is not None else ""
                stat_el = entry.find("media:group/media:community/media:statistics", YT_NS)
                views = int(stat_el.attrib.get("views", "0")) if stat_el is not None else 0
                if len(title) >= 20:
                    out.append({
                        "title": title,
                        "url": link,
                        "source": source_tag,
                        "niche": niche_hint,
                        "age_hours": round(_age_hours(pub), 1),
                        "heat": min(8.0, views / 25000.0) if views else 2.5,
                        "is_india": bool(_INDIA_BOOST_RE.search(title)) or "india" in source_tag.lower(),
                    })
            return out

        for item in root.findall(".//item")[:limit]:
            raw_t = item.findtext("title", "")
            src_el = item.find("source")
            pub_name = src_el.text.strip() if (src_el is not None and src_el.text) else source_tag
            title = _clean_headline_title(raw_t)
            link = item.findtext("link", "")
            pub = item.findtext("pubDate", "")
            if len(title) >= 22:
                out.append({
                    "title": title,
                    "url": link,
                    "source": source_tag if pub_name == source_tag else f"{source_tag}:{pub_name[:24]}",
                    "niche": niche_hint,
                    "age_hours": round(_age_hours(pub), 1),
                    "heat": 4.2,
                    "is_india": bool(_INDIA_BOOST_RE.search(title)) or "IN" in source_tag or "thehindu" in url or "indianexpress" in url or "livemint" in url,
                })
    except Exception:
        pass
    return out


DEFAULT_REDDIT_SUBREDDITS: Tuple[str, ...] = (
    "Cricket",
    "india",
    "IndianStockMarket",
    "technology",
    "science",
    "worldnews",
)
_REDDIT_NICHE_MAP: Dict[str, str] = {
    "cricket": "cricket_sports",
    "india": "india_stories",
    "indianstockmarket": "finance_business",
    "technology": "tech_ai",
    "science": "science_mystery",
    "worldnews": "india_geopolitics",
}
_SCOUT_UA = {"User-Agent": "NewspaperExclusiveScout/1.0 (+https://github.com/royalprince11/Social-Media-Automation)"}


def parse_google_trends_in_rss(xml_text: str, limit: int = 12) -> List[Dict[str, Any]]:
    """Parse Google Trends India RSS XML (`trends.google.com/trending/rss?geo=IN`). Fail-soft -> []."""
    if not str(xml_text or "").strip():
        return []
    out: List[Dict[str, Any]] = []
    try:
        root = ET.fromstring(xml_text)
        ht_ns = {"ht": "https://trends.google.com/trending/rss"}
        for item in root.findall(".//item")[:max(1, int(limit))]:
            kw = _clean_headline_title(item.findtext("title", "") or "")
            news_t = _clean_headline_title(item.findtext("ht:news_item/ht:news_item_title", "", ht_ns) or "")
            news_u = str(item.findtext("ht:news_item/ht:news_item_url", "", ht_ns) or item.findtext("link", "") or "").strip()
            pub = str(item.findtext("pubDate", "") or "").strip()
            traffic_raw = str(item.findtext("ht:approx_traffic", "", ht_ns) or "").strip()
            nums = re.sub(r"[^\d]", "", traffic_raw)
            traffic = int(nums) if nums else 10000
            title = news_t if len(news_t) >= 24 else kw
            if len(title) < 20:
                continue
            heat = min(10.0, max(3.5, traffic / 100000.0 * 4.0 + 3.0))
            out.append({
                "title": title,
                "url": news_u,
                "source": f"google_trends_IN:{traffic_raw or 'trending'}",
                "niche": infer_niche_key(title, "breaking_news"),
                "age_hours": round(_age_hours(pub), 1),
                "heat": round(heat, 2),
                "is_india": True,
            })
    except Exception:
        return []
    return out


def fetch_google_trends_in(limit: int = 12) -> List[Dict[str, Any]]:
    try:
        r = httpx.get("https://trends.google.com/trending/rss?geo=IN", headers=_SCOUT_UA, follow_redirects=True, timeout=8.0)
        if r.status_code != 200:
            return []
        return parse_google_trends_in_rss(r.text, limit=limit)
    except Exception:
        return []


def parse_reddit_listing_json(payload: Any, subreddit: str, limit: int = 8) -> List[Dict[str, Any]]:
    """Parse Reddit public `.json` listing into trend candidates. Fail-soft -> []."""
    if not isinstance(payload, dict):
        return []
    children = ((payload.get("data") or {}).get("children") or [])
    if not isinstance(children, list):
        return []
    sub_low = str(subreddit or "").strip().lower()
    niche_hint = _REDDIT_NICHE_MAP.get(sub_low, "breaking_news")
    now_ts = datetime.now(timezone.utc).timestamp()
    out: List[Dict[str, Any]] = []
    for ch in children:
        if len(out) >= max(1, int(limit)):
            break
        d = ch.get("data") if isinstance(ch, dict) else None
        if not isinstance(d, dict):
            continue
        if d.get("stickied") or d.get("over_18") or d.get("removed_by_category"):
            continue
        title = _clean_headline_title(str(d.get("title") or ""))
        if len(title) < 22:
            continue
        ups = max(0, int(d.get("ups") or 0))
        cmts = max(0, int(d.get("num_comments") or 0))
        created_utc = float(d.get("created_utc") or now_ts)
        age_h = max(0.2, (now_ts - created_utc) / 3600.0)
        engagement = ups + cmts * 3
        heat = min(10.0, max(2.0, engagement / 400.0))
        perma = str(d.get("permalink") or "").strip()
        url = f"https://www.reddit.com{perma}" if perma.startswith("/") else str(d.get("url") or "")
        out.append({
            "title": title,
            "url": url,
            "source": f"reddit:r/{subreddit}",
            "niche": niche_hint,
            "age_hours": round(age_h, 1),
            "heat": round(heat, 2),
            "is_india": (sub_low in ("cricket", "india", "indianstockmarket")) or bool(_INDIA_BOOST_RE.search(title)),
        })
    return out


def parse_reddit_rss(xml_text: str, subreddit: str, limit: int = 8) -> List[Dict[str, Any]]:
    """Parse Reddit Atom/RSS XML feed (fallback when www.reddit.com `.json` returns 403/429)."""
    if not xml_text or "<" not in xml_text:
        return []
    out: List[Dict[str, Any]] = []
    try:
        root = ET.fromstring(xml_text)
        ns = {"atom": "http://www.w3.org/2005/Atom"}
        entries = root.findall("atom:entry", ns) or root.findall(".//entry") or root.findall(".//item")
        for ent in entries:
            title_el = ent.find("atom:title", ns)
            if title_el is None:
                title_el = ent.find("title")
            link_el = ent.find("atom:link", ns)
            if link_el is None:
                link_el = ent.find("link")
            title = str(title_el.text or "").strip() if title_el is not None else ""
            if len(title) < 18 or title.lower().startswith(("daily ", "weekly ", "monthly ", "megathread")):
                continue
            href = ""
            if link_el is not None:
                href = str(link_el.attrib.get("href") or link_el.text or "").strip()
            out.append({
                "title": title[:160],
                "url": href,
                "source": f"reddit_rss:r/{subreddit}",
                "published_at": "",
                "score": 4.0,
            })
            if len(out) >= limit:
                break
    except Exception:
        return []
    return out


def fetch_reddit_public_trends(
    subreddits: Optional[Tuple[str, ...]] = None,
    limit_per_sub: int = 6,
) -> List[Dict[str, Any]]:
    """Fetch Reddit trends via `.json`, logging HTTP status and falling back fail-soft to `old.reddit.com/.rss`."""
    subs = subreddits or DEFAULT_REDDIT_SUBREDDITS
    rss_ua = {"User-Agent": "NewspaperExclusiveBot/1.0 (+https://github.com/royalprince11/Social-Media-Automation)"}
    out: List[Dict[str, Any]] = []
    for sub in subs:
        lim = max(4, int(limit_per_sub) + 4)
        got_sub = False
        try:
            r = httpx.get(
                f"https://www.reddit.com/r/{sub}/hot.json?limit={lim}",
                headers=_SCOUT_UA,
                follow_redirects=True,
                timeout=8.0,
            )
            if r.status_code == 200:
                parsed = parse_reddit_listing_json(r.json(), sub, limit=limit_per_sub)
                if parsed:
                    out.extend(parsed)
                    got_sub = True
            else:
                print(f"[REDDIT SCOUT] r/{sub} hot.json -> HTTP_{r.status_code} (trying old.reddit RSS fallback)", flush=True)
        except Exception as exc:
            print(f"[REDDIT SCOUT] r/{sub} hot.json error={type(exc).__name__} (trying old.reddit RSS fallback)", flush=True)
        if not got_sub:
            try:
                rr = httpx.get(
                    f"https://old.reddit.com/r/{sub}/hot/.rss?limit={lim}",
                    headers=rss_ua,
                    follow_redirects=True,
                    timeout=8.0,
                )
                if rr.status_code == 200:
                    out.extend(parse_reddit_rss(rr.text, sub, limit=limit_per_sub))
                else:
                    print(f"[REDDIT SCOUT] r/{sub} old.reddit RSS -> HTTP_{rr.status_code}", flush=True)
            except Exception as exc2:
                print(f"[REDDIT SCOUT] r/{sub} old.reddit RSS error={type(exc2).__name__}", flush=True)
    return out


def _get_live_india_yt_feeds(limit_channels: int = 5) -> List[Tuple[str, str, str]]:
    feeds: List[Tuple[str, str, str]] = []
    if BRAIN_DB.is_file():
        try:
            con = sqlite3.connect(str(BRAIN_DB))
            rows = con.execute(
                "SELECT handle, channel_id, niche FROM watchlist_channels "
                "WHERE channel_id != '' ORDER BY median_views DESC LIMIT ?",
                (limit_channels,),
            ).fetchall()
            for handle, cid, niche in rows:
                if cid and str(cid).startswith("UC"):
                    feeds.append((f"https://www.youtube.com/feeds/videos.xml?channel_id={cid}", f"yt_india:{handle}", str(niche or "")))
            con.close()
        except Exception:
            pass
    return feeds


_ROTATION_BUCKETS = (
    "ai_tech",
    "geopolitics",
    "cricket_sports",
    "bollywood_ent",
    "finance_business",
    "breaking_disaster",
    "india_stories",
    "history_culture",
)


def _canonical_niche_bucket(niche: str) -> str:
    n = str(niche or "").strip().lower()
    if n in ("finance_policy", "finance_business", "economy", "markets", "business"):
        return "finance_business"
    if n in ("cricket_sports", "sports_culture", "sports", "cricket"):
        return "cricket_sports"
    if n in ("bollywood_ent", "bollywood", "entertainment", "cinema", "movies"):
        return "bollywood_ent"
    if n in ("india_geopolitics", "geopolitics", "diplomacy", "defense_security", "defense"):
        return "geopolitics"
    if n in ("ai_tech", "tech_ai", "space_science", "science_mystery", "tech", "ai", "science"):
        return "ai_tech"
    if n in ("history_culture", "history_archive", "history_untold", "history", "culture"):
        return "history_culture"
    if n in ("india_stories", "health_medical", "society", "human_interest"):
        return "india_stories"
    return "breaking_disaster"


def get_recent_job_niches(limit: int = 2) -> List[str]:
    """Return last N queued/completed job canonical niche buckets (Supabase first, local fallback)."""
    recent: List[str] = []
    try:
        from .brains import load_env
        from .cloud_sync import _sb_cfg
        env = load_env()
        url, key = _sb_cfg(env)
        if url and key:
            r = httpx.get(
                f"{url}/rest/v1/episode_queue"
                f"?select=niche,status,created_at"
                f"&status=in.(pending,claimed_local,claimed_gh,awaiting_approval,approved,scheduled,published,completed)"
                f"&order=created_at.desc&limit={max(4, limit * 2)}",
                headers={"apikey": key, "Authorization": f"Bearer {key}"},
                timeout=6.0,
            )
            if r.status_code == 200:
                rows = r.json()
                if isinstance(rows, list):
                    for row in rows:
                        if isinstance(row, dict) and row.get("niche"):
                            recent.append(_canonical_niche_bucket(str(row["niche"])))
                            if len(recent) >= limit:
                                return recent
    except Exception:
        pass
    rs_file = ROOT_DIR / "studio_v14" / "recent_styles.json"
    if len(recent) < limit and rs_file.is_file():
        try:
            eps = (json.loads(rs_file.read_text(encoding="utf-8")).get("episodes") or [])
            for ep in eps:
                if isinstance(ep, dict) and ep.get("niche_world"):
                    recent.append(_canonical_niche_bucket(str(ep["niche_world"])))
                    if len(recent) >= limit:
                        break
        except Exception:
            pass
    return recent[:limit]


def apply_niche_diversity_rotation(
    scored: List[Dict[str, Any]],
    recent_niches: Optional[List[str]] = None,
) -> List[Dict[str, Any]]:
    """Penalize repeating the last 2 jobs' niches so auto-picks rotate across all 6 core buckets."""
    rec = [_canonical_niche_bucket(x) for x in (recent_niches or []) if x][:2]
    if not rec or not scored:
        return scored
    same_twice = len(rec) >= 2 and rec[0] == rec[1]
    for it in scored:
        bkt = _canonical_niche_bucket(str(it.get("niche") or ""))
        penalty = 0.0
        if same_twice and bkt == rec[0]:
            penalty = -9.0
        elif bkt == rec[0]:
            penalty = -5.5
        elif len(rec) >= 2 and bkt == rec[1]:
            penalty = -3.0
        elif bkt in _ROTATION_BUCKETS:
            penalty = 2.0
        it["niche_bucket"] = bkt
        it["rotation_delta"] = penalty
        it["score"] = round(float(it.get("score") or 0.0) + penalty, 2)
    return scored


def _load_radar_env() -> Dict[str, str]:
    import os
    out = dict(os.environ)
    ep = ROOT_DIR / ".env"
    if ep.is_file():
        for ln in ep.read_text(encoding="utf-8", errors="ignore").splitlines():
            s = ln.strip()
            if s and not s.startswith("#") and "=" in s:
                k, v = s.split("=", 1)
                k = k.strip()
                if not out.get(k):
                    out[k] = v.strip().strip('"').strip("'")
    return out


def _select_diverse_top(
    items: List[Dict[str, Any]],
    limit: int,
    max_per_bucket: int = 2,
) -> List[Dict[str, Any]]:
    picked: List[Dict[str, Any]] = []
    overflow: List[Dict[str, Any]] = []
    counts: Dict[str, int] = {}
    for it in items:
        bkt = str(it.get("niche_bucket") or _canonical_niche_bucket(str(it.get("niche") or "")))
        if counts.get(bkt, 0) < max_per_bucket:
            picked.append(it)
            counts[bkt] = counts.get(bkt, 0) + 1
            if len(picked) >= limit:
                return picked
        else:
            overflow.append(it)
    for it in overflow:
        if len(picked) >= limit:
            break
        picked.append(it)
    return picked


def _fetch_channel_perf_brief(env: Dict[str, str]) -> str:
    sb_url = str(env.get("SUPABASE_URL") or "").strip().rstrip("/")
    sb_key = str(env.get("SUPABASE_SERVICE_ROLE_KEY") or env.get("SUPABASE_KEY") or "").strip()
    if not (sb_url and sb_key):
        return ""
    try:
        r = httpx.get(
            f"{sb_url}/rest/v1/published_videos?select=title,views,engagement_rate&order=views.desc&limit=10",
            headers={"apikey": sb_key, "Authorization": f"Bearer {sb_key}"},
            timeout=5.0,
        )
        if r.status_code != 200:
            return ""
        rows = r.json() if isinstance(r.json(), list) else []
        if not rows:
            return ""
        top3 = [f"- {str(x.get('title',''))[:65]} ({x.get('views',0)} views, {x.get('engagement_rate',0)}% eng)" for x in rows[:3]]
        return "Past top-performing channel videos (boost similar viewer hooks):\n" + "\n".join(top3) + "\n"
    except Exception:
        return ""


def _ai_rerank_viewer_first(candidates: List[Dict[str, Any]]) -> bool:
    """Rerank shortlist by Indian Shorts/Reels curiosity, debate/POV, and viewer impact (zero-cost Gemini, safe fallback)."""
    if len(candidates) < 2:
        return False
    env = _load_radar_env()
    keys = [k.strip() for k in str(env.get("GEMINI_API_KEYS") or "").split(",") if k.strip()]
    pk = str(env.get("GEMINI_API_KEY") or "").strip()
    if pk and pk not in keys:
        keys.insert(0, pk)
    keys = keys[:3]
    if not keys:
        return False

    perf_brief = _fetch_channel_perf_brief(env)
    cand_lines = "\n".join(
        f'{i}. [{c.get("niche","")}] ({c.get("age_hours",0)}h old) {c.get("title","")}'
        for i, c in enumerate(candidates)
    )
    prompt = (
        "You are the viral growth editor for an Indian Hindi/Hinglish visual explainer channel (Newspaper Exclusive — Facts, AI, Business, Big Tech, Geopolitics, India Stories).\n"
        "Primary goal: what makes an Indian viewer STOP scrolling, watch to the end, and comment — NOT dry academic essays or routine corporate notices.\n"
        f"{perf_brief}"
        "Score each headline 1-10 on viewer_score (curiosity gap + debate/POV potential + direct impact on Indian viewers' money/jobs/tech/daily life).\n"
        "Penalize vague opinion pieces (e.g. 'Why X Must Shape Future') to <= 4. Give crisp hook_angle (<= 10 words, punchy question or tension).\n"
        f"Candidates:\n{cand_lines}\n"
        'Return strict JSON: {"scores":[{"idx":0,"viewer_score":8,"hook_angle":"..."}]}'
    )
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.2, "responseMimeType": "application/json"},
    }
    resp = None
    for model in ("gemini-3.5-flash-lite", "gemini-flash-lite-latest"):
        for k in keys:
            try:
                r = httpx.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={k}",
                    json=payload,
                    timeout=14.0,
                )
                if r.status_code == 200:
                    resp = r
                    break
                if r.status_code == 400:
                    break
            except Exception:
                continue
        if resp is not None:
            break
    if resp is None:
        return False
    try:
        raw_txt = "".join(
            p.get("text", "")
            for p in ((resp.json().get("candidates") or [{}])[0].get("content", {}).get("parts") or [])
        )
        parsed = json.loads(raw_txt)
        rows = parsed.get("scores") if isinstance(parsed, dict) else (parsed if isinstance(parsed, list) else [])
        applied = 0
        for row in rows:
            if not isinstance(row, dict):
                continue
            idx = int(row.get("idx", -1))
            if 0 <= idx < len(candidates):
                vs = max(1.0, min(10.0, float(row.get("viewer_score", 5.0))))
                ang = str(row.get("hook_angle") or "").strip()[:90]
                candidates[idx]["viewer_score"] = round(vs, 1)
                if ang:
                    candidates[idx]["hook_angle"] = ang
                candidates[idx]["score"] = round(float(candidates[idx].get("score") or 0.0) + (vs - 5.0) * 1.4, 2)
                applied += 1
        return applied > 0
    except Exception:
        return False


def fetch_indian_trends(
    niche: str = "",
    limit: int = 12,
    print_candidates: bool = True,
    recent_niches: Optional[List[str]] = None,
) -> List[Dict[str, Any]]:
    """Fetch, score, deduplicate, and rank fresh Indian trending topics (100% zero-cost)."""
    existing_slugs, existing_tokens = _collect_existing_topics()
    skipped_rss = get_skipped_rss()
    raw_items: List[Dict[str, Any]] = []

    # 1. Existing local Brain radar (SQLite + hourly cache if fresh)
    raw_items.extend(_read_local_brain_trends(max_age_days=3.0))  # [PATCH] cap_sqlite_3d

    # 2. Live zero-cost India Google News RSS + YouTube India watchlist RSS + niche_sources India RSS
    feed_jobs: List[Tuple[str, str, str]] = [
        ("https://news.google.com/rss?hl=en-IN&gl=IN&ceid=IN:en", "google_news_IN", "breaking_news"),
        (f"https://news.google.com/rss/search?q={quote_plus('India economy OR RBI OR startup OR SEBI OR UPI when:3d')}&hl=en-IN&gl=IN&ceid=IN:en", "google_news_IN_biz", "finance_business"),
        (f"https://news.google.com/rss/search?q={quote_plus('India tech OR AI OR ISRO OR semiconductor when:3d')}&hl=en-IN&gl=IN&ceid=IN:en", "google_news_IN_tech", "tech_ai"),
        (f"https://news.google.com/rss/search?q={quote_plus('India cricket OR IPL OR BCCI OR Team India when:3d')}&hl=en-IN&gl=IN&ceid=IN:en", "google_news_IN_sports", "cricket_sports"),
        (f"https://news.google.com/rss/search?q={quote_plus('India rescue OR railway OR Supreme Court OR disaster OR story when:3d')}&hl=en-IN&gl=IN&ceid=IN:en", "google_news_IN_stories", "india_stories"),
        (f"https://news.google.com/rss/search?q={quote_plus('India defence OR border OR diplomacy OR UN OR global tariff when:3d')}&hl=en-IN&gl=IN&ceid=IN:en", "google_news_IN_geo", "geopolitics"),
        (f"https://news.google.com/rss/search?q={quote_plus('Bollywood OR Hindi film OR OTT India box office when:3d')}&hl=en-IN&gl=IN&ceid=IN:en", "google_news_IN_ent", "bollywood_ent"),
        (f"https://news.google.com/rss/search?q={quote_plus('India history OR heritage OR ASI excavation OR culture when:7d')}&hl=en-IN&gl=IN&ceid=IN:en", "google_news_IN_hist", "history_culture"),
    ]
    if niche and niche != "editorial_real_media":
        nk = infer_niche_key("", niche)
        cfg = NICHE_SOURCES.get(nk) or {}
        q_niche = f"India {cfg.get('label', nk)} when:3d"
        feed_jobs.append((f"https://news.google.com/rss/search?q={quote_plus(q_niche)}&hl=en-IN&gl=IN&ceid=IN:en", f"google_news_IN_{nk}", nk))
        for fu in (cfg.get("rss_feeds") or [])[:3]:
            if fu not in skipped_rss:
                feed_jobs.append((fu, f"niche_rss:{extract_domain(fu)}", nk))
    else:
        for nk in ("breaking_news", "finance_business", "tech_ai", "india_geopolitics"):
            for fu in (NICHE_SOURCES.get(nk, {}).get("rss_feeds") or [])[:1]:
                if fu not in skipped_rss:
                    feed_jobs.append((fu, f"niche_rss:{extract_domain(fu)}", nk))

    feed_jobs.extend(_get_live_india_yt_feeds(limit_channels=5))

    with ThreadPoolExecutor(max_workers=10) as pool:
        futs = [pool.submit(_fetch_rss_feed, u, tag, nh, 8) for u, tag, nh in feed_jobs]
        futs.append(pool.submit(fetch_google_trends_in, 12))
        futs.append(pool.submit(fetch_reddit_public_trends, DEFAULT_REDDIT_SUBREDDITS, 5))
        for fut in as_completed(futs):
            raw_items.extend(fut.result())

    # 3. Clean, prefer English/Hinglish-friendly titles (avoid pure Devanagari-only noise if Latin slug empty), score & dedupe
    scored: List[Dict[str, Any]] = []
    seen_toks: List[Set[str]] = list(existing_tokens)
    seen_titles: Set[str] = set()
    req_niche_key = infer_niche_key("", niche) if (niche and niche not in ("", "editorial_real_media", "all")) else ""

    for it in raw_items:
        title = _clean_headline_title(it.get("title") or "")
        if len(title) < 24 or len(title) > 135:
            continue
        if _NOISE_TITLE_RE.search(title) or is_ad_or_sponsored(title):
            continue
        in_rel_score, in_rel_reason = score_india_relevance(
            title,
            source=str(it.get("source") or ""),
            is_india_hint=bool(it.get("is_india")),
        )
        if in_rel_score < 7:
            continue
        # Ensure topic contains at least 3 ASCII words so downstream English media scrapers & slugs work reliably
        ascii_words = re.findall(r"[A-Za-z]{3,}", title)
        if len(ascii_words) < 3:
            continue
        # Skip questions/clickbait YouTube fragments that are too vague or have heavy hashtag clutter
        if title.count("#") >= 2:
            continue
        if re.search(r"#(shorts?|reels?)\b", title, re.I):  # [PATCH] skip_competitor_shorts
            continue
        if re.search(r"-\s*cricbuzz\s*$", title, re.I) and re.search(r"\b(vs|auction|team|squad|commentary|final|series|stats|profile)\b", title, re.I):
            continue
        low_t = title.lower()
        if low_t in seen_titles:
            continue
        if _is_duplicate_topic(title, existing_slugs, seen_toks):
            continue

        inferred = infer_niche_key(title, str(it.get("niche") or ""))
        if req_niche_key and inferred != req_niche_key:
            continue

        age_h = float(it.get("age_hours") or 72.0)
        freshness = max(0.5, 10.0 - min(9.5, age_h / 18.0))
        india_score = 4.5 if (it.get("is_india") or _INDIA_BOOST_RE.search(title)) else 0.0
        # Reward crisp explainable national/Shorts stories; demote routine local PR, obituaries, & stock tips
        explain_bonus = 2.0 if re.search(r"\b(crore|lakh|billion|million|percent|ban|launch|record|scam|deal|cut|hike|probe|verdict|alert|mission|ai|chip|upi|rbi|isro|sebi)\b|%", title, re.I) else 0.0
        viral_bonus = 3.2 if _HIGH_VIRAL_SHORTS_RE.search(title) else 0.0
        local_penalty = -5.5 if _LOW_VIRAL_LOCAL_RE.search(title) else 0.0
        live_bonus = 1.5 if str(it.get("source") or "").startswith(("google_news_IN", "niche_rss", "yt_india")) else 0.0
        score = round(freshness + india_score + min(3.4, explain_bonus + viral_bonus) + local_penalty + live_bonus + min(4.0, float(it.get("heat") or 0) * 0.4), 2)  # [PATCH] cap_kw_bonus

        it_out = {
            "title": title,
            "url": str(it.get("url") or ""),
            "source": str(it.get("source") or "rss"),
            "niche": inferred,
            "age_hours": round(age_h, 1),
            "is_india": bool(india_score > 0),
            "india_relevance_score": in_rel_score,
            "india_relevance_reason": in_rel_reason,
            "score": score,
        }
        seen_titles.add(low_t)
        seen_toks.append(_token_set(title))
        scored.append(it_out)

    if not req_niche_key:
        rec = recent_niches if recent_niches is not None else get_recent_job_niches(limit=2)
        apply_niche_diversity_rotation(scored, rec)
    scored.sort(key=lambda x: (1 if x["is_india"] else 0, x["score"], -x["age_hours"]), reverse=True)
    # [PATCH] viewer_first_rerank_and_diversity_cap
    if not req_niche_key and len(scored) > 1:
        shortlist = _select_diverse_top(scored, limit=min(12, len(scored)), max_per_bucket=3)
        _ai_rerank_viewer_first(shortlist)
        shortlist.sort(key=lambda x: (1 if x["is_india"] else 0, x["score"], -x["age_hours"]), reverse=True)
        sl_titles = {x["title"] for x in shortlist}
        scored = shortlist + [x for x in scored if x["title"] not in sl_titles]
        top = _select_diverse_top(scored, limit=limit, max_per_bucket=2)
    else:
        if len(scored) > 1:
            shortlist = scored[:min(10, len(scored))]
            _ai_rerank_viewer_first(shortlist)
            shortlist.sort(key=lambda x: (1 if x["is_india"] else 0, x["score"], -x["age_hours"]), reverse=True)
            scored = shortlist + scored[len(shortlist):]
        top = scored[:limit]
    if print_candidates and top:
        print("\n[TRENDS RADAR] Top 5 Fresh Indian Trending Candidates:", flush=True)
        for i, c in enumerate(top[:5]):
            in_tag = "IN" if c["is_india"] else "GL"
            vs = c.get("viewer_score")
            v_tag = f" | v={vs}" if vs is not None else ""
            ang = f" -- [{c['hook_angle']}]" if c.get("hook_angle") else ""
            print(f"  [{i}] ({in_tag} | score={c['score']:4.1f}{v_tag} | {c['age_hours']:4.1f}h | {c['niche']}) {c['title']}{ang}  <{c['source']}>", flush=True)
    return top
