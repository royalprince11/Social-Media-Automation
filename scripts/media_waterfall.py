"""v16 Cinema Media, 2D-to-3D Parallax, Meme & Timeline Validator Waterfall.

Provides fail-soft production fallbacks for JSON-driven `v16_cinema` episodes:
- Curated reaction meme picker (`assets/memes/manifest.json`) with 5-video cooldown
- Tier-1 2D-to-3D parallax wrapper around `v3_studio/depth3d_engine.py`
- Short clip/soundbite fetch via `yt-dlp` -> Flux/AI still + `AI IMAGE` badge + parallax fallback
- `.glb` asset fetch -> procedural PBR spec (bevel + shade_smooth + Look-Dev) -> parallax fallback
- Optional `format_c_drama` I2V health-check (`kaggle_wan3d_worker` / `modal_wan3d_worker` / `v6_engine/kaggle_i2v.py`) -> fallback `format_b`
- `validate_v16_timeline()` enforcing valid format, mandatory animated outro (1.8-2.5s), and no constant subtitles by default.

Fail-soft throughout; NEVER prints or logs secrets.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

DEFAULT_MEME_MANIFEST = ROOT_DIR / "assets" / "memes" / "manifest.json"
VALID_MEME_TAGS = ("shock", "sarcasm", "laugh", "plot_twist", "power", "facepalm")
VALID_V16_FORMATS = ("format_a", "format_b", "format_c_tech")
OUTRO_MIN_SEC = 1.8
OUTRO_MAX_SEC = 2.5
DEFAULT_MEME_COOLDOWN = 5


def pick_meme(
    tag: str,
    recent_ids: Optional[Sequence[str]] = None,
    *,
    cooldown: int = DEFAULT_MEME_COOLDOWN,
    manifest_path: Optional[Path] = None,
    serious_topic: bool = False,
) -> Optional[Dict[str, Any]]:
    """Pick an unused meme clip matching `tag`, honoring cooldown over the last `cooldown` videos.

    Returns `None` safely when `manifest.json` is missing, malformed, or empty.
    """
    mp = Path(manifest_path) if manifest_path is not None else DEFAULT_MEME_MANIFEST
    if not mp.is_file():
        return None
    try:
        data = json.loads(mp.read_text(encoding="utf-8"))
    except Exception:
        return None

    clips = data.get("clips") if isinstance(data, dict) else None
    if not isinstance(clips, list) or not clips:
        return None

    want_tag = str(tag or "").strip().lower()
    if not want_tag:
        return None

    cool_n = max(0, int(cooldown))
    blocked = set(str(x).strip() for x in list(recent_ids or [])[-cool_n:] if str(x).strip()) if cool_n > 0 else set()
    memes_dir = mp.parent

    for entry in clips:
        if not isinstance(entry, dict):
            continue
        cid = str(entry.get("id") or "").strip()
        fname = str(entry.get("file") or "").strip()
        if not cid or not fname or cid in blocked:
            continue
        if serious_topic and entry.get("safe_for_serious") is False:
            continue
        tags = [str(t).strip().lower() for t in (entry.get("tags") or [])]
        if want_tag not in tags:
            continue
        fpath = Path(fname) if Path(fname).is_absolute() else (memes_dir / fname)
        if not fpath.is_file():
            # Allow manifest entries referenced in dry unit tests only if explicitly flagged
            if not entry.get("_allow_missing_for_test"):
                continue
        return {
            "id": cid,
            "file": fname,
            "path": str(fpath),
            "tag": want_tag,
            "duration_sec": float(entry.get("duration_sec") or 1.8),
            "source_note": str(entry.get("source_note") or ""),
        }
    return None


def depth3d_parallax_fallback(
    img_path: Path,
    out_mp4: Path,
    *,
    motion: str = "clean_parallax",
    eyebrow: str = "",
    title: str = "",
    mood: str = "amber_story",
    duration_sec: float = 4.8,
) -> Dict[str, Any]:
    """Tier-1 2D-to-3D parallax wrapper around `v3_studio/depth3d_engine.py` (fail-soft)."""
    ip = Path(img_path)
    op = Path(out_mp4)
    if not ip.is_file():
        return {"ok": False, "tier": "depth3d_parallax", "reason": "missing_input_image", "path": ""}
    try:
        from v3_studio.depth3d_engine import render_depth3d_from_image

        ok, detail = render_depth3d_from_image(
            ip,
            op,
            motion=motion,
            eyebrow=eyebrow,
            title=title,
            mood=mood,
            duration_sec=duration_sec,
        )
        return {
            "ok": bool(ok),
            "tier": "depth3d_parallax",
            "path": str(op) if ok else "",
            "detail": str(detail or ""),
            "media_kind": "depth3d",
        }
    except Exception as exc:
        return {
            "ok": False,
            "tier": "depth3d_parallax",
            "reason": f"depth3d_error:{type(exc).__name__}:{str(exc)[:140]}",
            "path": "",
        }


def fetch_clip_or_parallax_fallback(
    source_url: str,
    out_dir: Path,
    *,
    prompt: str = "",
    duration_sec: float = 4.5,
    yt_dlp_runner: Optional[Callable[[str, Path], Tuple[bool, str]]] = None,
    still_fetcher: Optional[Callable[[str, Path], Tuple[bool, str]]] = None,
    parallax_runner: Optional[Callable[..., Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """Fetch short verified clip via `yt-dlp`, else fall back to Flux/AI still + `AI IMAGE` badge + 2D-to-3D parallax."""
    od = Path(out_dir)
    od.mkdir(parents=True, exist_ok=True)
    clip_mp4 = od / "clip_soundbite.mp4"
    url = str(source_url or "").strip()

    # Tier 1: yt-dlp short clip
    if url:
        try:
            if yt_dlp_runner is not None:
                ok_dl, dl_path = yt_dlp_runner(url, clip_mp4)
                if ok_dl and dl_path:
                    return {
                        "ok": True,
                        "tier": "yt_dlp_clip",
                        "path": str(dl_path),
                        "is_video": True,
                        "media_kind": "video",
                        "badge": "FILE PHOTO",
                    }
            else:
                ytdlp_bin = shutil.which("yt-dlp")
                if ytdlp_bin:
                    r = subprocess.run(
                        [
                            ytdlp_bin,
                            "--no-playlist",
                            "-f",
                            "best[height<=720][ext=mp4]/best[ext=mp4]",
                            "--max-filesize",
                            "18M",
                            "--download-sections",
                            f"*0-{max(2.0, min(8.0, float(duration_sec))):.1f}",
                            "-o",
                            str(clip_mp4),
                            url,
                        ],
                        capture_output=True,
                        text=True,
                        timeout=45,
                    )
                    if r.returncode == 0 and clip_mp4.is_file() and clip_mp4.stat().st_size > 10_000:
                        return {
                            "ok": True,
                            "tier": "yt_dlp_clip",
                            "path": str(clip_mp4),
                            "is_video": True,
                            "media_kind": "video",
                            "badge": "FILE PHOTO",
                        }
        except Exception:
            pass

    # Tier 2: Flux/AI still + mandatory AI IMAGE badge + 2D-to-3D parallax
    still_jpg = od / "fallback_ai_still.jpg"
    still_ok = False
    try:
        if still_fetcher is not None:
            still_ok, res_p = still_fetcher(prompt or url, still_jpg)
            if still_ok and res_p:
                still_jpg = Path(res_p)
        elif prompt:
            from v3_studio.depth3d_engine import generate_photorealistic_scene

            still_ok, _ = generate_photorealistic_scene(prompt, still_jpg)
    except Exception:
        still_ok = False

    if still_ok:
        pr = parallax_runner or depth3d_parallax_fallback
        px_mp4 = od / "fallback_parallax.mp4"
        try:
            px_res = pr(still_jpg, px_mp4, duration_sec=duration_sec)
            if isinstance(px_res, dict) and px_res.get("ok"):
                return {
                    "ok": True,
                    "tier": "ai_still_parallax",
                    "path": str(px_res.get("path") or px_mp4),
                    "still_path": str(still_jpg),
                    "is_video": True,
                    "media_kind": "depth3d",
                    "badge": "AI IMAGE",
                }
        except Exception:
            pass
        return {
            "ok": True,
            "tier": "ai_still",
            "path": str(still_jpg),
            "is_video": False,
            "media_kind": "ai_still",
            "badge": "AI IMAGE",
        }

    return {
        "ok": False,
        "tier": "clip_fallback_exhausted",
        "path": "",
        "is_video": False,
        "media_kind": "graphic",
        "badge": "",
        "reason": "yt_dlp_and_still_unavailable",
    }


def fetch_glb_or_procedural_fallback(
    query: str,
    out_dir: Path,
    *,
    glb_fetcher: Optional[Callable[[str, Path], Dict[str, Any]]] = None,
    still_fetcher: Optional[Callable[[str, Path], Tuple[bool, str]]] = None,
    parallax_runner: Optional[Callable[..., Dict[str, Any]]] = None,
    still_path: Optional[Path] = None,
    duration_sec: float = 4.8,
) -> Dict[str, Any]:
    """Ban scratch procedural `bpy` primitives!

    Waterfall:
      1. Real high-detail `.glb` model (`scripts/fetch_3d_asset.py` / Sketchfab / PolyHaven / local library)
         -> render via `cycles_cinema_preset.py` + `render_lookdev_frame()` (`badge='3D VIEW'`).
      2. If no genuine `.glb` exists -> photorealistic 3D-style cutaway / octane-render still
         + `v3_studio/depth3d_engine.py` 2D-to-3D parallax (`badge='AI IMAGE'`, NEVER `'3D VIEW'`).
    """
    od = Path(out_dir)
    od.mkdir(parents=True, exist_ok=True)
    try:
        if glb_fetcher is not None:
            res = glb_fetcher(query, od)
            if isinstance(res, dict) and res.get("ok") and res.get("path"):
                return {
                    "ok": True,
                    "tier": "glb_asset",
                    "media_kind": "real_3d",
                    "badge": "3D VIEW",
                    "is_video": True,
                    "render_preset": "cycles_cinema_preset.py:render_lookdev_frame",
                    **res,
                }
        else:
            script = ROOT_DIR / "scripts" / "fetch_3d_asset.py"
            if script.is_file():
                r = subprocess.run(
                    [sys.executable, str(script), "--query", str(query), "--out-dir", str(od)],
                    capture_output=True,
                    text=True,
                    timeout=35,
                )
                if r.returncode == 0 and r.stdout.strip():
                    parsed = json.loads(r.stdout.strip().splitlines()[-1])
                    if isinstance(parsed, dict) and parsed.get("ok"):
                        return {
                            "ok": True,
                            "tier": "glb_asset",
                            "media_kind": "real_3d",
                            "badge": "3D VIEW",
                            "is_video": True,
                            "render_preset": "cycles_cinema_preset.py:render_lookdev_frame",
                            **parsed,
                        }
    except Exception:
        pass

    # Tier 2 (scratch bpy primitives permanently BANNED): AI 3D cutaway / octane still + depth3d parallax
    cutaway_prompt = (
        f"Photorealistic 3D technical cutaway octane render of {str(query or '').strip()}, "
        f"studio rim lighting, crisp editorial detail, clean dark charcoal background, vertical 9:16"
    )
    active_still = Path(still_path) if (still_path is not None and Path(still_path).is_file()) else (od / "cutaway_3d_still.jpg")
    still_ok = active_still.is_file()
    if not still_ok and str(query or "").strip():
        try:
            if still_fetcher is not None:
                ok_s, res_p = still_fetcher(cutaway_prompt, active_still)
                still_ok = bool(ok_s)
                if ok_s and res_p:
                    active_still = Path(res_p)
            else:
                from v3_studio.depth3d_engine import generate_photorealistic_scene

                still_ok, _ = generate_photorealistic_scene(cutaway_prompt, active_still)
        except Exception:
            still_ok = False

    if still_ok:
        pr = parallax_runner or depth3d_parallax_fallback
        px_mp4 = od / "cutaway_depth3d.mp4"
        try:
            px_res = pr(active_still, px_mp4, duration_sec=duration_sec)
            if isinstance(px_res, dict) and px_res.get("ok"):
                return {
                    "ok": True,
                    "tier": "ai_cutaway_depth3d",
                    "path": str(px_res.get("path") or px_mp4),
                    "still_path": str(active_still),
                    "is_video": True,
                    "media_kind": "depth3d",
                    "badge": "AI IMAGE",
                }
        except Exception:
            pass
        return {
            "ok": True,
            "tier": "ai_cutaway_still",
            "path": str(active_still),
            "is_video": False,
            "media_kind": "ai_still",
            "badge": "AI IMAGE",
        }

    return {"ok": False, "tier": "glb_fallback_exhausted", "badge": "", "reason": "no_glb_and_cutaway_failed"}


def check_drama_i2v_health_or_fallback(
    env: Optional[Dict[str, str]] = None,
    *,
    requested_format: str = "format_c_drama",
) -> Dict[str, Any]:
    """Check if optional `format_c_drama` GPU I2V backend is configured & healthy; else downgrade cleanly to `format_b`."""
    if str(requested_format or "").strip().lower() != "format_c_drama":
        return {"ok": True, "format_id": requested_format, "i2v_backend": "not_required", "fallback_used": False}

    e = dict(os.environ if env is None else env)
    modal_url = str(e.get("MODAL_WAN3D_URL") or "").strip()
    kaggle_user = str(e.get("KAGGLE_USERNAME") or "").strip()
    kaggle_key = str(e.get("KAGGLE_KEY") or "").strip()
    kaggle_ok = bool(kaggle_user and kaggle_key and (ROOT_DIR / "v6_engine" / "kaggle_i2v.py").is_file())
    modal_ok = bool(modal_url.startswith("https://"))

    if modal_ok:
        return {"ok": True, "format_id": "format_c_drama", "i2v_backend": "modal_wan3d_worker", "fallback_used": False}
    if kaggle_ok:
        return {"ok": True, "format_id": "format_c_drama", "i2v_backend": "kaggle_wan3d_worker", "fallback_used": False}

    return {
        "ok": True,
        "format_id": "format_b",
        "i2v_backend": "none_healthy",
        "fallback_used": True,
        "reason": "no_gpu_i2v_configured_fallback_format_b",
    }


def validate_v16_timeline(
    timeline: Dict[str, Any],
    *,
    allow_constant_subtitles: bool = False,
) -> Dict[str, Any]:
    """Validate a `v16.1` JSON timeline for Remotion rendering and Boss QA safety."""
    errors: List[str] = []
    warnings: List[str] = []

    if not isinstance(timeline, dict):
        return {"ok": False, "errors": ["timeline_not_dict"], "warnings": []}

    fmt = str(timeline.get("format_id") or "").strip().lower()
    if fmt == "format_c_drama":
        errors.append("format_c_drama_must_be_resolved_to_format_b_before_remotion")
    elif fmt not in VALID_V16_FORMATS:
        errors.append(f"invalid_format_id:{fmt or 'empty'}")

    fps = float(timeline.get("fps") or 30)
    if fps <= 0 or fps > 60:
        errors.append(f"invalid_fps:{fps}")

    beats = timeline.get("beats")
    if not isinstance(beats, list) or not beats:
        errors.append("beats_missing_or_empty")
        beats = []

    outro = timeline.get("outro")
    if not isinstance(outro, dict):
        errors.append("missing_outro_config")
        outro_sec = 0.0
    else:
        raw_sec = outro.get("duration_sec")
        if raw_sec is None:
            errors.append("missing_outro_duration_sec")
            outro_sec = 0.0
        else:
            try:
                outro_sec = float(raw_sec)
            except Exception:
                outro_sec = 0.0
            if outro_sec < OUTRO_MIN_SEC or outro_sec > OUTRO_MAX_SEC:
                errors.append(f"invalid_outro_duration_sec:{outro_sec:.2f}_must_be_1.8_to_2.5")
        if outro.get("frozen") is True or outro.get("animated") is False:
            errors.append("outro_must_be_animated")

    if bool(timeline.get("show_constant_subtitles")) and not allow_constant_subtitles:
        errors.append("constant_small_subtitles_disabled_by_default_in_v16")

    total_frames = int(timeline.get("total_frames") or 0)
    outro_frames = int(round(outro_sec * fps)) if outro_sec > 0 else 0
    max_beat_end = 0
    dashed_count = 0
    for idx, b in enumerate(beats):
        if not isinstance(b, dict):
            errors.append(f"beat_{idx}_not_dict")
            continue
        b_id = b.get("id", idx + 1)
        b_type = str(b.get("type") or "").strip().lower()
        b_kind = str(b.get("media_kind") or "").strip().lower()
        b_badge = str(b.get("badge") or "").strip().upper()
        if b_type == "dashed_media":
            dashed_count += 1
        if b_badge == "3D VIEW" and not (bool(b.get("is_video")) and b_kind in ("real_3d", "i2v")):
            errors.append(f"fake_3d_badge_on_beat_{b_id}(kind={b_kind or 'unknown'})")
        sf = int(b.get("start_frame") or 0)
        df = int(b.get("duration_frames") or 0)
        if df <= 0:
            errors.append(f"beat_{b_id}_invalid_duration:{df}")
        max_beat_end = max(max_beat_end, sf + max(0, df))

    if fmt in ("format_b", "format_c_tech") and beats and (dashed_count / float(len(beats))) > 0.25:
        errors.append(f"dashed_media_overuse_for_{fmt}:{dashed_count}/{len(beats)}")

    if outro_sec > 0 and total_frames > 0 and total_frames < max_beat_end + outro_frames:
        errors.append(f"total_frames_clips_outro({total_frames}<{max_beat_end + outro_frames})")

    if fmt in ("format_a", "format_c_tech") and total_frames > 0 and fps > 0:
        dur_s = total_frames / fps
        if dur_s > 95.0:
            warnings.append(f"runtime_long_for_{fmt}:{dur_s:.1f}s")
    elif fmt == "format_b" and total_frames > 0 and fps > 0:
        dur_s = total_frames / fps
        if dur_s > 140.0:
            warnings.append(f"runtime_long_for_format_b:{dur_s:.1f}s")

    return {
        "ok": len(errors) == 0,
        "format_id": fmt,
        "outro_duration_sec": outro_sec,
        "errors": errors,
        "warnings": warnings,
    }
