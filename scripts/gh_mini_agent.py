"""GitHub Actions Mini Coder-Agent Fallback (Phase 3A — [GH FALLBACK]).

100% ZERO-COST headless Ubuntu runner used ONLY when the local Antigravity laptop
worker has not completed (or is not actively building) today's episode, or when
explicitly dispatched (`runner_preference='github'` / `workflow_dispatch`).

Full Phase 3A pipeline:
  1. Atomic claim (`automation_paused`, `runner_preference in (auto, github)`, `retry_count <= 2`).
  2. Supports BOTH `job_type == "create"` and `job_type == "edit_episode"`.
  3. 5-agent disjoint research -> `winner_bundle.json`.
  4. Real verified open photos (gracefully skips `yt-dlp` on cloud IP bot-check).
  5. Pure 1.00x `Puck` audio (0 Latin/digits in `tts_devanagari`, readable captions, `<= 58.0s`).
  6. Social Media Policy & Compliance Agent (`PASS` | `WARN` | `BLOCK`, 1 auto-rewrite on `BLOCK`).
  7. Bespoke `Episode.tsx` coder reusing `RealGlobeArc`, `EditorialDeskKit`, `EditorialTextures`,
     `ThreeEditorialScenes`, `ViralEffectsLayer`, and `india_official_outline.json` + max 3 `tsc`
     self-heal retries (deterministic safe fallback TSX if exhausted).
  8. Software WebGL render (`--gl=swangle` — Remotion 4.0.545's valid SwiftShader/ANGLE backend;
     CLI rejects `angle-swiftshader`) + `< 48.5 MB` check.
  9. Contact-sheet Vision QA (`start+5f` & `mid-beat` tiles; honest skip on `429`, zero fake stamps).
 10. SEO Packager (`cover_frame.jpg`, `seo_package.json`, safe `cleanup_old_assets(keep_latest=3)`).
 11. Supabase `pipeline_events` telemetry throughout + Telegram `[GH FALLBACK]` MP4 upload.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import threading
import traceback
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import httpx
from PIL import Image, ImageDraw, ImageFont

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from boardroom_engine.boardroom import run_boardroom_session  # noqa: E402
from boardroom_engine.brains import call_agent_json, load_env  # noqa: E402
from boardroom_engine.cloud_sync import sync_audit_bundle  # noqa: E402
from boardroom_engine.commander import send_telegram_alert, send_telegram_video, send_telegram_video_meta  # noqa: E402
from studio_v14 import compliance_agent, job_queue, seo_packager  # noqa: E402
from studio_v14.telemetry import emit_event  # noqa: E402
from v2_studio.voice_engine import synthesize_v2_audio  # noqa: E402

REMOTION_DIR = ROOT_DIR / "engines" / "remotion_studio"
ROOT_TSX = REMOTION_DIR / "src" / "Root.tsx"
EPISODES_SRC_DIR = REMOTION_DIR / "src" / "episodes"
EPISODES_PUB_DIR = REMOTION_DIR / "public" / "episodes"
RECENT_STYLES_FILE = ROOT_DIR / "studio_v14" / "recent_styles.json"
BOARDROOM_OUT = ROOT_DIR / "boardroom_output"

HARD_MAX_SEC = 58.0
HEARTBEAT_SEC = 180
MAX_TSC_RETRIES = 3
TG_MAX_MB = 48.5
# Verified against engines/remotion_studio/node_modules/@remotion/renderer/dist/options/gl.d.ts:
# validOpenGlRenderers = ['swangle', 'angle', 'egl', 'swiftshader', 'vulkan', 'angle-egl'].
DEFAULT_GL_BACKEND = os.environ.get("REMOTION_GL_BACKEND", "swangle").strip() or "swangle"

NICHE_WORLD_MAP = {
    "ai_tech": "ai_tech",
    "tech_ai": "ai_tech",
    "space_science": "ai_tech",
    "science_mystery": "ai_tech",
    "geopolitics": "geopolitics",
    "india_geopolitics": "geopolitics",
    "defense_security": "geopolitics",
    "cricket_sports": "cricket_sports",
    "sports_culture": "cricket_sports",
    "bollywood_ent": "bollywood_ent",
    "entertainment": "bollywood_ent",
    "finance_business": "finance_business",
    "finance_policy": "finance_business",
    "breaking_disaster": "breaking_disaster",
    "breaking_news": "breaking_disaster",
    "crime_noir": "breaking_disaster",
    "india_stories": "india_stories",
    "health_medical": "india_stories",
    "history_culture": "history_culture",
    "history_archive": "history_culture",
    "history_untold": "history_culture",
}

NICHE_BGM_MAP = {
    "ai_tech": "tech_pulse.mp3",
    "cricket_sports": "tech_pulse.mp3",
    "geopolitics": "tense_doc.mp3",
    "breaking_disaster": "tense_doc.mp3",
    "history_culture": "tense_doc.mp3",
    "finance_business": "warm_editorial.mp3",
    "bollywood_ent": "warm_editorial.mp3",
    "india_stories": "warm_editorial.mp3",
}

_BASE_DESK = {
    "ai_tech": {"bg": "#0A0F1A", "card": "#1E293B", "primary": "#0891B2", "accent": "#7C3AED", "ink": "#F8FAFC", "mood": "dark_mat"},
    "geopolitics": {"bg": "#0F172A", "card": "#F4EDE1", "primary": "#1E3A5F", "accent": "#B45309", "ink": "#F8FAFC", "mood": "dark_mat"},
    "cricket_sports": {"bg": "#071124", "card": "#F8FAFC", "primary": "#65A30D", "accent": "#D97706", "ink": "#F8FAFC", "mood": "dark_mat"},
    "bollywood_ent": {"bg": "#180A21", "card": "#FDF2F8", "primary": "#BE185D", "accent": "#CA8A04", "ink": "#FFF7ED", "mood": "dark_mat"},
    "finance_business": {"bg": "#171614", "card": "#FAF2DC", "primary": "#065F46", "accent": "#F59E0B", "ink": "#1C1917", "mood": "dark_mat"},
    "breaking_disaster": {"bg": "#0E1217", "card": "#1B222C", "primary": "#DC2626", "accent": "#F59E0B", "ink": "#F8FAFC", "mood": "dark_mat"},
    "india_stories": {"bg": "#1E1614", "card": "#FBF3E4", "primary": "#C2410C", "accent": "#3730A3", "ink": "#FFF7ED", "mood": "dark_mat"},
    "history_culture": {"bg": "#241C14", "card": "#EFE3C8", "primary": "#9A3412", "accent": "#92400E", "ink": "#292018", "mood": "warm_archive"},
}
NICHE_DESK_TOKENS = {k: _BASE_DESK[v] for k, v in NICHE_WORLD_MAP.items() if v in _BASE_DESK}
NICHE_DESK_TOKENS.update(_BASE_DESK)

_UA = {"User-Agent": "ShortsEmpireHybridBot/1.0 (+educational-documentary-pipeline)"}


class _Heartbeat(threading.Thread):
    def __init__(self, queue_id: int) -> None:
        super().__init__(daemon=True)
        self.queue_id = queue_id
        self._stop_ev = threading.Event()

    def run(self) -> None:
        while not self._stop_ev.wait(HEARTBEAT_SEC):
            ok = job_queue.update_heartbeat(self.queue_id)
            print(f"[GH-FALLBACK] heartbeat queue_id={self.queue_id} ok={ok}", flush=True)

    def stop(self) -> None:
        self._stop_ev.set()
        self.join(timeout=5.0)


def _slug_comp(text: str) -> Tuple[str, str]:
    slug = re.sub(r"[^a-z0-9]+", "_", str(text or "").lower()).strip("_")[:32] or "gh_ep"
    comp = "GhEp" + "".join(part.capitalize() for part in slug.split("_") if part)[:28]
    return slug, comp


def _validate_pure_devanagari(text: str) -> Tuple[bool, str]:
    if re.search(r"[A-Za-z]", text):
        return False, "contains_latin"
    if re.search(r"[0-9]", text):
        return False, "contains_arabic_digits"
    return True, "ok"


def _npx_cmd() -> str:
    return "npx.cmd" if os.name == "nt" else "npx"


def _ffmpeg_cmd() -> str:
    return shutil.which("ffmpeg") or "ffmpeg"


def _ffprobe_cmd() -> str:
    found = shutil.which("ffprobe")
    if found:
        return found
    ff = _ffmpeg_cmd()
    cand = Path(ff).with_name("ffprobe.exe" if os.name == "nt" else "ffprobe")
    return str(cand) if cand.is_file() else "ffprobe"


def _probe_audio_stream(media_path: Path) -> Tuple[bool, float]:
    """Return (has_audio_stream, duration_sec) using ffprobe with ffmpeg stderr fallback."""
    if not media_path.is_file():
        return False, 0.0
    try:
        r = subprocess.run(
            [
                _ffprobe_cmd(), "-v", "error",
                "-show_entries", "stream=codec_type:format=duration",
                "-of", "json", str(media_path),
            ],
            capture_output=True, text=True, timeout=30,
        )
        if r.returncode == 0 and r.stdout.strip():
            info = json.loads(r.stdout)
            streams = info.get("streams") or []
            has_aud = any(str(s.get("codec_type") or "").lower() == "audio" for s in streams)
            dur = float((info.get("format") or {}).get("duration") or 0.0)
            return has_aud, dur
    except Exception:
        pass
    try:
        r2 = subprocess.run(
            [_ffmpeg_cmd(), "-hide_banner", "-i", str(media_path)],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30,
        )
        txt = (r2.stderr or "") + "\n" + (r2.stdout or "")
        has_aud = bool(re.search(r"Stream\s+#\d+:\d+.*:\s*Audio:", txt))
        dm = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", txt)
        dur = (int(dm.group(1)) * 3600 + int(dm.group(2)) * 60 + float(dm.group(3))) if dm else 0.0
        return has_aud, dur
    except Exception:
        return False, 0.0


def _measure_volumedetect_db(media_path: Path) -> Tuple[Optional[float], Optional[float], str]:
    """Run ffmpeg volumedetect and return (mean_volume_db, max_volume_db, raw_excerpt)."""
    if not media_path.is_file():
        return None, None, "file_missing"
    r = subprocess.run(
        [_ffmpeg_cmd(), "-hide_banner", "-i", str(media_path), "-af", "volumedetect", "-f", "null", "-"],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=90,
    )
    txt = (r.stderr or "") + "\n" + (r.stdout or "")
    mm = re.search(r"mean_volume:\s*([-\d.]+|[-+]?inf)\s*dB", txt, re.I)
    mx = re.search(r"max_volume:\s*([-\d.]+|[-+]?inf)\s*dB", txt, re.I)

    def _parse_db(m: Optional[re.Match[str]]) -> Optional[float]:
        if not m:
            return None
        tok = m.group(1).lower()
        if "inf" in tok:
            return -99.0 if tok.startswith("-") else 0.0
        try:
            return float(tok)
        except ValueError:
            return None

    return _parse_db(mm), _parse_db(mx), txt[-320:].strip()


def _assert_audible_audio(
    media_path: Path,
    label: str,
    *,
    min_mean_db: float = -42.0,
    min_max_db: float = -32.0,
    min_duration_sec: float = 3.0,
) -> Dict[str, Any]:
    """Hard gate: abort loudly if voiceover WAV or final MP4 is missing, too short, or silent."""
    if not media_path.is_file() or media_path.stat().st_size < 4096:
        raise RuntimeError(f"silent_audio_{label}:file_missing_or_tiny")
    has_aud, dur = _probe_audio_stream(media_path)
    if not has_aud:
        raise RuntimeError(f"silent_audio_{label}:no_audio_stream")
    if dur < min_duration_sec:
        raise RuntimeError(f"silent_audio_{label}:duration_too_short_{dur:.2f}s")
    mean_db, max_db, tail = _measure_volumedetect_db(media_path)
    if mean_db is None or max_db is None:
        raise RuntimeError(f"silent_audio_{label}:volumedetect_unreadable:{tail[:140]}")
    if mean_db < min_mean_db or max_db < min_max_db:
        raise RuntimeError(
            f"silent_audio_{label}:mean={mean_db:.1f}dB max={max_db:.1f}dB dur={dur:.2f}s "
            f"(min_mean={min_mean_db:.1f}dB min_max={min_max_db:.1f}dB)"
        )
    return {"label": label, "duration_sec": round(dur, 2), "mean_db": round(mean_db, 1), "max_db": round(max_db, 1)}


def _mux_video_and_audio(raw_mp4: Path, wav_path: Path, out_mp4: Path) -> Tuple[bool, str]:
    """Explicitly mix Remotion SFX (0:a:0, if present) + narration WAV (1:a:0), NEVER dropping voiceover."""
    vo_qa = _assert_audible_audio(wav_path, "narration_wav", min_mean_db=-42.0, min_duration_sec=2.0)
    has_raw_audio, _ = _probe_audio_stream(raw_mp4)
    sfx_mixed = False
    mux_err = ""

    if has_raw_audio:
        fc = (
            "[0:a:0]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,volume=0.80[sfx];"
            "[1:a:0]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,volume=1.0[vo];"
            "[vo][sfx]amix=inputs=2:duration=first:dropout_transition=0:normalize=0,alimiter=limit=0.95[aout]"
        )
        mux = subprocess.run(
            [
                _ffmpeg_cmd(), "-y", "-i", str(raw_mp4), "-i", str(wav_path),
                "-filter_complex", fc,
                "-map", "0:v:0", "-map", "[aout]",
                "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                "-shortest", "-movflags", "+faststart", str(out_mp4),
            ],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180,
        )
        if mux.returncode == 0 and out_mp4.is_file():
            sfx_mixed = True
        else:
            mux_err = (mux.stderr or "")[-220:]

    if not sfx_mixed:
        # Explicit stream map guarantees voiceover WAV (1:a:0) replaces any silent/problematic track in raw_mp4.
        mux2 = subprocess.run(
            [
                _ffmpeg_cmd(), "-y", "-i", str(raw_mp4), "-i", str(wav_path),
                "-map", "0:v:0", "-map", "1:a:0",
                "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                "-shortest", "-movflags", "+faststart", str(out_mp4),
            ],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180,
        )
        if mux2.returncode != 0 or not out_mp4.is_file():
            raw_mp4.unlink(missing_ok=True)
            return False, f"ffmpeg_mux_failed:{(mux2.stderr or mux_err)[-260:]}"

    raw_mp4.unlink(missing_ok=True)
    mb = out_mp4.stat().st_size / (1024 * 1024)
    if mb > TG_MAX_MB:
        slim = out_mp4.with_name(out_mp4.stem + "_slim.mp4")
        c_res = subprocess.run(
            [_ffmpeg_cmd(), "-y", "-i", str(out_mp4), "-c:v", "libx264", "-preset", "veryfast", "-crf", "27", "-pix_fmt", "yuv420p", "-c:a", "copy", "-movflags", "+faststart", str(slim)],
            capture_output=True, text=True, timeout=300,
        )
        if c_res.returncode == 0 and slim.is_file():
            slim.replace(out_mp4)
            mb = out_mp4.stat().st_size / (1024 * 1024)

    mp4_qa = _assert_audible_audio(out_mp4, "final_mp4", min_mean_db=-42.0, min_duration_sec=2.0)
    print(
        f"[AUDIO QA PASS] vo_mean={vo_qa['mean_db']}dB vo_max={vo_qa['max_db']}dB ({vo_qa['duration_sec']}s) | "
        f"mp4_mean={mp4_qa['mean_db']}dB mp4_max={mp4_qa['max_db']}dB ({mp4_qa['duration_sec']}s) | sfx_mixed={sfx_mixed}",
        flush=True,
    )
    return True, f"rendered_{mb:.1f}MB_audio_{mp4_qa['mean_db']}dB_sfx_{int(sfx_mixed)}"


def _load_recent_styles() -> Dict[str, Any]:
    if RECENT_STYLES_FILE.is_file():
        try:
            return json.loads(RECENT_STYLES_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"max_entries": 5, "episodes": []}


def _record_recent_style(job_id: str, niche_world: str, hook_prop: str, primitives: List[str]) -> None:
    data = _load_recent_styles()
    max_n = int(data.get("max_entries") or 5)
    eps = [e for e in (data.get("episodes") or []) if isinstance(e, dict) and e.get("job_id") != job_id]
    eps.insert(
        0,
        {
            "job_id": job_id,
            "version": "gh_fallback_v15",
            "date": datetime.now().strftime("%Y-%m-%d"),
            "niche_world": niche_world,
            "opening_hook_prop": hook_prop,
            "three_js_primitives_used": primitives,
            "runner": "github_mini_agent",
        },
    )
    data["episodes"] = eps[:max_n]
    RECENT_STYLES_FILE.parent.mkdir(parents=True, exist_ok=True)
    RECENT_STYLES_FILE.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


STUDIO_KIT_TEMPLATES: Tuple[str, ...] = (
    "HeroPoster",
    "MapOrGlobeCorridor",
    "NewspaperQuote",
    "NewspaperBroadsheet",
    "CollageGrid",
    "BarChart3D",
    "CounterSkyline",
    "WaffleGrid3D",
    "SplitCompare",
    "PinnedTimeline",
    "OutroCard",
    "VerticalCrossSection",
    "NumberedCauseCards",
    "MapPinPolaroid",
    "AccountabilityStack",
    "VideoClipBeat",
    "SocialPostCard",
)
OUTRO_TAIL_FRAMES = 66  # 2.2s @ 30fps (mandatory Newspaper Exclusive animated outro)
STUDIO_KIT_DATA_TEMPLATES = {
    "BarChart3D",
    "CounterSkyline",
    "WaffleGrid3D",
    "SplitCompare",
    "PinnedTimeline",
    "MapOrGlobeCorridor",
    "VerticalCrossSection",
    "MapPinPolaroid",
}
STUDIO_KIT_CREAM_TEMPLATES = {"NewspaperQuote", "NewspaperBroadsheet", "PinnedTimeline"}
STUDIO_KIT_SFX_MAP = {
    "whoosh": "whoosh.wav",
    "pop": "ui_pop.wav",
    "paper": "paper_flip.wav",
    "impact": "sub_impact.wav",
    "tick": "tick.wav",
}


def _dhash_64(img: Image.Image) -> int:
    """Compute 64-bit grayscale difference hash using Pillow only (zero OpenCV needed)."""
    small = img.convert("L").resize((9, 8), Image.Resampling.BILINEAR)
    px = list(small.getdata())
    bits = 0
    for row in range(8):
        off = row * 9
        for col in range(8):
            bits = (bits << 1) | (1 if px[off + col] > px[off + col + 1] else 0)
    return bits


def _hamming64(a: int, b: int) -> int:
    return (a ^ b).bit_count()


def _collect_photo_candidates(
    harvest: Dict[str, Any],
    extra_pools: Optional[List[Any]] = None,
) -> List[Dict[str, str]]:
    candidates: List[Dict[str, str]] = []
    sources: List[Tuple[str, Any]] = []
    for bucket in ("wikimedia_photos", "nasa", "openverse", "photos", "images"):
        sources.append((bucket, harvest.get(bucket)))
    for idx, pool in enumerate(extra_pools or []):
        sources.append((f"pool_{idx}", pool))

    for label, rows in sources:
        if not isinstance(rows, list):
            continue
        for it in rows:
            if not isinstance(it, dict):
                continue
            u = str(it.get("url") or it.get("image_url") or it.get("thumb_url") or "").strip()
            if u.startswith("http") and not compliance_agent.WATERMARK_BLOCK_RE.search(u):
                candidates.append(
                    {
                        "url": u,
                        "source": str(it.get("source") or label),
                        "caption": str(it.get("title") or it.get("description") or it.get("caption") or "")[:120],
                        "license": str(it.get("license") or label),
                    }
                )
    seen: set[str] = set()
    uniq: List[Dict[str, str]] = []
    for c in candidates:
        key = c["url"].split("#", 1)[0]
        if key not in seen:
            seen.add(key)
            uniq.append(c)
    return uniq


LOCKED_MASTHEAD = "NEWSPAPER EXCLUSIVE"
_IST_TZ = timezone(timedelta(hours=5, minutes=30))


def _current_ist_date() -> Tuple[str, str, int]:
    """Return (YYYY-MM-DD, 'Month DD, YYYY', year) strictly in IST."""
    now = datetime.now(_IST_TZ)
    return now.strftime("%Y-%m-%d"), now.strftime("%B %d, %Y"), now.year


def _dedupe_repeated_phrases(text: str) -> str:
    """Collapse consecutive duplicated Hindi/English phrases (2..8 words or pipe/dash halves)."""
    s = re.sub(r"\s+", " ", str(text or "")).strip()
    if not s:
        return ""
    # Exact duplicated halves separated by delimiter (e.g. "Headline | Headline")
    parts = [p.strip() for p in re.split(r"\s*[|—–]\s*", s) if p.strip()]
    if len(parts) >= 2:
        dedup_parts: List[str] = []
        seen_p: set[str] = set()
        for p in parts:
            pk = p.lower()
            if pk not in seen_p:
                seen_p.add(pk)
                dedup_parts.append(p)
        s = " | ".join(dedup_parts)
    # Consecutive repeated multi-word n-grams (8 down to 2 words; Devanagari + Latin safe)
    tokens = s.split()
    changed = True
    while changed and len(tokens) >= 4:
        changed = False
        max_k = min(8, len(tokens) // 2)
        for k in range(max_k, 1, -1):
            i = 0
            while i + 2 * k <= len(tokens):
                seg1 = [t.strip(".,!?;:\"'()[]{}").lower() for t in tokens[i : i + k]]
                seg2 = [t.strip(".,!?;:\"'()[]{}").lower() for t in tokens[i + k : i + 2 * k]]
                if seg1 == seg2 and any(seg1):
                    del tokens[i + k : i + 2 * k]
                    changed = True
                else:
                    i += 1
            if changed:
                break
    return " ".join(tokens).strip()


def _build_verified_corpus(harvest: Optional[Dict[str, Any]], winner_bundle: Optional[Dict[str, Any]] = None) -> str:
    """Build lowercase searchable text from scraped articles/facts to ground quotes, handles & stats."""
    chunks: List[str] = []
    if isinstance(harvest, dict):
        for art in (harvest.get("articles") or []):
            if isinstance(art, dict):
                chunks.extend([
                    str(art.get("title") or ""),
                    str(art.get("snippet") or ""),
                    str(art.get("source") or ""),
                    str(art.get("url") or ""),
                    str(art.get("author") or ""),
                ])
        for bkt in ("social_posts", "tweets", "x_posts"):
            for sp in (harvest.get(bkt) or []):
                if isinstance(sp, dict):
                    chunks.extend([
                        str(sp.get("text") or sp.get("content") or ""),
                        str(sp.get("author") or ""),
                        str(sp.get("handle") or ""),
                        str(sp.get("url") or ""),
                    ])
    if isinstance(winner_bundle, dict):
        chap = ((winner_bundle.get("supervisor") or {}).get("final_chapter") or {})
        if isinstance(chap, dict):
            chunks.append(json.dumps(chap, ensure_ascii=False)[:4000])
        for rep in (winner_bundle.get("agents") or []):
            if not isinstance(rep, dict):
                continue
            prop = rep.get("proposal") or {}
            if isinstance(prop, dict):
                for k in ("verified_facts", "key_metrics", "quotes", "sources"):
                    val = prop.get(k)
                    if val:
                        chunks.append(json.dumps(val, ensure_ascii=False)[:2000])
            for art in (rep.get("raw_scraped_articles") or []):
                if isinstance(art, dict):
                    chunks.extend([
                        str(art.get("title") or ""),
                        str(art.get("snippet") or ""),
                        str(art.get("source") or ""),
                        str(art.get("url") or ""),
                    ])
    return re.sub(r"\s+", " ", " ".join(chunks)).lower()


_SOCIAL_URL_RE = re.compile(
    r"https?://(?:www\.|mobile\.)?(?:x\.com|twitter\.com|instagram\.com/(?:p|reel))/[A-Za-z0-9_./-]+",
    re.I,
)


def _extract_verified_social_posts(
    harvest: Optional[Dict[str, Any]],
    winner_bundle: Optional[Dict[str, Any]] = None,
) -> List[Dict[str, str]]:
    """Return ONLY real verified tweet/X/Instagram posts backed by scraped data/URLs."""
    verified: List[Dict[str, str]] = []
    seen: set[str] = set()
    if isinstance(harvest, dict):
        for bkt in ("social_posts", "tweets", "x_posts"):
            rows = harvest.get(bkt)
            if not isinstance(rows, list):
                continue
            for it in rows:
                if not isinstance(it, dict):
                    continue
                u = str(it.get("url") or "").strip()
                txt = str(it.get("text") or it.get("content") or it.get("title") or "").strip()
                if u and _SOCIAL_URL_RE.search(u) and txt and u not in seen:
                    seen.add(u)
                    verified.append({
                        "url": u,
                        "author": str(it.get("author") or "").strip(),
                        "handle": str(it.get("handle") or "").strip(),
                        "text": txt[:260],
                    })
        for art in (harvest.get("articles") or []):
            if not isinstance(art, dict):
                continue
            u = str(art.get("url") or "").strip()
            txt = str(art.get("snippet") or art.get("title") or "").strip()
            if u and _SOCIAL_URL_RE.search(u) and txt and u not in seen:
                seen.add(u)
                verified.append({
                    "url": u,
                    "author": str(art.get("source") or art.get("author") or "").strip(),
                    "handle": "",
                    "text": txt[:260],
                })
    if isinstance(winner_bundle, dict):
        for rep in (winner_bundle.get("agents") or []):
            if not isinstance(rep, dict):
                continue
            for art in (rep.get("raw_scraped_articles") or []):
                if not isinstance(art, dict):
                    continue
                u = str(art.get("url") or "").strip()
                txt = str(art.get("snippet") or art.get("title") or "").strip()
                if u and _SOCIAL_URL_RE.search(u) and txt and u not in seen:
                    seen.add(u)
                    verified.append({
                        "url": u,
                        "author": str(art.get("source") or "").strip(),
                        "handle": "",
                        "text": txt[:260],
                    })
    return verified


def _is_text_grounded_in_corpus(needle: str, corpus_low: str) -> bool:
    """True if person/handle name appears in verified scraped corpus."""
    s = re.sub(r"\s+", " ", str(needle or "").strip()).lower().lstrip("@")
    if not s or len(s) < 3 or not corpus_low:
        return False
    return s in corpus_low


def _is_unverified_100_stat(stat_val: str, corpus_low: str) -> bool:
    """Reject fake filler '100%' stats unless backed by verified scraped sources."""
    s = str(stat_val or "").strip()
    if not s:
        return False
    if re.search(r"\b100\s*%(?!\d)|\b100\s+percent\b", s, re.I):
        if re.search(r"\b100\s*%|\b100\s+percent\b|100\s*प्रतिशत|शत\s*प्रतिशत", corpus_low or "", re.I):
            return False
        return True
    return False


_ALL_16 = STUDIO_KIT_TEMPLATES
CLOUD_EXCLUDED_TEMPLATES = {"VerticalCrossSection", "SplitCompare"}
NICHE_TEMPLATE_ALLOWLIST: Dict[str, Tuple[str, ...]] = {
    "ai_tech": (
        "HeroPoster", "VideoClipBeat", "SocialPostCard", "NewspaperQuote", "NewspaperBroadsheet", "CollageGrid",
        "BarChart3D", "CounterSkyline", "WaffleGrid3D", "NumberedCauseCards",
        "PinnedTimeline", "AccountabilityStack", "OutroCard",
    ),
    "geopolitics": (
        "HeroPoster", "VideoClipBeat", "MapOrGlobeCorridor", "MapPinPolaroid", "NewspaperQuote", "NewspaperBroadsheet",
        "SocialPostCard", "CollageGrid", "NumberedCauseCards", "PinnedTimeline", "AccountabilityStack",
        "CounterSkyline", "OutroCard",
    ),
    "cricket_sports": (
        "HeroPoster", "VideoClipBeat", "SocialPostCard", "NewspaperQuote", "NewspaperBroadsheet", "CollageGrid",
        "CounterSkyline", "NumberedCauseCards", "PinnedTimeline", "BarChart3D",
        "WaffleGrid3D", "OutroCard",
    ),
    "bollywood_ent": (
        "HeroPoster", "VideoClipBeat", "SocialPostCard", "NewspaperQuote", "NewspaperBroadsheet", "CollageGrid",
        "CounterSkyline", "PinnedTimeline", "NumberedCauseCards", "OutroCard",
    ),
    "finance_business": tuple(t for t in _ALL_16 if t not in CLOUD_EXCLUDED_TEMPLATES),
    "breaking_disaster": (
        "HeroPoster", "VideoClipBeat", "MapPinPolaroid", "NumberedCauseCards",
        "NewspaperQuote", "NewspaperBroadsheet", "SocialPostCard", "PinnedTimeline", "AccountabilityStack", "CounterSkyline",
        "CollageGrid", "OutroCard",
    ),
    "india_stories": (
        "HeroPoster", "VideoClipBeat", "MapPinPolaroid", "SocialPostCard", "NewspaperQuote", "NewspaperBroadsheet",
        "CollageGrid", "NumberedCauseCards", "PinnedTimeline", "AccountabilityStack", "CounterSkyline",
        "OutroCard",
    ),
    "history_culture": (
        "HeroPoster", "VideoClipBeat", "MapPinPolaroid", "NewspaperQuote", "NewspaperBroadsheet", "CollageGrid",
        "PinnedTimeline", "NumberedCauseCards", "CounterSkyline", "OutroCard",
    ),
}
NICHE_TEMPLATE_ALLOWLIST["finance_policy"] = NICHE_TEMPLATE_ALLOWLIST["finance_business"]
NICHE_TEMPLATE_ALLOWLIST["tech_ai"] = NICHE_TEMPLATE_ALLOWLIST["ai_tech"]
NICHE_TEMPLATE_ALLOWLIST["space_science"] = NICHE_TEMPLATE_ALLOWLIST["ai_tech"]
NICHE_TEMPLATE_ALLOWLIST["sports_culture"] = NICHE_TEMPLATE_ALLOWLIST["cricket_sports"]
NICHE_TEMPLATE_ALLOWLIST["crime_noir"] = NICHE_TEMPLATE_ALLOWLIST["breaking_disaster"]
NICHE_TEMPLATE_ALLOWLIST["history_archive"] = NICHE_TEMPLATE_ALLOWLIST["history_culture"]

NEW_STUDIO_BLOCKS: Tuple[str, ...] = (
    "VideoClipBeat",
    "NumberedCauseCards",
    "MapPinPolaroid",
    "AccountabilityStack",
)
NICHE_GENERIC_PHOTO_QUERIES: Dict[str, Tuple[str, ...]] = {
    "ai_tech": (
        "data center server racks",
        "GPU microchip semiconductor",
        "software engineers coding office",
        "supercomputer cluster",
    ),
    "geopolitics": (
        "diplomatic summit flags conference",
        "cargo ship port global trade",
        "parliament building architecture",
        "naval vessel ocean patrol",
    ),
    "cricket_sports": (
        "cricket stadium night floodlights",
        "cricket match pitch crowd",
        "cricket bat ball action",
        "sports arena spectators",
    ),
    "bollywood_ent": (
        "film festival red carpet cinema",
        "movie theater premiere audience",
        "cinema camera film production set",
        "stage spotlight concert performance",
    ),
    "finance_business": (
        "stock exchange trading screen",
        "Reserve Bank India Mumbai building",
        "corporate financial district skyline",
        "digital payment smartphone market",
    ),
    "breaking_disaster": (
        "emergency rescue team disaster response",
        "ambulance siren city night",
        "monsoon storm clouds heavy rain",
        "firefighters rescue operation",
    ),
    "india_stories": (
        "Indian railway station train platform",
        "busy Indian city street market",
        "Indian university students campus",
        "rural India village solar infrastructure",
    ),
    "history_culture": (
        "ancient Indian temple architecture stone",
        "historic fort courtyard India",
        "museum manuscript archive artifact",
        "heritage monument sunset India",
    ),
}
NICHE_GENERIC_VIDEO_QUERIES: Dict[str, Tuple[str, ...]] = {
    "ai_tech": ("data center server", "supercomputer", "semiconductor microchip"),
    "geopolitics": ("cargo ship port", "united nations summit"),
    "cricket_sports": ("cricket stadium", "cricket match"),
    "bollywood_ent": ("cinema camera", "stage spotlight"),
    "finance_business": ("stock market", "financial skyline"),
    "breaking_disaster": ("emergency rescue", "heavy rain storm"),
    "india_stories": ("Indian train", "India city street"),
    "history_culture": ("historic monument", "ancient temple"),
}
_JUNK_PHOTO_RE = re.compile(
    r"\b(cartoon|caricature|comic|meme|infographic|flowchart|roadmap|diagram|chart|graph|table|"
    r"screenshot|slideshare|slide|ppt|poster|flyer|brochure|collage|watermark|shutterstock|getty)\b",
    re.I,
)
_TECH_AI_MISMATCH_RE = re.compile(
    r"\b(diplomat|diplomats|diplomacy|ambassador|parliament|embassy|treaty|cargo\s*tarp|blue\s*tarp|"
    r"packing|pallet|crates?|warehouse\s*tarp|rocket\s*transport|fairing|balloon|parade|election\s*rally)\b",
    re.I,
)
_SPORT_MISMATCH_RE = re.compile(
    r"\b(coral|reef|aquarium|fish|shark|whale|jellyfish|volleyball|rugby|nrl|afl|nfl|nba|baseball|soccer|football|tennis|hockey|golf|swimming|boxing|mma|wwe)\b",
    re.I,
)

_TTS_ACRONYM_MAP_HI: Tuple[Tuple[str, str], ...] = (
    (r"\bT20I\b", "टी ट्वेंटी आई"),
    (r"\bT20s?\b", "टी ट्वेंटी"),
    (r"\bODIs?\b", "ओ डी आई"),
    (r"\bIPL\b", "आई पी एल"),
    (r"\bWTC\b", "डब्ल्यू टी सी"),
    (r"\bBCCI\b", "बी सी सी आई"),
    (r"\bICC\b", "आई सी सी"),
    (r"\bDRS\b", "डी आर एस"),
    (r"\bLBW\b", "एल बी डब्ल्यू"),
    (r"\bNRR\b", "एन आर आर"),
    (r"\bUPI\b", "यू पी आई"),
    (r"\bRBI\b", "आर बी आई"),
    (r"\bSEBI\b", "सेबी"),
    (r"\bGDP\b", "जी डी पी"),
    (r"\bGST\b", "जी एस टी"),
    (r"\bEMI\b", "ई एम आई"),
    (r"\bIPO\b", "आई पी ओ"),
    (r"\bISRO\b", "इसरो"),
    (r"\bDRDO\b", "डी आर डी ओ"),
    (r"\bNASA\b", "नासा"),
    (r"\bAI\b", "ए आई"),
    (r"\bEV\b", "ई वी"),
    (r"\bPM\b", "पी एम"),
    (r"\bCM\b", "सी एम"),
    (r"\bUSA\b", "यू एस ए"),
    (r"\bUAE\b", "यू ए ई"),
    (r"\bUK\b", "यू के"),
    (r"\bUS\b", "यू एस"),
    (r"टी[\s\-]*बीस\b", "टी ट्वेंटी"),
    (r"\bT[\s\-]*bees\b", "टी ट्वेंटी"),
)


def _normalize_tts_acronyms(text: str) -> str:
    """Ensure cricket/finance/tech acronyms speak naturally in Devanagari Hindi (never 'T-bees')."""
    out = str(text or "")
    for pat, repl in _TTS_ACRONYM_MAP_HI:
        out = re.sub(pat, repl, out, flags=re.I)
    return out


def _has_real_map_data(cand: Dict[str, Any]) -> bool:
    fl = str(cand.get("from_label") or "").strip()
    tl = str(cand.get("to_label") or "").strip()
    fc = cand.get("from_coords")
    tc = cand.get("to_coords")
    return bool(
        fl and tl
        and isinstance(fc, list) and len(fc) == 2 and all(isinstance(x, (int, float)) for x in fc)
        and isinstance(tc, list) and len(tc) == 2 and all(isinstance(x, (int, float)) for x in tc)
    )


def _is_trivial_bar_chart(bars: Any) -> bool:
    if not isinstance(bars, list) or len(bars) < 2:
        return True
    vals: List[float] = []
    labels: List[str] = []
    val_labels: List[str] = []
    for b in bars:
        if not isinstance(b, dict):
            return True
        v = b.get("value")
        if not isinstance(v, (int, float)) or isinstance(v, bool) or float(v) < 0:
            return True
        vals.append(float(v))
        labels.append(str(b.get("label") or "").strip())
        val_labels.append(str(b.get("valueLabel") or "").strip())
    if all(re.match(r"^(t|b|bar|item|step|point)\s*\d+$", lb, re.I) for lb in labels):
        return True
    if any(re.search(r"\b(legacy|baseline|dummy|placeholder|sample|none|n/a|tbd)\b", lb, re.I) for lb in labels):
        return True
    if len(vals) == 2 and any(v == 0.0 for v in vals):
        return True
    if all(v == vals[0] for v in vals):
        return True
    seq_inc = all(vals[i] == vals[0] + i for i in range(1, len(vals)))
    if seq_inc and vals[0] == 1.0 and not any(re.search(r"[%$₹A-Za-z]", vl) for vl in val_labels):
        return True
    return False


_PLACEHOLDER_SIDE_RE = re.compile(r"^(side\s*[ab]|option\s*[ab]|old|new|[ab])$", re.I)
_PLACEHOLDER_CODE_RE = re.compile(r"^(a|b|src|dst|x|y)$", re.I)
_GENERIC_QUOTE_AUTHOR_RE = re.compile(
    r"\b(expert\s*panel|technology\s*analyst|tech\s*analyst|industry\s*expert|industry\s*analyst|"
    r"chief\s*analyst|market\s*desk|financial\s*analyst|policy\s*desk|senior\s*analyst|data\s*analyst|"
    r"analysts?|experts?|observers?|sources?|officials?|reports?|desk|panel|insider|insiders|"
    r"anonymous|unknown|market\s*watcher|commentator|spokesperson|staff\s*reporter|newsroom|"
    r"editorial\s*team|research\s*team|briefing\s*team|unnamed|"
    r"rajeev\s+sharma|anil\s+kumar|amit\s+verma|priya\s+singh|john\s+doe|jane\s+doe|"
    r"rahul\s+verma|vikram\s+sharma|suresh\s+kumar|deepak\s+sharma|neha\s+sharma|"
    r"ananya\s+sharma|rohan\s+verma|pooja\s+verma|arjun\s+kumar|sanjay\s+kumar|rakesh\s+kumar|manish\s+kumar)\b",
    re.I,
)
_VERIFIED_ORG_AUTHOR_RE = re.compile(
    r"\b(pib|press\s+information\s+bureau|isro|drdo|rbi|reserve\s+bank|sebi|npci|meity|ministry|"
    r"supreme\s+court|high\s+court|who|world\s+health|un|united\s+nations|nasa|reuters|pti|ani|"
    r"bcci|icc|imd|niti\s+aayog|government\s+of\s+india|govt\s+of\s+india|openai|google|nvidia|microsoft)\b",
    re.I,
)
_CLICHE_QUOTE_TEXT_RE = re.compile(
    r"(transform\s+the\s+technological\s+landscape|game\s*changer|every\s+run\s+matters|"
    r"paradigm\s+shift|new\s+era\s+of|only\s+time\s+will\s+tell|tip\s+of\s+the\s+iceberg|"
    r"unlock\s+the\s+full\s+potential|revolutionary\s+leap|captain'?s\s+strategy\s+will\s+dictate)",
    re.I,
)
_FILLER_TIMELINE_RE = re.compile(
    r"\b(local\s*boost|standards|leadership|international\s*benchmarks?|initial\s*proposal|"
    r"review\s*&\s*debate|next\s*decision|key\s*milestone|stakeholder\s*feedback|phase\s*\d+|stage\s*\d+|step\s*\d+)\b",
    re.I,
)


def _has_real_split_compare(cand: Dict[str, Any]) -> bool:
    ot = str(cand.get("old_title") or "").strip()
    nt = str(cand.get("new_title") or "").strip()
    if not ot or not nt:
        return False
    if _PLACEHOLDER_SIDE_RE.match(ot) or _PLACEHOLDER_SIDE_RE.match(nt):
        return False
    old_tags = cand.get("old_tags") if isinstance(cand.get("old_tags"), list) else []
    has_old = bool(str(cand.get("old_desc") or "").strip() or str(cand.get("old_badge") or "").strip() or any(str(t or "").strip() for t in old_tags))
    fc = str(cand.get("new_from_code") or "").strip()
    tc = str(cand.get("new_to_code") or "").strip()
    has_codes = bool(fc and tc and not _PLACEHOLDER_CODE_RE.match(fc) and not _PLACEHOLDER_CODE_RE.match(tc))
    has_new = bool(str(cand.get("new_desc") or "").strip() or str(cand.get("new_badge") or "").strip() or has_codes)
    return has_old and has_new


def _bar_chart_math_contradiction(cand: Dict[str, Any], beat_ctx: str = "") -> Tuple[bool, str]:
    """Reject BarChart3D when headline delta (e.g. '50 bps') contradicts bar value delta (e.g. 4.9% -> 6.0%)."""
    bars = cand.get("bars")
    if not isinstance(bars, list) or len(bars) < 2:
        return True, "missing_bars"
    vals: List[float] = []
    has_pct_unit = "%" in str(cand.get("stat_suffix") or "") or "%" in str(cand.get("stat_value") or "")
    for b in bars:
        if isinstance(b, dict) and isinstance(b.get("value"), (int, float)) and not isinstance(b.get("value"), bool):
            vals.append(float(b["value"]))
            if "%" in str(b.get("valueLabel") or ""):
                has_pct_unit = True
    if len(vals) < 2:
        return True, "non_numeric_bars"

    text_blob = " ".join(
        str(cand.get(k) or "") for k in ("eyebrow", "headline", "subline", "stat_value", "stat_label")
    ) + " " + str(beat_ctx or "")

    bps_m = re.search(r"(\d+(?:\.\d+)?)\s*(?:bps|basis\s+points?)", text_blob, re.I)
    if bps_m:
        stated_bps = float(bps_m.group(1))
        bar_deltas_bps = [abs(vals[i] - vals[i - 1]) * 100.0 for i in range(1, len(vals))]
        range_bps = abs(max(vals) - min(vals)) * 100.0
        all_deltas = bar_deltas_bps + [range_bps]
        if stated_bps > 0 and all_deltas:
            tol = max(10.0, stated_bps * 0.25)
            # Only compare percentage-scale bars (e.g. repo rate 4.9 -> 6.0)
            if max(vals) <= 30.0 or has_pct_unit:
                if not any(abs(d - stated_bps) <= tol for d in all_deltas):
                    return True, f"bps_mismatch:stated={stated_bps:g}_vs_range={range_bps:g}"

    pct_delta_m = re.search(
        r"(\d+(?:\.\d+)?)\s*(?:%|percent|percentage\s+points?)\s*(?:hike|cut|jump|drop|rise|fall|increase|decrease)",
        text_blob,
        re.I,
    )
    if pct_delta_m and (has_pct_unit or max(vals) <= 30.0):
        stated_pp = float(pct_delta_m.group(1))
        bar_deltas_pp = [abs(vals[i] - vals[i - 1]) for i in range(1, len(vals))] + [abs(max(vals) - min(vals))]
        if stated_pp > 0 and stated_pp <= 15.0:
            tol_pp = max(0.15, stated_pp * 0.25)
            # Ignore when headline mentions absolute rate like "6% hike" only if stated is clearly a delta < 3%
            if stated_pp < 3.0 and not any(abs(d - stated_pp) <= tol_pp for d in bar_deltas_pp):
                return True, f"pct_delta_mismatch:stated={stated_pp:g}_vs_range={abs(max(vals) - min(vals)):.2f}"

    return False, "ok"


def _is_generic_quote_author(author: str) -> bool:
    """Reject generic/anonymous quote labels AND single-word non-org labels lacking a real person/org name."""
    a = str(author or "").strip()
    if not a:
        return True
    if _GENERIC_QUOTE_AUTHOR_RE.search(a):
        return True
    words = [w for w in re.findall(r"[A-Za-z][A-Za-z'.-]*", a) if len(w) >= 2]
    if _VERIFIED_ORG_AUTHOR_RE.search(a):
        return False
    return len(words) < 2


def _is_cliche_quote_text(text: str) -> bool:
    return bool(_CLICHE_QUOTE_TEXT_RE.search(str(text or "")))


def _is_filler_timeline(items: Any) -> bool:
    if not isinstance(items, list) or len(items) < 3:
        return True
    filler_hits = 0
    for it in items[:3]:
        if not isinstance(it, dict):
            return True
        t_lbl = str(it.get("title") or "").strip()
        d_lbl = str(it.get("date") or "").strip()
        desc = str(it.get("desc") or "").strip()
        if not t_lbl or not d_lbl:
            return True
        if _FILLER_TIMELINE_RE.search(f"{t_lbl} {d_lbl} {desc}"):
            filler_hits += 1
    return filler_hits >= 1


def _has_real_waffle_data(cand: Dict[str, Any]) -> bool:
    hc = cand.get("waffle_highlight_count")
    has_hc = isinstance(hc, (int, float)) and 0 < float(hc) < 100
    sv = str(cand.get("stat_value") or "").strip()
    has_real_stat = bool(sv and not re.fullmatch(r"100%?", sv))
    has_range = isinstance(cand.get("stat_from"), (int, float)) and isinstance(cand.get("stat_to"), (int, float))
    return has_hc or has_real_stat or has_range


def _verify_photo_relevance_vision(
    img_path: Path,
    topic: str,
    niche: str,
    caption: str,
    env: Optional[Dict[str, str]] = None,
) -> Tuple[bool, int, str, str]:
    """Strict Gemini multimodal Vision QA gate (score >= 8, no infographics/cartoons/heavy text, returns subject_type)."""
    e = env or {}
    key = (e.get("GEMINI_API_KEY") or "").strip() or ((e.get("GEMINI_API_KEYS") or "").split(",")[0].strip())
    meta_blob = f"{caption} {img_path.name}"
    if _JUNK_PHOTO_RE.search(meta_blob):
        return False, 1, "deterministic_infographic_or_cartoon", "graphic"
    # Fast deterministic mismatch rejects before spending Vision API calls
    if re.search(r"\b(cricket|ipl|t20|odi|test match|bcci|kohli|rohit|bumrah)\b", f"{topic} {niche}", re.I):
        if _SPORT_MISMATCH_RE.search(meta_blob):
            return False, 1, "deterministic_wrong_sport_or_aquarium", "scene"
    niche_canon = NICHE_WORLD_MAP.get(niche, niche)
    if niche_canon == "ai_tech" or re.search(r"\b(ai|artificial intelligence|gpu|semiconductor|llm|supercomputer)\b", topic, re.I):
        if _TECH_AI_MISMATCH_RE.search(meta_blob):
            return False, 1, "deterministic_tech_mismatch_diplomacy_or_cargo", "scene"

    if not key:
        return True, 8, "VISION_PHOTO_QA_SKIPPED:no_gemini_key", "scene"

    try:
        raw_bytes = img_path.read_bytes()
        mime = "image/png" if img_path.suffix.lower() == ".png" else "image/jpeg"
        b64 = base64.b64encode(raw_bytes).decode("ascii")
        prompt = (
            f'Strict photo relevance QA for a YouTube Short about: "{topic}" (niche: {niche_canon}). '
            "Only pass clean REAL editorial photographs that GENUINELY match this topic/niche. "
            "REJECT: infographics, charts, slides, tables, screenshots, cartoons, caricatures, memes, "
            "heavy overlaid text, watermarks, unrelated politics/diplomats/parliament for tech stories, "
            "wrapped cargo/blue tarps, coral reefs, or wrong sports. "
            'Return STRICT JSON ONLY: {"relevant": false, "score": 0, "is_infographic_or_chart": false, '
            '"is_cartoon_or_meme": false, "has_heavy_text": false, "subject_type": "person|scene|object|graphic", "reason": "short reason"}.'
        )
        for model in ("gemini-3.5-flash-lite", "gemini-flash-lite-latest"):
            r = httpx.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}",
                json={
                    "contents": [{"parts": [{"text": prompt}, {"inline_data": {"mime_type": mime, "data": b64}}]}],
                    "generationConfig": {"temperature": 0.0, "responseMimeType": "application/json", "maxOutputTokens": 220},
                },
                timeout=18.0,
            )
            if r.status_code == 429:
                continue
            if r.status_code != 200:
                return True, 8, f"VISION_PHOTO_QA_SKIPPED:HTTP_{r.status_code}", "scene"
            txt = "".join(p.get("text", "") for p in ((r.json().get("candidates") or [{}])[0].get("content", {}).get("parts") or []))
            parsed = json.loads(txt)
            sc = int(round(float(parsed.get("score") or 0)))
            rel = bool(parsed.get("relevant"))
            is_info = bool(parsed.get("is_infographic_or_chart"))
            is_cart = bool(parsed.get("is_cartoon_or_meme"))
            heavy_txt = bool(parsed.get("has_heavy_text"))
            subj = str(parsed.get("subject_type") or "scene").strip().lower()
            if subj not in ("person", "scene", "object", "graphic"):
                subj = "scene"
            reason = str(parsed.get("reason") or "")[:90]
            if is_info:
                return False, sc, f"reject_infographic:{reason}", subj
            if is_cart:
                return False, sc, f"reject_cartoon_or_meme:{reason}", subj
            if heavy_txt:
                return False, sc, f"reject_heavy_text:{reason}", subj
            if subj == "graphic":
                return False, sc, f"reject_graphic:{reason}", subj
            ok_pass = rel and sc >= 8
            return ok_pass, sc, reason, subj
        return True, 8, "VISION_PHOTO_QA_SKIPPED:HTTP_429", "scene"
    except Exception as exc:
        return True, 8, f"VISION_PHOTO_QA_SKIPPED:{type(exc).__name__}", "scene"


def _search_broader_clean_photos(
    topic: str,
    niche: str,
    needed: int,
    existing_urls: set[str],
    env: Optional[Dict[str, str]] = None,
) -> List[Dict[str, str]]:
    """Zero-cost 2nd-pass fallback combining topic words + clean generic niche queries when Vision QA leaves < 6 photos."""
    niche_canon = NICHE_WORLD_MAP.get(niche, "breaking_disaster")
    stop = {
        "the", "and", "for", "with", "from", "that", "this", "how", "why", "what", "who",
        "amid", "over", "after", "into", "will", "has", "have", "says", "said", "latest",
        "news", "update", "report", "2024", "2025", "2026", "2027",
    }
    words = [w for w in re.findall(r"[A-Za-z][A-Za-z0-9]{2,}", topic or "") if w.lower() not in stop]
    queries: List[str] = []
    if len(words) >= 2:
        queries.append(" ".join(words[:3]))
    # Prioritize clean, generic, niche-relevant visual photography queries so Vision QA gets crisp real photos
    queries.extend(NICHE_GENERIC_PHOTO_QUERIES.get(niche_canon, NICHE_GENERIC_PHOTO_QUERIES["breaking_disaster"]))
    queries = list(dict.fromkeys(q for q in queries if q))[:5]

    out: List[Dict[str, str]] = []
    seen: set[str] = set(existing_urls)

    for q in queries:
        if len(out) >= max(8, needed * 4):
            break
        # 1. Wikimedia Commons API (zero-cost, high-res editorial/CC photos)
        try:
            r = httpx.get(
                "https://commons.wikimedia.org/w/api.php",
                params={
                    "action": "query",
                    "generator": "search",
                    "gsrnamespace": "6",
                    "gsrlimit": "8",
                    "gsrsearch": f"{q} filetype:bitmap",
                    "prop": "imageinfo",
                    "iiprop": "url|size|mime",
                    "iiurlwidth": "1200",
                    "format": "json",
                },
                headers=_UA,
                timeout=12.0,
            )
            if r.status_code == 200:
                pages = ((r.json().get("query") or {}).get("pages") or {}).values()
                for pg in pages:
                    ii = (pg.get("imageinfo") or [{}])[0]
                    mime = str(ii.get("mime") or "").lower()
                    if mime not in ("image/jpeg", "image/png"):
                        continue
                    u = str(ii.get("thumburl") or ii.get("url") or "").strip()
                    w_i = int(ii.get("width") or 0)
                    h_i = int(ii.get("height") or 0)
                    title_pg = str(pg.get("title") or "").replace("File:", "")
                    if u.startswith("http") and u not in seen and w_i >= 600 and h_i >= 400 and not compliance_agent.WATERMARK_BLOCK_RE.search(u):
                        seen.add(u)
                        out.append({"url": u, "source": "Wikimedia Commons", "caption": title_pg[:120], "license": "wikimedia_cc"})
        except Exception:
            pass

        # 2. Openverse API (zero-cost CC image search)
        try:
            r2 = httpx.get(
                "https://api.openverse.org/v1/images/",
                params={"q": q, "page_size": "8"},
                headers=_UA,
                timeout=10.0,
            )
            if r2.status_code == 200:
                for it in (r2.json().get("results") or []):
                    u = str(it.get("url") or "").strip()
                    if u.startswith("http") and u not in seen and not compliance_agent.WATERMARK_BLOCK_RE.search(u):
                        seen.add(u)
                        out.append({
                            "url": u,
                            "source": str(it.get("source") or "Openverse"),
                            "caption": str(it.get("title") or "")[:120],
                            "license": str(it.get("license") or "cc"),
                        })
        except Exception:
            pass

        # 3. Tavily image search if free-tier key already present in env
        tkey = str((env or {}).get("TAVILY_API_KEY") or "").strip()
        if tkey and len(out) < needed * 3:
            try:
                rt = httpx.post(
                    "https://api.tavily.com/search",
                    json={"api_key": tkey, "query": q, "search_depth": "basic", "include_images": True, "max_results": 4},
                    timeout=12.0,
                )
                if rt.status_code == 200:
                    for img in (rt.json().get("images") or []):
                        u = str(img if isinstance(img, str) else (img.get("url") or "")).strip()
                        if u.startswith("http") and u not in seen and not compliance_agent.WATERMARK_BLOCK_RE.search(u):
                            seen.add(u)
                            out.append({"url": u, "source": "Web Press", "caption": q[:120], "license": "editorial"})
            except Exception:
                pass
    return out


def _download_verified_photos(
    harvest: Dict[str, Any],
    pub_dir: Path,
    max_photos: int = 12,
    extra_pools: Optional[List[Any]] = None,
    *,
    topic: str = "",
    niche: str = "",
    env: Optional[Dict[str, str]] = None,
    vision_qa: bool = True,
) -> List[Dict[str, Any]]:
    pub_dir.mkdir(parents=True, exist_ok=True)
    uniq = _collect_photo_candidates(harvest, extra_pools=extra_pools)
    saved: List[Dict[str, Any]] = []
    seen_sha: set[str] = set()
    seen_dhashes: List[int] = []
    seen_urls: set[str] = {c["url"] for c in uniq}
    rejected_cnt = 0

    def _ingest_candidates(cands: List[Dict[str, str]], cap_items: int) -> None:
        nonlocal rejected_cnt
        for c in cands[:cap_items]:
            if len(saved) >= max_photos:
                break
            meta_txt = f"{c.get('caption', '')} {c.get('url', '')}"
            if _JUNK_PHOTO_RE.search(meta_txt):
                rejected_cnt += 1
                continue
            if re.search(r"\b(cricket|ipl|t20|odi|test match|bcci)\b", f"{topic} {niche}", re.I):
                if _SPORT_MISMATCH_RE.search(meta_txt):
                    rejected_cnt += 1
                    continue
            niche_canon = NICHE_WORLD_MAP.get(niche, niche)
            if niche_canon == "ai_tech" and _TECH_AI_MISMATCH_RE.search(meta_txt):
                rejected_cnt += 1
                continue
            try:
                r = httpx.get(c["url"], headers=_UA, follow_redirects=True, timeout=14.0)
                if r.status_code != 200 or len(r.content) < 18000:
                    continue
                ctype = (r.headers.get("content-type") or "").lower()
                if not any(t in ctype for t in ("image/jpeg", "image/png", "image/webp")):
                    continue
                sha = hashlib.sha256(r.content).hexdigest()
                if sha in seen_sha:
                    continue

                ext = "png" if "png" in ctype else ("webp" if "webp" in ctype else "jpg")
                fp = pub_dir / f"photo_{len(saved)+1:02d}.{ext}"
                fp.write_bytes(r.content)
                with Image.open(fp) as im:
                    w, h = im.size
                    min_w = 500 if len(saved) < 6 else 420
                    min_h = 340 if len(saved) < 6 else 300
                    ratio = w / float(max(1, h))
                    if w < min_w or h < min_h or ratio > 2.4 or ratio < 0.42:
                        fp.unlink(missing_ok=True)
                        continue
                    dh = _dhash_64(im)
                    if any(_hamming64(dh, prev_dh) <= 5 for prev_dh in seen_dhashes):
                        fp.unlink(missing_ok=True)
                        continue
                    if ext == "webp":
                        jpg_fp = pub_dir / f"photo_{len(saved)+1:02d}.jpg"
                        im.convert("RGB").save(jpg_fp, "JPEG", quality=88)
                        fp.unlink(missing_ok=True)
                        fp = jpg_fp

                v_score = 8
                v_reason = "skipped"
                v_subj = "scene"
                if vision_qa and topic:
                    ok_v, v_score, v_reason, v_subj = _verify_photo_relevance_vision(fp, topic, niche, c["caption"], env=env)
                    if not ok_v:
                        print(f"  [VISION PHOTO REJECT] score={v_score}/10 ({v_reason}) -> {c['url'][:72]}", flush=True)
                        fp.unlink(missing_ok=True)
                        rejected_cnt += 1
                        continue

                seen_sha.add(sha)
                seen_dhashes.append(dh)
                saved.append(
                    {
                        "filename": fp.name,
                        "static_path": f"episodes/{pub_dir.name}/{fp.name}",
                        "width": w,
                        "height": h,
                        "photo_aspect": round(ratio, 3),
                        "subject_type": v_subj,
                        "object_position": "50% 20%" if v_subj == "person" else "50% 35%",
                        "sha256": sha[:16],
                        "vision_score": v_score,
                        "vision_reason": v_reason,
                        "url": c["url"],
                        "source": c["source"],
                        "license": c["license"],
                        "caption": c["caption"],
                    }
                )
            except Exception:
                continue

    _ingest_candidates(uniq, max_photos * 5)
    # 2nd-pass generic clean niche photography fallback whenever Vision QA leaves fewer than 6 unique real photos
    if len(saved) < 6 and topic:
        need = 6 - len(saved)
        print(f"[GH-FALLBACK] Only {len(saved)} verified photo(s) after Vision QA — running 2nd-pass niche photo search (need +{need}).", flush=True)
        retry_cands = _search_broader_clean_photos(topic, niche, need, seen_urls, env=env)
        if retry_cands:
            _ingest_candidates(retry_cands, max(32, need * 8))

    if rejected_cnt:
        print(f"[GH-FALLBACK] Vision/relevance filter discarded {rejected_cnt} off-topic photo(s).", flush=True)
    return saved


def _generate_cf_editorial_images(
    topic: str,
    niche_world: str,
    pub_dir: Path,
    max_gen: int = 2,
    env: Optional[Dict[str, str]] = None,
) -> List[Dict[str, Any]]:
    """Fail-soft Cloudflare Workers AI (@cf/black-forest-labs/flux-1-schnell) 9:16 editorial visual fallback."""
    e = env or {}
    acct = str(e.get("CLOUDFLARE_ACCOUNT_ID") or os.environ.get("CLOUDFLARE_ACCOUNT_ID") or "").strip()
    token = str(e.get("CLOUDFLARE_API_TOKEN") or os.environ.get("CLOUDFLARE_API_TOKEN") or "").strip()
    if not (acct and token) or max_gen <= 0:
        return []
    pub_dir.mkdir(parents=True, exist_ok=True)
    endpoint = f"https://api.cloudflare.com/client/v4/accounts/{acct}/ai/run/@cf/black-forest-labs/flux-1-schnell"
    clean_topic = re.sub(r"[^A-Za-z0-9 ,.&'/-]+", " ", str(topic or "")).strip()[:140]
    niche_hint = niche_world.replace("_", " ")
    prompts = [
        (
            f"Photorealistic documentary editorial photograph illustrating: {clean_topic}, "
            f"{niche_hint} context, dramatic cinematic natural lighting, vertical 9:16 composition, "
            "high detail, ultra crisp, absolutely no text, no letters, no words, no numbers, no logos, no watermarks, no UI"
        ),
        (
            f"Moody close-up editorial press photojournalism scene for story: {clean_topic}, "
            f"{niche_hint} setting, shallow depth of field, authentic textures, vertical 9:16 portrait framing, "
            "absolutely no text, no letters, no signage, no logos, no watermarks, no captions"
        ),
    ][: min(2, int(max_gen))]

    out: List[Dict[str, Any]] = []
    for idx, pr in enumerate(prompts, 1):
        try:
            r = httpx.post(
                endpoint,
                headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
                json={"prompt": pr, "steps": 4},
                timeout=35.0,
            )
            if r.status_code != 200:
                print(f"[GH-FALLBACK WARN] CF Flux AI visual #{idx} HTTP {r.status_code} (fail-soft skip).", flush=True)
                continue
            ctype = (r.headers.get("content-type") or "").lower()
            img_bytes = b""
            if "application/json" in ctype:
                b64_img = str(((r.json() or {}).get("result") or {}).get("image") or "").strip()
                if b64_img:
                    img_bytes = base64.b64decode(b64_img)
            else:
                img_bytes = r.content
            if len(img_bytes) < 12000:
                continue
            import io as _io
            with Image.open(_io.BytesIO(img_bytes)) as im:
                rgb = im.convert("RGB")
                w, h = rgb.size
                # Center-crop to vertical 9:16 editorial framing
                target_ratio = 9.0 / 16.0
                if w / float(max(1, h)) > target_ratio:
                    new_w = max(1, int(round(h * target_ratio)))
                    x0 = (w - new_w) // 2
                    rgb = rgb.crop((x0, 0, x0 + new_w, h))
                else:
                    new_h = max(1, int(round(w / target_ratio)))
                    y0 = (h - new_h) // 2
                    rgb = rgb.crop((0, y0, w, y0 + new_h))
                rgb = rgb.resize((768, 1344), Image.Resampling.LANCZOS)
                fp = pub_dir / f"ai_editorial_{idx:02d}.jpg"
                rgb.save(fp, "JPEG", quality=88)
            raw_jpg = fp.read_bytes()
            sha = hashlib.sha256(raw_jpg).hexdigest()
            out.append(
                {
                    "filename": fp.name,
                    "static_path": f"episodes/{pub_dir.name}/{fp.name}",
                    "width": 768,
                    "height": 1344,
                    "photo_aspect": round(768 / 1344.0, 3),
                    "subject_type": "scene",
                    "object_position": "50% 35%",
                    "sha256": sha[:16],
                    "vision_score": 8,
                    "vision_reason": "cf_workers_ai_editorial_fallback",
                    "url": f"cf_ai://{fp.name}",
                    "source": "AI Editorial Visual",
                    "license": "cf_workers_ai_generated",
                    "caption": f"AI Editorial Visual: {clean_topic[:70]}",
                    "ai_generated": True,
                }
            )
            print(f"[GH-FALLBACK] Generated CF AI Editorial Visual -> {fp.name}", flush=True)
        except Exception as exc:
            print(f"[GH-FALLBACK WARN] CF Flux AI visual #{idx} skipped: {type(exc).__name__}", flush=True)
    return out


def _stage_sfx_assets(pub_dir: Path) -> Dict[str, str]:
    """Copy available local transition SFX WAVs into public/episodes/<slug>/_sfx/ (graceful silent fallback)."""
    sfx_src = ROOT_DIR / "assets" / "sfx"
    if not sfx_src.is_dir():
        return {}
    dst_dir = pub_dir / "_sfx"
    staged: Dict[str, str] = {}
    for kind, fname in STUDIO_KIT_SFX_MAP.items():
        fp = sfx_src / fname
        if fp.is_file() and fp.stat().st_size > 1000:
            dst_dir.mkdir(parents=True, exist_ok=True)
            dst_fp = dst_dir / fname
            shutil.copy2(fp, dst_fp)
            staged[kind] = f"episodes/{pub_dir.name}/_sfx/{fname}"
    return staged


def _stage_bgm_asset(pub_dir: Path, niche_world: str) -> str:
    """Copy lightweight niche-matched ambient BGM bed (< 400KB MP3) into public/ (graceful empty fallback)."""
    bgm_name = NICHE_BGM_MAP.get(niche_world, "tense_doc.mp3")
    src = ROOT_DIR / "assets" / "bgm" / "studio_kit" / bgm_name
    if not src.is_file():
        return ""
    dst_dir = pub_dir / "_bgm"
    dst_dir.mkdir(parents=True, exist_ok=True)
    dst_fp = dst_dir / bgm_name
    shutil.copy2(src, dst_fp)
    return f"episodes/{pub_dir.name}/_bgm/{bgm_name}"


def _transcode_broll_clip(raw_path: Path, out_mp4: Path, max_sec: float = 5.5) -> bool:
    """Trim/transcode copyright-safe B-roll clip to lightweight muted 720p H.264 MP4 (< 8 MB)."""
    if not raw_path.is_file() or raw_path.stat().st_size < 40000:
        return False
    try:
        r = subprocess.run(
            [
                _ffmpeg_cmd(), "-y", "-ss", "0.5", "-i", str(raw_path),
                "-t", f"{max_sec:.1f}", "-an", "-r", "30",
                "-vf", "scale='min(1080,iw)':-2",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "24",
                "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out_mp4),
            ],
            capture_output=True, text=True, timeout=60,
        )
        if r.returncode != 0 or not out_mp4.is_file():
            out_mp4.unlink(missing_ok=True)
            return False
        sz = out_mp4.stat().st_size
        if sz < 30000 or sz > 8 * 1024 * 1024:
            out_mp4.unlink(missing_ok=True)
            return False
        return True
    except Exception:
        out_mp4.unlink(missing_ok=True)
        return False


def _download_verified_clips(
    harvest: Dict[str, Any],
    pub_dir: Path,
    max_clips: int = 4,
    extra_pools: Optional[List[Any]] = None,
    *,
    topic: str = "",
    niche: str = "",
    env: Optional[Dict[str, str]] = None,
) -> List[Dict[str, Any]]:
    """Pull ONLY copyright-safe zero-key clips (harvest buckets + live Wikimedia Commons & Internet Archive search)."""
    pub_dir.mkdir(parents=True, exist_ok=True)
    e = env or {}
    cands: List[Dict[str, str]] = []
    for bucket in ("wikimedia_videos", "internet_archive", "videos", "clips"):
        rows = harvest.get(bucket)
        if isinstance(rows, list):
            for it in rows:
                if isinstance(it, dict):
                    u = str(it.get("url") or it.get("video_url") or "").strip()
                    if u.startswith("http") and not compliance_agent.WATERMARK_BLOCK_RE.search(u):
                        cands.append({"url": u, "source": str(it.get("source") or bucket)})
    for pool in (extra_pools or []):
        if isinstance(pool, list):
            for it in pool:
                if isinstance(it, dict):
                    u = str(it.get("url") or it.get("video_url") or "").strip()
                    if u.startswith("http") and any(x in u.lower() for x in (".mp4", ".webm", ".ogv")):
                        if not compliance_agent.WATERMARK_BLOCK_RE.search(u):
                            cands.append({"url": u, "source": str(it.get("source") or "Archive")})

    q_words = " ".join(re.findall(r"[A-Za-z][A-Za-z0-9]{2,}", topic or "")[:4])
    niche_canon = NICHE_WORLD_MAP.get(niche, "breaking_disaster")
    video_queries = list(dict.fromkeys([q for q in ([q_words] + list(NICHE_GENERIC_VIDEO_QUERIES.get(niche_canon, ()))) if q]))[:3]

    # Live zero-cost Wikimedia Commons video search fallback when harvest had no video URLs
    if len(cands) < max_clips * 2:
        for vq in video_queries:
            if len(cands) >= max_clips * 3:
                break
            try:
                rw = httpx.get(
                    "https://commons.wikimedia.org/w/api.php",
                    params={
                        "action": "query",
                        "generator": "search",
                        "gsrnamespace": "6",
                        "gsrlimit": "6",
                        "gsrsearch": f"{vq} filetype:video",
                        "prop": "imageinfo",
                        "iiprop": "url|size|mime",
                        "format": "json",
                    },
                    headers=_UA,
                    timeout=12.0,
                )
                if rw.status_code == 200:
                    pages = ((rw.json().get("query") or {}).get("pages") or {}).values()
                    for pg in pages:
                        ii = (pg.get("imageinfo") or [{}])[0]
                        u = str(ii.get("url") or "").strip()
                        mime = str(ii.get("mime") or "").lower()
                        sz = int(ii.get("size") or 0)
                        if (
                            u.startswith("http")
                            and any(x in mime or x in u.lower() for x in ("video/", ".webm", ".mp4", ".ogv"))
                            and (sz == 0 or sz <= 28 * 1024 * 1024)
                            and not compliance_agent.WATERMARK_BLOCK_RE.search(u)
                        ):
                            cands.append({"url": u, "source": "Wikimedia Video"})
            except Exception:
                pass

    # Live zero-cost Internet Archive MP4 search fallback
    if len(cands) < max_clips * 2:
        for vq in video_queries[:2]:
            if len(cands) >= max_clips * 3:
                break
            try:
                ra = httpx.get(
                    "https://archive.org/advancedsearch.php",
                    params={
                        "q": f"({vq}) AND mediatype:movies",
                        "fl[]": ["identifier", "title"],
                        "rows": "4",
                        "output": "json",
                    },
                    headers=_UA,
                    timeout=12.0,
                )
                if ra.status_code == 200:
                    docs = ((ra.json().get("response") or {}).get("docs") or [])
                    for doc in docs[:3]:
                        ident = str(doc.get("identifier") or "").strip()
                        if not ident:
                            continue
                        rm = httpx.get(f"https://archive.org/metadata/{ident}", headers=_UA, timeout=10.0)
                        if rm.status_code != 200:
                            continue
                        for f_it in (rm.json().get("files") or []):
                            fname = str(f_it.get("name") or "")
                            fsz = int(f_it.get("size") or 0) if str(f_it.get("size") or "").isdigit() else 0
                            if fname.lower().endswith(".mp4") and 60000 < fsz <= 24 * 1024 * 1024:
                                dl_u = f"https://archive.org/download/{ident}/{fname}"
                                if not compliance_agent.WATERMARK_BLOCK_RE.search(dl_u):
                                    cands.append({"url": dl_u, "source": "Internet Archive"})
                                    break
            except Exception:
                pass

    saved: List[Dict[str, Any]] = []
    seen_urls: set[str] = set()
    for c in cands[: max_clips * 4]:
        if len(saved) >= max_clips:
            break
        u = c["url"]
        if u in seen_urls:
            continue
        seen_urls.add(u)
        raw_fp = pub_dir / f"_raw_clip_{len(saved)+1}.bin"
        out_fp = pub_dir / f"clip_{len(saved)+1:02d}.mp4"
        try:
            with httpx.stream("GET", u, headers=_UA, follow_redirects=True, timeout=20.0) as sr:
                if sr.status_code != 200:
                    continue
                buf = bytearray()
                for chunk in sr.iter_bytes(65536):
                    buf.extend(chunk)
                    if len(buf) > 16 * 1024 * 1024:
                        break
                if len(buf) < 40000:
                    continue
                raw_fp.write_bytes(bytes(buf))
            if _transcode_broll_clip(raw_fp, out_fp, max_sec=5.5):
                saved.append(
                    {
                        "filename": out_fp.name,
                        "static_path": f"episodes/{pub_dir.name}/{out_fp.name}",
                        "source": c["source"],
                        "url": u,
                        "temp": True,
                    }
                )
        except Exception:
            out_fp.unlink(missing_ok=True)
        finally:
            raw_fp.unlink(missing_ok=True)
    return saved


def _scrub_devanagari(beats: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    cleaned: List[Dict[str, Any]] = []
    for b in beats or []:
        if not isinstance(b, dict):
            continue
        raw_tts = _normalize_tts_acronyms(str(b.get("tts_devanagari") or b.get("tts_text") or ""))
        t = re.sub(r"[A-Za-z0-9]+", " ", raw_tts)
        t = re.sub(r"\s+", " ", t).strip()
        if not t:
            raw_cap = _normalize_tts_acronyms(str(b.get("caption_text") or b.get("spoken_caption") or ""))
            t = re.sub(r"[A-Za-z0-9]+", " ", raw_cap).strip() or "आगे देखिए।"
        b["tts_devanagari"] = t
        b["caption_text"] = _dedupe_repeated_phrases(str(b.get("caption_text") or b.get("spoken_caption") or t).strip() or t)
        if b.get("headline"):
            b["headline"] = _dedupe_repeated_phrases(str(b["headline"]))
        if b.get("subline"):
            b["subline"] = _dedupe_repeated_phrases(str(b["subline"]))
        cleaned.append(b)
    return cleaned


def _normalize_beats_for_tts(beats: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Guarantee exact beat dict schema expected by v2_studio.voice_engine.synthesize_v2_audio."""
    normalized: List[Dict[str, Any]] = []
    for idx, raw_b in enumerate(_scrub_devanagari(beats)):
        b = dict(raw_b)
        bid = b.get("beat_id")
        if bid is None or bid == "":
            bid = b.get("id")
        if bid is None or bid == "":
            bid = b.get("shot_id")
        if bid is None or bid == "":
            bid = idx + 1
        b["beat_id"] = bid
        b["id"] = b.get("id") if b.get("id") not in (None, "") else bid
        b["role"] = str(b.get("role") or "context").strip() or "context"
        b["archetype"] = str(b.get("archetype") or "real_photo").strip() or "real_photo"
        b["headline"] = str(b.get("headline") or "").strip()
        b["subline"] = str(b.get("subline") or "").strip()
        b["stat_value"] = str(b.get("stat_value") or "").strip()
        b["source_credit"] = str(b.get("source_credit") or "").strip()
        normalized.append(b)
    return normalized


def _generate_hindi_script_json(
    topic: str,
    niche_world: str,
    winner_bundle: Dict[str, Any],
    env: Dict[str, str],
    harvest: Optional[Dict[str, Any]] = None,
    edit_instructions: str = "",  # [PATCH] script_edit_instructions
) -> Dict[str, Any]:
    winner_chap = ((winner_bundle.get("supervisor") or {}).get("final_chapter") or {})
    extra_facts: List[str] = []
    for rep in (winner_bundle.get("agents") or []):
        if not isinstance(rep, dict):
            continue
        prop = rep.get("proposal") or {}
        if isinstance(prop, dict):
            for vf in (prop.get("verified_facts") or [])[:4]:
                extra_facts.append(str(vf)[:200])
            for km in (prop.get("key_metrics") or [])[:3]:
                extra_facts.append(json.dumps(km, ensure_ascii=False)[:140])
            for tl in (prop.get("timeline") or [])[:3]:
                extra_facts.append(json.dumps(tl, ensure_ascii=False)[:140])
        for art in (rep.get("raw_scraped_articles") or [])[:3]:
            if isinstance(art, dict):
                at = f"{art.get('title', '')} — {art.get('snippet', '')}".strip(" —")[:200]
                if at:
                    extra_facts.append(at)
    for art in ((harvest or {}).get("articles") or [])[:6]:
        if isinstance(art, dict):
            at = f"{art.get('title', '')} ({art.get('source', '')}) — {art.get('snippet', '')}".strip(" —")[:220]
            if at:
                extra_facts.append(at)
    dedup_facts = list(dict.fromkeys(extra_facts))[:18]
    facts_snippet = json.dumps(
        {"winner_chapter": winner_chap, "scraped_facts_and_metrics": dedup_facts},
        ensure_ascii=False,
    )[:6800]
    _edit_block = (
        f"\nMANDATORY EDIT INSTRUCTIONS (override older research numbers/wording where specified):\n{edit_instructions.strip()[:900]}\n"
        if str(edit_instructions or "").strip()
        else ""
    )
    cur_iso, cur_display, cur_year = _current_ist_date()
    prompt = f"""You are a top Indian YouTube Shorts storyteller writing a 44-52 second Hindi/Hinglish script.
TODAY'S EXACT DATE (IST): {cur_display} ({cur_iso}). CURRENT YEAR: {cur_year}.
CRITICAL DATE LOCK: It is currently {cur_display} ({cur_year}). NEVER output wrong past years (2024, 2025, or earlier) unless you are explicitly quoting a historical event date present in the verified scraped articles below!
Topic: {topic}
Niche World: {niche_world}
STRICT ENTITY RULE: Always preserve exact movie, person, company, and product names from Topic and Edit Instructions — never substitute a different name.{_edit_block}
Verified Research Winner Chapter + Scraped Articles:
{facts_snippet}

RETURN STRICT JSON ONLY:
{{
  "title": "Short English/Hinglish episode title (<= 6 words)",
  "hook_badge": "2-4 word ALL CAPS editorial badge (viewer-facing, NO dev/QA terms)",
  "beats": [
    {{
      "id": 1,
      "role": "hook | context | globe | stat | proof | climax | takeaway",
      "headline": "Short crisp English/Hinglish visual label (<= 6 words, NO repeated phrases)",
      "subline": "Short factual sub-label (<= 9 words, NO repeated phrases)",
      "tts_devanagari": "PURE DEVANAGARI ONLY — 10-14 natural spoken Hindi words. ZERO Latin letters A-Z, ZERO Arabic digits 0-9. Spell numbers, years, decimals & spaced acronyms like यू पी आई, ए आई, पी एम, आर बी आई, इसरो.",
      "caption_text": "Readable Hindi caption WITH joined acronyms (यूपीआई, एआई, पीएम) and Arabic digits ({cur_year}, 25.47, 12).",
      "stat_value": "Optional verified stat from scraped articles ONLY (NEVER fake 100%) or empty string",
      "source_credit": "Short real source name (e.g., ISRO / PIB / Reuters)"
    }}
  ]
}}
RULES (4-PART VIRAL RETENTION ARC + DEPTH):
- Exactly 10 or 11 beats (~125-140 spoken words total).
- 1) HOOK (Beat 1, 0-3s): Pattern interrupt — verified shocking stat, contrast, score, date, or direct twist. ZERO generic filler!
- 2) STAKES (Beats 2-3, 3-12s): Why an Indian viewer should care right now.
- 3) ESCALATION / TWIST (Beats 4-8, 12-38s): At least 4-5 DISTINCT verified facts, numbers, budget/costs, dates, named officials/ministries, or official statements grounded in the research above. NEVER repeat the same single number 3-4 times (max 1 reuse across the whole script!).
- 4) PAYOFF & CLOSING (last 6-8s, Beats 9-11): Resolve Beat 1 cleanly (callback to the opening hook OR punchy payoff + natural comment-inviting question). No abrupt textbook cut.
- NATURAL INDIAN HINDI: Use everyday spoken Hinglish in Devanagari ("एआई मॉडल्स", "टेक्नोलॉजी", "सिस्टम", "इकॉनमी", "ग्लोबल", "रिसर्च"). NEVER use stiff literal textbook translations like "बड़े भाषा मॉडल", "प्रौद्योगिकी", "अर्थव्यवस्था", "वैश्विक", "अनुसंधान", "प्रणाली".
- HARD-BAN generic AI filler hooks, fake analysts & fake quotes: NEVER write "Sochiye, kya aapko pata hai...", "क्या आपको पता है...", "Every run matters", "Captain's strategy will dictate", "Game changer", "transform the technological landscape", fabricated tweets, fake "100%" filler stats, or quotes attributed to generic/placeholder names ("Rajeev Sharma", "Anil Kumar", "Amit Verma", "Priya Singh", "John Doe", "Expert Panel", "Technology Analyst", "Industry Expert", "Chief Analyst", "Market Desk", "Analysts", "Experts", "Officials").
- Ground EVERY stat, score, date, venue, player/official name, and quote strictly in the verified research above (zero fabricated numbers or invented quotes).
- NEVER repeat phrases inside a headline or subline (e.g. never "टेक कंपनियों की नजर टेक कंपनियों की नजर").
- Spell acronyms phonetically in `tts_devanagari` (e.g., T20 -> टी ट्वेंटी, T20I -> टी ट्वेंटी आई, ODI -> ओ डी आई, IPL -> आई पी एल, UPI -> यू पी आई, RBI -> आर बी आई, GDP -> जी डी पी, AI -> ए आई, GPU -> जी पी यू — NEVER "टी बीस").
- Attribute any accusation strictly to verified official sources (never state unverified accusations as fact).
- CONVERSATIONAL STORYTELLING TONE (@newspaper.exclusive): Combine Professor of How / FactTechz clarity (use 1 simple everyday analogy for the core concept) with Shubhankar Mishra (News Book) conversational Hindi storytelling. Write like explaining a gripping story to a friend over chai - warm, grounded North Indian cadence (subtle UP-Bihar warmth, STRICTLY Hindi, NO Bhojpuri). NEVER open with a flat, robotic news-bulletin line. Use natural spoken starters and transitions written in Devanagari inside `tts_devanagari` (e.g., 'Dekhiye...', 'Ab zara samajhiye...', 'Kahani mein asli mod yahin se aata hai...', 'Matlab saaf hai...') without using the banned phrase above. Add natural spoken pauses ('...' and ',') so TTS breathes like a real narrator.
- Zero developer text like 'SOI ALIGNED' or 'NO FAKE SPLIT'."""

    try:
        data, _meta = call_agent_json(
            "agent_6_supervisor",
            "Return strictly valid JSON scripts with 100% pure Devanagari tts_devanagari fields.",
            prompt,
            env=env,
            max_tokens=2800,
        )
    except Exception as exc:
        raise RuntimeError(f"script_llm_failed:{exc}") from exc
    if not isinstance(data, dict):
        raise RuntimeError("script_llm_failed:non_dict_response")
    beats = data.get("beats") or []
    if len(beats) < 6:
        raise RuntimeError(f"script_too_short:{len(beats)}_beats")

    bad_idx = [i for i, b in enumerate(beats) if not _validate_pure_devanagari(str(b.get("tts_devanagari") or ""))[0]]
    if bad_idx:
        try:
            fx_data, _fx_meta = call_agent_json(
                "agent_6_supervisor",
                "Return strict JSON only.",
                "Rewrite ONLY these tts_devanagari strings into 100% PURE DEVANAGARI (ZERO A-Z, ZERO 0-9). "
                'Return {"fixes":{"0":"..."}}:\n' + json.dumps({str(i): beats[i].get("tts_devanagari", "") for i in bad_idx}, ensure_ascii=False),
                env=env,
                max_tokens=1500,
            )
            fixes = fx_data.get("fixes") if isinstance(fx_data, dict) else {}
        except Exception as fx_exc:
            print(f"[GH-FALLBACK WARN] Devanagari fix LLM skipped: {fx_exc}", flush=True)
            fixes = {}
        if isinstance(fixes, dict):
            for k, val in fixes.items():
                if k.isdigit() and int(k) < len(beats):
                    beats[int(k)]["tts_devanagari"] = str(val).strip()

    data["beats"] = _scrub_devanagari(beats[:12])
    return data


def _build_studio_kit_storyboard_prompt(
    topic: str,
    niche_world: str,
    title: str,
    hook_badge: str,
    merged_beats: List[Dict[str, Any]],
    photos: List[Dict[str, Any]],
    verified_social_posts: Optional[List[Dict[str, str]]] = None,
) -> str:
    cur_iso, cur_display, cur_year = _current_ist_date()
    beat_digest = json.dumps(
        [
            {
                "id": b.get("id", i + 1),
                "role": b.get("role", ""),
                "headline": b.get("headline", ""),
                "subline": b.get("subline", ""),
                "caption_text": b.get("caption_text", ""),
                "stat_value": b.get("stat_value", ""),
                "source_credit": b.get("source_credit", ""),
            }
            for i, b in enumerate(merged_beats)
        ],
        ensure_ascii=False,
    )
    photo_digest = json.dumps(
        [{"idx": i, "path": p["static_path"], "caption": p.get("caption", "")[:60]} for i, p in enumerate(photos)],
        ensure_ascii=False,
    )
    has_social = bool(verified_social_posts)
    allowed_list = [
        t for t in NICHE_TEMPLATE_ALLOWLIST.get(niche_world, STUDIO_KIT_TEMPLATES)
        if t not in CLOUD_EXCLUDED_TEMPLATES and (has_social or t != "SocialPostCard")
    ]
    tpl_list = ", ".join(allowed_list)
    social_block = (
        f"- `SocialPostCard`: ONLY use one of these verified scraped posts (exact author/handle/text — NEVER invent tweets!): {json.dumps(verified_social_posts[:3], ensure_ascii=False)}"
        if has_social
        else "- `SocialPostCard`: DISABLED (no verified tweet/social post found in scraped sources — NEVER invent fake @GoI_MeitY or official tweets!)"
    )
    return f"""Build a broadcast-grade JSON storyboard for Remotion `StudioKitEpisode` (1080x1920, 30fps, cloud_2d).
TODAY'S EXACT DATE (IST): {cur_display} ({cur_iso}). CURRENT YEAR: {cur_year}.
CRITICAL DATE LOCK: It is {cur_display} ({cur_year}). NEVER output wrong past years (2024, 2025, or earlier) in `date_label`, `eyebrow`, `kicker`, or headlines unless explicitly quoting a historical date from verified scraped sources!
MASTHEAD LOCK: Always set `masthead` to "{LOCKED_MASTHEAD}" — NEVER invent fake publication names like "CASRAI DAILY" or "THE NATIONAL CHRONICLE"!
TOPIC: {topic}
TITLE: {title} | KICKER: {hook_badge} | NICHE_WORLD: {niche_world}

ALLOWED TEMPLATES FOR `{niche_world}` (pick strictly from allowed list — wireframe stick/slider templates are banned): {tpl_list}
RICH EDITORIAL TEMPLATES:
- `HeroPoster`: bold poster title + accent_word + optional stat pill (`stat_value` + short `stat_label`, e.g. `10,000` + `GPUs` — requires unused `photo_idx`!)
- `MapOrGlobeCorridor`: real 2D/3D route map ONLY when BOTH `from_coords` & `to_coords` (`[lon, lat]`) AND `from_label` & `to_label` come from real story locations
- `NewspaperQuote`: WARM CREAM paper clipping (`quote`, `highlight_phrase`, `masthead`: "{LOCKED_MASTHEAD}", `date_label`, `quote_author`, `quote_role`, optional `photo_idx` — REAL NAMED person & quote ACTUALLY PRESENT in scraped articles ONLY! STRICTLY BAN generic/placeholder names like "Rajeev Sharma", "Anil Kumar", "Amit Verma", "Priya Singh", "John Doe", "Expert Panel", "Technology Analyst", "Market Desk", "Analysts", or clichés!)
- `NewspaperBroadsheet`: FULL multi-column Newspaper Exclusive front-page layout with headlines, packed news columns, and a photo or live muted video clip box (`headline`, `subline`, `eyebrow`, `masthead`: "{LOCKED_MASTHEAD}", `quote`, `date_label`, `source_credit`, optional `photo_idx` — USE for major breaking news or information beats!)
- `CollageGrid`: corkboard + pinned photo + `collage_items`: `[{{name, sub, highlight}}]` (MUST have >= 3 real items; MAX 1 CollageGrid per video!)
- `BarChart3D`: animated bars (`bars`: `[{{label, valueLabel, value, isPeak}}]`) — ONLY with real extracted numbers (NEVER sequential 1..5, T1..T5, 0 vs X two-bar charts, or "LEGACY" labels!)
- `CounterSkyline`: dusk photo + rolling counters (`stat_from`, `stat_to`, `stat_suffix`, `stat_label`, optional `secondary_stat_from/to/label` — requires unused `photo_idx`!)
- `WaffleGrid3D`: 100-block grid ONLY if backed by a verified stat/percentage from scraped sources (NEVER fabricate 100%)
- `PinnedTimeline`: WARM CREAM paper with 3 specific angled milestones (`timeline_items`: `[{{date, title, desc}}]`, `stamp` — MUST have >= 3 real dated/named milestones; NEVER filler like "Local Boost"/"Standards"/"Leadership"; MAX 1 PinnedTimeline per video!)
- `OutroCard`: closing poster (`headline`, `stat_value` or `stat_from/to`, `stat_label`, max 2 unique `chips` — requires unused `photo_idx`!)
- `VideoClipBeat`: real trimmed B-roll MP4 beat (`headline`, `subline`, `eyebrow`, `source_credit`, optional `stat_value` — runtime attaches verified clip!)
{social_block}
- `NumberedCauseCards`: 01/02/03 high-contrast staggered reason/pillar/impact cards (great with unused `photo_idx` — `cause_cards`: `[{{code, title, desc}}]`, 3 items!)
- `MapPinPolaroid`: single-location zoom map + pulsing pin + profile card (`pin_coords`: `[lon, lat]`, `pin_label`, `pin_region`, `profile_lines`: `[{{label, value}}]`, optional `photo_idx`)
- `AccountabilityStack`: high-contrast verdict + audit + directive stack (supports optional unused `photo_idx` — `verdict_label`, `verdict_value`, `verdict_desc`, `audit_label`, `audit_title`, `audit_desc`, `directive_label`, `directive_text`)

HARD RULES:
1. Return EXACTLY {len(merged_beats)} beats in order (one per input beat).
2. NO two consecutive beats may use the same `template`.
3. Include **at least 2** of (`VideoClipBeat`, `NumberedCauseCards`, `MapPinPolaroid`, `AccountabilityStack`) when allowed and fitting.
4. Include **at least 1** `NewspaperBroadsheet` (and a `NewspaperQuote` ONLY if a real named person & quote exists in the scraped sources) — never consecutive.
5. MAX 1 `CollageGrid` (>= 3 items) and MAX 1 `PinnedTimeline` (>= 3 real non-filler milestones) per video!
6. Assign `photo_idx` (integer from AVAILABLE PHOTOS below) AT MOST ONCE per video — strictly ZERO duplicate photo filenames/URLs across beats! Save photo slots for `HeroPoster`, `OutroCard`, `NewspaperBroadsheet`, `CounterSkyline`, `NumberedCauseCards`, and `AccountabilityStack`.
7. Only pick `BarChart3D`, `WaffleGrid3D`, `MapOrGlobeCorridor`, or `MapPinPolaroid` when REAL numbers/coordinates exist. Never use fake "100%" filler stats. Never repeat phrases in headlines/sublines. Pass ONLY unique, real, non-empty `chips`. Zero developer/QA text.

INPUT BEATS:
{beat_digest}

AVAILABLE PHOTOS:
{photo_digest}

RETURN STRICT JSON ONLY:
{{"kicker": "{hook_badge}", "beats": [{{"id": 1, "template": "HeroPoster", "headline": "...", "accent_word": "...", "subline": "...", "eyebrow": "...", "masthead": "{LOCKED_MASTHEAD}", "stamp": "...", "source_credit": "...", "stat_value": "10,000", "stat_label": "GPUs", "photo_idx": 0}}]}}"""


def _synthesize_graphic_props(
    tpl: str,
    beat_obj: Dict[str, Any],
    cand: Dict[str, Any],
    mb: Dict[str, Any],
    title: str,
) -> None:
    """Populate rich, strictly fact-grounded fields when converting a photo-less/invalid beat into a self-contained graphic block."""
    head = str(beat_obj.get("headline") or mb.get("headline") or title).strip()
    sub = str(beat_obj.get("subline") or mb.get("subline") or "").strip()
    cap = str(mb.get("caption_text") or "").strip()
    src = str(beat_obj.get("source_credit") or mb.get("source_credit") or "").strip()
    stat = str(beat_obj.get("stat_value") or mb.get("stat_value") or "").strip()

    if tpl == "NumberedCauseCards" and not beat_obj.get("cause_cards"):
        # Derive 2-3 clean point cards strictly from existing verified beat text (no invented facts)
        parts = [p.strip() for p in re.split(r"[—|;•·]+|(?<=[.!?])\s+", f"{sub} {cap}") if len(p.strip()) >= 8]
        cards = []
        if stat:
            cards.append({"code": "01", "title": stat[:22], "desc": (sub or head)[:68]})
        if head and (not cards or cards[0]["title"].lower() != head.lower()):
            cards.append({"code": f"0{len(cards)+1}", "title": head[:24], "desc": (parts[0] if parts else (sub or cap))[:72]})
        for pt in parts:
            if len(cards) >= 3:
                break
            if any(pt[:16].lower() in (c["title"] + " " + c["desc"]).lower() for c in cards):
                continue
            words_pt = pt.split()
            c_title = " ".join(words_pt[:3])[:24]
            cards.append({"code": f"0{len(cards)+1}", "title": c_title, "desc": pt[:72]})
        if len(cards) == 1:
            cards.append({"code": "02", "title": (src or "SOURCE")[:22], "desc": (cap or sub or head)[:72]})
        beat_obj["cause_cards"] = cards[:3]

    elif tpl == "AccountabilityStack":
        if not beat_obj.get("verdict_value") and (stat or head):
            beat_obj["verdict_label"] = str(cand.get("verdict_label") or beat_obj.get("eyebrow") or "KEY TAKEAWAY")[:26]
            beat_obj["verdict_value"] = (stat or head)[:22]
            beat_obj["verdict_desc"] = (sub or cap)[:110]
        if not beat_obj.get("audit_title"):
            beat_obj["audit_label"] = str(cand.get("audit_label") or "KEY DETAIL")[:24]
            beat_obj["audit_title"] = head[:34]
            beat_obj["audit_desc"] = (cap or sub)[:120]
        if not beat_obj.get("directive_text") and src:
            beat_obj["directive_label"] = "SOURCE"
            beat_obj["directive_text"] = f"Reported via {src}"

    elif tpl == "SocialPostCard":
        if not beat_obj.get("post_text"):
            beat_obj["post_text"] = str(cand.get("quote") or sub or cap or head)[:220]
        if not beat_obj.get("post_author"):
            beat_obj["post_author"] = (src if src and not _is_generic_quote_author(src) else "Official Update")[:32]
        if not beat_obj.get("post_platform"):
            beat_obj["post_platform"] = "official_press"
        beat_obj["post_dark"] = True

    elif tpl == "VerticalCrossSection" and not beat_obj.get("depth_layers"):
        beat_obj["depth_unit"] = str(cand.get("depth_unit") or "").strip()
        beat_obj["depth_layers"] = [
            {"depth": "01", "label": (beat_obj.get("eyebrow") or "INPUT LAYER")[:22]},
            {"depth": "02", "label": head[:22]},
            {"depth": "03", "label": (sub or cap)[:22] or "CORE STACK", "highlight": True},
        ]
        if stat:
            beat_obj["highlight_zone_label"] = "KEY SCALE"
            beat_obj["highlight_zone_value"] = stat[:20]


def _validate_and_repair_studio_kit_props(
    raw_storyboard: Dict[str, Any],
    merged_beats: List[Dict[str, Any]],
    photos: List[Dict[str, Any]],
    niche_world: str,
    title: str,
    hook_badge: str,
    total_frames: int,
    captions: List[Dict[str, Any]],
    sfx_paths: Dict[str, str],
    clips: Optional[List[Dict[str, Any]]] = None,
    bgm_src: str = "",
    render_mode: str = "cloud_2d",
    verified_social_posts: Optional[List[Dict[str, str]]] = None,
    verified_corpus: str = "",
) -> Dict[str, Any]:
    raw_list = raw_storyboard.get("beats")
    if not isinstance(raw_list, list) or len(raw_list) < min(4, len(merged_beats)):
        raise ValueError("studio_kit_storyboard_missing_beats")

    _, _, cur_year = _current_ist_date()
    corpus_low = str(verified_corpus or "").lower()
    has_social = bool(verified_social_posts)
    allowed_set = {
        t for t in NICHE_TEMPLATE_ALLOWLIST.get(niche_world, STUDIO_KIT_TEMPLATES)
        if t not in CLOUD_EXCLUDED_TEMPLATES and (has_social or t != "SocialPostCard")
    }
    graphic_fallbacks = [
        t for t in ("NumberedCauseCards", "AccountabilityStack", "NewspaperBroadsheet")
        if t in allowed_set
    ] or ["NumberedCauseCards", "AccountabilityStack"]
    safe_rotation = [
        t for t in (
            "HeroPoster",
            "NumberedCauseCards",
            "NewspaperBroadsheet",
            "AccountabilityStack",
            "CollageGrid",
            "PinnedTimeline",
            "CounterSkyline",
            "OutroCard",
        )
        if t in allowed_set
    ] or ["HeroPoster", "NumberedCauseCards", "AccountabilityStack", "OutroCard"]

    n = len(merged_beats)
    chosen_tpls: List[str] = []
    specs: List[Dict[str, Any]] = []
    collage_count = 0
    timeline_count = 0

    for i, mb in enumerate(merged_beats):
        cand = raw_list[i] if i < len(raw_list) and isinstance(raw_list[i], dict) else {}
        if isinstance(cand, dict):
            cand = dict(cand)
        tpl = str(cand.get("template") or "").strip()
        if tpl not in allowed_set:
            tpl = "HeroPoster" if i == 0 else ("OutroCard" if i == n - 1 else safe_rotation[i % len(safe_rotation)])

        # Strictly ban cheap wireframe stick/slider templates from cloud 2D pool
        if tpl in CLOUD_EXCLUDED_TEMPLATES:
            print(f"[GH-FALLBACK] Replaced excluded cloud template {tpl} on beat {i+1} -> NewspaperBroadsheet/NumberedCauseCards.", flush=True)
            tpl = "NewspaperBroadsheet" if ("NewspaperBroadsheet" in allowed_set and (i == 0 or chosen_tpls[-1] != "NewspaperBroadsheet")) else (
                "NumberedCauseCards" if "NumberedCauseCards" in allowed_set else "AccountabilityStack"
            )

        # Strictly reject SocialPostCard unless a real verified tweet/social post exists in scraped sources
        if tpl == "SocialPostCard":
            cand_handle = str(cand.get("post_handle") or "").strip()
            cand_auth = str(cand.get("post_author") or "").strip()
            if not has_social or (corpus_low and cand_handle and not _is_text_grounded_in_corpus(cand_handle, corpus_low)):
                print(f"[GH-FALLBACK] Blocked unverified/fabricated SocialPostCard beat {i+1} ({cand_handle or cand_auth}) -> NewspaperBroadsheet/AccountabilityStack.", flush=True)
                tpl = "NewspaperBroadsheet" if ("NewspaperBroadsheet" in allowed_set and (i == 0 or chosen_tpls[-1] != "NewspaperBroadsheet")) else (
                    "AccountabilityStack" if "AccountabilityStack" in allowed_set else "NumberedCauseCards"
                )
            elif verified_social_posts:
                vp = verified_social_posts[0]
                if not cand.get("post_text"):
                    cand["post_text"] = vp["text"]
                if not cand_auth and vp.get("author"):
                    cand["post_author"] = vp["author"]
                if not cand_handle and vp.get("handle"):
                    cand["post_handle"] = vp["handle"]

        # Strictly reject data/map/compare/quote/collage/timeline templates lacking real, non-filler facts
        if tpl == "MapOrGlobeCorridor" and not _has_real_map_data(cand):
            tpl = "NumberedCauseCards" if "NumberedCauseCards" in allowed_set else "HeroPoster"
        elif tpl == "MapPinPolaroid":
            pc = cand.get("pin_coords")
            if not (isinstance(pc, list) and len(pc) == 2 and all(isinstance(x, (int, float)) for x in pc)):
                tpl = "NumberedCauseCards" if "NumberedCauseCards" in allowed_set else "HeroPoster"
        elif tpl == "BarChart3D":
            if _is_trivial_bar_chart(cand.get("bars")):
                print(f"[GH-FALLBACK] Rejected trivial/0-vs-X/LEGACY BarChart3D beat {i+1} -> downgrading.", flush=True)
                tpl = "AccountabilityStack" if "AccountabilityStack" in allowed_set else "CounterSkyline"
            else:
                bad_math, math_why = _bar_chart_math_contradiction(cand, f"{mb.get('headline', '')} {mb.get('subline', '')} {mb.get('caption_text', '')}")
                if bad_math:
                    print(f"[GH-FALLBACK] Rejected BarChart3D beat {i+1} ({math_why}) -> downgrading.", flush=True)
                    tpl = "AccountabilityStack" if "AccountabilityStack" in allowed_set else "CounterSkyline"
        elif tpl == "WaffleGrid3D" and (not _has_real_waffle_data(cand) or _is_unverified_100_stat(str(cand.get("stat_value") or ""), corpus_low)):
            tpl = "NumberedCauseCards" if "NumberedCauseCards" in allowed_set else "AccountabilityStack"
        elif tpl == "NewspaperQuote":
            q_auth = str(cand.get("quote_author") or "").strip()
            q_txt = str(cand.get("quote") or "").strip()
            auth_ok = bool(q_auth and not _is_generic_quote_author(q_auth) and (not corpus_low or _is_text_grounded_in_corpus(q_auth, corpus_low)))
            if not auth_ok or not q_txt or _is_cliche_quote_text(q_txt):
                print(f"[GH-FALLBACK] Blocked unverified/generic NewspaperQuote beat {i+1} (author={q_auth!r}) -> NewspaperBroadsheet/NumberedCauseCards.", flush=True)
                tpl = "NewspaperBroadsheet" if ("NewspaperBroadsheet" in allowed_set and (i == 0 or chosen_tpls[-1] != "NewspaperBroadsheet")) else (
                    "NumberedCauseCards" if "NumberedCauseCards" in allowed_set else "AccountabilityStack"
                )
        elif tpl == "CollageGrid":
            c_items = [x for x in (cand.get("collage_items") or []) if isinstance(x, dict) and str(x.get("name") or "").strip()]
            if len(c_items) < 3 or collage_count >= 1:
                why = f"only_{len(c_items)}_items" if len(c_items) < 3 else "max_1_cap"
                print(f"[GH-FALLBACK] Downgraded CollageGrid beat {i+1} ({why}) -> NumberedCauseCards.", flush=True)
                tpl = "NumberedCauseCards" if "NumberedCauseCards" in allowed_set else "AccountabilityStack"
            else:
                collage_count += 1
        elif tpl == "PinnedTimeline":
            if _is_filler_timeline(cand.get("timeline_items")) or timeline_count >= 1:
                why = "filler_or_<3_milestones" if _is_filler_timeline(cand.get("timeline_items")) else "max_1_cap"
                print(f"[GH-FALLBACK] Downgraded PinnedTimeline beat {i+1} ({why}) -> AccountabilityStack.", flush=True)
                tpl = "AccountabilityStack" if "AccountabilityStack" in allowed_set else "NumberedCauseCards"
            else:
                timeline_count += 1

        if i > 0 and tpl == chosen_tpls[-1]:
            alt_pool = [t for t in graphic_fallbacks if t != chosen_tpls[-1]] + [
                t for t in safe_rotation if t != chosen_tpls[-1] and (i == n - 1 or t != "OutroCard")
                and not (t == "CollageGrid" and collage_count >= 1)
                and not (t == "PinnedTimeline" and timeline_count >= 1)
            ]
            tpl = alt_pool[0] if alt_pool else "AccountabilityStack"
        # [PATCH] soft_template_variety_cap — prefer unused templates before repeating middle beats
        if 0 < i < n - 1 and tpl != "VideoClipBeat" and tpl in chosen_tpls:
            _prev_t = chosen_tpls[-1]
            _unused = [
                _t for _t in ("NewspaperBroadsheet", "AccountabilityStack", "NumberedCauseCards", "CounterSkyline", "HeroPoster")
                if _t in allowed_set and _t not in chosen_tpls and _t != _prev_t
            ]
            if _unused:
                tpl = _unused[0]
                if tpl == "NewspaperBroadsheet":
                    cand.setdefault("headline", str(mb.get("headline") or title))
                    cand.setdefault("subline", str(mb.get("subline") or ""))
        chosen_tpls.append(tpl)
        specs.append(cand)

    # Enforce copyright-safe clip interleaving: when 1+ verified clips exist, use >= 2 (or 1 if only 1), never back-to-back
    clip_list = list(clips or [])
    if clip_list and n >= 3:
        target_clips = min(2 if len(clip_list) >= 2 else 1, max(1, n // 3))
        existing_c = [i for i, t in enumerate(chosen_tpls) if t == "VideoClipBeat"]
        for cand_idx in (1, 4, 6, 3, 5, 2):
            if len(existing_c) >= target_clips:
                break
            if cand_idx >= n - 1:
                continue
            if cand_idx in existing_c or chosen_tpls[cand_idx] in STUDIO_KIT_CREAM_TEMPLATES:
                continue
            if (cand_idx > 0 and chosen_tpls[cand_idx - 1] == "VideoClipBeat") or (cand_idx + 1 < n and chosen_tpls[cand_idx + 1] == "VideoClipBeat"):
                continue
            chosen_tpls[cand_idx] = "VideoClipBeat"
            existing_c.append(cand_idx)

    # Guarantee >= 2 of the rich StudioKit blocks on 6+ beat videos when allowed templates exist
    new_allowed = [t for t in ("NumberedCauseCards", "AccountabilityStack") if t in allowed_set]
    if n >= 6 and new_allowed:
        new_used_cnt = sum(1 for t in chosen_tpls if t in NEW_STUDIO_BLOCKS)
        for cand_idx in (2, 5, 3, 6, 4, 7):
            if new_used_cnt >= 2:
                break
            if cand_idx <= 0 or cand_idx >= n - 1:
                continue
            if chosen_tpls[cand_idx] in NEW_STUDIO_BLOCKS or chosen_tpls[cand_idx] in STUDIO_KIT_CREAM_TEMPLATES:
                continue
            prev_t = chosen_tpls[cand_idx - 1]
            next_t = chosen_tpls[cand_idx + 1] if cand_idx + 1 < n else ""
            pick_new = next((t for t in new_allowed if t != prev_t and t != next_t and t not in chosen_tpls), None) or next(
                (t for t in new_allowed if t != prev_t and t != next_t), None
            )
            if pick_new:
                chosen_tpls[cand_idx] = pick_new
                new_used_cnt += 1

    # [PATCH] guarantee_newspaper_beats (1+ NewspaperBroadsheet on 4+ beats; 2+ newspaper beats on 8+ beats)
    _news_tpls = ("NewspaperBroadsheet", "NewspaperQuote")
    _protected = {"VideoClipBeat", "BarChart3D", "MapOrGlobeCorridor", "NewspaperBroadsheet", "NewspaperQuote"}
    if n >= 4 and "NewspaperBroadsheet" in allowed_set and "NewspaperBroadsheet" not in chosen_tpls:
        for _ni in (1, 3, 2, 4, 5, 6):
            if _ni <= 0 or _ni >= n - 1:
                continue
            if chosen_tpls[_ni] in _protected:
                continue
            if chosen_tpls[_ni - 1] in _news_tpls or chosen_tpls[_ni + 1] in _news_tpls:
                continue
            chosen_tpls[_ni] = "NewspaperBroadsheet"
            specs[_ni].setdefault("headline", str(merged_beats[_ni].get("headline") or title))
            specs[_ni].setdefault("subline", str(merged_beats[_ni].get("subline") or ""))
            break
    if n >= 8 and sum(1 for _t in chosen_tpls if _t in _news_tpls) < 2:
        _second = "NewspaperBroadsheet"
        if _second in allowed_set:
            for _ni in (5, 4, 6, 3, 2):
                if _ni <= 0 or _ni >= n - 1:
                    continue
                if chosen_tpls[_ni] in _protected:
                    continue
                if chosen_tpls[_ni - 1] in _news_tpls or chosen_tpls[_ni + 1] in _news_tpls:
                    continue
                chosen_tpls[_ni] = _second
                specs[_ni].setdefault("headline", str(merged_beats[_ni].get("headline") or title))
                specs[_ni].setdefault("subline", str(merged_beats[_ni].get("subline") or ""))
                break

    # Ensure >= 1 cream paper beat for visual contrast (prefer NewspaperQuote only if valid, else cream-themed beat)
    force_cream_idx: Optional[int] = None
    if not any(t in STUDIO_KIT_CREAM_TEMPLATES for t in chosen_tpls):
        idx_c = min(2, max(0, n - 2)) if n >= 3 else 0
        if chosen_tpls[idx_c] == "VideoClipBeat" and n >= 4:
            idx_c = next((j for j in range(1, n - 1) if chosen_tpls[j] != "VideoClipBeat"), idx_c)
        force_cream_idx = idx_c

    # Strict 1-use-per-video photo deduplication across path, filename, URL, and sha256!
    used_photo_paths: set[str] = set()
    used_photo_names: set[str] = set()
    used_photo_urls: set[str] = set()
    used_photo_shas: set[str] = set()
    photo_by_idx = {i: p for i, p in enumerate(photos)}
    next_free_idx = 0

    def _photo_is_unused(p: Dict[str, Any]) -> bool:
        sp = str(p.get("static_path") or "").strip()
        fn = Path(sp).name.lower() if sp else str(p.get("filename") or "").strip().lower()
        pu = str(p.get("url") or "").strip().lower()
        sh = str(p.get("sha256") or "").strip().lower()
        if not sp or sp in used_photo_paths:
            return False
        if fn and fn in used_photo_names:
            return False
        if pu and pu in used_photo_urls:
            return False
        if sh and sh in used_photo_shas:
            return False
        return True

    def _mark_photo_used(p: Dict[str, Any]) -> None:
        sp = str(p.get("static_path") or "").strip()
        fn = Path(sp).name.lower() if sp else str(p.get("filename") or "").strip().lower()
        pu = str(p.get("url") or "").strip().lower()
        sh = str(p.get("sha256") or "").strip().lower()
        if sp:
            used_photo_paths.add(sp)
        if fn:
            used_photo_names.add(fn)
        if pu:
            used_photo_urls.add(pu)
        if sh:
            used_photo_shas.add(sh)

    def _take_photo(preferred_idx: Any = None, fallback_allow: bool = True) -> Tuple[str, Dict[str, Any]]:
        nonlocal next_free_idx
        if isinstance(preferred_idx, int) and preferred_idx in photo_by_idx:
            p = photo_by_idx[preferred_idx]
            if _photo_is_unused(p):
                _mark_photo_used(p)
                return str(p.get("static_path") or ""), p
        if not fallback_allow:
            return "", {}
        while next_free_idx < len(photos):
            p = photos[next_free_idx]
            next_free_idx += 1
            if _photo_is_unused(p):
                _mark_photo_used(p)
                return str(p.get("static_path") or ""), p
        return "", {}

    photo_prefer_templates = {
        "HeroPoster",
        "NewspaperQuote",
        "NewspaperBroadsheet",
        "CollageGrid",
        "CounterSkyline",
        "PinnedTimeline",
        "OutroCard",
        "BarChart3D",
        "WaffleGrid3D",
        "NumberedCauseCards",
        "AccountabilityStack",
        "MapPinPolaroid",
        "SocialPostCard",
    }
    must_have_photo_tpls = {"HeroPoster", "NewspaperBroadsheet", "CounterSkyline", "OutroCard"}  # [PATCH] newspaper_photo_prio
    # Pre-assign Beat 0, Outro & NewspaperBroadsheet photos before middle beats run out!
    assigned_photos: Dict[int, Tuple[str, Dict[str, Any]]] = {}
    for prio_pass in (
        [i for i, t in enumerate(chosen_tpls) if t in ("HeroPoster", "OutroCard")],
        [i for i, t in enumerate(chosen_tpls) if t in ("NewspaperBroadsheet", "CounterSkyline")],
        [i for i, t in enumerate(chosen_tpls) if t in photo_prefer_templates and t not in must_have_photo_tpls],
    ):
        for idx_p in prio_pass:
            if idx_p in assigned_photos:
                continue
            cand_p = specs[idx_p]
            p_idx = cand_p.get("photo_idx")
            if isinstance(p_idx, str) and p_idx.isdigit():
                p_idx = int(p_idx)
            sp, p_meta = _take_photo(p_idx if isinstance(p_idx, int) else None, fallback_allow=True)
            if sp:
                assigned_photos[idx_p] = (sp, p_meta)

    clip_cursor = 0
    built_beats: List[Dict[str, Any]] = []
    for i, (mb, cand, tpl) in enumerate(zip(merged_beats, specs, chosen_tpls)):
        photo_sp, photo_meta = assigned_photos.get(i, ("", {}))
        photo_credit = str(photo_meta.get("source") or "")
        video_sp = ""
        clip_credit = ""
        if tpl == "VideoClipBeat":
            if clip_cursor < len(clip_list):
                cl = clip_list[clip_cursor]
                clip_cursor += 1
                video_sp = str(cl.get("static_path") or "")
                clip_credit = str(cl.get("source") or "ARCHIVE")
            else:
                # No clip available -> convert to photo HeroPoster if photo available, else rich graphic block
                if photo_sp:
                    tpl = "HeroPoster"
                else:
                    prev_t = built_beats[-1]["template"] if built_beats else ""
                    tpl = next((g for g in graphic_fallbacks if g != prev_t), graphic_fallbacks[0])

        # [PATCH] newspaper_video_clip — attach live muted clip to newspaper beats when available
        if tpl in ("NewspaperBroadsheet", "NewspaperQuote") and not video_sp and clip_cursor < len(clip_list):
            _cl_n = clip_list[clip_cursor]
            clip_cursor += 1
            video_sp = str(_cl_n.get("static_path") or "")
            clip_credit = str(_cl_n.get("source") or "ARCHIVE")

        # HARD NO-BLANK-BEAT RULE: never emit HeroPoster, CounterSkyline, or OutroCard without a verified photo/clip!
        if tpl in must_have_photo_tpls and not photo_sp and not video_sp:
            prev_t = built_beats[-1]["template"] if built_beats else ""
            next_t = chosen_tpls[i + 1] if i + 1 < n else ""
            rot_g = graphic_fallbacks[i % len(graphic_fallbacks):] + graphic_fallbacks[:i % len(graphic_fallbacks)]
            alt_g = next((g for g in rot_g if g != prev_t and g != next_t), None) or next(
                (g for g in rot_g if g != prev_t), graphic_fallbacks[0]
            )
            print(f"[GH-FALLBACK] Auto-converted photo-less {tpl} beat {i+1} -> {alt_g} (no blank beat).", flush=True)
            tpl = alt_g

        sec_sp = ""
        if tpl == "PinnedTimeline" and cand.get("secondary_photo_idx") is not None:
            sp_i = cand.get("secondary_photo_idx")
            if isinstance(sp_i, int):
                sec_sp, _ = _take_photo(sp_i, fallback_allow=False)

        theme = "cream" if (tpl in STUDIO_KIT_CREAM_TEMPLATES or force_cream_idx == i) else "dark"
        headline = _dedupe_repeated_phrases(str(cand.get("headline") or mb.get("headline") or title))[:64]
        subline = _dedupe_repeated_phrases(str(cand.get("subline") or mb.get("subline") or ""))[:110]
        src_cred = str(cand.get("source_credit") or mb.get("source_credit") or photo_credit or "").strip()[:36]
        stat_val_clean = str(cand.get("stat_value") or mb.get("stat_value") or "").strip()[:22]
        if _is_unverified_100_stat(stat_val_clean, corpus_low):
            stat_val_clean = ""

        beat_obj: Dict[str, Any] = {
            "id": int(mb.get("id") or (i + 1)) if str(mb.get("id") or "").isdigit() else (i + 1),
            "template": tpl,
            "theme": theme,
            "start_frame": int(mb.get("start_frame") or 0),
            "duration_frames": max(15, int(mb.get("duration_frames") or 90)),
            "eyebrow": _dedupe_repeated_phrases(str(cand.get("eyebrow") or mb.get("role") or "UPDATE"))[:32],
            "headline": headline,
            "accent_word": _dedupe_repeated_phrases(str(cand.get("accent_word") or ""))[:28],
            "subline": subline,
            "badge": str(cand.get("badge") or "").strip()[:26],
            "stamp": str(cand.get("stamp") or "").strip()[:20],
            "source_credit": src_cred,
            "photo": photo_sp,
            "secondary_photo": sec_sp,
            "photo_credit": photo_credit[:24],
            "video_src": video_sp,
            "clip_credit": clip_credit[:24],
            "stat_value": stat_val_clean,
            "stat_label": _dedupe_repeated_phrases(str(cand.get("stat_label") or ""))[:36],
            "stat_prefix": str(cand.get("stat_prefix") or "").strip()[:6],
            "stat_suffix": str(cand.get("stat_suffix") or "").strip()[:10],
            "stat_decimals": int(cand.get("stat_decimals") or 0) if str(cand.get("stat_decimals") or "").isdigit() else 0,
        }
        if photo_sp and photo_meta:
            subj = str(photo_meta.get("subject_type") or "scene").lower()
            if subj in ("person", "scene", "object", "graphic"):
                beat_obj["subject_type"] = subj
            beat_obj["object_position"] = str(photo_meta.get("object_position") or ("50% 20%" if subj == "person" else "50% 35%"))
            if isinstance(photo_meta.get("photo_aspect"), (int, float)):
                beat_obj["photo_aspect"] = float(photo_meta["photo_aspect"])
        for num_k in ("stat_from", "stat_to", "secondary_stat_from", "secondary_stat_to", "waffle_highlight_count"):
            v = cand.get(num_k)
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                beat_obj[num_k] = v
        for str_k in (
            "secondary_stat_label", "secondary_stat_prefix", "secondary_stat_suffix",
            "from_label", "from_sub", "to_label", "to_sub", "distance_label",
            "masthead", "date_label", "quote", "highlight_phrase", "quote_author", "quote_role",
            "footnote_left", "footnote_right",
            "waffle_caption_left", "waffle_caption_right", "waffle_sub_number", "waffle_sub_unit", "waffle_sub_desc",
            "old_title", "old_badge", "old_desc", "new_title", "new_badge", "new_from_code", "new_to_code", "new_desc",
            "depth_unit", "highlight_zone_label", "highlight_zone_value", "highlight_zone_sub",
            "secondary_marker_label", "secondary_marker_value", "pin_label", "pin_region",
            "verdict_label", "verdict_value", "verdict_desc", "audit_label", "audit_title", "audit_desc",
            "directive_label", "directive_text", "post_platform", "post_author", "post_handle",
            "post_date", "post_text", "post_highlight",
        ):
            if cand.get(str_k):
                beat_obj[str_k] = str(cand[str_k]).strip()[:260]
        if isinstance(cand.get("post_verified"), bool):
            beat_obj["post_verified"] = cand["post_verified"]
        if isinstance(cand.get("post_dark"), bool):
            beat_obj["post_dark"] = cand["post_dark"]
        if isinstance(cand.get("highlight_india"), bool):
            beat_obj["highlight_india"] = cand["highlight_india"]
        if isinstance(cand.get("show_annotations"), bool):
            beat_obj["show_annotations"] = cand["show_annotations"]
        raw_icon = str(cand.get("icon") or "").strip().lower()
        if raw_icon in ("none", "versus", "arrow", "money", "clock"):
            beat_obj["icon"] = raw_icon
        elif tpl == "SplitCompare":
            beat_obj["icon"] = "versus" if niche_world == "sports_culture" else "arrow"
        for arr_k in ("from_coords", "to_coords", "pin_coords"):
            cv = cand.get(arr_k)
            if isinstance(cv, list) and len(cv) == 2 and all(isinstance(x, (int, float)) for x in cv):
                beat_obj[arr_k] = [float(cv[0]), float(cv[1])]
        for list_k in ("bars", "collage_items", "timeline_items", "chips", "old_tags", "depth_layers", "cause_cards", "profile_lines"):
            if isinstance(cand.get(list_k), list) and cand[list_k]:
                if list_k == "chips":
                    seen_ch: set[str] = set()
                    clean_ch = []
                    for ch in cand[list_k]:
                        if isinstance(ch, dict):
                            lbl = str(ch.get("label") or "").strip()
                            if lbl and lbl.lower() not in seen_ch:
                                seen_ch.add(lbl.lower())
                                clean_ch.append({"label": lbl[:20], "sub": str(ch.get("sub") or "").strip()[:24]})
                    if clean_ch:
                        beat_obj["chips"] = clean_ch[:3]
                else:
                    beat_obj[list_k] = cand[list_k]
        if tpl in ("NumberedCauseCards", "AccountabilityStack", "SocialPostCard"):
            _synthesize_graphic_props(tpl, beat_obj, cand, mb, title)
        # Lock masthead strictly to NEWSPAPER EXCLUSIVE (never allow fabricated mastheads like CASRAI DAILY)
        if tpl in ("NewspaperBroadsheet", "NewspaperQuote") or "masthead" in beat_obj:
            beat_obj["masthead"] = LOCKED_MASTHEAD
        # Reject unverified '100%' inside verdict_value and stat_to as well
        if _is_unverified_100_stat(str(beat_obj.get("verdict_value") or ""), corpus_low):
            beat_obj["verdict_value"] = ""
        if beat_obj.get("stat_to") == 100 and "%" in str(beat_obj.get("stat_suffix") or "") and _is_unverified_100_stat("100%", corpus_low):
            beat_obj.pop("stat_to", None)
            beat_obj.pop("stat_from", None)
        # Dedupe repeated phrases inside quote / post_text / cause_cards
        for _dk in ("quote", "post_text", "verdict_desc", "audit_desc"):
            if beat_obj.get(_dk):
                beat_obj[_dk] = _dedupe_repeated_phrases(str(beat_obj[_dk]))
        if isinstance(beat_obj.get("cause_cards"), list):
            for _cc in beat_obj["cause_cards"]:
                if isinstance(_cc, dict):
                    if _cc.get("title"):
                        _cc["title"] = _dedupe_repeated_phrases(str(_cc["title"]))
                    if _cc.get("desc"):
                        _cc["desc"] = _dedupe_repeated_phrases(str(_cc["desc"]))
        built_beats.append(beat_obj)

    # Final hard invariants (never force fake templates when data is missing!)
    for i in range(1, len(built_beats)):
        if built_beats[i]["template"] == built_beats[i - 1]["template"]:
            prev_t = built_beats[i - 1]["template"]
            nxt_t = built_beats[i + 1]["template"] if i + 1 < len(built_beats) else ""
            fix_t = next((g for g in graphic_fallbacks if g != prev_t and g != nxt_t), graphic_fallbacks[0])
            built_beats[i]["template"] = fix_t
            _synthesize_graphic_props(fix_t, built_beats[i], specs[i], merged_beats[i], title)
    if not any(b["theme"] == "cream" for b in built_beats):
        raise ValueError("missing_cream_paper_beat")

    all_used_imgs = [b["photo"] for b in built_beats if b.get("photo")] + [b["secondary_photo"] for b in built_beats if b.get("secondary_photo")]
    if len(all_used_imgs) != len(set(all_used_imgs)):
        raise ValueError("duplicate_photo_detected_in_storyboard")

    # Keep final CTA card concise (<= 3.5s = 105 frames @ 30fps) so ending stays snappy.
    if built_beats:
        last_b = built_beats[-1]
        if int(last_b.get("duration_frames") or 0) > 105 and str(last_b.get("template") or "") in ("OutroCard", "SocialPostCard", "NewspaperQuote"):
            saved_f = int(last_b["duration_frames"]) - 105
            last_b["duration_frames"] = 105
            total_frames = max(90, int(total_frames) - saved_f)

    kicker_clean = _dedupe_repeated_phrases(str(raw_storyboard.get("kicker") or hook_badge or f"INDIA BRIEFING · {cur_year}"))[:36]
    return {
        "title": title,
        "kicker": kicker_clean,
        "niche_world": niche_world if niche_world in NICHE_DESK_TOKENS else "finance_business",
        "renderMode": "cloud_2d" if render_mode != "local_3d" else "local_3d",
        "fps": 30,
        "total_frames": max(90, int(total_frames) + OUTRO_TAIL_FRAMES),
        "outro_tail_frames": OUTRO_TAIL_FRAMES,
        "bgm_src": bgm_src,
        "bgm_volume": 0.085,
        "beats": built_beats,
        "captions": [
            {"startFrame": int(c["startFrame"]), "endFrame": int(c["endFrame"]), "words": c.get("words") or []}
            for c in (captions or [])
        ],
        "sfx_paths": sfx_paths,
        "sfx_volume": 0.22,
    }


def _generate_studio_kit_storyboard(
    topic: str,
    niche_world: str,
    title: str,
    hook_badge: str,
    merged_beats: List[Dict[str, Any]],
    photos: List[Dict[str, Any]],
    env: Dict[str, str],
    verified_social_posts: Optional[List[Dict[str, str]]] = None,
) -> Dict[str, Any]:
    prompt = _build_studio_kit_storyboard_prompt(
        topic, niche_world, title, hook_badge, merged_beats, photos,
        verified_social_posts=verified_social_posts,
    )
    data, _meta = call_agent_json(
        "agent_6_supervisor",
        "You are a senior motion-graphics director returning strictly valid JSON storyboards for Remotion StudioKitEpisode.",
        prompt,
        env=env,
        max_tokens=3600,
    )
    if not isinstance(data, dict):
        raise RuntimeError("studio_kit_llm_non_dict")
    return data


# [PATCH] Patch 6B: StudioKit Render Bundle & Single-Beat Surgical Edit
_SURGICAL_REBUILD_RE = re.compile(
    r"(?:\d+\s*(?:cr|crore|lakh)\b|\b(?:voice/captions|script/mixed text|fake/wrong data|"
    r"voiceover|tts|narration|narrate|audio|caption|captions|subtitle|subtitles|script|"
    r"wrong name|rename|updated nhi|outdated|regenerate voice|change\s+.*fact|wrong\s+.*number)\b)",
    re.I,
)
_SURGICAL_ALLOWED_FIELDS = {
    "template", "headline", "subline", "eyebrow", "badge", "stamp", "accent_word",
    "quote", "quote_author", "source_credit", "theme", "date_label", "stat_value",
    "stat_label", "old_title", "old_desc", "new_title", "new_desc", "post_text",
    "post_highlight", "post_author", "post_handle", "highlight_phrase",
}
_SURGICAL_MEDIA_RE = re.compile(
    r"\b(?:missing/blank img|wrong/foreign img|image|img|photo|picture|pic|clip|video|missing|blank|black box|empty)\b",
    re.I,
)


def _collect_props_media_paths(obj: Any, out: set) -> None:
    if isinstance(obj, dict):
        for v in obj.values():
            _collect_props_media_paths(v, out)
    elif isinstance(obj, list):
        for v in obj:
            _collect_props_media_paths(v, out)
    elif isinstance(obj, str):
        s = obj.strip().lstrip("/")
        if s.startswith(("episodes/", "sfx/", "bgm/")) and not s.startswith("http"):
            out.add(s)


def _pack_and_upload_render_bundle(
    job_dir: Path,
    job_id: str,
    *,
    sk_props: Dict[str, Any],
    sk_props_path: Path,
    wav_path: Path,
    seo_pkg: Dict[str, Any],
    comp_res: Dict[str, Any],
    meta: Dict[str, Any],
    env: Dict[str, str],
) -> Tuple[bool, str]:
    import zipfile
    from scripts.social_sync import upload_render_bundle

    if not (job_id and sk_props_path.is_file() and wav_path.is_file()):
        return False, "missing_props_or_audio"
    pub_root = (REMOTION_DIR / "public").resolve()
    refs: set = set()
    _collect_props_media_paths(sk_props, refs)

    zip_path = job_dir / f"{job_id}_bundle.zip"
    try:
        audio_arc = f"audio{wav_path.suffix or '.wav'}"
        meta_out = dict(meta)
        meta_out["audio_file"] = audio_arc
        with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
            zf.writestr("meta.json", json.dumps(meta_out, ensure_ascii=False, indent=2))
            zf.write(sk_props_path, "studio_kit_props.json")
            zf.write(wav_path, audio_arc)
            zf.writestr("seo_pkg.json", json.dumps(seo_pkg or {}, ensure_ascii=False, indent=2))
            zf.writestr("compliance.json", json.dumps(comp_res or {}, ensure_ascii=False, indent=2))
            src_txt_p = job_dir / "sources_used.txt"
            if src_txt_p.is_file():
                zf.write(src_txt_p, "sources_used.txt")
            harv_p = job_dir / "shared_harvest.json"
            if harv_p.is_file() and harv_p.stat().st_size <= 2 * 1024 * 1024:
                zf.write(harv_p, "shared_harvest.json")
            for rel in sorted(refs):
                fp = (pub_root / rel).resolve()
                try:
                    fp.relative_to(pub_root)
                except ValueError:
                    continue
                if fp.is_file() and fp.stat().st_size <= 25 * 1024 * 1024:
                    zf.write(fp, f"public/{rel}")
        return upload_render_bundle(zip_path, job_id, env=env, max_mb=45.0)
    except Exception as exc:
        return False, f"pack_err:{type(exc).__name__}"
    finally:
        try:
            zip_path.unlink(missing_ok=True)
        except Exception:
            pass


def _resolve_target_job_id(target_job_id: str, env: Dict[str, str]) -> str:
    tid = str(target_job_id or "").strip()
    if not tid:
        return ""
    if tid.isdigit():
        sb_u = (env.get("SUPABASE_URL") or os.environ.get("SUPABASE_URL") or "").strip().rstrip("/")
        sb_k = (env.get("SUPABASE_SERVICE_ROLE_KEY") or env.get("SUPABASE_KEY") or os.environ.get("SUPABASE_SERVICE_ROLE_KEY") or "").strip()
        if sb_u and sb_k:
            try:
                import httpx as _hx
                r = _hx.get(
                    f"{sb_u}/rest/v1/episode_queue?id=eq.{tid}&select=job_id&limit=1",
                    headers={"apikey": sb_k, "Authorization": f"Bearer {sb_k}"},
                    timeout=10.0,
                )
                if r.status_code == 200 and r.json() and r.json()[0].get("job_id"):
                    return str(r.json()[0]["job_id"]).strip()
            except Exception:
                pass
    return tid


def _pick_surgical_beat_indices(edit_instructions: str, beats: List[Dict[str, Any]]) -> List[int]:
    n = len(beats)
    if not n:
        return []
    low = str(edit_instructions or "").lower()
    picked: set = set()
    for m in re.finditer(r"\b(?:beat|template|slide|scene|card)\s*[-#:]?\s*0*(\d{1,2})\b", low):
        idx = int(m.group(1))
        if 1 <= idx <= n:
            picked.add(idx)
    if re.search(r"\b(?:newspaper|broadsheet|front page)\b", low):
        for i, b in enumerate(beats, 1):
            if str(b.get("template") or "") in ("NewspaperBroadsheet", "NewspaperQuote"):
                picked.add(i)
    if re.search(r"\b(?:outro|ending|last beat|last slide|last template)\b", low):
        picked.add(n)
    if re.search(r"\b(?:intro|hook|opening|first beat|first slide|first template)\b", low):
        picked.add(1)
    if not picked and re.search(r"\b(?:missing/blank img|missing|blank|black box)\b", low):
        for i, b in enumerate(beats, 1):
            if str(b.get("template") or "") in ("HeroPoster", "NewspaperBroadsheet", "NewspaperQuote", "CounterSkyline", "OutroCard"):
                if not b.get("photo") and not b.get("video_src"):
                    picked.add(i)
    return sorted(picked)


def _llm_surgical_beat_patch(
    topic: str,
    edit_instructions: str,
    target_indices: List[int],
    beats: List[Dict[str, Any]],
    env: Dict[str, str],
) -> Dict[int, Dict[str, Any]]:
    raw_keys = [k.strip() for k in (env.get("GEMINI_API_KEYS") or "").split(",") if k.strip()]
    pk = (env.get("GEMINI_API_KEY") or "").strip()
    if pk and pk not in raw_keys:
        raw_keys.insert(0, pk)
    keys = raw_keys[:3]
    if not keys:
        return {}

    summary = []
    for bi in target_indices:
        b = beats[bi - 1]
        summary.append({
            "beat_index": bi,
            "template": b.get("template"),
            "headline": b.get("headline"),
            "subline": b.get("subline"),
            "eyebrow": b.get("eyebrow"),
            "quote": b.get("quote"),
            "has_photo": bool(b.get("photo")),
            "has_video": bool(b.get("video_src")),
        })
    prompt = (
        "You are performing a surgical single-beat edit on a Remotion StudioKitEpisode JSON.\n"
        f"Topic: {topic}\n"
        f"Edit Instructions:\n{edit_instructions[:900]}\n\n"
        f"Target Beat(s) ONLY (1-based index): {json.dumps(summary, ensure_ascii=False)}\n"
        f"Allowed templates: {', '.join(t for t in STUDIO_KIT_TEMPLATES if t not in CLOUD_EXCLUDED_TEMPLATES)}\n"
        f"Allowed editable fields: {', '.join(sorted(_SURGICAL_ALLOWED_FIELDS))}\n"
        "NEVER modify start_frame, duration_frames, or audio. Keep unchanged beats untouched.\n"
        "Return strict JSON: "
        '{"patches":[{"beat_index":2,"fields":{"headline":"..."},"need_fresh_photo":true,"photo_query":"concise English search query"}]}'
    )
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.2, "responseMimeType": "application/json"},
    }
    import httpx as _hx
    for model in ("gemini-3.5-flash-lite", "gemini-flash-lite-latest"):
        for k in keys:
            try:
                r = _hx.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={k}",
                    json=payload,
                    timeout=18.0,
                )
                if r.status_code != 200:
                    if r.status_code == 400:
                        break
                    continue
                txt = "".join(
                    p.get("text", "")
                    for p in ((r.json().get("candidates") or [{}])[0].get("content", {}).get("parts") or [])
                )
                parsed = json.loads(txt)
                out: Dict[int, Dict[str, Any]] = {}
                for row in (parsed.get("patches") or []):
                    if not isinstance(row, dict):
                        continue
                    bi = int(row.get("beat_index") or 0)
                    if bi in target_indices:
                        out[bi] = row
                if out:
                    return out
            except Exception:
                continue
    return {}


def _try_surgical_studio_kit_edit(
    *,
    queue_id: int,
    target_job_id: str,
    edit_instructions: str,
    topic: str,
    niche: str,
    niche_world: str,
    slug: str,
    final_status: str,
    env: Dict[str, str],
) -> Optional[int]:
    """Attempt single-beat surgical edit from saved bundle zip. Returns 0 on success, or None to fall back to full rebuild."""
    import zipfile
    from datetime import datetime, datetime as _dt, timedelta, timezone as _tz
    from scripts.social_sync import (
        build_approval_card_payload,
        download_render_bundle,
        upload_temp_video_for_publish,
    )

    if not edit_instructions.strip() or _SURGICAL_REBUILD_RE.search(edit_instructions):
        print("[GH-SURGICAL] Edit touches script/voice/facts — using full rebuild.", flush=True)
        return None
    src_job_id = _resolve_target_job_id(target_job_id, env)
    if not src_job_id:
        return None

    new_job_id = f"ed_surg_{_dt.now(_tz.utc).strftime('%Y%m%d_%H%M%S')}_{re.sub(r'[^a-z0-9_-]', '', slug.lower())[:22]}"
    job_dir = BOARDROOM_OUT / new_job_id
    surg_dir = job_dir / "_surgical_src"
    dl_zip = job_dir / "src_bundle.zip"
    pub_root = (REMOTION_DIR / "public").resolve()

    try:
        if not download_render_bundle(src_job_id, dl_zip, env=env):
            print(f"[GH-SURGICAL] No saved bundle for {src_job_id} — falling back to full rebuild.", flush=True)
            return None

        emit_event(queue_id, "coding_tsx", 25, f"Loaded saved render bundle ({src_job_id}) for surgical edit", job_id=new_job_id, env=env)
        surg_dir.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(dl_zip, "r") as zf:
            for member in zf.infolist():
                nm = member.filename.replace("\\", "/")
                if nm.startswith("/") or ".." in nm.split("/") or member.is_dir():
                    continue
                if nm.startswith("public/"):
                    dest = (pub_root / nm[len("public/"):]).resolve()
                    dest.relative_to(pub_root)
                else:
                    dest = (surg_dir / nm).resolve()
                    dest.relative_to(surg_dir.resolve())
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(zf.read(member))

        props_in = surg_dir / "studio_kit_props.json"
        meta_in = surg_dir / "meta.json"
        if not (props_in.is_file() and meta_in.is_file()):
            return None
        meta = json.loads(meta_in.read_text(encoding="utf-8"))
        sk_props = json.loads(props_in.read_text(encoding="utf-8"))
        src_wav = surg_dir / str(meta.get("audio_file") or "audio.wav")
        beats = sk_props.get("beats") if isinstance(sk_props.get("beats"), list) else []
        if not (beats and src_wav.is_file()):
            return None

        target_indices = _pick_surgical_beat_indices(edit_instructions, beats)
        if not target_indices:
            print("[GH-SURGICAL] No specific target beat detected — falling back to full rebuild.", flush=True)
            return None
        print(f"[GH-SURGICAL] Targeting beat(s) {target_indices} on {src_job_id}", flush=True)

        patches = _llm_surgical_beat_patch(topic, edit_instructions, target_indices, beats, env)
        wants_media = bool(_SURGICAL_MEDIA_RE.search(edit_instructions))
        saved_harvest = {}
        hp = surg_dir / "shared_harvest.json"
        if hp.is_file():
            try:
                saved_harvest = json.loads(hp.read_text(encoding="utf-8"))
            except Exception:
                saved_harvest = {}

        used_photos = {str(b.get("photo") or "") for b in beats if b.get("photo")}
        surg_pub_dir = EPISODES_PUB_DIR / f"{re.sub(r'[^a-z0-9_-]', '', slug.lower())[:20]}_s{queue_id or 0}"
        changed_any = False
        media_needed_cnt = 0
        media_fixed_cnt = 0

        for bi in target_indices:
            beat = beats[bi - 1]
            p_row = patches.get(bi) or {}
            fields = p_row.get("fields") if isinstance(p_row.get("fields"), dict) else {}
            for fk, fv in fields.items():
                if fk not in _SURGICAL_ALLOWED_FIELDS or fv is None:
                    continue
                if fk == "template" and (str(fv) not in STUDIO_KIT_TEMPLATES or str(fv) in CLOUD_EXCLUDED_TEMPLATES):
                    continue
                beat[fk] = fv
                changed_any = True

            need_photo = bool(p_row.get("need_fresh_photo")) or (wants_media and not fields) or (
                wants_media and not beat.get("photo") and not beat.get("video_src")
            )
            if need_photo:
                media_needed_cnt += 1
                pq = str(p_row.get("photo_query") or beat.get("headline") or topic).strip()
                fresh = _download_verified_photos(
                    saved_harvest, surg_pub_dir, max_photos=4, extra_pools=[],
                    topic=f"{topic} {pq}"[:160], niche=niche, env=env, vision_qa=True,
                )
                picked_sp = ""
                picked_src = ""
                for fp_meta in (fresh or []):
                    sp = str(fp_meta.get("static_path") or "").lstrip("/")
                    if not sp or not (pub_root / sp).is_file():
                        fn = str(fp_meta.get("filename") or "")
                        cand_f = surg_pub_dir / fn if fn else None
                        if cand_f and cand_f.is_file():
                            sp = cand_f.resolve().relative_to(pub_root).as_posix()
                        else:
                            continue
                    if sp not in used_photos:
                        picked_sp = sp
                        picked_src = str(fp_meta.get("source") or "")[:24]
                        break
                if picked_sp:
                    beat["photo"] = picked_sp
                    used_photos.add(picked_sp)
                    if picked_src:
                        beat["photo_credit"] = picked_src
                        if not beat.get("source_credit"):
                            beat["source_credit"] = picked_src
                    if re.search(r"\b(?:wrong|replace|change|badlo)\b", edit_instructions, re.I):
                        beat["video_src"] = ""
                    media_fixed_cnt += 1
                    changed_any = True
                    print(f"[GH-SURGICAL] Beat {bi}: attached fresh photo -> {picked_sp}", flush=True)

        if not changed_any or (media_needed_cnt > 0 and media_fixed_cnt == 0 and wants_media):
            print(f"[GH-SURGICAL] Could not satisfy edit (changed={changed_any}, media={media_fixed_cnt}/{media_needed_cnt}) — full rebuild.", flush=True)
            return None

        new_props_path = job_dir / "studio_kit_props.json"
        new_props_path.write_text(json.dumps(sk_props, indent=2, ensure_ascii=False), encoding="utf-8")
        out_mp4 = job_dir / f"{new_job_id}_gh_fallback_1080p.mp4"

        beat_lbl = ", ".join(str(x) for x in target_indices)
        emit_event(queue_id, "rendering", 60, f"Surgical re-render: Beat(s) {beat_lbl} (keeping original audio & other beats)", job_id=new_job_id, env=env)
        ok_ren, ren_info = _render_studio_kit_and_mux(new_props_path, src_wav, out_mp4)
        if not ok_ren or not out_mp4.is_file():
            print(f"[GH-SURGICAL WARN] Render failed ({ren_info}) — falling back to full rebuild.", flush=True)
            return None

        seo_pkg = {"yt_title": str(meta.get("title") or topic), "description": ""}
        if (surg_dir / "seo_pkg.json").is_file():
            try:
                seo_pkg = json.loads((surg_dir / "seo_pkg.json").read_text(encoding="utf-8"))
            except Exception:
                pass
        comp_res = {"status": "WARN", "score": 80}
        if (surg_dir / "compliance.json").is_file():
            try:
                comp_res = json.loads((surg_dir / "compliance.json").read_text(encoding="utf-8"))
            except Exception:
                pass
        if (surg_dir / "sources_used.txt").is_file():
            shutil.copy2(surg_dir / "sources_used.txt", job_dir / "sources_used.txt")
        if hp.is_file():
            shutil.copy2(hp, job_dir / "shared_harvest.json")

        total_sec = float(meta.get("total_sec") or (int(sk_props.get("durationInFrames") or 1500) / 30.0))
        cover_fp = seo_packager.extract_cover_frame(out_mp4, job_dir / "cover_frame.jpg")
        cover_url = seo_packager.upload_cover_to_supabase(cover_fp, new_job_id, env=env) if cover_fp else ""

        ok_tmp, tmp_info = upload_temp_video_for_publish(out_mp4, new_job_id, env=env)
        print(f"[GH-SURGICAL] temp_video_bucket ok={ok_tmp} info={str(tmp_info)[:80]}", flush=True)

        ok_b, b_info = _pack_and_upload_render_bundle(
            job_dir, new_job_id,
            sk_props=sk_props, sk_props_path=new_props_path, wav_path=src_wav,
            seo_pkg=seo_pkg, comp_res=comp_res,
            meta={**meta, "job_id": new_job_id, "parent_job_id": src_job_id, "edited_beats": target_indices},
            env=env,
        )
        print(f"[GH-SURGICAL] bundle_upload ok={ok_b} info={b_info}", flush=True)

        emit_event(queue_id, "uploading", 95, f"Uploading surgical edit (Beat(s) {beat_lbl}) to Telegram", job_id=new_job_id, env=env)
        mb = round(out_mp4.stat().st_size / (1024 * 1024), 2)
        caption = f"[GH SURGICAL EDIT · Beat {beat_lbl}] {seo_pkg.get('yt_title') or topic}\nPolicy: {comp_res.get('status','WARN')} ({comp_res.get('score',0)}) | {total_sec:.1f}s | {mb:.1f} MB"
        ok_tg, tg_info, tg_meta = send_telegram_video_meta(out_mp4, caption=caption, env=env, width=1080, height=1920, duration=int(round(total_sec)))
        if not ok_tg:
            raise RuntimeError(f"telegram_upload_failed:{tg_info}")
        if tg_meta.get("file_id"):
            seo_pkg["tg_video_file_id"] = tg_meta["file_id"]
        if tg_meta.get("message_id"):
            seo_pkg["tg_video_msg_id"] = int(tg_meta["message_id"])

        if queue_id and str(comp_res.get("status") or "").upper() not in ("QA_FAILED", "BLOCK"):
            try:
                from brain.video_archive import archive_final_episode_to_vault
                _v_res = archive_final_episode_to_vault(
                    local_mp4=out_mp4, queue_id=queue_id, niche=niche, topic=topic,
                    duration_sec=total_sec, job_id=new_job_id, existing_seo=seo_pkg, env=env,
                )
                if _v_res.get("vault_video_file_id"):
                    seo_pkg["vault_video_file_id"] = _v_res["vault_video_file_id"]
                if _v_res.get("vault_video_msg_id"):
                    seo_pkg["vault_video_msg_id"] = int(_v_res["vault_video_msg_id"])
                if _v_res.get("vault_channel_id"):
                    seo_pkg["vault_channel_id"] = _v_res["vault_channel_id"]
            except Exception:
                pass

        if queue_id and env.get("TELEGRAM_BOT_TOKEN") and env.get("TELEGRAM_CHAT_ID"):
            try:
                import httpx as _hx
                _row_now = job_queue.get_job_row(queue_id, env=env) or {}
                _seo_now = _row_now.get("seo_json") if isinstance(_row_now.get("seo_json"), dict) else {}
                if not (_seo_now.get("review_notified_at") or _seo_now.get("tg_review_msg_id")):
                    _card = build_approval_card_payload(
                        queue_id,
                        title=str(seo_pkg.get("yt_title") or ""),
                        seo=seo_pkg,
                        runner="github_mini_agent",
                        job_id=new_job_id,
                        env=env,
                    )
                    _cr = _hx.post(
                        f"https://api.telegram.org/bot{env['TELEGRAM_BOT_TOKEN'].strip()}/sendMessage",
                        json={"chat_id": env["TELEGRAM_CHAT_ID"].strip(), "disable_web_page_preview": True, **_card},
                        timeout=15.0,
                    )
                    if _cr.status_code == 200 and (_cr.json() or {}).get("ok"):
                        seo_pkg["review_notified_at"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
                        _mid = int(((_cr.json().get("result") or {}).get("message_id") or 0))
                        if _mid:
                            seo_pkg["tg_review_msg_id"] = _mid
            except Exception:
                pass

        if queue_id:
            job_queue.finalize_job(
                queue_id, status=final_status, runner_used="github_mini_agent", job_id=new_job_id,
                mp4_size_mb=mb, duration_sec=total_sec, cover_frame_url=cover_url,
                seo_json=seo_pkg, compliance_status=str(comp_res.get("status") or "WARN"),
                compliance_json=comp_res, env=env,
            )
        return 0
    except Exception as exc:
        print(f"[GH-SURGICAL WARN] Unexpected error ({type(exc).__name__}: {str(exc)[:180]}) — falling back to full rebuild.", flush=True)
        return None
    finally:
        try:
            dl_zip.unlink(missing_ok=True)
        except Exception:
            pass
        try:
            if surg_dir.is_dir():
                shutil.rmtree(surg_dir, ignore_errors=True)
        except Exception:
            pass


def _render_studio_kit_and_mux(
    props_json_path: Path,
    wav_path: Path,
    out_mp4: Path,
    gl_backend: str = DEFAULT_GL_BACKEND,
) -> Tuple[bool, str]:
    raw_mp4 = out_mp4.with_name(out_mp4.stem + "_raw.mp4")
    cmd = [
        _npx_cmd(), "--no-install", "remotion", "render", "src/index.ts", "StudioKitEpisode",
        str(raw_mp4.resolve()),
        f"--props={props_json_path.resolve()}",
        "--codec=h264", "--pixel-format=yuv420p", "--crf=22", "--concurrency=1",
        f"--gl={gl_backend}",
    ]
    res = subprocess.run(cmd, cwd=str(REMOTION_DIR), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=1500)
    if res.returncode != 0 or not raw_mp4.is_file():
        return False, f"studio_kit_remotion_rc_{res.returncode}:{(res.stderr or res.stdout)[-400:]}"

    return _mux_video_and_audio(raw_mp4, wav_path, out_mp4)


def _build_episode_tsx_prompt(
    comp_name: str,
    slug: str,
    niche_world: str,
    title: str,
    hook_badge: str,
    beats: List[Dict[str, Any]],
    timings: Dict[str, Any],
    photos: List[Dict[str, Any]],
    recent_info: Dict[str, Any],
    *,
    fix_context: str = "",
    existing_tsx: str = "",
    edit_instructions: str = "",
) -> str:
    tok = NICHE_DESK_TOKENS.get(niche_world, NICHE_DESK_TOKENS["finance_policy"])
    last_ep = (recent_info.get("episodes") or [{}])[0]
    if existing_tsx and edit_instructions:
        fix_block = f"FIX ERRORS:\n{fix_context}\n" if fix_context else ""
        return f"""EDIT this existing Remotion 4.0.545 TSX file ONLY as requested below. Keep all exports (`{comp_name}`, `{comp_name.upper()}_TOTAL_FRAMES`) and untouched beats intact!
REQUESTED EDIT:
{edit_instructions}
{fix_block}
EXISTING Episode.tsx:
{existing_tsx[:12000]}

Return STRICT JSON ONLY: {{"tsx": "<complete updated TypeScript TSX>"}}"""

    beat_summary = json.dumps(
        [{"id": b.get("id"), "role": b.get("role"), "headline": b.get("headline"), "subline": b.get("subline"), "stat_value": b.get("stat_value"), "source_credit": b.get("source_credit")} for b in beats],
        ensure_ascii=False,
    )
    photo_list = json.dumps([p["static_path"] for p in photos])
    err_block = f"\n\nFIX THESE EXACT ERRORS:\n{fix_context}\n" if fix_context else ""

    return f"""Write a COMPLETE, compilable, visually dynamic Remotion 4.0.545 React TSX file for `engines/remotion_studio/src/episodes/{slug}/Episode.tsx`.

EXPORT CONTRACT:
- `export const {comp_name}: React.FC = () => ...`
- `export const {comp_name.upper()}_TOTAL_FRAMES = {int(timings.get('total_frames', 1350))};`
- `import timings from "./timings.json";` (`total_frames`, `fps`, `beats`, `captions: [{{text, startFrame, endFrame, start_frame, end_frame, words}}]`). Use `const t = timings as any;`.

SAFE BANDS (1080x1920 @ 30fps): Top 0..160px | Stage 176..1496px | Captions 1520..1780px.
NICHE WORLD `{niche_world}`: bg={tok['bg']}, card={tok['card']}, primary={tok['primary']}, accent={tok['accent']}, ink={tok['ink']}, mood="{tok['mood']}".
- Zero flat rounded SaaS cards, zero HTML tile grids, zero developer/QA labels on screen.
- Dark scrim (`rgba(10,12,16,0.72)`) behind small text on bright photos; open ALREADY ALIVE on frame 0-5.
- Avoid repeating last opening prop `{last_ep.get('opening_hook_prop', 'none')}`.

AVAILABLE REUSABLE IMPORTS:
- `ArchivalDeskSurface, RedPushpin, CorkboardString, TornPhotoPrint, InkAnnotation, TapeStripLabel, DeskStamp` from `../../components/EditorialDeskKit`
- `AnimatedFilmGrain, EditorialVignette` from `../../components/EditorialTextures`
- `RealGlobeArc` from `../../components/RealGlobeArc` (uses verified `india_official_outline.json`)
- `ThreePaymentCard3D, ThreeExtrudedBars3D, ThreeBullionStack3D` from `../../components/ThreeEditorialScenes`
- `ViralEffectsLayer` from `../../components/effects/ViralEffectsLayer`

PHOTOS IN `public/`: {photo_list} (load via `staticFile(...)`). If PHOTOS is empty (`[]`), build pure typography / ArchivalDeskSurface / InkAnnotation / TapeStripLabel / DeskStamp / RealGlobeArc / ThreeEditorialScenes beats — NEVER pass `""` to `<Img src={{staticFile(...)}} />`.
TITLE: {title} | BADGE: {hook_badge}
BEATS: {beat_summary}

Return STRICT JSON ONLY: {{"tsx": "<full raw TSX>"}}.{err_block}"""


def _generate_tsx(prompt: str, env: Dict[str, str]) -> str:
    tsx_data, _meta = call_agent_json(
        "agent_6_supervisor",
        'You are a senior Remotion 4 / TypeScript engineer. Return strictly JSON {"tsx": "..."}.',
        prompt,
        env=env,
        max_tokens=4096,
    )
    if isinstance(tsx_data, dict):
        code = str(tsx_data.get("tsx") or tsx_data.get("code") or "").strip()
        if ("export const " in code) and ('from "remotion"' in code or "from 'remotion'" in code):
            return code
    raise RuntimeError("tsx_gen_failed:empty_or_invalid_tsx")


def _build_safe_fallback_tsx(comp_name: str, niche_world: str, title: str, hook_badge: str, photos: List[Dict[str, Any]], total_frames: int) -> str:
    tok = NICHE_DESK_TOKENS.get(niche_world, NICHE_DESK_TOKENS["finance_policy"])
    photo_arr = json.dumps([p["static_path"] for p in photos])
    title_lit = json.dumps(str(title or "Episode Update"), ensure_ascii=False)
    badge_lit = json.dumps(str(hook_badge or "BRIEFING"), ensure_ascii=False)
    return f'''import React from "react";
import {{ AbsoluteFill, Img, Sequence, interpolate, staticFile, useCurrentFrame }} from "remotion";
import {{ ArchivalDeskSurface, DeskStamp, TapeStripLabel }} from "../../components/EditorialDeskKit";
import {{ AnimatedFilmGrain, EditorialVignette }} from "../../components/EditorialTextures";
import {{ LiveEditionBrand }} from "../../studio_kit/LiveEditionBrand";
import timings from "./timings.json";

export const {comp_name.upper()}_TOTAL_FRAMES = {int(total_frames)};
const PHOTOS: string[] = {photo_arr};
const EPISODE_TITLE = {title_lit};
const HOOK_BADGE = {badge_lit};

const BeatView: React.FC<{{ beat: any; idx: number }}> = ({{ beat, idx }}) => {{
  const frame = useCurrentFrame();
  const scale = interpolate(frame, [0, Math.max(12, beat.duration_frames || 90)], [1.02, 1.09], {{ extrapolateRight: "clamp" }});
  const photo = PHOTOS.length > 0 ? PHOTOS[idx % PHOTOS.length] : "";
  return (
    <AbsoluteFill style={{{{ paddingTop: 180, paddingBottom: 420, paddingLeft: 64, paddingRight: 64, justifyContent: "center" }}}}>
      {{photo ? (
        <div style={{{{ position: "absolute", top: 180, left: 48, right: 48, bottom: 430, borderRadius: 16, overflow: "hidden", boxShadow: "0 24px 60px rgba(0,0,0,0.55)" }}}}>
          <Img src={{staticFile(photo)}} style={{{{ width: "100%", height: "100%", objectFit: "cover", transform: `scale(${{scale}})` }}}} />
          <div style={{{{ position: "absolute", inset: 0, background: "linear-gradient(180deg, rgba(10,12,16,0.22) 0%, rgba(10,12,16,0.82) 100%)" }}}} />
        </div>
      ) : null}}
      <div style={{{{ position: "relative", zIndex: 10, padding: 36 }}}}>
        <TapeStripLabel text={{String(beat.source_credit || HOOK_BADGE).slice(0, 28)}} />
        <div style={{{{ marginTop: 22, fontFamily: "Anton, Impact, sans-serif", fontSize: 72, lineHeight: 1.04, color: "#FFFFFF", textShadow: "0 6px 24px rgba(0,0,0,0.85)" }}}}>
          {{String(beat.headline || EPISODE_TITLE)}}
        </div>
        {{beat.subline ? (
          <div style={{{{ marginTop: 18, fontFamily: "Poppins, sans-serif", fontSize: 34, fontWeight: 600, color: "{tok['accent']}", textShadow: "0 4px 16px rgba(0,0,0,0.9)" }}}}>
            {{String(beat.subline)}}
          </div>
        ) : null}}
        {{beat.stat_value ? (
          <div style={{{{ marginTop: 26, display: "inline-block" }}}}>
            <DeskStamp label={{String(beat.stat_value).slice(0, 20)}} color="{tok['primary']}" />
          </div>
        ) : null}}
      </div>
    </AbsoluteFill>
  );
}};

export const {comp_name}: React.FC = () => {{
  const frame = useCurrentFrame();
  const t = timings as any;
  const beats: any[] = Array.isArray(t.beats) ? t.beats : [];
  const caps: any[] = Array.isArray(t.captions) ? t.captions : [];
  const activeCap = caps.find((c) => {{
    const s = Number(c.startFrame ?? c.start_frame ?? 0);
    const e = Number(c.endFrame ?? c.end_frame ?? 0);
    return frame >= s && frame <= e;
  }});
  const prog = Math.min(100, Math.max(0, (frame / Math.max(1, Number(t.total_frames || {int(total_frames)}))) * 100));
  return (
    <ArchivalDeskSurface mood="{tok['mood']}">
      <div style={{{{ position: "absolute", top: 44, left: 48, right: 48, zIndex: 40, display: "flex", justifyContent: "space-between", alignItems: "center" }}}}>
        <div style={{{{ padding: "10px 22px", borderRadius: 999, background: "rgba(10,12,16,0.78)", color: "{tok['accent']}", fontFamily: "Consolas, monospace", fontSize: 22, fontWeight: 800, letterSpacing: 2 }}}}>
          {{HOOK_BADGE}}
        </div>
        <div style={{{{ width: 220, height: 8, borderRadius: 99, background: "rgba(255,255,255,0.22)", overflow: "hidden" }}}}>
          <div style={{{{ width: `${{prog}}%`, height: "100%", background: "{tok['accent']}" }}}} />
        </div>
      </div>
      {{beats.map((b, i) => (
        <Sequence key={{i}} from={{Math.max(0, Number(b.start_frame || 0))}} durationInFrames={{Math.max(12, Number(b.duration_frames || 90))}}>
          <BeatView beat={{b}} idx={{i}} />
        </Sequence>
      ))}}
      {{activeCap ? (
        <div style={{{{ position: "absolute", left: 48, right: 48, top: 1560, display: "flex", justifyContent: "center", zIndex: 50 }}}}>
          <div style={{{{ padding: "18px 34px", borderRadius: 20, background: "rgba(8,10,16,0.88)", border: "2px solid {tok['accent']}", color: "#FFFFFF", fontFamily: "Poppins, Noto Sans Devanagari, sans-serif", fontSize: 42, fontWeight: 800, textAlign: "center", maxWidth: 940, lineHeight: 1.25 }}}}>
            {{String(activeCap.text || "")}}
          </div>
        </div>
      ) : null}}
      <EditorialVignette strength={{0.24}} />
      <AnimatedFilmGrain opacity={{0.05}} isDark={{true}} />
      <LiveEditionBrand showOutro={{true}} outroDurationSec={{2.2}} />
    </ArchivalDeskSurface>
  );
}};
'''


def _run_tsc() -> Tuple[bool, str]:
    res = subprocess.run(
        [_npx_cmd(), "--no-install", "tsc", "--noEmit"],
        cwd=str(REMOTION_DIR),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=180,
    )
    return res.returncode == 0, ((res.stdout or "") + "\n" + (res.stderr or "")).strip()


def _register_temp_comp(root_backup: str, comp_name: str, slug: str, total_frames: int) -> None:
    imp = f'import {{ {comp_name}, {comp_name.upper()}_TOTAL_FRAMES }} from "./episodes/{slug}/Episode";\n'
    comp = (
        f'      <Composition\n'
        f'        id="{comp_name}"\n'
        f'        component={{{comp_name}}}\n'
        f'        durationInFrames={{{comp_name.upper()}_TOTAL_FRAMES || {int(total_frames)}}}\n'
        f'        fps={{30}}\n'
        f'        width={{1080}}\n'
        f'        height={{1920}}\n'
        f'      />\n'
    )
    txt = imp + root_backup
    if "</>" in txt:
        idx = txt.rfind("</>")
        txt = txt[:idx] + comp + txt[idx:]
    ROOT_TSX.write_text(txt, encoding="utf-8")


def _render_and_mux(comp_name: str, wav_path: Path, out_mp4: Path, gl_backend: str = DEFAULT_GL_BACKEND) -> Tuple[bool, str]:
    raw_mp4 = out_mp4.with_name(out_mp4.stem + "_raw.mp4")
    cmd = [
        _npx_cmd(), "--no-install", "remotion", "render", "src/index.ts", comp_name,
        str(raw_mp4.resolve()), "--codec=h264", "--pixel-format=yuv420p", "--crf=22", "--concurrency=1",
        f"--gl={gl_backend}",
    ]
    res = subprocess.run(cmd, cwd=str(REMOTION_DIR), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=1500)
    if res.returncode != 0 or not raw_mp4.is_file():
        return False, f"remotion_rc_{res.returncode}:{(res.stderr or res.stdout)[-400:]}"

    return _mux_video_and_audio(raw_mp4, wav_path, out_mp4)


def build_contact_sheets(frame_entries: List[Tuple[str, Path]], out_dir: Path, cols: int = 3) -> List[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    tile_w, tile_h, label_h, max_per_sheet = 360, 640, 36, 9
    sheets: List[Path] = []
    font = ImageFont.load_default()
    for s_idx in range(0, len(frame_entries), max_per_sheet):
        chunk = frame_entries[s_idx : s_idx + max_per_sheet]
        rows = (len(chunk) + cols - 1) // cols
        canvas = Image.new("RGB", (cols * tile_w, rows * (tile_h + label_h)), (14, 14, 18))
        draw = ImageDraw.Draw(canvas)
        for i, (label, fp) in enumerate(chunk):
            r_i, c_i = divmod(i, cols)
            x0, y0 = c_i * tile_w, r_i * (tile_h + label_h)
            try:
                with Image.open(fp) as im:
                    canvas.paste(im.convert("RGB").resize((tile_w, tile_h), Image.Resampling.LANCZOS), (x0, y0))
            except Exception:
                draw.rectangle([x0, y0, x0 + tile_w, y0 + tile_h], fill=(40, 12, 12))
            draw.rectangle([x0, y0 + tile_h, x0 + tile_w, y0 + tile_h + label_h], fill=(24, 24, 30))
            draw.text((x0 + 10, y0 + tile_h + 10), label[:36], fill=(250, 240, 210), font=font)
        sp = out_dir / f"qa_contact_sheet_{len(sheets)+1}.jpg"
        canvas.save(sp, "JPEG", quality=86)
        sheets.append(sp)
    return sheets


def _extract_qa_frames(mp4_path: Path, beat_timings: List[Dict[str, Any]], out_dir: Path, fps: int = 30) -> List[Tuple[str, Path]]:
    out_dir.mkdir(parents=True, exist_ok=True)
    entries: List[Tuple[str, Path]] = []
    idxs = list(range(len(beat_timings)))
    if len(idxs) > 6:
        step = len(idxs) / 6.0
        idxs = sorted({int(i * step) for i in range(6)})
    for idx in idxs:
        bt = beat_timings[idx]
        s_sec = float(bt.get("start_sec") or 0.0)
        e_sec = float(bt.get("end_sec") or (s_sec + 3.0))
        for tag, ts in (("s5", min(e_sec, s_sec + 5.0 / fps)), ("mid", (s_sec + e_sec) / 2.0)):
            fp = out_dir / f"qa_b{idx+1:02d}_{tag}.jpg"
            subprocess.run([_ffmpeg_cmd(), "-y", "-ss", f"{ts:.2f}", "-i", str(mp4_path), "-frames:v", "1", "-q:v", "3", str(fp)], capture_output=True, timeout=30)
            if fp.is_file():
                entries.append((f"B{idx+1:02d}_{tag} ({ts:.1f}s)", fp))
    return entries


def _vision_qa_contact_sheet(sheet_paths: List[Path], env: Dict[str, str]) -> Tuple[bool, str, str]:
    if not sheet_paths:
        return False, "VISION_QA_SKIPPED:no_frames", ""
    raw_keys = [k.strip() for k in (env.get("GEMINI_API_KEYS") or "").split(",") if k.strip()]  # [PATCH] vqa_retry
    primary_k = (env.get("GEMINI_API_KEY") or "").strip()
    if primary_k and primary_k not in raw_keys:
        raw_keys.insert(0, primary_k)
    keys = raw_keys[:3]
    if not keys:
        return False, "VISION_QA_SKIPPED:no_gemini_key", ""
    parts: List[Dict[str, Any]] = [
        {"text": 'Inspect these 9:16 contact sheets (Bxx_s5 and Bxx_mid). Report ONLY real defects: full blank/black frame, empty/blank black or solid-colored photo/media box inside a newspaper or card layout, overlapping or clipped text, unreadable contrast, or broken/missing image. Return JSON: {"ok":true/false,"defects":[],"fix_instruction":""}.'}
    ]
    for sp in sheet_paths[:2]:
        parts.append({"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(sp.read_bytes()).decode("ascii")}})
    import time as _time
    r = None
    last_err = "unknown"
    try:
        for _model in ("gemini-3.5-flash-lite", "gemini-flash-lite-latest"):
            for _attempt in range(2):
                for _k in keys:
                    try:
                        _resp = httpx.post(
                            f"https://generativelanguage.googleapis.com/v1beta/models/{_model}:generateContent?key={_k}",
                            json={"contents": [{"parts": parts}], "generationConfig": {"temperature": 0.1, "responseMimeType": "application/json", "maxOutputTokens": 600}},
                            timeout=30.0,
                        )
                        if _resp.status_code == 200:
                            r = _resp
                            break
                        last_err = f"HTTP_{_resp.status_code}"
                        if _resp.status_code == 400:
                            break
                    except Exception as _req_exc:
                        last_err = type(_req_exc).__name__
                if r is not None:
                    break
                _time.sleep(2.0)
            if r is not None:
                break
        if r is None:
            return False, f"VISION_QA_SKIPPED:{last_err}", ""
        txt = "".join(p.get("text", "") for p in ((r.json().get("candidates") or [{}])[0].get("content", {}).get("parts") or []))
        parsed = json.loads(txt)
        if not isinstance(parsed, dict):
            return False, "VISION_QA_SKIPPED:non_dict_json", ""
        if parsed.get("ok") is True:
            return True, "VISION_QA_PASS", ""
        if parsed.get("ok") is False:
            defects = "; ".join(str(x) for x in (parsed.get("defects") or [])[:4]) or "unspecified_defect"
            return True, f"VISION_QA_DEFECTS:{defects}", str(parsed.get("fix_instruction") or defects).strip()
        return False, "VISION_QA_SKIPPED:missing_ok_bool", ""
    except Exception as exc:
        return False, f"VISION_QA_SKIPPED:{type(exc).__name__}", ""


def _verify_rendered_mp4_integrity(mp4_path: Path) -> Tuple[bool, str]:
    """Fail-closed ffprobe integrity check before Vision QA / upload."""
    if not mp4_path.is_file():
        return False, "mp4_missing"
    size_bytes = mp4_path.stat().st_size
    if size_bytes < 500 * 1024:
        return False, f"mp4_too_small_{size_bytes // 1024}KB"
    try:
        r = subprocess.run(
            [
                _ffprobe_cmd(), "-v", "error",
                "-show_entries", "stream=codec_type,width,height:format=duration",
                "-of", "json", str(mp4_path),
            ],
            capture_output=True, text=True, timeout=30,
        )
        if r.returncode != 0 or not r.stdout.strip():
            return False, f"ffprobe_failed_rc_{r.returncode}"
        info = json.loads(r.stdout)
        streams = info.get("streams") or []
        v_streams = [s for s in streams if str(s.get("codec_type") or "").lower() == "video"]
        a_streams = [s for s in streams if str(s.get("codec_type") or "").lower() == "audio"]
        if not v_streams:
            return False, "missing_video_stream"
        if not a_streams:
            return False, "missing_audio_stream"
        w = int(v_streams[0].get("width") or 0)
        h = int(v_streams[0].get("height") or 0)
        if (w, h) != (1080, 1920):
            return False, f"invalid_dimensions_{w}x{h}"
        dur = float((info.get("format") or {}).get("duration") or 0.0)
        if dur < 10.0:
            return False, f"duration_too_short_{dur:.2f}s"
        return True, f"1080x1920 · {dur:.1f}s · Audio OK"
    except Exception as exc:
        return False, f"ffprobe_exception_{type(exc).__name__}"


def _should_block_on_vision_qa(
    vision_ran: bool,
    vision_status: str,
    *,
    deadline_fallback: bool = False,
) -> Tuple[bool, str]:
    """Fail-closed Vision QA decision helper (blocks defects and unverified/skipped API errors)."""
    st = str(vision_status or "").strip()
    if vision_ran and st.startswith("VISION_QA_DEFECTS"):
        return True, f"vision_qa_failed:{st[:360]}"
    if not vision_ran or st.startswith("VISION_QA_SKIPPED"):
        return True, f"vision_qa_unverified:{st[:320] or 'skipped'}"
    if deadline_fallback and not st.startswith("VISION_QA_PASS"):
        return True, f"vision_qa_unverified:{st[:320]}"
    return False, ""


def _send_blocked_video_alert(
    queue_id: Optional[int],
    topic: str,
    headline: str,
    detail: str,
    env: Dict[str, str],
) -> None:
    tok = str(env.get("TELEGRAM_BOT_TOKEN") or "").strip()
    cid = str(env.get("TELEGRAM_CHAT_ID") or "").strip()
    alert_txt = (
        f"🚨 [GH FALLBACK] {headline} — #{queue_id or 'dispatch'}\n"
        f"Topic: {topic}\n"
        f"{detail[:500]}\n"
        "Broken/unverified video blocked — Approve & Auto-Post card nahi bheja gaya."
    )
    if tok and cid and queue_id:
        try:
            httpx.post(
                f"https://api.telegram.org/bot{tok}/sendMessage",
                json={
                    "chat_id": cid,
                    "text": alert_txt,
                    "disable_web_page_preview": True,
                    "reply_markup": {
                        "inline_keyboard": [[
                            {"text": "🖥️ Send to Local 3D", "callback_data": f"eq_wait_local:{queue_id}"},
                            {"text": "❌ Reject", "callback_data": f"eq_reject:{queue_id}"},
                        ]]
                    },
                },
                timeout=15.0,
            )
            return
        except Exception:
            pass
    send_telegram_alert(alert_txt, env=env)


def run_dry_run(env: Dict[str, str]) -> int:
    print("[GH-FALLBACK DRY-RUN — Phase 3A]")
    key_names = [
        "GEMINI_API_KEY", "GEMINI_API_KEYS", "GROQ_API_KEY", "OPENROUTER_API_KEY",
        "CLOUDFLARE_ACCOUNT_ID", "CLOUDFLARE_API_TOKEN", "TAVILY_API_KEY",
        "SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY", "TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID",
    ]
    print(f"  env_present    : {', '.join(k for k in key_names if env.get(k)) or '(none)'}")
    print(f"  env_missing    : {', '.join(k for k in key_names if not env.get(k)) or '(none)'}")
    print(f"  gl_backend     : {DEFAULT_GL_BACKEND} (Remotion 4.0.545 verified)")
    print(f"  root_tsx       : {'OK' if ROOT_TSX.is_file() else 'MISSING'}")
    print(f"  ffmpeg / npx   : {'OK' if shutil.which('ffmpeg') else 'MISSING'} / {'OK' if shutil.which(_npx_cmd()) else 'MISSING'}")
    print(f"  devanagari_ok  : {_validate_pure_devanagari('नमस्ते भारत टेस्ट')} | bad={_validate_pure_devanagari('hello 2026')}")

    # Verify SEO packager + compliance agent + cleanup dry-run
    c_test = compliance_agent.evaluate_compliance(
        "RBI Pilot Update 2026",
        [{"id": 1, "headline": "RBI Pilot", "caption_text": "आरबीआई रिपोर्ट के अनुसार पायलट बढ़ा।", "source_credit": "RBI"}],
        sources=[{"url": "https://www.rbi.org.in", "source": "RBI"}],
        use_llm=False,
    )
    seo_test = seo_packager.build_seo_package("RBI Pilot Update 2026", "finance_policy", [{"headline": "RBI Pilot"}], sources_txt="- RBI: https://www.rbi.org.in", compliance_result=c_test, use_llm=False)
    clean_prev = seo_packager.cleanup_old_assets(keep_latest=3, dry_run=True)
    print(f"  compliance_chk : status={c_test['status']} score={c_test['score']} synth_flag={c_test['requires_synthetic_disclosure']}")
    print(f"  seo_packager   : title_len={len(seo_test['yt_title'])} yt_tags={len(seo_test['yt_hashtags'])} ig_tags={len(seo_test['ig_hashtags'])}")
    print(f"  cleanup_dryrun : would_prune_dirs={len(clean_prev['removed_dirs'])} files={len(clean_prev['removed_files'])}")

    tmp_dir = ROOT_DIR / "scratch" / "_gh_dryrun_test"
    shutil.rmtree(tmp_dir, ignore_errors=True)
    tmp_dir.mkdir(parents=True, exist_ok=True)
    dummies = []
    for i, col in enumerate(((25, 65, 95), (90, 45, 30)), 1):
        fp = tmp_dir / f"d_{i}.jpg"
        Image.new("RGB", (540, 960), col).save(fp, "JPEG")
        dummies.append((f"B0{i}_mid (DRY)", fp))
    sheets = build_contact_sheets(dummies, tmp_dir)
    ok_sheet = len(sheets) == 1 and sheets[0].is_file() and sheets[0].stat().st_size > 2000
    print(f"  contact_sheet  : {'OK' if ok_sheet else 'FAIL'}")
    shutil.rmtree(tmp_dir, ignore_errors=True)

    fc = shutil.which("fc-list")
    print(f"  hindi_fonts    : {('OK' if subprocess.run([fc, ':lang=hi'], capture_output=True, text=True).stdout.strip() else 'MISSING') if fc else 'skip fc-list (not Linux)'}")
    return 0 if (ROOT_TSX.is_file() and ok_sheet and c_test["status"] == "PASS") else 1


def _parse_defect_beat_indices(vision_status: str, fix_inst: str, beats: List[Dict[str, Any]]) -> List[int]:
    """Extract 1-based defective beat indices from Vision QA output (e.g. 'B07_mid: empty media box')."""
    n = len(beats)
    if not n:
        return []
    blob = f"{vision_status} {fix_inst}"
    found = sorted({int(m.group(1)) for m in re.finditer(r"\bB0*(\d{1,2})(?=\b|_)", blob, re.I) if 1 <= int(m.group(1)) <= n})
    if not found and re.search(r"\b(blank|empty|black|missing|media\s*box|broken|overlap|clipped)\b", blob, re.I):
        for i, b in enumerate(beats, 1):
            if str(b.get("template") or "") in ("HeroPoster", "NewspaperBroadsheet", "NewspaperQuote", "CounterSkyline", "OutroCard", "VideoClipBeat"):
                if not b.get("photo") and not b.get("video_src"):
                    found.append(i)
    return found


def _repair_studio_kit_defective_beats(
    sk_props: Dict[str, Any],
    defect_indices: List[int],
    vision_status: str,
    fix_inst: str,
    *,
    photos: List[Dict[str, Any]],
    harvest: Dict[str, Any],
    extra_pools: List[Any],
    ep_pub_dir: Path,
    topic: str,
    niche: str,
    niche_world: str,
    env: Dict[str, str],
) -> Tuple[bool, List[int]]:
    """Perform 1 surgical repair pass on defective StudioKit beat(s) (attach fresh unused photo or switch to HeroPoster/NewspaperBroadsheet)."""
    beats = sk_props.get("beats") if isinstance(sk_props.get("beats"), list) else []
    if not beats or not defect_indices:
        return False, []
    blob_low = f"{vision_status} {fix_inst}".lower()
    is_media_issue = bool(re.search(r"\b(blank|empty|black|media\s*box|missing|broken|photo|image)\b", blob_low))
    used_paths = {str(b.get("photo") or "") for b in beats if b.get("photo")} | {
        str(b.get("secondary_photo") or "") for b in beats if b.get("secondary_photo")
    }
    used_names = {Path(p).name.lower() for p in used_paths if p}

    # Gather unused photos from existing pool first, then attempt a fresh fetch into qafix/
    unused_pool: List[Dict[str, Any]] = [
        p for p in photos
        if str(p.get("static_path") or "") not in used_paths
        and str(p.get("filename") or "").lower() not in used_names
    ]
    if is_media_issue and len(unused_pool) < len(defect_indices):
        fresh = _download_verified_photos(
            harvest, ep_pub_dir / "qafix", max_photos=max(2, len(defect_indices) + 1),
            extra_pools=extra_pools, topic=topic, niche=niche, env=env, vision_qa=True,
        )
        for p in fresh:
            sp = str(p.get("static_path") or "")
            fn = str(p.get("filename") or "").lower()
            if sp and sp not in used_paths and fn not in used_names:
                unused_pool.append(p)
        if not unused_pool:
            ai_imgs = _generate_cf_editorial_images(topic, niche_world, ep_pub_dir / "qafix", max_gen=1, env=env)
            unused_pool.extend(ai_imgs)

    repaired: List[int] = []
    for bi in defect_indices:
        if not (1 <= bi <= len(beats)):
            continue
        b = beats[bi - 1]
        prev_tpl = str(b.get("template") or "")
        # Clear potentially broken video clip first
        if is_media_issue:
            b["video_src"] = ""
            b["clip_credit"] = ""
        # Assign an unused photo if available
        if unused_pool:
            pick = unused_pool.pop(0)
            sp = str(pick.get("static_path") or "")
            if sp and sp not in used_paths:
                b["photo"] = sp
                b["photo_credit"] = str(pick.get("source") or "ARCHIVE")[:24]
                b["object_position"] = str(pick.get("object_position") or "50% 35%")
                used_paths.add(sp)
                used_names.add(Path(sp).name.lower())
        else:
            # No unused photo available -> clear stale/broken media path so zero blank box renders
            if is_media_issue:
                b["photo"] = ""
                b["secondary_photo"] = ""
        # Switch defective beat to full-bleed HeroPoster or NewspaperBroadsheet with its existing text
        target_tpl = "NewspaperBroadsheet" if prev_tpl == "HeroPoster" else "HeroPoster"
        b["template"] = target_tpl
        b["theme"] = "cream" if target_tpl == "NewspaperBroadsheet" else "dark"
        if target_tpl == "NewspaperBroadsheet":
            b["masthead"] = LOCKED_MASTHEAD
        b["show_annotations"] = False
        b["headline"] = _dedupe_repeated_phrases(str(b.get("headline") or topic))[:48]
        b["subline"] = _dedupe_repeated_phrases(str(b.get("subline") or ""))[:88]
        repaired.append(bi)
    return bool(repaired), repaired


def execute_fallback_job(args: argparse.Namespace, env: Dict[str, str]) -> int:
    wid = f"gh:{socket.gethostname()}:{os.getpid()}"
    job: Optional[Dict[str, Any]] = None
    queue_id: Optional[int] = None
    explicit_dispatch = bool(getattr(args, "explicit_dispatch", False))
    deadline_fallback = bool(getattr(args, "deadline_fallback", False))
    render_policy = job_queue.get_render_policy(env=env)
    github_only = bool(getattr(args, "github_only", False)) or (
        not explicit_dispatch and not deadline_fallback and render_policy == "local_only_default"
    )

    def _check_deadline_claim_allowed(qid_val: int) -> Tuple[bool, str]:
        row_c = job_queue.get_job_row(qid_val, env=env)
        if not row_c:
            return False, "job_not_found"
        if str(row_c.get("status") or "").strip().lower() != "pending":
            return False, f"status_not_pending:{row_c.get('status')}"
        if deadline_fallback:
            raw_alerts = job_queue.get_setting(job_queue.OFFLINE_ALERT_KEY, {}, env=env)
            norm_alerts, _ = job_queue.normalize_offline_alert_state(raw_alerts)
            ent = (norm_alerts.get("jobs") or {}).get(str(qid_val)) or {}
            if str(ent.get("user_response") or "").strip().lower() == "wait_local":
                return False, "user_selected_wait_local"
            return True, "deadline_fallback_allowed"
        if str(row_c.get("runner_preference") or "").strip().lower() == "local":
            return False, "runner_preference_local_locked"
        return True, "ok"

    if args.topic:
        topic = args.topic.strip()
        niche = (args.niche or "breaking_news").strip()
        job_type = "create"
        target_job_id = ""
        edit_instructions = ""
        if args.queue_id:
            allowed, why = _check_deadline_claim_allowed(int(args.queue_id))
            if not allowed:
                print(f"[GH-FALLBACK] Refusing queue_id={args.queue_id}: {why}.", flush=True)
                return 0
            job = job_queue.claim_next_job(
                "gh", wid, target_queue_id=args.queue_id, github_only=False,
                allow_local_override=deadline_fallback, env=env,
            )
            if not job:
                print(f"[GH-FALLBACK] queue_id={args.queue_id} not claimable (already claimed/done/local or paused) — exiting cleanly.", flush=True)
                return 0
            queue_id = int(job["id"])
            job_type = str(job.get("job_type") or "create")
            target_job_id = str(job.get("target_job_id") or "")
            edit_instructions = str(job.get("edit_instructions") or "")
    else:
        job_queue.release_stale_claims(stale_minutes=40, env=env)
        target_qid = args.queue_id if args.queue_id > 0 else None
        if target_qid:
            allowed, why = _check_deadline_claim_allowed(int(target_qid))
            if not allowed:
                print(f"[GH-FALLBACK] Refusing queue_id={target_qid}: {why}.", flush=True)
                return 0
        elif deadline_fallback:
            print("[GH-FALLBACK] Refusing --deadline-fallback without explicit --queue-id.", flush=True)
            return 0
        claim_gh_only = github_only and not ((explicit_dispatch or deadline_fallback) and target_qid)
        job = job_queue.claim_next_job(
            "gh", wid, target_queue_id=target_qid, github_only=claim_gh_only,
            allow_local_override=(deadline_fallback and bool(target_qid)), env=env,
        )
        if not job:
            print(f"[GH-FALLBACK] No claimable pending jobs (policy={render_policy}, github_only={claim_gh_only}, deadline_fallback={deadline_fallback}) — exiting cleanly.", flush=True)
            return 0
        queue_id = int(job["id"])
        topic = str(job.get("topic") or "").strip()
        niche = str(job.get("niche") or "breaking_news").strip()
        job_type = str(job.get("job_type") or "create")
        target_job_id = str(job.get("target_job_id") or "")
        edit_instructions = str(job.get("edit_instructions") or "")

    # [PATCH] handoff_3d_or_auto_edits_to_local
    if queue_id and job_type == "edit_episode":
        import re as _re
        _rp = str((job or {}).get("runner_preference") or "auto").lower()
        _needs_3d = bool(_re.search(r"\b(three\.?js|webgl|3d|blender|r3f|geometry)\b", edit_instructions, _re.I))
        if (_rp != "github" and not deadline_fallback) or _needs_3d:
            print(f"[GH-FALLBACK] Releasing edit_episode #{queue_id} to local runner (pref={_rp}, needs_3d={_needs_3d}).", flush=True)
            _sb_u = (env.get("SUPABASE_URL") or os.environ.get("SUPABASE_URL") or "").strip().rstrip("/")
            _sb_k = (env.get("SUPABASE_SERVICE_ROLE_KEY") or env.get("SUPABASE_KEY") or os.environ.get("SUPABASE_SERVICE_ROLE_KEY") or "").strip()
            if _sb_u and _sb_k:
                try:
                    import httpx as _hx
                    _hx.patch(
                        f"{_sb_u}/rest/v1/episode_queue?id=eq.{queue_id}",
                        headers={"apikey": _sb_k, "Authorization": f"Bearer {_sb_k}", "Content-Type": "application/json"},
                        json={"status": "pending", "runner_preference": "local", "claimed_by": None},
                        timeout=15.0,
                    )
                except Exception as _re_exc:
                    print(f"[GH-FALLBACK WARN] Could not release #{queue_id}: {_re_exc}", flush=True)
            return 0

    approval_mode = job_queue.get_approval_mode(env=env)
    final_status = "approved" if approval_mode == "auto_publish" else "awaiting_approval"
    niche_world = NICHE_WORLD_MAP.get(niche, "breaking_disaster")
    slug, comp_name = _slug_comp(target_job_id or topic)
    hb = _Heartbeat(queue_id) if queue_id else None
    if hb:
        hb.start()

    root_backup = ROOT_TSX.read_text(encoding="utf-8") if ROOT_TSX.is_file() else ""
    ep_src_dir = EPISODES_SRC_DIR / slug
    ep_pub_dir = EPISODES_PUB_DIR / slug
    matched_vault_pack: Optional[Dict[str, Any]] = None
    temp_clips_staged: List[Dict[str, Any]] = []
    try:
        send_telegram_alert(f"[GH FALLBACK] Started #{queue_id or 'dispatch'} ({job_type})\nTopic: {topic}\nWorld: {niche_world}", env=env)

        # [PATCH] Patch 6B: Fast-path single-beat surgical edit (keeps original audio & untouched beats)
        if job_type == "edit_episode" and target_job_id and edit_instructions:
            _surg_rc = _try_surgical_studio_kit_edit(
                queue_id=queue_id, target_job_id=target_job_id, edit_instructions=edit_instructions,
                topic=topic, niche=niche, niche_world=niche_world, slug=slug,
                final_status=final_status, env=env,
            )
            if _surg_rc == 0:
                return 0

        # 0. Check structured Telegram Vault Packs FIRST (fail-soft if missing/empty)
        photos: List[Dict[str, Any]] = []
        clips: List[Dict[str, Any]] = []
        try:
            from brain.vault_client import download_pack_media, fetch_matching_vault_pack
            matched_vault_pack = fetch_matching_vault_pack(topic, niche=niche, env=env)
            if matched_vault_pack:
                vm = download_pack_media(matched_vault_pack, ep_pub_dir, env=env)
                photos.extend(vm.get("photos") or [])
                clips.extend(vm.get("clips") or [])
                print(f"[GH-FALLBACK] Vault pack hit {matched_vault_pack.get('pack_code')}: photos={len(photos)} clips={len(clips)}", flush=True)
        except Exception as v_exc:
            print(f"[GH-FALLBACK WARN] Vault client skipped: {type(v_exc).__name__}", flush=True)

        # 1. Research (5 disjoint agents)
        emit_event(queue_id, "research", 10, f"Running 5-agent disjoint research for: {topic[:70]}", env=env)
        bundle = run_boardroom_session(topic, niche=niche, verify_media_downloads=False, research_only=True)
        if not isinstance(bundle, dict):
            raise RuntimeError(f"boardroom_unexpected_return:{type(bundle).__name__}")
        job_id = str(bundle.get("job_id") or f"ed_gh_{slug}")
        job_dir = BOARDROOM_OUT / job_id
        job_dir.mkdir(parents=True, exist_ok=True)
        harvest_path = job_dir / "shared_harvest.json"
        raw_harvest = json.loads(harvest_path.read_text(encoding="utf-8")) if harvest_path.is_file() else {}
        harvest = raw_harvest if isinstance(raw_harvest, dict) else {}
        winner_path = job_dir / "winner_bundle.json"
        winner_json = json.loads(winner_path.read_text(encoding="utf-8")) if winner_path.is_file() else {}
        extra_pools: List[Any] = []
        if isinstance(winner_json, dict) and winner_json.get("photos_pool"):
            extra_pools.append(winner_json["photos_pool"])
        for rep in (bundle.get("agents") or []):
            if isinstance(rep, dict):
                extra_pools.append(rep.get("raw_scraped_photos"))
                prop_obj = rep.get("proposal") or {}
                if isinstance(prop_obj, dict):
                    extra_pools.append(prop_obj.get("selected_photos"))

        if len(photos) < 6:
            live_photos = _download_verified_photos(
                harvest, ep_pub_dir, max_photos=max(6, 12 - len(photos)), extra_pools=extra_pools,
                topic=topic, niche=niche, env=env, vision_qa=True,
            )
            photos.extend(live_photos)
        # Optional Cloudflare Workers AI 9:16 editorial visual fallback (1-2 images when verified photos < 4)
        if len(photos) < 4:
            cf_photos = _generate_cf_editorial_images(
                topic, niche_world, ep_pub_dir, max_gen=min(2, 4 - len(photos)), env=env,
            )
            photos.extend(cf_photos)
        verified_corpus = _build_verified_corpus(harvest, bundle)
        verified_social_posts = _extract_verified_social_posts(harvest, bundle)
        print(f"[GH-FALLBACK] Verified corpus chars={len(verified_corpus)} social_posts={len(verified_social_posts)}", flush=True)
        if len(clips) < 2:
            temp_clips_staged = _download_verified_clips(
                harvest, ep_pub_dir, max_clips=max(1, 4 - len(clips)), extra_pools=extra_pools,
                topic=topic, niche=niche, env=env,
            )
            clips.extend(temp_clips_staged)
        sfx_paths = _stage_sfx_assets(ep_pub_dir)
        bgm_src = _stage_bgm_asset(ep_pub_dir, niche_world)
        print(f"[GH-FALLBACK] Media staged: unique_photos={len(photos)} clips={len(clips)} sfx={len(sfx_paths)} bgm={bool(bgm_src)}", flush=True)
        script_data = _generate_hindi_script_json(
            topic, niche_world, bundle, env, harvest=harvest,
            edit_instructions=edit_instructions if job_type == "edit_episode" else "",
        )
        beats = script_data["beats"]

        # 2. Policy & Compliance Gate (+ 1 automatic rewrite if BLOCK)
        emit_event(queue_id, "policy_check", 26, "Running copyright, originality, defamation & safety gate", job_id=job_id, env=env)
        comp_res = compliance_agent.evaluate_compliance(
            topic, beats, sources=photos, bgm_source="local_generated_bgm",
            niche_world=niche_world, uses_ai_tts=True, uses_ai_visuals=False, use_llm=True, env=env,
        )
        if comp_res["status"] == "BLOCK":
            emit_event(queue_id, "policy_check", 30, f"Policy BLOCK ({comp_res['score']}) — attempting 1 rewrite", job_id=job_id, env=env)
            rewritten = compliance_agent.rewrite_script_for_compliance(topic, beats, comp_res, env=env)
            if rewritten:
                beats = _scrub_devanagari(rewritten)
                comp_res = compliance_agent.evaluate_compliance(
                    topic, beats, sources=photos, bgm_source="local_generated_bgm",
                    niche_world=niche_world, uses_ai_tts=True, uses_ai_visuals=False, use_llm=True, env=env,
                )
        (job_dir / "compliance.json").write_text(json.dumps(comp_res, indent=2, ensure_ascii=False), encoding="utf-8")
        if comp_res["status"] == "BLOCK":
            reason = f"compliance_BLOCK:{comp_res['fix_instructions'][:300]}"
            if queue_id:
                job_queue.mark_failed(queue_id, reason, release_to_pending=False, compliance_status="BLOCK", compliance_json=comp_res, env=env)
            send_telegram_alert(f"[GH FALLBACK] BLOCKED by Compliance Agent (#{queue_id or 'dispatch'})\nTopic: {topic}\n{comp_res['fix_instructions'][:400]}", env=env)
            return 1

        # 3. Pure 1.00x Puck Audio (<= 58.0s)
        emit_event(queue_id, "audio", 40, "Synthesizing 1.00x pure Devanagari Puck audio", job_id=job_id, env=env)
        audio_dir = job_dir / "_gh_audio"
        beats = _normalize_beats_for_tts(beats)
        voice_res = synthesize_v2_audio({"beats": beats}, audio_dir, fps=30, pace=1.0, voice_name=(str((env or {}).get("GEMINI_TTS_VOICE") or "Puck").strip() or "Puck"))
        total_sec = float(voice_res.get("duration_sec") or 0.0)
        if total_sec > HARD_MAX_SEC:
            beats = _normalize_beats_for_tts(beats[:9])
            voice_res = synthesize_v2_audio({"beats": beats}, audio_dir, fps=30, pace=1.0, voice_name=(str((env or {}).get("GEMINI_TTS_VOICE") or "Puck").strip() or "Puck"))
            total_sec = float(voice_res.get("duration_sec") or 0.0)

        wav_path = Path(voice_res["master_audio_path"])
        vo_chk = _assert_audible_audio(wav_path, "narration_wav", min_mean_db=-42.0, min_duration_sec=3.0)
        print(f"[GH-FALLBACK] Voiceover WAV verified: dur={vo_chk['duration_sec']}s mean={vo_chk['mean_db']}dB max={vo_chk['max_db']}dB", flush=True)
        beat_timings = voice_res.get("beat_timings") or []
        captions = []
        for seg in (voice_res.get("captions") or []):
            raw_words = seg.get("words") or []
            norm_words = [
                {
                    "text": str(w.get("text") or w.get("word") or ""),
                    "startFrame": int(w.get("startFrame", w.get("start_frame", 0))),
                    "endFrame": int(w.get("endFrame", w.get("end_frame", 0))),
                }
                for w in raw_words
                if isinstance(w, dict)
            ]
            sf = int(seg.get("startFrame", seg.get("start_frame", 0)))
            ef = int(seg.get("endFrame", seg.get("end_frame", sf + 12)))
            txt = str(seg.get("text") or " ".join(w["text"] for w in norm_words)).strip()
            captions.append({"text": txt, "startFrame": sf, "endFrame": ef, "start_frame": sf, "end_frame": ef, "words": norm_words})
        total_frames = int(voice_res.get("total_frames") or round(total_sec * 30))

        merged_beats = []
        for i, b in enumerate(beats):
            bt = beat_timings[i] if i < len(beat_timings) else {}
            sf = int(bt["start_frame"]) if bt.get("start_frame") is not None else i * 90
            ef = int(bt["end_frame"]) if bt.get("end_frame") is not None else (sf + 90)
            s_sec = float(bt["start_sec"]) if bt.get("start_sec") is not None else sf / 30.0
            e_sec = float(bt["end_sec"]) if bt.get("end_sec") is not None else ef / 30.0
            merged_beats.append({**b, "start_frame": sf, "end_frame": ef, "duration_frames": max(12, ef - sf), "start_sec": s_sec, "end_sec": e_sec})

        timings_payload = {"total_frames": total_frames, "total_duration_sec": total_sec, "fps": 30, "beats": merged_beats, "captions": captions}
        ep_src_dir.mkdir(parents=True, exist_ok=True)
        (ep_src_dir / "timings.json").write_text(json.dumps(timings_payload, indent=2, ensure_ascii=False), encoding="utf-8")
        (job_dir / "timings.json").write_text(json.dumps(timings_payload, indent=2, ensure_ascii=False), encoding="utf-8")

        # 4. StudioKit JSON Storyboard -> StudioKitEpisode (legacy generic TSX fallback ONLY if JSON validation fails)
        emit_event(queue_id, "coding_tsx", 52, "Building StudioKit multi-template storyboard JSON", job_id=job_id, env=env)
        recent_info = _load_recent_styles()
        title = str(script_data.get("title") or topic)[:48]
        hook_badge = str(script_data.get("hook_badge") or niche_world.replace("_", " ").upper())[:28]
        tsx_path = ep_src_dir / "Episode.tsx"
        used_fallback = False
        render_mode = "studio_kit"
        templates_used: List[str] = []
        sk_props_path = job_dir / "studio_kit_props.json"
        out_mp4 = job_dir / f"{job_id}_gh_fallback_1080p.mp4"

        sk_props: Optional[Dict[str, Any]] = None
        if True:  # [PATCH] studio_kit_for_2d_edits
            try:
                _sb_topic = f"{topic}\n[EDIT INSTRUCTIONS: {edit_instructions[:600]}]" if (job_type == "edit_episode" and edit_instructions) else topic
                raw_sb = _generate_studio_kit_storyboard(
                    _sb_topic, niche_world, title, hook_badge, merged_beats, photos, env,
                    verified_social_posts=verified_social_posts,
                )
                sk_props = _validate_and_repair_studio_kit_props(
                    raw_sb, merged_beats, photos, niche_world, title, hook_badge, total_frames, captions, sfx_paths,
                    clips=clips, bgm_src=bgm_src, render_mode="cloud_2d",
                    verified_social_posts=verified_social_posts,
                    verified_corpus=verified_corpus,
                )
                templates_used = [b["template"] for b in sk_props["beats"]]
                sk_props_path.write_text(json.dumps(sk_props, indent=2, ensure_ascii=False), encoding="utf-8")
                distinct_cnt = len(set(templates_used))
                print(f"[GH-FALLBACK] StudioKit validated: {len(templates_used)} beats, {distinct_cnt} distinct -> {templates_used}", flush=True)
            except Exception as sk_exc:
                print(f"[GH-FALLBACK WARN] StudioKit storyboard validation failed ({sk_exc}) -> falling back to legacy TSX renderer", flush=True)
                emit_event(queue_id, "coding_tsx", 55, f"StudioKit validation failed: {str(sk_exc)[:180]}", job_id=job_id, env=env)  # [PATCH] log_sk_fail
                sk_props = None

        if sk_props is not None:
            emit_event(queue_id, "rendering", 68, f"Rendering StudioKitEpisode cloud_2d 1080x1920 (--gl={DEFAULT_GL_BACKEND})", job_id=job_id, env=env)
            ok_ren, ren_info = _render_studio_kit_and_mux(sk_props_path, wav_path, out_mp4)
            if not ok_ren:
                raise RuntimeError(ren_info)
            if matched_vault_pack:
                try:
                    from brain.vault_client import mark_vault_pack_status
                    mark_vault_pack_status(matched_vault_pack.get("id") or matched_vault_pack.get("pack_code"), "used", env=env)
                except Exception:
                    pass
        else:
            render_mode = "legacy_fallback_tsx"
            existing_tsx = tsx_path.read_text(encoding="utf-8") if (job_type == "edit_episode" and tsx_path.is_file()) else ""
            fix_ctx = ""
            for attempt in range(1, MAX_TSC_RETRIES + 2):
                try:
                    tsx_code = _generate_tsx(
                        _build_episode_tsx_prompt(
                            comp_name, slug, niche_world, title, hook_badge, merged_beats, timings_payload, photos, recent_info,
                            fix_context=fix_ctx, existing_tsx=existing_tsx, edit_instructions=edit_instructions,
                        ),
                        env,
                    )
                except Exception as exc:
                    print(f"[GH-FALLBACK] LLM TSX attempt {attempt} failed: {exc}", flush=True)
                    if attempt < MAX_TSC_RETRIES:  # [PATCH] no_silent_slideshow_exc
                        fix_ctx = f"Previous LLM TSX generation error: {str(exc)[:300]}"
                        continue
                    if os.environ.get("ALLOW_BASIC_SLIDESHOW_FALLBACK", "").lower() != "true":
                        raise RuntimeError(f"legacy_tsx_failed_no_slideshow_fallback: {exc}")
                    tsx_code = _build_safe_fallback_tsx(comp_name, niche_world, title, hook_badge, photos, total_frames)
                    used_fallback = True
                tsx_path.write_text(tsx_code, encoding="utf-8")
                _register_temp_comp(root_backup, comp_name, slug, total_frames)
                ok_tsc, tsc_out = _run_tsc()
                if ok_tsc:
                    break
                if used_fallback:
                    raise RuntimeError(f"fallback_tsx_tsc_failed:{tsc_out[:400]}")
                emit_event(queue_id, "tsc_fix", 58 + attempt * 2, f"tsc retry {attempt}/{MAX_TSC_RETRIES}", job_id=job_id, env=env)
                fix_ctx = tsc_out[:2400]
                if attempt >= MAX_TSC_RETRIES:
                    if os.environ.get("ALLOW_BASIC_SLIDESHOW_FALLBACK", "").lower() != "true":  # [PATCH] no_silent_slideshow_tsc
                        raise RuntimeError("legacy_tsx_tsc_exhausted_no_slideshow_fallback")
                    tsx_path.write_text(_build_safe_fallback_tsx(comp_name, niche_world, title, hook_badge, photos, total_frames), encoding="utf-8")
                    used_fallback = True
                    ok_tsc, tsc_out = _run_tsc()
                    if not ok_tsc:
                        raise RuntimeError(f"fallback_tsx_tsc_failed:{tsc_out[:400]}")
                    break

            emit_event(queue_id, "rendering", 68, f"Rendering legacy TSX 1080x1920 (--gl={DEFAULT_GL_BACKEND})", job_id=job_id, env=env)
            ok_ren, ren_info = _render_and_mux(comp_name, wav_path, out_mp4)
            if not ok_ren:
                raise RuntimeError(ren_info)

        # 5b. Fail-closed MP4 integrity check BEFORE Vision QA / upload
        mp4_ok, mp4_info = _verify_rendered_mp4_integrity(out_mp4)
        print(f"[MP4 INTEGRITY] ok={mp4_ok} info={mp4_info}", flush=True)
        if not mp4_ok:
            err_msg = f"mp4_integrity_failed:{mp4_info}"
            if queue_id:
                job_queue.mark_failed(
                    queue_id, err_msg, release_to_pending=False,
                    compliance_status="WARN", compliance_json=comp_res, env=env,
                )
            _send_blocked_video_alert(
                queue_id, topic, "MP4 Integrity Check FAILED", f"Reason: {mp4_info}", env,
            )
            return 1

        # 6. Contact-Sheet Vision QA + 1 Surgical Repair Pass + Fail-Closed HARD GATE
        emit_event(queue_id, "qa", 82, "Running contact-sheet Vision QA (start+5f & mid-beat)", job_id=job_id, env=env)
        qa_dir = job_dir / "qa_frames"
        sheets = build_contact_sheets(_extract_qa_frames(out_mp4, merged_beats, qa_dir), job_dir)
        vision_ran, vision_status, fix_inst = _vision_qa_contact_sheet(sheets, env)

        if render_mode == "studio_kit" and sk_props is not None and vision_ran and str(vision_status).startswith("VISION_QA_DEFECTS"):
            defect_idxs = _parse_defect_beat_indices(vision_status, fix_inst, sk_props.get("beats") or [])
            if defect_idxs:
                print(f"[GH-FALLBACK QA-REPAIR] Attempting 1 surgical repair pass on beat(s) {defect_idxs} for: {vision_status}", flush=True)
                emit_event(queue_id, "qa", 85, f"Vision QA defect on beat(s) {defect_idxs} — running 1 surgical repair pass", job_id=job_id, env=env)
                prev_props_obj = json.loads(json.dumps(sk_props))
                repaired_ok, repaired_beats = _repair_studio_kit_defective_beats(
                    sk_props, defect_idxs, vision_status, fix_inst,
                    photos=photos, harvest=harvest, extra_pools=extra_pools,
                    ep_pub_dir=ep_pub_dir, topic=topic, niche=niche, niche_world=niche_world, env=env,
                )
                if repaired_ok:
                    sk_props_path.write_text(json.dumps(sk_props, indent=2, ensure_ascii=False), encoding="utf-8")
                    cand_mp4 = out_mp4.with_name(out_mp4.stem + "_qafix.mp4")
                    ok_r2, r2_info = _render_studio_kit_and_mux(sk_props_path, wav_path, cand_mp4)
                    if ok_r2 and cand_mp4.is_file():
                        cand_mp4.replace(out_mp4)
                        ren_info = r2_info
                        mp4_ok, mp4_info = _verify_rendered_mp4_integrity(out_mp4)
                        if not mp4_ok:
                            err_msg = f"mp4_integrity_failed_after_repair:{mp4_info}"
                            if queue_id:
                                job_queue.mark_failed(
                                    queue_id, err_msg, release_to_pending=False,
                                    compliance_status="WARN", compliance_json=comp_res, env=env,
                                )
                            _send_blocked_video_alert(
                                queue_id, topic, "Post-Repair MP4 Integrity FAILED", f"Reason: {mp4_info}", env,
                            )
                            return 1
                        templates_used = [b["template"] for b in sk_props["beats"]]
                        shutil.rmtree(qa_dir, ignore_errors=True)
                        sheets = build_contact_sheets(_extract_qa_frames(out_mp4, merged_beats, qa_dir), job_dir)
                        vision_ran, vision_status, fix_inst = _vision_qa_contact_sheet(sheets, env)
                        print(f"[GH-FALLBACK QA-REPAIR] Post-repair Vision QA ({repaired_beats}): {vision_status}", flush=True)
                    else:
                        cand_mp4.unlink(missing_ok=True)
                        sk_props = prev_props_obj
                        sk_props_path.write_text(json.dumps(sk_props, indent=2, ensure_ascii=False), encoding="utf-8")
                        print(f"[GH-FALLBACK QA-REPAIR WARN] Re-render failed: {r2_info}", flush=True)

        used_media_count = (
            sum(1 for b in (sk_props.get("beats") or []) if b.get("photo") or b.get("video_src"))
            if sk_props is not None
            else (len(photos) + len(clips))
        )
        if render_mode == "legacy_fallback_tsx" and vision_ran and vision_status.startswith("VISION_QA_DEFECTS") and fix_inst and not used_fallback:
            prev_tsx = tsx_path.read_text(encoding="utf-8")
            try:
                patched = _generate_tsx(
                    _build_episode_tsx_prompt(comp_name, slug, niche_world, title, hook_badge, merged_beats, timings_payload, photos, recent_info, fix_context=f"Visual QA defect: {fix_inst}"),
                    env,
                )
                tsx_path.write_text(patched, encoding="utf-8")
                if _run_tsc()[0]:
                    cand_mp4 = out_mp4.with_name(out_mp4.stem + "_qafix.mp4")
                    ok_r2, r2_info = _render_and_mux(comp_name, wav_path, cand_mp4)
                    if ok_r2 and cand_mp4.is_file():
                        cand_mp4.replace(out_mp4)
                        ren_info = r2_info
                        mp4_ok, mp4_info = _verify_rendered_mp4_integrity(out_mp4)
                        if not mp4_ok:
                            err_msg = f"mp4_integrity_failed_after_repair:{mp4_info}"
                            if queue_id:
                                job_queue.mark_failed(
                                    queue_id, err_msg, release_to_pending=False,
                                    compliance_status="WARN", compliance_json=comp_res, env=env,
                                )
                            _send_blocked_video_alert(
                                queue_id, topic, "Post-Repair MP4 Integrity FAILED", f"Reason: {mp4_info}", env,
                            )
                            return 1
                        sheets = build_contact_sheets(_extract_qa_frames(out_mp4, merged_beats, qa_dir), job_dir)
                        vision_ran, vision_status, fix_inst = _vision_qa_contact_sheet(sheets, env)
                    else:
                        cand_mp4.unlink(missing_ok=True)
                        tsx_path.write_text(prev_tsx, encoding="utf-8")
                else:
                    tsx_path.write_text(prev_tsx, encoding="utf-8")
            except Exception as exc:
                tsx_path.write_text(prev_tsx, encoding="utf-8")
                print(f"[GH-FALLBACK WARN] Vision fix pass skipped: {exc}", flush=True)

        # Fail-closed retry: if Vision QA returned an API/parse error rather than a real verdict, retry once after 5s.
        if not vision_ran or str(vision_status).startswith("VISION_QA_SKIPPED"):
            import time as _t_vqa
            print(f"[GH-FALLBACK QA-RETRY] Vision QA unverified ({vision_status}); retrying once after 5s...", flush=True)
            _t_vqa.sleep(5.0)
            vision_ran, vision_status, fix_inst = _vision_qa_contact_sheet(sheets, env)
            print(f"[GH-FALLBACK QA-RETRY] Retry result: ran={vision_ran} status={vision_status}", flush=True)

        # HARD FAIL-CLOSED TWO-LAYER QA GATE (scripts/qa_gate.py + Vision QA defects/unverified verdicts!)
        from scripts import qa_gate as _qa_gate

        src_chk_files = [sk_props_path] if render_mode == "studio_kit" else ([tsx_path] if tsx_path.is_file() else [])
        det_qa = _qa_gate.run_deterministic_qa(
            out_mp4,
            source_files=src_chk_files,
            voice_duration_sec=max(0.0, (float(total_frames) - float(OUTRO_TAIL_FRAMES)) / 30.0) if "total_frames" in locals() and total_frames else None,
            expected_outro_sec=2.0,
        )
        rubric_frames = _qa_gate.extract_key_qa_frames(out_mp4, qa_dir / "gate_frames")
        rubric_json = _qa_gate.run_visual_qa_rubric(rubric_frames or sheets, env)
        if rubric_json is None and vision_ran and str(vision_status).startswith("VISION_QA_PASS"):
            rubric_json = None  # Fail-closed unless 7-flag rubric explicitly verifies has_brand_outro!
        qa_report = _qa_gate.evaluate_qa_gate_result(det_qa, rubric_json)
        print(f"[QA GATE] ok={qa_report['ok']} status={qa_report['qa_status']} hard_failed={qa_report['hard_failed']} warnings={qa_report['warnings']}", flush=True)

        block_qa, block_err = _should_block_on_vision_qa(
            vision_ran, vision_status, deadline_fallback=deadline_fallback,
        )
        if not qa_report["ok"]:
            block_qa = True
            block_err = "qa_failed:" + ", ".join(qa_report["hard_failed"])[:360]

        if block_qa:
            print(f"[GH-FALLBACK HARD GATE] BLOCKING delivery: {block_err}", flush=True)
            (job_dir / "sources_used.txt").write_text(
                f"JOB_ID: {job_id}\nRUNNER: github_mini_agent\nTOPIC: {topic}\nVISION_QA: {vision_status}\nQA_GATE: {qa_report['qa_status']}\nFAILED_CHECKS: {','.join(qa_report['hard_failed'])}\nMP4_CHECK: {mp4_info}\nDEADLINE_FALLBACK: {deadline_fallback}\nBLOCKED: true\n",
                encoding="utf-8",
            )
            bundle["gh_fallback"] = {
                "render_mode": render_mode,
                "templates_used": templates_used,
                "unique_photos": len(photos),
                "used_media_count": used_media_count,
                "mp4_integrity": mp4_info,
                "vision_qa": vision_status,
                "qa_gate": qa_report,
                "deadline_fallback": deadline_fallback,
                "blocked_by_vision_qa": True,
            }
            (job_dir / "audit_bundle.json").write_text(json.dumps(bundle, indent=2, ensure_ascii=False), encoding="utf-8")
            if queue_id:
                job_queue.mark_qa_failed(queue_id, qa_report if not qa_report["ok"] else {**qa_report, "hard_failed": [block_err]}, compliance_json=comp_res, env=env)
            headline = (
                "QA Gate FAILED — Blocked from Approval"
                if not qa_report["ok"]
                else (
                    "Vision QA UNVERIFIED (Fail-Closed)"
                    if block_err.startswith("vision_qa_unverified")
                    else "Vision QA FAILED after repair pass"
                )
            )
            detail_msg = f"Failed: {', '.join(qa_report['hard_failed']) or vision_status}"
            _send_blocked_video_alert(
                queue_id, topic, headline, detail_msg[:400], env,
            )
            return 1

        if used_media_count < 4 and str(vision_status).startswith("VISION_QA_PASS"):
            vision_status = f"VISION_QA_WARN (low_media:{used_media_count})"
            print(f"[GH-FALLBACK WARN] Downgraded QA label -> {vision_status}", flush=True)

        # 7. Sources log, SEO Packaging, Cover Frame, Cleanup
        emit_event(queue_id, "packaging", 90, "Extracting sharpest cover frame & generating SEO metadata", job_id=job_id, env=env)
        tsx_mode_label = (
            "studio_kit_json"
            if render_mode == "studio_kit"
            else ("safe_deterministic_fallback" if used_fallback else "bespoke_llm_generated")
        )
        tpl_summary = ", ".join(templates_used) if templates_used else "(legacy)"
        src_lines = [
            f"JOB_ID: {job_id}",
            "RUNNER: github_mini_agent ([GH FALLBACK])",
            f"TOPIC: {topic}",
            f"NICHE_WORLD: {niche_world}",
            f"COMPLIANCE: {comp_res['status']} ({comp_res['score']}/100)",
            f"RENDER_MODE: {tsx_mode_label}",
            f"TEMPLATES_USED: {tpl_summary}",
            f"USED_MEDIA_COUNT: {used_media_count}",
            f"VISION_QA: {vision_status}",
            f"DURATION_SEC: {total_sec:.2f}",
            f"RENDER: {ren_info}",
            "",
            "PHOTOS_USED:",
        ] + [f"- {p['filename']} ({p['source']}): {p['url']}" for p in photos]
        sources_txt = "\n".join(src_lines) + "\n"
        (job_dir / "sources_used.txt").write_text(sources_txt, encoding="utf-8")

        cover_fp = seo_packager.extract_cover_frame(out_mp4, job_dir / "cover_frame.jpg")
        cover_url = seo_packager.upload_cover_to_supabase(cover_fp, job_id, env=env) if cover_fp else ""
        # [PATCH] strip_debug_seo_sources — keep debug logs in sources_used.txt only, never in YouTube description
        _dbg_pfxs = ("JOB_ID:", "RUNNER:", "TOPIC:", "NICHE_WORLD:", "COMPLIANCE:", "RENDER_MODE:", "TEMPLATES_USED:", "USED_MEDIA_COUNT:", "VISION_QA:", "DURATION_SEC:", "RENDER:")
        _pub_src_lines: List[str] = []
        for _sl in src_lines:
            if _sl.strip() == "PHOTOS_USED:":
                break
            if not _sl.startswith(_dbg_pfxs):
                _pub_src_lines.append(_sl)
        public_sources_txt = "\n".join(_pub_src_lines).strip()
        seo_pkg = seo_packager.build_seo_package(
            topic, niche, merged_beats, sources_txt=public_sources_txt, compliance_result=comp_res, job_dir=job_dir, use_llm=True, env=env,
        )
        try:
            from scripts.story_dossier import build_chapter_dossier, publish_dossier_to_vault, save_chapter_dossier
            _dos_md = build_chapter_dossier(
                queue_id=queue_id,
                job_id=job_id,
                topic=topic,
                niche=niche,
                age_hours=bundle.get("age_hours") if isinstance(bundle, dict) else None,
                runner="github_mini_agent",
                duration_sec=total_sec,
                beats=(sk_props.get("beats") if isinstance(sk_props, dict) else merged_beats),
                photos=photos,
                clips=clips,
                bundle=bundle if isinstance(bundle, dict) else {},
                harvest=harvest if isinstance(harvest, dict) else {},
                seo=seo_pkg,
                env=env,
            )
            save_chapter_dossier(job_dir, _dos_md)
            _ok_dv, _info_dv = publish_dossier_to_vault(_dos_md, env=env)
            print(f"[GH-FALLBACK] chapter_dossier vault ok={_ok_dv} info={_info_dv}", flush=True)
        except Exception as _dos_exc:
            print(f"[GH-FALLBACK WARN] chapter_dossier skipped: {type(_dos_exc).__name__}", flush=True)
        seo_packager.cleanup_old_assets(keep_latest=3, protected_job_ids={job_id})

        hook_prop = templates_used[0] if templates_used else ("safe_photo_desk" if used_fallback else "llm_bespoke_desk")
        _record_recent_style(job_id, niche_world, hook_prop, sorted(set(templates_used)))
        if str(vision_status).startswith(("VISION_QA_DEFECTS", "VISION_QA_WARN")) or used_media_count < 4:
            if comp_res.get("status") == "PASS":
                comp_res = dict(comp_res)
                comp_res["status"] = "WARN"
                comp_res["score"] = min(int(comp_res.get("score") or 100), 75)
                comp_res["vision_qa_downgrade"] = str(vision_status)[:240]
                print(f"[GH-FALLBACK WARN] Downgraded compliance_status PASS -> WARN ({vision_status}, media={used_media_count})", flush=True)
            if final_status == "approved":
                final_status = "awaiting_approval"
        bundle["gh_fallback"] = {
            "render_mode": tsx_mode_label,
            "templates_used": templates_used,
            "unique_photos": len(photos),
            "used_media_count": used_media_count,
            "clips_staged": len(clips),
            "vision_qa": vision_status,
            "tsx_fallback": used_fallback,
            "duration_sec": round(total_sec, 2),
            "compliance_status": comp_res["status"],
        }
        (job_dir / "audit_bundle.json").write_text(json.dumps(bundle, indent=2, ensure_ascii=False), encoding="utf-8")
        sync_audit_bundle(job_dir / "audit_bundle.json")

        # 8. Temp MP4 upload to Supabase `rendered-videos` (auto-deleted by social_sync.py after publish) + Telegram Upload
        try:
            from scripts.social_sync import upload_temp_video_for_publish
            ok_tmp, tmp_info = upload_temp_video_for_publish(out_mp4, job_id, env=env)
            print(f"[GH-FALLBACK] temp_video_bucket ok={ok_tmp} info={tmp_info[:80]}", flush=True)
        except Exception as tmp_exc:
            print(f"[GH-FALLBACK WARN] temp_video_bucket skipped: {type(tmp_exc).__name__}: {str(tmp_exc)[:160]}", flush=True)
        if render_mode == "studio_kit" and sk_props is not None:
            try:
                ok_b, b_info = _pack_and_upload_render_bundle(
                    job_dir, job_id,
                    sk_props=sk_props, sk_props_path=sk_props_path, wav_path=wav_path,
                    seo_pkg=seo_pkg, comp_res=comp_res,
                    meta={"job_id": job_id, "slug": slug, "topic": topic, "niche": niche, "niche_world": niche_world, "title": title, "total_sec": total_sec, "total_frames": total_frames},
                    env=env,
                )
                print(f"[GH-FALLBACK] render_bundle ok={ok_b} info={b_info}", flush=True)
            except Exception as b_exc:
                print(f"[GH-FALLBACK WARN] render_bundle skipped: {type(b_exc).__name__}", flush=True)

        emit_event(queue_id, "uploading", 95, "Uploading final MP4 to Telegram [GH FALLBACK]", job_id=job_id, env=env)
        mb = round(out_mp4.stat().st_size / (1024 * 1024), 2)
        qa_badge = "Vision QA PASS" if str(vision_status).startswith("VISION_QA_PASS") else str(vision_status)
        self_check_line = f"✅ Self-Check: 1080x1920 · Audio OK · {qa_badge}"
        caption = f"[GH FALLBACK] {seo_pkg['yt_title']}\nPolicy: {comp_res['status']} ({comp_res['score']}) | {total_sec:.1f}s | {mb:.1f} MB\n{self_check_line}"
        ok_tg, tg_info, tg_meta = send_telegram_video_meta(out_mp4, caption=caption, env=env, width=1080, height=1920, duration=int(round(total_sec)))
        if not ok_tg:
            raise RuntimeError(f"telegram_upload_failed:{tg_info}")
        if tg_meta.get("file_id"):
            seo_pkg["tg_video_file_id"] = tg_meta["file_id"]
        if tg_meta.get("message_id"):
            seo_pkg["tg_video_msg_id"] = int(tg_meta["message_id"])

        if queue_id and str(comp_res.get("status") or "").upper() not in ("QA_FAILED", "BLOCK"):
            try:
                from brain.video_archive import archive_final_episode_to_vault
                _v_res = archive_final_episode_to_vault(
                    local_mp4=out_mp4, queue_id=queue_id, niche=niche, topic=topic,
                    duration_sec=total_sec, job_id=job_id, existing_seo=seo_pkg, env=env,
                )
                if _v_res.get("vault_video_file_id"):
                    seo_pkg["vault_video_file_id"] = _v_res["vault_video_file_id"]
                if _v_res.get("vault_video_msg_id"):
                    seo_pkg["vault_video_msg_id"] = int(_v_res["vault_video_msg_id"])
                if _v_res.get("vault_channel_id"):
                    seo_pkg["vault_channel_id"] = _v_res["vault_channel_id"]
            except Exception:
                pass

        # Attach Phase 3B inline action buttons strictly once when tied to an episode_queue row
        if queue_id and env.get("TELEGRAM_BOT_TOKEN") and env.get("TELEGRAM_CHAT_ID"):
            try:
                from scripts.social_sync import build_approval_card_payload
                _row_now = job_queue.get_job_row(queue_id, env=env) or {}
                _seo_now = _row_now.get("seo_json") if isinstance(_row_now.get("seo_json"), dict) else {}
                if not (_seo_now.get("review_notified_at") or _seo_now.get("tg_review_msg_id")):
                    _card = build_approval_card_payload(
                        queue_id,
                        title=str(seo_pkg.get("yt_title") or ""),
                        seo=seo_pkg,
                        runner="github_mini_agent",
                        job_id=job_id,
                        env=env,
                    )
                    if isinstance(_card, dict) and isinstance(_card.get("text"), str) and "Self-Check:" not in _card["text"]:
                        _card = {**_card, "text": f"{_card['text'].rstrip()}\n{self_check_line}"}
                    _cr = httpx.post(
                        f"https://api.telegram.org/bot{env['TELEGRAM_BOT_TOKEN'].strip()}/sendMessage",
                        json={"chat_id": env["TELEGRAM_CHAT_ID"].strip(), "disable_web_page_preview": True, **_card},
                        timeout=15.0,
                    )
                    if _cr.status_code == 200 and (_cr.json() or {}).get("ok"):
                        seo_pkg["review_notified_at"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
                        _mid = int(((_cr.json().get("result") or {}).get("message_id") or 0))
                        if _mid:
                            seo_pkg["tg_review_msg_id"] = _mid
            except Exception:
                pass

        if queue_id:
            job_queue.finalize_job(
                queue_id, status=final_status, runner_used="github_mini_agent", job_id=job_id,
                mp4_size_mb=mb, duration_sec=total_sec, cover_frame_url=cover_url,
                seo_json=seo_pkg, compliance_status=comp_res["status"], compliance_json=comp_res, env=env,
            )
        return 0
    except Exception as exc:
        traceback.print_exc()
        err_msg = f"{type(exc).__name__}:{str(exc)[:360]}"
        print(f"[GH-FALLBACK ERROR] {err_msg}", flush=True)
        if queue_id:
            job_queue.mark_failed(queue_id, err_msg, env=env)
        send_telegram_alert(f"[GH FALLBACK] Failed #{queue_id or 'dispatch'}\nTopic: {topic}\nError: {err_msg}", env=env)
        return 1
    finally:
        # Clean up temporary copied clips from public/ after render finishes
        for cl in clips_to_clean if "clips_to_clean" in locals() else (temp_clips_staged or []):
            try:
                (ep_pub_dir / str(cl.get("filename") or "")).unlink(missing_ok=True)
            except Exception:
                pass
        if hb:
            hb.stop()
        if root_backup and ROOT_TSX.is_file():
            ROOT_TSX.write_text(root_backup, encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser(description="GitHub Actions Mini Coder-Agent Fallback (Phase 3A)")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--queue-id", type=int, default=0)
    ap.add_argument("--topic", default="")
    ap.add_argument("--niche", default="breaking_news")
    ap.add_argument("--explicit-dispatch", action="store_true")
    ap.add_argument("--github-only", action="store_true")
    ap.add_argument("--deadline-fallback", action="store_true")
    args = ap.parse_args()
    env = load_env()
    return run_dry_run(env) if args.dry_run else execute_fallback_job(args, env)


if __name__ == "__main__":
    raise SystemExit(main())
