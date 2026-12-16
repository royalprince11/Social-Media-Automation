"""
V6.0 Real Headless Blender 3D Cutaway & Scene Engine (`bpy` -> 1080x1920 @ 30fps MP4)
- 100% local deterministic 3D geometry, animated camera fly-throughs, glowing shockwaves & PBR materials.
- ZERO API tokens, ZERO ZeroGPU quotas, ZERO frozen water/lightning, ZERO fake AI maps!
"""
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Dict, Optional, Tuple

from .threejs_explainer import MOOD_ACCENTS, _find_ffmpeg


def find_blender() -> Optional[str]:
    b = shutil.which("blender")
    if b:
        return b
    roots = [Path(r"C:\Program Files\Blender Foundation"), Path(os.path.expanduser(r"~\AppData\Local\Programs"))]
    for r in roots:
        if r.is_dir():
            exes = sorted(r.rglob("blender.exe"), reverse=True)
            if exes:
                return str(exes[0])
    for unix_p in ("/usr/bin/blender", "/usr/local/bin/blender", "/opt/blender/blender"):
        if Path(unix_p).is_file():
            return unix_p
    return None


BLENDER_SCRIPT = r'''
import bpy
import math
import os
import random

OUT_MP4 = os.environ["V6_BLENDER_OUT"]
SCENE_KIND = os.environ.get("V6_SCENE_KIND", "maritime_blast")
ACCENT_HEX = os.environ.get("V6_ACCENT", "#38BDF8")
SEC_HEX = os.environ.get("V6_SEC", "#FACC15")
TOTAL_FRAMES = int(os.environ.get("V6_FRAMES", "180"))

def hex_to_rgba(h, alpha=1.0):
    h = h.lstrip("#")
    return (int(h[0:2], 16)/255.0, int(h[2:4], 16)/255.0, int(h[4:6], 16)/255.0, alpha)

def make_mat(name, base_rgba, metallic=0.3, roughness=0.4, emit_rgba=None, emit_strength=0.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = base_rgba
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    if emit_rgba and emit_strength > 0:
        if "Emission Color" in bsdf.inputs:
            bsdf.inputs["Emission Color"].default_value = emit_rgba
            bsdf.inputs["Emission Strength"].default_value = emit_strength
    return mat

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.frame_start = 1
scene.frame_end = TOTAL_FRAMES
scene.render.fps = 30
scene.render.resolution_x = 1080
scene.render.resolution_y = 1920
scene.render.resolution_percentage = 100

# Select fast EEVEE engine across Blender 3.x / 4.x / 5.x
for eng in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE", "BLENDER_WORKBENCH"):
    try:
        scene.render.engine = eng
        break
    except Exception:
        continue

scene.render.image_settings.file_format = "FFMPEG"
scene.render.ffmpeg.format = "MPEG4"
scene.render.ffmpeg.codec = "H264"
scene.render.ffmpeg.constant_rate_factor = "MEDIUM"
scene.render.ffmpeg.gopsize = 15
scene.render.ffmpeg.max_b_frames = 0
scene.render.filepath = OUT_MP4

# Dark studio world
world = bpy.data.worlds.new("V6World")
scene.world = world
world.use_nodes = True
bg = world.node_tree.nodes.get("Background")
if bg:
    bg.inputs["Color"].default_value = (0.012, 0.022, 0.045, 1.0)
    bg.inputs["Strength"].default_value = 1.0

accent_col = hex_to_rgba(ACCENT_HEX)
sec_col = hex_to_rgba(SEC_HEX)
danger_col = (1.0, 0.24, 0.05, 1.0)

# Key & Rim Lights
bpy.ops.object.light_add(type="AREA", location=(6, -7, 8))
key = bpy.context.active_object
key.data.energy = 1400
key.data.size = 6.0
key.data.color = (0.9, 0.95, 1.0)
key.rotation_euler = (math.radians(48), 0, math.radians(38))

bpy.ops.object.light_add(type="POINT", location=(-5, 4, 3))
rim = bpy.context.active_object
rim.data.energy = 900
rim.data.color = accent_col[:3]

# Camera + animated smooth push/orbit rig
bpy.ops.object.camera_add(location=(0.0, -11.5, 2.6))
cam = bpy.context.active_object
scene.camera = cam
cam.data.lens = 32

bpy.ops.object.empty_add(location=(0.0, 0.0, 0.4))
target = bpy.context.active_object
cns = cam.constraints.new(type="TRACK_TO")
cns.target = target
cns.track_axis = "TRACK_NEGATIVE_Z"
cns.up_axis = "UP_Y"

cam.location = (-2.6, -11.2, 2.9)
cam.keyframe_insert(data_path="location", frame=1)
cam.location = (0.4, -8.2, 1.6)
cam.keyframe_insert(data_path="location", frame=TOTAL_FRAMES // 2)
cam.location = (2.4, -7.0, 2.2)
cam.keyframe_insert(data_path="location", frame=TOTAL_FRAMES)

if SCENE_KIND == "maritime_blast":
    # 1. Translucent Ocean Surface Plane with animated wave ripples
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=48, y_subdivisions=48, size=24, location=(0, 0, 0.8))
    ocean = bpy.context.active_object
    ocean_mat = make_mat("OceanMat", (0.02, 0.14, 0.26, 0.55), metallic=0.1, roughness=0.18, emit_rgba=accent_col, emit_strength=0.18)
    ocean_mat.blend_method = "BLEND" if hasattr(ocean_mat, "blend_method") else "OPAQUE"
    ocean.data.materials.append(ocean_mat)
    wave = ocean.modifiers.new(name="Waves", type="WAVE")
    wave.height = 0.28
    wave.width = 2.4
    wave.speed = 0.18

    # 2. Dark Steel Oil Tanker Hull Cutaway at waterline
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 1.35))
    hull = bpy.context.active_object
    hull.scale = (5.2, 1.45, 0.85)
    hull.data.materials.append(make_mat("HullSteel", (0.08, 0.10, 0.14, 1.0), metallic=0.85, roughness=0.35))

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(-2.4, 0, 2.35))
    bridge = bpy.context.active_object
    bridge.scale = (0.85, 1.1, 0.75)
    bridge.data.materials.append(make_mat("BridgeMat", (0.85, 0.88, 0.92, 1.0), metallic=0.2, roughness=0.4))

    # 3. Tethered Underwater Naval Mine + Spikes + Anchor Cable
    bpy.ops.mesh.primitive_cylinder_add(radius=0.05, depth=4.4, location=(0.6, 0, -2.5))
    cable = bpy.context.active_object
    cable.data.materials.append(make_mat("CableMat", (0.2, 0.24, 0.3, 1.0), metallic=0.9, roughness=0.3))

    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=0.62, location=(0.6, 0, -0.35))
    mine = bpy.context.active_object
    mine.data.materials.append(make_mat("MineMat", (0.12, 0.12, 0.15, 1.0), metallic=0.8, roughness=0.3, emit_rgba=danger_col, emit_strength=1.8))

    # 4. Expanding Underwater Shockwave Rings + Detonation Core
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=0.3, location=(0.6, 0, 0.15))
    blast = bpy.context.active_object
    blast.data.materials.append(make_mat("BlastCore", danger_col, metallic=0.0, roughness=0.2, emit_rgba=(1.0, 0.45, 0.05, 1.0), emit_strength=8.5))
    blast.scale = (0.1, 0.1, 0.1)
    blast.keyframe_insert(data_path="scale", frame=1)
    blast.scale = (0.25, 0.25, 0.25)
    blast.keyframe_insert(data_path="scale", frame=35)
    blast.scale = (4.8, 4.8, 3.6)
    blast.keyframe_insert(data_path="scale", frame=75)
    blast.scale = (6.2, 6.2, 4.4)
    blast.keyframe_insert(data_path="scale", frame=TOTAL_FRAMES)

    for r_idx in range(3):
        bpy.ops.mesh.primitive_torus_add(major_radius=1.0, minor_radius=0.04, location=(0.6, 0, 0.25 + r_idx * 0.25))
        ring = bpy.context.active_object
        ring.data.materials.append(make_mat(f"ShockRing{r_idx}", sec_col, emit_rgba=sec_col, emit_strength=5.0))
        f0 = 32 + r_idx * 16
        ring.scale = (0.1, 0.1, 0.1)
        ring.keyframe_insert(data_path="scale", frame=f0)
        ring.scale = (5.5, 5.5, 1.5)
        ring.keyframe_insert(data_path="scale", frame=min(TOTAL_FRAMES, f0 + 70))

    # Hull tilts slightly after impact
    hull.rotation_euler = (0, 0, 0)
    hull.keyframe_insert(data_path="rotation_euler", frame=40)
    hull.rotation_euler = (math.radians(5.5), math.radians(-4.0), math.radians(2.0))
    hull.keyframe_insert(data_path="rotation_euler", frame=TOTAL_FRAMES)

else:
    # Universal 3D Engineering / Core Mechanism Cutaway (concentric rotating energy rings + central reactor/core)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=1.25, location=(0, 0, 0.5))
    core = bpy.context.active_object
    core.data.materials.append(make_mat("CoreMat", accent_col, metallic=0.4, roughness=0.2, emit_rgba=accent_col, emit_strength=3.6))
    core.scale = (0.88, 0.88, 0.88)
    core.keyframe_insert(data_path="scale", frame=1)
    core.scale = (1.12, 1.12, 1.12)
    core.keyframe_insert(data_path="scale", frame=TOTAL_FRAMES // 2)
    core.scale = (0.92, 0.92, 0.92)
    core.keyframe_insert(data_path="scale", frame=TOTAL_FRAMES)

    for idx, rad in enumerate((2.1, 2.9, 3.7)):
        bpy.ops.mesh.primitive_torus_add(major_radius=rad, minor_radius=0.055, location=(0, 0, 0.5))
        tor = bpy.context.active_object
        col = sec_col if idx == 1 else accent_col
        tor.data.materials.append(make_mat(f"Orb{idx}", col, metallic=0.85, roughness=0.25, emit_rgba=col, emit_strength=2.2))
        tor.rotation_euler = (math.radians(35 * (idx + 1)), math.radians(20 * idx), 0)
        tor.keyframe_insert(data_path="rotation_euler", frame=1)
        tor.rotation_euler = (math.radians(35 * (idx + 1) + 180), math.radians(20 * idx + 240), math.radians(120))
        tor.keyframe_insert(data_path="rotation_euler", frame=TOTAL_FRAMES)

    random.seed(42)
    node_mat = make_mat("NodeMat", sec_col, metallic=0.7, roughness=0.3, emit_rgba=sec_col, emit_strength=3.0)
    for i in range(18):
        ang = (i / 18.0) * math.tau
        r = 3.2 + (i % 3) * 0.55
        bpy.ops.mesh.primitive_cube_add(size=0.24, location=(math.cos(ang) * r, math.sin(ang) * r, 0.5 + ((i % 5) - 2) * 0.45))
        nd = bpy.context.active_object
        nd.data.materials.append(node_mat)

bpy.ops.render.render(animation=True)
'''


def render_blender_3d_beat(
    beat: Dict,
    topic: str,
    out_mp4: Path,
    mood: str = "cyan_tech",
    duration_sec: float = 6.0,
) -> Tuple[bool, str]:
    """Render a true 1080x1920 @ 30fps 3D scene via Headless Blender CLI (0 API tokens)."""
    blender_bin = find_blender()
    if not blender_bin:
        return False, "blender_cli_missing"

    accent, sec = MOOD_ACCENTS.get(mood, ("#38BDF8", "#FACC15"))
    blob = f"{topic} {beat.get('visual_rationale','')} {beat.get('caption_text','')}".lower()
    if any(w in blob for w in ("tanker", "mine", "ship", "naval", "hormuz", "ocean", "sea", "submarine", "blast", "explosion", "vessel")):
        kind = "maritime_blast"
    else:
        kind = "universal_3d_core"

    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    frames = max(120, min(240, int(round(duration_sec * 30))))

    with tempfile.TemporaryDirectory() as td:
        td_p = Path(td)
        sc_py = td_p / "render_3d.py"
        raw_mp4 = td_p / "blender_raw.mp4"
        sc_py.write_text(BLENDER_SCRIPT, encoding="utf-8")

        env = os.environ.copy()
        env["V6_BLENDER_OUT"] = str(raw_mp4)
        env["V6_SCENE_KIND"] = kind
        env["V6_ACCENT"] = accent
        env["V6_SEC"] = sec
        env["V6_FRAMES"] = str(frames)

        r = subprocess.run([blender_bin, "-b", "-P", str(sc_py)], env=env, capture_output=True, text=True, timeout=180)
        if r.returncode != 0 or not raw_mp4.is_file():
            return False, f"blender_fail(rc={r.returncode}):{(r.stderr or r.stdout)[-180:]}"

        ff = _find_ffmpeg()
        if ff:
            subprocess.run([
                ff, "-y", "-i", str(raw_mp4),
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
                "-r", "30", "-g", "15", "-keyint_min", "15", "-bf", "0",
                "-pix_fmt", "yuv420p", "-an",
                "-video_track_timescale", "30000", "-movflags", "+faststart",
                str(out_mp4),
            ], check=True, capture_output=True, timeout=60)
        else:
            shutil.copy2(raw_mp4, out_mp4)

    if out_mp4.is_file() and out_mp4.stat().st_size > 40_000:
        return True, f"v60_blender_3d({kind})"
    return False, "blender_empty_mp4"