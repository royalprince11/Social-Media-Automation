"""
V3 Studio Voice Engine — Clean wrapper over the proven 1-Shot Gemini Neural TTS
with automatic Devanagari pronunciation lock and crisp ASCII digit captions.
"""
import inspect
import json
import re
from pathlib import Path
from typing import Dict

from .config import load_env_file


def _sanitize_v3_captions(captions: list) -> list:
    for c in captions or []:
        t = str(c.get("text") or "")
        t = re.sub(r"\b([A-Za-z]{2})\1([a-z]{3,})\b", r"\1\2", t, flags=re.I)
        c["text"] = t.strip()
    return captions


def synthesize_v3_voice(script_plan: Dict, out_dir: Path, speaker: str = "aditya") -> Dict:
    """Generate 1-shot studio neural voiceover + exact frame-synced captions into `out_dir`."""
    load_env_file()
    out_dir.mkdir(parents=True, exist_ok=True)

    from v2_studio.voice_engine import synthesize_v2_voice

    sig = inspect.signature(synthesize_v2_voice)
    kwargs = {}
    if "speaker" in sig.parameters:
        kwargs["speaker"] = speaker
    if "style" in sig.parameters:
        kwargs["style"] = "aevy_doc"

    # Adapt v3 beats cleanly without mutating the source plan
    adapted = {
        "title": script_plan.get("title", ""),
        "topic": script_plan.get("topic", ""),
        "beats": [
            {
                "beat_id": b["beat_id"],
                "caption_text": b["caption_text"],
                "tts_devanagari": b["tts_devanagari"],
                "role": b.get("role", "body"),
            }
            for b in (script_plan.get("beats") or [])
        ],
    }

    info = synthesize_v2_voice(adapted, out_dir, **kwargs)
    if isinstance(info, dict) and "captions" in info:
        info["captions"] = _sanitize_v3_captions(info["captions"])

    summary = {
        "provider": info.get("provider", "gemini_1shot") if isinstance(info, dict) else "unknown",
        "duration_sec": round(float(info.get("duration_sec") or info.get("total_sec") or 0.0), 2) if isinstance(info, dict) else 0.0,
        "total_frames": int(info.get("total_frames") or 0) if isinstance(info, dict) else 0,
        "caption_count": len(info.get("captions") or []) if isinstance(info, dict) else 0,
        "audio_path": str(info.get("audio_path") or info.get("mixed_audio") or info.get("voice_path") or "") if isinstance(info, dict) else "",
    }
    (out_dir / "voice_meta.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary
