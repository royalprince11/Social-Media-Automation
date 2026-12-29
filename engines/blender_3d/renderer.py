"""
V27 Option B Controller: Auto-detects Portable/System Blender 5.3.1, injects 4K NASA Earth textures,
renders crisp 3D frames, and encodes a Remotion-proof 1080x1920 30fps CFR zero-B-frame MP4 clip.
"""
import glob
import json
import os
import shutil
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Dict, Optional, Tuple


def find_blender() -> Optional[str]:
    try:
        from engines.blender_studio.blender_bridge import resolve_blender_binary
        resolved = resolve_blender_binary()
        if resolved is not None:
            return str(resolved)
    except Exception:
        pass
    for ek in ("BLENDER_BIN", "BLENDER_EXE"):
        ev = (os.getenv(ek) or "").strip()
        if ev and Path(ev).is_file():
            return ev
    local_53 = Path(__file__).resolve().parents[1] / "blender_bin" / "blender-5.3.1-windows-x64" / "blender.exe"
    if local_53.is_file():
        return str(local_53)
    prog_53 = Path(r"C:\Program Files\Blender Foundation\Blender 5.3\blender.exe")
    if prog_53.is_file():
        return str(prog_53)
    return shutil.which("blender")


def render_blender_3d_clip(
    beat_spec: Dict,
    out_mp4: Path,
    frames: int = 45,
    width: int = 540,
    height: int = 960,
) -> Tuple[bool, str]:
    blender = find_blender()
    if not blender:
        return False, "blender_not_installed"
    ff = shutil.which("ffmpeg")
    if not ff:
        return False, "ffmpeg_missing"

    builder = Path(__file__).with_name("scene_builder.py")
    repo_root = Path(__file__).resolve().parents[2]
    day_tex = repo_root / "assets" / "3d_textures" / "earth_day_4k.jpg"
    bump_tex = repo_root / "assets" / "3d_textures" / "earth_bump_4k.jpg"

    tmp_dir = Path(tempfile.mkdtemp(prefix="b3d_v27_"))
    try:
        spec_json = tmp_dir / "spec.json"
        frames_dir = tmp_dir / "frames"
        frames_dir.mkdir(parents=True, exist_ok=True)

        payload = dict(beat_spec or {})
        payload["frames"] = max(24, int(frames))
        payload["width"] = int(width)
        payload["height"] = int(height)
        if day_tex.is_file():
            payload["earth_day_tex"] = str(day_tex)
        if bump_tex.is_file():
            payload["earth_bump_tex"] = str(bump_tex)
        # Headless Blender 5.3 EEVEE defaults (i5 13th Gen friendly) + studio HDRI
        try:
            from engines.blender_studio.blender_bridge import get_eevee_render_config
            ecfg = get_eevee_render_config()
            payload.setdefault("engine", ecfg["engine"])
            payload.setdefault("eevee_samples", ecfg["eevee_samples"])
            if ecfg.get("hdri_path"):
                payload.setdefault("hdri_path", ecfg["hdri_path"])
        except Exception:
            payload.setdefault("engine", "BLENDER_EEVEE")
        spec_json.write_text(json.dumps(payload, indent=2), encoding="utf-8")

        t0 = time.time()
        print(f"  [Blender3D] Launching {blender} (EEVEE, {payload['frames']}f) -> {frames_dir}", flush=True)
        r = subprocess.run(
            [blender, "-b", "--factory-startup", "--python", str(builder), "--", str(spec_json), str(frames_dir)],
            capture_output=True, text=True, timeout=1800,
        )
        jpgs = sorted(frames_dir.glob("frame_*.jpg"))
        print(f"  [Blender3D] Finished rc={r.returncode} frames={len(jpgs)} elapsed={time.time()-t0:.1f}s", flush=True)
        if r.returncode != 0 or len(jpgs) < 10:
            print(f"  [Blender3D WARN] rc={r.returncode} frames={len(jpgs)}: {(r.stderr or r.stdout or '')[-240:]}")
            return False, f"blender_rc_{r.returncode}"

        out_mp4.parent.mkdir(parents=True, exist_ok=True)
        # Smooth continuous forward camera glide (ZERO reverse ping-pong shrink!)
        vf = (
            "scale=1080:1920:flags=lanczos,unsharp=5:5:0.4:3:3:0.0,setsar=1,"
            "setpts=2.2*PTS,fps=30,tpad=stop_mode=clone:stop_duration=2.0,"
            "setpts=N/30/TB,format=yuv420p"
        )
        ff_cmd = [
            ff, "-y", "-framerate", "24",
            "-i", str(frames_dir / "frame_%04d.jpg"),
            "-vf", vf,
            "-t", "6.00", "-r", "30", "-an",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "19",
            "-g", "15", "-keyint_min", "15", "-bf", "0",
            "-video_track_timescale", "30000", "-movflags", "+faststart",
            str(out_mp4),
        ]
        rf = subprocess.run(ff_cmd, capture_output=True, text=True, timeout=120)
        if rf.returncode == 0 and out_mp4.is_file() and out_mp4.stat().st_size > 40_000:
            print(f"  [Blender3D OK] {payload.get('template')} ({len(jpgs)}f) -> {out_mp4.name} ({out_mp4.stat().st_size//1024} KB) in {time.time()-t0:.1f}s")
            return True, f"blender_{payload.get('template', '3d')}"
        return False, "ffmpeg_encode_failed"
    except Exception as exc:
        print(f"  [Blender3D ERR] {exc}")
        return False, "blender_exception"
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)
