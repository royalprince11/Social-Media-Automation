"""3-Tier Topic Selection Priority + Geopolitics Cooldown Cap + CTA Variety Rotator.

Priority order:
  1. Urgent Breaking Override (own research >= 9/10 urgency/virality or breaking=True)
  2. Priority 1 — Competitor Watchlist (fresh uncovered competitor topic, re-angled)
  3. Priority 2 — Own Research Fallback (latest news/fact/consumer/India-impact research)

Geopolitics / Foreign-Deal Cooldown Cap:
  - Inspects the last 3 non-rejected/non-failed queued or published episodes.
  - If a geopolitics / foreign-trade-deal topic was already picked in those last 3,
    deprioritizes/skips geopolitics candidates unless it is an urgent breaking override.
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Sequence, Tuple

GEO_NICHES = {"geopolitics", "india_geopolitics", "defense_security"}
_GEO_KEYWORDS_RE = re.compile(
    r"\b(tariff|tariffs|trade\s+deal|foreign\s+deal|interim\s+deal|bilateral|trump|white\s+house|"
    r"china|beijing|pakistan|islamabad|russia|moscow|ukraine|israel|iran|gaza|nato|g20|brics|"
    r"sanctions?|ceasefire|border\s+tension|diplomacy|embassy|pentagon|unsc|foreign\s+policy)\b",
    re.I,
)
_URGENT_BREAKING_RE = re.compile(
    r"\b(emergency|nationwide|earthquake|tsunami|cyclone|terror\s+attack|plane\s+crash|"
    r"train\s+derail|budget\s+speech|union\s+budget|supreme\s+court\s+verdict|rbi\s+emergency|"
    r"market\s+crash|circuit\s+breaker|red\s+alert|national\s+alert|major\s+outage)\b",
    re.I,
)

ACTIVE_OR_DONE_STATUSES = {
    "pending", "claimed_local", "claimed_gh", "awaiting_approval",
    "approved", "scheduled", "published", "completed",
}

CTA_STYLES: Tuple[str, ...] = (
    "cream_poll_slip",
    "editorial_verdict_card",
    "split_headline_card",
    "two_door_visual",
)


def is_geopolitics_or_foreign_deal(topic: str, niche: str = "") -> bool:
    n = str(niche or "").strip().lower()
    if n in GEO_NICHES:
        return True
    return bool(_GEO_KEYWORDS_RE.search(str(topic or "")))


def has_geopolitics_cooldown(
    recent_jobs: Optional[Sequence[Dict[str, Any]]],
    *,
    window: int = 3,
) -> Tuple[bool, Optional[int]]:
    """Return (True, blocking_queue_id) if any of the last `window` active/done jobs is geopolitics/foreign-deal."""
    if not recent_jobs or window <= 0:
        return False, None
    considered = 0
    for row in recent_jobs:
        if not isinstance(row, dict):
            continue
        if str(row.get("job_type") or "create").strip().lower() == "edit_episode":
            continue
        st = str(row.get("status") or "").strip().lower()
        if st and st not in ACTIVE_OR_DONE_STATUSES:
            continue
        considered += 1
        if is_geopolitics_or_foreign_deal(str(row.get("topic") or ""), str(row.get("niche") or "")):
            qid = int(row["id"]) if str(row.get("id") or "").isdigit() else None
            return True, qid
        if considered >= window:
            break
    return False, None


def is_urgent_breaking_override(cand: Dict[str, Any]) -> bool:
    """True only when own-research story crosses urgent breaking threshold (>=9/10 or explicit breaking=True)."""
    if not isinstance(cand, dict):
        return False
    if cand.get("breaking") is True:
        return True
    if str(cand.get("urgency") or "").strip().lower() == "breaking":
        return True

    def _flt(val: Any) -> float:
        try:
            return float(val)
        except Exception:
            return 0.0

    urg_s = _flt(cand.get("urgency_score"))
    view_s = _flt(cand.get("viewer_score"))
    vir_s = _flt(cand.get("virality_score"))
    score_s = _flt(cand.get("score"))
    title = str(cand.get("original_topic") or cand.get("title") or "")

    if urg_s >= 9.0 or view_s >= 9.0 or vir_s >= 90.0:
        return True
    if _URGENT_BREAKING_RE.search(title) and (view_s >= 8.0 or vir_s >= 75.0 or score_s >= 80.0):
        return True
    return False


def _score_key(cand: Dict[str, Any]) -> float:
    for k in ("score", "virality_score", "viewer_score", "urgency_score"):
        val = cand.get(k)
        if val is not None:
            try:
                return float(val)
            except Exception:
                pass
    return 0.0


def select_next_topic(
    competitor_candidates: Sequence[Dict[str, Any]],
    own_research_candidates: Sequence[Dict[str, Any]],
    *,
    recent_jobs: Optional[Sequence[Dict[str, Any]]] = None,
    cooldown_window: int = 3,
) -> Dict[str, Any]:
    """Select the next episode topic using Competitor-First -> Own Research -> Breaking Override + Geo Cooldown."""
    geo_cd, geo_qid = has_geopolitics_cooldown(recent_jobs, window=cooldown_window)
    skipped: List[Dict[str, str]] = []

    comp_sorted = sorted(
        [c for c in (competitor_candidates or []) if isinstance(c, dict)],
        key=_score_key,
        reverse=True,
    )
    own_sorted = sorted(
        [c for c in (own_research_candidates or []) if isinstance(c, dict)],
        key=_score_key,
        reverse=True,
    )

    # 1. Urgent Breaking Override from own research (bypasses competitor & geopolitics cooldown)
    for c in own_sorted:
        title = str(c.get("original_topic") or c.get("title") or "").strip()
        if not title:
            continue
        if is_urgent_breaking_override(c):
            return {
                "ok": True,
                "tier": "breaking_override",
                "selected": c,
                "skipped": skipped,
                "cooldown_active": geo_cd,
                "cooldown_job_id": geo_qid,
                "reason": "urgent_breaking_override",
            }

    # 2. Priority 1 — Competitor Watchlist (respecting geopolitics cooldown)
    for c in comp_sorted:
        title = str(c.get("original_topic") or c.get("title") or "").strip()
        niche = str(c.get("niche") or "").strip()
        if not title:
            continue
        if geo_cd and is_geopolitics_or_foreign_deal(title, niche):
            skipped.append({"title": title[:80], "tier": "competitor", "reason": f"geopolitics_cooldown(#{geo_qid or '?'})"})
            continue
        return {
            "ok": True,
            "tier": "competitor",
            "selected": c,
            "skipped": skipped,
            "cooldown_active": geo_cd,
            "cooldown_job_id": geo_qid,
            "reason": "competitor_first_priority",
        }

    # 3. Priority 2 — Own Research Fallback (respecting geopolitics cooldown)
    for c in own_sorted:
        title = str(c.get("original_topic") or c.get("title") or "").strip()
        niche = str(c.get("niche") or "").strip()
        if not title:
            continue
        if geo_cd and is_geopolitics_or_foreign_deal(title, niche):
            skipped.append({"title": title[:80], "tier": "own_research", "reason": f"geopolitics_cooldown(#{geo_qid or '?'})"})
            continue
        return {
            "ok": True,
            "tier": "own_research",
            "selected": c,
            "skipped": skipped,
            "cooldown_active": geo_cd,
            "cooldown_job_id": geo_qid,
            "reason": "own_research_fallback",
        }

    return {
        "ok": True,
        "tier": "none",
        "selected": None,
        "skipped": skipped,
        "cooldown_active": geo_cd,
        "cooldown_job_id": geo_qid,
        "reason": "no_eligible_candidate_after_cooldown" if skipped else "no_candidates",
    }


def format_tier_tag(tier: str, skip_reasons: Optional[Sequence[str]] = None) -> str:
    t = str(tier or "own_research").strip().lower()
    if t not in ("competitor", "own_research", "breaking_override"):
        t = "own_research"
    tag = f"[TOPIC_TIER:{t}]"
    if skip_reasons:
        tag += " [SKIPPED:" + "; ".join(str(x)[:40] for x in skip_reasons[:3]) + "]"
    return tag


def pick_next_cta_style(recent_cta_styles: Optional[Sequence[str]] = None) -> str:
    """Rotate CTA backdrop styles so two consecutive videos never reuse two_door_visual."""
    recent = [str(x or "").strip().lower() for x in (recent_cta_styles or []) if x]
    last = recent[0] if recent else ""
    for style in CTA_STYLES:
        if style != last:
            return style
    return CTA_STYLES[0]


EVERGREEN_ROTATION_NICHES: Tuple[str, ...] = (
    "history_untold",
    "science_mystery",
    "tech_ai",
    "india_stories",
    "india_geopolitics",
    "finance_business",
)

_CORE_ENTITY_PATTERNS: Tuple[Tuple[str, str], ...] = (
    ("upi", r"\bupi\b|npci|bhim"),
    ("eu_wine", r"\beu\b.{0,18}\bwine\b|\bwine\b.{0,18}\beu\b|european\s+union\s+wine"),
    ("rbi", r"\brbi\b|reserve\s+bank|central\s+bank"),
    ("tariff", r"\btariffs?\b|trade\s+deal|garments?\s+parity"),
    ("cyber", r"\bcyber(?:attacks?|security|crime|incidents?)?\b|phishing|malware"),
    ("vande_bharat", r"vande\s+bharat"),
    ("indian_railways", r"indian\s+railways?|rail\s+freight|konkan\s+railway|chenab\s+rail"),
    ("pakistan", r"\bpakistan\b|islamabad|baloch|reko\s+diq"),
    ("china", r"\bchina\b|beijing"),
    ("loan_app", r"loan\s+apps?|digital\s+lending"),
    ("cricket", r"\bcricket\b|\bbcci\b|\bipl\b|team\s+india"),
    ("isro", r"\bisro\b|chandrayaan|mangalyaan|mars\s+orbiter"),
    ("aadhaar", r"\baadhaar\b|biometric\s+dedup"),
    ("fastag", r"\bfastag\b"),
    ("delhi_metro", r"delhi\s+metro"),
    ("hormuz", r"strait\s+of\s+hormuz"),
    ("ins_vikrant", r"ins\s+vikrant|1971\s+operation"),
    ("ins_arihant", r"ins\s+arihant"),
    ("semiconductor", r"semiconductor|lithography|\bchips?\b"),
    ("lithium_battery", r"lithium|thermal\s+runaway"),
    ("rupee_dollar", r"rupee|dollar\s+exchange|forex"),
    ("gold_vault", r"\bgold\b.{0,20}\b(?:vault|bars|reserves?)\b"),
    ("atm_cash", r"\batm\b|cash\s+cassettes"),
    ("gps", r"\bgps\b|navigation\s+satellites?"),
    ("tsunami", r"\btsunami\b"),
    ("bermuda", r"bermuda\s+triangle"),
    ("stepwell", r"stepwells?|baoli"),
    ("bullet_train", r"bullet\s+train|shinkansen"),
    ("submarine_cable", r"submarine\s+(?:internet\s+)?cables?"),
    ("ai_llm", r"\banthropic\b|\bopenai\b|\bchatgpt\b"),
)

_ENTITY_STOPWORDS = {
    "the", "and", "for", "with", "from", "into", "over", "under", "about", "after", "before",
    "how", "why", "what", "when", "where", "which", "india", "indian", "world", "worlds",
    "new", "real", "secret", "untold", "hidden", "inside", "behind", "explained", "story",
    "stories", "never", "always", "every", "single", "most", "more", "than", "this", "that",
    "will", "might", "stays", "stay", "make", "handles", "million", "billion", "lakh", "crore",
    "seconds", "second", "years", "year", "days", "day", "high", "modern", "ancient", "true",
    "could", "would", "moves", "controls", "prints", "scans", "stop", "save", "lives", "trick",
}


def normalize_evergreen_niche(niche: str) -> str:
    n = str(niche or "").strip().lower()
    if n in ("history_culture", "history_archive", "history_untold"):
        return "history_untold"
    if n in ("science_mystery", "space_science"):
        return "science_mystery"
    if n in ("geopolitics", "india_geopolitics", "defense_security"):
        return "india_geopolitics"
    if n in ("finance_policy", "finance_business"):
        return "finance_business"
    if n in ("india_stories", "breaking_disaster"):
        return "india_stories"
    return n or "tech_ai"


def extract_core_entities(topic: str) -> set[str]:
    """Extract canonical core entities from a topic headline for diversity cooldown."""
    raw = str(topic or "").strip()
    low = raw.lower()
    found: set[str] = set()
    for label, pat in _CORE_ENTITY_PATTERNS:
        if re.search(pat, low, re.I):
            found.add(label)
    # Include distinctive acronyms/tokens (>=4 chars) not in stopwords
    for tok in re.findall(r"\b[a-z][a-z0-9]{3,}\b", low):
        if tok in _ENTITY_STOPWORDS:
            continue
        if tok in ("bank", "banks", "rail", "cars", "data", "tech", "govt", "deal", "apps", "free", "power", "work", "works", "using", "across", "during", "through", "without"):
            continue
        found.add(tok)
    return found


def pick_diverse_evergreen_topic(
    pool: Sequence[Tuple[str, str]],
    recent_jobs: Sequence[Dict[str, Any]],
    *,
    cooldown_window: int = 10,
    seen_topics: Optional[Sequence[str]] = None,
    dup_checker: Optional[Any] = None,
) -> Optional[Tuple[str, str]]:
    """Select an Evergreen Bank topic avoiding core entities used in the last `cooldown_window` videos
    and rotating evenly across the 6 target niches."""
    active_recent = [
        r for r in (recent_jobs or [])
        if isinstance(r, dict)
        and str(r.get("status") or "").strip().lower() in ("published", "scheduled", "awaiting_approval", "claimed_local", "pending", "approved")
    ][:15]

    blocked_entities: set[str] = set()
    for r in active_recent[:max(1, int(cooldown_window))]:
        blocked_entities.update(extract_core_entities(str(r.get("topic") or "")))

    niche_counts: Dict[str, int] = {n: 0 for n in EVERGREEN_ROTATION_NICHES}
    niche_last_pos: Dict[str, int] = {n: 999 for n in EVERGREEN_ROTATION_NICHES}
    for idx, r in enumerate(active_recent):
        nn = normalize_evergreen_niche(str(r.get("niche") or ""))
        if nn in niche_counts:
            niche_counts[nn] += 1
            niche_last_pos[nn] = min(niche_last_pos[nn], idx)

    all_seen = [str(x or "") for x in (seen_topics or []) if x]
    eligible: List[Tuple[str, str, str]] = []
    for cand_topic, cand_niche in pool:
        if dup_checker and any(dup_checker(cand_topic, prev) for prev in all_seen):
            continue
        cand_ents = extract_core_entities(cand_topic)
        # Hard entity overlap check (canonical pattern keys take strict priority; reject any shared canonical entity or >=2 token overlap)
        canonical_keys = {lbl for lbl, _ in _CORE_ENTITY_PATTERNS}
        if (cand_ents & blocked_entities) & canonical_keys:
            continue
        norm_n = normalize_evergreen_niche(cand_niche)
        eligible.append((cand_topic, cand_niche, norm_n))

    if not eligible:
        return None

    # Sort by least-represented niche in last 15 jobs, then least-recently-used niche
    eligible.sort(key=lambda item: (niche_counts.get(item[2], 0), -niche_last_pos.get(item[2], 999)))
    return eligible[0][0], eligible[0][1]
