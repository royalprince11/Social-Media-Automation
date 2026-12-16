"""
V3.2 Real Moving HD B-Roll Video Fetcher (Zero API Key Required)
Searches Mixkit's free HD stock video catalog, downloads a genuine moving MP4 clip,
verifies frames, and transcodes to Remotion-proof 1080x1920 30fps zero-B-frame CFR MP4.
"""
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import List, Optional, Set, Tuple

import httpx


def _find_ffmpeg() -> Optional[str]:
    ff = shutil.which("ffmpeg")
    if ff:
        return ff
    try:
        from v2_studio.voice_engine import find_ffmpeg
        return find_ffmpeg()
    except Exception:
        return None


def _clean_slug_words(query: str) -> List[str]:
    stop = {
        "the", "and", "for", "with", "from", "into", "that", "this", "photo", "image",
        "building", "corporate", "modern", "advanced", "high", "performance", "unit",
        "india", "nvidia", "larsen", "toubro", "ltn", "compute", "deal", "bet",
    }
    words = [w.lower() for w in re.findall(r"[a-zA-Z]{3,}", query or "") if w.lower() not in stop]
    return words[:4]


_BLOCKED_CLIP_IDS = {"46635-720.mp4"}  # Blurry blue eyeglasses reflection clip


def search_mixkit_hd_videos(query: str, limit: int = 6) -> List[str]:
    """Scrape direct `assets.mixkit.co/videos/...-720.mp4` HD URLs from Mixkit search pages."""
    words = _clean_slug_words(query)
    slugs = []
    if len(words) >= 2:
        slugs.append("-".join(words[:2]))
    if words:
        slugs.append(words[0])
    if len(words) >= 2:
        slugs.append(words[1])

    # Universal topic-safe B-roll fallbacks if query is very specific
    qlow = (query or "").lower()
    if any(k in qlow for k in ("server", "data", "rack", "corridor", "center", "cloud")):
        slugs.extend(["server-room", "data-center", "technology"])
    elif any(k in qlow for k in ("chip", "microchip", "gpu", "circuit", "silicon", "processor", "hardware")):
        slugs.extend(["circuit-board", "microchip", "computer-hardware", "technology"])
    elif any(k in qlow for k in ("office", "building", "skyline", "tower", "city", "engineering", "factory")):
        slugs.extend(["city-skyline", "office-building", "modern-architecture", "business"])
    elif any(k in qlow for k in ("stock", "market", "finance", "money", "bank", "trade", "economy")):
        slugs.extend(["stock-market", "finance", "business"])
    elif any(k in qlow for k in ("minister", "podium", "leader", "parliament", "summit", "speech", "diplomat")):
        slugs.extend(["conference", "business-meeting", "press-conference", "city-skyline"])
    else:
        slugs.extend(["city-skyline", "business", "modern-architecture"])

    found: List[str] = []
    seen = set()
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}

    for sl in slugs:
        if len(found) >= limit:
            break
        sl_clean = re.sub(r"[^a-z0-9-]+", "", sl.lower()).strip("-")
        if not sl_clean:
            continue
        try:
            r = httpx.get(
                f"https://mixkit.co/free-stock-video/{sl_clean}/",
                headers=headers,
                timeout=10,
                follow_redirects=True,
            )
            if r.status_code != 200:
                continue
            urls = re.findall(r"https://assets\.mixkit\.co/videos/\d+/\d+-720\.mp4", r.text)
            if not urls:
                urls = re.findall(r"https://assets\.mixkit\.co/videos/preview/mixkit-[a-z0-9-]+-large\.mp4", r.text)
            for u in urls:
                if u not in seen and u.rsplit('/', 1)[-1] not in _BLOCKED_CLIP_IDS:
                    seen.add(u)
                    found.append(u)
                    if len(found) >= limit:
                        break
        except Exception:
            continue
    return found



def _vision_check_clip(mp4_path: Path, query: str) -> bool:
    """Fast 1-frame Gemini Vision check so irrelevant stock (like glasses on a microchip beat!) is rejected."""
    import base64
    from .config import get_gemini_keys
    keys = get_gemini_keys()
    ff = _find_ffmpeg()
    if not keys or not ff:
        return True
    tmp_j = mp4_path.with_suffix(".qa.jpg")
    try:
        subprocess.run([ff, "-y", "-ss", "1.5", "-i", str(mp4_path), "-frames:v", "1", "-q:v", "4", str(tmp_j)], capture_output=True, timeout=15)
        if not tmp_j.is_file():
            return True
        b64 = base64.b64encode(tmp_j.read_bytes()).decode("ascii")
        prompt = (
            f"Does this video frame reasonably depict or fit the scene '{query}' for a documentary? "
            "Reject (reply NO) if it shows a completely wrong subject (e.g., closeup of human eyeglasses/face when hardware/servers were requested, "
            "or unrelated lifestyle/nature). Reply ONLY 'YES' or 'NO: reason'."
        )
        for key in keys[:2]:
            r = httpx.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash-lite:generateContent?key={key}",
                json={"contents": [{"parts": [{"text": prompt}, {"inline_data": {"mime_type": "image/jpeg", "data": b64}}]}], "generationConfig": {"temperature": 0.1, "maxOutputTokens": 40}},
                timeout=14,
            )
            if r.status_code == 200:
                ans = r.json()["candidates"][0]["content"]["parts"][0]["text"].strip().upper()
                return not ans.startswith("NO")
    except Exception:
        return True
    finally:
        tmp_j.unlink(missing_ok=True)
    return True

def fetch_and_encode_hd_clip(
    query: str,
    out_mp4: Path,
    used_video_urls: Set[str],
    max_sec: float = 6.5,
) -> Tuple[bool, str]:
    """Download a verified unused Mixkit HD clip & encode crisp 9:16 30fps zero-B-frame CFR MP4."""
    ff = _find_ffmpeg()
    if not ff:
        return False, "ffmpeg_missing"

    urls = [u for u in search_mixkit_hd_videos(query, limit=8) if u not in used_video_urls]
    if not urls:
        return False, "no_mixkit_results"

    tmp_dir = Path(tempfile.mkdtemp(prefix="v32_broll_"))
    try:
        headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
        for u in urls[:4]:
            raw_mp4 = tmp_dir / "raw.mp4"
            try:
                with httpx.stream("GET", u, headers=headers, timeout=18, follow_redirects=True) as resp:
                    if resp.status_code != 200:
                        continue
                    with open(raw_mp4, "wb") as f:
                        total = 0
                        for chunk in resp.iter_bytes(65536):
                            f.write(chunk)
                            total += len(chunk)
                            if total > 18_000_000:
                                break
                if not raw_mp4.is_file() or raw_mp4.stat().st_size < 60_000:
                    continue

                out_mp4.parent.mkdir(parents=True, exist_ok=True)
                # Center-crop cleanly to 9:16 1080x1920, subtle editorial grade, 30fps CFR zero-B-frame!
                vf = (
                    "scale=1080:1920:force_original_aspect_ratio=increase,"
                    "crop=1080:1920,setsar=1,eq=contrast=1.06:saturation=1.08,"
                    "fps=30,format=yuv420p"
                )
                cmd = [
                    ff, "-y", "-stream_loop", "1", "-i", str(raw_mp4),
                    "-t", f"{max_sec:.2f}", "-vf", vf, "-r", "30", "-an",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
                    "-g", "15", "-keyint_min", "15", "-bf", "0",
                    "-video_track_timescale", "30000", "-movflags", "+faststart",
                    str(out_mp4),
                ]
                rf = subprocess.run(cmd, capture_output=True, text=True, timeout=90)
                if rf.returncode == 0 and out_mp4.is_file() and out_mp4.stat().st_size > 80_000:
                    from engines.v27_agents.verifier import verify_video_clip_frames
                    v_ok, v_why = verify_video_clip_frames(out_mp4, query, clip_kind="broll", run_vision=False)
                    if v_ok and _vision_check_clip(out_mp4, query):
                        used_video_urls.add(u)
                        clip_id = u.rsplit("/", 1)[-1]
                        return True, f"mixkit_hd:{clip_id}"
                    out_mp4.unlink(missing_ok=True)
            except Exception:
                continue
        return False, "all_candidates_failed"
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)
