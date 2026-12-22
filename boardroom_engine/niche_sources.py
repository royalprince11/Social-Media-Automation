"""Verified Zero-Cost Niche Source Directory & Runtime Skip Registry across 14+ Niches."""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple
from urllib.parse import urlparse

ROOT_DIR = Path(__file__).resolve().parent.parent
SOURCE_HEALTH_CACHE = ROOT_DIR / "boardroom_output" / "source_health_cache.json"

# Baseline paywalled / strict-403 domains that routinely block free automated scrapers.
DEFAULT_SKIP_DOMAINS: Tuple[str, ...] = (
    "wsj.com",
    "ft.com",
    "bloomberg.com",
    "economist.com",
    "nytimes.com",
    "washingtonpost.com",
    "barrons.com",
    "telegraph.co.uk",
    "seekingalpha.com",
)

# 14 curated niches with verified Indian + International high-authority domains & free working RSS feeds.
NICHE_SOURCES: Dict[str, Dict[str, Any]] = {
    "tech_ai": {
        "label": "Tech & AI",
        "domains": [
            "techcrunch.com", "arstechnica.com", "theverge.com", "wired.com",
            "technologyreview.com", "inc42.com", "yourstory.com", "medianama.com",
            "livemint.com", "thehindu.com",
        ],
        "rss_feeds": [
            "https://techcrunch.com/feed/",
            "https://feeds.arstechnica.com/arstechnica/index",
            "https://www.theverge.com/rss/index.xml",
            "https://inc42.com/feed/",
            "https://www.livemint.com/rss/technology",
            "https://www.thehindu.com/sci-tech/technology/feeder/default.rss",
        ],
    },
    "space_science": {
        "label": "Space & Science",
        "domains": [
            "nasa.gov", "isro.gov.in", "esa.int", "space.com", "phys.org",
            "sciencedaily.com", "nature.com", "science.org", "thehindu.com", "indianexpress.com",
        ],
        "rss_feeds": [
            "https://www.nasa.gov/rss/dyn/breaking_news.rss",
            "https://www.space.com/feeds/all",
            "https://phys.org/rss-feed/space-news/",
            "https://www.sciencedaily.com/rss/space_time.xml",
            "https://www.thehindu.com/sci-tech/science/feeder/default.rss",
            "https://indianexpress.com/section/technology/science/feed/",
        ],
    },
    "health_medical": {
        "label": "Health, Biology & Brain",
        "domains": [
            "who.int", "nih.gov", "icmr.gov.in", "cdc.gov", "sciencedaily.com",
            "nature.com", "statnews.com", "thehindu.com", "indianexpress.com", "livemint.com",
        ],
        "rss_feeds": [
            "https://www.who.int/rss-feeds/news-english.xml",
            "https://www.sciencedaily.com/rss/health_medicine.xml",
            "https://www.sciencedaily.com/rss/mind_brain.xml",
            "https://www.thehindu.com/sci-tech/health/feeder/default.rss",
            "https://indianexpress.com/section/lifestyle/health/feed/",
        ],
    },
    "finance_business": {
        "label": "Finance, Economy & Markets",
        "domains": [
            "rbi.org.in", "sebi.gov.in", "livemint.com", "economictimes.indiatimes.com",
            "moneycontrol.com", "business-standard.com", "reuters.com", "cnbc.com",
            "bbc.com", "thehindu.com",
        ],
        "rss_feeds": [
            "https://www.livemint.com/rss/markets",
            "https://www.livemint.com/rss/economy",
            "https://economictimes.indiatimes.com/rssfeedstopstories.cms",
            "https://www.business-standard.com/rss/finance-103.rss",
            "https://www.thehindu.com/business/feeder/default.rss",
        ],
    },
    "india_geopolitics": {
        "label": "India & World Geopolitics",
        "domains": [
            "mea.gov.in", "pib.gov.in", "thehindu.com", "indianexpress.com",
            "reuters.com", "apnews.com", "bbc.com", "aljazeera.com", "orfonline.org",
        ],
        "rss_feeds": [
            "https://www.thehindu.com/news/national/feeder/default.rss",
            "https://www.thehindu.com/news/international/feeder/default.rss",
            "https://indianexpress.com/section/india/feed/",
            "https://feeds.bbci.co.uk/news/world/asia/india/rss.xml",
        ],
    },
    "defense_security": {
        "label": "Defense & Aerospace",
        "domains": [
            "pib.gov.in", "mod.gov.in", "thehindu.com", "indianexpress.com",
            "reuters.com", "apnews.com", "defensenews.com", "bbc.com", "orfonline.org",
        ],
        "rss_feeds": [
            "https://www.thehindu.com/news/national/feeder/default.rss",
            "https://www.defensenews.com/arc/outboundfeeds/rss/",
            "https://feeds.bbci.co.uk/news/world/rss.xml",
        ],
    },
    "breaking_news": {
        "label": "Breaking Newsroom",
        "domains": [
            "reuters.com", "apnews.com", "bbc.com", "thehindu.com",
            "indianexpress.com", "ndtv.com", "livemint.com", "pib.gov.in", "aljazeera.com",
        ],
        "rss_feeds": [
            "https://www.thehindu.com/news/feeder/default.rss",
            "https://indianexpress.com/feed/",
            "https://feeds.bbci.co.uk/news/rss.xml",
            "https://feeds.feedburner.com/ndtvnews-top-stories",
        ],
    },
    "cricket_sports": {
        "label": "Cricket & World Sports",
        "domains": [
            "espncricinfo.com", "bcci.tv", "icc-cricket.com", "sportstar.thehindu.com",
            "indianexpress.com", "bbc.com", "reuters.com", "olympics.com", "fifa.com",
        ],
        "rss_feeds": [
            "https://sportstar.thehindu.com/feeder/default.rss",
            "https://www.espncricinfo.com/rss/content/story/feeds/0.xml",
            "https://feeds.bbci.co.uk/sport/rss.xml",
            "https://indianexpress.com/section/sports/feed/",
        ],
    },
    "history_untold": {
        "label": "History & Archival Stories",
        "domains": [
            "en.wikipedia.org", "britannica.com", "loc.gov", "archive.org",
            "unesco.org", "asi.nic.in", "thehindu.com", "indianexpress.com", "scroll.in", "bbc.com",
        ],
        "rss_feeds": [
            "https://www.thehindu.com/society/history-and-culture/feeder/default.rss",
            "https://scroll.in/feed",
            "https://feeds.bbci.co.uk/news/magazine/rss.xml",
        ],
    },
    "crime_investigation": {
        "label": "Crime, Scams & Legal",
        "domains": [
            "livelaw.in", "barandbench.com", "thehindu.com", "indianexpress.com",
            "reuters.com", "apnews.com", "bbc.com", "scroll.in", "ndtv.com",
        ],
        "rss_feeds": [
            "https://www.livelaw.in/top-stories/feed",
            "https://www.thehindu.com/news/national/feeder/default.rss",
            "https://indianexpress.com/section/india/feed/",
        ],
    },
    "climate_environment": {
        "label": "Climate & Earth Science",
        "domains": [
            "unep.org", "noaa.gov", "nasa.gov", "downtoearth.org.in",
            "thehindu.com", "indianexpress.com", "reuters.com", "bbc.com", "sciencedaily.com",
        ],
        "rss_feeds": [
            "https://www.downtoearth.org.in/rss",
            "https://www.thehindu.com/sci-tech/energy-and-environment/feeder/default.rss",
            "https://www.sciencedaily.com/rss/earth_climate.xml",
        ],
    },
    "energy_infra": {
        "label": "Energy, Mobility & Infrastructure",
        "domains": [
            "pib.gov.in", "iea.org", "eia.gov", "livemint.com",
            "economictimes.indiatimes.com", "thehindu.com", "reuters.com", "indianexpress.com",
        ],
        "rss_feeds": [
            "https://www.livemint.com/rss/industry",
            "https://www.thehindu.com/business/Industry/feeder/default.rss",
            "https://economictimes.indiatimes.com/industry/energy/rssfeeds/13358350.cms",
        ],
    },
    "startup_economy": {
        "label": "Startups & Venture Tech",
        "domains": [
            "inc42.com", "yourstory.com", "entrackr.com", "livemint.com",
            "economictimes.indiatimes.com", "techcrunch.com", "reuters.com",
        ],
        "rss_feeds": [
            "https://inc42.com/feed/",
            "https://entrackr.com/feed/",
            "https://www.livemint.com/rss/companies",
            "https://techcrunch.com/category/startups/feed/",
        ],
    },
    "education_careers": {
        "label": "Education, Policy & Careers",
        "domains": [
            "ugc.gov.in", "education.gov.in", "pib.gov.in", "thehindu.com",
            "indianexpress.com", "livemint.com", "bbc.com",
        ],
        "rss_feeds": [
            "https://www.thehindu.com/news/national/feeder/default.rss",
            "https://indianexpress.com/section/education/feed/",
        ],
    },
}

NICHE_ALIASES: Dict[str, str] = {
    "finance_econ": "finance_business",
    "finance": "finance_business",
    "ai_future": "tech_ai",
    "tech_science": "tech_ai",
    "science_mystery": "space_science",
    "space": "space_science",
    "health_brain": "health_medical",
    "health": "health_medical",
    "sports_win": "cricket_sports",
    "sports": "cricket_sports",
    "cricket": "cricket_sports",
    "geopolitics": "india_geopolitics",
    "defense": "defense_security",
    "historical_docu": "history_untold",
    "archival_press": "history_untold",
    "history": "history_untold",
    "crime": "crime_investigation",
    "crime_scam": "crime_investigation",
    "crime_mystery": "crime_investigation",
    "investigative": "crime_investigation",
    "startup_business": "startup_economy",
    "climate_weather": "climate_environment",
    "energy_oil": "energy_infra",
    "transport_infra": "energy_infra",
    "india_story": "india_geopolitics",
}

_TOPIC_NICHE_PATTERNS: Tuple[Tuple[str, re.Pattern[str]], ...] = (
    ("space_science", re.compile(r"\b(space|nasa|isro|rocket|gaganyaan|chandrayaan|mars|moon|galaxy|black hole|james webb|telescope|astronomy|orbit|satellite|asteroid|exoplanet|cosmos)\b", re.I)),
    ("health_medical", re.compile(r"\b(health|brain|sleep|dopamine|neuron|neuroscience|heart|medical|doctor|disease|cancer|dna|diet|fitness|muscle|mental|stress|cortisol|hospital)\b", re.I)),
    ("cricket_sports", re.compile(r"\b(cricket|ipl|bcci|kohli|rohit|dhoni|bumrah|world cup|fifa|champions league|olympics|medal|stadium|tournament|match|goal|wicket|tennis|f1|sports)\b", re.I)),
    ("crime_investigation", re.compile(r"\b(crime|scam|fraud|murder|arrest|heist|cartel|mafia|gangster|prison|trial|court|cbi|forensic|mystery|conspiracy|espionage)\b", re.I)),
    ("defense_security", re.compile(r"\b(missile|fighter jet|rafale|tejas|submarine|navy|air force|army|drdo|radar|nuclear|drone|defense|defence)\b", re.I)),
    ("finance_business", re.compile(r"\b(rbi|repo rate|inflation|stock|nifty|sensex|fed|bank|loan|emi|rupee|dollar|gdp|tax|budget|investment|tariff|economy|market|ipo|crypto|bitcoin|crore|billion)\b", re.I)),
    ("startup_economy", re.compile(r"\b(startup|unicorn|funding|venture capital|founder|saas|valuation|ipo|zepto|zomato|swiggy|flipkart)\b", re.I)),
    ("tech_ai", re.compile(r"\b(ai|artificial intelligence|llm|gpt|gemini|claude|openai|nvidia|gpu|chip|semiconductor|tsmc|apple|iphone|android|software|robot|humanoid|cyber|algorithm)\b", re.I)),
    ("climate_environment", re.compile(r"\b(climate|warming|flood|heatwave|monsoon|cyclone|carbon|glacier|pollution|aqi|renewable)\b", re.I)),
    ("energy_infra", re.compile(r"\b(solar|oil|opec|railway|vande bharat|bullet train|highway|expressway|port|grid|power plant|ev|battery|lithium)\b", re.I)),
    ("history_untold", re.compile(r"\b(history|historical|ancient|empire|mughal|maratha|british|colonial|dynasty|treaty|freedom|rescue|archival|archive|untold|century|18\d\d|19\d\d)\b", re.I)),
    ("india_geopolitics", re.compile(r"\b(india|delhi|china|usa|russia|pakistan|diplomacy|border|sanctions|brics|quad|g20|summit|geopolitics)\b", re.I)),
)


def extract_domain(url_or_domain: str) -> str:
    raw = str(url_or_domain or "").strip().lower()
    if not raw:
        return ""
    if "://" in raw:
        host = urlparse(raw).netloc.lower()
    else:
        host = raw.split("/", 1)[0].lower()
    if host.startswith("www."):
        host = host[4:]
    return host


def load_health_cache(cache_path: Optional[Path] = None) -> Dict[str, Any]:
    path = cache_path or SOURCE_HEALTH_CACHE
    if not path.is_file():
        return {"skipped_domains": list(DEFAULT_SKIP_DOMAINS), "skipped_rss": [], "results": {}}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            return data
    except Exception:
        pass
    return {"skipped_domains": list(DEFAULT_SKIP_DOMAINS), "skipped_rss": [], "results": {}}


def get_skipped_domains(cache_path: Optional[Path] = None) -> Set[str]:
    skipped = {extract_domain(d) for d in DEFAULT_SKIP_DOMAINS if d}
    cache = load_health_cache(cache_path)
    for d in cache.get("skipped_domains") or []:
        dom = extract_domain(d)
        if dom:
            skipped.add(dom)
    return skipped


def get_skipped_rss(cache_path: Optional[Path] = None) -> Set[str]:
    cache = load_health_cache(cache_path)
    return {str(u).strip() for u in (cache.get("skipped_rss") or []) if str(u).strip()}


def infer_niche_key(topic: str = "", niche: str = "") -> str:
    raw_n = str(niche or "").strip().lower()
    if raw_n in NICHE_SOURCES:
        return raw_n
    if raw_n in NICHE_ALIASES:
        return NICHE_ALIASES[raw_n]
    t = str(topic or "").strip()
    if t:
        for key, pat in _TOPIC_NICHE_PATTERNS:
            if pat.search(t):
                return key
    return "breaking_news"


def get_niche_source_config(
    niche: str = "",
    topic: str = "",
    cache_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Return active (non-403/non-paywalled) include_domains + rss_feeds for the niche/topic."""
    key = infer_niche_key(topic=topic, niche=niche)
    cfg = NICHE_SOURCES.get(key) or NICHE_SOURCES["breaking_news"]
    skipped_doms = get_skipped_domains(cache_path)
    skipped_feeds = get_skipped_rss(cache_path)

    include_domains: List[str] = []
    for d in cfg.get("domains") or []:
        dom = extract_domain(d)
        if dom and dom not in skipped_doms and dom not in include_domains:
            include_domains.append(dom)

    rss_feeds: List[str] = []
    for feed in cfg.get("rss_feeds") or []:
        if feed not in skipped_feeds and feed not in rss_feeds:
            rss_feeds.append(feed)

    return {
        "niche_key": key,
        "label": cfg.get("label", key),
        "include_domains": include_domains,
        "rss_feeds": rss_feeds,
        "exclude_domains": sorted(skipped_doms),
    }


def list_all_niches() -> List[str]:
    return list(NICHE_SOURCES.keys())
