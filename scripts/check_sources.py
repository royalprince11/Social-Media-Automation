"""Health-Check & Availability Auditor for Curated Niche Domains & RSS Feeds.

Tests RSS feeds and verified domains across all curated niches in `boardroom_engine/niche_sources.py`
and writes `boardroom_output/source_health_cache.json` so HTTP 403 / paywalled / unreachable sources
are automatically skipped at runtime by `scrapers.py`.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Set, Tuple

import httpx

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from boardroom_engine.niche_sources import (
    DEFAULT_SKIP_DOMAINS,
    NICHE_SOURCES,
    SOURCE_HEALTH_CACHE,
    extract_domain,
)

USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"
PAYWALL_MARKERS = ("subscribe to continue", "subscription required", "paywall", "members only", "sign in to read")


def check_rss_feed(url: str, timeout: float = 5.0) -> Dict[str, Any]:
    t0 = time.time()
    try:
        tx = httpx.Timeout(connect=min(3.5, timeout), read=timeout, write=3.0, pool=3.0)
        with httpx.Client(follow_redirects=True, max_redirects=3, timeout=tx, headers={"User-Agent": USER_AGENT}) as client:
            r = client.get(url)
        status = r.status_code
        latency_ms = int((time.time() - t0) * 1000)
        if status in (401, 402, 403):
            return {"url": url, "kind": "rss", "ok": False, "skip": True, "status": status, "reason": f"http_{status}", "latency_ms": latency_ms}
        if status != 200 or not r.text.strip():
            return {"url": url, "kind": "rss", "ok": False, "skip": status in (404, 410), "status": status, "reason": f"http_{status}", "latency_ms": latency_ms}
        try:
            root = ET.fromstring(r.text)
            items = root.findall(".//item") or root.findall(".//{http://www.w3.org/2005/Atom}entry")
            if len(items) == 0:
                return {"url": url, "kind": "rss", "ok": False, "skip": False, "status": status, "reason": "empty_feed", "latency_ms": latency_ms}
            return {"url": url, "kind": "rss", "ok": True, "skip": False, "status": status, "items": len(items), "reason": "ok", "latency_ms": latency_ms}
        except ET.ParseError:
            return {"url": url, "kind": "rss", "ok": False, "skip": True, "status": status, "reason": "invalid_xml", "latency_ms": latency_ms}
    except Exception as exc:
        return {"url": url, "kind": "rss", "ok": False, "skip": False, "status": 0, "reason": type(exc).__name__, "latency_ms": int((time.time() - t0) * 1000)}


def check_domain_http(domain: str, timeout: float = 4.5) -> Dict[str, Any]:
    dom = extract_domain(domain)
    if dom in DEFAULT_SKIP_DOMAINS:
        return {"domain": dom, "kind": "domain", "ok": False, "skip": True, "status": 403, "reason": "known_paywall", "latency_ms": 0}
    t0 = time.time()
    url = f"https://{dom}/"
    try:
        tx = httpx.Timeout(connect=min(3.0, timeout), read=timeout, write=3.0, pool=3.0)
        chunks: List[bytes] = []
        total_b = 0
        with httpx.Client(follow_redirects=True, max_redirects=3, timeout=tx, headers={"User-Agent": USER_AGENT}) as client:
            with client.stream("GET", url) as r:
                status = r.status_code
                if status in (401, 402, 403):
                    return {"domain": dom, "kind": "domain", "ok": False, "skip": True, "status": status, "reason": f"http_{status}", "latency_ms": int((time.time() - t0) * 1000)}
                for ch in r.iter_bytes():
                    chunks.append(ch)
                    total_b += len(ch)
                    if total_b >= 24576:
                        break
        latency_ms = int((time.time() - t0) * 1000)
        head_txt = b"".join(chunks).decode("utf-8", errors="ignore")
        low_head = head_txt[:6000].lower()
        if any(m in low_head for m in PAYWALL_MARKERS) and total_b < 24576:
            return {"domain": dom, "kind": "domain", "ok": False, "skip": True, "status": status, "reason": "paywall_marker", "latency_ms": latency_ms}
        if 200 <= status < 400:
            return {"domain": dom, "kind": "domain", "ok": True, "skip": False, "status": status, "reason": "ok", "latency_ms": latency_ms}
        return {"domain": dom, "kind": "domain", "ok": False, "skip": False, "status": status, "reason": f"http_{status}", "latency_ms": latency_ms}
    except Exception as exc:
        return {"domain": dom, "kind": "domain", "ok": False, "skip": False, "status": 0, "reason": type(exc).__name__, "latency_ms": int((time.time() - t0) * 1000)}


def run_source_health_audit(
    niches: List[str] | None = None,
    check_domains: bool = True,
    write_cache: bool = True,
    timeout: float = 5.0,
) -> Dict[str, Any]:
    target_keys = niches or list(NICHE_SOURCES.keys())
    unique_feeds: Set[str] = set()
    unique_domains: Set[str] = set()
    for k in target_keys:
        cfg = NICHE_SOURCES.get(k) or {}
        for f in cfg.get("rss_feeds") or []:
            unique_feeds.add(f)
        for d in cfg.get("domains") or []:
            dom = extract_domain(d)
            if dom:
                unique_domains.add(dom)

    rss_results: Dict[str, Dict[str, Any]] = {}
    domain_results: Dict[str, Dict[str, Any]] = {}

    with ThreadPoolExecutor(max_workers=20) as pool:
        rss_futs = {pool.submit(check_rss_feed, u, timeout): u for u in sorted(unique_feeds)}
        dom_futs = {pool.submit(check_domain_http, d, timeout): d for d in (sorted(unique_domains) if check_domains else [])}
        for fut in as_completed(rss_futs):
            u = rss_futs[fut]
            rss_results[u] = fut.result()
        for fut in as_completed(dom_futs):
            d = dom_futs[fut]
            domain_results[d] = fut.result()

    skipped_domains: Set[str] = {extract_domain(d) for d in DEFAULT_SKIP_DOMAINS}
    for d, res in domain_results.items():
        if res.get("skip"):
            skipped_domains.add(d)

    skipped_rss: List[str] = sorted(u for u, res in rss_results.items() if res.get("skip"))

    payload: Dict[str, Any] = {
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "niches_checked": target_keys,
        "rss_total": len(rss_results),
        "rss_ok": sum(1 for r in rss_results.values() if r.get("ok")),
        "domains_total": len(domain_results),
        "domains_ok": sum(1 for r in domain_results.values() if r.get("ok")),
        "skipped_domains": sorted(skipped_domains),
        "skipped_rss": skipped_rss,
        "rss_results": rss_results,
        "domain_results": domain_results,
    }

    if write_cache:
        SOURCE_HEALTH_CACHE.parent.mkdir(parents=True, exist_ok=True)
        SOURCE_HEALTH_CACHE.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    return payload


def main() -> int:
    ap = argparse.ArgumentParser(description="Check availability of curated RSS feeds and domains across niches.")
    ap.add_argument("--niche", action="append", default=None, help="Specific niche key(s) to check (defaults to all)")
    ap.add_argument("--rss-only", action="store_true", help="Skip homepage HTTP checks and test RSS feeds only")
    ap.add_argument("--no-cache", action="store_true", help="Do not write boardroom_output/source_health_cache.json")
    ap.add_argument("--timeout", type=float, default=7.0, help="HTTP timeout per check in seconds")
    args = ap.parse_args()

    res = run_source_health_audit(
        niches=args.niche,
        check_domains=not args.rss_only,
        write_cache=not args.no_cache,
        timeout=args.timeout,
    )
    print(f"[CHECK_SOURCES] Niches: {len(res['niches_checked'])} | RSS OK: {res['rss_ok']}/{res['rss_total']} | Domains OK: {res['domains_ok']}/{res['domains_total']}", flush=True)
    for u, r in sorted(res["rss_results"].items()):
        tag = "OK  " if r["ok"] else ("SKIP" if r["skip"] else "WARN")
        print(f"  RSS  [{tag}] {r['status']:>3} {r['reason']:14s} {u}", flush=True)
    for d, r in sorted(res["domain_results"].items()):
        tag = "OK  " if r["ok"] else ("SKIP" if r["skip"] else "WARN")
        print(f"  DOM  [{tag}] {r['status']:>3} {r['reason']:14s} {d}", flush=True)
    if res["skipped_domains"] or res["skipped_rss"]:
        print(f"  Auto-skipped domains ({len(res['skipped_domains'])}): {', '.join(res['skipped_domains'])}", flush=True)
        print(f"  Auto-skipped RSS feeds ({len(res['skipped_rss'])}): {len(res['skipped_rss'])}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
