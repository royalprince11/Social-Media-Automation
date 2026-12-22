"""Zero-Cost Gemini TTS Voice Picker — Generates short Hindi test clips for comparison.

Strictly honors `gemini-3.8-flash-tts` constraints:
  - NO `systemInstruction`
  - NO English direction/style instructions inside `contents` text
"""
from __future__ import annotations

import base64
import sys
import wave
from pathlib import Path
from typing import List

import httpx

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from boardroom_engine.brains import load_env
from v2_studio.gemini_keys import get_gemini_keys
from v2_studio.voice_engine import (
    SAMPLE_RATE,
    _GEMINI_TTS_MODELS,
    _audio_bytes_to_pcm44k,
    _write_wav,
    normalize_tts_hindi,
)

TEST_VOICES: List[str] = ["Fenrir", "Puck", "Orus", "Aoede", "Charon"]
SAMPLE_LINE_HI = "सोचिए... एक ही रात में RBI ने 5.25% पर पूरा खेल पलट दिया — और किसी को भनक तक नहीं लगी!"
OUT_DIR = ROOT_DIR / "scratch" / "_voice_pick"


def _wav_duration_sec(wav_path: Path) -> float:
    with wave.open(str(wav_path), "rb") as wf:
        return wf.getnframes() / float(max(1, wf.getframerate()))


def main() -> int:
    env = load_env()
    import os
    for k, v in env.items():
        if v and k not in os.environ:
            os.environ[k] = v

    keys = get_gemini_keys("tts")
    if not keys:
        print("[VOICE-PICK ERROR] No GEMINI_API_KEY / GEMINI_API_KEYS found in .env.")
        return 1

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    spoken_text = normalize_tts_hindi(SAMPLE_LINE_HI)
    print(f"[VOICE-PICK] Spoken input (TTS-normalized Hindi only): {spoken_text}", flush=True)

    saved_count = 0
    with httpx.Client(timeout=httpx.Timeout(45.0, connect=10.0)) as client:
        for voice in TEST_VOICES:
            out_wav = OUT_DIR / f"{voice}.wav"
            saved = False
            last_err = ""
            for k_idx, g_key in enumerate(keys, 1):
                for model in _GEMINI_TTS_MODELS:
                    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={g_key}"
                    payload = {
                        "contents": [{"parts": [{"text": spoken_text}]}],
                        "generationConfig": {
                            "responseModalities": ["AUDIO"],
                            "speechConfig": {
                                "voiceConfig": {
                                    "prebuiltVoiceConfig": {"voiceName": voice}
                                }
                            },
                        },
                    }
                    try:
                        r = client.post(url, json=payload)
                        if r.status_code == 200:
                            parts = (((r.json().get("candidates") or [{}])[0].get("content") or {}).get("parts") or [])
                            inl = next((p.get("inlineData") for p in parts if p.get("inlineData")), None)
                            if inl and inl.get("data"):
                                raw = base64.b64decode(inl["data"])
                                mime = str(inl.get("mimeType") or "audio/wav")
                                pcm = _audio_bytes_to_pcm44k(raw, mime, OUT_DIR, hash(voice) & 0xFFFF, atempo=1.0)
                                _write_wav(out_wav, pcm)
                                dur = _wav_duration_sec(out_wav)
                                print(f"  [OK  ] {voice:8s} -> {out_wav} | {dur:.2f}s | {out_wav.stat().st_size} bytes | {model}#k{k_idx}", flush=True)
                                saved = True
                                saved_count += 1
                                break
                            last_err = f"{model}:empty_audio"
                        elif r.status_code == 400:
                            last_err = f"{model}:HTTP_400 ({r.text[:120]})"
                            # Unsupported voice or bad request: skip remaining models for this voice on this key
                            break
                        elif r.status_code == 429:
                            last_err = f"{model}:HTTP_429"
                            continue
                        else:
                            last_err = f"{model}:HTTP_{r.status_code} ({r.text[:100]})"
                    except Exception as exc:
                        last_err = f"{model}:{type(exc).__name__}: {str(exc)[:80]}"
                if saved:
                    break
            if not saved:
                print(f"  [SKIP] {voice:8s} -> rejected/unavailable ({last_err})", flush=True)

    print(f"[VOICE-PICK] Saved {saved_count}/{len(TEST_VOICES)} clips in {OUT_DIR}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
