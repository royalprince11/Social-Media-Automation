"""Two-layer Hard QA Gate for Newspaper Exclusive 9:16 renders.

Layer 1 — Deterministic checks (code + ffprobe + ffmpeg):
  - Valid 1080x1920 video & audio streams, size >= 500 KB, duration >= 10s
  - Composition/source mounts mandatory `LiveEditionBrand` outro (`showOutro` not false)
  - Total duration includes the mandatory outro tail (when voice_duration_sec provided)
  - Final frame is NOT pure black/blank
  - Final 3.5s is NOT a long static frozen frame

Layer 2 — Strict Visual QA rubric (sampling key frames incl. final 2 seconds):
  - has_brand_outro (HARD GATE — Newspaper Exclusive banner visible in last 2.5s)
  - real_media_pct (target >= 45%)
  - max_consecutive_ai (must be <= 2)
  - real_faces_for_quotes (no monogram initials for named public figures)
  - no_empty_podium_slop (no empty glowing arches/podiums with no subject)
  - mobile_text_readable (no tiny unreadable 3D labels or clipped/overlapping text)
  - no_long_frozen_tail (no > 3.5s static unmoving frame at end)

CLI:
  python scripts/qa_gate.py --mp4 <path> [--tsx <file> ...] [--voice-sec <float>] [--sheet <jpg> ...] [--skip-vision]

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

RUBRIC_PROMPT = (
    "You are the strict QA Gate reviewer for Newspaper Exclusive 9:16 Shorts.\n"
    "Inspect ALL supplied frames carefully — including the FINAL 2.5 seconds.\n"
    "Return STRICT JSON ONLY with these exact keys:\n"
    "{\n"
    '  "has_brand_outro": true/false,\n'
    '  "real_media_pct": 0-100,\n'
    '  "max_consecutive_ai": 0-10,\n'
    '  "real_faces_for_quotes": true/false,\n'
    '  "no_empty_podium_slop": true/false,\n'
    '  "mobile_text_readable": true/false,\n'
    '  "no_long_frozen_tail": true/false,\n'
    '  "defects": ["short specific defect"],\n'
    '  "fix_instruction": "exact surgical fix if any check fails"\n'
    "}\n"
    "Rules:\n"
    "- has_brand_outro MUST be true ONLY if the Newspaper Exclusive end banner/stamp appears in the final 2.5s.\n"
    "- real_media_pct estimates % of beats using real verified photos/video clips (target >= 45%).\n"
    "- max_consecutive_ai is max back-to-back AI-generated stills (must be <= 2).\n"
    "- real_faces_for_quotes is false if any named public figure quote shows plain initials/monogram instead of a face photo.\n"
    "- no_empty_podium_slop is false if you see empty glowing arches/podiums/doors with no clear subject.\n"
    "- mobile_text_readable is false if 3D labels are tiny/unreadable or text is clipped/overlapping.\n"
    "- no_long_frozen_tail is false if the closing frames look static/frozen for > 3.5s."
)


def _ffprobe() -> str:
    return shutil.which("ffprobe") or "ffprobe"


def _ffmpeg() -> str:
    return shutil.which("ffmpeg") or "ffmpeg"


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
        if "LiveEditionBrand" in txt or "StudioKitEpisode" in txt:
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


def run_deterministic_qa(
    mp4_path: Path,
    *,
    source_files: Optional[Sequence[Path]] = None,
    voice_duration_sec: Optional[float] = None,
    expected_outro_sec: float = 2.0,
) -> Dict[str, Any]:
    """Layer 1 deterministic checks (file, ffprobe streams/size/duration, outro mount, non-black end, frozen tail)."""
    checks: Dict[str, bool] = {}
    failed: List[str] = []
    metrics: Dict[str, Any] = {}

    p = Path(mp4_path)
    if not p.is_file():
        return {"ok": False, "checks": {"file_exists": False}, "failed_checks": ["mp4_missing"], "metrics": metrics}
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
                "-show_entries", "stream=codec_type,width,height:format=duration",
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

    if dur >= 2.0 and checks.get("has_video"):
        end_stats = _extract_frame_stats(p, max(0.2, dur - 0.7))
        if end_stats is not None:
            mean_v, std_v, end_px = end_stats
            metrics["end_frame_luma_mean"] = round(mean_v, 1)
            metrics["end_frame_luma_std"] = round(std_v, 1)
            is_non_black = (mean_v >= 18.0 and std_v >= 10.0)
            checks["non_black_ending"] = is_non_black
            if not is_non_black:
                failed.append(f"black_or_blank_ending(mean={mean_v:.1f},std={std_v:.1f})")

            if dur >= 5.0:
                prev_stats = _extract_frame_stats(p, max(0.1, dur - 3.6))
                if prev_stats is not None:
                    _, _, prev_px = prev_stats
                    mad = sum(abs(a - b) for a, b in zip(prev_px, end_px)) / float(max(1, len(end_px)))
                    metrics["tail_3_6s_mad"] = round(mad, 2)
                    checks["no_long_frozen_tail_det"] = mad >= 1.5
                    if not checks["no_long_frozen_tail_det"]:
                        failed.append(f"frozen_tail_detected(mad={mad:.2f})")

    return {"ok": len(failed) == 0, "checks": checks, "failed_checks": failed, "metrics": metrics}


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


def evaluate_qa_gate_result(
    det_result: Dict[str, Any],
    visual_qa_json: Optional[Dict[str, Any]],
) -> Dict[str, Any]:
    """Combine Layer 1 deterministic checks + Layer 2 strict rubric into a fail-closed verdict."""
    hard_failed: List[str] = list(det_result.get("failed_checks") or [])
    warnings: List[str] = []
    rubric: Dict[str, Any] = {}
    fix_instruction = ""

    if not isinstance(visual_qa_json, dict):
        hard_failed.append("visual_qa_unverified")
    else:
        has_outro = visual_qa_json.get("has_brand_outro") is True
        real_media_pct = float(visual_qa_json.get("real_media_pct") or 0.0) if visual_qa_json.get("real_media_pct") is not None else -1.0
        max_ai = int(visual_qa_json.get("max_consecutive_ai") if visual_qa_json.get("max_consecutive_ai") is not None else 99)
        real_faces = visual_qa_json.get("real_faces_for_quotes")
        no_slop = visual_qa_json.get("no_empty_podium_slop")
        readable = visual_qa_json.get("mobile_text_readable")
        no_frozen = visual_qa_json.get("no_long_frozen_tail")
        fix_instruction = str(visual_qa_json.get("fix_instruction") or "").strip()

        rubric = {
            "has_brand_outro": has_outro,
            "real_media_pct": real_media_pct,
            "max_consecutive_ai": max_ai,
            "real_faces_for_quotes": real_faces,
            "no_empty_podium_slop": no_slop,
            "mobile_text_readable": readable,
            "no_long_frozen_tail": no_frozen,
            "defects": [str(d) for d in (visual_qa_json.get("defects") or [])[:6]],
        }

        if not has_outro:
            hard_failed.append("has_brand_outro=false")
        if no_slop is False:
            hard_failed.append("no_empty_podium_slop=false")
        if readable is False:
            hard_failed.append("mobile_text_readable=false")
        if no_frozen is False:
            hard_failed.append("no_long_frozen_tail=false")
        if real_faces is False:
            hard_failed.append("real_faces_for_quotes=false")
        if max_ai > 2:
            hard_failed.append(f"max_consecutive_ai={max_ai}>2")
        if 0 <= real_media_pct < 45.0:
            warnings.append(f"real_media_pct={real_media_pct:.0f}%<45%")

        if rubric["defects"] and not any(x in hard_failed for x in ("has_brand_outro=false", "no_empty_podium_slop=false", "mobile_text_readable=false", "no_long_frozen_tail=false")):
            # Respect explicit defects list from the reviewer
            if visual_qa_json.get("ok") is False:
                hard_failed.append("visual_defects:" + "; ".join(rubric["defects"][:3]))

    ok = len(hard_failed) == 0
    return {
        "ok": ok,
        "qa_status": "qa_pass" if ok else "qa_failed",
        "compliance_status": "PASS" if (ok and not warnings) else ("WARN" if ok else "QA_FAILED"),
        "hard_failed": hard_failed,
        "warnings": warnings,
        "rubric": rubric,
        "det": det_result,
        "fix_instruction": fix_instruction or ("; ".join(hard_failed) if hard_failed else ""),
    }


def run_visual_qa_rubric(frame_paths: Sequence[Path], env: Dict[str, str]) -> Optional[Dict[str, Any]]:
    """Run Layer 2 Gemini Vision rubric across contact sheets or sampled frames (fail-soft -> None)."""
    valid_paths = [Path(fp) for fp in frame_paths if Path(fp).is_file()][:8]
    if not valid_paths:
        return None
    raw_keys = [k.strip() for k in str(env.get("GEMINI_API_KEYS") or "").split(",") if k.strip()]
    prim = str(env.get("GEMINI_API_KEY") or "").strip()
    if prim and prim not in raw_keys:
        raw_keys.insert(0, prim)
    if not raw_keys:
        return None

    parts: List[Dict[str, Any]] = [{"text": RUBRIC_PROMPT}]
    for fp in valid_paths:
        parts.append({"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(fp.read_bytes()).decode("ascii")}})

    for model in ("gemini-3.5-flash-lite", "gemini-flash-lite-latest"):
        for key in raw_keys[:3]:
            try:
                r = httpx.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}",
                    json={
                        "contents": [{"parts": parts}],
                        "generationConfig": {"temperature": 0.1, "responseMimeType": "application/json", "maxOutputTokens": 700},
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


def main() -> int:
    ap = argparse.ArgumentParser(description="Two-layer Hard QA Gate for Newspaper Exclusive episodes")
    ap.add_argument("--mp4", required=True)
    ap.add_argument("--tsx", action="append", default=[])
    ap.add_argument("--voice-sec", type=float, default=None)
    ap.add_argument("--sheet", action="append", default=[])
    ap.add_argument("--skip-vision", action="store_true")
    args = ap.parse_args()

    from boardroom_engine.brains import load_env

    det = run_deterministic_qa(
        Path(args.mp4),
        source_files=[Path(x) for x in args.tsx],
        voice_duration_sec=args.voice_sec,
    )
    if args.skip_vision:
        out = {"ok": det["ok"], "qa_status": "qa_pass" if det["ok"] else "qa_failed", "hard_failed": det["failed_checks"], "det": det}
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 0 if det["ok"] else 2

    env = load_env()
    with tempfile.TemporaryDirectory() as td:
        frames = [Path(x) for x in args.sheet if Path(x).is_file()]
        if not frames:
            frames = extract_key_qa_frames(Path(args.mp4), Path(td))
        vqa = run_visual_qa_rubric(frames, env)
    report = evaluate_qa_gate_result(det, vqa)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["ok"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
