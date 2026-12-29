"""Smart Creator Watchlist Scanner (Track -> Analyze -> Gate -> Capped Auto-Queue).

Sources (100% official, zero-quota, cookie-free):
- YouTube: Official RSS feed `https://www.youtube.com/feeds/videos.xml?channel_id=UC...`

Anti-plagiarism & copyright lock:
- Acts strictly as a **Topic Radar** — NEVER copies scripts, narration, or visuals.
- Every queued job is an original Newspaper Exclusive angle (`source='github_cron'`,
  `runner_preference='auto'`), filtered through the 7-day duplicate topic guard and
  strict quality/daily/backlog caps.

CLI:
  python scripts/watchlist_scanner.py [--dry-run] [--force] [--seed-seen]

NEVER prints secrets, API keys, or tokens.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import httpx

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from boardroom_engine.brains import load_env  # noqa: E402
from boardroom_engine.commander import send_telegram_alert  # noqa: E402
from scripts.social_sync import _parse_iso_utc, _sb_rest  # noqa: E402
from scripts.viral_brain import get_channel_feedback, rerank_topics_for_virality  # noqa: E402
from scripts import topic_selector  # noqa: E402
from studio_v14 import job_queue  # noqa: E402

IST = timezone(timedelta(hours=5, minutes=30))
WATCHLIST_KEY = "creator_watchlist"
SEEN_KEY = "watchlist_seen_ids"
LEGACY_SEEN_KEY = "watchlist_seen"
MIN_SCORE_KEY = "watchlist_min_score"
SEEN_MAX = 400
MAX_AGE_HOURS = 24.0
FIRST_RUN_AGE_HOURS = 12.0
DEFAULT_MIN_SCORE = 75
DEFAULT_DAILY_CAP = 2
MAX_ACTIVE_BACKLOG = 2
MAX_QUEUE_PER_RUN = 1
MAX_WATCHLIST_PER_DAY = 2
WATCHLIST_TAG = "[WATCHLIST_PICK]"

ATOM_NS = {
    "atom": "http://www.w3.org/2005/Atom",
    "yt": "http://www.youtube.com/xml/schemas/2015",
    "media": "http://search.yahoo.com/mrss/",
}
VALID_NICHES = {
    "ai_tech",
    "geopolitics",
    "cricket_sports",
    "bollywood_ent",
    "finance_business",
    "breaking_disaster",
    "india_stories",
    "history_culture",
}
_NICHE_ALIAS = {
    "tech_ai": "ai_tech",
    "space_science": "ai_tech",
    "science_mystery": "ai_tech",
    "india_geopolitics": "geopolitics",
    "finance_policy": "finance_business",
    "sports_culture": "cricket_sports",
    "breaking_news": "breaking_disaster",
    "crime_noir": "breaking_disaster",
    "history_archive": "history_culture",
    "history_untold": "history_culture",
}
_PROMO_REJECT_RE = re.compile(
    r"\b(giveaway|sponsored|promo\s+code|discount\s+code|use\s+code|merch\s+drop|live\s+q\s*&\s*a|"
    r"q\s*&\s*a\s+with|official\s+trailer|teaser\s+out\s+now|vlog|unboxing|behind\s+the\s+scenes|"
    r"channel\s+update|thank\s+you\s+for\s+\d+|subscriber\s+special|course\s+launch|join\s+my\s+batch)\b",
    re.I,
)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _utc_iso(dt: Optional[datetime] = None) -> str:
    return (dt or _utc_now()).astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _load_setting(key: str, default: Any, env: Dict[str, str]) -> Any:
    ok, _, rows, _ = _sb_rest("GET", f"system_settings?key=eq.{key}&select=value_json&limit=1", env=env)
    if ok and isinstance(rows, list) and rows and rows[0].get("value_json") is not None:
        return rows[0]["value_json"]
    return default


def _save_setting(key: str, val: Any, env: Dict[str, str]) -> bool:
    ok, _, _, _ = _sb_rest(
        "POST",
        "system_settings?on_conflict=key",
        prefer="resolution=merge-duplicates",
        body={"key": key, "value_json": val, "updated_at": _utc_iso()},
        env=env,
    )
    return bool(ok)


def _norm_niche(raw: Any, fallback: str = "india_stories") -> str:
    n = str(raw or "").strip().lower()
    if n in VALID_NICHES:
        return n
    if n in _NICHE_ALIAS:
        return _NICHE_ALIAS[n]
    fb = str(fallback or "").strip().lower()
    return fb if fb in VALID_NICHES else _NICHE_ALIAS.get(fb, "india_stories")


def _detect_niche_fb(text: str, default_niche: str = "") -> str:
    mapped_def = _norm_niche(default_niche, "") if default_niche else ""
    t = str(text or "").lower()
    if re.search(r"\b(isro|ai|openai|gemini|chip|gpu|tech|smartphone|iphone|android|space|rocket|science|quantum)\b", t):
        return "ai_tech"
    if re.search(r"\b(rbi|sebi|upi|gdp|nifty|stock|finance|bank|tax|gst|emi|loan|economy|startup|salary|job)\b", t):
        return "finance_business"
    if re.search(r"\b(cricket|ipl|bcci|kohli|rohit|dhoni|match|t20|odi)\b", t):
        return "cricket_sports"
    if re.search(r"\b(bollywood|film|movie|actor|box office|ott)\b", t):
        return "bollywood_ent"
    if re.search(r"\b(history|ancient|empire|temple|fort|heritage)\b", t):
        return "history_culture"
    if re.search(r"\b(china|pakistan|usa|trump|tariff|border|army|navy|missile|diplomacy|defence|war)\b", t):
        return "geopolitics"
    return mapped_def if mapped_def in VALID_NICHES else "india_stories"


def _get_gemini_keys(env: Dict[str, str]) -> List[str]:
    raw = ",".join(
        str(env.get(k) or "")
        for k in ("GEMINI_API_KEY", "GEMINI_API_KEYS", "GEMINI_API_KEY_2", "GEMINI_API_KEY_3")
    )
    out: List[str] = []
    seen: set[str] = set()
    for tok in re.split(r"[\s,;]+", raw):
        k = tok.strip().strip('"').strip("'")
        if len(k) >= 16 and k not in seen:
            seen.add(k)
            out.append(k)
    return out


def _parse_json_obj(raw: str) -> Optional[Dict[str, Any]]:
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", str(raw or "").strip(), flags=re.I).strip()
    if not cleaned:
        return None
    try:
        obj = json.loads(cleaned)
        return obj if isinstance(obj, dict) else None
    except Exception:
        m = re.search(r"\{[\s\S]*\}", cleaned)
        if m:
            try:
                obj = json.loads(m.group(0))
                return obj if isinstance(obj, dict) else None
            except Exception:
                return None
    return None


def _call_llm_json(prompt: str, env: Dict[str, str]) -> Optional[Dict[str, Any]]:
    """Fail-soft Gemini REST -> Groq REST JSON caller (zero extra SDKs)."""
    keys = _get_gemini_keys(env)
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.2, "maxOutputTokens": 450, "responseMimeType": "application/json"},
    }
    for model in ("gemini-flash-lite-latest", "gemini-2.5-flash-lite", "gemini-flash-latest"):
        for key in keys[:2]:
            try:
                r = httpx.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}",
                    json=payload,
                    timeout=18.0,
                )
                if r.status_code != 200:
                    continue
                parts = ((r.json().get("candidates") or [{}])[0].get("content") or {}).get("parts") or []
                obj = _parse_json_obj("".join(str(p.get("text") or "") for p in parts))
                if obj is not None:
                    return obj
            except Exception:
                continue

    groq_key = str(env.get("GROQ_API_KEY") or "").strip()
    if groq_key:
        try:
            r = httpx.post(
                "https://api.groq.com/openai/v1/chat/completions",
                headers={"Authorization": f"Bearer {groq_key}", "Content-Type": "application/json"},
                json={
                    "model": "llama-3.1-8b-instant",
                    "temperature": 0.2,
                    "response_format": {"type": "json_object"},
                    "messages": [{"role": "user", "content": prompt}],
                },
                timeout=18.0,
            )
            if r.status_code == 200:
                txt = str((((r.json().get("choices") or [{}])[0].get("message") or {}).get("content")) or "")
                obj = _parse_json_obj(txt)
                if obj is not None:
                    return obj
        except Exception:
            pass
    return None


def _parse_yt_rss(xml_text: str, *, max_entries: int = 12) -> List[Dict[str, Any]]:
    items: List[Dict[str, Any]] = []
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        return items
    for entry in root.findall("atom:entry", ATOM_NS)[:max_entries]:
        vid_el = entry.find("yt:videoId", ATOM_NS)
        title_el = entry.find("atom:title", ATOM_NS)
        pub_el = entry.find("atom:published", ATOM_NS)
        link_el = entry.find("atom:link", ATOM_NS)
        desc_el = entry.find("media:group/media:description", ATOM_NS)
        thumb_el = entry.find("media:group/media:thumbnail", ATOM_NS)
        vid = str(vid_el.text or "").strip() if vid_el is not None else ""
        title = re.sub(r"\s+", " ", str(title_el.text or "")).strip() if title_el is not None else ""
        dt = _parse_iso_utc(pub_el.text if pub_el is not None else "")
        if not (vid and title and dt):
            continue
        url = (
            str(link_el.attrib.get("href") or f"https://www.youtube.com/watch?v={vid}")
            if link_el is not None
            else f"https://www.youtube.com/watch?v={vid}"
        )
        desc = re.sub(r"\s+", " ", str(desc_el.text or "")).strip()[:450] if desc_el is not None else ""
        thumb_url = (
            str(thumb_el.attrib.get("url") or "").strip()
            if thumb_el is not None
            else ""
        ) or f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg"
        items.append({
            "video_id": vid,
            "title": title,
            "url": url,
            "desc": desc,
            "thumbnail_url": thumb_url,
            "published_dt": dt.astimezone(timezone.utc),
            "published_at": _utc_iso(dt),
        })
    return items


def _fetch_queue_caps(env: Dict[str, str]) -> Dict[str, int]:
    """Return active backlog count, today's IST total count, and today's watchlist count."""
    ok, _, rows, _ = _sb_rest(
        "GET",
        "episode_queue?select=id,status,job_type,edit_instructions,created_at&order=created_at.desc&limit=120",
        env=env,
    )
    active_backlog = 0
    today_total = 0
    today_watchlist = 0
    today_dk = _utc_now().astimezone(IST).strftime("%Y-%m-%d")
    count_statuses = {"pending", "claimed_local", "claimed_gh", "awaiting_approval", "scheduled", "published"}
    if ok and isinstance(rows, list):
        for r in rows:
            st = str(r.get("status") or "").lower()
            if st in ("pending", "claimed_local", "claimed_gh"):
                active_backlog += 1
            dt = _parse_iso_utc(r.get("created_at"))
            if dt and dt.astimezone(IST).strftime("%Y-%m-%d") == today_dk and st in count_statuses:
                today_total += 1
                if WATCHLIST_TAG in str(r.get("edit_instructions") or ""):
                    today_watchlist += 1

    raw_cap = _load_setting("daily_post_cap", DEFAULT_DAILY_CAP, env)
    daily_cap = DEFAULT_DAILY_CAP
    if isinstance(raw_cap, str) and raw_cap.strip().lower() == "auto":
        daily_cap = 6
    else:
        try:
            n = int(raw_cap)
            if 1 <= n <= 10:
                daily_cap = n
        except Exception:
            daily_cap = DEFAULT_DAILY_CAP

    return {
        "active_backlog": active_backlog,
        "today_total": today_total,
        "today_watchlist": today_watchlist,
        "daily_cap": daily_cap,
    }


def _evaluate_candidate(cand: Dict[str, Any], env: Dict[str, str]) -> Dict[str, Any]:
    """Combine viral_brain base score with strict Topic Radar LLM gate (fail-soft)."""
    title = str(cand.get("title") or "")
    desc = str(cand.get("desc") or "")
    vb_score = float(cand.get("virality_score") or 0.0)
    handle = str(cand.get("handle") or "")
    def_niche = _norm_niche(cand.get("creator_niche") or "", "india_stories")

    if _PROMO_REJECT_RE.search(title):
        return {
            "worthy": False,
            "score": round(min(25.0, vb_score * 0.4), 1),
            "original_topic": title[:140],
            "hook_angle": "",
            "niche": def_niche,
            "reason": "promo_vlog_trailer_or_qa_filtered",
            "evaluator": "regex_gate",
        }

    prompt = (
        "You are the Topic Radar for 'Newspaper Exclusive', an original Indian Hindi/Hinglish 9:16 Shorts channel.\n"
        "STRICT ANTI-PLAGIARISM: NEVER copy the creator's script, wording, or visuals. Reframe into an ORIGINAL, "
        "independently verifiable news/fact explainer angle.\n"
        "Reject routine promos, giveaways, vlogs, trailers, Q&As, or sponsorships (worthy=false).\n"
        "Evaluate: mass India appeal, curiosity gap/shock, personal impact (wallet/phone/job/safety), freshness.\n"
        f"Creator: {handle}\n"
        f"Uploaded Title: {title}\n"
        f"Description excerpt: {desc[:320]}\n"
        f"Valid niches: {', '.join(sorted(VALID_NICHES))}\n"
        "Return STRICT JSON ONLY:\n"
        '{"worthy": true/false, "score": 0-100, '
        '"original_topic": "<fresh original news/fact topic headline, English/Hinglish>", '
        '"hook_angle": "<1-line sharp curiosity/personal-stakes hook>", '
        '"niche": "<valid niche key>", "reason": "<short reason>"}'
    )
    parsed = _call_llm_json(prompt, env)
    if isinstance(parsed, dict):
        worthy = parsed.get("worthy") is True
        try:
            llm_score = max(0.0, min(100.0, float(parsed.get("score") or 0.0)))
        except Exception:
            llm_score = vb_score
        # Blend LLM editorial judgement (65%) with deterministic viral_brain score (35%)
        combined = round(0.65 * llm_score + 0.35 * vb_score, 1) if worthy else round(min(40.0, llm_score), 1)
        orig_topic = re.sub(r"\s+", " ", str(parsed.get("original_topic") or title)).strip()[:160]
        niche = _norm_niche(parsed.get("niche"), _detect_niche_fb(f"{title} {orig_topic}", def_niche))
        return {
            "worthy": worthy,
            "score": combined,
            "llm_score": round(llm_score, 1),
            "vb_score": round(vb_score, 1),
            "original_topic": orig_topic,
            "hook_angle": re.sub(r"\s+", " ", str(parsed.get("hook_angle") or "")).strip()[:220],
            "niche": niche,
            "reason": str(parsed.get("reason") or "llm_topic_radar").strip()[:160],
            "evaluator": "llm+viral_brain",
        }

    # Fail-soft fallback to deterministic viral_brain score
    return {
        "worthy": vb_score >= 60.0,
        "score": round(vb_score, 1),
        "llm_score": None,
        "vb_score": round(vb_score, 1),
        "original_topic": title[:160],
        "hook_angle": "",
        "niche": _detect_niche_fb(title, def_niche),
        "reason": "viral_brain_fallback_llm_unavailable",
        "evaluator": "viral_brain_only",
    }


def _load_seen_ids(env: Dict[str, str]) -> Tuple[List[str], bool]:
    raw = _load_setting(SEEN_KEY, None, env)
    if isinstance(raw, list) and len(raw) > 0:
        return [str(x).strip() for x in raw if str(x).strip()], False
    # Seed silently from legacy watchlist_seen if present (strip yt: prefix)
    legacy = _load_setting(LEGACY_SEEN_KEY, [], env)
    if isinstance(legacy, list) and len(legacy) > 0:
        migrated = [re.sub(r"^yt:", "", str(x).strip()) for x in legacy if str(x).strip() and not str(x).startswith("ig:")]
        if migrated:
            return migrated[-SEEN_MAX:], False
    return [], True


def run_scan(
    env: Dict[str, str],
    *,
    dry_run: bool = False,
    force: bool = False,
    seed_seen: bool = False,
) -> int:
    if not dry_run and not force and job_queue.is_automation_paused(env=env):
        print("[WATCHLIST] automation_paused=true — skipping.", flush=True)
        return 0

    creators_raw = _load_setting(WATCHLIST_KEY, [], env)
    creators = [
        dict(c) for c in creators_raw
        if isinstance(c, dict)
        and c.get("enabled") is not False
        and str(c.get("platform") or "").strip().lower() in ("youtube", "yt")
        and str(c.get("channel_id") or "").strip().startswith("UC")
    ] if isinstance(creators_raw, list) else []

    if not creators:
        print("[WATCHLIST] No enabled YouTube creators with channel_id found.", flush=True)
        return 0

    seen_list, is_first_run = _load_seen_ids(env)
    seen_set = set(seen_list)
    raw_min_score = _load_setting(MIN_SCORE_KEY, DEFAULT_MIN_SCORE, env)
    try:
        min_score = max(1, min(100, int(raw_min_score)))
    except Exception:
        min_score = DEFAULT_MIN_SCORE

    now = _utc_now()
    cutoff_24h = now - timedelta(hours=MAX_AGE_HOURS)
    cutoff_first_run = now - timedelta(hours=FIRST_RUN_AGE_HOURS)
    candidates: List[Dict[str, Any]] = []
    rss_ok_count = 0
    rss_fail_count = 0
    auto_seeded_old = 0
    intel_feed_items: List[Dict[str, Any]] = []
    wl_changed = False

    for c in creators:
        handle = str(c.get("handle") or c.get("name") or c.get("channel_id")).strip()
        cid = str(c.get("channel_id") or "").strip()
        rss_url = f"https://www.youtube.com/feeds/videos.xml?channel_id={cid}"
        try:
            r = httpx.get(
                rss_url,
                headers={"User-Agent": "Mozilla/5.0 (compatible; NewspaperExclusiveRSS/2.0)"},
                timeout=15.0,
            )
            if r.status_code != 200:
                rss_fail_count += 1
                print(f"[WATCHLIST WARN] {handle}: RSS HTTP {r.status_code}", flush=True)
                continue
            entries = _parse_yt_rss(r.text, max_entries=10)
            rss_ok_count += 1
            if entries:
                top_e = entries[0]
                norm_n = _norm_niche(c.get("niche"), "india_stories")
                if norm_n == "ai_tech":
                    norm_n = "tech_ai"
                intel_feed_items.append({
                    "title": top_e["title"][:160],
                    "video_id": top_e["video_id"],
                    "published_at": top_e["published_at"],
                    "creator_name": str(c.get("name") or handle),
                    "handle": handle,
                    "niche": norm_n,
                    "thumbnail_url": top_e.get("thumbnail_url") or "",
                })
                if c.get("last_video_id") != top_e["video_id"] or c.get("niche") == "ai_tech":
                    c["last_video_title"] = top_e["title"][:140]
                    c["last_video_id"] = top_e["video_id"]
                    c["last_published_at"] = top_e["published_at"]
                    c["last_thumbnail_url"] = top_e.get("thumbnail_url") or ""
                    c["last_checked_at"] = _utc_iso(now)
                    if c.get("niche") == "ai_tech":
                        c["niche"] = "tech_ai"
                    wl_changed = True
        except Exception as exc:
            rss_fail_count += 1
            print(f"[WATCHLIST WARN] {handle}: RSS {type(exc).__name__}", flush=True)
            continue

        for entry in entries:
            vid = entry["video_id"]
            if vid in seen_set:
                continue
            if seed_seen:
                seen_list.append(vid)
                seen_set.add(vid)
                auto_seeded_old += 1
                continue
            pub_dt = entry["published_dt"]
            # First-run safety: mark entries older than 12h as seen without queueing/flooding
            if is_first_run and pub_dt < cutoff_first_run:
                seen_list.append(vid)
                seen_set.add(vid)
                auto_seeded_old += 1
                continue
            if pub_dt < cutoff_24h:
                continue
            age_h = max(0.0, (now - pub_dt).total_seconds() / 3600.0)
            candidates.append({
                **entry,
                "handle": handle,
                "creator_name": str(c.get("name") or handle),
                "creator_niche": str(c.get("niche") or "india_stories"),
                "niche": _norm_niche(c.get("niche"), "india_stories"),
                "auto_queue": c.get("auto_queue") is not False,
                "age_hours": round(age_h, 2),
            })
        time.sleep(0.2)

    if seed_seen:
        if not dry_run:
            _save_setting(SEEN_KEY, seen_list[-SEEN_MAX:], env)
        print(
            f"[WATCHLIST SEED] creators={len(creators)} rss_ok={rss_ok_count} rss_fail={rss_fail_count} seeded_ids={auto_seeded_old} dry_run={dry_run}",
            flush=True,
        )
        return 0

    fb = get_channel_feedback(
        str(env.get("SUPABASE_URL") or ""),
        str(env.get("SUPABASE_SERVICE_ROLE_KEY") or env.get("SUPABASE_KEY") or ""),
    )
    ranked_cands = rerank_topics_for_virality(candidates, feedback=fb) if candidates else []

    evaluated: List[Dict[str, Any]] = []
    for cand in ranked_cands[:12]:
        ev = _evaluate_candidate(cand, env)
        evaluated.append({**cand, **ev})
        seen_list.append(cand["video_id"])
        seen_set.add(cand["video_id"])

    evaluated.sort(key=lambda x: float(x.get("score") or 0.0), reverse=True)
    worthy_hits = [
        x for x in evaluated
        if x.get("worthy") is True and float(x.get("score") or 0.0) >= float(min_score) and x.get("auto_queue", True)
    ]

    caps = _fetch_queue_caps(env)
    ok_rj, _, rj_rows, _ = _sb_rest(
        "GET",
        "episode_queue?select=id,job_type,topic,niche,status,created_at&order=id.desc&limit=20",
        env=env,
    )
    recent_jobs = rj_rows if (ok_rj and isinstance(rj_rows, list)) else []
    sel = topic_selector.select_next_topic(worthy_hits, [], recent_jobs=recent_jobs, cooldown_window=3)
    top_pick = sel.get("selected")
    skip_reasons = [f"{s['title'][:36]}:{s['reason']}" for s in (sel.get("skipped") or [])]

    queued_id = 0
    queued_reason = "no_worthy_candidate"
    if not worthy_hits:
        queued_reason = f"no_candidate_ge_{min_score}"
    elif top_pick is None:
        queued_reason = f"cooldown_skipped_all({';'.join(skip_reasons)[:120]})"
    elif caps["active_backlog"] >= MAX_ACTIVE_BACKLOG:
        if not dry_run:
            _save_setting("watchlist_latest_worthy", {**top_pick, "saved_at_utc": _utc_iso()}, env)
        queued_reason = f"backlog_cap_reached({caps['active_backlog']}>={MAX_ACTIVE_BACKLOG})"
    elif caps["today_total"] >= caps["daily_cap"]:
        if not dry_run:
            _save_setting("watchlist_latest_worthy", {**top_pick, "saved_at_utc": _utc_iso()}, env)
        queued_reason = f"daily_post_cap_reached({caps['today_total']}>={caps['daily_cap']})"
    elif caps["today_watchlist"] >= MAX_WATCHLIST_PER_DAY:
        if not dry_run:
            _save_setting("watchlist_latest_worthy", {**top_pick, "saved_at_utc": _utc_iso()}, env)
        queued_reason = f"watchlist_daily_cap_reached({caps['today_watchlist']}>={MAX_WATCHLIST_PER_DAY})"
    else:
        top = top_pick
        tier = str(sel.get("tier") or "competitor")
        tier_tag = topic_selector.format_tier_tag(tier, skip_reasons)
        if dry_run:
            queued_reason = f"dry_run_would_queue(tier={tier} {top['handle']} score={top['score']}/100)"
        else:
            insp_note = (
                f"{WATCHLIST_TAG} {tier_tag} INSPIRATION ONLY — write 100% original script & verify facts independently. "
                f"Do NOT copy title/script/media. Source inspiration: {top['handle']} ({top['url']}). "
                f"Hook angle: {top['hook_angle']}. Reason: {top['reason']}."
            )
            enq = job_queue.enqueue_job(
                top["original_topic"],
                niche=top["niche"],
                source="github_cron",
                job_type="create",
                edit_instructions=insp_note[:1900],
                runner_preference="auto",
                env=env,
            )
            if enq.get("ok") and not enq.get("deduped"):
                queued_id = int((enq.get("job") or {}).get("id") or 0)
                queued_reason = f"queued_#{queued_id}(tier={tier})"
                short_title = str(top["title"])[:85]
                skip_line = f"\nSkipped (geo cooldown): {'; '.join(skip_reasons)[:120]}" if skip_reasons else ""
                msg = (
                    f"Watchlist Pick [{tier}]: {top['handle']} posted '{short_title}' -> Original angle queued as #{queued_id} (Score {top['score']}/100)\n"
                    f"Angle: {top['original_topic']}{skip_line}\n"
                    "Render hone par Telegram approval aayega (60m no-reply + QA PASS -> auto-schedule)."
                )
                send_telegram_alert(msg, env=env)
            elif enq.get("deduped"):
                dup_id = (enq.get("job") or {}).get("id")
                queued_reason = f"deduped_existing_#{dup_id}"
            else:
                queued_reason = f"enqueue_failed:{enq.get('error')}"

    if not dry_run and (evaluated or auto_seeded_old > 0 or is_first_run):
        _save_setting(SEEN_KEY, seen_list[-SEEN_MAX:], env)
    if not dry_run and intel_feed_items:
        _save_setting("watchlist_intel_feed", intel_feed_items[:60], env)
    if not dry_run and wl_changed:
        all_wl = _load_setting(WATCHLIST_KEY, [], env)
        if isinstance(all_wl, list) and all_wl:
            by_cid = {str(x.get("channel_id") or ""): x for x in creators if x.get("channel_id")}
            merged_wl = [by_cid.get(str(x.get("channel_id") or ""), x) for x in all_wl]
            _save_setting(WATCHLIST_KEY, merged_wl, env)

    print(
        f"[WATCHLIST DONE] creators={len(creators)} rss_ok={rss_ok_count} rss_fail={rss_fail_count} "
        f"fresh_24h={len(candidates)} evaluated={len(evaluated)} worthy={len(worthy_hits)} "
        f"auto_seeded_old={auto_seeded_old} min_score={min_score} "
        f"caps=(backlog={caps['active_backlog']}/{MAX_ACTIVE_BACKLOG}, today={caps['today_total']}/{caps['daily_cap']}, wl_today={caps['today_watchlist']}/{MAX_WATCHLIST_PER_DAY}) "
        f"result={queued_reason} dry_run={dry_run}",
        flush=True,
    )
    for item in evaluated[:5]:
        print(
            f"  - [{item['evaluator']}] {item['handle']} score={item['score']}/100 worthy={item['worthy']} "
            f"niche={item['niche']} title='{item['title'][:65]}' -> '{item['original_topic'][:65]}'",
            flush=True,
        )
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Smart Creator Watchlist RSS scanner & capped auto-queuer")
    ap.add_argument("--dry-run", action="store_true", help="Evaluate without queueing, alerting, or saving seen IDs")
    ap.add_argument("--force", action="store_true", help="Run even when automation_paused=true")
    ap.add_argument("--seed-seen", action="store_true", help="Mark current RSS entries as seen without queueing")
    args = ap.parse_args()
    return run_scan(load_env(), dry_run=args.dry_run, force=args.force, seed_seen=args.seed_seen)


if __name__ == "__main__":
    raise SystemExit(main())
