"""
V4.3 Universal Headless ZeroGPU H200 3D Video Engine (FLUX.1-schnell + Wan2.2-I2V-A14B)
- 100% topic-agnostic: works for Space, Biology, Physics, History, Engineering, Tech, Finance, Disaster.
- TRUE 30fps Optical-Flow Motion Interpolation (`minterpolate=mi_mode=mci`) BEFORE 1080p Lanczos upscale
  -> completely eliminates 12fps/16fps stutter ("fans-fans ke chalna")!
- Clean 2.5s hold cushion (`tpad`) so Remotion <OffthreadVideo> never cuts short or glitches.
"""
import os
import shutil
import subprocess
import time
from pathlib import Path
from typing import Dict, Optional, Tuple

from .config import load_env_file
from .depth3d_engine import generate_photorealistic_scene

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


def build_universal_3d_prompts(beat: Dict, topic: str) -> Tuple[str, str]:
    """Build topic-specific 3D keyframe + dynamic camera/action motion prompts for ANY domain."""
    scene_custom = str(beat.get("scene_3d_prompt") or "").strip()
    motion_custom = str(beat.get("motion_3d_prompt") or "").strip()
    rat = str(beat.get("visual_rationale") or "").strip()
    cap = str(beat.get("caption_text") or "").strip()
    ex = beat.get("explainer_3d") if isinstance(beat.get("explainer_3d"), dict) else {}
    ex_title = str(ex.get("title") or "").strip()

    core_subject = scene_custom or rat or ex_title or cap or topic
    keyframe_prompt = (
        f"Cinematic 3D documentary animation still frame in the style of Unreal Engine 5 and Blender Cycles explainer film. "
        f"Topic context: {topic}. Exact scene: {core_subject}. "
        f"Rich physical depth with strong foreground, detailed hero subject in midground, dramatic volumetric lighting, "
        f"ultra-sharp physically based 3D materials, 9:16 vertical framing. NO text, NO words, NO labels, NO watermark."
    )

    if motion_custom:
        motion_prompt = (
            f"{motion_custom}. Smooth continuous cinematic 3D camera glide, natural fluid physics and volumetric lighting motion, "
            f"high frame stability, photorealistic documentary 3D animation."
        )
    else:
        motion_prompt = (
            f"Smooth continuous 3D documentary camera fly-through showcasing {core_subject} for {topic}. "
            f"Realistic fluid physical movement of main subjects, subtle atmospheric light rays, crisp 3D depth parallax, no sudden cuts."
        )
    return keyframe_prompt, motion_prompt


def _encode_smooth_30fps_1080p(src_vid: Path, out_mp4: Path, slow_factor: float = 1.06) -> bool:
    """
    Two-stage butter-smooth encoder:
      1. Optical-flow motion interpolation (16fps -> TRUE 30fps) at native low resolution (fast & artifact-free)
      2. Crisp Lanczos 1080x1920 upscale + subtle unsharp + 2.5s end-hold pad for <OffthreadVideo>
    """
    ff = _find_ffmpeg()
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    if not ff:
        shutil.copy2(src_vid, out_mp4)
        return out_mp4.is_file()

    vf_mci = (
        f"setpts={slow_factor:.3f}*PTS,"
        f"minterpolate=fps=30:mi_mode=mci:mc_mode=obmc:me_mode=bidir:vsbmc=1,"
        f"scale=1080:1920:force_original_aspect_ratio=increase:flags=lanczos,"
        f"crop=1080:1920,unsharp=5:5:0.42:5:5:0.0,"
        f"tpad=stop_mode=clone:stop_duration=2.5,format=yuv420p"
    )
    vf_blend = (
        f"setpts={slow_factor:.3f}*PTS,"
        f"minterpolate=fps=30:mi_mode=blend,"
        f"scale=1080:1920:force_original_aspect_ratio=increase:flags=lanczos,"
        f"crop=1080:1920,unsharp=5:5:0.42:5:5:0.0,"
        f"tpad=stop_mode=clone:stop_duration=2.5,format=yuv420p"
    )

    for vf in (vf_mci, vf_blend):
        cmd = [
            ff, "-y", "-i", str(src_vid),
            "-vf", vf, "-r", "30", "-an",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
            "-g", "15", "-keyint_min", "15", "-bf", "0",
            "-video_track_timescale", "30000", "-movflags", "+faststart",
            str(out_mp4),
        ]
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
            if r.returncode == 0 and out_mp4.is_file() and out_mp4.stat().st_size > 80_000:
                return True
        except Exception:
            continue
    return False


def animate_keyframe_zerogpu(
    keyframe_jpg: Path,
    motion_prompt: str,
    out_mp4: Path,
    duration_sec: float = 5.0,
    steps: int = 6,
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
                    kwargs[pname] = "static image, frozen, stutter, jerky motion, blurry, distorted text, watermark, subtitle, low quality"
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

            if _encode_smooth_30fps_1080p(vid_p, out_mp4, slow_factor=1.06):
                dt = round(time.time() - t0, 1)
                return True, f"v43_wan22_mci30({sp_id.split('/')[-1]},{dt}s)"
            last_err = f"{sp_id}:encode_failed"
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
    """Generate bespoke UE5/Blender-3D Keyframe (FLUX) -> Animate at smooth 30fps on H200 ZeroGPU."""
    kf_jpg = out_mp4.with_suffix(".wan_kf.jpg")
    kf_prompt, motion_prompt = build_universal_3d_prompts(beat, topic)
    ok_kf, src_kf = generate_photorealistic_scene(kf_prompt, kf_jpg)
    if not ok_kf or not kf_jpg.is_file():
        return False, f"kf_gen_fail:{src_kf}"

    ok_v, src_v = animate_keyframe_zerogpu(kf_jpg, motion_prompt, out_mp4, duration_sec=5.0, steps=6)
    if ok_v:
        return True, f"{src_kf}->{src_v}"
    return False, src_v