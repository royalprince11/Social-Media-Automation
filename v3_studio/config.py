"""
V3 Studio Configuration, .env Loader, Rotating Gemini JSON Client, & Strict Source Policy.
"""
import json
import os
import re
import time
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


def _call_nvidia_nim_json(
    system_prompt: str,
    user_prompt: str,
    temperature: float = 0.25,
    max_tokens: int = 3600,
    timeout: int = 45,
) -> Tuple[Any, str]:
    import httpx
    load_env_file()
    nv_key = (os.getenv("NVIDIA_API_KEY") or "").strip()
    if not nv_key:
        raise RuntimeError("No NVIDIA_API_KEY available for fallback")
    models = ("meta/llama-3.3-70b-instruct", "qwen/qwen2.5-72b-instruct")
    last_err = ""
    for m in models:
        try:
            r = httpx.post(
                "https://integrate.api.nvidia.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {nv_key}", "Content-Type": "application/json"},
                json={
                    "model": m,
                    "messages": [
                        {"role": "system", "content": system_prompt + "\n\nCRITICAL: Output ONLY valid raw JSON."},
                        {"role": "user", "content": user_prompt},
                    ],
                    "temperature": temperature,
                    "max_tokens": max_tokens,
                },
                timeout=timeout,
            )
            if r.status_code == 200:
                txt = r.json()["choices"][0]["message"]["content"]
                return extract_json_payload(txt), f"nvidia_nim:{m}"
            last_err = f"{m}:HTTP{r.status_code}"
        except Exception as exc:
            last_err = f"{m}:{str(exc)[:100]}"
    raise RuntimeError(f"NVIDIA NIM fallback failed ({last_err})")


def call_gemini_json(
    system_prompt: str,
    user_prompt: str,
    temperature: float = 0.25,
    max_tokens: int = 3200,
    timeout: int = 40,
) -> Tuple[Any, str]:
    """Rotate across Gemini keys/models with 503/429 backoff + automatic NVIDIA NIM fallback."""
    import httpx

    keys = get_gemini_keys()
    models = (
        "gemini-2.5-flash",
        "gemini-2.5-flash-lite",
        "gemini-2.0-flash",
        "gemini-flash-latest",
        "gemini-flash-lite-latest",
    )
    last_err = "no_gemini_keys"

    for attempt in range(2):
        if attempt > 0:
            print("  [V3-LLM] Gemini transient overload (503/429) -> retrying after 3s backoff...")
            time.sleep(3.0)
        for model in models:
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
                        return extract_json_payload(txt), f"{model}#k{idx}"
                    last_err = f"{model}#k{idx}:HTTP{r.status_code}"
                    if r.status_code in (400, 404):
                        break
                    if r.status_code in (500, 502, 503, 504):
                        time.sleep(0.8)
                except Exception as exc:
                    last_err = f"{model}#k{idx}:{str(exc)[:100]}"
                    continue

    # Seamless fallback to NVIDIA NIM if Gemini is completely overloaded
    try:
        print(f"  [V3-LLM] Gemini unavailable ({last_err}) -> switching seamlessly to NVIDIA NIM Llama-3.3-70B...")
        return _call_nvidia_nim_json(system_prompt, user_prompt, temperature=temperature, max_tokens=max_tokens, timeout=timeout + 15)
    except Exception as nv_exc:
        raise RuntimeError(f"All LLM providers failed (Gemini={last_err} | NVIDIA={nv_exc})")
