"""
V4.2 Headless ZeroGPU H200 3D Video Engine (FLUX.1-schnell + Wan2.2-I2V-A14B via gradio_client)
- 100% automated headless Python API (works on local laptop AND GitHub Actions).
- ZERO browser, ZERO manual copy-paste, ZERO Kaggle batch queue, ZERO laptop GPU/CPU bottleneck.
"""
import os
import shutil
import subprocess
import time
from pathlib import Path
from typing import Dict, Optional, Tuple

from .config import load_env_file
from .depth3d_engine import build_cinematic_3d_prompt, generate_photorealistic_scene

ZEROGPU_SPACES = (
    "zerogpu-aoti/wan2-2-fp8da-aoti-faster",
    "Wan-AI/Wan2.2-I2V-A14B",
)


def _find_ffmpeg() -> Optional[str]:
    ff = shutil.which("ffmpeg")
    if ff:
        return ff
    try:
        from v2_studio.voice_engine import find_ffmpeg
        return find_ffmpeg()
    except Exception:
        return None


def _extract_video_path(res) -> Optional[Path]:
    if isinstance(res, str) and Path(res).is_file():
        return Path(res)
    if isinstance(res, dict):
        for k in ("video", "path", "url"):
            v = res.get(k)
            if isinstance(v, str) and Path(v).is_file():
                return Path(v)
            if isinstance(v, dict):
                p = _extract_video_path(v)
                if p:
                    return p
    if isinstance(res, (list, tuple)):
        for item in res:
            p = _extract_video_path(item)
            if p:
                return p
    return None


def build_wan_motion_prompt(beat: Dict, topic: str, mode: str) -> str:
    """Create a dynamic, physically grounded motion prompt for Wan2.2-I2V-A14B."""
    rat = str(beat.get("visual_rationale") or "")
    cap = str(beat.get("caption_text") or "")
    norm = (mode or "").replace("3d_", "").lower()

    if norm == "blast_impact":
        return (
            "Camera pushes smoothly forward down the rocky underground tunnel. "
            "Gas pockets near the ceiling suddenly ignite into a dramatic expanding fiery explosion and shockwave rushing forward, "
            "dislodging jagged dark coal rocks, sparks, and billowing thick volumetric smoke toward the lens. Fluid 3D documentary motion."
        )
    if norm == "rescue_bypass":
        return (
            "Smooth 3D tracking camera glides forward behind rescue engineers in high-visibility helmets and glowing LED headlamps "
            "actively walking through the narrow reinforced emergency bypass tunnel. Bright headlamp beams cut through swirling cool mist "
            "and fresh-air ventilation steam as the team advances past rubble. Fluid realistic character walking motion."
        )
    if norm == "underground_shaft":
        return (
            "Smooth cinematic 3D first-person camera glides steadily downward along the wet mine railway tracks deep into the inclined underground shaft. "
            "Hanging industrial amber cage lamps sway gently casting flickering light across damp rocky walls and steel arch ribs while thick toxic haze drifts upward. "
            "Fluid immersive documentary descent."
        )
    return (
        f"Smooth cinematic 3D documentary camera fly-through showing {rat or cap or topic}. "
        "Dynamic physical motion, volumetric atmospheric lighting, realistic moving elements, ultra-sharp 3D animation."
    )


def animate_keyframe_zerogpu(
    keyframe_jpg: Path,
    motion_prompt: str,
    out_mp4: Path,
    duration_sec: float = 4.0,
    steps: int = 6,
    slow_factor: float = 1.32,
) -> Tuple[bool, str]:
    """Animate any 9:16 keyframe headless on HuggingFace ZeroGPU H200 (Wan2.2-I2V-A14B)."""
    load_env_file()
    hf_token = (os.getenv("HF_TOKEN") or "").strip()
    if not hf_token or not keyframe_jpg.is_file():
        return False, "missing_hf_token_or_keyframe"

    from gradio_client import Client, handle_file

    last_err = ""
    for sp_id in ZEROGPU_SPACES:
        try:
            t0 = time.time()
            client = Client(sp_id, token=hf_token)
            api = client.view_api(return_format="dict")
            named = api.get("named_endpoints") or {}

            chosen_ep = None
            for ep_name, ep_meta in named.items():
                low = ep_name.lower()
                if any(k in low for k in ("generate", "predict", "infer", "run", "video", "i2v")):
                    chosen_ep = (ep_name, ep_meta)
                    break
            if not chosen_ep and named:
                chosen_ep = next(iter(named.items()))
            if not chosen_ep:
                continue

            ep_name, ep_meta = chosen_ep
            params = ep_meta.get("parameters") or []
            kwargs = {}
            img_set = False
            prompt_set = False
            for p in params:
                pname = p.get("parameter_name") or ""
                comp = (p.get("component") or "").lower()
                lbl = (p.get("label") or "").lower()
                has_def = p.get("parameter_has_default", False)
                if not img_set and ("image" in comp or "image" in pname.lower() or "start" in lbl):
                    kwargs[pname] = handle_file(str(keyframe_jpg))
                    img_set = True
                elif not prompt_set and ("textbox" in comp or "prompt" in pname.lower()) and "neg" not in pname.lower() and "neg" not in lbl:
                    kwargs[pname] = motion_prompt
                    prompt_set = True
                elif "neg" in pname.lower() or "neg" in lbl:
                    kwargs[pname] = "static image, frozen statue, blurry, distorted text, watermark, subtitle, low quality"
                elif "duration" in pname.lower() or "seconds" in pname.lower():
                    kwargs[pname] = float(duration_sec)
                elif "step" in pname.lower():
                    kwargs[pname] = int(steps)
                elif has_def:
                    kwargs[pname] = p.get("parameter_default")

            res = client.predict(api_name=ep_name, **kwargs)
            vid_p = _extract_video_path(res)
            if not vid_p or not vid_p.is_file():
                last_err = f"{sp_id}:no_video_returned"
                continue

            out_mp4.parent.mkdir(parents=True, exist_ok=True)
            ff = _find_ffmpeg()
            if ff:
                vf = (
                    f"scale=1080:1920:force_original_aspect_ratio=increase:flags=lanczos,"
                    f"crop=1080:1920,unsharp=5:5:0.45:5:5:0.0,"
                    f"setpts={slow_factor:.3f}*PTS,fps=30,format=yuv420p"
                )
                subprocess.run([
                    ff, "-y", "-i", str(vid_p),
                    "-vf", vf, "-r", "30", "-an",
                    "-c:v", "libx264", "-preset", "medium", "-crf", "18",
                    "-g", "15", "-keyint_min", "15", "-bf", "0",
                    "-video_track_timescale", "30000", "-movflags", "+faststart",
                    str(out_mp4),
                ], check=True, capture_output=True, timeout=90)
            else:
                shutil.copy2(vid_p, out_mp4)

            if out_mp4.is_file() and out_mp4.stat().st_size > 80_000:
                dt = round(time.time() - t0, 1)
                return True, f"v42_wan22_h200({sp_id.split('/')[-1]},{dt}s)"
        except Exception as exc:
            last_err = f"{sp_id}:{str(exc)[:140]}"
            continue

    return False, f"zerogpu_failed:{last_err}"


def render_wan22_3d_explainer(
    mode: str,
    beat: Dict,
    topic: str,
    out_mp4: Path,
) -> Tuple[bool, str]:
    """Generate UE5/Blender-3D Keyframe (FLUX) -> Animate on H200 ZeroGPU (Wan2.2-I2V-A14B)."""
    kf_jpg = out_mp4.with_suffix(".wan_kf.jpg")
    kf_prompt = (
        "Cinematic 3D documentary animation still frame in the style of Unreal Engine 5 and Blender Cycles explainer film. "
        + build_cinematic_3d_prompt(beat, topic, mode)
    )
    ok_kf, src_kf = generate_photorealistic_scene(kf_prompt, kf_jpg)
    if not ok_kf or not kf_jpg.is_file():
        return False, f"kf_gen_fail:{src_kf}"

    motion_prompt = build_wan_motion_prompt(beat, topic, mode)
    ok_v, src_v = animate_keyframe_zerogpu(kf_jpg, motion_prompt, out_mp4, duration_sec=4.0, steps=6, slow_factor=1.32)
    if ok_v:
        return True, f"{src_kf}->{src_v}"
    return False, src_v