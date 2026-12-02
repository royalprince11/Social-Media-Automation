import base64
import hashlib
import io
import logging
import os
import re
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import httpx
from PIL import Image, ImageStat

log = logging.getLogger(__name__)
FLUX_URL = "https://ai.api.nvidia.com/v1/genai/black-forest-labs/flux.1-schnell"

CAMERA_ANGLES = (
    "dramatic wide establishing cinematic shot, golden hour atmospheric haze",
    "intense cinematic close-up detail, shallow depth of field, documentary lighting",
    "breathtaking aerial drone bird's-eye view, crisp mountain and landscape depth",
    "dramatic low-angle upward perspective, volumetric light rays, cinema lens",
    "immersive documentary action frame, dynamic framing, rich natural colors",
    "moody twilight atmosphere, soft rim lighting, ultra-realistic editorial still",
    "cinematic over-the-shoulder perspective, realistic textures, dramatic mood",
    "sweeping vertical panoramic vista, dramatic clouds and scale, 8k photography",
)

CLUTTER_BADGES = {
    "CONTRAST SHIFT", "DATA BREAKDOWN", "HOW IT WORKS",
    "KEY BREAKDOWN", "VERIFIED REPORT", "KEY VISUAL", "CONTRAST SHOT",
}


def _file_sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _image_metrics(raw: bytes) -> Tuple[int, int, float]:
    with Image.open(io.BytesIO(raw)) as im:
        w, h = im.size
        luma = float(ImageStat.Stat(im.convert("L")).mean[0])
    return w, h, luma


def _is_valid_bright_vertical(path: Path) -> bool:
    try:
        if not path.is_file() or path.stat().st_size < 15000:
            return False
        w, h, luma = _image_metrics(path.read_bytes())
        return h > w and w >= 500 and luma >= 8.0
    except Exception:
        return False


def _call_nvidia_flux(prompt: str, fallback_prompt: str, api_key: str) -> Optional[Tuple[bytes, float]]:
    headers = {"Authorization": f"Bearer {api_key}", "Accept": "application/json"}
    prompts_to_try = [prompt, fallback_prompt]
    for attempt in range(2):
        cur_prompt = prompts_to_try[min(attempt, len(prompts_to_try) - 1)]
        payload = {"prompt": cur_prompt, "width": 768, "height": 1344, "steps": 4}
        try:
            with httpx.Client(timeout=httpx.Timeout(22.0, connect=8.0), headers=headers) as client:
                r = client.post(FLUX_URL, json=payload)
                if r.status_code == 422:
                    r = client.post(FLUX_URL, json={"prompt": cur_prompt})
                if r.status_code == 200:
                    j = r.json()
                    arts = j.get("artifacts") or []
                    reason = (arts[0].get("finishReason") if arts and isinstance(arts[0], dict) else j.get("finishReason")) or "SUCCESS"
                    b64 = (
                        (arts[0].get("base64") if arts and isinstance(arts[0], dict) else None)
                        or j.get("image")
                        or (j.get("data", [{}])[0].get("b64_json") if isinstance(j.get("data"), list) and j.get("data") else None)
                    )
                    if reason == "CONTENT_FILTERED" or not b64:
                        log.warning("[Cinema916] FLUX finishReason=%s on attempt %d -> retrying cleanly", reason, attempt + 1)
                        time.sleep(0.6)
                        continue
                    raw = base64.b64decode(b64)
                    if len(raw) >= 15000:
                        _, _, luma = _image_metrics(raw)
                        if luma >= 8.0:
                            return raw, luma
                    log.warning("[Cinema916] FLUX returned dark/empty frame (%d bytes) -> retrying", len(raw))
                    time.sleep(0.6)
                    continue
                if r.status_code in (429, 500, 502, 503, 504):
                    time.sleep(1.5 * (attempt + 1))
                    continue
                log.warning("[Cinema916] FLUX HTTP %s: %s", r.status_code, r.text[:140])
                return None
        except Exception as exc:
            log.warning("[Cinema916] FLUX error (%s), retry %d/2", exc, attempt + 1)
            time.sleep(1.0)
    return None


def _clean_en(text: str) -> str:
    txt = re.sub(r"[^\x20-\x7E]+", " ", str(text or ""))
    txt = re.sub(r"\b(?:strictly|zero|no)\s+(?:text|words|letters|numbers|watermark|borders|split\s+screen)\b", " ", txt, flags=re.I)
    txt = re.sub(r"\bnational\s+geographic\b", "documentary", txt, flags=re.I)
    txt = re.sub(r"[\"'\[\]{}()<>]", " ", txt)
    return " ".join(txt.split()).strip()


def enforce_cinema_916_flux(
    scene_spec: Dict[str, Any],
    research_data: Dict[str, Any],
    workspace: Path,
    task_id: str = "",
) -> Dict[str, Any]:
    """
    Post-QualityCouncil enforcer for FactTechz / AI-Hacks Cinema 9:16 mode.
    Guarantees edge-to-edge full-screen 9:16 visuals, zero fake credits/logos, and fast cloud circuit-breaker.
    """
    mode = (os.getenv("CONTENT_MODE") or "").strip().lower()
    api_key = (os.getenv("NVIDIA_API_KEY") or "").strip()
    if mode not in ("facttechz", "ai_hacks") or not api_key:
        return scene_spec

    shots: List[Dict[str, Any]] = scene_spec.get("shots") or []
    if not shots:
        return scene_spec

    pub_root = Path("engines/remotion_studio/public").resolve()
    if not pub_root.is_dir():
        return scene_spec

    safe_tid = re.sub(r"[^A-Za-z0-9_-]", "_", str(scene_spec.get("video_id") or task_id or Path(workspace).name))
    out_dir = pub_root / "assets" / safe_tid
    out_dir.mkdir(parents=True, exist_ok=True)

    topic = _clean_en(research_data.get("topic") or scene_spec.get("topic") or "")
    plan = research_data.get("shots_plan") or []

    used_hashes = set()
    maps_kept = 0
    generated_now = 0
    kept_existing = 0
    consecutive_fails = 0
    circuit_open = False

    for idx, shot in enumerate(shots):
        pr = shot.setdefault("props", {})
        arch = str(shot.get("archetype") or "")

        # Keep max 1 real video tactical_map (never on opening hook shots 0 or 1)
        vid_rel = str(pr.get("videoUrl") or "").strip().lstrip("/")
        if arch == "tactical_map" and idx >= 2 and maps_kept < 1 and vid_rel:
            vid_abs = pub_root / vid_rel
            if vid_abs.is_file() and vid_abs.suffix.lower() == ".mp4":
                pr["creditText"] = ""
                pr["sourceCitation"] = ""
                pr["sourceCredit"] = ""
                maps_kept += 1
                continue

        # Reuse ONLY if already a verified bright, unique vertical FLUX image
        existing_rel = str(pr.get("mediaUrl") or "").strip().lstrip("/")
        img_w, img_h = 768, 1344
        reuse_ok = False
        if existing_rel and ("cinema" in existing_rel.lower() or "flux" in existing_rel.lower()):
            ex_abs = pub_root / existing_rel
            if _is_valid_bright_vertical(ex_abs):
                sha = _file_sha(ex_abs)
                if sha not in used_hashes:
                    used_hashes.add(sha)
                    img_w, img_h, _ = _image_metrics(ex_abs.read_bytes())
                    reuse_ok = True
                    kept_existing += 1

        if not reuse_ok and not circuit_open:
            p_item = {}
            if plan:
                p_idx = min(len(plan) - 1, int(idx * len(plan) / max(1, len(shots))))
                p_item = plan[p_idx] if isinstance(plan[p_idx], dict) else {}

            img_p = _clean_en(p_item.get("image_prompt") or p_item.get("visual_subject") or "")
            hl = _clean_en(pr.get("headline") or p_item.get("headline") or "")
            sub = _clean_en(pr.get("subHeadline") or p_item.get("subheadline") or "")
            angle = CAMERA_ANGLES[idx % len(CAMERA_ANGLES)]

            core_parts = [x for x in (img_p, f"{hl} {sub}".strip()) if x]
            core = ". ".join(dict.fromkeys(core_parts))[:280] or topic
            full_prompt = (
                f"{core}, {angle}, photorealistic cinematic documentary photography, "
                f"rich vibrant natural colors, crisp focus, vertical 9:16 framing"
            )
            fallback_prompt = f"{hl or topic}, {angle}, cinematic editorial photography, vibrant lighting, vertical 9:16"

            res = _call_nvidia_flux(full_prompt, fallback_prompt, api_key)
            if res:
                img_bytes, luma = res
                dest_file = out_dir / f"shot_{idx+1:02d}_cinema.jpg"
                dest_file.write_bytes(img_bytes)
                used_hashes.add(_file_sha(dest_file))
                img_w, img_h, _ = _image_metrics(img_bytes)
                existing_rel = f"assets/{safe_tid}/{dest_file.name}"
                generated_now += 1
                consecutive_fails = 0
                print(f"  [FLUX S{idx+1:02d}] OK | {round(len(img_bytes)/1024, 1):6.1f} KB | brightness={luma:.1f}")
                time.sleep(0.25)
            else:
                consecutive_fails += 1
                if consecutive_fails >= 3:
                    circuit_open = True
                    log.warning("[Cinema916] Circuit-breaker tripped after 3 consecutive FLUX timeouts -> fast-exiting FLUX loop!")

        if existing_rel:
            ex_abs_chk = pub_root / existing_rel
            if ex_abs_chk.is_file():
                try:
                    img_w, img_h, _ = _image_metrics(ex_abs_chk.read_bytes())
                except Exception:
                    img_w, img_h = 768, 1344
            shot["archetype"] = "full_bleed_broll"
            shot["visual_type"] = "full_bleed_broll"
            pr["visualType"] = "full_bleed_broll"
            pr["mediaUrl"] = existing_rel
            pr["mediaWidth"] = img_w
            pr["mediaHeight"] = img_h
            pr["isLandscape"] = bool(img_w > img_h * 1.08)
            pr["forceCinemaCard"] = False
            pr["layoutVariant"] = "cinematic_full"
            pr["isVideo"] = False
            pr.pop("videoUrl", None)
            pr.pop("cutoutUrl", None)
            pr.pop("explainerVariant", None)
            pr["isCutoutPng"] = False
            pr.pop("mode", None)
            pr["focalX"] = 0.5
            pr["focalY"] = 0.45
            pr["creditText"] = ""
            pr["sourceCitation"] = ""
            pr["sourceCredit"] = ""
            if str(pr.get("badgeText") or "").strip().upper() in CLUTTER_BADGES:
                pr["badgeText"] = ""

    if (kept_existing + generated_now) > 0:
        scene_spec["cinema_flux_locked"] = True
    print(
        f"[Cinema916] Locked {kept_existing + generated_now}/{len(shots)} EDGE-TO-EDGE 9:16 visuals "
        f"(generated={generated_now}, kept={kept_existing}, maps={maps_kept}, circuit_open={circuit_open})"
    )
    return scene_spec
