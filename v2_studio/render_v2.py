"""
Shorts Empire V2 Clean Studio Runner.
Usage:
  python -m v2_studio.render_v2 --topic AUTO
  python -m v2_studio.render_v2 --topic "Your Custom Topic" --style finance_pro
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import time
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path
from typing import Tuple

import httpx

from v2_studio.script_director import SARVAM_URL, _extract_json, generate_v2_script
from v2_studio.visual_engine import generate_v2_visuals
from v2_studio.voice_engine import find_ffmpeg, synthesize_v2_audio

ROOT = Path(__file__).resolve().parents[1]
REM_DIR = ROOT / "engines" / "remotion_studio"
OUT_DIR = ROOT / "v2_output"


def _load_dotenv():
    env_p = ROOT / ".env"
    if not env_p.is_file():
        return
    for ln in env_p.read_text(encoding="utf-8-sig", errors="ignore").splitlines():
        if "=" in ln and not ln.strip().startswith("#"):
            k, v = ln.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def _find_remotion_entry() -> str:
    for rel in ("src/index.ts", "src/index.tsx", "src/Root.tsx"):
        if (REM_DIR / rel).is_file():
            return rel
    return "src/index.ts"


def pick_live_trending_topic(exclude_keywords: Tuple[str, ...] = ("semiconductor", "upi", "nvidia")) -> Tuple[str, str]:
    """Fetch today's LIVE breaking headlines from Google News India (Business/Tech/India) and pick the #1 viral Short topic."""
    feeds = [
        "https://news.google.com/rss/headlines/section/topic/BUSINESS?hl=en-IN&gl=IN&ceid=IN:en",
        "https://news.google.com/rss/headlines/section/topic/TECHNOLOGY?hl=en-IN&gl=IN&ceid=IN:en",
        "https://news.google.com/rss/headlines/section/topic/SCIENCE?hl=en-IN&gl=IN&ceid=IN:en",
    ]
    headlines = []
    with httpx.Client(timeout=12.0, headers={"User-Agent": "ShortsEmpireRadar/2.0"}, follow_redirects=True) as client:
        for url in feeds:
            try:
                r = client.get(url)
                if r.status_code != 200:
                    continue
                root = ET.fromstring(r.text)
                for item in root.findall(".//item")[:8]:
                    t = (item.findtext("title") or "").strip()
                    if t and not any(ex in t.lower() for ex in exclude_keywords):
                        headlines.append(t)
            except Exception:
                continue

    if not headlines:
        return "Why Global Gold Prices Are Breaking Every Record in 2026", "finance_pro"

    api_key = (os.getenv("SARVAM_API_KEY") or "").strip()
    if not api_key:
        return headlines[0].split(" - ")[0], "aevy_doc"

    prompt = (
        "Pick the SINGLE highest-virality YouTube Shorts / Instagram Reels documentary topic from today's LIVE Indian & Global headlines.\n"
        "Prefer big money, AI/tech shakeups, space/science breakthroughs, Indian economy, or major business drama (AVOID boring stock ticker alerts, routine earnings, or political mudslinging).\n"
        "Rewrite it as a crisp, engaging 8-12 word English documentary topic title AND choose the best visual theme from: finance_pro, tech_glass, aevy_doc, mystery_dark, viral_fast.\n"
        "Return ONLY JSON: {\"topic\": \"...\", \"style\": \"finance_pro\", \"why_viral\": \"...\"}\n\n"
        "TODAY'S LIVE HEADLINES:\n" + "\n".join(f"- {h}" for h in headlines[:20])
    )
    try:
        with httpx.Client(timeout=40.0) as client:
            r = client.post(
                SARVAM_URL,
                headers={"api-subscription-key": api_key, "Content-Type": "application/json"},
                json={
                    "model": "sarvam-105b-conversations",
                    "temperature": 0.4,
                    "max_tokens": 400,
                    "messages": [{"role": "user", "content": prompt}],
                },
            )
        if r.status_code == 200:
            raw = ((r.json().get("choices") or [{}])[0].get("message") or {}).get("content") or ""
            j = _extract_json(raw)
            picked = str(j.get("topic") or "").strip()
            style = str(j.get("style") or "aevy_doc").strip().lower()
            if style not in ("finance_pro", "tech_glass", "aevy_doc", "mystery_dark", "viral_fast"):
                style = "aevy_doc"
            if len(picked) >= 12:
                print(f"[V2-Radar] LIVE TRENDING TOPIC PICKED: {picked} | style={style} | why={j.get('why_viral', '')}")
                return picked, style
    except Exception as exc:
        print(f"[V2-Radar WARN] Topic picker fallback: {exc}")

    return headlines[0].split(" - ")[0], "aevy_doc"


def render_v2_short(topic: str, style: str = "aevy_doc", speaker: str = "shubh", niche: str = "", user_feedback: str = "", prev_script: dict = None) -> Path:
    _load_dotenv()
    if str(topic or "").strip().upper() == "AUTO":
        topic, auto_style = pick_live_trending_topic()
        if style == "auto":
            style = auto_style
    elif style == "auto":
        style = "aevy_doc"

    t0 = time.monotonic()
    slug = re.sub(r"[^a-z0-9]+", "-", topic.lower()).strip("-")[:40] or "short"
    job_id = f"v2_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{slug[:18]}"
    work_dir = OUT_DIR / "work" / job_id
    work_dir.mkdir(parents=True, exist_ok=True)
    pub_assets = REM_DIR / "public" / "v2_assets" / job_id

    print(f"\n=== [V2 STUDIO] Starting clean production: {topic} (style={style}) ===")

    # 1. Script (Live Tavily Research + Dual Roman Hinglish + Phonetic Devanagari)
    script_plan = generate_v2_script(topic=topic, style=style, niche=niche, user_feedback=user_feedback, prev_script=prev_script)
    (work_dir / "01_script.json").write_text(json.dumps(script_plan, ensure_ascii=False, indent=2), encoding="utf-8")

    # 2. Voiceover + Exact Beat Timings + Exact Script-Locked Captions + 110 BPM BGM & Micro-SFX
    audio_info = synthesize_v2_audio(script_plan, work_dir, fps=30, speaker=speaker, pace=1.06)

    # 3. 4-Layer Visuals (Live News + Unsplash HD + Official Logos + FLUX) with dHash Dedup + Gemini VisionGate
    rel_prefix = f"v2_assets/{job_id}"
    img_map = generate_v2_visuals(script_plan, pub_assets, rel_prefix, style=style)

    # 4. Assemble Clean V2 SceneSpec
    merged_beats = []
    for b, tm in zip(script_plan["beats"], audio_info["beat_timings"]):
        vis = img_map.get(b["beat_id"], {})
        if isinstance(vis, str):
            vis = {"image_url": vis}
        # downgrade_empty_brand: never render ugly text-only white brand boxes when official logos are missing!
        eff_arch = b.get("archetype", "real_photo")
        if eff_arch == "brand_collage" and len(vis.get("brand_logos") or []) == 0:
            eff_arch = "real_photo"
        merged_beats.append({
            **b,
            "archetype": eff_arch,
            "image_url": vis.get("image_url", ""),
            "video_url": vis.get("video_url", ""),
            "is_real_photo": bool(vis.get("is_real_photo", False)),
            "is_landscape": bool(vis.get("is_landscape", False)),
            "source_badge": vis.get("source_badge", ""),
            "brand_logos": vis.get("brand_logos", []),
            "start_frame": tm["start_frame"],
            "end_frame": tm["end_frame"],
            "duration_frames": tm["duration_frames"],
        })

    spec = {
        "title": script_plan["title"],
        "style": style,
        "hook_top": script_plan["hook_top"],
        "hook_yellow": script_plan["hook_yellow"],
        "fps": 30,
        "total_frames": audio_info["total_frames"],
        "beats": merged_beats,
        "captions": audio_info["captions"],
    }
    props_path = work_dir / "v2_props.json"
    props_path.write_text(json.dumps({"spec": spec}, ensure_ascii=False, indent=2), encoding="utf-8")

    # 5. Render Video via Remotion V2ShortStudio
    raw_mp4 = work_dir / "v2_video_silent.mp4"
    final_mp4 = OUT_DIR / f"v2_final_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{slug[:28]}.mp4"
    entry = _find_remotion_entry()
    cmd = [
        "npx", "remotion", "render",
        entry, "V2ShortStudio", str(raw_mp4),
        f"--props={props_path}",
        "--codec=h264",
        "--crf=19",
        "--concurrency=2",
        "--overwrite",
    ]
    print(f"[V2-Remotion] Rendering {audio_info['total_frames']} frames ({audio_info['duration_sec']}s)...")
    res = subprocess.run(cmd, cwd=str(REM_DIR), shell=(os.name == "nt"))
    if res.returncode != 0 or not raw_mp4.is_file():
        raise RuntimeError(f"Remotion V2 render failed (exit {res.returncode})")

    # 6. Mux Video + Master Voice/BGM/SFX Mix
    ff = find_ffmpeg()
    mux_res = subprocess.run(
        [
            ff, "-y",
            "-i", str(raw_mp4),
            "-i", audio_info["master_audio_path"],
            "-map", "0:v:0",
            "-map", "1:a:0",
            "-c:v", "copy",
            "-c:a", "aac", "-b:a", "192k",
            "-movflags", "+faststart",
            "-shortest",
            str(final_mp4),
        ],
        capture_output=True,
        text=True,
    )
    if mux_res.returncode != 0 or not final_mp4.is_file():
        raise RuntimeError(f"FFmpeg audio mux failed ({mux_res.returncode}): {mux_res.stderr[-300:]}")

    # Hard Audio Verification Gate
    ffp = str(Path(ff).with_name("ffprobe.exe" if os.name == "nt" else "ffprobe"))
    if not Path(ffp).is_file():
        ffp = shutil.which("ffprobe") or ""
    if ffp:
        pr = subprocess.run(
            [ffp, "-v", "error", "-show_entries", "stream=codec_type,codec_name", "-of", "csv=p=0", str(final_mp4)],
            capture_output=True,
            text=True,
        )
        streams_txt = pr.stdout.strip().replace("\n", " | ")
        print(f"[V2-AudioGate] Verified streams: {streams_txt}")
        if "audio" not in streams_txt:
            raise RuntimeError(f"Audio Verification Gate FAILED on {final_mp4}: {streams_txt}")

    try:
        raw_mp4.unlink(missing_ok=True)
    except OSError:
        pass
    shutil.rmtree(pub_assets, ignore_errors=True)
    (final_mp4.with_suffix(".script.json")).write_text(json.dumps(script_plan, ensure_ascii=False, indent=2), encoding="utf-8")
    elapsed = round(time.monotonic() - t0, 1)
    size_mb = round(final_mp4.stat().st_size / (1024 * 1024), 2)
    print(f"\n=== [V2 DONE] {final_mp4} ({size_mb} MB, {audio_info['duration_sec']}s) in {elapsed}s ===")
    if os.name == "nt" and os.getenv("CLOUD_MODE", "0") != "1":
        try:
            subprocess.Popen(["explorer.exe", f"/select,{final_mp4.resolve()}"])
        except Exception:
            pass
    return final_mp4


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--topic", required=True, help="Topic text OR 'AUTO' for today's live trending topic")
    ap.add_argument("--style", default="auto")
    ap.add_argument("--speaker", default="shubh")
    ap.add_argument("--niche", default="")
    args = ap.parse_args()
    render_v2_short(args.topic, style=args.style, speaker=args.speaker, niche=args.niche)
