"""Conservative narration silence trimmer via FFmpeg (fail-soft, never clips speech).

CLI:
  python scripts/trim_voice_pauses.py --in "<voice.mp3>" --out "<voice_tight.mp3>" [--min-silence 0.35] [--keep 0.14] [--threshold -38dB]

If ffmpeg is missing, input is unreadable, processing fails, or output shrinks below
40% of original size/duration, keeps the original untouched and emits strict JSON:
  {"ok": false, "fallback": "kept_original", "reason": "..."}
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Dict, Optional


def _probe_duration_sec(path: Path) -> Optional[float]:
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        return None
    try:
        r = subprocess.run(
            [
                ffprobe,
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "default=noprint_wrappers=1:nokey=1",
                str(path),
            ],
            capture_output=True,
            text=True,
            timeout=15,
        )
        if r.returncode == 0 and r.stdout.strip():
            return float(r.stdout.strip())
    except Exception:
        pass
    return None


def _keep_original(src: Path, dst: Path, reason: str) -> Dict[str, object]:
    if src.is_file() and src.resolve() != dst.resolve():
        try:
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
        except Exception:
            pass
    return {"ok": False, "fallback": "kept_original", "reason": reason, "path": str(dst if dst.is_file() else src)}


def trim_pauses(
    in_path: Path,
    out_path: Path,
    *,
    min_silence: float = 0.35,
    keep: float = 0.14,
    threshold: str = "-38dB",
) -> Dict[str, object]:
    if not in_path.is_file():
        return {"ok": False, "fallback": "kept_original", "reason": "input_missing"}

    orig_bytes = in_path.stat().st_size
    if orig_bytes <= 0:
        return _keep_original(in_path, out_path, "input_empty")

    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        return _keep_original(in_path, out_path, "ffmpeg_missing")

    ms = max(0.15, float(min_silence))
    kp = max(0.05, min(ms, float(keep)))
    af = (
        f"silenceremove=start_periods=1:start_silence={kp:.2f}:start_threshold={threshold}:"
        f"stop_periods=-1:stop_duration={ms:.2f}:stop_silence={kp:.2f}:stop_threshold={threshold}"
    )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    orig_dur = _probe_duration_sec(in_path)
    tmp_path: Optional[Path] = None
    try:
        with tempfile.NamedTemporaryFile(
            dir=str(out_path.parent),
            prefix=".trim_",
            suffix=out_path.suffix or ".mp3",
            delete=False,
        ) as tf:
            tmp_path = Path(tf.name)

        cmd = [ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-i", str(in_path), "-af", af]
        if out_path.suffix.lower() == ".mp3":
            cmd.extend(["-c:a", "libmp3lame", "-q:a", "2"])
        cmd.append(str(tmp_path))

        r = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        if r.returncode != 0 or not tmp_path.is_file():
            return _keep_original(in_path, out_path, f"ffmpeg_rc_{r.returncode}")

        new_bytes = tmp_path.stat().st_size
        if new_bytes < orig_bytes * 0.40:
            return _keep_original(in_path, out_path, "output_too_small_lt_40pct")

        new_dur = _probe_duration_sec(tmp_path)
        if orig_dur and orig_dur > 0.5 and new_dur is not None and new_dur < orig_dur * 0.40:
            return _keep_original(in_path, out_path, "output_duration_lt_40pct")

        shutil.move(str(tmp_path), str(out_path))
        tmp_path = None
        return {
            "ok": True,
            "path": str(out_path),
            "orig_kb": round(orig_bytes / 1024.0, 1),
            "new_kb": round(new_bytes / 1024.0, 1),
            "orig_sec": round(orig_dur, 2) if orig_dur is not None else None,
            "new_sec": round(new_dur, 2) if new_dur is not None else None,
        }
    except Exception as exc:
        return _keep_original(in_path, out_path, f"trim_error:{type(exc).__name__}")
    finally:
        if tmp_path is not None and tmp_path.exists():
            try:
                tmp_path.unlink(missing_ok=True)
            except Exception:
                pass


def main() -> int:
    ap = argparse.ArgumentParser(description="Conservative narration silence trimmer (fail-soft FFmpeg)")
    ap.add_argument("--in", dest="in_path", required=True, help="Input voice audio path")
    ap.add_argument("--out", dest="out_path", required=True, help="Output trimmed audio path")
    ap.add_argument("--min-silence", type=float, default=0.35)
    ap.add_argument("--keep", type=float, default=0.14)
    ap.add_argument("--threshold", default="-38dB")
    args = ap.parse_args()

    res = trim_pauses(
        Path(args.in_path),
        Path(args.out_path),
        min_silence=args.min_silence,
        keep=args.keep,
        threshold=args.threshold,
    )
    print(json.dumps(res, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
