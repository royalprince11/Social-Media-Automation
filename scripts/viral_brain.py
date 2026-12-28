"""Social Media Brainist helpers (zero new dependencies: stdlib + httpx only).

Includes:
  1. `score_youtube_outliers(query_or_channel_id, api_key=None)` — same-format Shorts (<=90s)
     outlier detector against channel/query median (`>= 3.0x` breakout flag).
  2. `get_channel_feedback(sb_url, sb_key)` — own-channel feedback weighting comments 4x over likes.
  3. `rerank_topics_for_virality(topics, feedback=None)` — 0-100 scorer favoring Personal Impact (40%),
     Curiosity Gap / Shock (30%), Mass India Appeal (20%), Freshness (10%) with dry-jargon penalty.
  4. `sanitize_public_caption(text)` — strips internal debug blocks/tokens while preserving `$` amounts.

Fail-soft everywhere; NEVER prints or logs secrets/API keys.
"""
from __future__ import annotations

import os
import re
import statistics
from typing import Any, Dict, List, Optional, Tuple

import httpx

YT_API_BASE = "https://www.googleapis.com/youtube/v3"

_DEBUG_SECTION_START_RE = re.compile(
    r"^\s*(?:={3,}\s*VERIFIED\b|VERIFIED SOURCES\s*&\s*ASSET LOG\b|PHOTOS_USED\s*:|ASSET LOG\s*:)",
    re.I,
)
_DEBUG_LINE_RE = re.compile(
    r"^\s*(?:"
    r"={3,}.*|"
    r".*5[\s-]*agent\s+disjoint.*|"
    r".*0\s+duplicate\s+scrapes.*|"
    r"DATE_IST\s*:.*|"
    r"NICHE(?:_WORLD)?\s*:.*|"
    r"Sources?\s*:\s*NICHE\b.*|"
    r"(?:JOB_ID|RUNNER|TOPIC|COMPLIANCE|RENDER_MODE|TEMPLATES_USED|USED_MEDIA_COUNT|VISION_QA|DURATION_SEC|RENDER|BLOCKED|DEADLINE_FALLBACK|MP4_CHECK)\s*:.*|"
    r"VERIFIED SOURCES\s*&\s*ASSET LOG.*"
    r")\s*$",
    re.I,
)
_DEBUG_INLINE_RE = re.compile(
    r"(?:\b5[\s-]*Agent\s+Disjoint[^\n]*|\b0\s+duplicate\s+scrapes[^\n]*|\bDATE_IST\s*:\s*\S+|\bNICHE\s*:\s*[a-z0-9_]+)",
    re.I,
)
_KNOWN_PUBLISHERS: Tuple[Tuple[str, str], ...] = (
    ("indian express", "The Indian Express"),
    ("the hindu", "The Hindu"),
    ("hindustan times", "Hindustan Times"),
    ("times of india", "Times of India"),
    ("economic times", "The Economic Times"),
    ("business standard", "Business Standard"),
    ("financial express", "Financial Express"),
    ("livemint", "Livemint"),
    ("mint", "Mint"),
    ("reuters", "Reuters"),
    ("bloomberg", "Bloomberg"),
    ("ndtv", "NDTV"),
    ("news18", "News18"),
    ("india today", "India Today"),
    ("moneycontrol", "Moneycontrol"),
    ("cnbc", "CNBC-TV18"),
    ("pib", "PIB"),
    ("rbi", "RBI"),
    ("sebi", "SEBI"),
    ("isro", "ISRO"),
    ("bcci", "BCCI"),
    ("ani", "ANI"),
    ("pti", "PTI"),
    ("bbc", "BBC"),
    ("ap news", "AP"),
)


def _extract_clean_sources(raw_lines: List[str]) -> List[str]:
    found: List[str] = []
    seen: set[str] = set()
    blob = "\n".join(raw_lines)
    low = blob.lower()
    for needle, label in _KNOWN_PUBLISHERS:
        if re.search(rf"\b{re.escape(needle)}\b", low) and label.lower() not in seen:
            seen.add(label.lower())
            found.append(label)
    if found:
        return found[:5]

    for ln in raw_lines:
        st = re.sub(r"^\s*(?:verified\s+)?sources?\s*:\s*", "", ln, flags=re.I)
        st = re.sub(r"^\s*[-•*]\s*", "", st).strip()
        if not st or _DEBUG_LINE_RE.match(st) or st.startswith("#"):
            continue
        if re.match(r"^(?:niche|date_ist|job_id|vision_qa|render|runner|compliance)\b", st, re.I):
            continue
        for part in re.split(r"[,|;]", st):
            p = re.sub(r"https?://\S+", "", part).strip(" -–—:.")
            if not p or len(p) < 2 or len(p) > 40 or p.startswith("#"):
                continue
            if re.search(r"\b(?:niche|disjoint|scrapes|duplicate|log|verified|asset|date_ist|agent)\b", p, re.I):
                continue
            pk = p.lower()
            if pk not in seen:
                seen.add(pk)
                found.append(p)
    return found[:5]


def sanitize_public_caption(text: str, *, fallback_sources: Optional[List[str]] = None) -> str:
    """Strip internal research/debug blocks & collapse noisy source dumps; preserve `$` amounts."""
    raw = str(text or "")
    if not raw.strip():
        return ""
    out_lines: List[str] = []
    noisy_src_lines: List[str] = []
    in_debug_block = False
    in_source_block = False

    for line in raw.splitlines():
        st = line.strip()
        if _DEBUG_SECTION_START_RE.match(st):
            in_debug_block = True
            noisy_src_lines.append(st)
            continue
        if in_debug_block:
            if not st and not noisy_src_lines:
                in_debug_block = False
                continue
            if re.match(r"^(?:[A-Za-z0-9_]*#[A-Za-z0-9_]|#|🏷|📸|💬|⏰|🔒|🌐|📱|✅|▶|📝)", st):
                in_debug_block = False
            else:
                noisy_src_lines.append(st)
                continue
        if re.match(r"^\s*(?:verified\s+)?sources?\s*:\s*", st, re.I):
            if re.search(r"\b(?:NICHE|DATE_IST|5[\s-]*Agent|duplicate|JOB_ID|VERIFIED)\b", st, re.I):
                noisy_src_lines.append(st)
                in_source_block = True
                continue
            rest = re.sub(r"^\s*(?:verified\s+)?sources?\s*:\s*", "", st, flags=re.I).strip()
            if not rest:
                in_source_block = True
                continue
            cleaned_src = _extract_clean_sources([rest])
            if cleaned_src:
                noisy_src_lines.append(rest)
            continue
        if in_source_block:
            if not st:
                in_source_block = False
                continue
            if st.startswith("#"):
                in_source_block = False
            else:
                noisy_src_lines.append(st)
                continue
        if _DEBUG_LINE_RE.match(st):
            noisy_src_lines.append(st)
            continue
        cleaned = _DEBUG_INLINE_RE.sub("", line).rstrip()
        if st and not cleaned.strip():
            continue
        out_lines.append(cleaned)

    # Collapse >1 consecutive blank lines
    compact: List[str] = []
    prev_blank = False
    for ln in out_lines:
        is_blank = not ln.strip()
        if is_blank and prev_blank:
            continue
        compact.append(ln)
        prev_blank = is_blank
    while compact and not compact[-1].strip():
        compact.pop()

    src_names = _extract_clean_sources(noisy_src_lines)
    if not src_names and fallback_sources:
        src_names = [str(x).strip() for x in fallback_sources if str(x).strip()][:5]

    if src_names:
        src_line = f"Sources: {', '.join(src_names)}"
        # Insert before pure trailing hashtag line if present
        if compact and compact[-1].strip() and all(tok.startswith("#") for tok in compact[-1].strip().split()):
            tags_tail = compact.pop()
            while compact and not compact[-1].strip():
                compact.pop()
            compact.extend(["", src_line, "", tags_tail])
        else:
            compact.extend(["", src_line])

    return "\n".join(compact).strip()


def _parse_iso8601_duration_sec(dur: str) -> int:
    m = re.fullmatch(r"P(?:\d+D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", str(dur or "").strip(), re.I)
    if not m:
        return 0
    hh = int(m.group(1) or 0)
    mm = int(m.group(2) or 0)
    ss = int(m.group(3) or 0)
    return hh * 3600 + mm * 60 + ss


def score_youtube_outliers(
    query_or_channel_id: str,
    api_key: Optional[str] = None,
    *,
    max_duration_sec: int = 90,
) -> List[Dict[str, Any]]:
    """Same-format YouTube Shorts (<=90s) outlier scorer using official Data API v3 (fail-soft)."""
    key = str(api_key or os.environ.get("YOUTUBE_API_KEY") or "").strip()
    target = str(query_or_channel_id or "").strip()
    if not key or not target:
        return []

    is_channel = bool(re.fullmatch(r"UC[A-Za-z0-9_-]{20,}", target))
    search_params: Dict[str, Any] = {
        "part": "id",
        "type": "video",
        "videoDuration": "short",
        "order": "viewCount",
        "maxResults": 25,
        "regionCode": "IN",
        "key": key,
    }
    if is_channel:
        search_params["channelId"] = target
    else:
        search_params["q"] = target

    try:
        rs = httpx.get(f"{YT_API_BASE}/search", params=search_params, timeout=15.0)
        if rs.status_code != 200:
            return []
        vid_ids = [
            str(((it.get("id") or {}).get("videoId")) or "").strip()
            for it in ((rs.json() or {}).get("items") or [])
            if isinstance(it, dict)
        ]
        vid_ids = [v for v in vid_ids if v][:25]
        if len(vid_ids) < 5:
            return []

        rv = httpx.get(
            f"{YT_API_BASE}/videos",
            params={
                "part": "snippet,contentDetails,statistics",
                "id": ",".join(vid_ids),
                "key": key,
            },
            timeout=15.0,
        )
        if rv.status_code != 200:
            return []
        shorts: List[Dict[str, Any]] = []
        for item in ((rv.json() or {}).get("items") or []):
            if not isinstance(item, dict):
                continue
            dur_s = _parse_iso8601_duration_sec(str((item.get("contentDetails") or {}).get("duration") or ""))
            if dur_s <= 0 or dur_s > max_duration_sec:
                continue
            stats = item.get("statistics") or {}
            snip = item.get("snippet") or {}
            views = int(stats.get("viewCount") or 0)
            likes = int(stats.get("likeCount") or 0)
            comments = int(stats.get("commentCount") or 0)
            shorts.append({
                "video_id": str(item.get("id") or ""),
                "title": str(snip.get("title") or "").strip(),
                "channel_title": str(snip.get("channelTitle") or "").strip(),
                "duration_sec": dur_s,
                "views": views,
                "likes": likes,
                "comments": comments,
            })
        if len(shorts) < 5:
            return []

        med_views = float(statistics.median([s["views"] for s in shorts]))
        denom = max(med_views, 1.0)
        for s in shorts:
            ratio = round(float(s["views"]) / denom, 2)
            s["outlier_score"] = ratio
            s["is_breakout"] = ratio >= 3.0
        shorts.sort(key=lambda x: (x["outlier_score"], x["comments"], x["views"]), reverse=True)
        return shorts
    except Exception:
        return []


def compute_comment_weighted_engagement(views: int, likes: int, comments: int) -> float:
    """Comments weighted 4x over likes: `(comments * 4 + likes) / max(views, 1)`."""
    return (float(comments or 0) * 4.0 + float(likes or 0)) / float(max(int(views or 0), 1))


def get_channel_feedback(
    sb_url: Optional[str] = None,
    sb_key: Optional[str] = None,
    *,
    min_sample: int = 5,
) -> Dict[str, Any]:
    """Read own-channel `published_videos` weighting comments 4x over likes (fail-soft)."""
    url = str(sb_url or os.environ.get("SUPABASE_URL") or "").strip().rstrip("/")
    key = str(
        sb_key
        or os.environ.get("SUPABASE_SERVICE_ROLE_KEY")
        or os.environ.get("SUPABASE_KEY")
        or ""
    ).strip()
    empty = {
        "ok": True,
        "sample_size": 0,
        "top_niches": [],
        "cool_niches": [],
        "niche_scores": {},
        "note": "Sample size too small (0/5 public videos with views) — using baseline virality weights.",
    }
    if not (url and key):
        return {**empty, "note": "Supabase not configured — using baseline virality weights."}

    headers = {"apikey": key, "Authorization": f"Bearer {key}"}
    try:
        rp = httpx.get(
            f"{url}/rest/v1/published_videos",
            params={
                "select": "queue_id,privacy_status,views,likes,comments_count,title",
                "order": "published_at.desc",
                "limit": 60,
            },
            headers=headers,
            timeout=12.0,
        )
        if rp.status_code != 200:
            return {**empty, "ok": False, "note": f"published_videos HTTP {rp.status_code} — baseline weights."}
        pv_rows = rp.json()
        if not isinstance(pv_rows, list):
            return empty

        valid = [
            r for r in pv_rows
            if isinstance(r, dict)
            and str(r.get("privacy_status") or "public").lower() != "private"
            and int(r.get("views") or 0) > 0
        ]
        if len(valid) < min_sample:
            return {
                **empty,
                "sample_size": len(valid),
                "note": f"Sample size too small ({len(valid)}/{min_sample} public videos with views) — using baseline virality weights.",
            }

        qids = [int(r["queue_id"]) for r in valid if str(r.get("queue_id") or "").isdigit()]
        niche_by_qid: Dict[int, str] = {}
        if qids:
            rq = httpx.get(
                f"{url}/rest/v1/episode_queue",
                params={
                    "select": "id,niche",
                    "id": f"in.({','.join(str(x) for x in sorted(set(qids))[:60])})",
                },
                headers=headers,
                timeout=12.0,
            )
            if rq.status_code == 200 and isinstance(rq.json(), list):
                for qr in rq.json():
                    if isinstance(qr, dict) and qr.get("id"):
                        niche_by_qid[int(qr["id"])] = str(qr.get("niche") or "breaking_news").strip().lower()

        buckets: Dict[str, List[float]] = {}
        for r in valid:
            qid_v = int(r["queue_id"]) if str(r.get("queue_id") or "").isdigit() else 0
            niche = niche_by_qid.get(qid_v, "general")
            score = compute_comment_weighted_engagement(
                int(r.get("views") or 0),
                int(r.get("likes") or 0),
                int(r.get("comments_count") or 0),
            )
            buckets.setdefault(niche, []).append(score)

        niche_avgs = {k: round(sum(v) / len(v), 5) for k, v in buckets.items() if v}
        overall_med = float(statistics.median(list(niche_avgs.values()))) if niche_avgs else 0.0
        top_niches = sorted([k for k, v in niche_avgs.items() if v >= overall_med], key=lambda k: niche_avgs[k], reverse=True)
        cool_niches = sorted([k for k, v in niche_avgs.items() if v < overall_med], key=lambda k: niche_avgs[k])
        return {
            "ok": True,
            "sample_size": len(valid),
            "top_niches": top_niches,
            "cool_niches": cool_niches,
            "niche_scores": niche_avgs,
            "note": f"Weighted feedback from {len(valid)} public videos (comments 4x likes).",
        }
    except Exception as exc:
        return {**empty, "ok": False, "note": f"Feedback unavailable ({type(exc).__name__}) — baseline weights."}


_PERSONAL_IMPACT_TERMS = (
    "upi", "wallet", "salary", "job", "jobs", "hiring", "layoff", "tax", "gst", "emi", "loan",
    "interest rate", "repo", "rupee", "petrol", "diesel", "lpg", "gold", "silver", "bill", "recharge",
    "tariff", "price", "cost", "phone", "iphone", "android", "whatsapp", "bank", "atm", "credit card",
    "health", "hospital", "medicine", "safety", "scam", "fraud", "alert", "ban", "banned", "rule",
    "rules", "limit", "fine", "penalty", "train", "flight", "ticket", "metro", "exam", "school",
    "college", "free", "cashback", "fee", "extra", "passport", "aadhaar", "pan card", "epfo", "pf",
)
_CURIOSITY_SHOCK_TERMS = (
    "?", "why", "how", "secret", "shock", "shocking", "exposed", "leaked", "truth", "hidden",
    "crash", "surge", "record", "biggest", "first ever", "warning", "stop", "mistake", "trap",
    "vs", "battle", "twist", "mystery", "caught", "urgent", "major", "historic", "deal",
)
_MASS_INDIA_TERMS = (
    "india", "indian", "bharat", "rbi", "sebi", "isro", "drdo", "ipl", "bcci", "cricket",
    "kohli", "rohit", "dhoni", "bollywood", "modi", "supreme court", "parliament", "delhi",
    "mumbai", "bengaluru", "railway", "irctc", "jio", "tata", "reliance", "adani", "swiggy",
    "zomato", "flipkart", "air india", "indigo", "aadhaar", "gst", "upi",
)
_DRY_JARGON_TERMS = (
    "weekly statistical supplement", "wss bulletin", "routine bilateral", "memorandum of understanding",
    "protocol signed", "press communique", "press communiqué", "gazette notification",
    "joint statement", "annual general meeting", "quarterly filing", "technical committee",
    "consultation paper", "draft guidelines issued", "corrigendum", "procedural update",
)


def rerank_topics_for_virality(
    topics: List[Dict[str, Any]],
    feedback: Optional[Dict[str, Any]] = None,
) -> List[Dict[str, Any]]:
    """Score topics 0-100: Personal Impact (40%), Curiosity/Shock (30%), Mass India (20%), Freshness (10%)."""
    if not isinstance(topics, list):
        return []
    fb = feedback if isinstance(feedback, dict) else {}
    has_fb = int(fb.get("sample_size") or 0) >= 5
    top_set = {str(x).lower() for x in (fb.get("top_niches") or [])}
    cool_set = {str(x).lower() for x in (fb.get("cool_niches") or [])}

    ranked: List[Dict[str, Any]] = []
    for item in topics:
        if not isinstance(item, dict):
            continue
        title = str(item.get("title") or item.get("topic") or "")
        angle = str(item.get("hook_angle") or "")
        niche = str(item.get("niche") or "").strip().lower()
        blob = f"{title} {angle}".lower()

        pi_hits = sum(1 for kw in _PERSONAL_IMPACT_TERMS if kw in blob)
        pi_score = min(40.0, pi_hits * 14.0)

        cu_hits = sum(1 for kw in _CURIOSITY_SHOCK_TERMS if kw in blob)
        has_num_shock = bool(re.search(r"(?:\$|₹|%|\b\d+\s*(?:cr|crore|lakh|billion|million|bn|x|b)\b)", blob, re.I))
        cu_score = min(30.0, cu_hits * 9.0 + (11.0 if has_num_shock else 0.0))

        in_hits = sum(1 for kw in _MASS_INDIA_TERMS if kw in blob)
        in_score = min(20.0, in_hits * 8.0)

        age_raw = item.get("age_hours")
        if age_raw is None:
            fr_score = 6.0
        else:
            try:
                ah = float(age_raw)
                fr_score = 10.0 if ah <= 4 else (8.0 if ah <= 12 else (5.0 if ah <= 24 else 2.0))
            except Exception:
                fr_score = 6.0

        jargon_pen = 0.0
        if any(j in blob for j in _DRY_JARGON_TERMS) and pi_hits == 0:
            jargon_pen = -18.0

        fb_adj = 0.0
        if has_fb:
            if niche in top_set:
                fb_adj = 6.0
            elif niche in cool_set:
                fb_adj = -4.0

        total = max(0.0, min(100.0, round(pi_score + cu_score + in_score + fr_score + jargon_pen + fb_adj, 1)))
        ranked.append({
            **item,
            "virality_score": total,
            "virality_breakdown": {
                "personal_impact": round(pi_score, 1),
                "curiosity_shock": round(cu_score, 1),
                "mass_india": round(in_score, 1),
                "freshness": round(fr_score, 1),
                "jargon_penalty": round(jargon_pen, 1),
                "feedback_adj": round(fb_adj, 1),
            },
        })

    ranked.sort(
        key=lambda x: (
            float(x.get("virality_score") or 0.0),
            float(x.get("viewer_score") or 0.0),
            float(x.get("score") or 0.0),
        ),
        reverse=True,
    )
    return ranked


def sync_learnings_to_md(
    sb_url: Optional[str] = None,
    sb_key: Optional[str] = None,
    *,
    out_path: str = "memory/learnings_live.md",
    max_entries: int = 40,
) -> Dict[str, Any]:
    """Fail-soft sync of recent rejected/failed/edit_episode lessons from Supabase into markdown."""
    from datetime import datetime, timezone
    from pathlib import Path

    url = str(sb_url or os.environ.get("SUPABASE_URL") or "").strip().rstrip("/")
    key = str(
        sb_key
        or os.environ.get("SUPABASE_SERVICE_ROLE_KEY")
        or os.environ.get("SUPABASE_KEY")
        or ""
    ).strip()
    if not (url and key):
        return {"ok": False, "count": 0, "reason": "supabase_not_configured"}

    headers = {"apikey": key, "Authorization": f"Bearer {key}"}
    rows: List[Dict[str, Any]] = []
    try:
        r_rf = httpx.get(
            f"{url}/rest/v1/episode_queue",
            params={
                "select": "id,job_type,status,topic,error_log,edit_instructions,created_at",
                "status": "in.(rejected,failed)",
                "order": "id.desc",
                "limit": 15,
            },
            headers=headers,
            timeout=12.0,
        )
        if r_rf.status_code == 200 and isinstance(r_rf.json(), list):
            rows.extend(r_rf.json())

        r_ed = httpx.get(
            f"{url}/rest/v1/episode_queue",
            params={
                "select": "id,job_type,status,topic,error_log,edit_instructions,created_at",
                "job_type": "eq.edit_episode",
                "order": "id.desc",
                "limit": 15,
            },
            headers=headers,
            timeout=12.0,
        )
        if r_ed.status_code == 200 and isinstance(r_ed.json(), list):
            rows.extend(r_ed.json())
    except Exception as exc:
        return {"ok": False, "count": 0, "reason": f"fetch_error:{type(exc).__name__}"}

    def _scrub(val: Any, lim: int = 160) -> str:
        s = re.sub(r"\s+", " ", str(val or "")).strip()
        s = re.sub(r"(?:AIza|ghp_|gho_|sk-|eyJ)[A-Za-z0-9._-]{10,}", "[REDACTED]", s)
        return s[:lim]

    seen_ids: set[int] = set()
    bullets: List[str] = []
    rows.sort(key=lambda r: int(r.get("id") or 0), reverse=True)
    for row in rows:
        if not isinstance(row, dict):
            continue
        try:
            qid = int(row.get("id") or 0)
        except Exception:
            continue
        if not qid or qid in seen_ids:
            continue
        err = _scrub(row.get("error_log"), 150)
        edit_inst = _scrub(row.get("edit_instructions"), 160)
        note = edit_inst if (str(row.get("job_type") or "") == "edit_episode" and edit_inst) else (err or edit_inst)
        if not note:
            continue
        seen_ids.add(qid)
        topic = _scrub(row.get("topic"), 64)
        tag = f"{row.get('job_type') or 'job'}/{row.get('status') or 'unknown'}"
        bullets.append(f"- **#{qid}** (`{tag}` — {topic}): {note}")
        if len(bullets) >= max(1, int(max_entries)):
            break

    dest = Path(out_path)
    if not dest.is_absolute():
        dest = Path(__file__).resolve().parent.parent / dest
    try:
        dest.parent.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        body = [
            "# Live Studio Learnings (Auto-Synced — Gitignored)",
            f"_Last synced: {stamp} | Entries: {len(bullets)}_",
            "",
        ]
        if bullets:
            body.extend(bullets)
        else:
            body.append("- No recent rejected/failed/edit notes found.")
        dest.write_text("\n".join(body) + "\n", encoding="utf-8")
        return {"ok": True, "count": len(bullets), "path": str(dest)}
    except Exception as exc:
        return {"ok": False, "count": 0, "reason": f"write_error:{type(exc).__name__}"}
