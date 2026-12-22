"""Fast zero-cost offline subject cutout generator using cached rembg/onnxruntime models."""
from __future__ import annotations

import hashlib
import threading
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeout
from io import BytesIO
from pathlib import Path
from typing import Optional

from PIL import Image

ROOT_DIR = Path(__file__).resolve().parent.parent
CACHE_DIR = ROOT_DIR / "boardroom_output" / "_cutout_cache"

_SESSION_LOCK = threading.Lock()
_SESSIONS: dict = {}


def _get_session(model_name: str = "u2netp"):
    with _SESSION_LOCK:
        if model_name not in _SESSIONS:
            from rembg import new_session
            _SESSIONS[model_name] = new_session(model_name)
        return _SESSIONS[model_name]


def _run_cutout_bytes(src_path: Path, model_name: str, max_side: int) -> bytes:
    from rembg import remove
    with Image.open(src_path) as im:
        rgb = im.convert("RGB")
        w, h = rgb.size
        if max(w, h) > max_side:
            scale = max_side / float(max(w, h))
            rgb = rgb.resize((max(64, int(w * scale)), max(64, int(h * scale))), Image.Resampling.LANCZOS)
        buf = BytesIO()
        rgb.save(buf, format="PNG")
    sess = _get_session(model_name)
    return remove(buf.getvalue(), session=sess, post_process_mask=True)


def _validate_cutout_alpha(out_path: Path, min_fg: float = 0.08, max_fg: float = 0.86) -> bool:
    """Reject cutouts that erased everything or kept the whole rectangular frame."""
    try:
        with Image.open(out_path) as im:
            rgba = im.convert("RGBA")
            alpha = rgba.split()[-1].resize((64, 64))
            px = list(alpha.get_flattened_data() if hasattr(alpha, "get_flattened_data") else alpha.getdata())
            if not px:
                return False
            fg_ratio = sum(1 for v in px if v > 128) / float(len(px))
            return min_fg <= fg_ratio <= max_fg
    except Exception:
        return False


def generate_subject_cutout(
    src_path: Path,
    dst_path: Path,
    model_name: str = "u2netp",
    timeout_sec: float = 18.0,
    max_side: int = 960,
) -> Optional[Path]:
    """Generate and cache a transparent PNG subject cutout; returns None on timeout/error/bad mask."""
    src = Path(src_path)
    dst = Path(dst_path)
    if not src.is_file():
        return None
    try:
        sha = hashlib.sha256(src.read_bytes()).hexdigest()[:16]
    except Exception:
        return None

    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cached = CACHE_DIR / f"{model_name}_{sha}.png"
    dst.parent.mkdir(parents=True, exist_ok=True)

    if cached.is_file() and cached.stat().st_size > 2048:
        if _validate_cutout_alpha(cached):
            dst.write_bytes(cached.read_bytes())
            return dst
        return None

    try:
        with ThreadPoolExecutor(max_workers=1) as pool:
            fut = pool.submit(_run_cutout_bytes, src, model_name, max_side)
            raw_png = fut.result(timeout=timeout_sec)
        if not raw_png or len(raw_png) < 2048:
            return None
        cached.write_bytes(raw_png)
        if not _validate_cutout_alpha(cached):
            cached.unlink(missing_ok=True)
            return None
        dst.write_bytes(raw_png)
        return dst
    except (FuturesTimeout, Exception):
        return None
