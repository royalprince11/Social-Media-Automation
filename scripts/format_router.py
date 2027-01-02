"""Thermal-Safe Production Format Router (Phase v16).

Routes each topic/niche to one of 3 production tracks:
  - format_a      : Map + Card (target 15–35m, ceiling 5400s / 1.5h)
  - format_b      : Editorial Docu + 2D-to-3D (target 35–75m, ceiling 9000s / 2.5h)
  - format_c_tech : 3D Explainer — machines/space/tech/maps (target 1.5–3h, ceiling 21600s / 6h)
  - format_c_drama: Optional I2V GPU track; cleanly falls back to `format_b` when GPU unhealthy.

Enforces thermal-safe daily mix: max 1 heavy (`format_c_tech`) + 2 fast (`format_a`/`format_b`)
per IST day (configurable via `system_settings.max_heavy_3d_per_day`, default 1).
"""
from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional, Sequence

IST_TZ = timezone(timedelta(hours=5, minutes=30))

FORMATS: Dict[str, Dict[str, Any]] = {
    "format_a": {
        "id": "format_a",
        "label": "Map + Card",
        "target_min": (15, 35),
        "ceiling_sec": 5400,  # 1.5h
        "heavy": False,
    },
    "format_b": {
        "id": "format_b",
        "label": "Editorial Docu + 2D-to-3D",
        "target_min": (35, 75),
        "ceiling_sec": 9000,  # 2.5h
        "heavy": False,
    },
    "format_c_tech": {
        "id": "format_c_tech",
        "label": "3D Explainer (Blender/R3F)",
        "target_min": (90, 180),
        "ceiling_sec": 21600,  # 6h safety ceiling
        "heavy": True,
    },
    "format_c_drama": {
        "id": "format_c_drama",
        "label": "I2V GPU Drama (fallback format_b)",
        "target_min": (60, 150),
        "ceiling_sec": 14400,
        "heavy": True,
    },
}

_NICHE_ALIAS: Dict[str, str] = {
    "ai_tech": "tech_ai",
    "tech": "tech_ai",
    "history_culture": "history_untold",
    "history_archive": "history_untold",
    "space_science": "science_mystery",
    "geopolitics": "india_geopolitics",
    "finance_policy": "finance_business",
}

_HEAVY_TECH_RE = re.compile(
    r"\b(engine|rocket|isro|mars|satellite|submarine|tunnel|bridge|reactor|lithium|chip|semiconductor|"
    r"lithography|bullet\s+train|damper|turbine|jet|cutaway|inside|mechanism|physics|spacecraft|oil\s+rig|fastag|gps|radar|cable)\b",
    re.I,
)
_MAP_CARD_RE = re.compile(
    r"\b(border|strait|corridor|route|tariff|map|trade\s+deal|gdp|inflation|rate|score|match|record|ranking|list)\b",
    re.I,
)


def normalize_niche(niche: str) -> str:
    clean = re.sub(r"[^a-z0-9_]+", "_", str(niche or "breaking_news").strip().lower()).strip("_") or "breaking_news"
    return _NICHE_ALIAS.get(clean, clean)


def count_heavy_used_today_ist(
    queue_rows: Sequence[Dict[str, Any]],
    *,
    exclude_queue_id: Optional[int] = None,
    now_utc: Optional[datetime] = None,
) -> int:
    today_dk = (now_utc or datetime.now(timezone.utc)).astimezone(IST_TZ).strftime("%Y-%m-%d")
    excl_id = int(exclude_queue_id) if exclude_queue_id is not None and int(exclude_queue_id) > 0 else None
    cnt = 0
    for r in (queue_rows or []):
        if not isinstance(r, dict):
            continue
        if excl_id is not None and r.get("id") is not None:
            try:
                if int(r["id"]) == excl_id:
                    continue
            except Exception:
                pass
        st = str(r.get("status") or "").strip().lower()
        if st in ("rejected", "cancelled"):
            continue
        raw_ts = str(r.get("created_at") or r.get("completed_at") or "").strip()
        if not raw_ts:
            continue
        try:
            dt = datetime.fromisoformat(raw_ts.replace("Z", "+00:00"))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            if dt.astimezone(IST_TZ).strftime("%Y-%m-%d") != today_dk:
                continue
        except Exception:
            continue
        seo = r.get("seo_json") if isinstance(r.get("seo_json"), dict) else {}
        einst = str(r.get("edit_instructions") or "")
        if str(seo.get("format_id") or "") == "format_c_tech" or "[FORMAT:format_c_tech]" in einst:
            cnt += 1
    return cnt


def get_max_heavy_per_day(env: Dict[str, str], default: int = 1) -> int:
    try:
        from studio_v14 import job_queue
        raw = job_queue.get_setting("max_heavy_3d_per_day", default, env=env)
        val = int(raw)
        return max(0, min(5, val))
    except Exception:
        return default


def route_job_format(
    topic: str,
    niche: str,
    *,
    heavy_used_today: int = 0,
    max_heavy_per_day: int = 1,
    i2v_gpu_healthy: bool = False,
    want_drama: bool = False,
    growth_strategy: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Select thermal-safe production format & safety ceiling for a job."""
    norm_niche = normalize_niche(niche)
    t_str = str(topic or "")
    reason = "default_editorial_docu"

    if want_drama:
        if i2v_gpu_healthy:
            spec = FORMATS["format_c_drama"]
            reason = "i2v_gpu_healthy"
        else:
            spec = FORMATS["format_b"]
            reason = "drama_fallback_no_i2v_gpu"
    else:
        wants_heavy_3d = (
            norm_niche in ("tech_ai", "science_mystery")
            or bool(_HEAVY_TECH_RE.search(t_str))
        )
        if wants_heavy_3d:
            if int(heavy_used_today) < int(max_heavy_per_day):
                spec = FORMATS["format_c_tech"]
                reason = "heavy_3d_explainer_slot_available"
            else:
                spec = FORMATS["format_b"]
                reason = f"heavy_cap_reached({heavy_used_today}/{max_heavy_per_day})_routed_to_format_b"
        elif norm_niche in ("breaking_news", "cricket_sports", "finance_business", "india_geopolitics") and _MAP_CARD_RE.search(t_str):
            spec = FORMATS["format_a"]
            reason = "fast_map_or_card_news"
        elif norm_niche in ("breaking_news", "cricket_sports"):
            spec = FORMATS["format_a"]
            reason = "fast_turnaround_niche"
        else:
            spec = FORMATS["format_b"]
            reason = "editorial_docu_2d_to_3d"

    gs_slots = None
    if isinstance(growth_strategy, dict) and isinstance(growth_strategy.get("recommended_slots_ist"), list):
        gs_slots = growth_strategy["recommended_slots_ist"]

    return {
        "format_id": spec["id"],
        "label": spec["label"],
        "niche": norm_niche,
        "heavy": bool(spec["heavy"]),
        "ceiling_sec": int(spec["ceiling_sec"]),
        "target_min": spec["target_min"],
        "reason": reason,
        "recommended_slots_ist": gs_slots or ["09:00", "13:30", "19:30"],
    }
