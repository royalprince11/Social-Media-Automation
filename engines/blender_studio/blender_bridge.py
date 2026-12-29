"""
Blender 3D Documentary Engine Bridge (engines/blender_studio/).
Strict OpenBot 3D Rules:
- One asset at a time, reusable hero .glb character model
- Fast EEVEE rendering for background shots; Cycles reserved for hero shots or Kaggle offload
- Pipes rendered frames directly into FFmpeg (libx264, yuv420p)
- Never paints text inside 3D geometry (screen graphics & typography added in Video Editor)
- HONESTY RULE: If Blender / blender_mcp is not installed, accurately reports missing status
  and never fakes 3D with 2D static templates.
"""
import os
import sys
import json
import socket
import shutil
import subprocess
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple

BLENDER_STUDIO_DIR = Path(__file__).resolve().parent
REPO_ROOT = BLENDER_STUDIO_DIR.parents[1]
BLENDER_MCP_PORT = 9876
DEFAULT_HDRI_CANDIDATES = (
    REPO_ROOT / "assets" / "3d_library" / "hdri" / "studio.hdr",
    REPO_ROOT / "v3_output" / "hdri_cache" / "studio_small_09_1k.hdr",
)


def resolve_blender_binary() -> Optional[Path]:
    """Shared Blender binary resolver (checks BLENDER_BIN -> repo blender-5.3.1 -> Program Files 5.3 -> PATH)."""
    for env_key in ("BLENDER_BIN", "BLENDER_EXE"):
        raw = str(os.getenv(env_key) or "").strip().strip('"')
        if raw and Path(raw).is_file():
            return Path(raw)

    repo_local = REPO_ROOT / "engines" / "blender_bin" / "blender-5.3.1-windows-x64" / "blender.exe"
    if repo_local.is_file():
        return repo_local

    prog_53 = Path(r"C:\Program Files\Blender Foundation\Blender 5.3\blender.exe")
    if prog_53.is_file():
        return prog_53

    which_bin = shutil.which("blender")
    if which_bin:
        return Path(which_bin)

    blender_bin_dir = REPO_ROOT / "engines" / "blender_bin"
    if blender_bin_dir.is_dir():
        for exe in sorted(blender_bin_dir.rglob("blender.exe"), reverse=True):
            if exe.is_file():
                return exe

    for bp in (
        Path("C:/Program Files/Blender Foundation"),
        Path("C:/Program Files (x86)/Blender Foundation"),
        Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Blender Foundation",
    ):
        if bp.exists():
            for sub in sorted(bp.iterdir(), reverse=True):
                exe = sub / "blender.exe"
                if exe.is_file():
                    return exe
    for posix_bin in ("/usr/bin/blender", "/usr/local/bin/blender"):
        if Path(posix_bin).is_file():
            return Path(posix_bin)
    return None


def resolve_studio_hdri() -> Optional[Path]:
    for cand in DEFAULT_HDRI_CANDIDATES:
        if cand.is_file():
            return cand
    return None


def get_eevee_render_config() -> Dict[str, Any]:
    """i5 13th Gen friendly headless Blender 5.3 EEVEE defaults (no accidental CPU Cycles)."""
    hdri = resolve_studio_hdri()
    return {
        "engine": "BLENDER_EEVEE",
        "fallback_engine": "BLENDER_EEVEE_NEXT",
        "eevee_samples": 16,
        "resolution": (1080, 1920),
        "fps": 30,
        "hdri_path": str(hdri) if hdri else "",
        "hdri_strength": 1.15,
        "smooth_camera": True,
        "callout_lighting": True,
        "log_frame_progress": True,
    }


class BlenderStudioBridge:
    """Interface to Blender 3D runtime and blender_mcp socket server."""

    @classmethod
    def find_blender_binary(cls) -> Optional[Path]:
        """Locates Blender executable via the single shared resolver."""
        return resolve_blender_binary()

    @classmethod
    def check_mcp_socket(cls, host: str = "127.0.0.1", port: int = BLENDER_MCP_PORT, timeout: float = 1.0) -> bool:
        """Probes if blender_mcp socket server is actively listening on port 9876."""
        try:
            with socket.create_connection((host, port), timeout=timeout):
                return True
        except (socket.timeout, ConnectionRefusedError, OSError):
            return False

    @classmethod
    def get_status(cls) -> Dict[str, Any]:
        """Returns honest, transparent status of the 3D Blender Engine."""
        blender_bin = cls.find_blender_binary()
        is_installed = blender_bin is not None
        mcp_connected = cls.check_mcp_socket()

        if not is_installed:
            status_text = "MISSING"
            message = "Blender is not installed on this PC. (Download from blender.org or offload 3D to Kaggle/Cloud)."
        elif not mcp_connected:
            status_text = "INSTALLED_OFFLINE"
            message = f"Blender binary found at {blender_bin}, but blender_mcp is not running on port {BLENDER_MCP_PORT}."
        else:
            status_text = "READY"
            message = f"Blender binary ready at {blender_bin} with blender_mcp active on port {BLENDER_MCP_PORT}."

        return {
            "engine": "blender_studio",
            "installed": is_installed,
            "binary_path": str(blender_bin) if blender_bin else None,
            "mcp_port": BLENDER_MCP_PORT,
            "mcp_active": mcp_connected,
            "status": status_text,
            "message": message
        }

    @classmethod
    def run_cube_test(cls, output_dir: Path) -> Dict[str, Any]:
        """
        Executes a live cube-render connection test if Blender is installed.
        Refuses to fake results if Blender is not installed.
        """
        status = cls.get_status()
        if not status["installed"]:
            return {
                "success": False,
                "error": "Honesty Rule: Blender binary is not installed on the system. Cannot run cube render test.",
                "status": status
            }

        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        cube_script = BLENDER_STUDIO_DIR / "test_cube.py"
        output_image = output_dir / "cube_test.png"

        script_content = f"""
import bpy
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.mesh.primitive_cube_add(size=2, location=(0, 0, 0))
light_data = bpy.data.lights.new(name="Sun", type='SUN')
light_object = bpy.data.objects.new(name="Sun", object_data=light_data)
bpy.context.collection.objects.link(light_object)
light_object.location = (5, 5, 10)
cam_data = bpy.data.cameras.new(name="Camera")
cam_obj = bpy.data.objects.new(name="Camera", object_data=cam_data)
bpy.context.collection.objects.link(cam_obj)
cam_obj.location = (4, -4, 3)
cam_obj.rotation_euler = (1.1, 0, 0.78)
bpy.context.scene.camera = cam_obj
bpy.context.scene.render.resolution_x = 1080
bpy.context.scene.render.resolution_y = 1920
bpy.context.scene.render.engine = 'BLENDER_EEVEE_NEXT' if hasattr(bpy.types, 'RenderSettings') else 'BLENDER_EEVEE'
bpy.context.scene.render.filepath = r"{str(output_image)}"
bpy.ops.render.render(write_still=True)
"""
        with open(cube_script, "w", encoding="utf-8") as f:
            f.write(script_content)

        cmd = [
            str(status["binary_path"]),
            "-b",
            "-P", str(cube_script)
        ]
        res = subprocess.run(cmd, capture_output=True, text=True)
        success = output_image.exists() and output_image.stat().st_size > 5000
        return {
            "success": success,
            "output_image": str(output_image) if success else None,
            "stdout": res.stdout[-400:] if res.stdout else "",
            "stderr": res.stderr[-400:] if res.stderr else ""
        }
