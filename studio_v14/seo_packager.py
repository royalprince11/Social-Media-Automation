"""SEO Metadata Packager, Sharpest Cover Frame Extractor & Safe Asset Cleanup.

100% zero-cost (uses local FFmpeg + NumPy + Pillow + free LLM via `brains.py` +
existing Supabase Storage bucket `shorts-vault`).
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

import httpx
import numpy as np
from PIL import Image

from boardroom_engine.brains import call_agent_json, load_env
from boardroom_engine.cloud_sync import BUCKET, _sb_cfg

ROOT_DIR = Path(__file__).resolve().parent.parent
V2_ASSETS_DIR = ROOT_DIR / "engines" / "remotion_studio" / "public" / "v2_assets"
SCRATCH_DIR = ROOT_DIR / "scratch"
BOARDROOM_OUT = ROOT_DIR / "boardroom_output"

DEFAULT_YT_TAGS = ["#Shorts", "#India", "#HindiShorts", "#Knowledge", "#Facts"]
DEFAULT_IG_TAGS = ["#Reels", "#ReelsIndia", "#HindiReels", "#India", "#Facts", "#Explore"]


def _ffmpeg_cmd() -> str:
    return shutil.which("ffmpeg") or "ffmpeg"


def _sharpness_score(jpg_path: Path) -> float:
    """Measure frame sharpness & exposure balance using NumPy discrete Laplacian variance."""
    try:
        with Image.open(jpg_path) as im:
            gray = np.asarray(im.convert("L").resize((360, 640)), dtype=np.float32)
        lap = (
            -4.0 * gray[1:-1, 1:-1]
            + gray[:-2, 1:-1]
            + gray[2:, 1:-1]
            + gray[1:-1, :-2]
            + gray[1:-1, 2:]
        )
        var = float(np.var(lap))
        mean_lum = float(np.mean(gray))
        # Penalize nearly black or blown-out white frames
        lum_factor = 1.0 if 45.0 <= mean_lum <= 210.0 else 0.35
        return var * lum_factor
    except Exception:
        return 0.0


def extract_cover_frame(
    mp4_path: Path,
    out_jpg: Path,
    *,
    start_sec: float = 0.8,
    end_sec: float = 4.6,
    samples: int = 6,
) -> Optional[Path]:
    """Extract the sharpest high-contrast hook frame from the first few seconds of MP4."""
    mp4 = Path(mp4_path)
    if not mp4.is_file():
        return None
    out_jpg = Path(out_jpg)
    tmp_dir = out_jpg.parent / "_cover_cands"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    best_fp: Optional[Path] = None
    best_score = -1.0
    step = max(0.25, (end_sec - start_sec) / max(1, samples - 1))
    try:
        for i in range(samples):
            ts = start_sec + i * step
            cand = tmp_dir / f"c_{i}.jpg"
            subprocess.run(
                [_ffmpeg_cmd(), "-y", "-ss", f"{ts:.2f}", "-i", str(mp4), "-frames:v", "1", "-q:v", "2", str(cand)],
                capture_output=True,
                timeout=30,
            )
            if cand.is_file():
                sc = _sharpness_score(cand)
                if sc > best_score:
                    best_score = sc
                    best_fp = cand
        if best_fp and best_fp.is_file():
            out_jpg.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(best_fp, out_jpg)
            return out_jpg
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)
    return None


def upload_cover_to_supabase(cover_jpg: Path, job_id: str, *, env: Optional[Dict[str, str]] = None) -> str:
    """Upload cover_frame.jpg to Supabase `shorts-vault` and return its object URL (or '' if skipped)."""
    if not cover_jpg or not Path(cover_jpg).is_file():
        return ""
    e = env if env is not None else load_env()
    url, key = _sb_cfg(e)
    if not url or not key:
        return ""
    obj_path = f"boardroom/{job_id}/cover_frame.jpg"
    endpoint = f"{url}/storage/v1/object/{BUCKET}/{obj_path}"
    try:
        r = httpx.post(
            endpoint,
            headers={
                "apikey": key,
                "Authorization": f"Bearer {key}",
                "Content-Type": "image/jpeg",
                "x-upsert": "true",
            },
            content=Path(cover_jpg).read_bytes(),
            timeout=25.0,
        )
        if r.status_code in (200, 201):
            return f"{url}/storage/v1/object/public/{BUCKET}/{obj_path}"
    except Exception:
        pass
    return ""


def _clean_tags(tags: List[str], limit: int, required: str) -> List[str]:
    out: List[str] = []
    seen = set()
    for raw in [required] + list(tags or []):
        t = re.sub(r"[^A-Za-z0-9_]", "", str(raw or "").lstrip("#"))
        if not t:
            continue
        ht = f"#{t}"
        lk = ht.lower()
        if lk not in seen:
            seen.add(lk)
            out.append(ht)
        if len(out) >= limit:
            break
    return out


_DEBUG_LINE_RE = re.compile(
    r"^\s*(?:JOB_ID|JOB\s+ID|RUNNER|TOPIC|NICHE_WORLD|COMPLIANCE|RENDER_MODE|TEMPLATES_USED|"
    r"USED_MEDIA_COUNT|VISION_QA|DURATION_SEC|RENDER|DEBUG|QUEUE_ID|ERROR_LOG|"
    r"LOCAL_WORKER|CLIP_CREDIT|SHA256|PHOTO_ASPECT|VERIFIED\s+SOURCES\s*&\s*ASSET\s+LOG|"
    r"SOURCES\s+USED|EPISODE|PALETTE\s*/\s*STYLE\s*ROTATION|DATE\s+LOCK|LLM_CHECKED|"
    r"LOCAL\s+3D)\s*[:=]|"
    r"^\s*(?:VERIFIED\s+SOURCES\s*&\s*ASSET\s+LOG|SOURCES\s+USED)\s*$",
    re.I,
)
_DEBUG_INLINE_RE = re.compile(
    r"(?:\b(?:JOB_ID|JOB\s+ID|VISION_QA|RENDER|RENDER_MODE|TEMPLATES_USED|USED_MEDIA_COUNT|"
    r"DURATION_SEC|QUEUE_ID|LLM_CHECKED)\s*[:=]\s*[^|\n]*|"
    r"\b(?:VERIFIED\s+SOURCES\s*&\s*ASSET\s+LOG|SOURCES\s+USED|Palette\s*/\s*Style\s*Rotation|"
    r"Date\s+Lock|LOCAL\s+3D)\b[^|\n]*|"
    r"\b\d+\s*frames\b|\b\d+\s*fps\b|\bscore\s+\d+\s*/\s*100\b)",
    re.I,
)


_TTS_VOICE_NAME_RE = re.compile(r"\b(?:puck|kore|aoede|charon|fenrir|orus|zephyr)\b", re.I)


def sanitize_public_sources(sources_txt: str) -> str:
    """Strip internal debug tokens (JOB_ID, VISION_QA, RENDER, PHOTOS_USED, TTS voice names, etc.) from public-facing text."""
    out_lines: List[str] = []
    for raw in str(sources_txt or "").splitlines():
        st = raw.strip()
        if not st:
            continue
        if st.upper().startswith("PHOTOS_USED:"):
            break
        if _DEBUG_LINE_RE.match(st):
            continue
        cleaned = _DEBUG_INLINE_RE.sub("", st).strip(" |•-")
        # Strip standalone TTS voice names (e.g., "Sources: Puck" or "Puck, Reuters")
        if _TTS_VOICE_NAME_RE.fullmatch(re.sub(r"^(?:sources?|voice|narrator)\s*[:\-]\s*", "", cleaned, flags=re.I).strip()):
            continue
        if re.match(r"^(?:sources?)\s*:", cleaned, re.I):
            hdr, rest = cleaned.split(":", 1)
            parts = [p.strip() for p in rest.split(",") if p.strip() and not _TTS_VOICE_NAME_RE.fullmatch(p.strip())]
            if not parts:
                continue
            cleaned = f"{hdr}: {', '.join(parts)}"
        if not cleaned or cleaned == "...":
            continue
        # Drop pure hashtag lines accidentally embedded inside sources text
        toks = cleaned.split()
        if toks and all(t.startswith("#") for t in toks):
            continue
        out_lines.append(cleaned)
    return "\n".join(out_lines).strip()


def sanitize_public_description(text: str) -> str:
    """Remove any internal debug lines/tokens from a YouTube description before persisting or publishing."""
    kept: List[str] = []
    for raw in str(text or "").splitlines():
        st = raw.strip()
        if _DEBUG_LINE_RE.match(st):
            continue
        if st.upper().startswith("PHOTOS_USED:"):
            break
        cleaned = _DEBUG_INLINE_RE.sub("", raw).rstrip()
        if st and not cleaned.strip():
            continue
        kept.append(cleaned)
    out = re.sub(r"\n{3,}", "\n\n", "\n".join(kept)).strip()
    return out


def build_seo_package(
    topic: str,
    niche: str,
    beats: List[Dict[str, Any]],
    *,
    sources_txt: str = "",
    compliance_result: Optional[Dict[str, Any]] = None,
    job_dir: Optional[Path] = None,
    use_llm: bool = True,
    env: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    """Generate YouTube Shorts + Instagram Reels SEO JSON with verified source credits."""
    comp = compliance_result or {}
    requires_synth = bool(comp.get("requires_synthetic_disclosure", True))
    disclosures = list(comp.get("required_disclosures") or [])
    if requires_synth and not any("AI" in d or "synthetic" in d.lower() for d in disclosures):
        disclosures.append("Created with AI-assisted voice synthesis & motion graphics; facts cited below.")

    base_title = re.sub(r"\s+", " ", str(topic or "Breaking Update")).strip()
    if len(base_title) > 86:
        base_title = base_title[:83].rstrip() + "..."
    yt_title = base_title
    summary = " | ".join(str(b.get("headline") or "").strip() for b in (beats or [])[:3] if b.get("headline"))[:220]
    yt_tags = list(DEFAULT_YT_TAGS)
    ig_tags = list(DEFAULT_IG_TAGS)
    pinned_q = "Sahi faisla ya badi galti? Comment mein apna vote likho!"

    if use_llm:
        e = env if env is not None else load_env()
        prompt = (
            f"Create platform-ready SEO metadata for this Indian Hindi Short/Reel.\n"
            f"Topic: {topic}\nNiche: {niche}\nHook summary: {summary}\n"
            "Return STRICT JSON ONLY:\n"
            '{"yt_title":"catchy non-clickbait title <= 90 chars","summary":"2 punchy honest lines",'
            '"yt_hashtags":["#Shorts",... up to 8],"ig_hashtags":["#Reels",... up to 12],'
            '"pinned_comment_question":"1 short, sharp A/B polarizing Hindi/Hinglish question (<= 85 chars, e.g. \'CAPTAIN ya MANAGEMENT? Comment mein batao!\' — NEVER generic \'Aapke hisaab se kya lagta hai?\')"}'
        )
        try:
            d, _meta = call_agent_json(
                "A3_narrative",
                "You write accurate, non-clickbait YouTube Shorts & Instagram Reels SEO metadata. JSON only.",
                prompt,
                env=e,
                max_tokens=700,
            )
        except Exception:
            d = None
        if isinstance(d, dict):
            cand_t = str(d.get("yt_title") or "").strip()
            if 10 <= len(cand_t) <= 90:
                yt_title = cand_t
            if d.get("summary"):
                summary = str(d["summary"]).strip()[:360]
            if isinstance(d.get("yt_hashtags"), list):
                yt_tags = d["yt_hashtags"]
            if isinstance(d.get("ig_hashtags"), list):
                ig_tags = d["ig_hashtags"]
            if d.get("pinned_comment_question"):
                pinned_q = str(d["pinned_comment_question"]).strip()[:200]

    yt_tags = _clean_tags(yt_tags, 8, "#Shorts")
    ig_tags = _clean_tags(ig_tags, 12, "#Reels")

    sources_block = sanitize_public_sources(sources_txt)
    if len(sources_block) > 1600:
        sources_block = sources_block[:1590] + "\n..."

    desc_parts = [sanitize_public_description(summary or base_title)]
    if disclosures:
        desc_parts.append("\nDisclosures:\n" + "\n".join(f"• {d}" for d in disclosures))
    if sources_block:
        desc_parts.append("\nVerified Sources:\n" + sources_block)
    desc_parts.append("\n" + " ".join(yt_tags))
    description = sanitize_public_description("\n".join(desc_parts).strip())[:4800]

    pkg = {
        "yt_title": yt_title[:90],
        "description": description,
        "yt_hashtags": yt_tags,
        "ig_hashtags": ig_tags,
        "pinned_comment_question": pinned_q,
        "requires_synthetic_disclosure": requires_synth,
        "disclosures": disclosures,
    }
    if job_dir:
        jp = Path(job_dir)
        jp.mkdir(parents=True, exist_ok=True)
        (jp / "seo_package.json").write_text(json.dumps(pkg, indent=2, ensure_ascii=False), encoding="utf-8")
    return pkg


def _protected_job_ids_from_supabase(env: Optional[Dict[str, str]] = None) -> Set[str]:
    e = env if env is not None else load_env()
    url, key = _sb_cfg(e)
    protected: Set[str] = set()
    if not url or not key:
        return protected
    try:
        r = httpx.get(
            f"{url}/rest/v1/episode_queue?status=in.(pending,claimed_local,claimed_gh,awaiting_approval,approved,scheduled)&select=job_id,target_job_id",
            headers={"apikey": key, "Authorization": f"Bearer {key}"},
            timeout=10.0,
        )
        if r.status_code == 200 and isinstance(r.json(), list):
            for row in r.json():
                for k in ("job_id", "target_job_id"):
                    v = str(row.get(k) or "").strip()
                    if v:
                        protected.add(v)
    except Exception:
        pass
    return protected


def cleanup_old_assets(
    keep_latest: int = 3,
    *,
    protected_job_ids: Optional[Set[str]] = None,
    max_temp_age_hours: float = 24.0,
    dry_run: bool = False,
) -> Dict[str, Any]:
    """Safely prune stale `public/v2_assets/ed_*` dirs & temp files; never touch active/awaiting jobs."""
    protected = set(protected_job_ids or set()) | _protected_job_ids_from_supabase()
    removed_dirs: List[str] = []
    removed_files: List[str] = []

    if V2_ASSETS_DIR.is_dir():
        ed_dirs = sorted(
            [p for p in V2_ASSETS_DIR.glob("ed_*") if p.is_dir()],
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
        for p in ed_dirs[max(1, int(keep_latest)) :]:
            if p.name in protected:
                continue
            if not dry_run:
                shutil.rmtree(p, ignore_errors=True)
            removed_dirs.append(p.name)

    cutoff = time.time() - max_temp_age_hours * 3600.0
    if BOARDROOM_OUT.is_dir():
        for pattern in ("*_raw.mp4", "*_slim.mp4"):
            for fp in BOARDROOM_OUT.glob(f"ed_*/{pattern}"):
                if fp.parent.name in protected:
                    continue
                if fp.stat().st_mtime < cutoff:
                    if not dry_run:
                        fp.unlink(missing_ok=True)
                    removed_files.append(str(fp.relative_to(ROOT_DIR)))

    if SCRATCH_DIR.is_dir():
        for tmp in SCRATCH_DIR.glob("_*"):
            if tmp.stat().st_mtime < cutoff:
                if not dry_run:
                    if tmp.is_dir():
                        shutil.rmtree(tmp, ignore_errors=True)
                    else:
                        tmp.unlink(missing_ok=True)
                removed_files.append(str(tmp.relative_to(ROOT_DIR)))

    return {
        "ok": True,
        "dry_run": dry_run,
        "protected_count": len(protected),
        "removed_dirs": removed_dirs,
        "removed_files": removed_files,
    }
