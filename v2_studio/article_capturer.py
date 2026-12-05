"""
Real News Website Screenshot & Verified Evidence Capturer (V5):
- Auto-detects pre-installed Chrome / Edge / Chromium / Remotion Chromium (zero Playwright install needed!).
- Pre-checks target article HTML for paywall/Cloudflare/bot walls so we NEVER screenshot a cookie/captcha screen.
- Captures crisp 1180x960 top-of-article website screenshots (publisher masthead + headline + lead photo).
- Fetches real website favicon & builds clean verified attribution metadata for Remotion's Interactive Browser Frame.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import urllib.parse
from pathlib import Path
from typing import Any, Dict, List, Optional

import httpx
from PIL import Image

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"}

_PAYWALL_DOMAINS = (
    "bloomberg.com", "wsj.com", "ft.com", "nytimes.com", "economist.com",
    "theinformation.com", "barrons.com", "washingtonpost.com", "businessinsider.com",
)


def find_browser_bin() -> Optional[str]:
    env_b = (os.getenv("CHROME_BIN") or os.getenv("CHROMIUM_BIN") or "").strip()
    if env_b and Path(env_b).is_file():
        return env_b
    for name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "chrome", "msedge"):
        hit = shutil.which(name)
        if hit:
            return hit
    # Check standard Windows locations
    for win_p in (
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    ):
        if Path(win_p).is_file():
            return win_p
    # Check Remotion cached headless Chromium
    rem_cache = Path(__file__).resolve().parents[1] / "engines" / "remotion_studio" / "node_modules" / ".remotion"
    if rem_cache.is_dir():
        for pat in ("**/chrome-headless-shell*", "**/chrome", "**/chrome.exe"):
            for cand in rem_cache.glob(pat):
                if cand.is_file() and os.access(str(cand), os.X_OK):
                    return str(cand)
    return None


def clean_domain(url: str) -> str:
    try:
        host = urllib.parse.urlparse(str(url or "")).netloc.lower()
        return re.sub(r"^www\.", "", host)
    except Exception:
        return ""


def fetch_favicon(domain: str, out_dir: Path, rel_prefix: str) -> str:
    dom = clean_domain(f"https://{domain}") if "://" not in domain else clean_domain(domain)
    if not dom:
        return ""
    slug = re.sub(r"[^a-z0-9]+", "_", dom).strip("_")[:32]
    out_p = out_dir / f"fav_{slug}.png"
    if out_p.is_file() and out_p.stat().st_size > 150:
        return f"{rel_prefix}/{out_p.name}"
    try:
        with httpx.Client(timeout=6.0, headers=UA, follow_redirects=True) as client:
            r = client.get(f"https://www.google.com/s2/favicons?domain={urllib.parse.quote(dom)}&sz=64")
        if r.status_code == 200 and len(r.content) > 150:
            out_p.write_bytes(r.content)
            return f"{rel_prefix}/{out_p.name}"
    except Exception:
        pass
    return ""


def _url_is_screenshot_safe(url: str) -> bool:
    dom = clean_domain(url)
    if not dom or any(dom.endswith(pw) for pw in _PAYWALL_DOMAINS):
        return False
    if url.lower().endswith(".pdf"):
        return False
    try:
        with httpx.Client(timeout=7.0, headers=UA, follow_redirects=True) as client:
            r = client.get(url)
        if r.status_code != 200 or "text/html" not in (r.headers.get("content-type") or "").lower():
            return False
        head = r.text[:16000].lower()
        blocked_cues = (
            "just a moment", "cf-browser-verification", "attention required", "access denied",
            "are you a robot", "captcha", "enable javascript and cookies", "subscribe to continue reading",
        )
        if any(bc in head for bc in blocked_cues):
            return False
        return True
    except Exception:
        return False


def _validate_screenshot_image(png_path: Path) -> bool:
    if not png_path.is_file() or png_path.stat().st_size < 25000:
        return False
    try:
        with Image.open(png_path) as im:
            im = im.convert("RGB")
            w, h = im.size
            if w < 600 or h < 400:
                return False
            # Reject mostly blank white/black error pages
            small = im.resize((40, 40))
            px = list(small.getdata())
            white_f = sum(1 for (r, g, b) in px if r > 246 and g > 246 and b > 246) / float(len(px))
            black_f = sum(1 for (r, g, b) in px if r < 14 and g < 14 and b < 14) / float(len(px))
            if white_f > 0.88 or black_f > 0.88:
                return False
            # Crop cleanly to top editorial hero (masthead + headline + lead image) & save crisp JPEG
            crop_h = min(h, int(w * 0.78))
            im = im.crop((0, 0, w, crop_h)).resize((1040, int(1040 * crop_h / w)), Image.Resampling.LANCZOS)
            im.save(png_path, "PNG")
            return True
    except Exception:
        return False


def capture_live_article_screenshot(url: str, out_png: Path) -> bool:
    """Capture a real browser screenshot of a live news article URL via headless Chrome/Edge."""
    browser = find_browser_bin()
    if not browser or not url.startswith("http"):
        return False
    if not _url_is_screenshot_safe(url):
        return False

    out_png.parent.mkdir(parents=True, exist_ok=True)
    for hl_flag in ("--headless=new", "--headless"):
        cmd = [
            browser,
            hl_flag,
            "--no-sandbox",
            "--disable-gpu",
            "--disable-dev-shm-usage",
            "--hide-scrollbars",
            "--window-size=1180,960",
            "--virtual-time-budget=6500",
            f"--screenshot={out_png}",
            url,
        ]
        try:
            r = subprocess.run(cmd, capture_output=True, timeout=18)
            if r.returncode == 0 and _validate_screenshot_image(out_png):
                return True
        except Exception:
            pass
        out_png.unlink(missing_ok=True)
    return False


def match_best_article(
    articles: List[Dict[str, Any]],
    publisher_hint: str = "",
    caption_text: str = "",
    card_headline: str = "",
) -> Optional[Dict[str, Any]]:
    if not articles:
        return None
    pub_low = str(publisher_hint or "").lower().strip()
    query_toks = set(re.findall(r"[a-z0-9]{3,}", f"{publisher_hint} {caption_text} {card_headline}".lower()))
    best_a = None
    best_sc = -1
    for a in articles:
        sc = 0
        apub = str(a.get("publisher") or "").lower()
        adom = clean_domain(str(a.get("url") or ""))
        if pub_low and (pub_low in apub or pub_low.replace(" ", "") in adom):
            sc += 8
        atoks = set(re.findall(r"[a-z0-9]{3,}", f"{a.get('title', '')} {a.get('snippet', '')} {apub}".lower()))
        sc += len(query_toks & atoks)
        if not any(adom.endswith(pw) for pw in _PAYWALL_DOMAINS):
            sc += 2
        if sc > best_sc:
            best_sc = sc
            best_a = a
    return best_a


def resolve_evidence_for_beat(
    articles: List[Dict[str, Any]],
    out_dir: Path,
    rel_prefix: str,
    beat_id: int,
    publisher_hint: str = "",
    caption_text: str = "",
    card_headline: str = "",
    allow_live_capture: bool = True,
) -> Dict[str, Any]:
    """Return real browser screenshot (when site allows) + real URL, domain, favicon, date & author."""
    art = match_best_article(articles, publisher_hint, caption_text, card_headline)
    url = str((art or {}).get("url") or "").strip()
    dom = clean_domain(url)
    pub = str((art or {}).get("publisher") or publisher_hint or (dom.split(".")[0].title() if dom else "Verified Report")).strip()
    pub_date = str((art or {}).get("published") or "").strip()[:16]
    author = str((art or {}).get("author") or "").strip()[:36]
    fav_rel = fetch_favicon(dom, out_dir, rel_prefix) if dom else ""

    shot_rel = ""
    if allow_live_capture and url:
        # Try matched article first, then up to 1 non-paywall backup article if matched is paywalled
        try_urls = [url]
        if any(dom.endswith(pw) for pw in _PAYWALL_DOMAINS):
            for alt in articles:
                au = str(alt.get("url") or "")
                if au and au != url and not any(clean_domain(au).endswith(pw) for pw in _PAYWALL_DOMAINS):
                    try_urls.append(au)
                    break
        for idx_u, tu in enumerate(try_urls):
            shot_p = out_dir / f"web_shot_{beat_id:02d}.png"
            if capture_live_article_screenshot(tu, shot_p):
                shot_rel = f"{rel_prefix}/{shot_p.name}"
                if idx_u > 0:
                    url = tu
                    dom = clean_domain(tu)
                    fav_rel = fetch_favicon(dom, out_dir, rel_prefix) or fav_rel
                print(f"  [LiveWebShot OK beat {beat_id}] Captured REAL website screenshot -> {dom}")
                break

    return {
        "evidence_screenshot_url": shot_rel,
        "article_url": url,
        "article_domain": dom,
        "article_publisher": pub,
        "article_date": pub_date,
        "article_author": author,
        "favicon_url": fav_rel,
    }
