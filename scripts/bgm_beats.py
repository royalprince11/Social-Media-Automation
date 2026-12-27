"""Optional librosa BGM beat-marker CLI helper for Local Antigravity 3D renders.

Outputs JSON:
  {"ok": true, "audio": "...", "tempo_bpm": 120.0, "duration_sec": 45.2, "beats_sec": [0.51, ...]}

Strictly optional and fail-soft:
- Used ONLY for subtle visual/SFX accents in Local Antigravity 3D renders.
- NEVER replaces Hindi voiceover pacing.
- If `librosa` is not installed or fails, writes/prints a safe empty beat payload and exits 0
  (unless `--strict` is passed).
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict


def extract_bgm_beats(audio_path: Path) -> Dict[str, Any]:
    if not audio_path.is_file():
        return {
            "ok": False,
            "audio": str(audio_path),
            "tempo_bpm": 0.0,
            "duration_sec": 0.0,
            "beats_sec": [],
            "reason": "audio_file_missing",
        }
    try:
        import librosa  # type: ignore
        import numpy as np  # type: ignore
    except Exception as exc:
        return {
            "ok": False,
            "audio": str(audio_path),
            "tempo_bpm": 0.0,
            "duration_sec": 0.0,
            "beats_sec": [],
            "reason": f"librosa_unavailable:{type(exc).__name__}",
        }

    try:
        y, sr = librosa.load(str(audio_path), sr=22050, mono=True)
        if y is None or len(y) == 0:
            return {
                "ok": False,
                "audio": str(audio_path),
                "tempo_bpm": 0.0,
                "duration_sec": 0.0,
                "beats_sec": [],
                "reason": "empty_audio",
            }
        duration_sec = float(len(y) / float(sr))
        tempo, beat_frames = librosa.beat.beat_track(y=y, sr=sr)
        tempo_val = float(np.asarray(tempo).reshape(-1)[0]) if np.asarray(tempo).size else 0.0
        beat_times = librosa.frames_to_time(beat_frames, sr=sr)
        beats_sec = [round(float(t), 3) for t in beat_times if 0.0 <= float(t) <= duration_sec]
        return {
            "ok": True,
            "audio": str(audio_path),
            "tempo_bpm": round(tempo_val, 2),
            "duration_sec": round(duration_sec, 3),
            "beat_count": len(beats_sec),
            "beats_sec": beats_sec,
        }
    except Exception as exc:
        return {
            "ok": False,
            "audio": str(audio_path),
            "tempo_bpm": 0.0,
            "duration_sec": 0.0,
            "beats_sec": [],
            "reason": f"beat_extract_failed:{type(exc).__name__}:{str(exc)[:160]}",
        }


def main() -> int:
    ap = argparse.ArgumentParser(description="Extract optional BGM tempo & beat timestamps via librosa")
    ap.add_argument("--audio", required=True, help="Path to BGM audio file (e.g. .mp3 / .wav)")
    ap.add_argument("--out", default="", help="Optional path to write beats JSON")
    ap.add_argument("--strict", action="store_true", help="Exit non-zero on failure")
    args = ap.parse_args()

    payload = extract_bgm_beats(Path(args.audio))
    txt = json.dumps(payload, indent=2)
    if args.out:
        out_p = Path(args.out)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(txt + "\n", encoding="utf-8")
    print(txt)
    if args.strict and not payload.get("ok"):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
