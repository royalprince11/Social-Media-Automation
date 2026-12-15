"""
V3 Studio Configuration, .env Loader, Rotating Gemini JSON Client, & Strict Source Policy.
"""
import json
import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse

ROOT_DIR = Path(__file__).resolve().parents[1]
V3_OUTPUT_DIR = ROOT_DIR / "v3_output"

# Low-quality / spam / profile-scrape domains permanently excluded from primary research
BLOCKED_DOMAINS = (
    "millionminer.com", "linkedin.com", "pinterest.com", "quora.com",
    "instagram.com", "facebook.com", "tiktok.com", "reddit.com",
    "x.com", "twitter.com", "medium.com", "blogspot.com", "wordpress.com",
    "247wallst.com", "fool.com", "seekingalpha.com", "bharat.earth",
    "youtube.com", "youtu.be", "dailymotion.com", "shutterstock.com",
)

# Credible Tier-1 global & Indian journalism / institutional domains (score boosted)
TIER1_DOMAINS = (
    "reuters.com", "bloomberg.com", "apnews.com", "bbc.com", "bbc.co.uk",
    "ft.com", "wsj.com", "cnbc.com", "economist.com", "nytimes.com",
    "theguardian.com", "techcrunch.com", "theverge.com", "wired.com",
    "arstechnica.com", "nature.com", "science.org", "nasa.gov", "isro.gov.in",
    "livemint.com", "economictimes.indiatimes.com", "moneycontrol.com",
    "thehindu.com", "indianexpress.com", "ndtv.com", "business-standard.com",
    "pib.gov.in", "rbi.org.in", "imf.org", "worldbank.org", "lowyinstitute.org",
    "sipri.org", "wikipedia.org", "forbes.com", "hbr.org", "mit.edu",
)

GEMINI_TEXT_MODELS = (
    "gemini-2.5-flash",
    "gemini-2.5-flash-lite",
    "gemini-flash-latest",
    "gemini-flash-lite-latest",
)


def load_env_file() -> Dict[str, str]:
    env_p = ROOT_DIR / ".env"
    loaded: Dict[str, str] = {}
    if env_p.is_file():
        for ln in env_p.read_text(encoding="utf-8-sig", errors="ignore").splitlines():
            s = ln.strip()
            if s and not s.startswith("#") and "=" in s:
                k, v = s.split("=", 1)
                k = k.strip()
                v = v.strip().strip('"').strip("'")
                if v:
                    loaded[k] = v
                    os.environ.setdefault(k, v)
    return loaded


def get_gemini_keys() -> List[str]:
    load_env_file()
    pool: List[str] = []
    raw_multi = (os.getenv("GEMINI_API_KEYS") or "").strip()
    if raw_multi:
        for tok in re.split(r"[,;\s]+", raw_multi):
            t = tok.strip()
            if t and t not in pool:
                pool.append(t)
    for k in ("GEMINI_API_KEY", "GEMINI_API_KEY_1", "GEMINI_API_KEY_2", "GEMINI_API_KEY_3", "GEMINI_API_KEY_4"):
        t = (os.getenv(k) or "").strip()
        if t and t not in pool:
            pool.append(t)
    return pool


def extract_domain(url: str) -> str:
    try:
        host = urlparse(url or "").netloc.lower()
        return host[4:] if host.startswith("www.") else host
    except Exception:
        return ""


def score_source_url(url: str) -> int:
    dom = extract_domain(url)
    if not dom:
        return 0
    if any(dom == b or dom.endswith("." + b) for b in BLOCKED_DOMAINS):
        return -100
    if any(dom == t or dom.endswith("." + t) for t in TIER1_DOMAINS):
        return 10
    if dom.endswith((".gov", ".gov.in", ".edu", ".org")):
        return 7
    return 3


def extract_json_payload(text: str) -> Any:
    raw = (text or "").strip()
    m = re.search(r"```(?:json)?\s*([\s\S]*?)```", raw)
    if m:
        raw = m.group(1).strip()
    try:
        return json.loads(raw)
    except Exception:
        pass
    for opener, closer in (("{", "}"), ("[", "]")):
        s = raw.find(opener)
        e = raw.rfind(closer)
        if s >= 0 and e > s:
            try:
                return json.loads(raw[s : e + 1])
            except Exception:
                continue
    raise ValueError(f"Could not parse JSON from LLM output: {raw[:220]}")


def call_gemini_json(
    system_prompt: str,
    user_prompt: str,
    temperature: float = 0.25,
    max_tokens: int = 3200,
    timeout: int = 35,
) -> Tuple[Any, str]:
    """Rotate across available Gemini keys & models to reliably return structured JSON."""
    import httpx

    keys = get_gemini_keys()
    if not keys:
        raise RuntimeError("No GEMINI_API_KEY / GEMINI_API_KEYS found in .env!")

    last_err = ""
    for model in GEMINI_TEXT_MODELS:
        for idx, key in enumerate(keys[:4], 1):
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
            body = {
                "system_instruction": {"parts": [{"text": system_prompt}]},
                "contents": [{"parts": [{"text": user_prompt}]}],
                "generationConfig": {
                    "temperature": temperature,
                    "maxOutputTokens": max_tokens,
                    "responseMimeType": "application/json",
                },
            }
            try:
                r = httpx.post(url, json=body, timeout=timeout)
                if r.status_code == 200:
                    data = r.json()
                    txt = data["candidates"][0]["content"]["parts"][0]["text"]
                    parsed = extract_json_payload(txt)
                    return parsed, f"{model}#k{idx}"
                last_err = f"{model}#k{idx}:HTTP{r.status_code}"
                if r.status_code in (400, 404):
                    break  # Try next model
            except Exception as exc:
                last_err = f"{model}#k{idx}:{str(exc)[:100]}"
                continue
    raise RuntimeError(f"All Gemini keys/models failed ({last_err})")
