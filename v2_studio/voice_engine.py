"""
V2 Voice & Sound Engine:
- Beat-by-beat Sarvam Bulbul v3 synthesis (zero NVIDIA Magpie word-eating, zero Edge IP block).
- Tight 55ms studio silence trimming & exact per-beat frame locking.
- Exact word-level captions built directly from original clean Roman Hinglish script (ZERO Whisper spelling corruption!).
- Procedural studio micro-SFX (sub-bass hook thump, soft transition whooshes, crisp stat pops) + broadcast -16 LUFS mix.
"""
from __future__ import annotations

import base64
import math
import os
import re
import shutil
import subprocess
import wave
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import httpx
import numpy as np

SAMPLE_RATE = 44100


def find_ffmpeg() -> str:
    for cand in (
        os.getenv("FFMPEG_BIN"),
        shutil.which("ffmpeg"),
        r"C:\ffmpeg\bin\ffmpeg.exe",
        r"C:\Program Files\ffmpeg\bin\ffmpeg.exe",
    ):
        if cand and Path(cand).is_file():
            return str(cand)
    return "ffmpeg"


def _wav_bytes_to_pcm44k(raw_wav: bytes, tmp_dir: Path, idx: int) -> np.ndarray:
    ff = find_ffmpeg()
    in_p = tmp_dir / f"raw_beat_{idx}.wav"
    in_p.write_bytes(raw_wav)
    res = subprocess.run(
        [ff, "-y", "-i", str(in_p), "-ar", str(SAMPLE_RATE), "-ac", "1", "-f", "s16le", "pipe:1"],
        capture_output=True,
    )
    in_p.unlink(missing_ok=True)
    if res.returncode != 0 or not res.stdout:
        raise RuntimeError(f"FFmpeg decode failed on beat {idx}: {res.stderr.decode(errors='ignore')[:180]}")
    return np.frombuffer(res.stdout, dtype=np.int16).astype(np.float32) / 32768.0


def _trim_silence(samples: np.ndarray, pad_ms: int = 55) -> np.ndarray:
    if samples.size < 400:
        return samples
    win = int(SAMPLE_RATE * 0.01)  # 10ms window
    n_win = samples.size // win
    if n_win < 3:
        return samples
    blocks = samples[: n_win * win].reshape(n_win, win)
    rms = np.sqrt(np.mean(blocks ** 2, axis=1))
    thresh = max(0.012, float(np.max(rms)) * 0.045)
    active = np.where(rms > thresh)[0]
    if active.size == 0:
        return samples
    pad = int(SAMPLE_RATE * (pad_ms / 1000.0))
    start = max(0, int(active[0] * win) - pad)
    end = min(samples.size, int((active[-1] + 1) * win) + pad)
    return samples[start:end]


def _write_wav(path: Path, samples: np.ndarray) -> None:
    clipped = np.clip(samples, -0.99, 0.99)
    pcm = (clipped * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(pcm.tobytes())


def _build_beat_captions(caption_text: str, start_sec: float, end_sec: float, fps: int = 30) -> List[Dict[str, Any]]:
    """Split clean Roman Hinglish beat text into crisp 3-word chunks timed smoothly across the exact beat duration."""
    clean = re.sub(r"[-\u2013\u2014/]+", " ", str(caption_text or "")).strip()
    tokens = [t.strip(".,!?;:\"'()[]{}") for t in clean.split() if t.strip(".,!?;:\"'()[]{}")]
    if not tokens:
        return []

    dur = max(0.35, end_sec - start_sec)
    # Weight each word by phonetic length so short words ('ka', 'ki') move briskly and long words hold naturally
    weights = [max(2.2, len(t) * 0.85 + 1.2) for t in tokens]
    total_w = sum(weights)

    word_spans = []
    cur_t = start_sec
    for tok, w in zip(tokens, weights):
        w_dur = dur * (w / total_w)
        word_spans.append({
            "text": tok,
            "startFrame": int(round(cur_t * fps)),
            "endFrame": max(int(round(cur_t * fps)) + 2, int(round((cur_t + w_dur) * fps))),
        })
        cur_t += w_dur

    # Group into 3-word pills (or 4 if only 1 orphan word remains at the end)
    segments: List[Dict[str, Any]] = []
    i = 0
    n = len(word_spans)
    while i < n:
        rem = n - i
        take = 4 if rem == 4 else (2 if rem == 2 else min(3, rem))
        if rem - take == 1:
            take = max(2, take - 1)
        grp = word_spans[i : i + take]
        segments.append({
            "startFrame": grp[0]["startFrame"],
            "endFrame": grp[-1]["endFrame"],
            "words": grp,
        })
        i += take

    # Ensure zero gap between consecutive pills inside a beat
    for k in range(len(segments) - 1):
        segments[k]["endFrame"] = segments[k + 1]["startFrame"]
    if segments:
        segments[-1]["endFrame"] = max(segments[-1]["endFrame"], int(round(end_sec * fps)))
    return segments


def _generate_sfx_and_bed(
    total_samples: int,
    beats_timing: List[Dict[str, Any]],
    voice_samples: Optional[np.ndarray] = None,
) -> np.ndarray:
    """
    Studio-grade procedural 110 BPM Documentary BGM + Auto Voice-Ducking + Archetype-Synced Micro-SFX:
    - Rhythmic muted sub-kick + crisp documentary clockwork tick + warm dark minor chord progression (Cm -> Ab -> Eb -> G).
    - Dynamic sidechain/voice-ducking so BGM swells in pauses and sits cleanly under speech.
    - Exact frame-synced SFX: Hook boom, Proof paper+highlighter swipe, Map sonar ping, Stat digital tick, Split thud, Climax riser.
    """
    bgm = np.zeros(total_samples, dtype=np.float32)
    sfx = np.zeros(total_samples, dtype=np.float32)
    rng = np.random.default_rng(77)
    sr = float(SAMPLE_RATE)
    t_all = np.arange(total_samples, dtype=np.float32) / sr
    dur_total = total_samples / sr

    def _add(buf: np.ndarray, start_s: float, sig: np.ndarray, gain: float):
        idx = int(round(start_s * SAMPLE_RATE))
        if idx >= total_samples or idx < 0:
            return
        end = min(total_samples, idx + sig.size)
        buf[idx:end] += sig[: end - idx] * gain

    # --- A. 110 BPM Rhythmic Documentary Bed ---
    bpm = 110.0
    beat_s = 60.0 / bpm
    step_s = beat_s / 2.0  # 8th-note grid

    # 1. Warm Minor Chord Progression (Cm -> Ab -> Eb -> G, changes every 4 beats)
    chords = [
        (65.41, 130.81, 155.56, 196.00),  # Cm
        (51.91, 103.83, 130.81, 155.56),  # Ab
        (77.78, 155.56, 196.00, 233.08),  # Eb
        (49.00, 98.00, 123.47, 146.83),   # G
    ]
    bar_s = beat_s * 4.0
    n_bars = int(math.ceil(dur_total / bar_s))
    for bi in range(n_bars):
        b_start = bi * bar_s
        b_len = min(bar_s + 0.08, dur_total - b_start)
        if b_len <= 0.05:
            break
        n_s = int(b_len * SAMPLE_RATE)
        tb = np.arange(n_s, dtype=np.float32) / sr
        f0, f1, f2, f3 = chords[bi % len(chords)]
        pad = (
            0.46 * np.sin(2 * np.pi * f0 * tb)
            + 0.24 * np.sin(2 * np.pi * f1 * tb)
            + 0.16 * np.sin(2 * np.pi * f2 * tb)
            + 0.14 * np.sin(2 * np.pi * f3 * tb)
        )
        # Smooth crossfade envelope per bar
        env = np.minimum(1.0, tb / 0.14) * np.minimum(1.0, np.maximum(0.0, (b_len - tb) / 0.14))
        _add(bgm, b_start, (pad * env).astype(np.float32), 0.11)

    # 2. Muted Deep Documentary Sub-Kick + Subtle Clockwork 8th-Note Pulse
    t_kick = np.linspace(0, 0.22, int(SAMPLE_RATE * 0.22), endpoint=False, dtype=np.float32)
    k_freq = 108.0 * np.exp(-t_kick * 16.0) + 42.0
    kick_sig = np.sin(2 * np.pi * np.cumsum(k_freq) / sr) * np.exp(-t_kick * 11.5)

    t_tick = np.linspace(0, 0.032, int(SAMPLE_RATE * 0.032), endpoint=False, dtype=np.float32)
    tick_noise = rng.normal(0, 1, t_tick.size).astype(np.float32)
    # High-pass feel via first-difference for crisp subtle hi-hat/tick
    tick_hp = np.diff(tick_noise, prepend=0.0)
    tick_sig = tick_hp * np.exp(-t_tick * 95.0)

    t_bass_pluck = np.linspace(0, 0.18, int(SAMPLE_RATE * 0.18), endpoint=False, dtype=np.float32)
    n_steps = int(dur_total / step_s)
    for st in range(n_steps):
        st_t = st * step_s
        step_in_bar = st % 8
        bar_idx = (st // 8) % len(chords)
        root_f = chords[bar_idx][0]
        if step_in_bar in (0, 4):
            _add(bgm, st_t, kick_sig, 0.17)
        if step_in_bar in (0, 3, 6):
            # Subtle warm documentary bass pulse
            bp = np.sin(2 * np.pi * (root_f * 2.0) * t_bass_pluck) * np.exp(-t_bass_pluck * 13.0)
            _add(bgm, st_t, bp.astype(np.float32), 0.075)
        if step_in_bar % 2 == 1:
            _add(bgm, st_t, tick_sig, 0.035)
        else:
            _add(bgm, st_t, tick_sig, 0.018)

    # Fade in & out of BGM bed
    fade_in = np.minimum(1.0, t_all / 0.5)
    fade_out = np.minimum(1.0, np.maximum(0.0, (t_all[-1] - t_all) / 0.9))
    bgm *= (fade_in * fade_out).astype(np.float32)

    # Dynamic Voice-Ducking Envelope (BGM stays crisp ~0.48x under speech, swells to ~0.95x in beat pauses!)
    if voice_samples is not None and voice_samples.size == total_samples:
        win = int(SAMPLE_RATE * 0.04)  # 40ms envelope window
        n_w = total_samples // win
        if n_w > 2:
            v_rms = np.sqrt(np.mean(voice_samples[: n_w * win].reshape(n_w, win) ** 2, axis=1))
            # Smooth attack/release moving average
            sm = np.convolve(v_rms, np.ones(6, dtype=np.float32) / 6.0, mode="same")
            speaking = np.clip(sm / 0.045, 0.0, 1.0)
            duck_w = 0.92 - 0.44 * speaking  # 0.92 in pauses, 0.48 during speech
            duck_full = np.repeat(duck_w, win)
            if duck_full.size < total_samples:
                duck_full = np.pad(duck_full, (0, total_samples - duck_full.size), constant_values=0.55)
            bgm *= duck_full[:total_samples].astype(np.float32)

    # --- B. Archetype-Synced Studio Micro-SFX ---
    # 1. Frame 0 Hook Sub-Bass Impact Boom
    t_thump = np.linspace(0, 0.42, int(SAMPLE_RATE * 0.42), endpoint=False, dtype=np.float32)
    f_sw = 135.0 * np.exp(-t_thump * 9.0) + 38.0
    thump = np.sin(2 * np.pi * np.cumsum(f_sw) / sr) * np.exp(-t_thump * 6.8)
    _add(sfx, 0.0, thump, 0.44)

    # 2. Silky Air Whoosh (Scene transitions)
    t_wh = np.linspace(0, 0.24, int(SAMPLE_RATE * 0.24), endpoint=False, dtype=np.float32)
    wh_noise = rng.normal(0, 1, t_wh.size).astype(np.float32)
    whoosh = np.convolve(wh_noise, np.ones(16, dtype=np.float32) / 16.0, mode="same") * (np.sin(np.pi * t_wh / 0.24) ** 2)

    # 3. Stat Card Crisp Digital Pop + Counter Tick
    t_pop = np.linspace(0, 0.12, int(SAMPLE_RATE * 0.12), endpoint=False, dtype=np.float32)
    pop_sig = np.sin(2 * np.pi * (540.0 + 420.0 * np.exp(-t_pop * 26.0)) * t_pop) * np.exp(-t_pop * 24.0)

    # 4. Proof Card Paper Slide + Marker Highlighter Brush Sweep
    t_mk = np.linspace(0, 0.34, int(SAMPLE_RATE * 0.34), endpoint=False, dtype=np.float32)
    mk_noise = rng.normal(0, 1, t_mk.size).astype(np.float32)
    mk_band = np.convolve(np.diff(mk_noise, prepend=0.0), np.ones(8, dtype=np.float32) / 8.0, mode="same")
    marker_sig = mk_band * (np.sin(np.pi * t_mk / 0.34) ** 1.5)

    # 5. Map Zoom Tactical Radar Sonar Ping
    t_rad = np.linspace(0, 0.45, int(SAMPLE_RATE * 0.45), endpoint=False, dtype=np.float32)
    radar_sig = (
        0.7 * np.sin(2 * np.pi * 1046.5 * t_rad)
        + 0.3 * np.sin(2 * np.pi * 1567.98 * t_rad)
    ) * np.exp(-t_rad * 7.5)

    # 6. Pre-Climax Tension Riser (0.7s swell right before final beat)
    t_ris = np.linspace(0, 0.70, int(SAMPLE_RATE * 0.70), endpoint=False, dtype=np.float32)
    ris_noise = rng.normal(0, 1, t_ris.size).astype(np.float32)
    ris_tone = np.sin(2 * np.pi * np.cumsum(180.0 + 520.0 * (t_ris / 0.70) ** 2) / sr)
    riser_sig = (0.35 * np.convolve(ris_noise, np.ones(12, dtype=np.float32) / 12.0, mode="same") + 0.65 * ris_tone) * ((t_ris / 0.70) ** 2.2)

    for idx, bt in enumerate(beats_timing):
        if idx == 0:
            continue
        t0 = float(bt["start_sec"])
        arch = str(bt.get("archetype") or "")
        if arch == "proof_card":
            _add(sfx, max(0.0, t0 - 0.04), whoosh, 0.14)
            _add(sfx, t0 + 0.24, marker_sig, 0.22)  # Synced with highlighter sweep!
        elif arch == "map_zoom":
            _add(sfx, t0 + 0.04, radar_sig, 0.20)
        elif arch == "stat_card":
            _add(sfx, t0, pop_sig, 0.26)
            _add(sfx, t0 + 0.10, tick_sig, 0.16)
        elif arch in ("split_compare", "brand_collage"):
            _add(sfx, t0, thump, 0.28)
            _add(sfx, max(0.0, t0 - 0.05), whoosh, 0.18)
        elif idx == len(beats_timing) - 1:
            _add(sfx, max(0.0, t0 - 0.68), riser_sig, 0.14)
            _add(sfx, t0, thump, 0.30)
        elif idx % 2 == 0:
            _add(sfx, max(0.0, t0 - 0.06), whoosh, 0.15)

    return np.clip(bgm + sfx, -0.95, 0.95).astype(np.float32)


import time as _tts_time

_SARVAM_TTS_OUT_OF_CREDITS = False
_GEMINI_TTS_MODELS = (
    "gemini-3.8-flash-tts",
    "gemini-3.8-flash-lite-tts",
    "gemini-3.1-flash-tts-preview",
    "gemini-2.5-flash-preview-tts",
)
_SPEAKER_TO_GEMINI_VOICE = {
    "shubh": "Charon",
    "aditya": "Fenrir",
    "rahul": "Puck",
    "ritu": "Kore",
    "priya": "Aoede",
}


def _audio_bytes_to_pcm44k(raw_bytes: bytes, mime: str, tmp_dir: Path, idx: int, atempo: float = 1.0) -> np.ndarray:
    ff = find_ffmpeg()
    m_low = str(mime or "").lower()
    is_raw_pcm = ("l16" in m_low) or ("pcm" in m_low and "wav" not in m_low)
    ext = ".pcm" if is_raw_pcm else (".mp3" if "mpeg" in m_low or "mp3" in m_low else ".wav")
    in_p = tmp_dir / f"raw_beat_{idx}{ext}"
    in_p.write_bytes(raw_bytes)

    cmd = [ff, "-y"]
    if is_raw_pcm:
        rm = re.search(r"rate=(\d+)", m_low)
        in_rate = rm.group(1) if rm else "24000"
        cmd += ["-f", "s16le", "-ar", in_rate, "-ac", "1"]
    cmd += ["-i", str(in_p)]
    if 1.01 <= atempo <= 1.5:
        cmd += ["-af", f"atempo={atempo:.2f}"]
    cmd += ["-ar", str(SAMPLE_RATE), "-ac", "1", "-f", "s16le", "pipe:1"]

    res = subprocess.run(cmd, capture_output=True)
    in_p.unlink(missing_ok=True)
    if res.returncode != 0 or not res.stdout:
        raise RuntimeError(f"FFmpeg decode failed on beat {idx}: {res.stderr.decode(errors='ignore')[:180]}")
    return np.frombuffer(res.stdout, dtype=np.int16).astype(np.float32) / 32768.0


def _synthesize_beat_gemini_tts(client: httpx.Client, tts_text: str, g_key: str, speaker: str) -> Tuple[bytes, str, str]:
    voice_name = _SPEAKER_TO_GEMINI_VOICE.get(str(speaker or "").lower(), "Charon")
    errors: List[str] = []
    for model in _GEMINI_TTS_MODELS:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={g_key}"
        payload = {
            "contents": [{"parts": [{"text": tts_text[:480]}]}],
            "generationConfig": {
                "responseModalities": ["AUDIO"],
                "speechConfig": {
                    "voiceConfig": {
                        "prebuiltVoiceConfig": {"voiceName": voice_name}
                    }
                },
            },
        }
        for attempt in range(2):
            try:
                r = client.post(url, json=payload)
                if r.status_code == 200:
                    parts = (((r.json().get("candidates") or [{}])[0].get("content") or {}).get("parts") or [])
                    inl = next((p.get("inlineData") for p in parts if p.get("inlineData")), None)
                    if inl and inl.get("data"):
                        raw = base64.b64decode(inl["data"])
                        if len(raw) > 1000:
                            return raw, str(inl.get("mimeType") or "audio/wav"), model
                    errors.append(f"{model}:empty_audio")
                    break
                elif r.status_code in (429, 500, 502, 503, 504):
                    errors.append(f"{model}:HTTP_{r.status_code}")
                    _tts_time.sleep(1.8 * (attempt + 1))
                else:
                    errors.append(f"{model}:HTTP_{r.status_code}")
                    break
            except Exception as exc:
                errors.append(f"{model}:{str(exc)[:40]}")
                _tts_time.sleep(1.0)
    raise RuntimeError("Gemini TTS failed: " + " | ".join(errors[:6]))


def synthesize_v2_audio(
    script_plan: Dict[str, Any],
    work_dir: Path,
    fps: int = 30,
    speaker: str = "shubh",
    pace: float = 1.12,
) -> Dict[str, Any]:
    global _SARVAM_TTS_OUT_OF_CREDITS
    api_key = (os.getenv("SARVAM_API_KEY") or "").strip()
    g_key = (os.getenv("GEMINI_API_KEY") or "").strip()
    if not api_key and not g_key:
        raise RuntimeError("Both SARVAM_API_KEY and GEMINI_API_KEY are missing for TTS")
    tts_provider_label = "Sarvam Bulbul v3"

    work_dir.mkdir(parents=True, exist_ok=True)
    beats = script_plan["beats"]
    endpoint = "https://api.sarvam.ai/text-to-speech"

    beat_audio_parts: List[np.ndarray] = []
    beat_timings: List[Dict[str, Any]] = []
    all_captions: List[Dict[str, Any]] = []
    gap_samples = int(SAMPLE_RATE * 0.07)  # 70ms tight creator cut between beats
    cursor_sec = 0.0

    with httpx.Client(timeout=httpx.Timeout(40.0, connect=10.0)) as client:
        for idx, b in enumerate(beats):
            tts_text = str(b.get("tts_devanagari") or b.get("caption_text") or "").strip()
            if not tts_text.endswith(("।", "?", "!", ".")):
                tts_text += "।"

            pcm = None
            if api_key and not _SARVAM_TTS_OUT_OF_CREDITS:
                payload = {
                    "inputs": [tts_text[:480]],
                    "target_language_code": "hi-IN",
                    "speaker": speaker,
                    "model": "bulbul:v3",
                    "pace": pace,
                }
                resp = client.post(
                    endpoint,
                    headers={"api-subscription-key": api_key, "Content-Type": "application/json"},
                    json=payload,
                )
                if resp.status_code == 200:
                    dj = resp.json()
                    audios = dj.get("audios") or ([dj["audio"]] if dj.get("audio") else [])
                    if audios:
                        pcm = _wav_bytes_to_pcm44k(base64.b64decode(audios[0]), work_dir, idx + 1)
                elif resp.status_code == 402:
                    _SARVAM_TTS_OUT_OF_CREDITS = True
                    print("[V2-Voice] Sarvam HTTP 402 (no credits) -> switching to free Gemini Neural TTS!")
                elif not g_key:
                    raise RuntimeError(f"Sarvam Bulbul v3 HTTP {resp.status_code} on beat {idx + 1}: {resp.text[:220]}")

            if pcm is None:
                if not g_key:
                    raise RuntimeError(f"TTS failed on beat {idx + 1} (no GEMINI_API_KEY fallback)")
                raw_g, mime_g, g_mod = _synthesize_beat_gemini_tts(client, tts_text, g_key, speaker)
                tts_provider_label = f"Gemini TTS ({g_mod})"
                gem_tempo = min(1.12, max(1.0, float(pace) * 0.96))
                pcm = _audio_bytes_to_pcm44k(raw_g, mime_g, work_dir, idx + 1, atempo=gem_tempo)
            pcm = _trim_silence(pcm, pad_ms=50)
            beat_dur = pcm.size / float(SAMPLE_RATE)

            start_sec = cursor_sec
            end_sec = start_sec + beat_dur
            start_f = int(round(start_sec * fps))
            end_f = max(start_f + 12, int(round(end_sec * fps)))

            beat_audio_parts.append(pcm)
            if idx < len(beats) - 1:
                beat_audio_parts.append(np.zeros(gap_samples, dtype=np.float32))
                cursor_sec = end_sec + (gap_samples / float(SAMPLE_RATE))
            else:
                # 0.45s clean breathing tail at the very end
                tail = np.zeros(int(SAMPLE_RATE * 0.45), dtype=np.float32)
                beat_audio_parts.append(tail)
                cursor_sec = end_sec + 0.45

            beat_timings.append({
                "beat_id": b["beat_id"],
                "archetype": b["archetype"],
                "start_sec": round(start_sec, 3),
                "end_sec": round(end_sec, 3),
                "start_frame": start_f,
                "end_frame": end_f,
                "duration_frames": max(12, end_f - start_f),
            })
            all_captions.extend(_build_beat_captions(b["caption_text"], start_sec, end_sec, fps=fps))

    # Stitch voiceover & enforce hard <=54s Shorts pacing clamp (scales audio + beat/caption frames proportionally!)
    voice_raw = np.concatenate(beat_audio_parts)
    total_dur = voice_raw.size / float(SAMPLE_RATE)
    HARD_MAX_SHORT_SEC = 54.0
    speed_scale = 1.0
    if total_dur > HARD_MAX_SHORT_SEC:
        speed_scale = min(1.22, total_dur / 52.0)
        tmp_slow = work_dir / "v2_pre_clamp.wav"
        _write_wav(tmp_slow, voice_raw)
        ff_c = find_ffmpeg()
        r_sp = subprocess.run(
            [ff_c, "-y", "-i", str(tmp_slow), "-af", f"atempo={speed_scale:.5f}", "-ar", str(SAMPLE_RATE), "-ac", "1", "-f", "s16le", "pipe:1"],
            capture_output=True,
        )
        tmp_slow.unlink(missing_ok=True)
        if r_sp.returncode == 0 and r_sp.stdout:
            voice_raw = np.frombuffer(r_sp.stdout, dtype=np.int16).astype(np.float32) / 32768.0
            total_dur = voice_raw.size / float(SAMPLE_RATE)
            inv = 1.0 / speed_scale
            for bt in beat_timings:
                bt["start_sec"] = round(bt["start_sec"] * inv, 3)
                bt["end_sec"] = round(bt["end_sec"] * inv, 3)
                bt["start_frame"] = int(round(bt["start_sec"] * fps))
                bt["end_frame"] = max(bt["start_frame"] + 10, int(round(bt["end_sec"] * fps)))
            for seg in all_captions:
                seg["startFrame"] = int(round(seg["startFrame"] * inv))
                seg["endFrame"] = max(seg["startFrame"] + 4, int(round(seg["endFrame"] * inv)))
                for wd in seg["words"]:
                    wd["startFrame"] = int(round(wd["startFrame"] * inv))
                    wd["endFrame"] = max(wd["startFrame"] + 2, int(round(wd["endFrame"] * inv)))
            print(f"[V2-Voice] Applied crisp Shorts pacing clamp ({speed_scale:.3f}x -> {total_dur:.2f}s)")
    total_frames = int(math.ceil(total_dur * fps))

    # Align beat frames continuously with zero dark gaps between beats
    for i in range(len(beat_timings) - 1):
        beat_timings[i]["end_frame"] = beat_timings[i + 1]["start_frame"]
        beat_timings[i]["duration_frames"] = max(12, beat_timings[i]["end_frame"] - beat_timings[i]["start_frame"])
    if beat_timings:
        beat_timings[-1]["end_frame"] = total_frames
        beat_timings[-1]["duration_frames"] = max(12, total_frames - beat_timings[-1]["start_frame"])

    voice_raw_path = work_dir / "v2_voice_raw.wav"
    voice_norm_path = work_dir / "v2_voice_norm.wav"
    sfx_path = work_dir / "v2_sfx_bed.wav"
    master_mix_path = work_dir / "v2_master_mix.wav"

    _write_wav(voice_raw_path, voice_raw)
    sfx_bed = _generate_sfx_and_bed(voice_raw.size, beat_timings, voice_samples=voice_raw)
    _write_wav(sfx_path, sfx_bed)

    ff = find_ffmpeg()
    # Normalize voice to -16 LUFS first, then cleanly mix with SFX/ambient bed
    subprocess.run(
        [
            ff, "-y", "-i", str(voice_raw_path),
            "-af", "highpass=f=75,acompressor=threshold=-18dB:ratio=2.5:attack=8:release=120,loudnorm=I=-16:TP=-1.5:LRA=9",
            "-ar", str(SAMPLE_RATE), "-ac", "1", "-c:a", "pcm_s16le", str(voice_norm_path),
        ],
        capture_output=True,
        check=True,
    )
    subprocess.run(
        [
            ff, "-y",
            "-i", str(voice_norm_path),
            "-i", str(sfx_path),
            "-filter_complex", "[0:a]volume=1.0[v];[1:a]volume=0.85[s];[v][s]amix=inputs=2:duration=first:dropout_transition=0:normalize=0,alimiter=limit=0.95[out]",
            "-map", "[out]",
            "-ar", str(SAMPLE_RATE), "-ac", "2", "-c:a", "pcm_s16le", str(master_mix_path),
        ],
        capture_output=True,
        check=True,
    )

    print(f"[V2-Voice] Synthesized {len(beats)} beats via {tts_provider_label} ({total_dur:.2f}s, {total_frames} frames, {len(all_captions)} caption pills)")
    return {
        "master_audio_path": str(master_mix_path),
        "voice_only_path": str(voice_norm_path),
        "duration_sec": round(total_dur, 3),
        "total_frames": total_frames,
        "beat_timings": beat_timings,
        "captions": all_captions,
        "tts_provider": tts_provider_label,
        "sarvam_fallback_triggered": bool(_SARVAM_TTS_OUT_OF_CREDITS),
    }
