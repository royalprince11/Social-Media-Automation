"""
Real News Website Screenshot & Verified Evidence Capturer (V5.2):
- Zero false 403 pre-blocks (never rejects Akamai/Cloudflare news sites before real browsers try!).
- Layer 1: Isolated Headless Chrome / Edge / Remotion chrome-headless-shell.
- Layer 2: Microlink Cloud Chromium Screenshot API (free tier, bypasses local IP/TLS blocks).
- Layer 3: Thum.io instant screenshot fallback.
- Captures crisp 1040px top-of-article screenshots (publisher masthead + headline + lead photo) + favicon.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
import urllib.parse
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import httpx
from PIL import Image

UA = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-IN,en;q=0.9",
}

_PAYWALL_DOMAINS = (
    "bloomberg.com", "wsj.com", "ft.com", "nytimes.com", "economist.com",
    "theinformation.com", "barrons.com", "washingtonpost.com", "businessinsider.com",
)


def find_browser_candidates() -> List[str]:
    found: List[str] = []
    seen = set()

    def _add(p: Optional[str]) -> None:
        if p and Path(p).is_file() and p not in seen:
            seen.add(p)
            found.append(p)

    _add((os.getenv("CHROME_BIN") or os.getenv("CHROMIUM_BIN") or "").strip())

    # 1. System Chrome / Chromium / Edge (best TLS + font rendering for live news sites)
    for name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "chrome", "msedge"):
        _add(shutil.which(name))
    for win_p in (
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    ):
        _add(win_p)

    # 2. Remotion cached chrome-headless-shell
    rem_cache = Path(__file__).resolve().parents[1] / "engines" / "remotion_studio" / "node_modules" / ".remotion"
    if rem_cache.is_dir():
        for pat in ("**/chrome-headless-shell.exe", "**/chrome-headless-shell", "**/chrome.exe", "**/chrome"):
            for cand in rem_cache.glob(pat):
                _add(str(cand))

    return found


def find_browser_bin() -> Optional[str]:
    cands = find_browser_candidates()
    return cands[0] if cands else None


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


def _url_allowed_for_shot(url: str) -> bool:
    if not str(url or "").startswith("http"):
        return False
    dom = clean_domain(url)
    if not dom or any(dom.endswith(pw) for pw in _PAYWALL_DOMAINS):
        return False
    if url.lower().split("?")[0].endswith((".pdf", ".mp4", ".jpg", ".png", ".webp")):
        return False
    return True


def _validate_screenshot_image(png_path: Path) -> bool:
    if not png_path.is_file() or png_path.stat().st_size < 16000:
        return False
    try:
        with Image.open(png_path) as im:
            im = im.convert("RGB")
            w, h = im.size
            if w < 540 or h < 340:
                return False
            small = im.resize((40, 40))
            px = list(small.getdata())
            white_f = sum(1 for (r, g, b) in px if r > 246 and g > 246 and b > 246) / float(len(px))
            black_f = sum(1 for (r, g, b) in px if r < 14 and g < 14 and b < 14) / float(len(px))
            if white_f > 0.86 or black_f > 0.86:
                return False
            crop_h = min(h, int(w * 0.78))
            im = im.crop((0, 0, w, crop_h)).resize((1040, int(1040 * crop_h / w)), Image.Resampling.LANCZOS)
            im.save(png_path, "PNG")
            return True
    except Exception:
        return False


def _capture_via_browser(url: str, out_png: Path) -> Tuple[bool, str]:
    cands = find_browser_candidates()
    for browser in cands[:2]:
        bname = Path(browser).name.lower()
        is_shell = "headless-shell" in bname
        flag_sets = ([],) if is_shell else (["--headless=new"], ["--headless"])
        with tempfile.TemporaryDirectory(prefix="shot_prof_") as prof_dir:
            for extra in flag_sets:
                cmd = [
                    browser,
                    *extra,
                    f"--user-data-dir={prof_dir}",
                    "--no-sandbox",
                    "--disable-gpu",
                    "--disable-dev-shm-usage",
                    "--disable-extensions",
                    "--no-first-run",
                    "--disable-default-apps",
                    "--disable-blink-features=AutomationControlled",
                    "--hide-scrollbars",
                    "--window-size=1200,960",
                    f"--screenshot={out_png}",
                    url,
                ]
                try:
                    subprocess.run(cmd, capture_output=True, timeout=20)
                    if _validate_screenshot_image(out_png):
                        return True, f"browser:{bname}"
                except Exception:
                    pass
                out_png.unlink(missing_ok=True)
    return False, "browser_failed"


def _capture_via_microlink(url: str, out_png: Path) -> Tuple[bool, str]:
    try:
        api_u = (
            "https://api.microlink.io/?url="
            + urllib.parse.quote(url, safe="")
            + "&screenshot=true&viewport.width=1200&viewport.height=900"
        )
        with httpx.Client(timeout=20.0, headers=UA, follow_redirects=True) as client:
            r = client.get(api_u)
            if r.status_code == 200:
                shot_u = ((r.json().get("data") or {}).get("screenshot") or {}).get("url") or ""
                if shot_u.startswith("http"):
                    ir = client.get(shot_u)
                    if ir.status_code == 200 and len(ir.content) > 16000:
                        out_png.parent.mkdir(parents=True, exist_ok=True)
                        out_png.write_bytes(ir.content)
                        if _validate_screenshot_image(out_png):
                            return True, "microlink"
        out_png.unlink(missing_ok=True)
    except Exception:
        out_png.unlink(missing_ok=True)
    return False, "microlink_failed"


def _capture_via_thumio(url: str, out_png: Path) -> Tuple[bool, str]:
    try:
        api_u = f"https://image.thum.io/get/width/1200/crop/900/noanimate/{url}"
        with httpx.Client(timeout=20.0, headers=UA, follow_redirects=True) as client:
            r = client.get(api_u)
        if r.status_code == 200 and "image/" in (r.headers.get("content-type") or "").lower() and len(r.content) > 16000:
            out_png.parent.mkdir(parents=True, exist_ok=True)
            out_png.write_bytes(r.content)
            if _validate_screenshot_image(out_png):
                return True, "thumio"
        out_png.unlink(missing_ok=True)
    except Exception:
        out_png.unlink(missing_ok=True)
    return False, "thumio_failed"


def capture_live_article_screenshot(url: str, out_png: Path) -> Tuple[bool, str]:
    """Capture a real live website screenshot via Browser -> Microlink -> Thum.io."""
    if not _url_allowed_for_shot(url):
        return False, "paywall_or_invalid_url"
    out_png.parent.mkdir(parents=True, exist_ok=True)

    ok, via = _capture_via_browser(url, out_png)
    if ok:
        return True, via

    ok, via = _capture_via_microlink(url, out_png)
    if ok:
        return True, via

    ok, via = _capture_via_thumio(url, out_png)
    if ok:
        return True, via

    return False, "all_layers_failed"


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
    """Return real browser screenshot + real URL, domain, favicon, date & author."""
    art = match_best_article(articles, publisher_hint, caption_text, card_headline)
    url = str((art or {}).get("url") or "").strip()
    dom = clean_domain(url)
    pub = str((art or {}).get("publisher") or publisher_hint or (dom.split(".")[0].title() if dom else "Verified Report")).strip()
    pub_date = str((art or {}).get("published") or "").strip()[:16]
    author = str((art or {}).get("author") or "").strip()[:36]
    fav_rel = fetch_favicon(dom, out_dir, rel_prefix) if dom else ""

    shot_rel = ""
    if allow_live_capture and url:
        try_urls = [url]
        for alt in articles:
            au = str(alt.get("url") or "")
            if au and au not in try_urls and _url_allowed_for_shot(au):
                try_urls.append(au)
                if len(try_urls) >= 2:
                    break
        for idx_u, tu in enumerate(try_urls):
            shot_p = out_dir / f"web_shot_{beat_id:02d}.png"
            ok_s, via = capture_live_article_screenshot(tu, shot_p)
            if ok_s:
                shot_rel = f"{rel_prefix}/{shot_p.name}"
                if idx_u > 0:
                    url = tu
                    dom = clean_domain(tu)
                    fav_rel = fetch_favicon(dom, out_dir, rel_prefix) or fav_rel
                print(f"  [LiveWebShot OK beat {beat_id}] Captured REAL website screenshot via {via} -> {dom}")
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
