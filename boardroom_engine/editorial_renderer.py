"""Editorial Real-Media Renderer backed by Remotion `V2ShortStudio` (Zero 3D Mix)."""
from __future__ import annotations

import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

import httpx
from PIL import Image

from .brains import load_env
from .cutout_helper import generate_subject_cutout
from .scrapers import is_historical_topic
from .animations_1600 import match_scenario_animation
from .commander import diagnose_and_report_incident, send_telegram_alert, send_telegram_video
from .templates_250 import (
    FORBIDDEN_3D_ARCHETYPES,
    MASTER_STYLE_PRESETS,
    pick_video_profile,
    resolve_master_style,
    sanitize_archetype,
)

ROOT_DIR = Path(__file__).resolve().parent.parent
REMOTION_DIR = ROOT_DIR / "engines" / "remotion_studio"
PUBLIC_V2 = REMOTION_DIR / "public" / "v2_assets"
BOARDROOM_OUT = ROOT_DIR / "boardroom_output"

if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from v2_studio.voice_engine import find_ffmpeg, resolve_gemini_voice_name, synthesize_v2_audio

THEME_PRESETS: Dict[str, Dict[str, Any]] = {
    k: {
        "master_style": k,
        "architecture": v["architecture"],
        "palette": v["palette_id"],
        "bgm_track": "epic_editorial",
        "caption_engine": v["caption_engine"],
        "motion_pack": v["motion_pack"],
        "header_style": v["header_style"],
        "is_light_surface": bool(v["is_light_surface"]),
        "combo_id": f"{k.upper()}-V13",
    }
    for k, v in MASTER_STYLE_PRESETS.items()
}


def _select_stage_effect(
    master_style: str,
    beat_idx: int,
    archetype: str,
    has_photo: bool,
    has_cutout: bool,
    prev_effect: str = "",
) -> str:
    if not has_photo:
        return "kinetic_type"
    if has_cutout and prev_effect != "parallax_cutout" and archetype != "split_compare":
        return "parallax_cutout"
    rot = list((MASTER_STYLE_PRESETS.get(master_style) or MASTER_STYLE_PRESETS["docu_kinetic"])["effect_rotation"])
    if archetype == "split_compare":
        pick = "diagonal_split"
    elif archetype == "proof_card" and master_style == "newspaper_noir":
        pick = "evidence_pin"
    elif archetype == "proof_card" and master_style in ("newspaper_cream", "briefing_finance"):
        pick = "torn_paper"
    elif archetype == "headline_cutout" and beat_idx == 0:
        pick = "evidence_pin" if master_style == "newspaper_noir" else ("torn_paper" if master_style == "newspaper_cream" else "fullbleed_depth")
    else:
        pick = rot[beat_idx % len(rot)]
    if pick == prev_effect:
        for i in range(len(rot)):
            cand = rot[(beat_idx + 1 + i) % len(rot)]
            if cand != prev_effect:
                pick = cand
                break
    return pick

_NOIR_TOPIC_RE = re.compile(
    r"\b(crime|scam|fraud|exposed|murder|arrest|heist|mystery|conspiracy|spy|espionage|war|missile|conflict|cartel|mafia|underworld|geopolitics|secret|classified|leak|forensic|noir)\b",
    re.I,
)
_NEWS_HISTORY_TOPIC_RE = re.compile(
    r"\b(breaking news|archive|archival|historical|history|ancient|empire|dynasty|colonial|newspaper|broadsheet|1[0-9]{3})\b",
    re.I,
)


def _auto_select_newspaper_theme(topic: str, mood: str) -> Optional[str]:
    """Return 'newspaper_noir' or 'newspaper_cream' for noir/crime/archival press topics, else None."""
    m = str(mood or "").strip().lower()
    t = str(topic or "").strip()
    if m in ("investigative", "geopolitics", "crime", "crime_scam", "crime_mystery") or _NOIR_TOPIC_RE.search(t):
        return "newspaper_noir"
    if m in ("archival_press", "historical_docu", "history_untold") or is_historical_topic(t) or _NEWS_HISTORY_TOPIC_RE.search(t):
        return "newspaper_cream"
    return None


def _pil_pixels(im: Image.Image) -> List[Any]:
    return list(im.get_flattened_data() if hasattr(im, "get_flattened_data") else im.getdata())


def _single_dhash(im: Image.Image) -> int:
    g = im.convert("L").resize((9, 8), Image.Resampling.LANCZOS)
    px = _pil_pixels(g)
    bits = 0
    for r in range(8):
        row_off = r * 9
        for c in range(8):
            bits = (bits << 1) | (1 if px[row_off + c] > px[row_off + c + 1] else 0)
    return bits


def _compute_image_fingerprints(img_path: Path) -> Tuple[str, Optional[Tuple[int, int]]]:
    """Return (sha256_bytes_hash, (full_64bit_dhash, center80_64bit_dhash)) to catch cropped duplicates."""
    try:
        raw_sha = hashlib.sha256(img_path.read_bytes()).hexdigest()
    except Exception:
        raw_sha = ""
    dh_pair: Optional[Tuple[int, int]] = None
    try:
        with Image.open(img_path) as im:
            rgb = im.convert("RGB")
            w, h = rgb.size
            mx, my = int(w * 0.10), int(h * 0.10)
            ctr = rgb.crop((mx, my, max(mx + 16, w - mx), max(my + 16, h - my)))
            dh_pair = (_single_dhash(rgb), _single_dhash(ctr))
    except Exception:
        dh_pair = None
    return raw_sha, dh_pair


def _dhash_pair_matches(a: Optional[Any], b: Optional[Any], threshold: int = 11) -> bool:
    if a is None or b is None:
        return False
    if isinstance(a, tuple) and isinstance(b, tuple):
        return (a[0] ^ b[0]).bit_count() <= threshold or (a[1] ^ b[1]).bit_count() <= threshold
    if isinstance(a, int) and isinstance(b, int):
        return (a ^ b).bit_count() <= threshold
    if isinstance(a, tuple) and isinstance(b, int):
        return (a[0] ^ b).bit_count() <= threshold or (a[1] ^ b).bit_count() <= threshold
    if isinstance(a, int) and isinstance(b, tuple):
        return (a ^ b[0]).bit_count() <= threshold or (a ^ b[1]).bit_count() <= threshold
    return False


def _is_duplicate_photo_hash(
    img_path: Path,
    used_photo_hashes: Set[str],
    used_photo_dhashes: List[Any],
    dhash_threshold: int = 11,
) -> Tuple[bool, str, Optional[Tuple[int, int]]]:
    """Check exact SHA256 plus full & center-crop perceptual dHash against committed photos."""
    sha, dh = _compute_image_fingerprints(img_path)
    if sha and sha in used_photo_hashes:
        return True, sha, dh
    if dh is not None:
        for prev in used_photo_dhashes:
            if _dhash_pair_matches(dh, prev, threshold=dhash_threshold):
                return True, sha, dh
    return False, sha, dh


def _register_photo_hash(sha: str, dh: Optional[Any], used_photo_hashes: Set[str], used_photo_dhashes: List[Any]) -> None:
    if sha:
        used_photo_hashes.add(sha)
    if dh is not None:
        used_photo_dhashes.append(dh)


def _pick_bgm_for_profile(mood: str, topic: str, theme_key: str, architecture: str) -> str:
    """Map the 5 existing local MP3 tracks in assets/bgm/generated_v2/ across niches."""
    m = str(mood or "").lower()
    t = str(topic or "").lower()
    tk = str(theme_key or "").lower()
    ar = str(architecture or "").lower()
    if tk == "newspaper_noir" or ar == "noir_dossier" or any(w in m for w in ("crime", "investigative")):
        return "investigative_tension"
    if any(w in m for w in ("sports", "cricket")) or re.search(r"\b(cricket|ipl|bcci|world cup|fifa|olympics|match|sports)\b", t):
        return "sports_hype"
    if any(w in m for w in ("tech", "ai", "space", "science")) or re.search(r"\b(ai|chip|quantum|isro|nasa|space|robot|tech|software)\b", t):
        return "tech_futuristic"
    if any(w in m for w in ("geopolitics", "defense", "war", "breaking")) or re.search(r"\b(war|missile|defence|defense|attack|alert|crisis|probe)\b", t):
        return "dark_tension_v7"
    return "epic_editorial"


PURE_CODED_ARCHETYPES = frozenset({
    "stat_card", "horizontal_bar_vs", "report_bars_zoom", "true_chart",
    "donut_breakdown", "tier_scale", "concept_vs", "ranked_table_zoom",
    "speedometer_gauge", "flow_blueprint", "world_clock", "calendar_blocks",
    "radar_sim", "nation_nodes", "hand_date_circle", "ai_search_highlight",
    "trajectory_sim", "map_zoom",
})

_LOCATION_COORDS: List[Tuple[Tuple[str, ...], str, str, List[float]]] = [
    (("mahabir colliery", "mahabir"), "Mahabir Colliery, Raniganj", "West Bengal, India", [87.1290, 23.6240]),
    (("raniganj", "रानीगंज"), "Raniganj", "West Bengal, India", [87.1319, 23.6214]),
    (("asansol", "bardhaman", "burdwan"), "Paschim Bardhaman", "West Bengal, India", [87.0200, 23.6800]),
    (("west bengal", "पश्चिम बंगाल"), "West Bengal", "India", [87.8550, 22.9868]),
    (("kolkata", "calcutta"), "Kolkata", "West Bengal, India", [88.3639, 22.5726]),
    (("silkyara", "uttarkashi"), "Silkyara Tunnel", "Uttarakhand, India", [78.3010, 30.7850]),
    (("delhi", "new delhi"), "New Delhi", "India", [77.2090, 28.6139]),
    (("mumbai", "bombay"), "Mumbai", "Maharashtra, India", [72.8777, 19.0760]),
    (("dhanbad", "jharia"), "Dhanbad", "Jharkhand, India", [86.4304, 23.7957]),
    (("bihar", "patna"), "Patna", "Bihar, India", [85.1376, 25.5941]),
    (("amritsar", "punjab"), "Amritsar", "Punjab, India", [74.8723, 31.6340]),
    (("bengaluru", "bangalore"), "Bengaluru", "Karnataka, India", [77.5946, 12.9716]),
    (("hyderabad", "cyberabad"), "Hyderabad", "Telangana, India", [78.4867, 17.3850]),
    (("chennai", "madras"), "Chennai", "Tamil Nadu, India", [80.2707, 13.0827]),
    (("ahmedabad", "gift city", "gandhinagar"), "GIFT City, Gujarat", "Gujarat, India", [72.6836, 23.1620]),
    (("sriharikota", "satish dhawan"), "Sriharikota", "Andhra Pradesh, India", [80.2304, 13.7199]),
    (("pune",), "Pune", "Maharashtra, India", [73.8567, 18.5204]),
    (("jaipur", "rajasthan"), "Jaipur", "Rajasthan, India", [75.7873, 26.9124]),
    (("lucknow", "uttar pradesh"), "Lucknow", "Uttar Pradesh, India", [80.9462, 26.8467]),
    (("lord's", "lords cricket", "lords"), "Lord's, London", "United Kingdom", [-0.1727, 51.5294]),
    (("london",), "London", "United Kingdom", [-0.1276, 51.5072]),
    (("silicon valley", "palo alto", "stanford", "menlo park", "cupertino"), "Silicon Valley", "California, USA", [-122.1430, 37.4419]),
    (("san francisco",), "San Francisco", "California, USA", [-122.4194, 37.7749]),
    (("new york", "wall street", "manhattan"), "New York", "USA", [-74.0060, 40.7128]),
    (("washington dc", "white house", "pentagon"), "Washington, D.C.", "USA", [-77.0369, 38.9072]),
    (("kourou", "french guiana", "guiana space"), "Kourou", "French Guiana", [-52.6838, 5.1597]),
    (("finland", "helsinki", "espoo"), "Helsinki", "Finland", [24.9384, 60.1699]),
    (("cern", "geneva", "switzerland"), "Geneva", "Switzerland", [6.1432, 46.2044]),
    (("tokyo", "japan"), "Tokyo", "Japan", [139.6917, 35.6895]),
    (("beijing", "shanghai", "china"), "Beijing", "China", [116.4074, 39.9042]),
    (("paris", "france"), "Paris", "France", [2.3522, 48.8566]),
    (("berlin", "germany"), "Berlin", "Germany", [13.4050, 52.5200]),
    (("dubai", "uae", "abu dhabi"), "Dubai", "UAE", [55.2708, 25.2048]),
    (("singapore",), "Singapore", "Singapore", [103.8198, 1.3521]),
    (("sydney", "melbourne", "australia"), "Sydney", "Australia", [151.2093, -33.8688]),
    (("rbi", "reserve bank", "sensex", "bse", "nse", "dalal street", "sebi", "nifty", "stock market", "mint road"), "Mumbai", "Maharashtra, India", [72.8335, 18.9322]),
    (("parliament", "sansad", "supreme court", "pmo", "finance ministry", "union budget", "nirmala sitharaman"), "New Delhi", "India", [77.2090, 28.6139]),
    (("isro", "chandrayaan", "gaganyaan"), "Bengaluru", "Karnataka, India", [77.5946, 12.9716]),
]

_GEOCODE_CACHE: Dict[str, Tuple[str, str, List[float]]] = {}


def _clean_eyebrow(raw: str, slot: str) -> str:
    txt = str(raw or "").strip()
    txt = re.sub(r"\b(?:ED|CUST)-\d+\b[\s·•|:-]*", "", txt, flags=re.I).strip()
    if txt.upper() in ("", "EDITORIAL", "HOOK", "NEWS", "PROOF", "DATA", "OUTRO", "ARCHIVAL"):
        labels = {
            "hook": "TRUE STORY",
            "news": "THE INCIDENT",
            "archival": "ARCHIVAL RECORD",
            "proof": "KEY EVIDENCE",
            "data": "BY THE NUMBERS",
            "compare": "THE SCALE",
            "timeline": "TIMELINE",
            "geo": "LOCATION",
            "quote": "LEGACY",
            "outro": "REMEMBERED",
        }
        return labels.get(slot.lower(), "DOCUMENTARY")
    return txt[:28].upper()


def _prepare_photo_asset(src_path: Path, dst_jpg: Path) -> Tuple[bool, int, int, float, bool]:
    try:
        with Image.open(src_path) as im:
            im = im.convert("RGB")
            w, h = im.size
            if w < 200 or h < 200:
                return False, 0, 0, 1.0, False
            max_side = 1920
            if max(w, h) > max_side:
                scale = max_side / float(max(w, h))
                im = im.resize((int(round(w * scale)), int(round(h * scale))), Image.Resampling.LANCZOS)
                w, h = im.size
            dst_jpg.parent.mkdir(parents=True, exist_ok=True)
            im.save(dst_jpg, "JPEG", quality=92)
            return True, w, h, round(w / float(max(1, h)), 4), bool(w > h * 1.05)
    except Exception:
        return False, 0, 0, 1.0, False


def _normalize_clip_cfr(src_mp4: Path, dst_mp4: Path, need_sec: float, ff: str) -> bool:
    dst_mp4.parent.mkdir(parents=True, exist_ok=True)
    dur = max(6.0, float(need_sec) + 2.5)
    try:
        r = subprocess.run(
            [
                ff, "-y", "-loglevel", "error",
                "-stream_loop", "-1",
                "-i", str(src_mp4),
                "-t", f"{dur:.2f}",
                "-vf", "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,fps=30,format=yuv420p",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
                "-g", "15", "-keyint_min", "15", "-bf", "0",
                "-movflags", "+faststart",
                "-an", str(dst_mp4),
            ],
            capture_output=True, text=True, timeout=60,
        )
        return r.returncode == 0 and dst_mp4.is_file() and dst_mp4.stat().st_size > 40_000
    except Exception:
        dst_mp4.unlink(missing_ok=True)
        return False


def _geocode_nominatim(query: str) -> Optional[Tuple[str, str, List[float]]]:
    q = re.sub(r"\b(map|location|archive|photo|19\d{2}|20\d{2})\b", " ", str(query or ""), flags=re.I).strip()
    q = re.sub(r"\s+", " ", q)
    if len(q) < 3:
        return None
    if q.lower() in _GEOCODE_CACHE:
        return _GEOCODE_CACHE[q.lower()]
    try:
        r = httpx.get(
            "https://nominatim.openstreetmap.org/search",
            params={"q": q, "format": "json", "limit": 1},
            headers={"User-Agent": "ShortsEmpireStudio/1.0 (https://github.com/royalprince11/Social-Media-Automation)"},
            timeout=5,
        )
        if r.status_code == 200 and r.json():
            hit = r.json()[0]
            lat, lon = float(hit["lat"]), float(hit["lon"])
            parts = [p.strip() for p in str(hit.get("display_name") or q).split(",") if p.strip()]
            loc = parts[0] if parts else q
            reg = ", ".join(parts[-2:]) if len(parts) >= 2 else ""
            res = (loc[:36], reg[:40], [round(lon, 4), round(lat, 4)])
            _GEOCODE_CACHE[q.lower()] = res
            return res
    except Exception:
        pass
    return None


def _infer_location(
    fallback_query: str,
    location_name: str,
    map_to: str,
    topic: str,
    headline: str,
    tts_dev: str,
) -> Tuple[str, str, List[float]]:
    primary_blob = f"{location_name} | {map_to} | {fallback_query}".lower()
    full_blob = f"{primary_blob} | {topic} | {headline} | {tts_dev}".lower()

    def _hit(key: str, text: str) -> bool:
        if key.isascii():
            return bool(re.search(rf"(?<![a-z0-9]){re.escape(key)}(?![a-z0-9])", text))
        return key in text

    for blob in (primary_blob, full_blob):
        for keys, loc, reg, coords in _LOCATION_COORDS:
            if any(_hit(k, blob) for k in keys):
                return loc, reg, coords
    for cand in (location_name, map_to):
        c = str(cand or "").strip()
        if c and len(c) <= 34 and c.lower() not in ("india", "world", "earth", "global", "unknown", "space", "online"):
            geo = _geocode_nominatim(c)
            if geo:
                return geo
    if _hit("india", primary_blob) or _hit("bharat", primary_blob):
        return "India", "South Asia", [78.9629, 20.5937]
    return "", "", []


def _fetch_satellite_tile_grid(lon: float, lat: float, out_jpg: Path, zoom: int = 12) -> bool:
    """Download a 3x5 ArcGIS World_Imagery tile grid and crop exact 9:16 centered on (lon, lat)."""
    n = 2 ** zoom
    tx_f = ((lon + 180.0) / 360.0) * n
    lat_rad = math.radians(max(-85.0, min(85.0, lat)))
    ty_f = ((1.0 - math.log(math.tan(lat_rad) + 1.0 / math.cos(lat_rad)) / math.pi) / 2.0) * n
    tx, ty = int(tx_f), int(ty_f)

    def _get_tile(coords: Tuple[int, int]) -> Tuple[int, int, Optional[Image.Image]]:
        dx, dy = coords
        u = f"https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{zoom}/{ty + dy}/{tx + dx}"
        try:
            r = httpx.get(u, headers={"User-Agent": "ShortsEmpireStudio/1.0"}, timeout=6)
            if r.status_code == 200 and len(r.content) > 1500:
                return dx, dy, Image.open(BytesIO(r.content)).convert("RGB")
        except Exception:
            pass
        return dx, dy, None

    grid = [(dx, dy) for dy in range(-2, 3) for dx in range(-1, 2)]
    canvas = Image.new("RGB", (768, 1280), (14, 24, 34))
    ok_cnt = 0
    with ThreadPoolExecutor(max_workers=8) as pool:
        for dx, dy, im in pool.map(_get_tile, grid):
            if im is not None:
                canvas.paste(im.resize((256, 256)), ((dx + 1) * 256, (dy + 2) * 256))
                ok_cnt += 1

    if ok_cnt < 10:
        return False

    px = int(round((tx_f - (tx - 1)) * 256))
    py = int(round((ty_f - (ty - 2)) * 256))
    hw, hh = 240, 426
    cropped = canvas.crop((px - hw, py - hh, px + hw, py + hh))
    out_jpg.parent.mkdir(parents=True, exist_ok=True)
    cropped.resize((1080, 1920), Image.Resampling.LANCZOS).save(out_jpg, "JPEG", quality=92)
    return True


def _extract_compare_bars(headline: str, tts_text: str) -> List[Dict[str, Any]]:
    nums = [float(n.replace(",", "")) for n in re.findall(r"\b\d+(?:,\d+)*(?:\.\d+)?\b", f"{headline} {tts_text}")]
    nums = [n for n in nums if 1 <= n < 1_000_000]
    uniq: List[float] = []
    for n in nums:
        if n not in uniq:
            uniq.append(n)
    if len(uniq) < 2:
        return []
    a, b = uniq[0], uniq[1]
    mx = max(a, b)
    fmt = lambda x: str(int(x)) if x.is_integer() else f"{x:.1f}"
    low = f"{headline} {tts_text}".lower()
    if "71" in low and "65" in low:
        return [
            {"label": "SAVED", "pct": 92, "value": "65"},
            {"label": "LOST", "pct": 8, "value": "6"},
        ]
    return [
        {"label": "TOTAL", "pct": int(round(100 * a / mx)), "value": fmt(a)},
        {"label": "KEY FIGURE", "pct": int(round(100 * b / mx)), "value": fmt(b)},
    ]


def _seal_zero_gap_beats(beats: List[Dict[str, Any]], total_frames: int) -> None:
    if not beats:
        return
    beats[0]["start_frame"] = 0
    for i in range(len(beats) - 1):
        nxt_start = max(int(beats[i]["start_frame"]) + 15, int(beats[i + 1]["start_frame"]))
        beats[i]["end_frame"] = nxt_start
        beats[i]["duration_frames"] = nxt_start - int(beats[i]["start_frame"])
        beats[i + 1]["start_frame"] = nxt_start
    beats[-1]["end_frame"] = max(int(beats[-1]["start_frame"]) + 15, int(total_frames))
    beats[-1]["duration_frames"] = int(beats[-1]["end_frame"]) - int(beats[-1]["start_frame"])


def _split_long_beats(
    beats: List[Dict[str, Any]],
    max_beat_sec: float = 0.0,
    fps: int = 30,
    spare_photos: Optional[List[Tuple[str, int, int, float, bool, str, str, Optional[int]]]] = None,
    used_photo_hashes: Optional[Set[str]] = None,
    used_photo_dhashes: Optional[List[int]] = None,
) -> List[Dict[str, Any]]:
    if max_beat_sec <= 0:
        return beats
    threshold_f = int(round(max_beat_sec * fps))
    u_hashes = used_photo_hashes if used_photo_hashes is not None else set()
    u_dhashes = used_photo_dhashes if used_photo_dhashes is not None else []
    spares = spare_photos if spare_photos is not None else []
    out: List[Dict[str, Any]] = []
    for mb in beats:
        dur_f = int(mb.get("duration_frames") or 0)
        arch = str(mb.get("archetype") or "")
        if dur_f <= threshold_f or arch in ("real_video", "stat_card", "horizontal_bar_vs", "timeline_reveal", "map_zoom"):
            out.append(mb)
            continue
        if mb.get("image_url") and arch in ("headline_cutout", "proof_card", "real_photo", "news_collage"):
            sf = int(mb.get("start_frame") or 0)
            ef = int(mb.get("end_frame") or (sf + dur_f))
            mid = sf + dur_f // 2
            # Never repeat a photo across visual cuts: pull an unused verified spare or switch to typography highlight.
            alt_sp = None
            while spares:
                cand = spares.pop(0)
                _, _, _, _, _, _, sp_sha, sp_dh = cand[:8]
                if sp_sha and sp_sha in u_hashes:
                    continue
                if sp_dh is not None and any(_dhash_pair_matches(sp_dh, prev, threshold=11) for prev in u_dhashes):
                    continue
                alt_sp = cand
                break
            out.append(dict(mb, start_frame=sf, end_frame=mid, duration_frames=mid - sf))
            if alt_sp:
                sp_rel, sp_w, sp_h, sp_aspect, sp_land, sp_credit, sp_sha, sp_dh = alt_sp[:8]
                sp_meta = alt_sp[8] if len(alt_sp) > 8 else {"domain": sp_credit or "spare_pool", "url": "", "vision_score": 0, "vision_reason": "spare_photo"}
                _register_photo_hash(sp_sha, sp_dh, u_hashes, u_dhashes)
                next_arch = "real_photo" if arch in ("headline_cutout", "proof_card", "news_collage") else "news_collage"
                next_motion = "zoom_out" if (len(out) % 2 == 0) else "pan_left"
                out.append(dict(
                    mb,
                    archetype=next_arch,
                    image_url=sp_rel,
                    image_width=sp_w,
                    image_height=sp_h,
                    image_aspect=sp_aspect,
                    is_landscape=sp_land,
                    source_credit=sp_credit or mb.get("source_credit", ""),
                    photo_source_meta=sp_meta,
                    is_verified=bool(sp_meta.get("vision_verified")) and float(sp_meta.get("vision_score") or 0) >= 6.5,
                    motion=next_motion,
                    start_frame=mid,
                    end_frame=ef,
                    duration_frames=ef - mid,
                ))
            else:
                out.append(dict(
                    mb,
                    archetype="editorial_highlight",
                    stage_effect="kinetic_type",
                    image_url="",
                    cutout_url="",
                    image_width=0,
                    image_height=0,
                    image_aspect=1.0,
                    is_landscape=False,
                    photo_source_meta={},
                    is_verified=False,
                    start_frame=mid,
                    end_frame=ef,
                    duration_frames=ef - mid,
                ))
            continue
        out.append(mb)
    for i, item in enumerate(out, 1):
        item["beat_id"] = i
    return out


def _pick_latest_bundle() -> Path:
    cands = sorted(BOARDROOM_OUT.glob("ed_*/audit_bundle.json"), key=lambda p: p.stat().st_mtime, reverse=True)
    if not cands:
        raise FileNotFoundError("No boardroom audit_bundle.json found in boardroom_output/.")
    return cands[0]


def _resolve_beat_archetype(
    raw_arch: str,
    slot: str,
    idx: int,
    beat: Dict[str, Any],
    has_photo: bool,
    has_video: bool,
) -> Tuple[str, Dict[str, Any]]:
    arch = sanitize_archetype(raw_arch, slot=slot, shot_index=idx)
    if arch in FORBIDDEN_3D_ARCHETYPES:
        arch = "real_photo" if has_photo else "headline_cutout"

    extras: Dict[str, Any] = {}
    headline = str(beat.get("headline") or "").strip()
    tts_text = str(beat.get("tts_text") or "").strip()

    if has_video and (arch == "real_video" or beat.get("media_type") == "video_clip"):
        return "real_video", extras
    if arch == "real_video" and not has_video:
        arch = "real_photo" if has_photo else "headline_cutout"

    if arch == "editorial_highlight" and has_photo:
        return ("proof_card" if idx % 2 == 0 else "real_photo"), extras

    if arch == "map_zoom" or slot == "geo":
        return "map_zoom", extras

    if arch in ("horizontal_bar_vs", "report_bars_zoom"):
        bars = [x for x in (beat.get("compare_bars") or []) if isinstance(x, dict) and x.get("label")]
        if len(bars) < 2:
            bars = _extract_compare_bars(headline, tts_text)
        has_nonzero = any(
            re.search(r"[1-9]", str(x.get("value") if x.get("value") is not None else x.get("pct", "")))
            for x in bars
        )
        if len(bars) >= 2 and has_nonzero and slot != "outro":
            extras["compare_bars"] = bars
            return "horizontal_bar_vs", extras
        if len(bars) >= 2 and not has_nonzero:
            extras["split_left_title"] = str(bars[0].get("label") or "")[:18]
            extras["split_left_val"] = str(bars[0].get("value") or "—")[:20]
            extras["split_right_title"] = str(bars[1].get("label") or "")[:18]
            extras["split_right_val"] = str(bars[1].get("value") or "—")[:20]
            return "split_compare", extras
        return ("headline_cutout" if slot == "outro" else "real_photo"), extras

    if arch == "concept_vs":
        c_items = beat.get("compare_items") or beat.get("vs_items") or []
        if not (isinstance(c_items, list) and len(c_items) >= 2):
            return ("proof_card" if has_photo else "real_photo"), extras

    if arch == "calendar_blocks":
        if not str(beat.get("stat_value") or "").strip() and not (beat.get("items") or []):
            return ("proof_card" if has_photo else "real_photo"), extras

    if arch == "web_evidence":
        if has_photo:
            return "proof_card", extras

    if arch == "stat_card":
        sv = str(beat.get("stat_value") or "").strip()
        if not sv:
            m = re.search(r"\b(\d+(?:,\d+)*(?:\.\d+)?)\s*(ft|feet|km|%|hours|days|crore|lakh|फीट|घंटे|दिन)?\b", f"{headline} {tts_text}", re.I)
            if m:
                sv = (m.group(1) + (" " + m.group(2) if m.group(2) else "")).strip()
                extras["stat_value"] = sv
                extras["stat_label"] = str(beat.get("stat_label") or headline[:24]).upper()
        if not sv and has_photo:
            return "real_photo", extras

    if arch == "timeline_reveal":
        t_items = [x for x in (beat.get("timeline_items") or []) if isinstance(x, dict) and x.get("label")]
        if len(t_items) < 2 and has_photo:
            return "proof_card", extras

    if arch == "split_compare":
        if not (beat.get("split_left_val") and beat.get("split_right_val")) and has_photo:
            return "real_photo", extras

    if slot == "outro" and has_photo and arch in PURE_CODED_ARCHETYPES:
        return "headline_cutout", extras

    return arch, extras


def render_editorial_video(
    bundle_path: Optional[Path] = None,
    notify_telegram: bool = True,
    template_id: str = "",
    speaker: str = "aditya",
    pace: float = 1.06,
    theme: str = "",
    reuse_audio: bool = False,
    max_beat_sec: float = 4.4,
    voice: str = "",
) -> Path:
    t0 = time.time()
    env = load_env()
    for k, v in env.items():
        if v and k not in os.environ:
            os.environ[k] = v

    ff = find_ffmpeg() or shutil.which("ffmpeg")
    if not ff:
        raise RuntimeError("FFmpeg not found on PATH.")

    bp = Path(bundle_path).resolve() if bundle_path else _pick_latest_bundle().resolve()
    bundle = json.loads(bp.read_text(encoding="utf-8"))
    out_dir = bp.parent.resolve()
    work_dir = (out_dir / "_v2_render_work").resolve()
    work_dir.mkdir(parents=True, exist_ok=True)

    job_id = str(bundle.get("job_id") or out_dir.name)
    topic = str(bundle.get("topic") or "Editorial Documentary")
    niche = str(bundle.get("niche") or "editorial_real_media")
    sup = bundle.get("supervisor") or {}
    chapter = sup.get("final_chapter") or {}
    raw_beats: List[Dict[str, Any]] = list(chapter.get("beats") or [])
    if not raw_beats:
        raise ValueError(f"Bundle {bp} has zero final_chapter beats.")

    mood = str(sup.get("mood") or "india_story")
    vp = dict(bundle.get("video_profile") or {})
    if template_id or not vp.get("architecture"):
        vp = pick_video_profile(mood, topic=topic, template_id=template_id)

    edit_profile: Dict[str, Any] = {
        "architecture": str(vp.get("architecture") or "vox_editorial"),
        "palette": str(vp.get("palette_id") or "vox_crimson"),
        "topic_mood": mood,
        "bgm_track": "epic_editorial",
        "caption_engine": str(vp.get("caption_engine") or "editorial_ribbon"),
        "motion_pack": str(vp.get("motion_pack") or "editorial_snap"),
        "header_style": "newsroom_ticker" if str(vp.get("architecture") or "") == "vox_editorial" else "minimal_bar",
        "is_light_surface": str(vp.get("architecture") or "") == "vox_editorial",
    }
    theme_key = str(theme or "").strip().lower()
    if theme_key in THEME_PRESETS:
        edit_profile.update(THEME_PRESETS[theme_key])
        edit_profile["topic_mood"] = mood
    else:
        _ms_auto = str(vp.get("master_style") or "") or resolve_master_style(str(vp.get("canonical_niche") or mood), topic)
        if _ms_auto not in THEME_PRESETS:
            _ms_auto = _auto_select_newspaper_theme(topic, mood) or "docu_kinetic"
        theme_key = _ms_auto
        edit_profile.update(THEME_PRESETS[_ms_auto])
        edit_profile["topic_mood"] = mood
        print(f"  [MASTER STYLE] Selected -> {_ms_auto} (arch={edit_profile['architecture']})", flush=True)
    edit_profile["theme_key"] = theme_key
    edit_profile["master_style"] = theme_key
    # Dynamic niche-matched BGM across all 5 tracks in assets/bgm/generated_v2/
    edit_profile["bgm_track"] = _pick_bgm_for_profile(mood, topic, theme_key, str(edit_profile.get("architecture") or ""))
    print(f"  [BGM MATCH] track=assets/bgm/generated_v2/{edit_profile['bgm_track']}.mp3", flush=True)

    title = str(chapter.get("title") or topic).strip()
    hook_top = str(chapter.get("hook_top") or "TRUE STORY").strip()[:28].upper()
    hook_yellow = str(chapter.get("hook_yellow") or "UNTOLD RESCUE").strip()[:28].upper()

    v2_script_beats: List[Dict[str, Any]] = []
    for idx, b in enumerate(raw_beats):
        headline = str(b.get("headline") or f"Part {idx + 1}").strip()
        tts_dev = str(b.get("tts_text") or b.get("caption") or headline).strip()
        # Bottom caption pills MUST mirror actual spoken Hindi/Hinglish narration — never unrelated English summary keywords!
        spoken_cap = str(b.get("spoken_caption") or tts_dev or headline).strip()
        v2_script_beats.append({
            "beat_id": idx + 1,
            "role": str(b.get("slot") or "proof"),
            "archetype": str(b.get("archetype") or "real_photo"),
            "caption_text": spoken_cap,
            "tts_devanagari": tts_dev,
        })

    script_plan = {
        "topic": topic,
        "niche": niche,
        "style": "editorial_docu",
        "title": title,
        "hook_top": hook_top,
        "hook_yellow": hook_yellow,
        "beats": v2_script_beats,
    }

    # 1. Generate or reuse Voiceover
    cached_wav = work_dir / "v2_master_mix.wav"
    cached_timings = work_dir / "v2_audio_timings.json"
    audio_info: Optional[Dict[str, Any]] = None
    resolved_voice = resolve_gemini_voice_name(speaker, voice)
    if reuse_audio and cached_wav.is_file() and cached_timings.is_file():
        try:
            prev_spec = json.loads(cached_timings.read_text(encoding="utf-8")).get("spec") or {}
            prev_beats = prev_spec.get("beats") or []
            if len(prev_beats) == len(v2_script_beats) and prev_spec.get("total_frames"):
                audio_info = {
                    "master_audio_path": str(cached_wav),
                    "total_frames": int(prev_spec["total_frames"]),
                    "duration_sec": round(int(prev_spec["total_frames"]) / 30.0, 3),
                    "beat_timings": [
                        {
                            "start_sec": float(pb.get("start_sec") or 0.0),
                            "start_frame": int(pb.get("start_frame") or 0),
                            "end_frame": int(pb.get("end_frame") or 0),
                            "duration_frames": int(pb.get("duration_frames") or 90),
                        }
                        for pb in prev_beats
                    ],
                    "captions": prev_spec.get("captions") or [],
                    "tts_provider": f"cached_master_wav ({resolved_voice})",
                }
                print(f"\n[EDITORIAL-V2 1/4] Reusing cached audio: {cached_wav.name} ({audio_info['duration_sec']}s)", flush=True)
        except Exception as exc:
            print(f"  [WARN] Could not reuse cached audio ({exc}), regenerating...", flush=True)

    if audio_info is None:
        print(
            f"\n[EDITORIAL-V2 1/4] Synthesizing Gemini TTS (voice={resolved_voice}, pace={pace}) "
            f"for {len(v2_script_beats)} beats...",
            flush=True,
        )
        saved_sarvam = os.environ.pop("SARVAM_API_KEY", None) if os.getenv("FORCE_PAID_SARVAM") != "1" else None
        saved_el = os.environ.pop("ELEVENLABS_API_KEY", None) if os.getenv("FORCE_PAID_ELEVENLABS") != "1" else None
        try:
            audio_info = synthesize_v2_audio(
                script_plan,
                work_dir,
                fps=30,
                speaker=speaker,
                pace=pace,
                edit_profile=edit_profile,
                voice_name=resolved_voice,
            )
        finally:
            if saved_sarvam is not None:
                os.environ["SARVAM_API_KEY"] = saved_sarvam
            if saved_el is not None:
                os.environ["ELEVENLABS_API_KEY"] = saved_el
        try:
            cached_timings.write_text(
                json.dumps({
                    "spec": {
                        "total_frames": int(audio_info["total_frames"]),
                        "beats": audio_info.get("beat_timings") or [],
                        "captions": audio_info.get("captions") or [],
                    }
                }, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        except Exception:
            pass

    tts_prov = str(audio_info.get("tts_provider") or "unknown")
    total_frames = int(audio_info["total_frames"])
    dur_sec = float(audio_info["duration_sec"])
    print(f"  [VOICE OK] provider={tts_prov} | {dur_sec:.2f}s ({total_frames} frames)", flush=True)
    if "edge" in tts_prov.lower() and os.getenv("ALLOW_EDGE_FALLBACK") != "1":
        raise RuntimeError(f"Voice fell back to Edge-TTS ({tts_prov}). Set ALLOW_EDGE_FALLBACK=1 to allow.")

    # 2. Stage media, 30fps CFR clips, ArcGIS satellite tiles & V2ShortStudio beats
    print(
        f"[EDITORIAL-V2 2/4] Staging V2ShortStudio media | Profile: {edit_profile['architecture']} / "
        f"{edit_profile['palette']} / {edit_profile['caption_engine']} / {edit_profile['motion_pack']}",
        flush=True,
    )
    asset_dir = PUBLIC_V2 / job_id
    asset_dir.mkdir(parents=True, exist_ok=True)
    rel_prefix = f"v2_assets/{job_id}"

    beat_timings = list(audio_info.get("beat_timings") or [])
    merged_beats: List[Dict[str, Any]] = []
    empty_beats: List[int] = []
    # (rel_path, w, h, aspect, is_land, credit, sha256, dhash, photo_meta)
    spare_photos: List[Tuple[Any, ...]] = []
    used_photo_hashes: Set[str] = set()
    used_photo_dhashes: List[int] = []
    photo_used, clip_used, coded_used, cutouts_used = 0, 0, 0, 0
    prev_stage_effect = ""
    used_anim_engines: set = set()
    used_anim_transitions: set = set()

    for idx, b in enumerate(raw_beats):
        sid = idx + 1
        tm = beat_timings[idx] if idx < len(beat_timings) else {
            "start_sec": idx * 4.5, "start_frame": idx * 135, "end_frame": (idx + 1) * 135, "duration_frames": 135,
        }
        beat_dur_sec = max(2.5, int(tm.get("duration_frames") or 135) / 30.0)
        slot = str(b.get("slot") or "proof").strip().lower()
        headline = str(b.get("headline") or f"Part {sid}").strip()
        tts_dev = str(b.get("tts_text") or b.get("caption") or headline).strip()
        caption = str(b.get("spoken_caption") or tts_dev or headline).strip()

        img_rel = ""
        img_w, img_h, img_aspect, is_land = 1080, 1920, 0.5625, False
        img_sha, img_dhash = "", None
        rel_local_img = str(b.get("local_media_path") or "").strip()
        if rel_local_img and (ROOT_DIR / rel_local_img).is_file():
            dst_bg = asset_dir / f"s{sid:02d}_bg.jpg"
            ok_im, img_w, img_h, img_aspect, is_land = _prepare_photo_asset(ROOT_DIR / rel_local_img, dst_bg)
            if ok_im:
                is_dup, img_sha, img_dhash = _is_duplicate_photo_hash(dst_bg, used_photo_hashes, used_photo_dhashes)
                if is_dup:
                    print(f"  [DEDUPE] Beat {sid:02d} blocked duplicate photo hash -> {rel_local_img}", flush=True)
                    dst_bg.unlink(missing_ok=True)
                    img_rel = ""
                else:
                    img_rel = f"{rel_prefix}/s{sid:02d}_bg.jpg"

        vid_rel = ""
        rel_local_vid = str(b.get("local_video_path") or "").strip()
        if rel_local_vid and (ROOT_DIR / rel_local_vid).is_file():
            if _normalize_clip_cfr(ROOT_DIR / rel_local_vid, asset_dir / f"s{sid:02d}_clip.mp4", beat_dur_sec, ff):
                vid_rel = f"{rel_prefix}/s{sid:02d}_clip.mp4"

        eff_arch, extras = _resolve_beat_archetype(
            str(b.get("archetype") or ""), slot, idx, b, bool(img_rel), bool(vid_rel)
        )

        is_coded = eff_arch in PURE_CODED_ARCHETYPES
        _b_pmeta = dict(b.get("photo_source_meta") or {})
        _b_cmeta = dict(b.get("clip_source_meta") or {})
        _b_crej = str(b.get("clip_rejected_reason") or "")
        _b_verified = bool(_b_pmeta.get("vision_verified")) and float(_b_pmeta.get("vision_score") or 0) >= 6.5
        cutout_rel = ""
        if is_coded:
            if img_rel:
                spare_photos.append((img_rel, img_w, img_h, img_aspect, is_land, str(b.get("source_credit") or "").strip()[:36], img_sha, img_dhash, _b_pmeta))
            img_rel_out, vid_rel_out = "", ""
            coded_used += 1
        else:
            img_rel_out, vid_rel_out = img_rel, vid_rel
            if vid_rel_out:
                clip_used += 1
            elif img_rel_out:
                _register_photo_hash(img_sha, img_dhash, used_photo_hashes, used_photo_dhashes)
                photo_used += 1
                # Generate rembg transparent PNG cutout for up to 3 key portrait/subject beats
                if cutouts_used < 3 and eff_arch in ("real_photo", "headline_cutout", "proof_card") and idx in (1, 3, 5, 7, 8, 9):
                    dst_cut = asset_dir / f"s{sid:02d}_cutout.png"
                    if generate_subject_cutout(asset_dir / f"s{sid:02d}_bg.jpg", dst_cut, model_name="u2netp", timeout_sec=14.0):
                        cutout_rel = f"{rel_prefix}/s{sid:02d}_cutout.png"
                        cutouts_used += 1
            else:
                empty_beats.append(sid)

        stage_eff = _select_stage_effect(
            str(edit_profile.get("master_style") or "docu_kinetic"),
            idx, eff_arch, bool(img_rel_out), bool(cutout_rel), prev_stage_effect,
        )
        if not is_coded and eff_arch != "real_video":
            prev_stage_effect = stage_eff

        src_credit = str(b.get("source_credit") or "").strip()[:36]
        eyebrow = _clean_eyebrow(str(b.get("eyebrow") or ""), slot)
        _motion_preset = match_scenario_animation(
            f"{headline} {caption} {eyebrow} {tts_dev} {topic}",
            slot=slot, archetype=eff_arch, beat_idx=idx,
            used_engines=used_anim_engines, used_transitions=used_anim_transitions,
        )

        raw_sv = str(extras.get("stat_value") or b.get("stat_value") or "").strip()
        clean_sv = raw_sv
        clean_unit = str(b.get("gauge_unit") or "").strip()
        m_sv = re.match(r"^(\d+(?:,\d+)*(?:\.\d+)?)\s*(days?|months?|weeks?|hours?|hrs?|years?|miners?|ft|feet|km|%)\b", raw_sv, re.I)
        if m_sv and eff_arch == "stat_card":
            clean_sv = m_sv.group(1)
            if not clean_unit:
                clean_unit = m_sv.group(2).lower()

        bars_val = extras.get("compare_bars") if "compare_bars" in extras else (b.get("compare_bars") or [])
        chart_pts = list(b.get("chart_points") or [])
        if len(chart_pts) < 2 and len(bars_val) >= 2:
            bar_colors = ("#10B981", "#EF4444", "#3B82F6", "#F59E0B")
            chart_pts = []
            for ci, cb in enumerate(bars_val[:4]):
                raw_cb_str = str(cb.get("value") if cb.get("value") is not None else cb.get("pct", 0)).strip()
                num_s = re.sub(r"[^0-9.-]", "", raw_cb_str)
                try:
                    num_v: Any = float(num_s)
                    if num_v.is_integer():
                        num_v = int(num_v)
                except Exception:
                    num_v = 0
                inf_unit = str(cb.get("unit") or "").strip()
                if not inf_unit:
                    if "%" in raw_cb_str:
                        inf_unit = "%"
                    elif re.search(r"\bbps\b", raw_cb_str, re.I):
                        inf_unit = " bps"
                    elif re.search(r"\b(cr|crore)\b", raw_cb_str, re.I):
                        inf_unit = " Cr"
                    elif re.search(r"\b(lakh)\b", raw_cb_str, re.I):
                        inf_unit = " L"
                    elif re.search(r"\b(bn|billion)\b", raw_cb_str, re.I):
                        inf_unit = "B"
                    elif re.search(r"\b(mn|million)\b", raw_cb_str, re.I):
                        inf_unit = "M"
                chart_pts.append({
                    "label": str(cb.get("label") or f"ITEM {ci+1}").upper()[:22],
                    "value": num_v,
                    "unit": inf_unit,
                    "color": str(cb.get("color") or bar_colors[ci % len(bar_colors)]),
                })

        loc_name, reg_name, loc_coords = _infer_location(
            str(b.get("fallback_query") or ""),
            str(b.get("location_name") or ""),
            str(b.get("map_to") or ""),
            topic,
            headline,
            tts_dev,
        )
        if isinstance(b.get("target_coords"), list) and len(b["target_coords"]) == 2:
            loc_coords = [float(b["target_coords"][0]), float(b["target_coords"][1])]

        sat_rel = ""
        if eff_arch == "map_zoom":
            if not loc_name or len(loc_coords) != 2:
                if img_rel and not _is_duplicate_photo_hash(asset_dir / f"s{sid:02d}_bg.jpg", used_photo_hashes, used_photo_dhashes)[0]:
                    _register_photo_hash(img_sha, img_dhash, used_photo_hashes, used_photo_dhashes)
                    spare_photos = [sp for sp in spare_photos if sp[0] != img_rel]
                    eff_arch = "real_photo"
                    is_coded = False
                    img_rel_out = img_rel
                    coded_used = max(0, coded_used - 1)
                    photo_used += 1
                    print(f"    [GLOBE SKIP] No verified location for Beat {sid:02d} -> switched to real_photo", flush=True)
                else:
                    loc_name, reg_name, loc_coords = "Earth", "Global View", [20.0, 20.0]
            else:
                sat_jpg = asset_dir / f"s{sid:02d}_sat.jpg"
                if _fetch_satellite_tile_grid(float(loc_coords[0]), float(loc_coords[1]), sat_jpg, zoom=12):
                    sat_rel = f"{rel_prefix}/s{sid:02d}_sat.jpg"
                print(f"    [GLOBE] {loc_name} ({reg_name}) @ {loc_coords} | sat_tile={'OK' if sat_rel else 'FALLBACK_4K'}", flush=True)

        merged_beats.append({
            "beat_id": sid,
            "role": slot,
            "archetype": eff_arch,
            "headline": headline,
            "card_headline": str(b.get("card_headline") or headline).strip(),
            "highlight_phrase": str(b.get("highlight_phrase") or "").strip(),
            "caption_text": caption,
            "tts_devanagari": tts_dev,
            "eyebrow": eyebrow,
            "photo_caption": headline if img_rel_out else "",
            "quote": str(b.get("quote") or "").strip(),
            "publisher": str(b.get("publisher") or src_credit).strip(),
            "source_credit": src_credit,
            "source_badge": src_credit.upper() if src_credit else ("ARCHIVAL CLIP" if vid_rel_out else ("ARCHIVE" if img_rel_out else "")),
            "image_url": img_rel_out,
            "cutout_url": cutout_rel,
            "stage_effect": stage_eff,
            "is_verified": _b_verified,
            "photo_source_meta": _b_pmeta if img_rel_out else {},
            "clip_source_meta": _b_cmeta if vid_rel_out else {},
            "clip_rejected_reason": _b_crej,
            "video_url": vid_rel_out,
            "is_real_photo": bool(img_rel_out),
            "is_landscape": bool(is_land),
            "is_fallback_backdrop": False,
            "image_aspect": img_aspect,
            "image_width": img_w,
            "image_height": img_h,
            "stat_value": clean_sv,
            "stat_label": str(extras.get("stat_label") or b.get("stat_label") or "").strip(),
            "gauge_unit": clean_unit,
            "compare_bars": bars_val,
            "chart_points": chart_pts,
            "chart_mode": str(b.get("chart_mode") or "").strip().lower(),
            "motion_preset": _motion_preset,
            "timeline_items": b.get("timeline_items") or [],
            "spec_items": [{"label": str(si.get("label") or si.get("title") or si.get("name") or "").strip(), "value": str(si.get("value") if si.get("value") is not None else (si.get("val") if si.get("val") is not None else "")).strip()} for si in (b.get("spec_items") or []) if isinstance(si, dict)],
            "split_left_title": str(extras.get("split_left_title") or b.get("split_left_title") or "").strip(),
            "split_left_val": str(extras.get("split_left_val") or b.get("split_left_val") or "").strip(),
            "split_right_title": str(extras.get("split_right_title") or b.get("split_right_title") or "").strip(),
            "split_right_val": str(extras.get("split_right_val") or b.get("split_right_val") or "").strip(),
            "map_from": str(b.get("map_from") or "").strip(),
            "map_to": loc_name,
            "location_name": loc_name,
            "region_label": reg_name,
            "target_coords": loc_coords,
            "satellite_tile_url": sat_rel,
            "brand_names": [],
            "brand_logos": [],
            "flow_steps": b.get("flow_steps") or [],
            "kinetic_callout": str(b.get("kinetic_callout") or "").strip(),
            "stance": "neutral",
            "start_sec": float(tm.get("start_sec") or 0.0),
            "start_frame": int(tm.get("start_frame") or 0),
            "end_frame": int(tm.get("end_frame") or 0),
            "duration_frames": int(tm.get("duration_frames") or 0),
        })
        tag = "CLIP_MP4" if vid_rel_out else ("PHOTO" if img_rel_out else ("CODED_DATA" if is_coded else "EMPTY!"))
        _src_disp = _b_cmeta.get("provider") or _b_pmeta.get("domain") or src_credit or ("globe" if eff_arch == "map_zoom" else "coded")
        print(f"  Beat {sid:02d} ({beat_dur_sec:4.1f}s) [{eff_arch:18s}] fx={stage_eff:17s} {tag:10s} cut={'Y' if cutout_rel else 'N'} src={str(_src_disp)[:22]}", flush=True)

    if empty_beats and spare_photos:
        still_empty: List[int] = []
        for sid in empty_beats:
            picked_sp = None
            while spare_photos:
                cand = spare_photos.pop(0)
                _, _, _, _, _, _, sp_sha, sp_dh = cand[:8][:8]
                if sp_sha and sp_sha in used_photo_hashes:
                    continue
                if sp_dh is not None and any(_dhash_pair_matches(sp_dh, prev, threshold=11) for prev in used_photo_dhashes):
                    continue
                picked_sp = cand
                break
            if picked_sp:
                sp_rel, sp_w, sp_h, sp_aspect, sp_land, sp_credit, sp_sha, sp_dh = picked_sp[:8]
                sp_meta = picked_sp[8] if len(picked_sp) > 8 else {}
                _register_photo_hash(sp_sha, sp_dh, used_photo_hashes, used_photo_dhashes)
                mb = merged_beats[sid - 1]
                mb["image_url"] = sp_rel
                mb["image_width"] = sp_w
                mb["image_height"] = sp_h
                mb["image_aspect"] = sp_aspect
                mb["is_landscape"] = sp_land
                mb["is_real_photo"] = True
                mb["photo_source_meta"] = sp_meta
                mb["is_verified"] = bool(sp_meta.get("vision_verified")) and float(sp_meta.get("vision_score") or 0) >= 6.5
                mb["photo_caption"] = mb["headline"]
                if sp_credit and not mb.get("source_credit"):
                    mb["source_credit"] = sp_credit
                mb["source_badge"] = (mb.get("source_credit") or "ARCHIVE").upper()
                if (mb.get("role") == "outro" or sid == len(merged_beats)) and (edit_profile.get("is_light_surface") or edit_profile.get("architecture") == "noir_dossier"):
                    mb["archetype"] = "headline_cutout"
                photo_used += 1
                print(f"  [RECYCLE] Beat {sid:02d} filled with unused verified photo -> {sp_rel} (arch={mb['archetype']})", flush=True)
            else:
                still_empty.append(sid)
        empty_beats = still_empty

    if empty_beats and os.getenv("ALLOW_EMPTY_BEATS") != "1":
        raise RuntimeError(f"Zero-Empty-Box Gate blocked render! Empty beats: {empty_beats}")

    _seal_zero_gap_beats(merged_beats, total_frames)
    merged_beats = _split_long_beats(
        merged_beats,
        max_beat_sec=max_beat_sec,
        fps=30,
        spare_photos=spare_photos,
        used_photo_hashes=used_photo_hashes,
        used_photo_dhashes=used_photo_dhashes,
    )
    _seal_zero_gap_beats(merged_beats, total_frames)
    print(f"  [PACING] Sub-cut expansion: {len(raw_beats)} beats -> {len(merged_beats)} visual cuts (~{dur_sec/max(1,len(merged_beats)):.1f}s/cut)", flush=True)

    spec = {
        "title": title,
        "style": "editorial_docu",
        "hook_top": hook_top,
        "hook_yellow": hook_yellow,
        "edit_profile": edit_profile,
        "qa_report": {"section": "editorial_real_media", "mixed_with_3d": False},
        "fps": 30,
        "total_frames": total_frames,
        "beats": merged_beats,
        "captions": audio_info.get("captions") or [],
    }
    props_path = (work_dir / "v2_props.json").resolve()
    props_json = json.dumps({"spec": spec}, ensure_ascii=False, indent=2)
    props_path.write_text(props_json, encoding="utf-8")
    (out_dir / "editorial_render_props.json").write_text(props_json, encoding="utf-8")

    # Write full source transparency logs (sources_used.txt & sources_used.json)
    _articles_used: List[Dict[str, str]] = []
    _seen_art_u: Set[str] = set()
    for _ag in (bundle.get("agents") or []):
        for _art in (_ag.get("raw_scraped_articles") or [])[:6]:
            _au = str(_art.get("url") or "").strip()
            if _au and _au not in _seen_art_u:
                _seen_art_u.add(_au)
                from urllib.parse import urlparse as _up2
                _articles_used.append({
                    "agent": str(_ag.get("agent_id") or ""),
                    "domain": _up2(_au).netloc.lower().lstrip("www."),
                    "source": str(_art.get("source") or ""),
                    "title": str(_art.get("title") or "")[:120],
                    "url": _au,
                })
    _beat_sources: List[Dict[str, Any]] = []
    for _mb in merged_beats:
        _bid = int(_mb.get("beat_id") or 1)
        _beat_sources.append({
            "beat_id": _bid,
            "archetype": _mb.get("archetype"),
            "stage_effect": _mb.get("stage_effect") or "",
            "has_cutout": bool(_mb.get("cutout_url")),
            "headline": _mb.get("headline"),
            "photo_file": _mb.get("image_url") or "",
            "photo_meta": _mb.get("photo_source_meta") or {},
            "video_file": _mb.get("video_url") or "",
            "clip_meta": _mb.get("clip_source_meta") or {},
            "clip_rejected": _mb.get("clip_rejected_reason") or "",
            "globe_location": _mb.get("location_name") if _mb.get("archetype") == "map_zoom" else "",
            "globe_coords": _mb.get("target_coords") if _mb.get("archetype") == "map_zoom" else [],
            "satellite_tile": _mb.get("satellite_tile_url") or "",
        })
    _sources_payload = {
        "job_id": job_id,
        "topic": topic,
        "niche": niche,
        "profile": edit_profile,
        "niche_source_audit": bundle.get("niche_source_audit") or {},
        "articles_used": _articles_used,
        "beats": _beat_sources,
    }
    (out_dir / "sources_used.json").write_text(json.dumps(_sources_payload, indent=2, ensure_ascii=False), encoding="utf-8")
    _src_lines = [
        f"SOURCES USED — {topic}",
        f"Job ID: {job_id} | Niche: {niche} | Theme: {theme_key or edit_profile.get('architecture')} / {edit_profile.get('palette')} | BGM: {edit_profile.get('bgm_track')}",
        f"Voice: {tts_prov} | Duration: {dur_sec:.2f}s | Cuts: {len(merged_beats)} (avg {dur_sec/max(1,len(merged_beats)):.2f}s/cut)",
        f"Niche Registry: key={(_sources_payload['niche_source_audit']).get('niche_key','?')} | include_domains={(_sources_payload['niche_source_audit']).get('include_domains_count',0)} | rss_feeds={(_sources_payload['niche_source_audit']).get('rss_feeds_count',0)} | skipped={(_sources_payload['niche_source_audit']).get('excluded_domains_count',0)}",
        "",
        "=== PER-BEAT MEDIA & GLOBE SOURCES ===",
    ]
    for _bs in _beat_sources:
        _pm = _bs["photo_meta"] or {}
        _cm = _bs["clip_meta"] or {}
        _src_lines.append(f"Beat {_bs['beat_id']:02d} [{_bs['archetype']} | fx={_bs.get('stage_effect','')}{' +cutout' if _bs.get('has_cutout') else ''}] — {_bs['headline']}")
        if _bs["video_file"]:
            _src_lines.append(f"  CLIP : {_cm.get('provider','?')} | lic={_cm.get('license','?')} | QA={_cm.get('vision_score','-')}/10 | {_cm.get('url','')}")
        elif _bs["clip_rejected"]:
            _src_lines.append(f"  CLIP : NONE (rejected: {_bs['clip_rejected'][:90]})")
        if _bs["photo_file"]:
            _src_lines.append(f"  PHOTO: {_pm.get('domain','recycled/local')} | QA={_pm.get('vision_score','-')}/10 ({str(_pm.get('vision_reason',''))[:60]}) | {_pm.get('url','')}")
        if _bs["globe_location"]:
            _src_lines.append(f"  GLOBE: {_bs['globe_location']} @ {_bs['globe_coords']} | sat_tile={'OK' if _bs['satellite_tile'] else 'FALLBACK_4K'}")
    _src_lines.append("")
    _src_lines.append(f"=== RESEARCH ARTICLES ({len(_articles_used)}) ===")
    for _ai, _au in enumerate(_articles_used, 1):
        _src_lines.append(f"  [{_ai:02d}] ({_au['domain']} | {_au['source']}) {_au['title']} -> {_au['url']}")
    (out_dir / "sources_used.txt").write_text("\n".join(_src_lines) + "\n", encoding="utf-8")
    print(f"  [SOURCES LOG] Wrote {out_dir / 'sources_used.txt'} ({len(_articles_used)} articles, {len(_beat_sources)} cuts)", flush=True)

    # 3. Render silent 1080x1920 MP4 via Remotion V2ShortStudio
    entry = "src/index.ts" if (REMOTION_DIR / "src" / "index.ts").is_file() else "src/index.tsx"
    raw_mp4 = (work_dir / "v2_video_silent.mp4").resolve()
    suf = f"{theme_key}_v13" if theme_key else "editorial_v13"
    out_mp4 = (out_dir / f"{job_id}_{suf}_1080p.mp4").resolve()
    concurrency = max(1, min(4, os.cpu_count() or 2))

    cmd = [
        "npx", "remotion", "render",
        entry, "V2ShortStudio", str(raw_mp4),
        f"--props={props_path}",
        "--codec=h264", "--crf=21",
        "--image-format=jpeg", "--jpeg-quality=86",
        "--offthreadvideo-cache-size-in-bytes=1073741824",
        "--offthreadvideo-video-threads=1",
        f"--concurrency={concurrency}",
        "--x264-preset=veryfast",
        *(["--gl=swangle"] if os.name != "nt" else []),
        "--overwrite",
    ]
    print(
        f"[EDITORIAL-V2 3/4] Rendering 1080x1920 via Remotion V2ShortStudio "
        f"({total_frames} frames, {dur_sec:.1f}s | photos={photo_used} clips={clip_used} data={coded_used})...",
        flush=True,
    )
    res = subprocess.run(cmd, cwd=str(REMOTION_DIR), shell=(os.name == "nt"))
    if res.returncode != 0 or not raw_mp4.is_file():
        err_msg = f"Remotion V2ShortStudio render failed (exit {res.returncode})"
        if notify_telegram:
            diagnose_and_report_incident("editorial_renderer_v2", err_msg, {"job_id": job_id, "topic": topic})
        raise RuntimeError(err_msg)

    # 4. Mux video + 192k AAC mastered mix
    master_audio = Path(str(audio_info["master_audio_path"])).resolve()
    print("[EDITORIAL-V2 4/4] Muxing 192k AAC master audio mix...", flush=True)
    mux = subprocess.run(
        [
            ff, "-y", "-loglevel", "error",
            "-i", str(raw_mp4), "-i", str(master_audio),
            "-map", "0:v:0", "-map", "1:a:0",
            "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
            "-map_metadata", "-1", "-fflags", "+bitexact",
            "-movflags", "+faststart", "-shortest",
            str(out_mp4),
        ],
        capture_output=True, text=True, timeout=60,
    )
    if mux.returncode != 0 or not out_mp4.is_file():
        raise RuntimeError(f"FFmpeg audio mux failed: {mux.stderr[:300]}")

    elapsed = round(time.time() - t0, 1)
    mb = out_mp4.stat().st_size / (1024 * 1024)
    print(f"\n=== EDITORIAL V3 VIDEO READY in {elapsed}s ({dur_sec:.1f}s, {mb:.1f} MB): {out_mp4} ===", flush=True)

    if notify_telegram:
        _tg_cap = (
            f"[VIDEO READY] {topic}\n"
            f"Theme: {theme_key or edit_profile.get('architecture')}\n"
            f"Duration: {dur_sec:.1f}s | Size: {mb:.1f} MB\n"
            f"Media: {photo_used} photos, {clip_used} clips, {coded_used} data/globe\n"
            f"File: {out_mp4.name}"
        )
        _ok_tg, _tg_msg = send_telegram_video(
            out_mp4, caption=_tg_cap, env=env, width=1080, height=1920, duration=int(round(dur_sec)),
        )
        print(f"  [TELEGRAM] Video upload -> ok={_ok_tg} ({_tg_msg})", flush=True)
        if not _ok_tg:
            send_telegram_alert(f"[COMMANDER] Video READY (upload failed: {_tg_msg})\n" + _tg_cap, env=env)
    return out_mp4


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="Render Editorial V2ShortStudio 1080p MP4")
    ap.add_argument("bundle", nargs="?", default="", help="Optional path to audit_bundle.json")
    ap.add_argument("--theme", default="", help="Theme preset: newspaper_cream | newspaper_noir")
    ap.add_argument("--template", default="", help="Explicit template_id e.g. ED-001")
    ap.add_argument("--reuse-audio", action="store_true", help="Reuse cached v2_master_mix.wav & timings")
    ap.add_argument("--no-telegram", action="store_true", help="Skip Telegram completion alert")
    ap.add_argument("--max-beat-sec", type=float, default=4.4, help="Max seconds per visual cut (default 4.4s)")
    ap.add_argument("--pace", type=float, default=1.06, help="TTS speaking pace")
    ap.add_argument("--voice", default="", help="Gemini TTS voiceName (overrides GEMINI_TTS_VOICE env; default Fenrir)")
    args = ap.parse_args()
    render_editorial_video(
        bundle_path=Path(args.bundle) if args.bundle.strip() else None,
        notify_telegram=not args.no_telegram,
        template_id=args.template,
        theme=args.theme,
        reuse_audio=args.reuse_audio,
        max_beat_sec=args.max_beat_sec,
        pace=args.pace,
        voice=args.voice,
    )