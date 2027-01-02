"""Adaptive Blender 5.3.1 Cinema Preset (Phase v16).

Safe to import outside Blender (`HAS_BPY` guard).
- Defaults to **EEVEE** (64 TAA samples, AgX, clip_start=0.05) for matte/clean/graphic scenes.
- Uses **Cycles CPU + OpenImageDenoise + Adaptive Sampling** (64–96 samples,
  adaptive_threshold=0.02, auto-stepping down to 64 if estimated > 3.5h) ONLY
  for hero glass/metal/water/cutaway shots.
- Loads `assets/3d_library/hdri/studio.hdr` when present (fallback studio HDRI).
- Provides Bezier easing, single mid-action lookdev frame helper, and CFR 30fps
  `yuv420p` MP4 ffmpeg export command builder.
"""
from __future__ import annotations

import os
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional

try:
    import bpy  # type: ignore
    HAS_BPY = True
except Exception:
    bpy = None  # type: ignore
    HAS_BPY = False

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
PRIMARY_HDRI = ROOT_DIR / "assets" / "3d_library" / "hdri" / "studio.hdr"
FALLBACK_HDRI = ROOT_DIR / "v3_output" / "hdri_cache" / "studio_small_09_1k.hdr"
CYCLES_KINDS = {"glass", "metal", "water", "cutaway", "hero"}


def resolve_studio_hdri() -> str:
    if PRIMARY_HDRI.is_file():
        return str(PRIMARY_HDRI)
    if FALLBACK_HDRI.is_file():
        return str(FALLBACK_HDRI)
    return ""


def bezier_ease(t: float) -> float:
    """Smooth cubic Bezier ease-in-out curve for clamped t in [0, 1]."""
    x = max(0.0, min(1.0, float(t)))
    return x * x * (3.0 - 2.0 * x)


def choose_adaptive_engine_config(
    *,
    scene_kind: str = "matte",
    samples: Optional[int] = None,
    estimated_render_hours: float = 1.0,
    width: int = 1080,
    height: int = 1920,
    fps: int = 30,
) -> Dict[str, Any]:
    """Pure config selector (safe outside Blender for testing and dry-runs)."""
    kind_low = str(scene_kind or "matte").strip().lower()
    use_cycles = kind_low in CYCLES_KINDS
    if use_cycles:
        req = int(samples) if samples is not None else 80
        req = max(64, min(96, req))
        if float(estimated_render_hours or 0.0) > 3.5:
            req = 64
        return {
            "engine": "CYCLES",
            "device": "CPU",
            "samples": req,
            "use_denoising": True,
            "denoiser": "OPENIMAGEDENOISE",
            "use_adaptive_sampling": True,
            "adaptive_threshold": 0.02,
            "view_transform": "AgX",
            "clip_start": 0.05,
            "avoid_thin_refraction_glass": True,
            "recommended_glass_roughness_min": 0.08,
            "hdri_path": resolve_studio_hdri(),
            "width": int(width),
            "height": int(height),
            "fps": int(fps),
            "scene_kind": kind_low,
        }
    return {
        "engine": "BLENDER_EEVEE",
        "fallback_engine": "BLENDER_EEVEE_NEXT",
        "samples": int(samples) if samples is not None else 64,
        "use_denoising": False,
        "view_transform": "AgX",
        "clip_start": 0.05,
        "avoid_thin_refraction_glass": True,
        "hdri_path": resolve_studio_hdri(),
        "width": int(width),
        "height": int(height),
        "fps": int(fps),
        "scene_kind": kind_low,
    }


def apply_cinema_preset(
    scene: Any = None,
    *,
    scene_kind: str = "matte",
    samples: Optional[int] = None,
    estimated_render_hours: float = 1.0,
    hdri_path: Optional[str] = None,
    width: int = 1080,
    height: int = 1920,
    fps: int = 30,
) -> Dict[str, Any]:
    """Apply adaptive EEVEE / Cycles CPU cinema preset to the active Blender 5.3.1 scene."""
    cfg = choose_adaptive_engine_config(
        scene_kind=scene_kind,
        samples=samples,
        estimated_render_hours=estimated_render_hours,
        width=width,
        height=height,
        fps=fps,
    )
    if hdri_path:
        cfg["hdri_path"] = str(hdri_path)

    if not HAS_BPY or bpy is None:
        return {**cfg, "applied": False, "reason": "bpy_unavailable"}

    sc = scene or bpy.context.scene
    avail = [it.identifier for it in sc.render.bl_rna.properties["engine"].enum_items]
    chosen = cfg["engine"]
    if chosen not in avail:
        chosen = cfg.get("fallback_engine") if cfg.get("fallback_engine") in avail else avail[0]
    sc.render.engine = chosen

    sc.render.resolution_x = int(cfg["width"])
    sc.render.resolution_y = int(cfg["height"])
    sc.render.resolution_percentage = 100
    sc.render.fps = int(cfg["fps"])

    try:
        sc.view_settings.view_transform = cfg["view_transform"]
    except Exception:
        pass

    if sc.camera and hasattr(sc.camera, "data"):
        sc.camera.data.clip_start = float(cfg["clip_start"])

    if chosen == "CYCLES" and hasattr(sc, "cycles"):
        sc.cycles.device = "CPU"
        sc.cycles.samples = int(cfg["samples"])
        sc.cycles.use_denoising = True
        try:
            sc.cycles.denoiser = "OPENIMAGEDENOISE"
        except Exception:
            pass
        sc.cycles.use_adaptive_sampling = True
        sc.cycles.adaptive_threshold = float(cfg["adaptive_threshold"])
    elif hasattr(sc, "eevee"):
        if hasattr(sc.eevee, "taa_render_samples"):
            sc.eevee.taa_render_samples = int(cfg["samples"])

    hp = str(cfg.get("hdri_path") or "").strip()
    if hp and os.path.isfile(hp) and sc.world:
        try:
            sc.world.use_nodes = True
            nt = sc.world.node_tree
            bg = nt.nodes.get("Background")
            if bg:
                env_node = nt.nodes.new("ShaderNodeTexEnvironment")
                env_node.image = bpy.data.images.load(hp)
                nt.links.new(env_node.outputs["Color"], bg.inputs["Color"])
                bg.inputs[1].default_value = 0.65
        except Exception:
            pass

    return {**cfg, "engine": chosen, "applied": True}


def apply_bezier_keyframe_interpolation(obj: Any) -> bool:
    """Switch object animation keyframes to smooth BEZIER easing inside Blender."""
    if not HAS_BPY or obj is None:
        return False
    try:
        ad = getattr(obj, "animation_data", None)
        act = getattr(ad, "action", None)
        for fc in getattr(act, "fcurves", []):
            for kp in fc.keyframe_points:
                kp.interpolation = "BEZIER"
        return True
    except Exception:
        return False


def render_lookdev_frame(out_path: str | Path, *, frame: Optional[int] = None, scene: Any = None) -> Dict[str, Any]:
    """Render a single mid-action lookdev frame before committing to the full sequence."""
    dest = Path(out_path)
    if not HAS_BPY or bpy is None:
        return {"ok": False, "reason": "bpy_unavailable", "path": str(dest)}
    sc = scene or bpy.context.scene
    mid_f = int(frame) if frame is not None else max(int(sc.frame_start), (int(sc.frame_start) + int(sc.frame_end)) // 2)
    sc.frame_set(mid_f)
    dest.parent.mkdir(parents=True, exist_ok=True)
    prev_fp = sc.render.filepath
    try:
        sc.render.filepath = str(dest)
        bpy.ops.render.render(write_still=True)
        return {"ok": dest.is_file(), "frame": mid_f, "path": str(dest)}
    finally:
        sc.render.filepath = prev_fp


def get_cfr_mp4_ffmpeg_cmd(frames_pattern: str, out_mp4: str | Path, *, fps: int = 30, crf: int = 22) -> List[str]:
    """Build ffmpeg command producing CFR 30fps `yuv420p` H.264 MP4."""
    return [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-framerate", str(int(fps)),
        "-i", str(frames_pattern),
        "-c:v", "libx264",
        "-pix_fmt", "yuv420p",
        "-vsync", "cfr",
        "-r", str(int(fps)),
        "-crf", str(int(crf)),
        "-preset", "medium",
        "-movflags", "+faststart",
        str(out_mp4),
    ]


def export_cfr_mp4(frames_pattern: str, out_mp4: str | Path, *, fps: int = 30, crf: int = 22) -> Dict[str, Any]:
    cmd = get_cfr_mp4_ffmpeg_cmd(frames_pattern, out_mp4, fps=fps, crf=crf)
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
        return {"ok": r.returncode == 0 and Path(out_mp4).is_file(), "rc": r.returncode, "stderr": (r.stderr or "")[:240]}
    except Exception as exc:
        return {"ok": False, "error": type(exc).__name__}
