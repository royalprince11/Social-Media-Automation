"""1,680 Fixed, Scenario-Matched 2D Animation Presets (ANIM-0001 .. ANIM-1680).

Backed by deterministic, frame-synced Remotion libraries already installed:
  - lucide-react (MIT vector icons)
  - @remotion/paths (evolvePath SVG stroke drawing)
  - @remotion/shapes (geometric polygons & stars)
  - @remotion/noise (2D procedural ambient motion)
  - roughjs (hand-drawn editorial ink circles & marks)
"""
from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

ROOT_DIR = Path(__file__).resolve().parent.parent
LOTTIE_OFFLINE_DIR = ROOT_DIR / "engines" / "remotion_studio" / "public" / "lottie"

# Curated offline pack of Apache-2.0 Noto Animated Emoji Lottie assets mapped per scenario.
SCENARIO_LOTTIE_MAP: Dict[str, Tuple[str, ...]] = {
    "finance_hike": ("lottie/chart_up.json", "lottie/coin.json", "lottie/hundred.json"),
    "finance_cut": ("lottie/chart_down.json", "lottie/money_wings.json", "lottie/coin.json"),
    "inflation": ("lottie/fire.json", "lottie/shopping_cart.json", "lottie/thermometer.json"),
    "banking_rates": ("lottie/coin.json", "lottie/money_wings.json", "lottie/gem.json"),
    "stock_surge": ("lottie/chart_up.json", "lottie/bar_chart.json", "lottie/rocket.json"),
    "stock_crash": ("lottie/chart_down.json", "lottie/warning.json", "lottie/siren.json"),
    "sebi_investing": ("lottie/shield.json", "lottie/alert.json", "lottie/coin.json"),
    "real_estate": ("lottie/house.json", "lottie/coin.json", "lottie/chart_up.json"),
    "home_loan": ("lottie/house.json", "lottie/coin.json", "lottie/chart_up.json"),
    "breaking_alert": ("lottie/siren.json", "lottie/bell.json", "lottie/megaphone.json"),
    "history_archive": ("lottie/hourglass.json", "lottie/camera_flash.json", "lottie/clapper.json"),
    "rescue_disaster": ("lottie/siren.json", "lottie/construction.json", "lottie/check_mark.json"),
    "tech_ai": ("lottie/robot.json", "lottie/brain.json", "lottie/laptop.json"),
    "cyber_security": ("lottie/lock.json", "lottie/warning.json", "lottie/eyes.json"),
    "space_science": ("lottie/rocket.json", "lottie/planet.json", "lottie/flying_saucer.json"),
    "geopolitics": ("lottie/globe_asia.json", "lottie/globe_eu.json", "lottie/globe_americas.json"),
    "war_defense": ("lottie/target.json", "lottie/collision.json", "lottie/airplane.json"),
    "court_law": ("lottie/scales.json", "lottie/warning.json", "lottie/handshake.json"),
    "election_politics": ("lottie/megaphone.json", "lottie/globe_asia.json", "lottie/star.json"),
    "crime_scam": ("lottie/eyes.json", "lottie/skull.json", "lottie/warning.json"),
    "health_medical": ("lottie/heart_beat.json", "lottie/microbe.json", "lottie/brain.json"),
    "sports_win": ("lottie/trophy.json", "lottie/cricket.json", "lottie/medal.json"),
    "energy_oil": ("lottie/lightning.json", "lottie/fuel.json", "lottie/battery.json"),
    "climate_weather": ("lottie/tornado.json", "lottie/rain_cloud.json", "lottie/thermometer.json"),
    "startup_business": ("lottie/lightbulb.json", "lottie/rocket.json", "lottie/gear.json"),
    "transport_infra": ("lottie/airplane.json", "lottie/construction.json", "lottie/gear.json"),
    "data_analytics": ("lottie/bar_chart.json", "lottie/chart_up.json", "lottie/laptop.json"),
    "timeline_milestone": ("lottie/hourglass.json", "lottie/alarm_clock.json", "lottie/bell.json"),
    "quote_expert": ("lottie/speech_bubble.json", "lottie/graduation.json", "lottie/lightbulb.json"),
    "verdict_conclusion": ("lottie/check_mark.json", "lottie/star.json", "lottie/target.json"),
}


def resolve_scenario_lottie(scenario_id: str, beat_idx: int = 0) -> str:
    """Return a validated relative public/ path for an offline Apache-2.0 Lottie JSON asset."""
    cands = SCENARIO_LOTTIE_MAP.get(scenario_id) or ("lottie/sparkles.json",)
    ordered = list(cands[beat_idx % len(cands):]) + list(cands[:beat_idx % len(cands)])
    for rel in ordered:
        fname = rel.split("/", 1)[-1]
        if (LOTTIE_OFFLINE_DIR / fname).is_file():
            return rel
    if (LOTTIE_OFFLINE_DIR / "sparkles.json").is_file():
        return "lottie/sparkles.json"
    return ordered[0]


def get_lottie_catalog_summary() -> Dict[str, Any]:
    """Return offline Lottie bundle inventory and scenario coverage."""
    files = sorted(p.name for p in LOTTIE_OFFLINE_DIR.glob("*.json") if p.name != "manifest.json") if LOTTIE_OFFLINE_DIR.is_dir() else []
    return {
        "offline_dir": str(LOTTIE_OFFLINE_DIR),
        "asset_count": len(files),
        "scenarios_mapped": len(SCENARIO_LOTTIE_MAP),
        "assets": files,
    }

MOTION_ENGINES: Tuple[str, ...] = (
    "arrow_surge",
    "radar_ping",
    "stamp_slam",
    "stroke_draw",
    "pulse_ring",
    "gauge_sweep",
    "spark_burst",
    "waveform",
    "crosshair_lock",
    "flip_badge",
    "shake_alert",
    "orbit_spin",
)

TRANSITIONS: Tuple[str, ...] = (
    "wipe_right",
    "wipe_left",
    "wipe_up",
    "wipe_down",
    "diagonal_slash",
    "shutter_h",
    "shutter_v",
    "iris_open",
    "blinds",
    "paper_flash",
    "diamond_wipe",
    "corner_fold",
)

# 28 scenarios x 5 verified Lucide icons = 140 slots; 140 x 12 engines = 1,680 fixed presets
SCENARIOS: List[Dict[str, Any]] = [
    {
        "id": "finance_hike", "label": "RATE HIKE", "ambient": "rising_bars",
        "keywords": r"\b(hike|hiked|raise|raised|increase|jump|tightening|repo rate|bps|basis points|costlier|higher emi|up to)\b",
        "icons": ("TrendingUp", "ArrowUpRight", "Percent", "Landmark", "Gauge"),
        "pref_engines": ("arrow_surge", "gauge_sweep", "stamp_slam", "shake_alert"),
    },
    {
        "id": "finance_cut", "label": "RATE CUT", "ambient": "falling_grid",
        "keywords": r"\b(rate cut|repo cut|bps cut|tax cut|slash|slashed|price drop|rate drop|cheaper|relief|easing|savings)\b",
        "icons": ("TrendingDown", "ArrowDownRight", "Percent", "PiggyBank", "Wallet"),
        "pref_engines": ("arrow_surge", "flip_badge", "gauge_sweep", "pulse_ring"),
    },
    {
        "id": "inflation", "label": "INFLATION", "ambient": "heat_waves",
        "keywords": r"\b(inflation|cpi|wpi|expensive|price rise|prices|breach|stagflation|cost of living|grocery|महंगाई)\b",
        "icons": ("Flame", "ShoppingCart", "Thermometer", "CircleAlert", "TrendingUp"),
        "pref_engines": ("shake_alert", "gauge_sweep", "pulse_ring", "stamp_slam"),
    },
    {
        "id": "banking_rates", "label": "BANKING", "ambient": "dot_matrix",
        "keywords": r"\b(bank|banks|rbi|reserve bank|fd|fixed deposit|sdf|msf|crr|slr|credit|debit|deposit|lending|saver|borrower)\b",
        "icons": ("Landmark", "Vault", "Banknote", "CreditCard", "Coins"),
        "pref_engines": ("stroke_draw", "flip_badge", "pulse_ring", "spark_burst"),
    },
    {
        "id": "stock_surge", "label": "MARKETS", "ambient": "spark_lines",
        "keywords": r"\b(nifty|sensex|stock|stocks|market|rally|surge|bull|ipo|equity|share|investor|bse|nse)\b",
        "icons": ("ChartLine", "ChartColumn", "TrendingUp", "Briefcase", "IndianRupee"),
        "pref_engines": ("arrow_surge", "spark_burst", "stroke_draw", "gauge_sweep"),
    },
    {
        "id": "stock_crash", "label": "CRASH", "ambient": "glitch_lines",
        "keywords": r"\b(crash|plunge|tumble|bear|selloff|meltdown|loss|wipeout|recession|collapse)\b",
        "icons": ("TrendingDown", "AlertTriangle", "ChartColumn", "Activity", "Flame"),
        "pref_engines": ("shake_alert", "crosshair_lock", "stamp_slam", "pulse_ring"),
    },
    {
        "id": "sebi_investing", "label": "INVESTOR ALERT", "ambient": "editorial_rules",
        "keywords": r"\b(sebi|scam|fraud|ponzi|unregulated|fractional|misleading|investor warning|regulator|penalty|fine|insider trading|advisory|money laundering|ed raid|cbi|सेबी|धोखा|फ्रॉड)\b",
        "icons": ("ShieldAlert", "Scale", "AlertTriangle", "FileWarning", "Landmark"),
        "pref_engines": ("crosshair_lock", "stamp_slam", "stroke_draw", "pulse_ring"),
    },
    {
        "id": "real_estate", "label": "REAL ESTATE", "ambient": "blueprint_grid",
        "keywords": r"\b(real estate|property|reit|reits|commercial building|office space|plot|land|builder|rera|housing project|apartment|flat price|rental yield|प्रॉपर्टी|रियल एस्टेट)\b",
        "icons": ("Building2", "MapPin", "KeyRound", "Landmark", "TrendingUp"),
        "pref_engines": ("stroke_draw", "flip_badge", "pulse_ring", "gauge_sweep"),
    },
    {
        "id": "home_loan", "label": "HOME LOAN", "ambient": "blueprint_grid",
        "keywords": r"\b(home loan|mortgage|emi|interest rate|borrower|down payment|loan tenure|होम लोन|ईएमआई)\b",
        "icons": ("Home", "KeyRound", "Calculator", "Receipt", "Building2"),
        "pref_engines": ("stroke_draw", "flip_badge", "shake_alert", "gauge_sweep"),
    },
    {
        "id": "breaking_alert", "label": "BREAKING", "ambient": "scan_rings",
        "keywords": r"\b(breaking|urgent|alert|shock|shocking|headline|update|latest|today|announced|flash|बड़ी खबर)\b",
        "icons": ("Siren", "Bell", "Megaphone", "Radio", "Zap"),
        "pref_engines": ("shake_alert", "radar_ping", "pulse_ring", "stamp_slam"),
    },
    {
        "id": "history_archive", "label": "ARCHIVE", "ambient": "editorial_rules",
        "keywords": r"\b(history|historical|ancient|19\d{2}|18\d{2}|empire|dynasty|century|archive|archival|legacy|heritage|इतिहास)\b",
        "icons": ("ScrollText", "History", "BookOpen", "Newspaper", "Hourglass"),
        "pref_engines": ("stroke_draw", "stamp_slam", "flip_badge", "pulse_ring"),
    },
    {
        "id": "rescue_disaster", "label": "RESCUE", "ambient": "radar_grid",
        "keywords": r"\b(rescue|trapped|miner|mine|flood|earthquake|disaster|tunnel|emergency|saved|survivor|collapse|रानीगंज|मज़दूर)\b",
        "icons": ("HardHat", "LifeBuoy", "ShieldCheck", "Siren", "Compass"),
        "pref_engines": ("radar_ping", "crosshair_lock", "pulse_ring", "stamp_slam"),
    },
    {
        "id": "tech_ai", "label": "TECH & AI", "ambient": "circuit_nodes",
        "keywords": r"\b(ai|artificial intelligence|llm|gpt|gemini|chip|semiconductor|gpu|cpu|quantum|software|algorithm|robot|model)\b",
        "icons": ("Cpu", "Brain", "Bot", "Sparkles", "Microchip"),
        "pref_engines": ("orbit_spin", "spark_burst", "stroke_draw", "radar_ping"),
    },
    {
        "id": "cyber_security", "label": "SECURITY", "ambient": "scan_rings",
        "keywords": r"\b(hack|hacker|cyber|breach|malware|ransomware|privacy|data leak|password|encryption|security)\b",
        "icons": ("ShieldAlert", "Lock", "Key", "Fingerprint", "Terminal"),
        "pref_engines": ("crosshair_lock", "shake_alert", "radar_ping", "stroke_draw"),
    },
    {
        "id": "space_science", "label": "SPACE", "ambient": "star_orbit",
        "keywords": r"\b(space|isro|nasa|rocket|satellite|orbit|moon|mars|planet|galaxy|telescope|chandrayaan|gaganyaan|astronaut)\b",
        "icons": ("Rocket", "Satellite", "Orbit", "Telescope", "Sparkles"),
        "pref_engines": ("orbit_spin", "arrow_surge", "spark_burst", "radar_ping"),
    },
    {
        "id": "geopolitics", "label": "GLOBAL", "ambient": "radar_grid",
        "keywords": r"\b(global|world|country|nation|treaty|summit|diplomacy|border|trade|tariff|un|g20|sanctions|supply chain)\b",
        "icons": ("Globe", "Compass", "MapPin", "Flag", "Navigation"),
        "pref_engines": ("orbit_spin", "radar_ping", "crosshair_lock", "stroke_draw"),
    },
    {
        "id": "war_defense", "label": "DEFENSE", "ambient": "radar_grid",
        "keywords": r"\b(war|army|military|missile|strike|attack|defense|navy|air force|drone|conflict|ceasefire|weapon)\b",
        "icons": ("Crosshair", "Radar", "Shield", "Swords", "Plane"),
        "pref_engines": ("crosshair_lock", "radar_ping", "shake_alert", "stamp_slam"),
    },
    {
        "id": "court_law", "label": "VERDICT", "ambient": "editorial_rules",
        "keywords": r"\b(court|supreme court|judge|verdict|law|legal|case|trial|ban|constitution|arrest|petition|bail)\b",
        "icons": ("Scale", "Gavel", "FileText", "ShieldCheck", "Landmark"),
        "pref_engines": ("stamp_slam", "stroke_draw", "flip_badge", "pulse_ring"),
    },
    {
        "id": "election_politics", "label": "POLITICS", "ambient": "dot_matrix",
        "keywords": r"\b(election|vote|voter|parliament|minister|pm|govt|government|policy|party|bill|budget|campaign)\b",
        "icons": ("Vote", "Landmark", "Users", "Flag", "Megaphone"),
        "pref_engines": ("stamp_slam", "spark_burst", "flip_badge", "pulse_ring"),
    },
    {
        "id": "crime_scam", "label": "EXPOSED", "ambient": "glitch_lines",
        "keywords": r"\b(scam|fraud|crime|exposed|corruption|bribe|laundering|mafia|murder|mystery|secret|investigation|leak)\b",
        "icons": ("FileWarning", "Search", "Eye", "Skull", "AlertTriangle"),
        "pref_engines": ("crosshair_lock", "stamp_slam", "shake_alert", "radar_ping"),
    },
    {
        "id": "health_medical", "label": "HEALTH", "ambient": "pulse_wave",
        "keywords": r"\b(health|medical|doctor|hospital|disease|vaccine|virus|heart|cancer|brain|diet|fitness|sleep|study)\b",
        "icons": ("HeartPulse", "Activity", "Stethoscope", "Pill", "ShieldPlus"),
        "pref_engines": ("pulse_ring", "waveform", "stroke_draw", "gauge_sweep"),
    },
    {
        "id": "sports_win", "label": "SPORTS", "ambient": "spark_lines",
        "keywords": r"\b(cricket|football|ipl|world cup|match|goal|wicket|medal|olympic|champion|trophy|record|athlete|win)\b",
        "icons": ("Trophy", "Medal", "Award", "Target", "Flame"),
        "pref_engines": ("spark_burst", "arrow_surge", "stamp_slam", "flip_badge"),
    },
    {
        "id": "energy_oil", "label": "ENERGY", "ambient": "heat_waves",
        "keywords": r"\b(oil|crude|petrol|diesel|gas|fuel|energy|power|solar|nuclear|coal|electricity|grid|opec|तेल)\b",
        "icons": ("Fuel", "Zap", "Flame", "Factory", "Sun"),
        "pref_engines": ("gauge_sweep", "pulse_ring", "shake_alert", "rising_bars" if False else "spark_burst"),
    },
    {
        "id": "climate_weather", "label": "CLIMATE", "ambient": "dot_matrix",
        "keywords": r"\b(climate|weather|rain|monsoon|cyclone|storm|heatwave|pollution|aqi|carbon|environment|green|forest)\b",
        "icons": ("CloudRain", "Wind", "Thermometer", "Leaf", "Waves"),
        "pref_engines": ("orbit_spin", "waveform", "pulse_ring", "stroke_draw"),
    },
    {
        "id": "startup_business", "label": "BUSINESS", "ambient": "rising_bars",
        "keywords": r"\b(startup|company|ceo|founder|revenue|profit|billion|million|deal|merger|brand|economy|gdp|growth)\b",
        "icons": ("Briefcase", "Building2", "Rocket", "ChartPie", "Lightbulb"),
        "pref_engines": ("arrow_surge", "flip_badge", "spark_burst", "stroke_draw"),
    },
    {
        "id": "transport_infra", "label": "INFRA", "ambient": "blueprint_grid",
        "keywords": r"\b(train|railway|metro|highway|bridge|airport|flight|ev|car|ship|port|bullet train|infrastructure)\b",
        "icons": ("TrainFront", "Plane", "Ship", "Truck", "Route"),
        "pref_engines": ("arrow_surge", "stroke_draw", "crosshair_lock", "radar_ping"),
    },
    {
        "id": "data_analytics", "label": "DATA", "ambient": "dot_matrix",
        "keywords": r"\b(data|stats|statistics|chart|report|survey|number|metric|specs|technical|index|ratio|comparison|vs)\b",
        "icons": ("ChartColumn", "ChartPie", "Database", "SlidersHorizontal", "Calculator"),
        "pref_engines": ("stroke_draw", "gauge_sweep", "flip_badge", "waveform"),
    },
    {
        "id": "timeline_milestone", "label": "TIMELINE", "ambient": "editorial_rules",
        "keywords": r"\b(timeline|year|years|decade|since|milestone|chronology|evolution|phase|step|first time|2024|2025|2026)\b",
        "icons": ("Calendar", "Clock", "Timer", "Hourglass", "Milestone"),
        "pref_engines": ("stroke_draw", "flip_badge", "pulse_ring", "stamp_slam"),
    },
    {
        "id": "quote_expert", "label": "INSIGHT", "ambient": "pulse_wave",
        "keywords": r"\b(expert|experts|economist|analyst|said|says|warned|warning|view|opinion|quote|interview|विशेषज्ञ)\b",
        "icons": ("Quote", "Mic", "MessageSquare", "UserCheck", "BookOpen"),
        "pref_engines": ("waveform", "stroke_draw", "flip_badge", "pulse_ring"),
    },
    {
        "id": "verdict_conclusion", "label": "TAKEAWAY", "ambient": "spark_lines",
        "keywords": r"\b(conclusion|verdict|summary|finally|future|outlook|prepare|plan|check|tip|lesson|remember|तैयार|निष्कर्ष)\b",
        "icons": ("CircleCheck", "Bookmark", "Star", "Lightbulb", "Compass"),
        "pref_engines": ("spark_burst", "stamp_slam", "flip_badge", "pulse_ring"),
    },
]

_COMPILED_RE = [(sc, re.compile(sc["keywords"], re.I)) for sc in SCENARIOS]


def build_1680_catalog() -> List[Dict[str, str]]:
    catalog: List[Dict[str, str]] = []
    idx = 1
    for sc in SCENARIOS:
        for icon in sc["icons"]:
            for engine in MOTION_ENGINES:
                catalog.append({
                    "id": f"ANIM-{idx:04d}",
                    "scenario": sc["id"],
                    "label": sc["label"],
                    "icon": icon,
                    "engine": engine,
                    "ambient": sc["ambient"],
                    "lottie_file": resolve_scenario_lottie(sc["id"], idx),
                })
                idx += 1
    return catalog


ANIMATION_CATALOG_1680: List[Dict[str, str]] = build_1680_catalog()
_LOOKUP: Dict[Tuple[str, str, str], Dict[str, str]] = {
    (it["scenario"], it["icon"], it["engine"]): it for it in ANIMATION_CATALOG_1680
}


def all_unique_icons() -> List[str]:
    seen: List[str] = []
    for sc in SCENARIOS:
        for ic in sc["icons"]:
            if ic not in seen:
                seen.append(ic)
    return seen


def match_scenario_animation(
    text: str,
    slot: str = "proof",
    archetype: str = "real_photo",
    beat_idx: int = 0,
    used_engines: Optional[Set[str]] = None,
    used_transitions: Optional[Set[str]] = None,
) -> Dict[str, str]:
    """Deterministically pick a unique ANIM-XXXX preset + non-repeating transition for a beat."""
    blob = str(text or "")
    best_sc = SCENARIOS[24]  # data_analytics default
    best_score = 0

    for sc, rx in _COMPILED_RE:
        hits = len(rx.findall(blob))
        if hits > best_score:
            best_score = hits
            best_sc = sc

    # Slot / archetype fallback when keywords didn't match strongly
    if best_score == 0:
        sl = str(slot or "").lower()
        ar = str(archetype or "").lower()
        fallback_map = {
            "hook": "breaking_alert",
            "outro": "verdict_conclusion",
            "timeline": "timeline_milestone",
            "geo": "geopolitics",
            "quote": "quote_expert",
            "data": "data_analytics",
            "compare": "data_analytics",
            "archival": "history_archive",
            "news": "breaking_alert",
        }
        target_id = fallback_map.get(sl) or (
            "timeline_milestone" if ar == "timeline_reveal" else
            "geopolitics" if ar == "map_zoom" else
            "quote_expert" if ar == "proof_card" else
            "data_analytics"
        )
        for sc in SCENARIOS:
            if sc["id"] == target_id:
                best_sc = sc
                break

    h = int(hashlib.sha256(f"{beat_idx}:{best_sc['id']}:{blob[:48]}".encode("utf-8", errors="ignore")).hexdigest()[:8], 16)
    icon = best_sc["icons"][(beat_idx + h) % len(best_sc["icons"])]

    # Pick a motion engine not recently used
    u_eng = used_engines if used_engines is not None else set()
    pref = list(best_sc.get("pref_engines") or ()) + list(MOTION_ENGINES)
    chosen_engine = next((e for e in pref if e not in u_eng), MOTION_ENGINES[beat_idx % len(MOTION_ENGINES)])
    u_eng.add(chosen_engine)
    if len(u_eng) >= len(MOTION_ENGINES):
        u_eng.clear()
        u_eng.add(chosen_engine)

    # Pick a transition not recently used
    u_tr = used_transitions if used_transitions is not None else set()
    tr_order = TRANSITIONS[beat_idx % len(TRANSITIONS):] + TRANSITIONS[:beat_idx % len(TRANSITIONS)]
    chosen_tr = next((t for t in tr_order if t not in u_tr), TRANSITIONS[beat_idx % len(TRANSITIONS)])
    u_tr.add(chosen_tr)
    if len(u_tr) >= len(TRANSITIONS):
        u_tr.clear()
        u_tr.add(chosen_tr)

    entry = dict(_LOOKUP[(best_sc["id"], icon, chosen_engine)])
    entry["transition"] = chosen_tr
    entry["lottie_file"] = resolve_scenario_lottie(best_sc["id"], beat_idx)
    return entry