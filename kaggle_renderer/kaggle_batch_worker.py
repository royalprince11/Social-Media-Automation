"""
Kaggle GPU Batch Rendering Worker (₹0 Acceleration on 2x Tesla T4).
Overhauled Audio-First 1080x1920 Vertical (9:16) Multi-Scene Pipeline:
- Audio-First Timing: Every scene's duration is set directly from the exact spoken audio length.
- 5 Distinct Visual Beat Archetypes:
  * Beat 1: Hook & Contrast (High-contrast comparison framing, radial embers)
  * Beat 2: Context & Real-World Setup (Multi-layer depth, institutional citation badge)
  * Beat 3: Mechanism Breakdown (3-stage connected flowchart, glowing active node)
  * Beat 4: Scale, Map, Timeline or Evidence Beat (Telemetry gauges, empirical metrics)
  * Beat 5: Payoff, Insight & Clean Loop (Concentric radiant loop rings, golden takeaway card)
- High-definition neural voiceover via edge-tts with procedural fallback.
- Procedural sound effects (second-0 impact hit, whooshes, ambient synth bed).
- Precision ASS kinetic subtitles burned in 9:16 safe zone with word-level pop highlights.
- Hardware NVENC GPU encoding with automatic libx264 fallback.
- Strict Audio/Visual integrity verification & cryptographic SHA256 checksums.
"""
import os
import sys
import math
import wave
import json
import time
import shutil
import hashlib
import struct
import asyncio
import argparse
import subprocess
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

# Add repo root to sys.path so 'app' can be imported when running from any working directory
_repo_root = str(Path(__file__).resolve().parent.parent)
if _repo_root not in sys.path:
    sys.path.insert(0, _repo_root)

try:
    from app.core.motion_engine import CodeDrivenMotionDirector
    MOTION_ENGINE_AVAILABLE = True
except Exception:
    MOTION_ENGINE_AVAILABLE = False

try:
    from app.core.video_standards import (
        NICHE_VISUAL_PALETTES,
        get_palette_for_niche,
        verify_media_integrity
    )
except ImportError:
    NICHE_VISUAL_PALETTES = {}
    get_palette_for_niche = None
    verify_media_integrity = None

# Safe imports for Cloud GPU Acceleration on 2x Tesla T4
try:
    import torch
    import diffusers
    from diffusers import AutoPipelineForText2Image
    import transformers
    import accelerate
    import safetensors
    DIFFUSION_SUPPORT_AVAILABLE = True
except ImportError:
    DIFFUSION_SUPPORT_AVAILABLE = False

WIDTH = 1080
HEIGHT = 1920
FPS = 30

PALETTES = {
    "Dark Psychology & Human Behaviour": {
        "voice": "hi-IN-MadhurNeural",
        "bg_top": (14, 4, 22),
        "bg_bottom": (3, 1, 6),
        "accent": (239, 68, 68),
        "accent_sec": (217, 70, 239),
        "highlight_color": "&H0000FFFF",
        "tag": "DARK PSYCHOLOGY"
    },
    "AI, Future Tech & Gadgets": {
        "voice": "hi-IN-MadhurNeural",
        "bg_top": (2, 10, 32),
        "bg_bottom": (1, 3, 14),
        "accent": (6, 182, 212),
        "accent_sec": (59, 130, 246),
        "highlight_color": "&H00FFFF00",
        "tag": "FUTURE TECH & AI"
    },
    "Space, Universe & Unsolved Mysteries": {
        "voice": "hi-IN-MadhurNeural",
        "bg_top": (12, 6, 28),
        "bg_bottom": (2, 1, 8),
        "accent": (139, 92, 246),
        "accent_sec": (99, 102, 241),
        "highlight_color": "&H00FFAAFA",
        "tag": "COSMIC MYSTERIES"
    },
    "Mind-Blowing Facts & Science Explainers": {
        "voice": "hi-IN-SwaraNeural",
        "bg_top": (2, 26, 18),
        "bg_bottom": (1, 8, 4),
        "accent": (16, 185, 129),
        "accent_sec": (20, 184, 166),
        "highlight_color": "&H0055FF88",
        "tag": "SCIENCE EXPLAINED"
    },
    "Business Case Studies & Money Psychology": {
        "voice": "hi-IN-MadhurNeural",
        "bg_top": (26, 18, 4),
        "bg_bottom": (8, 5, 1),
        "accent": (245, 158, 11),
        "accent_sec": (217, 119, 6),
        "highlight_color": "&H0000E6FF",
        "tag": "MONEY & EMPIRE"
    }
}
DEFAULT_PALETTE = PALETTES["Mind-Blowing Facts & Science Explainers"]

class CloudDiffusionGenerator:
    """
    Kaggle 2x Tesla T4 Cloud Accelerator for Generative Visual Backdrops.
    - Uses PyTorch + Diffusers with FP16 precision on Tesla T4.
    - Safe error handling: catches any CUDA OOM or model download/weight failure.
    - Gracefully falls back to procedural visual rendering without failing the pipeline.
    """
    _pipeline = None
    _init_attempted = False

    @classmethod
    def get_pipeline(cls):
        if not DIFFUSION_SUPPORT_AVAILABLE:
            return None
        if cls._init_attempted:
            return cls._pipeline
        cls._init_attempted = True

        try:
            if not torch.cuda.is_available():
                print("[!] Notice: CUDA not available on this worker node. Skipping cloud diffusion.")
                return None

            device = "cuda:0"
            dtype = torch.float16
            gpu_name = torch.cuda.get_device_name(0)
            print(f"[+] Initializing Kaggle Cloud Diffusers on {gpu_name} (FP16)...")

            model_id = os.environ.get("DIFFUSION_MODEL_ID", "stabilityai/sdxl-turbo")
            pipe = AutoPipelineForText2Image.from_pretrained(
                model_id,
                torch_dtype=dtype,
                variant="fp16",
                use_safetensors=True
            )
            pipe.to(device)
            if hasattr(pipe, "enable_attention_slicing"):
                pipe.enable_attention_slicing()
            cls._pipeline = pipe
            print(f"[+] Cloud Diffusion pipeline loaded successfully on {device}.")
            return cls._pipeline
        except Exception as e:
            print(f"[!] Warning: Diffusers model load failed ({e}). Gracefully falling back to procedural visual rendering.")
            cls._pipeline = None
            return None

    @classmethod
    def generate_scene_backdrop(cls, prompt: str, out_path: Path) -> bool:
        """Attempts diffusion generation; returns True if generated, False on fallback."""
        pipe = cls.get_pipeline()
        if pipe is None:
            return False
        try:
            image = pipe(prompt=prompt, num_inference_steps=2, guidance_scale=0.0).images[0]
            image = image.resize((WIDTH, HEIGHT), Image.Resampling.LANCZOS)
            image.save(str(out_path))
            return True
        except Exception as e:
            print(f"[!] Warning: Diffusion scene generation failed ({e}). Using procedural fallback.")
            return False

def detect_ffmpeg_bin() -> str:
    """Detects available ffmpeg binary across environments (Kaggle Linux / Windows)."""
    sys_ffmpeg = shutil.which("ffmpeg")
    if sys_ffmpeg:
        return sys_ffmpeg
    try:
        import static_ffmpeg
        ffmpeg_bin, _ = static_ffmpeg.run.get_or_fetch_platform_executables_else_raise()
        return ffmpeg_bin
    except Exception:
        pass
    return "ffmpeg"

def detect_gpu_accel(ffmpeg_bin: str) -> str:
    """Checks if NVIDIA NVENC actually executes on this hardware."""
    try:
        cmd = [ffmpeg_bin, "-y", "-f", "lavfi", "-i", "color=c=black:s=64x64:d=0.1", "-c:v", "h264_nvenc", "-f", "null", "-"]
        res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=4)
        if res.returncode == 0:
            return "h264_nvenc"
    except Exception:
        pass
    return "libx264"

def compute_sha256(file_path: Path) -> str:
    h = hashlib.sha256()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()

def estimate_audio_duration(file_path: Path) -> float:
    ffprobe_bin = shutil.which("ffprobe")
    if not ffprobe_bin:
        try:
            import static_ffmpeg
            _, ffprobe_bin = static_ffmpeg.run.get_or_fetch_platform_executables_else_raise()
        except Exception:
            pass
    if ffprobe_bin:
        try:
            cmd = [
                ffprobe_bin, "-v", "error", "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=1", str(file_path)
            ]
            res = subprocess.run(cmd, capture_output=True, text=True, timeout=6)
            val = float(res.stdout.strip())
            if val > 1.0:
                return val
        except Exception:
            pass
    size = file_path.stat().st_size
    return max(4.0, min(20.0, size / 16000.0))

def synthesize_audio_segment(text: str, voice: str, out_file: Path) -> float:
    """
    Synthesizes voiceover audio:
    1. Primary: edge-tts (High-fidelity Azure Neural Voice)
    2. Secondary: pyttsx3 (Offline SAPI5/eSpeak TTS engine)
    3. Tertiary: Procedural acoustic voice simulation
    """
    # 1. Primary: edge-tts
    try:
        import edge_tts
        import concurrent.futures

        async def _run_edge():
            comm = edge_tts.Communicate(text, voice, rate="+4%", volume="+0%")
            await comm.save(str(out_file))

        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            loop = None

        if loop and loop.is_running():
            with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                pool.submit(lambda: asyncio.run(_run_edge())).result()
        else:
            asyncio.run(_run_edge())

        if out_file.exists() and out_file.stat().st_size > 500:
            # Trailing silence cushion so the last word is never cut off
            ffmpeg_bin = detect_ffmpeg_bin()
            pad_tmp = out_file.with_suffix(".padded.mp3")
            cmd_pad = [ffmpeg_bin, "-y", "-i", str(out_file), "-af", "apad=pad_dur=0.35", str(pad_tmp)]
            res = subprocess.run(cmd_pad, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            if res.returncode == 0 and pad_tmp.exists() and pad_tmp.stat().st_size > 500:
                try:
                    pad_tmp.replace(out_file)
                except Exception:
                    pass

            return estimate_audio_duration(out_file)
    except Exception as e:
        print(f"[*] edge-tts failed ({e}), attempting pyttsx3 offline fallback...")

    # 2. Secondary: pyttsx3 offline fallback
    try:
        import pyttsx3
        wav_tmp = out_file.with_suffix(".tmp.wav")
        engine = pyttsx3.init()
        engine.setProperty("rate", 165)
        engine.save_to_file(text, str(wav_tmp))
        engine.runAndWait()
        if wav_tmp.exists() and wav_tmp.stat().st_size > 500:
            ffmpeg_bin = detect_ffmpeg_bin()
            cmd_conv = [ffmpeg_bin, "-y", "-i", str(wav_tmp), "-b:a", "128k", str(out_file)]
            subprocess.run(cmd_conv, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            try:
                wav_tmp.unlink()
            except Exception:
                pass
            dur = estimate_audio_duration(out_file)
            if dur > 2.0:
                print(f"[+] pyttsx3 offline voice synthesized on worker ({dur:.2f}s)")
                return dur
    except Exception as e:
        print(f"[*] pyttsx3 failed ({e}), using procedural acoustic fallback...")

    # 3. Tertiary: Procedural acoustic fallback
    duration = max(4.0, min(18.0, len(text.split()) / 2.5))
    generate_procedural_speech(duration, out_file)
    return duration

def generate_procedural_speech(duration_sec: float, out_file: Path):
    """Emergency speech fallback: offline pyttsx3 or low-volume ambient presence."""
    try:
        import pyttsx3
        engine = pyttsx3.init()
        wav_path = out_file.with_suffix(".wav")
        engine.save_to_file("Verified empirical observation. The data demonstrates clear pattern consistency.", str(wav_path))
        engine.runAndWait()
        ffmpeg_bin = detect_ffmpeg_bin()
        subprocess.run([ffmpeg_bin, "-y", "-i", str(wav_path), "-b:a", "192k", str(out_file)], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if wav_path.exists():
            wav_path.unlink()
        return
    except Exception:
        pass

    ffmpeg_bin = detect_ffmpeg_bin()
    cmd = [
        ffmpeg_bin, "-y",
        "-f", "lavfi", "-i", f"anoisesrc=c=pink:r=24000:d={duration_sec},bandpass=f=800:w=400,volume=0.04",
        "-c:a", "libmp3lame", "-b:a", "128k",
        str(out_file)
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

def parse_or_create_beats(
    topic: str,
    hook: str,
    script_text: str,
    niche: str,
    visual_cards_input: Optional[Dict[str, Any]] = None,
    visual_prompts_input: Optional[List[Dict[str, Any]]] = None
) -> List[Dict[str, Any]]:
    """Extracts or creates 5 distinct structured narrative beats from script text with visual prompts."""
    beat_types = ["HOOK_CONTRAST", "CONTEXT_SETUP", "MECHANISM_BREAKDOWN", "SCALE_EVIDENCE", "PAYOFF_LOOP"]
    motions = ["ZOOM_IN", "PAN_LEFT", "ZOOM_IN", "PAN_RIGHT", "ZOOM_OUT"]

    parsed_texts = []
    for line in script_text.splitlines():
        line = line.strip()
        if not line:
            continue
        if line.startswith("[") and ":" in line:
            _, text_part = line.split(":", 1)
            parsed_texts.append(text_part.strip())
        elif not line.startswith("["):
            parsed_texts.append(line)

    if len(parsed_texts) < 5:
        parsed_texts = [
            f"{hook} Zyadatar log ise coincidence samajhte hain, lekin empirical research kehti hai ki ye calculated pattern hai.",
            "In real-world environments, this phenomenon changes everything we thought we understood about the system.",
            "Here is the exact mechanism: the initial trigger creates a sudden cognitive vacuum, forcing an involuntary reaction.",
            "To understand the true scale, consider what researchers measured: controlled telemetry proved massive compounding shifts.",
            "Master this single counter-move, and you will spot this hidden pattern every time someone asks..."
        ]

    palette = PALETTES.get(niche, DEFAULT_PALETTE)
    topic_clean = topic.strip().upper()
    niche_clean = niche.strip().upper()
    visual_cards = {
        "myth_label": f"{topic_clean[:22]} • COMMON BELIEF",
        "reality_label": f"{topic_clean[:22]} • STRATEGIC TRUTH",
        "citation_badge": f"{niche_clean[:22]} ANALYSIS",
        "lab_insight": f"KEY FACT: {topic_clean[:32]}",
        "step_1": "STAGE 01: THE INITIAL TRIGGER",
        "step_2": "STAGE 02: THE TACTICAL SHIFT",
        "step_3": "STAGE 03: THE COMPOUNDING IMPACT",
        "metric_val": "100% VERIFIED",
        "metric_label": f"{niche_clean[:22]} BREAKDOWN",
        "takeaway_title": "THE WINNING FORMULA",
        "takeaway_sub": "Master this pattern to stay ahead."
    }
    if visual_cards_input and isinstance(visual_cards_input, dict):
        visual_cards.update(visual_cards_input)

    headlines = [
        visual_cards.get("myth_label", f"{topic.upper()[:24]} • MYTH VS REALITY"),
        visual_cards.get("citation_badge", "DOCUMENTED LABORATORY EXPERIMENT"),
        "3-STAGE INVOLUNTARY MECHANISM",
        visual_cards.get("metric_label", "EMPIRICAL TELEMETRY & MEASUREMENTS"),
        visual_cards.get("takeaway_title", "THE MASTER COUNTER-MOVE")
    ]

    beats = []
    for i in range(5):
        t_idx = min(i, len(parsed_texts) - 1)
        v_prompt = None
        s_query = None
        if visual_prompts_input and i < len(visual_prompts_input):
            vp = visual_prompts_input[i]
            if isinstance(vp, dict):
                v_prompt = vp.get("visual_prompt")
                s_query = vp.get("search_query")
            elif isinstance(vp, str):
                v_prompt = vp

        beats.append({
            "beat_num": i + 1,
            "type": beat_types[i],
            "headline": headlines[i],
            "narration": parsed_texts[t_idx],
            "motion": motions[i],
            "duration_sec": 8.0,
            "start_sec": 0.0,
            "visual_cards": visual_cards,
            "visual_prompt": v_prompt,
            "search_query": s_query
        })
    return beats

def synthesize_audio_first_beats(beats: List[Dict[str, Any]], voice: str, work_dir: Path) -> Tuple[List[Dict[str, Any]], float]:
    """Audio-First: Synthesizes narration per beat and calculates exact duration directly."""
    cumulative = 0.0
    for b in beats:
        idx = b["beat_num"]
        out_audio = work_dir / f"beat_{idx}_voice.mp3"
        dur = synthesize_audio_segment(b["narration"], voice, out_audio)
        dur = max(3.5, dur)
        b["audio_path"] = out_audio
        b["duration_sec"] = dur
        b["start_sec"] = cumulative
        cumulative += dur
    return beats, cumulative

def concat_audio_files(ffmpeg_bin: str, audio_files: List[Path], out_file: Path):
    work_dir = out_file.parent
    concat_txt = work_dir / "audio_concat.txt"
    with open(concat_txt, "w", encoding="utf-8") as f:
        for p in audio_files:
            f.write(f"file '{p.resolve().as_posix()}'\n")
    cmd = [
        ffmpeg_bin, "-y",
        "-f", "concat", "-safe", "0",
        "-i", "audio_concat.txt",
        "-c:a", "libmp3lame", "-b:a", "192k",
        out_file.name
    ]
    subprocess.run(cmd, cwd=str(work_dir), check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

def generate_ass_subtitles(beats: List[Dict[str, Any]], output_path: Path, highlight_color: str):
    """Generates timed ASS subtitles in the safe zone with word-level pop highlights."""
    def format_ts(sec: float) -> str:
        hrs = int(sec // 3600)
        mins = int((sec % 3600) // 60)
        secs = int(sec % 60)
        csecs = int(round((sec - int(sec)) * 100))
        return f"{hrs:01d}:{mins:02d}:{secs:02d}.{min(99, max(0, csecs)):02d}"

    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: ViralShorts,Arial,56,&H00FFFFFF,{highlight_color},&H00000000,&H80000000,-1,0,0,0,100,100,2,0,1,4,2,2,40,40,400,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    events = []
    for b in beats:
        b_start = b["start_sec"]
        b_dur = b["duration_sec"]
        text = b["narration"].strip()
        words = text.split()
        if not words:
            continue
        chunk_size = 4
        word_chunks = [words[i:i + chunk_size] for i in range(0, len(words), chunk_size)]
        chunk_dur = b_dur / max(1, len(word_chunks))

        for idx, chunk in enumerate(word_chunks):
            c_start = b_start + (idx * chunk_dur)
            c_end = c_start + chunk_dur
            s_ts = format_ts(c_start)
            e_ts = format_ts(c_end)
            formatted = []
            for w_idx, w in enumerate(chunk):
                w_up = w.upper()
                if w_idx == 0:
                    formatted.append(f"{{\\c{highlight_color}}}{w_up}{{\\c&H00FFFFFF}}")
                else:
                    formatted.append(w_up)
            events.append(f"Dialogue: 0,{s_ts},{e_ts},ViralShorts,,0,0,0,,{' '.join(formatted)}")

    with open(output_path, "w", encoding="utf-8") as f:
        f.write(header + "\n".join(events) + "\n")

def synthesize_sfx_mix(total_duration: float, cut_times: List[float], out_file: Path):
    """Synthesizes studio-grade acoustic SFX (pink noise air whooshes, damped sub-impacts, UI pops)."""
    try:
        from app.core.audio_engine import AudioEngine
        AudioEngine.generate_timed_sfx_bed(
            total_duration=total_duration,
            scene_cut_times=cut_times,
            output_path=out_file
        )
        return
    except Exception as e:
        print(f"[!] AudioEngine SFX bed fallback: {e}")

    # FFmpeg-based pink noise and filtered sweep synthesis fallback
    ffmpeg_bin = detect_ffmpeg_bin()
    cmd = [
        ffmpeg_bin, "-y",
        "-f", "lavfi", "-i", f"anoisesrc=c=pink:r=44100:d={total_duration},bandpass=f=1100:w=800,volume=0.08",
        "-c:a", "pcm_s16le",
        str(out_file)
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

def get_font_worker(size: int, bold: bool = True) -> ImageFont:
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
        "C:/Windows/Fonts/segoeuib.ttf" if bold else "C:/Windows/Fonts/segoeui.ttf",
        "C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf",
    ]
    for c in candidates:
        if os.path.exists(c):
            try:
                return ImageFont.truetype(c, size)
            except Exception:
                continue
    return ImageFont.load_default()

def get_mono_font_worker(size: int) -> ImageFont:
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf",
        "C:/Windows/Fonts/consola.ttf",
        "C:/Windows/Fonts/cour.ttf",
    ]
    for c in candidates:
        if os.path.exists(c):
            try:
                return ImageFont.truetype(c, size)
            except Exception:
                continue
    return get_font_worker(size, bold=False)

get_system_font = get_font_worker

def wrap_text_worker(text: str, max_chars: int = 40) -> List[str]:
    words = text.split()
    lines = []
    cur = []
    for w in words:
        if sum(len(x) for x in cur) + len(cur) + len(w) <= max_chars:
            cur.append(w)
        else:
            if cur:
                lines.append(" ".join(cur))
            cur = [w]
    if cur:
        lines.append(" ".join(cur))
    return lines or [text]

def draw_scene_frame(
    out_path: Path,
    scene_num: int,
    total_scenes: int,
    beat_type: str,
    headline: str,
    palette: Dict[str, Any],
    visual_cards: Optional[Dict[str, Any]] = None,
    topic: str = "",
    narration: str = "",
    real_visual_meta: Optional[Dict[str, Any]] = None
):
    """
    Multi-Format Full-Bleed 9:16 Vertical Visual Director for Kaggle GPU Worker:
    - 1080x1920 Full-Bleed Photographic / Diagrammatic / Diffusion Hero Canvas
    - Top & Bottom Dark Gradient Scrims for Subtitle & HUD Contrast
    - Sleek Top Category Capsule & Archival Attribution Badge (y = 130-185)
    - Floating Translucent Frosted-Glass HUD Element (y = 270-580)
    - Open Cinematic Motion Field (y = 580-1350)
    - Clean Safe Zone (y = 1350-1850) strictly reserved for burned ASS kinetic subtitles
    """
    w, h = WIDTH, HEIGHT  # 1080, 1920
    if visual_cards is None:
        visual_cards = {}

    primary_rgb = palette.get("accent", (239, 68, 68))
    secondary_rgb = palette.get("accent_sec", (56, 189, 248))

    raw_real_img = None
    source_badge_txt = None
    if real_visual_meta and real_visual_meta.get("local_path"):
        p_img = Path(real_visual_meta["local_path"])
        if p_img.exists():
            try:
                raw_real_img = Image.open(str(p_img)).convert("RGB")
                source_badge_txt = real_visual_meta.get("source_name", "ARCHIVAL VISUAL")
            except Exception:
                raw_real_img = None

    # 1. Full-Bleed Hero Image or Procedural Niche Backdrop
    if raw_real_img is not None:
        iw, ih = raw_real_img.size
        scale = max(w / iw, h / ih)
        nw, nh = int(iw * scale), int(ih * scale)
        scaled = raw_real_img.resize((nw, nh), Image.Resampling.LANCZOS)
        hero = scaled.crop(((nw - w) // 2, (nh - h) // 2, (nw - w) // 2 + w, (nh - h) // 2 + h))
        im = hero
    else:
        c_top = np.array(palette.get("bg_top", (14, 18, 30)), dtype=np.float32)
        c_bot = np.array(palette.get("bg_bottom", (4, 6, 12)), dtype=np.float32)
        grad = np.linspace(0, 1, h)[:, None, None]
        canvas = np.zeros((h, w, 3), dtype=np.uint8)
        canvas[:] = np.clip(c_top * (1 - grad) + c_bot * grad, 0, 255).astype(np.uint8)
        im = Image.fromarray(canvas)

        p_draw = ImageDraw.Draw(im)
        p_accent = primary_rgb if beat_type in ["HOOK_CONTRAST", "MECHANISM_BREAKDOWN"] else secondary_rgb
        for r in range(150, 650, 110):
            p_draw.ellipse([w // 2 - r, 950 - r, w // 2 + r, 950 + r], outline=(*p_accent, 45), width=2)
        for x_line in range(120, w, 200):
            p_draw.line([(x_line, 600), (x_line, 1300)], fill=(30, 42, 65, 40), width=1)
        p_draw.line([(100, 950), (w - 100, 950)], fill=(*p_accent, 60), width=2)

    # 2. Gradient Scrims: Top (0-280) and Bottom (1100-1920)
    scrim = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    sdraw = ImageDraw.Draw(scrim)
    for y in range(280):
        alpha = int(180 * (1.0 - y / 280.0))
        sdraw.line([(0, y), (w, y)], fill=(6, 8, 14, alpha))
    for y in range(1100, 1920):
        alpha = int(220 * ((y - 1100) / 820.0))
        sdraw.line([(0, y), (w, y)], fill=(4, 6, 12, alpha))
    im = Image.alpha_composite(im.convert("RGBA"), scrim).convert("RGB")
    draw = ImageDraw.Draw(im)

    f_huge = get_system_font(64, bold=True)
    f_xl = get_system_font(44, bold=True)
    f_lg = get_system_font(34, bold=True)
    f_md = get_system_font(26, bold=True)
    f_sm = get_system_font(22, bold=False)

    # 3. Top Category Capsule (y: 130-185)
    pill_txt = f"• {palette.get('name_tag', 'FEATURED BREAKTHROUGH')} •"
    pill_box = draw.textbbox((0, 0), pill_txt, font=f_md)
    pw = (pill_box[2] - pill_box[0]) + 50
    draw.rounded_rectangle([w // 2 - pw // 2, 130, w // 2 + pw // 2, 185], radius=27, fill=(12, 16, 26), outline=primary_rgb, width=2)
    draw.text((w // 2, 157), pill_txt, fill=(255, 255, 255), font=f_md, anchor="mm")

    # Top-Right Source Badge
    src_label = source_badge_txt or "ARCHIVAL VISUAL"
    s_badge_txt = f"• {src_label} •"
    b_box = draw.textbbox((0, 0), s_badge_txt, font=get_system_font(18, bold=True))
    bw = (b_box[2] - b_box[0]) + 30
    draw.rounded_rectangle([w - bw - 40, 135, w - 40, 180], radius=10, fill=(10, 14, 22), outline=(80, 100, 140), width=1)
    draw.text((w - bw // 2 - 40, 157), s_badge_txt, fill=(190, 210, 245), font=get_system_font(18, bold=True), anchor="mm")

    # 4. Floating Frosted-Glass HUD Element (y: 270 to 580)
    hud = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    hdraw = ImageDraw.Draw(hud)
    hx1, hy1, hx2, hy2 = 80, 270, w - 80, 580
    hud_accent = primary_rgb if beat_type in ["HOOK_CONTRAST", "MECHANISM_BREAKDOWN"] else (secondary_rgb if beat_type in ["CONTEXT_SETUP", "SCALE_EVIDENCE"] else (245, 158, 11))
    hdraw.rounded_rectangle([hx1, hy1, hx2, hy2], radius=24, fill=(10, 14, 24, 185), outline=(*hud_accent, 220), width=2)
    im = Image.alpha_composite(im.convert("RGBA"), hud).convert("RGB")
    draw = ImageDraw.Draw(im)

    if beat_type == "HOOK_CONTRAST":
        opener_txt = visual_cards.get("concrete_opener")
        if not opener_txt:
            raw_metric = visual_cards.get("metric_val", "")
            for word in raw_metric.split():
                if any(c.isdigit() for c in word) or "$" in word or "₹" in word:
                    opener_txt = word
                    break
        if not opener_txt:
            opener_txt = visual_cards.get("metric_val", "CRITICAL FACTOR")
        opener_txt = opener_txt[:24]

        draw.text((w // 2, 340), opener_txt, fill=(255, 255, 255), font=f_huge, anchor="mm")

        situation_txt = visual_cards.get("situation_tag", visual_cards.get("reality_label", visual_cards.get("myth_label", topic.upper()[:28])))[:34]
        f_sit = f_sm if len(situation_txt) > 26 else f_md
        sit_bbox = draw.textbbox((0, 0), situation_txt, font=f_sit)
        sw = (sit_bbox[2] - sit_bbox[0]) + 40
        draw.rounded_rectangle([w // 2 - sw // 2, 405, w // 2 + sw // 2, 460], radius=14, fill=primary_rgb)
        draw.text((w // 2, 432), situation_txt, fill=(255, 255, 255), font=f_sit, anchor="mm")

        cit_tag = visual_cards.get("citation_badge", "VERIFIED RESEARCH CITATION")[:38]
        draw.text((w // 2, 505), f"• {cit_tag} •", fill=(160, 185, 220), font=f_sm, anchor="mm")

    elif beat_type == "CONTEXT_SETUP":
        myth_txt = visual_cards.get("myth_label", "COMMON PERCEPTION")[:34]
        real_txt = visual_cards.get("reality_label", "MEASURED REALITY")[:34]

        draw.rounded_rectangle([120, 310, w - 120, 380], radius=14, fill=(22, 26, 38), outline=(60, 75, 105), width=1)
        draw.text((150, 345), "MYTH:", fill=(239, 68, 68), font=f_md, anchor="lm")
        draw.text((250, 345), myth_txt, fill=(210, 220, 240), font=f_md, anchor="lm")

        draw.rounded_rectangle([120, 400, w - 120, 470], radius=14, fill=(16, 28, 40), outline=secondary_rgb, width=2)
        draw.text((150, 435), "FACT:", fill=secondary_rgb, font=f_md, anchor="lm")
        draw.text((250, 435), real_txt, fill=(255, 255, 255), font=f_md, anchor="lm")

        cit_tag = visual_cards.get("citation_badge", "DOCUMENTED SCIENTIFIC ARCHIVE")[:38]
        draw.text((w // 2, 515), f"Source: {cit_tag}", fill=(150, 175, 210), font=f_sm, anchor="mm")

    elif beat_type == "MECHANISM_BREAKDOWN":
        s1 = visual_cards.get("step_1", "STAGE 01: Stimulus Trigger")[:32]
        s2 = visual_cards.get("step_2", "STAGE 02: Processing Shift")[:32]
        s3 = visual_cards.get("step_3", "STAGE 03: Measurable Impact")[:32]

        steps = [s1, s2, s3]
        step_y = 305
        for s_idx, st in enumerate(steps):
            is_active = (s_idx == 1)
            bg_col = (26, 20, 34) if is_active else (14, 18, 28)
            border_col = primary_rgb if is_active else (50, 65, 90)
            draw.rounded_rectangle([120, step_y, w - 120, step_y + 65], radius=12, fill=bg_col, outline=border_col, width=2 if is_active else 1)
            led_col = (52, 211, 153) if is_active else (80, 95, 125)
            draw.ellipse([145, step_y + 25, 161, step_y + 41], fill=led_col)
            draw.text((180, step_y + 32), st, fill=(255, 255, 255) if is_active else (190, 205, 225), font=f_md, anchor="lm")
            step_y += 75

    elif beat_type == "SCALE_EVIDENCE":
        metric_val = visual_cards.get("metric_val", "+100% VERIFIED")[:22]
        metric_lbl = visual_cards.get("metric_label", "EMPIRICAL MEASUREMENT")[:36]
        cit_tag = visual_cards.get("citation_badge", "LABORATORY ARCHIVE")[:36]

        draw.text((w // 2, 345), metric_val, fill=(52, 211, 153), font=f_huge, anchor="mm")
        draw.text((w // 2, 430), metric_lbl, fill=(220, 235, 255), font=f_lg, anchor="mm")
        draw.text((w // 2, 505), f"• Verified by {cit_tag} •", fill=(165, 180, 252), font=f_sm, anchor="mm")

    else: # PAYOFF_LOOP
        t_title = visual_cards.get("takeaway_title", "THE CORE LAW")[:34]
        t_sub = visual_cards.get("takeaway_sub", "Observe the foundational patterns.")[:44]

        draw.text((w // 2, 320), "• THE GOLDEN PRINCIPLE •", fill=(245, 158, 11), font=f_md, anchor="mm")
        draw.text((w // 2, 385), t_title, fill=(255, 255, 255), font=f_xl, anchor="mm")
        draw.text((w // 2, 450), t_sub, fill=(210, 225, 245), font=f_lg, anchor="mm")
        draw.text((w // 2, 515), "• LOOPS TO OPENING QUESTION •", fill=(56, 189, 248), font=f_sm, anchor="mm")

    # Save High-DPI Output Frame
    im.save(str(out_path), quality=95)

def render_scene_clip(ffmpeg_bin: str, image_path: Path, output_path: Path, duration_sec: float, motion_type: str, encoder: str):
    total_frames = int(max(30, duration_sec * FPS))
    if motion_type == "ZOOM_IN":
        vf = f"zoompan=z='min(zoom+0.0015,1.15)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={total_frames}:s={WIDTH}x{HEIGHT}:fps={FPS}"
    elif motion_type == "ZOOM_OUT":
        vf = f"zoompan=z='if(lte(zoom,1.0),1.0,1.15-0.0015*on)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={total_frames}:s={WIDTH}x{HEIGHT}:fps={FPS}"
    elif motion_type == "PAN_LEFT":
        vf = f"zoompan=z='1.10':x='iw/2-(iw/zoom/2)+sin(on/30)*35':y='ih/2-(ih/zoom/2)':d={total_frames}:s={WIDTH}x{HEIGHT}:fps={FPS}"
    else:
        vf = f"zoompan=z='1.10':x='iw/2-(iw/zoom/2)-sin(on/30)*35':y='ih/2-(ih/zoom/2)':d={total_frames}:s={WIDTH}x{HEIGHT}:fps={FPS}"

    cmd = [
        ffmpeg_bin, "-y",
        "-loop", "1",
        "-i", str(image_path),
        "-vf", vf,
        "-c:v", encoder,
        "-t", str(duration_sec),
        "-pix_fmt", "yuv420p",
        str(output_path)
    ]
    if encoder == "libx264":
        cmd.insert(-1, "-preset")
        cmd.insert(-1, "ultrafast")
    subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

def render_animated_scene_worker(
    output_path: Path,
    scene_num: int,
    total_scenes: int,
    beat_type: str,
    headline: str,
    topic: str,
    duration_sec: float,
    palette: Dict[str, Any],
    visual_cards: Dict[str, Any],
    real_visual_meta: Optional[Dict[str, Any]] = None,
    motion_type: str = "ZOOM_IN",
    ffmpeg_bin: str = "ffmpeg",
    base_frame_path: Optional[Path] = None,
    encoder: str = "libx264"
):
    if MOTION_ENGINE_AVAILABLE:
        return CodeDrivenMotionDirector.render_animated_scene(
            output_path=output_path,
            scene_num=scene_num,
            total_scenes=total_scenes,
            beat_type=beat_type,
            headline=headline,
            topic=topic,
            duration_sec=duration_sec,
            palette=palette,
            visual_cards=visual_cards,
            real_visual_meta=real_visual_meta,
            motion_type=motion_type,
            ffmpeg_bin=ffmpeg_bin,
            base_frame_path=base_frame_path
        )
    else:
        # Fallback to static frame with zoompan if motion engine not importable
        draw_scene_frame(
            base_frame_path or output_path.with_suffix(".png"),
            scene_num,
            total_scenes,
            beat_type,
            headline,
            palette,
            visual_cards,
            topic=topic,
            real_visual_meta=real_media_meta
        )
        render_scene_clip(ffmpeg_bin, base_frame_path or output_path.with_suffix(".png"), output_path, duration_sec, motion_type, encoder)
        return output_path

def verify_audio_visual_package(ffmpeg_bin: str, file_path: Path) -> Tuple[bool, str]:
    if verify_media_integrity is not None:
        ok, msg, _ = verify_media_integrity(file_path, min_duration=4.0)
        return ok, msg

    if not file_path.exists():
        return False, "Output video does not exist on disk."
    if file_path.stat().st_size < 100 * 1024:
        return False, f"File size too small ({file_path.stat().st_size} bytes)."

    cmd_vol = [
        ffmpeg_bin, "-i", str(file_path),
        "-af", "volumedetect", "-vn", "-sn", "-dn",
        "-f", "null", "NUL" if os.name == "nt" else "/dev/null"
    ]
    max_vol = -99.0
    try:
        res = subprocess.run(cmd_vol, capture_output=True, text=True, timeout=10)
        for line in res.stderr.splitlines():
            if "max_volume:" in line:
                parts = line.split("max_volume:")
                if len(parts) > 1:
                    max_vol = float(parts[1].replace("dB", "").strip())
    except Exception:
        pass

    if max_vol <= -85.0:
        return False, f"Audio verification failed: silent audio track ({max_vol} dB)."

    return True, "Integrity verified."

def hex_to_rgb(hex_str: Any, default: Tuple[int, int, int] = (255, 255, 255)) -> Tuple[int, int, int]:
    if not hex_str or not isinstance(hex_str, str):
        return default
    hex_str = hex_str.strip().lstrip("#")
    if len(hex_str) == 6:
        try:
            return (int(hex_str[0:2], 16), int(hex_str[2:4], 16), int(hex_str[4:6], 16))
        except Exception:
            pass
    return default

def resolve_asset_path(media_url: str, task_id: str) -> Optional[Path]:
    if not media_url:
        return None
    p = Path(media_url)
    if p.exists() and p.is_file():
        return p.resolve()

    clean_name = p.name
    search_dirs = [
        Path.cwd() / media_url,
        Path.cwd() / "assets" / task_id / clean_name,
        Path.cwd() / "assets" / clean_name,
        Path.cwd() / task_id / clean_name,
        Path(__file__).resolve().parent / media_url,
        Path(__file__).resolve().parent / "assets" / task_id / clean_name,
        Path(f"/kaggle/working/{media_url}"),
        Path(f"/kaggle/working/assets/{task_id}/{clean_name}"),
        Path(f"/kaggle/working/assets/{clean_name}"),
        Path(f"engines/remotion_studio/public/{media_url}")
    ]
    for d in search_dirs:
        try:
            if d.exists() and d.is_file():
                return d.resolve()
        except Exception:
            continue
    return None

def draw_scene_spec_shot_frame(
    out_frame_path: Path,
    archetype: str,
    props: Dict[str, Any],
    asset_path: Optional[Path],
    width: int = WIDTH,
    height: int = HEIGHT
):
    primary_rgb = hex_to_rgb(props.get("primaryColor"), (6, 182, 212))
    secondary_rgb = hex_to_rgb(props.get("secondaryColor"), (139, 92, 246))

    raw_real_img = None
    if asset_path and asset_path.exists():
        try:
            raw_real_img = Image.open(str(asset_path)).convert("RGB")
        except Exception:
            raw_real_img = None

    # Base hero canvas
    if raw_real_img is not None:
        iw, ih = raw_real_img.size
        scale = max(width / iw, height / ih)
        nw, nh = int(iw * scale), int(ih * scale)
        scaled = raw_real_img.resize((nw, nh), Image.Resampling.LANCZOS)
        im = scaled.crop(((nw - width) // 2, (nh - height) // 2, (nw - width) // 2 + width, (nh - height) // 2 + height))
    else:
        # Deep modern gradient
        c_top = np.array([14, 18, 30], dtype=np.float32)
        c_bot = np.array([4, 6, 14], dtype=np.float32)
        grad = np.linspace(0, 1, height)[:, None, None]
        canvas = np.zeros((height, width, 3), dtype=np.uint8)
        canvas[:] = np.clip(c_top * (1 - grad) + c_bot * grad, 0, 255).astype(np.uint8)
        im = Image.fromarray(canvas)

        p_draw = ImageDraw.Draw(im)
        for r in range(160, 680, 120):
            p_draw.ellipse([width // 2 - r, 950 - r, width // 2 + r, 950 + r], outline=(*primary_rgb, 35), width=2)
        p_draw.line([(80, 950), (width - 80, 950)], fill=(*secondary_rgb, 45), width=2)

    # Gradient Scrims for contrast
    scrim = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    sdraw = ImageDraw.Draw(scrim)
    for y in range(320):
        alpha = int(190 * (1.0 - y / 320.0))
        sdraw.line([(0, y), (width, y)], fill=(6, 8, 14, alpha))
    for y in range(1150, height):
        alpha = int(220 * ((y - 1150) / (height - 1150)))
        sdraw.line([(0, y), (width, y)], fill=(4, 6, 12, alpha))
    im = Image.alpha_composite(im.convert("RGBA"), scrim).convert("RGB")
    draw = ImageDraw.Draw(im)

    f_huge = get_system_font(60, bold=True)
    f_xl = get_system_font(42, bold=True)
    f_lg = get_system_font(32, bold=True)
    f_md = get_system_font(24, bold=True)
    f_sm = get_system_font(20, bold=False)
    f_mono = get_mono_font_worker(22)

    # Top Pill Badge
    badge_txt = props.get("badgeText") or props.get("publication") or archetype.upper().replace("_", " ")
    if badge_txt:
        b_clean = f"• {badge_txt[:34].upper()} •"
        b_box = draw.textbbox((0, 0), b_clean, font=f_md)
        bw = (b_box[2] - b_box[0]) + 44
        draw.rounded_rectangle([width // 2 - bw // 2, 130, width // 2 + bw // 2, 185], radius=27, fill=(10, 14, 24), outline=primary_rgb, width=2)
        draw.text((width // 2, 157), b_clean, fill=(255, 255, 255), font=f_md, anchor="mm")

    # Archetype layout overlays
    arch = (archetype or "full_bleed_broll").lower()

    if arch in ("full_bleed_broll", "media_cutaway"):
        hl = props.get("headline", "")
        shl = props.get("subHeadline", "")
        lines = wrap_text_worker(hl, max_chars=26)
        y_cur = 360
        for l in lines[:4]:
            draw.text((width // 2 + 3, y_cur + 3), l, fill=(0, 0, 0), font=f_huge, anchor="mm")
            draw.text((width // 2, y_cur), l, fill=(255, 255, 255), font=f_huge, anchor="mm")
            y_cur += 72

        if shl:
            y_cur += 15
            sub_lines = wrap_text_worker(shl, max_chars=34)
            for sl in sub_lines[:2]:
                draw.text((width // 2 + 2, y_cur + 2), sl, fill=(0, 0, 0), font=f_lg, anchor="mm")
                draw.text((width // 2, y_cur), sl, fill=secondary_rgb, font=f_lg, anchor="mm")
                y_cur += 45

        cred = props.get("creditText") or props.get("sourceCitation") or props.get("captionLabel")
        if cred:
            c_txt = f"SOURCE: {cred[:40]}"
            draw.text((width // 2, 1820), c_txt, fill=(160, 180, 210), font=f_sm, anchor="mm")

    elif arch == "comparison_split":
        hl = props.get("headline", "HEAD-TO-HEAD COMPARISON")
        draw.text((width // 2, 280), hl[:32], fill=(255, 255, 255), font=f_xl, anchor="mm")

        card_l = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        cdraw_l = ImageDraw.Draw(card_l)
        cdraw_l.rounded_rectangle([70, 360, 510, 1100], radius=24, fill=(12, 18, 32, 205), outline=(*primary_rgb, 230), width=2)
        im = Image.alpha_composite(im.convert("RGBA"), card_l).convert("RGB")
        draw = ImageDraw.Draw(im)

        lt = props.get("leftTitle", "METRIC A")[:18]
        lv = str(props.get("leftValue", "100"))[:10]
        lm = props.get("leftMetric", "")[:20]
        draw.text((290, 420), lt, fill=(255, 255, 255), font=f_lg, anchor="mm")
        draw.text((290, 500), lv, fill=primary_rgb, font=f_huge, anchor="mm")
        draw.text((290, 560), lm, fill=(170, 190, 220), font=f_sm, anchor="mm")

        lp = props.get("leftPoints", [])
        if isinstance(lp, list):
            y_pt = 640
            for pt in lp[:4]:
                draw.text((100, y_pt), f"• {str(pt)[:22]}", fill=(220, 230, 245), font=f_sm)
                y_pt += 45

        card_r = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        cdraw_r = ImageDraw.Draw(card_r)
        cdraw_r.rounded_rectangle([570, 360, 1010, 1100], radius=24, fill=(20, 14, 34, 205), outline=(*secondary_rgb, 230), width=2)
        im = Image.alpha_composite(im.convert("RGBA"), card_r).convert("RGB")
        draw = ImageDraw.Draw(im)

        rt = props.get("rightTitle", "METRIC B")[:18]
        rv = str(props.get("rightValue", "200"))[:10]
        rm = props.get("rightMetric", "")[:20]
        draw.text((790, 420), rt, fill=(255, 255, 255), font=f_lg, anchor="mm")
        draw.text((790, 500), rv, fill=secondary_rgb, font=f_huge, anchor="mm")
        draw.text((790, 560), rm, fill=(210, 190, 230), font=f_sm, anchor="mm")

        rp = props.get("rightPoints", [])
        if isinstance(rp, list):
            y_pt = 640
            for pt in rp[:4]:
                draw.text((600, y_pt), f"• {str(pt)[:22]}", fill=(240, 225, 250), font=f_sm)
                y_pt += 45

    elif arch == "headline_cutout":
        pub = props.get("publication", "FINANCIAL INTELLIGENCE")[:28].upper()
        dt = props.get("dateStamp", "2026")
        draw.text((width // 2, 270), f"{pub} • {dt}", fill=(190, 205, 230), font=f_sm, anchor="mm")

        cutout = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        cdraw = ImageDraw.Draw(cutout)
        cdraw.rounded_rectangle([80, 330, width - 80, 920], radius=20, fill=(245, 246, 250, 240), outline=(*primary_rgb, 255), width=3)
        im = Image.alpha_composite(im.convert("RGBA"), cutout).convert("RGB")
        draw = ImageDraw.Draw(im)

        hl = props.get("headline", "")
        lines = wrap_text_worker(f'"{hl}"', max_chars=22)
        y_c = 440
        for l in lines[:4]:
            draw.text((width // 2, y_c), l, fill=(18, 22, 34), font=f_xl, anchor="mm")
            y_c += 65

        hl_txt = props.get("highlightText") or props.get("subHeadline", "")
        if hl_txt:
            hb = draw.textbbox((0, 0), hl_txt[:30], font=f_md)
            hbw = (hb[2] - hb[0]) + 30
            draw.rectangle([width // 2 - hbw // 2, y_c + 15, width // 2 + hbw // 2, y_c + 60], fill=(255, 235, 59))
            draw.text((width // 2, y_c + 37), hl_txt[:30], fill=(12, 14, 20), font=f_md, anchor="mm")

    elif arch in ("rapid_stat_burst", "kinetic_callout"):
        hl = props.get("headline", "")
        draw.text((width // 2, 320), hl[:30], fill=(255, 255, 255), font=f_xl, anchor="mm")

        stat_num = str(props.get("statNumber") or props.get("metricNumber", "100x"))[:10]
        stat_unit = str(props.get("statUnit") or props.get("metricLabel", "MEASURED FACTOR"))[:24].upper()
        draw.ellipse([width // 2 - 280, 680 - 280, width // 2 + 280, 680 + 280], outline=primary_rgb, width=4)
        draw.ellipse([width // 2 - 260, 680 - 260, width // 2 + 260, 680 + 260], outline=secondary_rgb, width=2)
        draw.text((width // 2 + 4, 660 + 4), stat_num, fill=(0, 0, 0), font=get_system_font(105, bold=True), anchor="mm")
        draw.text((width // 2, 660), stat_num, fill=primary_rgb, font=get_system_font(105, bold=True), anchor="mm")
        draw.text((width // 2, 790), stat_unit, fill=(240, 245, 255), font=f_md, anchor="mm")

        badge = props.get("comparisonBadge") or props.get("citationBadge")
        if badge:
            draw.rounded_rectangle([width // 2 - 180, 870, width // 2 + 180, 930], radius=16, fill=(12, 18, 30), outline=(120, 150, 200), width=1)
            draw.text((width // 2, 900), badge[:28], fill=(180, 210, 250), font=f_sm, anchor="mm")

    elif arch == "stat_bar_chart":
        hl = props.get("headline", "DATA METRIC ANALYSIS")
        draw.text((width // 2, 300), hl[:32], fill=(255, 255, 255), font=f_xl, anchor="mm")

        bars = props.get("bars", [])
        if not bars:
            bars = [
                {"label": "BASELINE", "value": 45},
                {"label": "PEAK IMPACT", "value": 92},
                {"label": "GLOBAL AVERAGE", "value": 68}
            ]
        y_b = 430
        for b in bars[:5]:
            lbl = str(b.get("label", ""))[:18].upper()
            val = float(b.get("value", 50))
            draw.text((120, y_b), lbl, fill=(230, 240, 255), font=f_md)
            bar_w = int(max(40, min(700, (val / 100.0) * 700)))
            draw.rounded_rectangle([120, y_b + 38, 120 + bar_w, y_b + 78], radius=10, fill=primary_rgb)
            draw.text((140 + bar_w, y_b + 58), f"{int(val)}%", fill=secondary_rgb, font=f_md, anchor="lm")
            y_b += 120

        fn = props.get("footerNote")
        if fn:
            draw.text((width // 2, 1120), fn[:44], fill=(160, 180, 210), font=f_sm, anchor="mm")

    elif arch == "timeline_reveal":
        hl = props.get("headline", "HISTORICAL TIMELINE")
        draw.text((width // 2, 300), hl[:32], fill=(255, 255, 255), font=f_xl, anchor="mm")
        draw.line([(width // 2, 400), (width // 2, 1080)], fill=primary_rgb, width=4)

        milestones = props.get("milestones", [])
        if not milestones:
            milestones = [
                {"year": "STAGE 01", "title": "Initial Observation"},
                {"year": "STAGE 02", "title": "Breakthrough Acceleration"},
                {"year": "STAGE 03", "title": "Modern Scientific Consensus"}
            ]
        y_m = 440
        for m in milestones[:4]:
            yr = str(m.get("year", ""))[:12]
            tt = str(m.get("title", ""))[:24]
            draw.ellipse([width // 2 - 16, y_m - 16, width // 2 + 16, y_m + 16], fill=secondary_rgb, outline=(255, 255, 255), width=2)
            draw.rounded_rectangle([width // 2 - 240, y_m - 28, width // 2 - 40, y_m + 28], radius=14, fill=(14, 20, 36), outline=primary_rgb, width=1)
            draw.text((width // 2 - 140, y_m), yr, fill=(255, 255, 255), font=f_md, anchor="mm")
            draw.text((width // 2 + 50, y_m), tt, fill=(225, 235, 250), font=f_md, anchor="lm")
            y_m += 170

    elif arch == "terminal_browser":
        term = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        tdraw = ImageDraw.Draw(term)
        tdraw.rounded_rectangle([80, 320, width - 80, 1080], radius=18, fill=(10, 14, 22, 235), outline=(*primary_rgb, 220), width=2)
        tdraw.rounded_rectangle([80, 320, width - 80, 380], radius=18, fill=(18, 24, 38, 255))
        tdraw.ellipse([105, 342, 125, 362], fill=(239, 68, 68))
        tdraw.ellipse([135, 342, 155, 362], fill=(245, 158, 11))
        tdraw.ellipse([165, 342, 185, 362], fill=(34, 197, 94))
        im = Image.alpha_composite(im.convert("RGBA"), term).convert("RGB")
        draw = ImageDraw.Draw(im)

        url = props.get("urlPath", "https://intel.audit/verify")[:36]
        draw.text((width // 2, 352), url, fill=(180, 195, 220), font=f_sm, anchor="mm")

        cmd = props.get("commandText", "verify --stream")[:34]
        draw.text((120, 430), f"$ {cmd}", fill=(34, 197, 94), font=f_mono)

        out_lines = props.get("outputLines", [])
        y_o = 490
        for ol in out_lines[:10]:
            draw.text((120, y_o), str(ol)[:46], fill=(200, 220, 245), font=f_mono)
            y_o += 45

    elif arch == "phone_mockup":
        phone = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        pdraw = ImageDraw.Draw(phone)
        pdraw.rounded_rectangle([140, 280, width - 140, 1300], radius=45, fill=(14, 18, 30, 240), outline=(*primary_rgb, 230), width=3)
        pdraw.rounded_rectangle([width // 2 - 70, 310, width // 2 + 70, 345], radius=16, fill=(0, 0, 0))
        im = Image.alpha_composite(im.convert("RGBA"), phone).convert("RGB")
        draw = ImageDraw.Draw(im)

        nt = props.get("notificationTitle", "LIVE INSIGHT ALERT")[:26]
        draw.text((width // 2, 400), nt, fill=secondary_rgb, font=f_md, anchor="mm")

        sender = props.get("senderName", "Intel Core")[:22]
        msg = props.get("messageText", "Critical trend pattern verified.")
        draw.rounded_rectangle([190, 470, width - 190, 720], radius=20, fill=(24, 32, 52), outline=primary_rgb, width=1)
        draw.text((220, 505), sender, fill=(255, 255, 255), font=f_md)
        m_lines = wrap_text_worker(msg, max_chars=28)
        y_msg = 550
        for ml in m_lines[:3]:
            draw.text((220, y_msg), ml, fill=(210, 225, 245), font=f_sm)
            y_msg += 35

        act = props.get("actionText", "VIEW BREAKDOWN")[:20]
        draw.rounded_rectangle([width // 2 - 150, 790, width // 2 + 150, 850], radius=18, fill=primary_rgb)
        draw.text((width // 2, 820), act, fill=(255, 255, 255), font=f_md, anchor="mm")

    elif arch == "geo_map":
        loc = props.get("locationName", "COORDINATES")[:26]
        coord = props.get("coordinatesText", "")[:32]
        draw.text((width // 2, 340), loc, fill=(255, 255, 255), font=f_huge, anchor="mm")
        if coord:
            draw.text((width // 2, 430), coord, fill=primary_rgb, font=f_mono, anchor="mm")
        reg = props.get("regionLabel", "")
        if reg:
            draw.text((width // 2, 500), f"REGION: {reg[:30]}", fill=secondary_rgb, font=f_md, anchor="mm")

    else:
        hl = props.get("headline", "")
        lines = wrap_text_worker(hl, max_chars=26)
        y_cur = 420
        for l in lines[:4]:
            draw.text((width // 2 + 2, y_cur + 2), l, fill=(0, 0, 0), font=f_huge, anchor="mm")
            draw.text((width // 2, y_cur), l, fill=(255, 255, 255), font=f_huge, anchor="mm")
            y_cur += 75

    im.save(str(out_frame_path), quality=92)
    return out_frame_path

def render_shot_clip(
    ffmpeg_bin: str,
    base_frame_path: Path,
    output_clip_path: Path,
    duration_sec: float,
    pan_direction: str,
    encoder: str,
    fps: int = 30
) -> Path:
    total_frames = max(15, int(duration_sec * fps))
    duration_sec = total_frames / float(fps)
    pan_direction = (pan_direction or "zoom_in").lower().strip()

    if pan_direction in ("zoom_in", "in"):
        vf = f"zoompan=z='min(zoom+0.0012,1.15)':d={total_frames}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1080x1920:fps={fps}"
    elif pan_direction in ("zoom_out", "out"):
        vf = f"zoompan=z='max(1.15-0.0012*on,1.0)':d={total_frames}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1080x1920:fps={fps}"
    elif pan_direction in ("right", "pan_right"):
        vf = f"zoompan=z='1.08':d={total_frames}:x='if(lte(on,1),(iw-iw/zoom)/2,x+1.5)':y='ih/2-(ih/zoom/2)':s=1080x1920:fps={fps}"
    elif pan_direction in ("left", "pan_left"):
        vf = f"zoompan=z='1.08':d={total_frames}:x='if(lte(on,1),(iw-iw/zoom)/2,x-1.5)':y='ih/2-(ih/zoom/2)':s=1080x1920:fps={fps}"
    else:
        vf = f"scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2,fps={fps}"

    cmd = [
        ffmpeg_bin, "-y",
        "-loop", "1",
        "-i", str(base_frame_path),
        "-vf", vf,
        "-t", f"{duration_sec:.3f}",
        "-c:v", encoder,
        "-pix_fmt", "yuv420p"
    ]
    if encoder == "h264_nvenc":
        cmd.extend(["-preset", "p4", "-rc", "vbr", "-cq", "20", "-b:v", "6M"])
    else:
        cmd.extend(["-preset", "veryfast", "-crf", "22"])

    cmd.append(str(output_clip_path))

    res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if res.returncode != 0 and encoder == "h264_nvenc":
        idx = cmd.index("h264_nvenc")
        cmd[idx] = "libx264"
        cmd = [c for c in cmd if c not in ("-preset", "p4", "-rc", "vbr", "-cq", "20", "-b:v", "6M")]
        cmd.extend(["-preset", "veryfast", "-crf", "22"])
        subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

    return output_clip_path

def process_scene_spec_job(
    job: Dict[str, Any],
    scene_spec: Dict[str, Any],
    output_dir: Path,
    ffmpeg_bin: str,
    encoder: str
) -> Dict[str, Any]:
    task_id = job["task_id"]
    work_dir = output_dir / f"temp_{task_id}"
    work_dir.mkdir(parents=True, exist_ok=True)

    out_mp4 = output_dir / f"{task_id}.mp4"
    out_thumb = output_dir / f"{task_id}_thumb.jpg"
    sub_output_dir = output_dir / "output"
    sub_output_dir.mkdir(parents=True, exist_ok=True)
    out_sub_mp4 = sub_output_dir / f"{task_id}.mp4"

    shots = scene_spec.get("shots", [])
    fps = int(scene_spec.get("fps", 30))
    total_frames = int(scene_spec.get("total_frames", 0))
    total_duration_sec = float(scene_spec.get("total_duration_seconds", total_frames / max(1, fps) if total_frames else 45.0))

    print(f"[KaggleWorker] Rendering SceneSpec for {task_id}: {len(shots)} shots, {total_duration_sec:.1f}s, {total_frames} frames using {encoder}...")

    clips = []
    for idx, s in enumerate(shots, 1):
        shot_id = s.get("shot_id", idx)
        archetype = s.get("archetype", "full_bleed_broll")
        duration_frames = int(s.get("duration_in_frames", s.get("duration_frames", 90)))
        duration_sec = max(0.5, duration_frames / float(fps))
        props = s.get("props", {})

        media_url = props.get("mediaUrl", "")
        asset_file = resolve_asset_path(media_url, task_id)

        shot_frame = work_dir / f"shot_{idx:02d}.png"
        shot_clip = work_dir / f"clip_{idx:02d}.mp4"

        draw_scene_spec_shot_frame(
            out_frame_path=shot_frame,
            archetype=archetype,
            props=props,
            asset_path=asset_file,
            width=WIDTH,
            height=HEIGHT
        )

        pan_dir = props.get("panDirection", "zoom_in")
        render_shot_clip(
            ffmpeg_bin=ffmpeg_bin,
            base_frame_path=shot_frame,
            output_clip_path=shot_clip,
            duration_sec=duration_sec,
            pan_direction=pan_dir,
            encoder=encoder,
            fps=fps
        )
        clips.append(shot_clip)

    concat_list_file = work_dir / "concat_list.txt"
    with open(concat_list_file, "w", encoding="utf-8") as f:
        for c in clips:
            f.write(f"file '{c.resolve().as_posix()}'\n")

    cmd_concat = [
        ffmpeg_bin, "-y",
        "-f", "concat",
        "-safe", "0",
        "-i", str(concat_list_file),
        "-c", "copy",
        "-movflags", "+faststart",
        str(out_mp4)
    ]
    res_concat = subprocess.run(cmd_concat, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if res_concat.returncode != 0 or not out_mp4.exists() or out_mp4.stat().st_size < 1000:
        cmd_reencode = [
            ffmpeg_bin, "-y",
            "-f", "concat",
            "-safe", "0",
            "-i", str(concat_list_file),
            "-c:v", encoder,
            "-pix_fmt", "yuv420p",
            "-movflags", "+faststart",
            str(out_mp4)
        ]
        if encoder == "h264_nvenc":
            cmd_reencode.extend(["-preset", "p4", "-rc", "vbr", "-cq", "20", "-b:v", "6M"])
        else:
            cmd_reencode.extend(["-preset", "veryfast", "-crf", "22"])
        subprocess.run(cmd_reencode, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

    if out_sub_mp4.resolve() != out_mp4.resolve():
        try:
            shutil.copyfile(str(out_mp4), str(out_sub_mp4))
        except Exception:
            pass

    for alias in ["raw_visuals.mp4", f"{task_id}_raw_visuals.mp4"]:
        try:
            shutil.copyfile(str(out_mp4), str(output_dir / alias))
            shutil.copyfile(str(out_mp4), str(sub_output_dir / alias))
        except Exception:
            pass

    first_frame = work_dir / "shot_01.png"
    if first_frame.exists():
        try:
            shutil.copyfile(str(first_frame), str(out_thumb))
            shutil.copyfile(str(first_frame), str(sub_output_dir / out_thumb.name))
        except Exception:
            pass

    sha256_hash = compute_sha256(out_mp4)
    file_size = out_mp4.stat().st_size

    shutil.rmtree(str(work_dir), ignore_errors=True)

    return {
        "task_id": task_id,
        "filename": out_mp4.name,
        "thumbnail": out_thumb.name,
        "sha256": sha256_hash,
        "duration_sec": round(total_duration_sec, 1),
        "file_size_bytes": file_size,
        "file_size_mb": round(file_size / (1024 * 1024), 2),
        "status": "completed",
        "render_device": "Kaggle GPU (2x Tesla T4)" if encoder == "h264_nvenc" else "CPU UltraFast",
        "visual_engine": "gpu_nvenc_scene_spec",
        "shots_rendered": len(shots)
    }

def process_job(job: Dict[str, Any], output_dir: Path, ffmpeg_bin: str, encoder: str) -> Dict[str, Any]:
    task_id = job["task_id"]

    # 1. Check if job payload has scene_spec directly
    scene_spec = job.get("scene_spec")

    # 2. Check if scene_spec file exists on disk
    if not scene_spec:
        candidate_paths = [
            Path(f"scene_spec_{task_id}.json"),
            Path("scene_spec.json"),
            Path(__file__).resolve().parent / f"scene_spec_{task_id}.json",
            Path(f"/kaggle/working/scene_spec_{task_id}.json")
        ]
        for cp in candidate_paths:
            if cp.exists() and cp.is_file():
                try:
                    with open(cp, "r", encoding="utf-8") as f:
                        scene_spec = json.load(f)
                    break
                except Exception:
                    pass

    if scene_spec and isinstance(scene_spec, dict) and "shots" in scene_spec:
        return process_scene_spec_job(job, scene_spec, output_dir, ffmpeg_bin, encoder)

    return process_legacy_job(job, output_dir, ffmpeg_bin, encoder)

def process_legacy_job(job: Dict[str, Any], output_dir: Path, ffmpeg_bin: str, encoder: str) -> Dict[str, Any]:
    task_id = job["task_id"]
    niche = job.get("niche", "Mind-Blowing Facts & Science Explainers")
    palette = PALETTES.get(niche, DEFAULT_PALETTE)
    topic = job.get("topic", "Viral Phenomenon Explained")
    hook = job.get("hook", "Stop scrolling and observe this.")
    script_text = job.get("script_text", "")

    work_dir = output_dir / f"temp_{task_id}"
    work_dir.mkdir(parents=True, exist_ok=True)

    out_mp4 = output_dir / f"{task_id}.mp4"
    out_thumb = output_dir / f"{task_id}_thumb.jpg"

    # 1. AUDIO-FIRST: Decompose into 5 beats and synthesize narration per beat
    v_prompts = job.get("visual_prompts", [])
    if isinstance(v_prompts, str):
        try:
            v_prompts = json.loads(v_prompts)
        except Exception:
            v_prompts = []
    beats = parse_or_create_beats(topic, hook, script_text, niche, job.get("visual_cards"), v_prompts)
    beats, total_audio_duration = synthesize_audio_first_beats(beats, palette["voice"], work_dir)

    # 2. Master Voiceover Concatenation
    master_voice_path = work_dir / "master_voiceover.mp3"
    concat_audio_files(ffmpeg_bin, [b["audio_path"] for b in beats], master_voice_path)

    # 3. Synchronized SFX Mix
    cut_times = [b["start_sec"] for b in beats[1:]]
    sfx_path = work_dir / "master_sfx.wav"
    synthesize_sfx_mix(total_audio_duration, cut_times, sfx_path)

    # 4. Burned ASS Subtitles in 9:16 safe zone
    subtitles_path = work_dir / "subtitles.ass"
    generate_ass_subtitles(beats, subtitles_path, palette["highlight_color"])

    # 5. Render Scene Clips with Exact Audio Durations
    clips = []
    diffusion_count = 0
    open_media_count = 0
    procedural_count = 0

    for sc in beats:
        frame_img = work_dir / f"scene_{sc['beat_num']}.png"
        clip_path = work_dir / f"clip_{sc['beat_num']}.mp4"
        backdrop_img = work_dir / f"diff_backdrop_{sc['beat_num']}.png"

        real_media_meta = None
        # 1. Attempt GPU Cloud Diffusion on Tesla T4
        diff_prompt = f"cinematic high detail documentary photograph, {sc.get('visual_prompt') or topic}, {sc['headline']}, 8k resolution, dramatic lighting, photorealistic, 9:16 vertical"
        diff_ok = CloudDiffusionGenerator.generate_scene_backdrop(diff_prompt, backdrop_img)
        if diff_ok and backdrop_img.exists():
            diffusion_count += 1
            real_media_meta = {
                "local_path": backdrop_img,
                "source_name": "KAGGLE T4 DIFFUSION",
                "title": f"Tesla T4 AI Diffusion Beat {sc['beat_num']}"
            }
            print(f"    [+] Kaggle GPU Diffusers rendered Beat {sc['beat_num']}")
        else:
            # 2. Open Media Sourcer Fallback
            try:
                from app.core.media_sourcer import RealMediaSourcer
                real_res = RealMediaSourcer.search_and_download_visual(
                    topic=topic,
                    niche=niche,
                    beat_type=sc["type"],
                    beat_num=sc["beat_num"],
                    preferred_term=sc.get("visual_prompt")
                )
                if real_res:
                    open_media_count += 1
                    real_media_meta = real_res
                    print(f"    [+] Kaggle Worker: Sourced open media for Beat {sc['beat_num']}: {real_res['source_name']}")
                else:
                    procedural_count += 1
            except Exception:
                procedural_count += 1

        try:
            render_animated_scene_worker(
                output_path=clip_path,
                scene_num=sc["beat_num"],
                total_scenes=len(beats),
                beat_type=sc["type"],
                headline=sc["headline"],
                topic=topic,
                duration_sec=sc["duration_sec"],
                palette=palette,
                visual_cards=sc.get("visual_cards", {}),
                real_visual_meta=real_media_meta,
                motion_type=sc["motion"],
                ffmpeg_bin=ffmpeg_bin,
                base_frame_path=frame_img,
                encoder=encoder
            )
        except Exception as e_anim:
            print(f"    [!] Animated scene worker fallback for Beat {sc['beat_num']}: {e_anim}")
            draw_scene_frame(
                frame_img,
                sc["beat_num"],
                len(beats),
                sc["type"],
                sc["headline"],
                palette,
                sc.get("visual_cards"),
                topic=topic,
                narration=sc.get("narration", ""),
                real_visual_meta=real_media_meta
            )
            try:
                render_scene_clip(ffmpeg_bin, frame_img, clip_path, sc["duration_sec"], sc["motion"], encoder)
            except Exception:
                render_scene_clip(ffmpeg_bin, frame_img, clip_path, sc["duration_sec"], sc["motion"], "libx264")
        clips.append(clip_path)

    # 6. Concatenate Scene Clips
    concat_txt = work_dir / "concat.txt"
    with open(concat_txt, "w", encoding="utf-8") as f:
        for c in clips:
            f.write(f"file '{c.name}'\n")

    raw_video = work_dir / "raw_visuals.mp4"
    cmd_cat = [ffmpeg_bin, "-y", "-f", "concat", "-safe", "0", "-i", "concat.txt", "-c", "copy", "raw_visuals.mp4"]
    subprocess.run(cmd_cat, cwd=str(work_dir), check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

    # 7. Final Composite with Burned ASS Subtitles + Voiceover + Ducked SFX
    cmd_mix = [
        ffmpeg_bin, "-y",
        "-i", str(raw_video),
        "-i", str(master_voice_path),
        "-i", str(sfx_path),
        "-filter_complex",
        "[0:v]subtitles=subtitles.ass[vsub];[1:a]volume=1.20[v];[2:a]volume=0.30[sfx];[v][sfx]amix=inputs=2:duration=first:dropout_transition=2[aout]",
        "-map", "[vsub]",
        "-map", "[aout]",
        "-c:v", encoder,
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-b:a", "192k",
        "-shortest",
        str(out_mp4)
    ]
    if encoder == "libx264":
        cmd_mix.extend(["-preset", "ultrafast"])

    try:
        subprocess.run(cmd_mix, cwd=str(work_dir), check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    except Exception:
        idx_cv = cmd_mix.index("-c:v")
        cmd_mix[idx_cv + 1] = "libx264"
        cmd_mix.extend(["-preset", "ultrafast"])
        subprocess.run(cmd_mix, cwd=str(work_dir), check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

    # 8. Poster Thumbnail
    scene1_frame = work_dir / "scene_1.png"
    if scene1_frame.exists():
        try:
            img = cv2.imread(str(scene1_frame))
            h, w = img.shape[:2]
            crop = img[(h - HEIGHT)//2 : (h - HEIGHT)//2 + HEIGHT, (w - WIDTH)//2 : (w - WIDTH)//2 + WIDTH]
            cv2.imwrite(str(out_thumb), crop)
        except Exception:
            shutil.copy(str(scene1_frame), str(out_thumb))

    # 9. Strict Integrity Check
    is_valid, err = verify_audio_visual_package(ffmpeg_bin, out_mp4)
    if not is_valid:
        raise RuntimeError(f"Package validation failed: {err}")

    # 10. Checksum
    sha256_hash = compute_sha256(out_mp4)
    file_size = out_mp4.stat().st_size

    # Cleanup temp
    shutil.rmtree(str(work_dir), ignore_errors=True)

    return {
        "task_id": task_id,
        "filename": out_mp4.name,
        "thumbnail": out_thumb.name,
        "sha256": sha256_hash,
        "duration_sec": round(total_audio_duration, 1),
        "per_scene_durations": [round(b["duration_sec"], 2) for b in beats],
        "file_size_bytes": file_size,
        "file_size_mb": round(file_size / (1024 * 1024), 2),
        "status": "completed",
        "render_device": "Kaggle GPU (2x Tesla T4)" if encoder == "h264_nvenc" else "CPU UltraFast",
        "visual_engine": "gpu_nvenc_diffusion" if diffusion_count > 0 else ("gpu_nvenc_real_media" if open_media_count > 0 else "gpu_nvenc_procedural"),
        "visual_breakdown": {
            "diffusion_scenes": diffusion_count,
            "open_media_scenes": open_media_count,
            "procedural_scenes": procedural_count
        }
    }

def main():
    parser = argparse.ArgumentParser(description="Kaggle Batch Rendering Worker")
    parser.add_argument("--manifest", type=str, default="kaggle_batch_payload.json", help="Path to batch payload manifest")
    parser.add_argument("--output-dir", type=str, default=".", help="Target output directory for rendered packages")
    args = parser.parse_args()

    manifest_path = Path(args.manifest)
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    if not manifest_path.exists():
        print(f"[-] Manifest {manifest_path} not found.")
        sys.exit(1)

    with open(manifest_path, "r", encoding="utf-8") as f:
        payload = json.load(f)

    jobs = payload.get("jobs", [])
    print(f"[+] Loaded batch manifest with {len(jobs)} video jobs.")

    ffmpeg_bin = detect_ffmpeg_bin()
    encoder = detect_gpu_accel(ffmpeg_bin)
    print(f"[+] Video Encoder: {encoder} | FFmpeg: {ffmpeg_bin}")

    results = []
    for idx, job in enumerate(jobs, 1):
        print(f"[*] Processing Job {idx}/{len(jobs)}: {job['task_id']} ({job.get('topic')})...")
        try:
            res = process_job(job, output_dir, ffmpeg_bin, encoder)
            results.append(res)
            print(f"    [+] Completed {res['filename']} ({res['duration_sec']}s, {res['file_size_mb']}MB, SHA256: {res['sha256'][:16]}...)")
        except Exception as e:
            print(f"    [-] Job {job['task_id']} failed: {e}")
            shutil.rmtree(str(output_dir / f"temp_{job['task_id']}"), ignore_errors=True)
            results.append({
                "task_id": job["task_id"],
                "status": "failed",
                "error": str(e)
            })

    # Export results manifest
    results_manifest = output_dir / "kaggle_batch_results.json"
    manifest_content = {
        "timestamp": time.time(),
        "completed_count": len([r for r in results if r.get("status") == "completed"]),
        "failed_count": len([r for r in results if r.get("status") == "failed"]),
        "results": results
    }
    with open(results_manifest, "w", encoding="utf-8") as f:
        json.dump(manifest_content, f, indent=2)

    sub_output = output_dir / "output"
    if sub_output.exists():
        with open(sub_output / "kaggle_batch_results.json", "w", encoding="utf-8") as f:
            json.dump(manifest_content, f, indent=2)

    print(f"[+] Exported results manifest to {results_manifest}")

if __name__ == "__main__":
    main()
