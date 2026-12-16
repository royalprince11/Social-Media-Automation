"""
V4.0 Kaggle Cloud GPU 3D Explainer Worker (Wan-AI/Wan2.2-TI2V-5B-Diffusers)
Runs 100% on Kaggle GPU (T4 / P100 / L4) — ZERO local CPU bottlenecks.
Outputs crisp 1080x1920 @ 30fps zero-B-frame H.264 MP4s + visual contact sheet.
"""
import gc
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

# Use /tmp for large HuggingFace model cache so /kaggle/working (20GB limit) stays clean!
os.environ["HF_HOME"] = "/tmp/hf_cache"
os.environ["HF_HUB_ENABLE_HF_TRANSFER"] = "1"
os.environ["PYTORCH_CUDA_ALLOC_CONF"] = "expandable_segments:True"

OUT_DIR = Path("/kaggle/working") if Path("/kaggle/working").is_dir() else Path.cwd() / "v4_kaggle_out"
OUT_DIR.mkdir(parents=True, exist_ok=True)

# === V4_JOBS_START ===
JOBS_PAYLOAD = [
    {
        "clip_id": "v4_3d_mine_blast",
        "prompt": (
            "Cinematic 3D documentary animation in the style of Unreal Engine 5 and Blender Cycles architectural cutaway. "
            "Camera flies smoothly forward deep inside a dark rocky underground coal mine tunnel supported by heavy steel arch ribs and wet railway tracks. "
            "Glowing orange-yellow methane gas pockets swirl near the ceiling and suddenly ignite into a dramatic expanding fiery shockwave that rushes down the shaft, "
            "dislodging jagged dark coal rocks and billowing thick volumetric dust and smoke toward the lens. "
            "Dramatic moody industrial lighting, ultra-sharp 3D physically based materials, smooth fluid motion, no text, no watermark."
        ),
        "negative_prompt": "static image, slideshow, blurry, low quality, cartoon 2d flat, distorted text, watermark, subtitle, human face closeup",
        "seed": 4201,
    },
    {
        "clip_id": "v4_3d_rescue_team",
        "prompt": (
            "Cinematic 3D documentary animation in the style of Unreal Engine 5 and Blender Cycles explainer film. "
            "Tracking camera glides behind three rescue engineers wearing high-visibility orange helmets with bright glowing LED headlamps and oxygen breathing packs "
            "actively walking forward through a narrow reinforced underground emergency bypass tunnel. "
            "Cool cyan fresh-air ventilation mist streams along heavy overhead pipes while bright headlamp beams cut through dark humid air, "
            "illuminating rough wet rock walls and collapsed debris visible through a side opening. "
            "Ultra-detailed 3D PBR textures, realistic volumetric light rays, fluid character walking motion, no text, no watermark."
        ),
        "negative_prompt": "static image, frozen statue, blurry, low quality, cartoon 2d flat, distorted text, watermark, subtitle",
        "seed": 4202,
    },
]
# === V4_JOBS_END ===


def sh(cmd, check=True):
    print(f"$ {' '.join(map(str, cmd))}", flush=True)
    return subprocess.run(cmd, check=check)


def ensure_deps():
    print("=== [V4-Kaggle] Installing/Upgrading Diffusers + Wan2.2 Dependencies ===", flush=True)
    sh([
        sys.executable, "-m", "pip", "install", "-q", "--upgrade",
        "diffusers>=0.35.0", "transformers>=4.49.0", "accelerate>=1.2.0",
        "ftfy", "sentencepiece", "hf_transfer", "pillow",
    ])
    # Verify WanPipeline + AutoencoderKLWan are importable; upgrade from git main if needed
    try:
        from diffusers import WanPipeline, AutoencoderKLWan  # noqa: F401
        import diffusers
        print(f"  diffusers {diffusers.__version__} ready with WanPipeline!", flush=True)
    except Exception as exc:
        print(f"  WanPipeline missing in PyPI wheel ({exc}) -> installing diffusers main...", flush=True)
        sh([sys.executable, "-m", "pip", "install", "-q", "git+https://github.com/huggingface/diffusers.git"])


def encode_frames_to_1080p_mp4(frames, out_mp4: Path, src_fps: int = 24, target_fps: int = 30, slow_factor: float = 1.25):
    """Pipe RGB frames straight into FFmpeg -> crisp 1080x1920 30fps zero-B-frame CFR MP4."""
    import numpy as np
    from PIL import Image

    arr_list = []
    for f in frames:
        if isinstance(f, Image.Image):
            a = np.array(f.convert("RGB"), dtype=np.uint8)
        else:
            a = np.asarray(f)
            if a.dtype != np.uint8:
                if float(a.max()) <= 1.5:
                    a = np.clip(a * 255.0, 0, 255).astype(np.uint8)
                else:
                    a = np.clip(a, 0, 255).astype(np.uint8)
            if a.ndim == 3 and a.shape[2] == 4:
                a = a[:, :, :3]
        arr_list.append(a)

    h, w, _ = arr_list[0].shape
    vf = (
        f"scale=1080:1920:force_original_aspect_ratio=increase:flags=lanczos,"
        f"crop=1080:1920,unsharp=5:5:0.45:5:5:0.0,"
        f"setpts={slow_factor:.3f}*PTS,fps={target_fps},format=yuv420p"
    )
    cmd = [
        "ffmpeg", "-y",
        "-f", "rawvideo", "-vcodec", "rawvideo",
        "-s", f"{w}x{h}", "-pix_fmt", "rgb24", "-r", str(src_fps),
        "-i", "-",
        "-vf", vf, "-r", str(target_fps), "-an",
        "-c:v", "libx264", "-preset", "medium", "-crf", "18",
        "-g", "15", "-keyint_min", "15", "-bf", "0",
        "-video_track_timescale", "30000", "-movflags", "+faststart",
        str(out_mp4),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    for a in arr_list:
        proc.stdin.write(a.tobytes())
    proc.stdin.close()
    err = proc.stderr.read().decode("utf-8", errors="ignore")
    rc = proc.wait()
    if rc != 0 or not out_mp4.is_file():
        raise RuntimeError(f"FFmpeg encode failed (rc={rc}): {err[-400:]}")
    return len(arr_list), w, h


def load_wan_pipeline(torch_mod):
    from diffusers import WanPipeline, AutoencoderKLWan

    cap = torch_mod.cuda.get_device_capability(0)
    # T4 (sm_75) & P100 (sm_60) MUST use float16 (no native bf16!) + fp32 VAE to prevent NaN/black frames!
    dtype = torch_mod.bfloat16 if cap[0] >= 8 else torch_mod.float16
    vram_gb = torch_mod.cuda.get_device_properties(0).total_memory / (1024 ** 3)
    print(f"=== [V4-Kaggle] GPU: {torch_mod.cuda.get_device_name(0)} | sm_{cap[0]}{cap[1]} | VRAM={vram_gb:.1f}GB | dtype={dtype} ===", flush=True)

    candidates = [
        ("Wan-AI/Wan2.2-TI2V-5B-Diffusers", 24, 81, 28, 5.0),
        ("Wan-AI/Wan2.1-T2V-1.3B-Diffusers", 16, 65, 30, 5.0),
    ]
    last_err = None
    for model_id, fps_native, default_frames, default_steps, cfg in candidates:
        try:
            t0 = time.time()
            print(f"  Loading {model_id} into /tmp/hf_cache ...", flush=True)
            vae = AutoencoderKLWan.from_pretrained(model_id, subfolder="vae", torch_dtype=torch_mod.float32)
            pipe = WanPipeline.from_pretrained(model_id, vae=vae, torch_dtype=dtype)
            pipe.enable_model_cpu_offload()
            if hasattr(pipe.vae, "enable_tiling"):
                pipe.vae.enable_tiling()
            if hasattr(pipe.vae, "enable_slicing"):
                pipe.vae.enable_slicing()
            print(f"  [OK] Loaded {model_id} in {time.time() - t0:.1f}s!", flush=True)
            return pipe, model_id, fps_native, default_frames, default_steps, cfg
        except Exception as exc:
            last_err = f"{model_id}: {exc}"
            print(f"  [WARN] Failed to load {model_id}: {exc}", flush=True)
            gc.collect()
            torch_mod.cuda.empty_cache()
    raise RuntimeError(f"All Wan models failed to load: {last_err}")


def make_contact_sheet(mp4_list, out_jpg: Path):
    from PIL import Image, ImageDraw

    panels = []
    for mp4 in mp4_list:
        for frac, tag in ((0.18, "START"), (0.55, "MID"), (0.88, "END")):
            sp = Path("/tmp") / f"{mp4.stem}_{tag}.jpg"
            subprocess.run(
                ["ffmpeg", "-y", "-ss", f"{frac * 3.5:.2f}", "-i", str(mp4), "-frames:v", "1", "-q:v", "2", str(sp)],
                capture_output=True,
            )
            if sp.is_file():
                with Image.open(sp).convert("RGB") as im:
                    panels.append((f"{mp4.stem} [{tag}]", im.copy()))
                sp.unlink(missing_ok=True)
    if not panels:
        return
    cols = min(3, len(panels))
    rows = (len(panels) + cols - 1) // cols
    pw, ph, pad = 360, 640, 18
    sheet = Image.new("RGB", (pad * (cols + 1) + pw * cols, 54 + pad * (rows + 1) + ph * rows), (5, 9, 18))
    dr = ImageDraw.Draw(sheet)
    dr.text((pad, 16), "V4.0 KAGGLE GPU (WAN2.2-TI2V-5B) — REAL ANIMATED 3D EXPLAINER CLIPS", fill=(56, 189, 248))
    for i, (lbl, im) in enumerate(panels):
        c, r = i % cols, i // cols
        x = pad + c * (pw + pad)
        y = 54 + pad + r * (ph + pad)
        sheet.paste(im.resize((pw, ph), Image.LANCZOS), (x, y))
        dr.rectangle([x, y, x + pw - 1, y + ph - 1], outline=(56, 189, 248), width=2)
        dr.rectangle([x + 6, y + 6, x + 280, y + 30], fill=(5, 9, 18))
        dr.text((x + 12, y + 11), lbl[:34], fill=(250, 204, 21))
    sheet.save(out_jpg, "JPEG", quality=93)
    print(f"=== [V4-Kaggle] Contact Sheet Saved -> {out_jpg} ({out_jpg.stat().st_size // 1024} KB) ===", flush=True)


def main():
    t_all = time.time()
    ensure_deps()
    import torch

    if not torch.cuda.is_available():
        raise RuntimeError("No CUDA GPU detected on Kaggle! Ensure enable_gpu=true.")

    usage = shutil.disk_usage("/tmp")
    print(f"=== [V4-Kaggle] /tmp free={usage.free / (1024**3):.1f} GB | GPUs={torch.cuda.device_count()} ===", flush=True)

    pipe, model_id, fps_native, default_frames, default_steps, cfg = load_wan_pipeline(torch)
    report = {
        "gpu": torch.cuda.get_device_name(0),
        "gpu_count": torch.cuda.device_count(),
        "model_id": model_id,
        "clips": [],
    }
    produced_mp4s = []

    for idx, job in enumerate(JOBS_PAYLOAD, 1):
        cid = str(job.get("clip_id") or f"clip_{idx:02d}")
        prompt = str(job["prompt"])
        neg = str(job.get("negative_prompt") or "blurry, static, low quality, text, watermark")
        seed = int(job.get("seed") or (4200 + idx))
        width = int(job.get("width") or 480)
        height = int(job.get("height") or 832)
        n_frames = int(job.get("num_frames") or default_frames)
        steps = int(job.get("steps") or default_steps)
        out_mp4 = OUT_DIR / f"{cid}.mp4"

        print(f"\n--- [{idx}/{len(JOBS_PAYLOAD)}] Rendering {cid} ({width}x{height}, {n_frames}f, {steps} steps) ---", flush=True)
        t0 = time.time()
        gen = torch.Generator(device="cpu").manual_seed(seed)

        try:
            out = pipe(
                prompt=prompt,
                negative_prompt=neg,
                height=height,
                width=width,
                num_frames=n_frames,
                num_inference_steps=steps,
                guidance_scale=cfg,
                generator=gen,
            )
        except torch.cuda.OutOfMemoryError:
            print("  [OOM GUARD] Switching to sequential CPU offload + 65 frames...", flush=True)
            gc.collect()
            torch.cuda.empty_cache()
            pipe.enable_sequential_cpu_offload()
            n_frames = 65
            gen = torch.Generator(device="cpu").manual_seed(seed)
            out = pipe(
                prompt=prompt,
                negative_prompt=neg,
                height=height,
                width=width,
                num_frames=n_frames,
                num_inference_steps=24,
                guidance_scale=cfg,
                generator=gen,
            )

        frames = out.frames[0]
        nf, fw, fh = encode_frames_to_1080p_mp4(frames, out_mp4, src_fps=fps_native, target_fps=30, slow_factor=1.22)
        sec = round(time.time() - t0, 1)
        kb = out_mp4.stat().st_size // 1024
        print(f"  [DONE] {out_mp4.name} | {nf} raw ({fw}x{fh}) -> 1080x1920@30fps ({kb} KB) in {sec}s!", flush=True)
        produced_mp4s.append(out_mp4)
        report["clips"].append({"clip_id": cid, "file": out_mp4.name, "kb": kb, "sec": sec, "frames": nf})

        del out, frames
        gc.collect()
        torch.cuda.empty_cache()

    if produced_mp4s:
        make_contact_sheet(produced_mp4s, OUT_DIR / "wan3d_contact_sheet.jpg")

    report["total_sec"] = round(time.time() - t_all, 1)
    (OUT_DIR / "v4_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"\n=== [V4-Kaggle COMPLETE] {len(produced_mp4s)} clips ready in {report['total_sec']}s ===", flush=True)


if __name__ == "__main__":
    main()