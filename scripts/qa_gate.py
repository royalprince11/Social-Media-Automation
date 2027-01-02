"""Boss QA Gate & Top-30 Visual Benchmarking for Newspaper Exclusive 9:16 renders.

Layer 1 — Objective FFmpeg/FFprobe & source checks:
  - Valid 1080x1920 video & audio streams, FPS (24-60), size >= 500 KB, duration >= 10s
  - No dead silence (>= 2.0s inside body), no hard audio clipping / near-silent track
  - No mid-video black frames (>= 1.2s)
  - Composition/source mounts mandatory `LiveEditionBrand` outro (`showOutro` not false)
  - Total duration includes mandatory outro tail (when voice_duration_sec provided)
  - Final frame is NOT pure black/blank; final 3.5s is NOT a long static frozen frame

Layer 2 — Fact & Data Cross-Check:
  - Compares numbers, currency ($/₹), percentages, and 20xx years extracted from episode
    script/caption/TSX claim fields against `sources_used.txt`, `chapter_dossier.md`, and
    `audit_bundle.json`. Unsupported claims become `critical_defects`.

Layer 3 — Strict Multimodal Vision Rubric + Top-30 Creator Visual Benchmark:
  - Samples key frames (incl. final 2.5s) + up to 2-3 cached creator `media:thumbnail` refs
    from `system_settings.watchlist_intel_feed` (fails gracefully when offline).
  - Outputs standardized Boss QA JSON + writes `qa_gate_report.json`:
      boss_qa_score (0-100), subscores, critical_defects, warnings, fix_instructions,
      benchmark_refs, verdict (PASS | WARN | FAIL), compliance_status (PASS | WARN | QA_FAILED).

CLI:
  python scripts/qa_gate.py --mp4 <path> [--tsx <file> ...] [--voice-sec <float>]
    [--sheet <jpg> ...] [--sources <file>] [--dossier <file>] [--audit <file>]
    [--niche <niche>] [--creator <handle>] [--min-score <int>] [--report-out <json>]
    [--skip-vision]

Fail-closed; NEVER prints or logs API keys, tokens, or secrets.
"""
from __future__ import annotations

import argparse
import base64
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import httpx

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

DEFAULT_BOSS_QA_MIN_SCORE = 85

RUBRIC_PROMPT = (
    "You are the ruthless Boss QA reviewer for Newspaper Exclusive 9:16 Hindi/Hinglish Shorts.\n"
    "Compare ALL supplied episode frames (including the FINAL 2.5 seconds) against high-retention "
    "Top-30 Indian/global explainer standards (Professor of How, FactTechz, Nitish Rajput, Zack D. Films). "
    "If reference creator benchmark thumbnails are attached after the episode frames, grade visual clarity, "
    "contrast, focal subject framing, and scroll-stop power against them.\n"
    "Return STRICT JSON ONLY with these exact keys:\n"
    "{\n"
    '  "has_brand_outro": true/false,\n'
    '  "has_hook_in_3s": true/false,\n'
    '  "real_media_pct": 0-100,\n'
    '  "depth3d_pct": 0-100,\n'
    '  "real_3d_pct": 0-100,\n'
    '  "max_consecutive_ai": 0-10,\n'
    '  "real_faces_for_quotes": true/false,\n'
    '  "no_empty_podium_slop": true/false,\n'
    '  "mobile_text_readable": true/false,\n'
    '  "no_text_overlap_or_clip": true/false,\n'
    '  "no_long_frozen_tail": true/false,\n'
    '  "entity_photos_match": true/false,\n'
    '  "no_primitive_3d": true/false,\n'
    '  "no_dead_black_void": true/false,\n'
    '  "no_broken_emoji_or_tiny_text": true/false,\n'
    '  "no_high_flicker_or_grain": true/false,\n'
    '  "no_choppy_news_pacing": true/false,\n'
    '  "audio_balanced": true/false,\n'
    '  "failing_beats": [1, 3],\n'
    '  "subscores": {"technical": 0-20, "facts": 0-20, "visuals": 0-25, "benchmark": 0-20, "script": 0-15},\n'
    '  "critical_defects": ["fatal defect code + short reason"],\n'
    '  "warnings": ["minor polish note"],\n'
    '  "fix_instructions": ["exact beat-level surgical fix"],\n'
    '  "defects": ["short specific defect"],\n'
    '  "fix_instruction": "exact surgical fix if any check fails"\n'
    "}\n"
    "Rules:\n"
    "- has_brand_outro MUST be true ONLY if the animated Newspaper Exclusive end banner/stamp appears in the final 2.5s (otherwise flag MISSING_OR_FROZEN_OUTRO).\n"
    "- has_hook_in_3s is false (flag NO_HOOK_IN_3S) if the opening 3 seconds lack a sharp question/shock/alert visual+verbal hook.\n"
    "- real_3d_pct estimates % of duration using REAL animated 3D (Blender GLB/diorama, R3F GLB/data rigs); depth3d_pct estimates % using 2D-to-3D depth parallax (depth3d_engine.py). Static AI stills MUST NOT count toward real_3d_pct or depth3d_pct!\n"
    "- Combined media target: real_media_pct + depth3d_pct + real_3d_pct >= 80%.\n"
    "- entity_photos_match is false (flag WRONG_ENTITY_PHOTO in critical_defects) if ANY photo/building/logo does not match the beat's actual entity.\n"
    "- no_text_overlap_or_clip is false (flag TEXT_OVERLAP_OR_CLIP) if ANY headline, callout, stamp, or label overlaps or clips off-screen.\n"
    "- no_high_flicker_or_grain is false (flag HIGH_FLICKER_OR_GRAIN) if frames strobe, flicker, or carry harsh noise grain.\n"
    "- no_choppy_news_pacing is false (flag CHOPPY_NEWS_PACING) if cuts feel like stiff bulletin slides with dead pauses.\n"
    "- audio_balanced is false (flag AUDIO_IMBALANCE) if voiceover is buried under BGM/SFX or soundbites jump sharply.\n"
    "- no_primitive_3d is false (flag PRIMITIVE_3D_REJECT in critical_defects) if ANY 3D beat is just bare flat colored RoundedBox plates/slabs + floating spheres/dots.\n"
    "- no_dead_black_void is false (flag DEAD_BLACK_VOID in critical_defects) if > 30% of the vertical 9:16 frame on a 3D beat is empty solid black/unlit void.\n"
    "- no_broken_emoji_or_tiny_text is false (flag BROKEN_EMOJI_OR_TINY_TEXT in critical_defects) if you see raw 2-letter codes like IN/US from broken flag emojis, unreadable tiny labels, or watermarks.\n"
    "- Always return failing_beats as an integer list of 1-based beat indices that need repair ([] if none).\n"
    "- real_media_pct estimates % of beats using real verified photos/video clips.\n"
    "- max_consecutive_ai is max back-to-back AI-generated stills (must be <= 2).\n"
    "- real_faces_for_quotes is false if any named public figure quote shows plain initials/monogram instead of a face photo.\n"
    "- no_empty_podium_slop is false if you see empty glowing arches/podiums/doors with no clear subject.\n"
    "- mobile_text_readable is false if 3D labels are tiny/unreadable or text is clipped/overlapping.\n"
    "- no_long_frozen_tail is false if the closing frames look static/frozen for > 2.5s.\n"
    "- Penalize garbled AI text, robotic filler captions, dark muddy flat lighting, or mismatched visuals harshly.\n"
    "- Keep scores realistic (90+ ONLY for crisp, broadcast-grade, scroll-stopping episodes)."
)

_TSX_CLAIM_PROP_RE = re.compile(
    r"""(?:caption_text|tts_devanagari|headline|subheadline|subtitle|title|stat|bigStat|metric|valueText|quote|callout|label|narration|text)\s*[:=]\s*(?:\{\s*)?(["'`])([^"'`\n]{3,280})\1""",
    re.I,
)
_CLAIM_STAT_RE = re.compile(
    r"""(?:\$|₹|Rs\.?\s*)\s*\d[\d,]*(?:\.\d+)?\s*(?:crore|cr|lakh|lk|billion|bn|million|mn|trillion|k|m|b)?|\b\d[\d,]*(?:\.\d+)?\s*(?:%|percent|crore|lakh|billion|million|trillion)\b""",
    re.I,
)
_YEAR_RE = re.compile(r"\b(20[12]\d)\b")
_IGNORE_SMALL_PCT_RE = re.compile(r"^(?:0|100)(?:\.0+)?\s*%$")
_NORM_NUM_RE = re.compile(r"[^\d.]")


def _ffprobe() -> str:
    return shutil.which("ffprobe") or "ffprobe"


def _ffmpeg() -> str:
    return shutil.which("ffmpeg") or "ffmpeg"


def _parse_fps(raw: str) -> float:
    s = str(raw or "").strip()
    if not s or s == "0/0":
        return 0.0
    if "/" in s:
        a, b = s.split("/", 1)
        try:
            den = float(b)
            return float(a) / den if den > 0 else 0.0
        except Exception:
            return 0.0
    try:
        return float(s)
    except Exception:
        return 0.0


_RAW_FLAG_EMOJI_RE = re.compile(r"[\U0001F1E6-\U0001F1FF]{2}")
EXPLAINER_3D_NICHES = {"tech_ai", "science_mystery", "history_untold", "history_culture", "india_stories", "evergreen_bank"}
FATAL_DEFECT_CODES = (
    "NO_HOOK_IN_3S",
    "WRONG_ENTITY_PHOTO",
    "TEXT_OVERLAP_OR_CLIP",
    "MISSING_OR_FROZEN_OUTRO",
    "HIGH_FLICKER_OR_GRAIN",
    "CHOPPY_NEWS_PACING",
    "AUDIO_IMBALANCE",
    "PRIMITIVE_3D_REJECT",
    "DEAD_BLACK_VOID",
    "LOW_REAL_3D_RATIO",
    "LOW_COMBINED_MEDIA_RATIO",
    "BROKEN_EMOJI_OR_TINY_TEXT",
    "RUNTIME_TOO_SHORT",
    "DASHED_CARD_OVERUSE",
    "STATIC_BEAT_FROZEN",
    "FAKE_3D_BADGE",
)

FORMAT_MIN_RUNTIME_SEC = {
    "format_a": 50.0,
    "format_c_tech": 50.0,
    "format_b": 85.0,
}


def check_v16_timeline_qa(
    timeline_obj: Optional[Dict[str, Any]],
    duration_sec: float,
    *,
    format_id: str = "",
) -> Dict[str, Any]:
    """Strict v16.1 timeline & runtime QA checks:
    - Runtime floor (`< 50s` for format_a/format_c_tech, `< 85s` for format_b)
    - `DashedMediaCard` overuse (`> 25%` of beats in format_b / format_c_tech)
    - Fake `3D VIEW` badge on non-real_3d / non-i2v (or non-video) beat
    """
    defects: List[str] = []
    fixes: List[str] = []
    beats_bad: List[int] = []

    tl = timeline_obj if isinstance(timeline_obj, dict) else {}
    fmt = str(format_id or tl.get("format_id") or "").strip().lower()
    min_rt = FORMAT_MIN_RUNTIME_SEC.get(fmt, 0.0)
    if min_rt > 0 and duration_sec > 0 and duration_sec < min_rt:
        defects.append(f"RUNTIME_TOO_SHORT({duration_sec:.1f}s<{min_rt:.0f}s_for_{fmt})")
        fixes.append(f"Expand script/narration so total runtime is >= {min_rt:.0f}s for {fmt}.")

    beats = tl.get("beats") if isinstance(tl.get("beats"), list) else []
    if beats:
        dashed_ids: List[int] = []
        for idx, b in enumerate(beats):
            if not isinstance(b, dict):
                continue
            bid = int(b.get("id") or (idx + 1))
            btype = str(b.get("type") or "").strip().lower()
            bkind = str(b.get("media_kind") or "").strip().lower()
            bbadge = str(b.get("badge") or "").strip().upper()
            if btype == "dashed_media":
                dashed_ids.append(bid)
            if bbadge == "3D VIEW" and not (bool(b.get("is_video")) and bkind in ("real_3d", "i2v")):
                defects.append(f"FAKE_3D_BADGE(beat={bid},kind={bkind or 'unknown'})")
                fixes.append(f"Beat {bid}: Remove fake '3D VIEW' badge (only valid on real .glb 3D or I2V clips).")
                beats_bad.append(bid)
        if fmt in ("format_b", "format_c_tech") and (len(dashed_ids) / float(len(beats))) > 0.25:
            defects.append(f"DASHED_CARD_OVERUSE({len(dashed_ids)}/{len(beats)}_in_{fmt})")
            fixes.append(f"Replace DashedMediaCard on beat(s) {dashed_ids[:6]} with full-bleed 1080x1920 FullBleedCinemaStage.")
            beats_bad.extend(dashed_ids[:6])

    return {
        "format_id": fmt,
        "defects": defects,
        "fix_instructions": fixes,
        "failing_beats": sorted(set(beats_bad)),
    }


def _probe_static_beats(mp4_path: Path, timeline_obj: Optional[Dict[str, Any]], duration_sec: float) -> List[Dict[str, Any]]:
    """Fail-soft per-beat static/frozen frame check using ffmpeg/Pillow (or OpenCV if installed)."""
    tl = timeline_obj if isinstance(timeline_obj, dict) else {}
    beats = tl.get("beats") if isinstance(tl.get("beats"), list) else []
    fps = float(tl.get("fps") or 30.0)
    if not beats or fps <= 0 or duration_sec < 3.0:
        return []
    frozen: List[Dict[str, Any]] = []
    for idx, b in enumerate(beats[:14]):
        if not isinstance(b, dict):
            continue
        bid = int(b.get("id") or (idx + 1))
        t0 = float(b.get("start_frame") or 0) / fps + 0.35
        t1 = (float(b.get("start_frame") or 0) + float(b.get("duration_frames") or 0)) / fps - 0.35
        if t1 - t0 < 1.2 or t1 > duration_sec:
            continue
        s0 = _extract_frame_stats(mp4_path, t0)
        s1 = _extract_frame_stats(mp4_path, t1)
        if s0 is None or s1 is None:
            continue
        mad = sum(abs(a - b_) for a, b_ in zip(s0[2], s1[2])) / float(max(1, len(s0[2])))
        if mad < 0.8:
            frozen.append({"beat": bid, "mad": round(mad, 2)})
    return frozen


def persist_qa_metadata_to_seo(
    queue_id: int,
    report: Dict[str, Any],
    *,
    format_id: str = "",
    env: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    """Merge-update Boss QA fields into `episode_queue.seo_json` without wiping existing keys."""
    qid = int(queue_id or 0)
    if qid <= 0:
        return {"ok": False, "reason": "no_queue_id"}
    rub = report.get("rubric") if isinstance(report.get("rubric"), dict) else {}
    patch_seo = {
        "qa_score": int(report.get("boss_qa_score") or 0),
        "qa_verdict": str(report.get("verdict") or "FAIL"),
        "qa_defects": list(report.get("critical_defects") or [])[:10],
        "failing_beats": list(report.get("failing_beats") or [])[:12],
        "format_id": str(format_id or report.get("format_id") or "").strip(),
        "real_3d_pct": rub.get("real_3d_pct"),
        "depth3d_pct": rub.get("depth3d_pct"),
        "real_media_pct": rub.get("real_media_pct"),
    }
    try:
        from scripts.social_sync import persist_review_metadata

        ok = persist_review_metadata(qid, patch_seo, env=env)
        return {"ok": bool(ok), "merged": patch_seo}
    except Exception as exc:
        return {"ok": False, "reason": f"persist_exc:{type(exc).__name__}", "merged": patch_seo}

_BENCHMARK_EXCLUDE_RE = re.compile(r"\blive\s*:|\(\s*fiction\s*\)", re.I)
_BEAT_NUM_RE = re.compile(r"\bbeats?\s*#?(\d+)\b", re.I)


def filter_exact_niche_benchmarks(
    refs: Optional[Sequence[Dict[str, Any]]],
    niche: str = "",
) -> List[Dict[str, Any]]:
    """Keep strictly exact-niche benchmarks and strip `LIVE:` / `(fiction)` unrelated entries."""
    want_niche = str(niche or "").strip().lower()
    out: List[Dict[str, Any]] = []
    for raw in refs or []:
        if not isinstance(raw, dict):
            continue
        title = str(raw.get("title") or "").strip()
        if title and _BENCHMARK_EXCLUDE_RE.search(title):
            continue
        it_niche = str(raw.get("niche") or "").strip().lower()
        if want_niche and it_niche and it_niche != want_niche:
            continue
        if want_niche and not it_niche:
            continue
        out.append(dict(raw))
    return out


def _probe_temporal_flicker(mp4_path: Path, duration_sec: float) -> Dict[str, Any]:
    """Fail-soft OpenCV temporal frame-pair diff check for `HIGH_FLICKER_OR_GRAIN`."""
    try:
        import cv2  # type: ignore
        import numpy as np  # type: ignore
    except Exception:
        return {"checked": False, "reason": "cv2_missing", "flagged": False}

    if duration_sec < 2.0:
        return {"checked": False, "reason": "too_short", "flagged": False}
    try:
        cap = cv2.VideoCapture(str(mp4_path))
        if not cap.isOpened():
            return {"checked": False, "reason": "capture_open_failed", "flagged": False}
        total_f = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        if total_f < 6:
            cap.release()
            return {"checked": False, "reason": "too_few_frames", "flagged": False}
        step = max(1, total_f // 24)
        prev_gray = None
        diffs: List[float] = []
        idx = 0
        while idx < total_f and len(diffs) < 24:
            cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
            ok, frm = cap.read()
            if not ok or frm is None:
                break
            small = cv2.resize(frm, (160, 284))
            gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY).astype(np.float32)
            if prev_gray is not None:
                diffs.append(float(np.mean(np.abs(gray - prev_gray))))
            prev_gray = gray
            idx += step
        cap.release()
        if len(diffs) < 3:
            return {"checked": False, "reason": "insufficient_diffs", "flagged": False}
        mean_d = float(np.mean(diffs))
        std_d = float(np.std(diffs))
        flagged = bool(mean_d > 48.0 and std_d > 28.0)
        return {
            "checked": True,
            "mean_abs_diff": round(mean_d, 2),
            "std_abs_diff": round(std_d, 2),
            "flagged": flagged,
        }
    except Exception as exc:
        return {"checked": False, "reason": f"cv2_exc:{type(exc).__name__}", "flagged": False}


def _extract_failing_beats(
    visual_qa_json: Optional[Dict[str, Any]],
    critical_defects: Sequence[str],
    fix_instructions: Sequence[str],
) -> List[int]:
    beats: List[int] = []
    if isinstance(visual_qa_json, dict):
        for x in visual_qa_json.get("failing_beats") or []:
            try:
                bi = int(x)
                if 1 <= bi <= 40:
                    beats.append(bi)
            except Exception:
                continue
    for line in list(critical_defects) + list(fix_instructions):
        for m in _BEAT_NUM_RE.finditer(str(line or "")):
            bi = int(m.group(1))
            if 1 <= bi <= 40:
                beats.append(bi)
    return sorted(set(beats))


def _check_source_broken_flag_emojis(source_files: Sequence[Path]) -> List[str]:
    hits: List[str] = []
    for fp in source_files:
        p = Path(fp)
        if not p.is_file() or p.suffix.lower() not in (".tsx", ".ts", ".jsx", ".js"):
            continue
        try:
            txt = p.read_text(encoding="utf-8", errors="ignore")
            m = _RAW_FLAG_EMOJI_RE.search(txt)
            if m:
                hits.append(f"BROKEN_EMOJI_OR_TINY_TEXT:raw_flag_emoji_in:{p.name}")
        except Exception:
            pass
    return hits


def _check_bottom_black_void(mp4_path: Path, duration_sec: float) -> List[str]:
    """Fail-soft Pillow check flagging frames where the bottom 35% is pure dead unlit black void."""
    if duration_sec < 4.0:
        return []
    hits: List[str] = []
    for frac in (0.35, 0.55, 0.72):
        ts = duration_sec * frac
        tmp_path: Optional[Path] = None
        try:
            from PIL import Image, ImageStat

            with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as tf:
                tmp_path = Path(tf.name)
            r = subprocess.run(
                [_ffmpeg(), "-y", "-hide_banner", "-loglevel", "error", "-ss", f"{ts:.2f}", "-i", str(mp4_path), "-frames:v", "1", "-vf", "scale=72:128", str(tmp_path)],
                capture_output=True, text=True, timeout=15,
            )
            if r.returncode != 0 or not tmp_path.is_file() or tmp_path.stat().st_size == 0:
                continue
            with Image.open(tmp_path) as img:
                gray = img.convert("L")
                bottom = gray.crop((0, int(128 * 0.65), 72, 128))
                st = ImageStat.Stat(bottom)
                if float(st.mean[0]) < 5.5 and float(st.stddev[0]) < 4.0:
                    hits.append(f"DEAD_BLACK_VOID@{ts:.1f}s(mean={st.mean[0]:.1f})")
        except Exception:
            continue
        finally:
            if tmp_path is not None:
                tmp_path.unlink(missing_ok=True)
    return hits[:2]


def _check_source_mounts_outro(source_files: Sequence[Path]) -> Tuple[bool, str]:
    found_any = False
    for fp in source_files:
        p = Path(fp)
        if not p.is_file():
            continue
        found_any = True
        txt = p.read_text(encoding="utf-8", errors="ignore")
        if re.search(r"<LiveEditionBrand\b[^>]*showOutro\s*=\s*\{\s*false\s*\}", txt, re.I):
            return False, f"showOutro_disabled_in:{p.name}"
        if "LiveEditionBrand" in txt or "StudioKitEpisode" in txt or "V16CinemaEpisode" in txt:
            return True, f"outro_mounted_in:{p.name}"
        if p.suffix.lower() == ".json":
            try:
                obj = json.loads(txt)
                if isinstance(obj, dict) and float(obj.get("outro_tail_frames") or 0) >= 60:
                    return True, f"outro_tail_frames_in:{p.name}"
            except Exception:
                pass
    if not found_any:
        return True, "no_source_files_supplied"
    return False, "missing_LiveEditionBrand_or_StudioKitEpisode"


def _extract_frame_stats(mp4_path: Path, timestamp_sec: float) -> Optional[Tuple[float, float, List[int]]]:
    """Extract a 64x64 grayscale frame via ffmpeg and return (mean, stddev, pixels)."""
    tmp_path: Optional[Path] = None
    try:
        from PIL import Image, ImageStat

        with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as tf:
            tmp_path = Path(tf.name)
        r = subprocess.run(
            [
                _ffmpeg(), "-y", "-hide_banner", "-loglevel", "error",
                "-ss", f"{max(0.0, timestamp_sec):.3f}",
                "-i", str(mp4_path),
                "-frames:v", "1",
                "-vf", "scale=64:64",
                str(tmp_path),
            ],
            capture_output=True, text=True, timeout=20,
        )
        if r.returncode != 0 or not tmp_path.is_file() or tmp_path.stat().st_size == 0:
            return None
        with Image.open(tmp_path) as img:
            gray = img.convert("L")
            st = ImageStat.Stat(gray)
            return float(st.mean[0]), float(st.stddev[0]), list(gray.getdata())
    except Exception:
        return None
    finally:
        if tmp_path is not None:
            tmp_path.unlink(missing_ok=True)


def _probe_audio_quality(mp4_path: Path, duration_sec: float) -> Dict[str, Any]:
    """Run ffmpeg silencedetect & volumedetect (fail-soft if ffmpeg unavailable)."""
    out: Dict[str, Any] = {"checked": False, "dead_silences": [], "max_volume_db": None, "mean_volume_db": None}
    try:
        rs = subprocess.run(
            [
                _ffmpeg(), "-hide_banner", "-i", str(mp4_path),
                "-af", "silencedetect=noise=-40dB:d=1.8",
                "-vn", "-f", "null", "-",
            ],
            capture_output=True, text=True, timeout=25,
        )
        if rs.returncode == 0 or "silence_" in (rs.stderr or ""):
            out["checked"] = True
            cur_start: Optional[float] = None
            for ln in (rs.stderr or "").splitlines():
                ms = re.search(r"silence_start:\s*([0-9.]+)", ln)
                if ms:
                    cur_start = float(ms.group(1))
                    continue
                me = re.search(r"silence_end:\s*([0-9.]+)\s*\|\s*silence_duration:\s*([0-9.]+)", ln)
                if me:
                    end_t = float(me.group(1))
                    dur_t = float(me.group(2))
                    start_t = cur_start if cur_start is not None else max(0.0, end_t - dur_t)
                    cur_start = None
                    # Ignore opening 0.5s or final 2.6s outro silence tail
                    if dur_t >= 1.8 and start_t >= 0.5 and (duration_sec <= 0 or start_t < duration_sec - 2.6):
                        out["dead_silences"].append({"start": round(start_t, 2), "duration": round(dur_t, 2)})
    except Exception:
        pass

    try:
        rv = subprocess.run(
            [
                _ffmpeg(), "-hide_banner", "-i", str(mp4_path),
                "-af", "volumedetect",
                "-vn", "-f", "null", "-",
            ],
            capture_output=True, text=True, timeout=25,
        )
        err = rv.stderr or ""
        mm = re.search(r"max_volume:\s*(-?[0-9.]+)\s*dB", err)
        mn = re.search(r"mean_volume:\s*(-?[0-9.]+)\s*dB", err)
        if mm:
            out["max_volume_db"] = float(mm.group(1))
            out["checked"] = True
        if mn:
            out["mean_volume_db"] = float(mn.group(1))
    except Exception:
        pass
    return out


def _probe_black_frames(mp4_path: Path, duration_sec: float) -> List[Dict[str, float]]:
    """Detect mid-video black segments >= 1.2s."""
    hits: List[Dict[str, float]] = []
    try:
        r = subprocess.run(
            [
                _ffmpeg(), "-hide_banner", "-i", str(mp4_path),
                "-vf", "blackdetect=d=1.0:pix_th=0.06",
                "-an", "-f", "null", "-",
            ],
            capture_output=True, text=True, timeout=25,
        )
        for ln in (r.stderr or "").splitlines():
            m = re.search(r"black_start:([0-9.]+)\s+black_end:([0-9.]+)\s+black_duration:([0-9.]+)", ln)
            if m:
                st, en, bd = float(m.group(1)), float(m.group(2)), float(m.group(3))
                if bd >= 1.2 and (duration_sec <= 0 or st < duration_sec - 0.5):
                    hits.append({"start": round(st, 2), "end": round(en, 2), "duration": round(bd, 2)})
    except Exception:
        pass
    return hits


def run_deterministic_qa(
    mp4_path: Path,
    *,
    source_files: Optional[Sequence[Path]] = None,
    voice_duration_sec: Optional[float] = None,
    expected_outro_sec: float = 2.0,
) -> Dict[str, Any]:
    """Layer 1 objective checks (file, ffprobe streams/size/duration/fps, audio quality, black/frozen frames, outro mount)."""
    checks: Dict[str, bool] = {}
    failed: List[str] = []
    det_warnings: List[str] = []
    metrics: Dict[str, Any] = {}

    p = Path(mp4_path)
    if not p.is_file():
        return {"ok": False, "checks": {"file_exists": False}, "failed_checks": ["mp4_missing"], "warnings": [], "metrics": metrics}
    size_bytes = p.stat().st_size
    metrics["size_kb"] = round(size_bytes / 1024.0, 1)
    checks["size_ok"] = size_bytes >= 500 * 1024
    if not checks["size_ok"]:
        failed.append(f"mp4_too_small_{size_bytes // 1024}KB")

    dur = 0.0
    try:
        r = subprocess.run(
            [
                _ffprobe(), "-v", "error",
                "-show_entries", "stream=codec_type,width,height,r_frame_rate,avg_frame_rate:format=duration",
                "-of", "json", str(p),
            ],
            capture_output=True, text=True, timeout=30,
        )
        if r.returncode != 0 or not r.stdout.strip():
            checks["ffprobe_ok"] = False
            failed.append(f"ffprobe_failed_rc_{r.returncode}")
        else:
            info = json.loads(r.stdout)
            streams = info.get("streams") or []
            v_streams = [s for s in streams if str(s.get("codec_type") or "").lower() == "video"]
            a_streams = [s for s in streams if str(s.get("codec_type") or "").lower() == "audio"]
            checks["has_video"] = bool(v_streams)
            checks["has_audio"] = bool(a_streams)
            if not v_streams:
                failed.append("missing_video_stream")
            if not a_streams:
                failed.append("missing_audio_stream")
            if v_streams:
                w = int(v_streams[0].get("width") or 0)
                h = int(v_streams[0].get("height") or 0)
                metrics["dimensions"] = f"{w}x{h}"
                checks["dimensions_ok"] = (w, h) == (1080, 1920)
                if not checks["dimensions_ok"]:
                    failed.append(f"invalid_dimensions_{w}x{h}")
                fps = _parse_fps(str(v_streams[0].get("avg_frame_rate") or v_streams[0].get("r_frame_rate") or ""))
                if fps > 0:
                    metrics["fps"] = round(fps, 2)
                    checks["fps_ok"] = 24.0 <= fps <= 60.5
                    if not checks["fps_ok"]:
                        failed.append(f"invalid_fps_{fps:.1f}")
            dur = float((info.get("format") or {}).get("duration") or 0.0)
            metrics["duration_sec"] = round(dur, 2)
            checks["duration_ok"] = dur >= 10.0
            if not checks["duration_ok"]:
                failed.append(f"duration_too_short_{dur:.2f}s")
    except Exception as exc:
        checks["ffprobe_ok"] = False
        failed.append(f"ffprobe_exception_{type(exc).__name__}")

    if voice_duration_sec is not None and dur > 0:
        min_expected = float(voice_duration_sec) + float(expected_outro_sec) - 0.5
        metrics["min_expected_dur_sec"] = round(min_expected, 2)
        checks["outro_tail_duration_ok"] = dur >= min_expected
        if not checks["outro_tail_duration_ok"]:
            failed.append(f"outro_tail_truncated({dur:.1f}s<{min_expected:.1f}s)")

    if source_files:
        src_ok, src_info = _check_source_mounts_outro(source_files)
        checks["source_mounts_outro"] = src_ok
        metrics["source_outro_check"] = src_info
        if not src_ok:
            failed.append(src_info)
        flag_hits = _check_source_broken_flag_emojis(source_files)
        checks["no_raw_flag_emojis"] = len(flag_hits) == 0
        failed.extend(flag_hits)

    if checks.get("has_audio"):
        aq = _probe_audio_quality(p, dur)
        if aq.get("checked"):
            if aq.get("max_volume_db") is not None:
                metrics["max_volume_db"] = aq["max_volume_db"]
            if aq.get("mean_volume_db") is not None:
                metrics["mean_volume_db"] = aq["mean_volume_db"]
            dead_s = aq.get("dead_silences") or []
            metrics["dead_silences"] = dead_s
            checks["no_dead_silence"] = len(dead_s) == 0
            if dead_s:
                failed.append(f"dead_silence_detected({dead_s[0]['duration']:.1f}s@{dead_s[0]['start']:.1f}s)")
            max_db = aq.get("max_volume_db")
            mean_db = aq.get("mean_volume_db")
            if max_db is not None and max_db < -35.0:
                checks["no_audio_clipping"] = False
                failed.append(f"audio_near_silent(max={max_db:.1f}dB)")
            elif max_db is not None and mean_db is not None and max_db > -0.1 and mean_db > -8.0:
                checks["no_audio_clipping"] = True
                det_warnings.append(f"audio_hot_master(max={max_db:.1f}dB,mean={mean_db:.1f}dB)")
            else:
                checks["no_audio_clipping"] = True

    if dur >= 2.0 and checks.get("has_video"):
        black_segs = _probe_black_frames(p, dur)
        metrics["black_segments"] = black_segs
        checks["no_mid_black_frames"] = len(black_segs) == 0
        if black_segs:
            failed.append(f"mid_black_frame({black_segs[0]['duration']:.1f}s@{black_segs[0]['start']:.1f}s)")
        void_hits = _check_bottom_black_void(p, dur)
        checks["no_dead_black_void_det"] = len(void_hits) == 0
        if void_hits:
            metrics["dead_black_void_frames"] = void_hits
            failed.extend(void_hits)

        end_stats = _extract_frame_stats(p, max(0.2, dur - 0.7))
        if end_stats is not None:
            mean_v, std_v, end_px = end_stats
            metrics["end_frame_luma_mean"] = round(mean_v, 1)
            metrics["end_frame_luma_std"] = round(std_v, 1)
            is_non_black = (mean_v >= 18.0 and std_v >= 10.0)
            checks["non_black_ending"] = is_non_black
            if not is_non_black:
                failed.append(f"MISSING_OR_FROZEN_OUTRO:black_or_blank_ending(mean={mean_v:.1f},std={std_v:.1f})")

            if dur >= 4.0:
                prev_stats = _extract_frame_stats(p, max(0.1, dur - 2.6))
                if prev_stats is not None:
                    _, _, prev_px = prev_stats
                    mad = sum(abs(a - b) for a, b in zip(prev_px, end_px)) / float(max(1, len(end_px)))
                    metrics["tail_2_6s_mad"] = round(mad, 2)
                    checks["no_long_frozen_tail_det"] = mad >= 1.2
                    if not checks["no_long_frozen_tail_det"]:
                        failed.append(f"MISSING_OR_FROZEN_OUTRO:frozen_tail_2_5s(mad={mad:.2f})")

        flick = _probe_temporal_flicker(p, dur)
        metrics["temporal_flicker"] = flick
        if flick.get("checked") and flick.get("flagged"):
            checks["no_high_flicker_or_grain_det"] = False
            failed.append(f"HIGH_FLICKER_OR_GRAIN(mean={flick.get('mean_abs_diff')},std={flick.get('std_abs_diff')})")
        elif flick.get("checked"):
            checks["no_high_flicker_or_grain_det"] = True

    return {
        "ok": len(failed) == 0,
        "checks": checks,
        "failed_checks": failed,
        "warnings": det_warnings,
        "metrics": metrics,
    }


def _extract_claim_text_from_tsx(tsx_text: str) -> str:
    hits: List[str] = []
    for m in _TSX_CLAIM_PROP_RE.finditer(tsx_text or ""):
        val = m.group(2).strip()
        if val and not re.match(r"^(?:https?://|#|rgb|rgba|hsl|var\(|calc\()", val, re.I):
            hits.append(val)
    return "\n".join(hits)


def _normalize_number_token(raw: str) -> str:
    m = re.search(r"\d[\d,]*(?:\.\d+)?", str(raw or ""))
    if not m:
        return ""
    return m.group(0).replace(",", "").lstrip("0") or "0"


def cross_check_facts_against_sources(
    source_paths: Optional[Sequence[Path]] = None,
    *,
    script_paths: Optional[Sequence[Path]] = None,
    audit_path: Optional[Path] = None,
    source_text_override: str = "",
    script_text_override: str = "",
) -> Dict[str, Any]:
    """Cross-check stats, currency ($/₹), percentages, and 20xx years against verified source docs."""
    src_chunks: List[str] = []
    src_names: List[str] = []
    if source_text_override.strip():
        src_chunks.append(source_text_override.strip())
        src_names.append("inline_sources")
    for sp in (source_paths or []):
        p = Path(sp)
        if p.is_file():
            try:
                src_chunks.append(p.read_text(encoding="utf-8", errors="ignore")[:120_000])
                src_names.append(p.name)
            except Exception:
                pass
    if audit_path is not None and Path(audit_path).is_file():
        try:
            audit_raw = Path(audit_path).read_text(encoding="utf-8", errors="ignore")[:120_000]
            src_chunks.append(audit_raw)
            src_names.append(Path(audit_path).name)
        except Exception:
            pass

    source_blob = "\n".join(src_chunks)
    if len(source_blob.strip()) < 60:
        return {
            "checked": False,
            "sources_loaded": src_names,
            "supported_count": 0,
            "unsupported_claims": [],
            "facts_score": 16,
            "note": "fact_sources_not_supplied",
        }

    claim_chunks: List[str] = []
    if script_text_override.strip():
        claim_chunks.append(script_text_override.strip())
    for cp in (script_paths or []):
        p = Path(cp)
        if not p.is_file():
            continue
        try:
            raw = p.read_text(encoding="utf-8", errors="ignore")[:120_000]
            if p.suffix.lower() in (".tsx", ".ts", ".jsx", ".js"):
                extracted = _extract_claim_text_from_tsx(raw)
                if extracted:
                    claim_chunks.append(extracted)
                sib_timings = p.parent / "timings.json"
                if sib_timings.is_file():
                    t_raw = sib_timings.read_text(encoding="utf-8", errors="ignore")[:120_000]
                    try:
                        t_obj = json.loads(t_raw)
                        t_texts: List[str] = []
                        if isinstance(t_obj, dict):
                            for b in (t_obj.get("beats") or []):
                                if isinstance(b, dict):
                                    for fk in ("headline", "caption_text", "narration", "text"):
                                        if b.get(fk):
                                            t_texts.append(str(b[fk]))
                            for c in (t_obj.get("captions") or []):
                                if isinstance(c, dict) and c.get("text"):
                                    t_texts.append(str(c["text"]))
                        if t_texts:
                            claim_chunks.append("\n".join(t_texts))
                    except Exception:
                        pass
            else:
                claim_chunks.append(raw)
        except Exception:
            pass

    claim_blob = "\n".join(claim_chunks).strip()
    if not claim_blob:
        return {
            "checked": True,
            "sources_loaded": src_names,
            "supported_count": 0,
            "unsupported_claims": [],
            "facts_score": 18,
            "note": "no_claim_text_to_compare",
        }

    norm_src = re.sub(r",", "", source_blob.lower())
    src_nums = set(re.findall(r"\d+(?:\.\d+)?", norm_src))

    claims: List[str] = []
    seen_c: set = set()
    for m in _CLAIM_STAT_RE.finditer(claim_blob):
        tok = re.sub(r"\s+", " ", m.group(0)).strip()
        if _IGNORE_SMALL_PCT_RE.match(tok):
            continue
        lk = tok.lower()
        if lk not in seen_c:
            seen_c.add(lk)
            claims.append(tok)

    unsupported: List[str] = []
    supported = 0
    for tok in claims[:30]:
        num = _normalize_number_token(tok)
        if not num:
            continue
        if num in norm_src or num in src_nums:
            supported += 1
        else:
            unsupported.append(f"ungrounded_stat:{tok}")

    # Check 20xx years mentioned in claims (allow current/last year if missing only if minor? No, flag clearly if missing from sources)
    src_years = set(_YEAR_RE.findall(source_blob))
    for yr in sorted(set(_YEAR_RE.findall(claim_blob))):
        if src_years and yr not in src_years and yr not in ("2026", "2027"):
            unsupported.append(f"ungrounded_year:{yr}")

    penalty = min(16, len(unsupported) * 5)
    return {
        "checked": True,
        "sources_loaded": src_names,
        "supported_count": supported,
        "unsupported_claims": unsupported[:6],
        "facts_score": max(0, 20 - penalty),
        "note": "ok" if not unsupported else f"{len(unsupported)}_unsupported_claims",
    }


def fetch_benchmark_thumbnails(
    niche: str = "",
    creator: str = "",
    env: Optional[Dict[str, str]] = None,
    limit: int = 3,
) -> Dict[str, Any]:
    """Fetch up to 2-3 Top-30 creator thumbnails from `system_settings.watchlist_intel_feed` (fail-soft offline)."""
    empty: Dict[str, Any] = {"refs": [], "images": []}
    if not env:
        return empty
    sb_url = str(env.get("SUPABASE_URL") or "").strip().rstrip("/")
    sb_key = str(env.get("SUPABASE_SERVICE_ROLE_KEY") or env.get("SUPABASE_KEY") or "").strip()
    if not (sb_url and sb_key):
        return empty
    try:
        r = httpx.get(
            f"{sb_url}/rest/v1/system_settings?key=eq.watchlist_intel_feed&select=value_json&limit=1",
            headers={"apikey": sb_key, "Authorization": f"Bearer {sb_key}"},
            timeout=8.0,
        )
        if r.status_code != 200:
            return empty
        rows = r.json()
        feed = rows[0].get("value_json") if (isinstance(rows, list) and rows and isinstance(rows[0], dict)) else None
        if not isinstance(feed, list) or not feed:
            return empty
    except Exception:
        return empty

    n_low = str(niche or "").strip().lower()
    c_low = str(creator or "").strip().lower().lstrip("@")

    def _score_item(it: Dict[str, Any]) -> Tuple[int, str]:
        sc = 0
        it_n = str(it.get("niche") or "").strip().lower()
        it_h = str(it.get("handle") or "").strip().lower().lstrip("@")
        it_c = str(it.get("creator_name") or "").strip().lower()
        if c_low and (c_low in it_h or c_low in it_c):
            sc += 5
        if n_low and it_n == n_low:
            sc += 3
        elif n_low and (n_low.split("_")[0] in it_n):
            sc += 1
        return sc, str(it.get("published_at") or "")

    candidates = filter_exact_niche_benchmarks(
        [
            it for it in feed
            if isinstance(it, dict) and str(it.get("thumbnail_url") or "").startswith("https://")
        ],
        niche=niche,
    )
    candidates.sort(key=_score_item, reverse=True)

    refs: List[Dict[str, str]] = []
    images: List[bytes] = []
    seen_creators: set = set()
    for it in candidates:
        if len(refs) >= max(1, int(limit or 3)):
            break
        ckey = str(it.get("handle") or it.get("creator_name") or "").strip().lower()
        if ckey and ckey in seen_creators and len(candidates) > limit:
            continue
        t_url = str(it.get("thumbnail_url") or "").strip()
        try:
            tr = httpx.get(t_url, timeout=6.0, follow_redirects=True)
            if tr.status_code != 200 or not tr.content or len(tr.content) > 350_000:
                continue
            ct = str(tr.headers.get("content-type") or "").lower()
            if "image/" not in ct and not t_url.lower().endswith((".jpg", ".jpeg", ".png", ".webp")):
                continue
            images.append(tr.content)
            refs.append({
                "creator": str(it.get("creator_name") or "")[:60],
                "handle": str(it.get("handle") or "")[:40],
                "title": str(it.get("title") or "")[:100],
                "niche": str(it.get("niche") or "")[:40],
                "thumbnail_url": t_url,
            })
            if ckey:
                seen_creators.add(ckey)
        except Exception:
            continue
    return {"refs": refs, "images": images}


def extract_key_qa_frames(mp4_path: Path, out_dir: Path) -> List[Path]:
    """Sample key frames across the video, always including the final 2.5 seconds."""
    p = Path(mp4_path)
    out_dir.mkdir(parents=True, exist_ok=True)
    dur = 0.0
    try:
        r = subprocess.run(
            [_ffprobe(), "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(p)],
            capture_output=True, text=True, timeout=15,
        )
        dur = float((r.stdout or "0").strip() or 0.0)
    except Exception:
        dur = 0.0
    if dur <= 1.0:
        return []
    marks = [
        ("start", 0.3),
        ("q25", dur * 0.25),
        ("q50", dur * 0.50),
        ("q75", dur * 0.75),
        ("outro_22", max(0.5, dur - 2.2)),
        ("outro_10", max(0.5, dur - 1.0)),
        ("outro_03", max(0.5, dur - 0.3)),
    ]
    out_paths: List[Path] = []
    for label, ts in marks:
        dest = out_dir / f"qa_{label}.jpg"
        try:
            subprocess.run(
                [_ffmpeg(), "-y", "-hide_banner", "-loglevel", "error", "-ss", f"{ts:.2f}", "-i", str(p), "-frames:v", "1", "-q:v", "4", str(dest)],
                capture_output=True, timeout=15,
            )
            if dest.is_file() and dest.stat().st_size > 1000:
                out_paths.append(dest)
        except Exception:
            continue
    return out_paths


def _clamp_int(val: Any, lo: int, hi: int, fallback: int) -> int:
    try:
        return max(lo, min(hi, int(round(float(val)))))
    except Exception:
        return fallback


def evaluate_qa_gate_result(
    det_result: Dict[str, Any],
    visual_qa_json: Optional[Dict[str, Any]],
    *,
    fact_check: Optional[Dict[str, Any]] = None,
    benchmark_refs: Optional[Sequence[Dict[str, Any]]] = None,
    min_score: int = DEFAULT_BOSS_QA_MIN_SCORE,
    niche: str = "",
    is_evergreen_bank: bool = False,
    format_id: str = "",
    timeline_obj: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Combine objective FFmpeg/FFprobe, fact cross-check, and visual rubric into Boss QA verdict."""
    det_failed = list(det_result.get("failed_checks") or [])
    det_warns = list(det_result.get("warnings") or [])
    critical_defects: List[str] = list(det_failed)
    warnings: List[str] = list(det_warns)
    fix_instructions: List[str] = []
    rubric: Dict[str, Any] = {}
    bench_list = filter_exact_niche_benchmarks(benchmark_refs, niche=niche)

    # Fact cross-check integration
    fc = fact_check if isinstance(fact_check, dict) else {"checked": False, "unsupported_claims": [], "facts_score": 16}
    unsupported = [str(x) for x in (fc.get("unsupported_claims") or []) if str(x).strip()]
    for u in unsupported:
        critical_defects.append(u)
        fix_instructions.append(f"Verify or remove unsupported claim: {u}")
    if not fc.get("checked") and fc.get("note") == "fact_sources_not_supplied":
        warnings.append("fact_sources_not_supplied")

    if not bench_list:
        warnings.append("benchmark_refs_unavailable_offline_or_empty")

    # Technical deterministic baseline (0-20)
    tech_score = max(0, 20 - len(det_failed) * 6 - len(det_warns) * 2)
    facts_score = _clamp_int(fc.get("facts_score"), 0, 20, 16)
    visuals_score = 8
    benchmark_score = 8
    script_score = 8

    fix_instruction = ""
    if not isinstance(visual_qa_json, dict):
        critical_defects.append("visual_qa_unverified")
        fix_instructions.append("Re-run qa_gate.py with active GEMINI_API_KEY/GEMINI_API_KEYS to complete multimodal Boss QA.")
    else:
        has_outro = visual_qa_json.get("has_brand_outro") is True
        has_hook = visual_qa_json.get("has_hook_in_3s")
        real_media_pct = float(visual_qa_json.get("real_media_pct")) if visual_qa_json.get("real_media_pct") is not None else -1.0
        depth3d_pct = float(visual_qa_json.get("depth3d_pct")) if visual_qa_json.get("depth3d_pct") is not None else -1.0
        real_3d_pct = float(visual_qa_json.get("real_3d_pct")) if visual_qa_json.get("real_3d_pct") is not None else -1.0
        max_ai = int(visual_qa_json.get("max_consecutive_ai") if visual_qa_json.get("max_consecutive_ai") is not None else 99)
        real_faces = visual_qa_json.get("real_faces_for_quotes")
        no_slop = visual_qa_json.get("no_empty_podium_slop")
        readable = visual_qa_json.get("mobile_text_readable")
        no_overlap = visual_qa_json.get("no_text_overlap_or_clip")
        no_frozen = visual_qa_json.get("no_long_frozen_tail")
        entity_ok = visual_qa_json.get("entity_photos_match")
        no_prim_3d = visual_qa_json.get("no_primitive_3d")
        no_void = visual_qa_json.get("no_dead_black_void")
        emoji_text_ok = visual_qa_json.get("no_broken_emoji_or_tiny_text")
        no_flicker = visual_qa_json.get("no_high_flicker_or_grain")
        no_choppy = visual_qa_json.get("no_choppy_news_pacing")
        audio_bal = visual_qa_json.get("audio_balanced")
        fix_instruction = str(visual_qa_json.get("fix_instruction") or "").strip()

        combined_media_pct = -1.0
        if real_media_pct >= 0 or depth3d_pct >= 0 or real_3d_pct >= 0:
            combined_media_pct = min(
                100.0,
                max(0.0, real_media_pct) + max(0.0, depth3d_pct) + max(0.0, real_3d_pct),
            )
        effective_3d_pct = -1.0
        if real_3d_pct >= 0 or depth3d_pct >= 0:
            effective_3d_pct = min(100.0, max(0.0, real_3d_pct) + max(0.0, depth3d_pct))

        raw_sub = visual_qa_json.get("subscores") if isinstance(visual_qa_json.get("subscores"), dict) else {}
        if raw_sub:
            tech_score = min(tech_score, _clamp_int(raw_sub.get("technical"), 0, 20, tech_score))
            facts_score = min(facts_score, _clamp_int(raw_sub.get("facts"), 0, 20, facts_score))
            visuals_score = _clamp_int(raw_sub.get("visuals"), 0, 25, 20 if (no_slop and readable) else 10)
            benchmark_score = _clamp_int(raw_sub.get("benchmark"), 0, 20, 16)
            script_score = _clamp_int(raw_sub.get("script"), 0, 15, 12)
        else:
            # Backwards-compat scoring when legacy rubric JSON lacks `subscores`
            visuals_score = 22
            if no_slop is False:
                visuals_score -= 9
            if readable is False or no_overlap is False:
                visuals_score -= 8
            if real_faces is False:
                visuals_score -= 6
            if max_ai > 2:
                visuals_score -= 5
            visuals_score = max(0, visuals_score)
            benchmark_score = 17 if (combined_media_pct >= 80.0 or combined_media_pct < 0) else 12
            script_score = 13 if has_outro and no_frozen is not False and has_hook is not False else 9

        rubric = {
            "has_brand_outro": has_outro,
            "has_hook_in_3s": has_hook,
            "real_media_pct": real_media_pct,
            "depth3d_pct": depth3d_pct,
            "real_3d_pct": real_3d_pct,
            "effective_3d_pct": effective_3d_pct,
            "combined_media_pct": combined_media_pct,
            "max_consecutive_ai": max_ai,
            "real_faces_for_quotes": real_faces,
            "no_empty_podium_slop": no_slop,
            "mobile_text_readable": readable,
            "no_text_overlap_or_clip": no_overlap,
            "no_long_frozen_tail": no_frozen,
            "entity_photos_match": entity_ok,
            "no_primitive_3d": no_prim_3d,
            "no_dead_black_void": no_void,
            "no_broken_emoji_or_tiny_text": emoji_text_ok,
            "no_high_flicker_or_grain": no_flicker,
            "no_choppy_news_pacing": no_choppy,
            "audio_balanced": audio_bal,
            "defects": [str(d) for d in (visual_qa_json.get("defects") or [])[:6]],
        }

        if not has_outro:
            critical_defects.append("MISSING_OR_FROZEN_OUTRO")
            fix_instructions.append("Mount animated Newspaper Exclusive LiveEditionBrand outro (1.8-2.5s) cleanly at end.")
        if has_hook is False:
            critical_defects.append("NO_HOOK_IN_3S")
            fix_instructions.append("Beat 1: Replace opening with a sharp question/shock/alert hook inside 0-3s.")
        if entity_ok is False:
            critical_defects.append("WRONG_ENTITY_PHOTO")
            fix_instructions.append("Replace mismatched photo/building/logo with verified photo matching the beat's exact entity.")
        if no_overlap is False:
            critical_defects.append("TEXT_OVERLAP_OR_CLIP")
            fix_instructions.append("Fix overlapping/clipped headline, callout, or stamp inside safe 9:16 margins.")
        if no_flicker is False:
            critical_defects.append("HIGH_FLICKER_OR_GRAIN")
            fix_instructions.append("Stabilize flickering frames / reduce grain overlay opacity on affected beat(s).")
        if no_choppy is False:
            critical_defects.append("CHOPPY_NEWS_PACING")
            fix_instructions.append("Replace stiff bulletin cuts with 3-4 flowing narrative paragraphs and continuous beat motion.")
        if audio_bal is False:
            critical_defects.append("AUDIO_IMBALANCE")
            fix_instructions.append("Re-run scripts/audio_mixer.py two-pass loudnorm (Narrator -14 LUFS, BGM -28 LUFS).")
        if no_prim_3d is False:
            critical_defects.append("PRIMITIVE_3D_REJECT")
            fix_instructions.append("Replace bare flat RoundedBox slabs/spheres with Blender 5.3 GLB/diorama, R3F GLB/data rig, or depth3d_engine parallax.")
        if no_void is False:
            critical_defects.append("DEAD_BLACK_VOID")
            fix_instructions.append("Fill >= 65-75% of 1080x1920 vertical frame with hero visual + lit background.")
        if emoji_text_ok is False:
            critical_defects.append("BROKEN_EMOJI_OR_TINY_TEXT")
            fix_instructions.append("Replace raw Unicode flag emojis with inline SVG/badge text and enforce callouts >= 26px.")
        # Combined media quota: real_media_pct + depth3d_pct + real_3d_pct >= 80%
        if combined_media_pct >= 0 and combined_media_pct < 80.0:
            critical_defects.append(f"LOW_COMBINED_MEDIA_RATIO({combined_media_pct:.0f}%<80%)")
            fix_instructions.append("Raise real_media_pct + depth3d_pct + real_3d_pct to >= 80% (use verified photos, clips, or depth3d parallax).")
        requires_3d_quota = bool(is_evergreen_bank) or (str(niche or "").strip().lower() in EXPLAINER_3D_NICHES)
        if requires_3d_quota and 0 <= effective_3d_pct < 40.0 and (combined_media_pct < 80.0):
            critical_defects.append(f"LOW_REAL_3D_RATIO({effective_3d_pct:.0f}%<40%)")
            fix_instructions.append("Increase animated 3D + depth3d parallax duration to >= 40% (static AI stills do NOT count).")
        if no_slop is False:
            critical_defects.append("no_empty_podium_slop=false")
            fix_instructions.append("Replace empty glowing arches/podiums with real editorial subject or fetched 3D hero prop.")
        if readable is False:
            critical_defects.append("mobile_text_readable=false")
            fix_instructions.append("Increase text contrast/font size and remove overlapping/clipped labels.")
        if no_frozen is False:
            critical_defects.append("MISSING_OR_FROZEN_OUTRO:frozen_tail")
            fix_instructions.append("Trim closing CTA to <= 3.5s and add continuous motion on the 1.8-2.5s animated outro.")
        if real_faces is False:
            critical_defects.append("real_faces_for_quotes=false")
            fix_instructions.append("Replace plain monogram/initial avatar with verified real face photo of the quoted person.")
        if max_ai > 2:
            critical_defects.append(f"max_consecutive_ai={max_ai}>2")
            fix_instructions.append("Break consecutive AI stills with verified editorial photos, VideoClipBeat, or depth3d parallax.")
        if 0 <= real_media_pct < 45.0 and combined_media_pct < 80.0:
            warnings.append(f"real_media_pct={real_media_pct:.0f}%<45%")

        for cd in (visual_qa_json.get("critical_defects") or [])[:6]:
            cds = str(cd).strip()
            if cds and cds not in critical_defects:
                critical_defects.append(cds)
        for wn in (visual_qa_json.get("warnings") or [])[:6]:
            wns = str(wn).strip()
            if wns and wns not in warnings:
                warnings.append(wns)
        for fi in (visual_qa_json.get("fix_instructions") or [])[:6]:
            fis = str(fi).strip()
            if fis and fis not in fix_instructions:
                fix_instructions.append(fis)

        if rubric["defects"] and visual_qa_json.get("ok") is False and not any(
            x in critical_defects for x in ("has_brand_outro=false", "no_empty_podium_slop=false", "mobile_text_readable=false", "no_long_frozen_tail=false")
        ):
            critical_defects.append("visual_defects:" + "; ".join(rubric["defects"][:3]))

    if fix_instruction and fix_instruction not in fix_instructions:
        fix_instructions.insert(0, fix_instruction)

    # v16.1 strict runtime, layout & fake-badge gates (MUST run before score cap / verdict!)
    det_dur = float((det_result.get("metrics") or {}).get("duration_sec") or 0.0)
    tl_qa = check_v16_timeline_qa(timeline_obj, det_dur, format_id=format_id)
    for df in tl_qa["defects"]:
        if df not in critical_defects:
            critical_defects.append(df)
    for fx in tl_qa["fix_instructions"]:
        if fx not in fix_instructions:
            fix_instructions.append(fx)
    for sb in ((det_result.get("metrics") or {}).get("static_beats") or []):
        if isinstance(sb, dict) and sb.get("beat"):
            bnum = int(sb["beat"])
            critical_defects.append(f"STATIC_BEAT_FROZEN(beat={bnum},mad={sb.get('mad')})")
            fix_instructions.append(f"Beat {bnum}: Replace frozen static frame with depth3d parallax or continuous Ken Burns motion.")

    # Deduplicate cleanly while preserving order
    critical_defects = list(dict.fromkeys(x for x in critical_defects if x))
    warnings = list(dict.fromkeys(x for x in warnings if x))
    fix_instructions = list(dict.fromkeys(x for x in fix_instructions if x))

    subscores = {
        "technical": tech_score,
        "facts": facts_score,
        "visuals": visuals_score,
        "benchmark": benchmark_score,
        "script": script_score,
    }
    boss_qa_score = max(0, min(100, sum(subscores.values())))
    # Hard penalty cap whenever fatal defects exist so defective videos never show 90+
    if critical_defects:
        boss_qa_score = min(boss_qa_score, 74 if "visual_qa_unverified" in critical_defects else 79)

    min_sc = _clamp_int(min_score, 0, 100, DEFAULT_BOSS_QA_MIN_SCORE)
    passes_boss = (len(critical_defects) == 0) and (boss_qa_score >= min_sc)
    if passes_boss:
        verdict = "PASS"
        comp_status = "PASS"
    elif len(critical_defects) == 0 and boss_qa_score >= 65:
        verdict = "WARN"
        comp_status = "WARN"
    else:
        verdict = "FAIL"
        comp_status = "QA_FAILED"

    failing_beats = _extract_failing_beats(visual_qa_json, critical_defects, fix_instructions)
    if tl_qa["failing_beats"]:
        failing_beats = sorted(set(failing_beats) | set(tl_qa["failing_beats"]))

    return {
        "ok": passes_boss,
        "qa_status": "qa_pass" if passes_boss else "qa_failed",
        "verdict": verdict,
        "compliance_status": comp_status,
        "boss_qa_score": boss_qa_score,
        "boss_qa_min_score": min_sc,
        "format_id": tl_qa["format_id"],
        "subscores": subscores,
        "critical_defects": critical_defects,
        "warnings": warnings,
        "fix_instructions": fix_instructions,
        "failing_beats": failing_beats,
        "benchmark_refs": bench_list,
        "hard_failed": critical_defects,
        "rubric": rubric,
        "det": det_result,
        "fact_check": fc,
        "fix_instruction": fix_instructions[0] if fix_instructions else ("; ".join(critical_defects) if critical_defects else ""),
    }


def build_compact_compliance_summary(report: Dict[str, Any]) -> Dict[str, Any]:
    """Compact Boss QA payload safe to merge directly into `episode_queue.compliance_json`."""
    return {
        "qa_status": report.get("qa_status"),
        "verdict": report.get("verdict"),
        "boss_qa_score": int(report.get("boss_qa_score") or 0),
        "boss_qa_min_score": int(report.get("boss_qa_min_score") or DEFAULT_BOSS_QA_MIN_SCORE),
        "subscores": report.get("subscores") or {},
        "critical_defects": list(report.get("critical_defects") or [])[:6],
        "warnings": list(report.get("warnings") or [])[:6],
        "fix_instructions": list(report.get("fix_instructions") or [])[:6],
        "failing_beats": list(report.get("failing_beats") or [])[:10],
        "benchmark_refs": [
            {"creator": r.get("creator"), "handle": r.get("handle"), "title": r.get("title")}
            for r in (report.get("benchmark_refs") or [])[:3]
        ],
    }


def run_visual_qa_rubric(
    frame_paths: Sequence[Path],
    env: Dict[str, str],
    *,
    benchmark_images: Optional[Sequence[bytes]] = None,
    benchmark_refs: Optional[Sequence[Dict[str, Any]]] = None,
    source_excerpt: str = "",
    niche: str = "",
) -> Optional[Dict[str, Any]]:
    """Run Layer 3 Gemini Vision rubric across sampled frames + optional Top-30 benchmark refs (fail-soft -> None)."""
    valid_paths = [Path(fp) for fp in frame_paths if Path(fp).is_file()][:8]
    if not valid_paths:
        return None
    raw_keys = [k.strip() for k in str(env.get("GEMINI_API_KEYS") or "").split(",") if k.strip()]
    prim = str(env.get("GEMINI_API_KEY") or "").strip()
    if prim and prim not in raw_keys:
        raw_keys.insert(0, prim)
    if not raw_keys:
        return None

    prompt_parts = [RUBRIC_PROMPT]
    if niche:
        prompt_parts.append(f"\nEpisode niche: {niche}")
    if benchmark_refs:
        ref_lines = [f"- {r.get('creator') or r.get('handle')}: {r.get('title')}" for r in benchmark_refs[:3]]
        prompt_parts.append("\nAttached Top-30 creator benchmark thumbnails (compare scroll-stop polish & framing):\n" + "\n".join(ref_lines))
    if source_excerpt.strip():
        prompt_parts.append("\nVerified source excerpt (cross-check visible claims/headlines):\n" + source_excerpt.strip()[:1200])

    parts: List[Dict[str, Any]] = [{"text": "\n".join(prompt_parts)}]
    for fp in valid_paths:
        parts.append({"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(fp.read_bytes()).decode("ascii")}})
    for img_b in (benchmark_images or [])[:3]:
        if img_b:
            parts.append({"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(img_b).decode("ascii")}})

    for model in ("gemini-3.5-flash-lite", "gemini-flash-lite-latest", "gemini-2.5-flash-lite"):
        for key in raw_keys[:3]:
            try:
                r = httpx.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}",
                    json={
                        "contents": [{"parts": parts}],
                        "generationConfig": {"temperature": 0.1, "responseMimeType": "application/json", "maxOutputTokens": 900},
                    },
                    timeout=35.0,
                )
                if r.status_code != 200:
                    continue
                txt = "".join(p.get("text", "") for p in ((r.json().get("candidates") or [{}])[0].get("content", {}).get("parts") or []))
                parsed = json.loads(txt)
                if isinstance(parsed, dict):
                    return parsed
            except Exception:
                continue
    return None


def _resolve_min_score(cli_val: Optional[int], env: Dict[str, str]) -> int:
    if cli_val is not None:
        return _clamp_int(cli_val, 0, 100, DEFAULT_BOSS_QA_MIN_SCORE)
    try:
        from studio_v14 import job_queue

        raw = job_queue.get_setting("boss_qa_min_score", DEFAULT_BOSS_QA_MIN_SCORE, env=env)
        return _clamp_int(raw, 0, 100, DEFAULT_BOSS_QA_MIN_SCORE)
    except Exception:
        return DEFAULT_BOSS_QA_MIN_SCORE


def _write_report_file(report: Dict[str, Any], out_path: Path) -> None:
    try:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass


def main() -> int:
    ap = argparse.ArgumentParser(description="Boss QA Gate & Visual Benchmarking for Newspaper Exclusive episodes")
    ap.add_argument("--mp4", required=True)
    ap.add_argument("--tsx", action="append", default=[])
    ap.add_argument("--voice-sec", type=float, default=None)
    ap.add_argument("--sheet", action="append", default=[])
    ap.add_argument("--sources", action="append", default=[])
    ap.add_argument("--dossier", default="")
    ap.add_argument("--audit", default="")
    ap.add_argument("--niche", default="")
    ap.add_argument("--evergreen", action="store_true")
    ap.add_argument("--creator", default="")
    ap.add_argument("--min-score", type=int, default=None)
    ap.add_argument("--report-out", default="")
    ap.add_argument("--timeline", default="")
    ap.add_argument("--format-id", default="")
    ap.add_argument("--queue-id", type=int, default=0)
    ap.add_argument("--skip-vision", action="store_true")
    args = ap.parse_args()

    from boardroom_engine.brains import load_env

    mp4_p = Path(args.mp4)
    timeline_obj: Optional[Dict[str, Any]] = None
    tl_cand = Path(args.timeline) if args.timeline else (mp4_p.parent / "timeline.json")
    if tl_cand.is_file():
        try:
            loaded_tl = json.loads(tl_cand.read_text(encoding="utf-8"))
            if isinstance(loaded_tl, dict):
                timeline_obj = loaded_tl
        except Exception:
            pass
    eff_fmt = str(args.format_id or (timeline_obj or {}).get("format_id") or "").strip().lower()
    src_paths: List[Path] = [Path(x) for x in args.sources if x]
    if args.dossier:
        src_paths.append(Path(args.dossier))
    audit_p = Path(args.audit) if args.audit else None
    tsx_paths = [Path(x) for x in args.tsx if x]

    det = run_deterministic_qa(
        mp4_p,
        source_files=tsx_paths,
        voice_duration_sec=args.voice_sec,
    )
    if timeline_obj and det.get("metrics", {}).get("duration_sec"):
        frozen_b = _probe_static_beats(mp4_p, timeline_obj, float(det["metrics"]["duration_sec"]))
        if frozen_b:
            det["metrics"]["static_beats"] = frozen_b
            det["ok"] = False
            for fb in frozen_b:
                det["failed_checks"].append(f"STATIC_BEAT_FROZEN(beat={fb['beat']},mad={fb['mad']})")
    fact_check = cross_check_facts_against_sources(
        src_paths,
        script_paths=tsx_paths,
        audit_path=audit_p,
    )

    report_path = Path(args.report_out) if args.report_out else (mp4_p.parent / "qa_gate_report.json")
    if args.skip_vision:
        out = {
            "ok": det["ok"] and not fact_check.get("unsupported_claims"),
            "qa_status": "qa_pass" if (det["ok"] and not fact_check.get("unsupported_claims")) else "qa_failed",
            "verdict": "PASS" if (det["ok"] and not fact_check.get("unsupported_claims")) else "FAIL",
            "hard_failed": list(det["failed_checks"]) + list(fact_check.get("unsupported_claims") or []),
            "critical_defects": list(det["failed_checks"]) + list(fact_check.get("unsupported_claims") or []),
            "det": det,
            "fact_check": fact_check,
        }
        _write_report_file(out, report_path)
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 0 if out["ok"] else 2

    env = load_env()
    min_score = _resolve_min_score(args.min_score, env)
    bench = fetch_benchmark_thumbnails(niche=args.niche, creator=args.creator, env=env, limit=3)

    src_excerpt = ""
    for sp in src_paths:
        if sp.is_file():
            try:
                src_excerpt += "\n" + sp.read_text(encoding="utf-8", errors="ignore")[:800]
            except Exception:
                pass

    with tempfile.TemporaryDirectory() as td:
        frames = [Path(x) for x in args.sheet if Path(x).is_file()]
        if not frames:
            frames = extract_key_qa_frames(mp4_p, Path(td))
        vqa = run_visual_qa_rubric(
            frames,
            env,
            benchmark_images=bench.get("images") or [],
            benchmark_refs=bench.get("refs") or [],
            source_excerpt=src_excerpt,
            niche=args.niche,
        )
    report = evaluate_qa_gate_result(
        det,
        vqa,
        fact_check=fact_check,
        benchmark_refs=bench.get("refs") or [],
        min_score=min_score,
        niche=args.niche,
        is_evergreen_bank=bool(args.evergreen),
        format_id=eff_fmt,
        timeline_obj=timeline_obj,
    )
    _write_report_file(report, report_path)
    if int(args.queue_id or 0) > 0:
        persist_qa_metadata_to_seo(int(args.queue_id), report, format_id=eff_fmt, env=env)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["ok"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
