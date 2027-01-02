"""v16 Cinema Two-Pass FFmpeg Audio Mixer & Deterministic SFX Binder.

Targets (ITU-R BS.1770 / EBU R128 `loudnorm`):
- Narrator voiceover: -14 LUFS
- Soundbites / real clips: -15 LUFS
- Reaction memes: -16 LUFS
- SFX accents: -18 LUFS
- BGM under voice: -28 LUFS (swells to -18 LUFS during visual-only breaks)

Includes:
- `150ms` narrator crossfade mute/duck during soundbite or meme windows
- Deterministic SFX bindings resolved from `assets/sfx_v7/` (fail-soft if files are absent)
- Pure command builders for unit testing without running ffmpeg.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

ROOT_DIR = Path(__file__).resolve().parent.parent
DEFAULT_SFX_DIR = ROOT_DIR / "assets" / "sfx_v7"
DEFAULT_BGM_DIR = ROOT_DIR / "assets" / "bgm" / "generated_v2"
STUDIO_BGM_DIR = ROOT_DIR / "assets" / "bgm" / "studio_kit"

# Dark / cinematic / suspense / tech-thriller BGM selection (NO soft lofi/elevator tracks for format_b / format_c_tech)
CINEMATIC_BGM_CANDIDATES: Dict[str, Tuple[Path, ...]] = {
    "format_c_tech": (
        DEFAULT_BGM_DIR / "tech_futuristic.mp3",
        DEFAULT_BGM_DIR / "dark_tension_v7.mp3",
        STUDIO_BGM_DIR / "tense_doc.mp3",
    ),
    "format_b": (
        DEFAULT_BGM_DIR / "investigative_tension.mp3",
        DEFAULT_BGM_DIR / "dark_tension_v7.mp3",
        DEFAULT_BGM_DIR / "epic_editorial.mp3",
        STUDIO_BGM_DIR / "tense_doc.mp3",
    ),
    "format_a": (
        DEFAULT_BGM_DIR / "epic_editorial.mp3",
        DEFAULT_BGM_DIR / "sports_hype.mp3",
        DEFAULT_BGM_DIR / "dark_tension_v7.mp3",
        STUDIO_BGM_DIR / "tech_pulse.mp3",
    ),
}


def select_bgm_track(format_id: str = "format_a", niche: str = "") -> Optional[Path]:
    """Select an existing cinematic/suspense/tech-thriller BGM track (never soft lofi for format_b/format_c_tech)."""
    fmt = str(format_id or "format_a").strip().lower()
    n_low = str(niche or "").strip().lower()
    if fmt == "format_a" and any(k in n_low for k in ("cricket", "sport")):
        cands = (DEFAULT_BGM_DIR / "sports_hype.mp3",) + CINEMATIC_BGM_CANDIDATES["format_a"]
    elif fmt == "format_a" and any(k in n_low for k in ("crime", "mystery", "breaking")):
        cands = (DEFAULT_BGM_DIR / "dark_tension_v7.mp3", DEFAULT_BGM_DIR / "investigative_tension.mp3")
    else:
        cands = CINEMATIC_BGM_CANDIDATES.get(fmt, CINEMATIC_BGM_CANDIDATES["format_a"])
    for p in cands:
        if p.is_file():
            return p
    return None

LUFS_TARGETS: Dict[str, float] = {
    "narrator": -14.0,
    "soundbite": -15.0,
    "meme": -16.0,
    "sfx": -18.0,
    "bgm_ducked": -28.0,
    "bgm_swell": -18.0,
}

# Deterministic logical SFX -> candidate filenames inside assets/sfx_v7/
SFX_CANDIDATES: Dict[str, Tuple[str, ...]] = {
    "whoosh": ("whoosh.wav", "whip_whoosh.wav"),
    "riser": ("riser.wav", "cinematic_riser.wav"),
    "boom_drop": ("boom_drop.wav", "sub_boom.wav"),
    "paper_rip": ("paper_rip.wav", "paper_flip.wav"),
    "marker_scratch": ("marker_scratch.wav", "marker.wav"),
    "radar_ping": ("radar_ping.wav", "ping.wav"),
}

NARRATOR_MUTE_XFADE_MS = 150


def _ffmpeg_bin() -> str:
    return shutil.which("ffmpeg") or "ffmpeg"


def resolve_sfx_path(sfx_key: str, sfx_dir: Optional[Path] = None) -> Optional[Path]:
    """Resolve a deterministic SFX asset path from `assets/sfx_v7/` (returns None if missing)."""
    key = str(sfx_key or "").strip().lower()
    if key not in SFX_CANDIDATES:
        return None
    base = Path(sfx_dir) if sfx_dir is not None else DEFAULT_SFX_DIR
    for fname in SFX_CANDIDATES[key]:
        cand = base / fname
        if cand.is_file():
            return cand
    return None


def bind_sfx_events(
    events: Sequence[Dict[str, Any]],
    *,
    sfx_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    """Bind requested SFX event keys deterministically; missing assets fail soft cleanly."""
    bound: List[Dict[str, Any]] = []
    missing: List[str] = []
    for ev in events:
        if not isinstance(ev, dict):
            continue
        k = str(ev.get("sfx") or ev.get("type") or "").strip().lower()
        t_sec = max(0.0, float(ev.get("at_sec") or 0.0))
        p = resolve_sfx_path(k, sfx_dir=sfx_dir)
        if p is not None:
            bound.append({
                "sfx": k,
                "path": str(p),
                "at_sec": round(t_sec, 3),
                "target_lufs": LUFS_TARGETS["sfx"],
            })
        elif k:
            missing.append(k)
    return {"bound": bound, "missing": list(dict.fromkeys(missing))}


def build_loudnorm_pass1_cmd(
    input_path: Path,
    target_lufs: float,
    *,
    true_peak: float = -1.5,
    lra: float = 11.0,
    ffmpeg_bin: str = "ffmpeg",
) -> List[str]:
    """Build pass-1 FFmpeg loudness measurement command (`print_format=json`)."""
    filt = f"loudnorm=I={target_lufs:.1f}:TP={true_peak:.1f}:LRA={lra:.1f}:print_format=json"
    return [ffmpeg_bin, "-hide_banner", "-y", "-i", str(input_path), "-af", filt, "-f", "null", "-"]


def build_loudnorm_pass2_cmd(
    input_path: Path,
    output_path: Path,
    target_lufs: float,
    measured: Dict[str, float],
    *,
    true_peak: float = -1.5,
    lra: float = 11.0,
    ffmpeg_bin: str = "ffmpeg",
) -> List[str]:
    """Build pass-2 FFmpeg linear loudness normalization command."""
    filt = (
        f"loudnorm=I={target_lufs:.1f}:TP={true_peak:.1f}:LRA={lra:.1f}"
        f":measured_I={measured.get('input_i', -20.0):.2f}"
        f":measured_TP={measured.get('input_tp', -2.0):.2f}"
        f":measured_LRA={measured.get('input_lra', 8.0):.2f}"
        f":measured_thresh={measured.get('input_thresh', -30.0):.2f}"
        f":offset={measured.get('target_offset', 0.0):.2f}"
        f":linear=true:print_format=summary"
    )
    return [ffmpeg_bin, "-hide_banner", "-y", "-i", str(input_path), "-af", filt, "-ar", "44100", str(output_path)]


def build_two_pass_loudnorm_cmds(
    input_path: Path,
    output_path: Path,
    stem: str,
    *,
    measured: Optional[Dict[str, float]] = None,
    ffmpeg_bin: str = "ffmpeg",
) -> Dict[str, Any]:
    """Return exact two-pass FFmpeg commands for a named stem (`narrator`, `soundbite`, `meme`, `sfx`, `bgm_ducked`, `bgm_swell`)."""
    stem_key = str(stem or "narrator").strip().lower()
    if stem_key not in LUFS_TARGETS:
        stem_key = "narrator"
    target = LUFS_TARGETS[stem_key]
    p1 = build_loudnorm_pass1_cmd(input_path, target, ffmpeg_bin=ffmpeg_bin)
    meas = measured or {
        "input_i": target - 2.0,
        "input_tp": -1.8,
        "input_lra": 7.5,
        "input_thresh": target - 12.0,
        "target_offset": 0.0,
    }
    p2 = build_loudnorm_pass2_cmd(input_path, output_path, target, meas, ffmpeg_bin=ffmpeg_bin)
    return {"stem": stem_key, "target_lufs": target, "pass1": p1, "pass2": p2}


def parse_loudnorm_json(stderr_text: str) -> Optional[Dict[str, float]]:
    """Extract FFmpeg pass-1 `loudnorm` JSON block from stderr."""
    m = re.search(r"\{\s*\"input_i\"[\s\S]*?\}", str(stderr_text or ""))
    if not m:
        return None
    try:
        raw = json.loads(m.group(0))
        return {
            "input_i": float(raw["input_i"]),
            "input_tp": float(raw["input_tp"]),
            "input_lra": float(raw["input_lra"]),
            "input_thresh": float(raw["input_thresh"]),
            "target_offset": float(raw["target_offset"]),
        }
    except Exception:
        return None


def build_narrator_mute_expr(
    windows: Sequence[Tuple[float, float]],
    *,
    fade_ms: int = NARRATOR_MUTE_XFADE_MS,
) -> str:
    """Build FFmpeg `volume` expression with smooth `150ms` crossfade mute during soundbites/memes."""
    if not windows:
        return "1"
    f_sec = max(0.02, float(fade_ms) / 1000.0)
    terms: List[str] = []
    for raw_s, raw_e in windows:
        s = max(0.0, float(raw_s))
        e = max(s + 0.05, float(raw_e))
        # Smooth ramp down over [s-f, s], silent [s, e], smooth ramp up over [e, e+f]
        s0 = max(0.0, s - f_sec)
        e1 = e + f_sec
        term = (
            f"if(between(t,{s:.3f},{e:.3f}),0,"
            f"if(between(t,{s0:.3f},{s:.3f}),1-(t-{s0:.3f})/{max(0.001, s - s0):.3f},"
            f"if(between(t,{e:.3f},{e1:.3f}),(t-{e:.3f})/{f_sec:.3f},1)))"
        )
        terms.append(term)
    return "*".join(terms) if len(terms) > 1 else terms[0]


def build_bgm_volume_expr(visual_only_windows: Sequence[Tuple[float, float]]) -> str:
    """BGM stays `-28 LUFS` under voice (gain=1.0 relative to -28 LUFS norm) and swells +10 dB (`-18 LUFS`) in visual-only breaks."""
    if not visual_only_windows:
        return "1.0"
    swell_gain = 10.0 ** ((LUFS_TARGETS["bgm_swell"] - LUFS_TARGETS["bgm_ducked"]) / 20.0)
    parts: List[str] = []
    for raw_s, raw_e in visual_only_windows:
        s = max(0.0, float(raw_s))
        e = max(s + 0.1, float(raw_e))
        parts.append(f"between(t,{s:.3f},{e:.3f})")
    cond = "+".join(parts)
    return f"if({cond},{swell_gain:.3f},1.000)"


def normalize_stem_two_pass(
    input_path: Path,
    output_path: Path,
    stem: str,
    *,
    timeout: int = 45,
) -> Dict[str, Any]:
    """Execute fail-soft two-pass FFmpeg loudnorm on one stem."""
    inp = Path(input_path)
    out = Path(output_path)
    if not inp.is_file():
        return {"ok": False, "stem": stem, "reason": "input_missing"}
    ff = shutil.which("ffmpeg")
    if not ff:
        return {"ok": False, "stem": stem, "reason": "ffmpeg_missing"}
    try:
        target = LUFS_TARGETS.get(stem, LUFS_TARGETS["narrator"])
        p1 = build_loudnorm_pass1_cmd(inp, target, ffmpeg_bin=ff)
        r1 = subprocess.run(p1, capture_output=True, text=True, timeout=timeout)
        meas = parse_loudnorm_json(r1.stderr)
        if not meas:
            return {"ok": False, "stem": stem, "reason": "pass1_parse_failed"}
        out.parent.mkdir(parents=True, exist_ok=True)
        p2 = build_loudnorm_pass2_cmd(inp, out, target, meas, ffmpeg_bin=ff)
        r2 = subprocess.run(p2, capture_output=True, text=True, timeout=timeout)
        if r2.returncode != 0 or not out.is_file():
            return {"ok": False, "stem": stem, "reason": f"pass2_rc_{r2.returncode}"}
        return {"ok": True, "stem": stem, "target_lufs": target, "path": str(out), "measured": meas}
    except Exception as exc:
        return {"ok": False, "stem": stem, "reason": f"ffmpeg_exc:{type(exc).__name__}"}


def mix_v16_audio(
    narrator_path: Path,
    output_path: Path,
    *,
    bgm_path: Optional[Path] = None,
    soundbites: Optional[Sequence[Dict[str, Any]]] = None,
    memes: Optional[Sequence[Dict[str, Any]]] = None,
    sfx_events: Optional[Sequence[Dict[str, Any]]] = None,
    visual_only_windows: Optional[Sequence[Tuple[float, float]]] = None,
    sfx_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    """Fail-soft multi-stem v16 audio mixer with 150ms narrator duck/mute & deterministic SFX binding."""
    ff = shutil.which("ffmpeg")
    sfx_res = bind_sfx_events(sfx_events or [], sfx_dir=sfx_dir)
    mute_windows: List[Tuple[float, float]] = []
    for item in list(soundbites or []) + list(memes or []):
        if isinstance(item, dict):
            s = float(item.get("start_sec") or 0.0)
            d = float(item.get("duration_sec") or 0.0)
            if d > 0.05:
                mute_windows.append((s, s + d))

    plan = {
        "lufs_targets": dict(LUFS_TARGETS),
        "narrator_mute_xfade_ms": NARRATOR_MUTE_XFADE_MS,
        "narrator_mute_expr": build_narrator_mute_expr(mute_windows),
        "bgm_volume_expr": build_bgm_volume_expr(visual_only_windows or []),
        "sfx_bound": sfx_res["bound"],
        "sfx_missing": sfx_res["missing"],
    }
    if not ff:
        return {"ok": False, "reason": "ffmpeg_missing", "plan": plan}
    np_ = Path(narrator_path)
    if not np_.is_file():
        return {"ok": False, "reason": "narrator_missing", "plan": plan}

    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    work_dir = out.parent / "_v16_audio_tmp"
    work_dir.mkdir(parents=True, exist_ok=True)
    try:
        narr_norm = work_dir / "narr_norm.wav"
        nr = normalize_stem_two_pass(np_, narr_norm, "narrator")
        active_narr = narr_norm if nr.get("ok") else np_

        inputs: List[str] = ["-i", str(active_narr)]
        filters: List[str] = [f"[0:a]volume='{plan['narrator_mute_expr']}':eval=frame[narr]"]
        mix_labels: List[str] = ["[narr]"]
        idx = 1

        if bgm_path is not None and Path(bgm_path).is_file():
            bgm_norm = work_dir / "bgm_norm.wav"
            br = normalize_stem_two_pass(Path(bgm_path), bgm_norm, "bgm_ducked")
            inputs.extend(["-i", str(bgm_norm if br.get("ok") else bgm_path)])
            filters.append(f"[{idx}:a]volume='{plan['bgm_volume_expr']}':eval=frame[bgm]")
            mix_labels.append("[bgm]")
            idx += 1

        for stem_kind, items in (("soundbite", soundbites or []), ("meme", memes or [])):
            for it in items:
                ip = Path(str(it.get("path") or "")) if isinstance(it, dict) else Path("")
                if not ip.is_file():
                    continue
                sn = work_dir / f"{stem_kind}_{idx}.wav"
                sr = normalize_stem_two_pass(ip, sn, stem_kind)
                delay_ms = int(round(max(0.0, float(it.get("start_sec") or 0.0)) * 1000))
                inputs.extend(["-i", str(sn if sr.get("ok") else ip)])
                filters.append(f"[{idx}:a]adelay={delay_ms}|{delay_ms}[s{idx}]")
                mix_labels.append(f"[s{idx}]")
                idx += 1

        for ev in sfx_res["bound"]:
            sp = Path(ev["path"])
            delay_ms = int(round(max(0.0, float(ev["at_sec"])) * 1000))
            inputs.extend(["-i", str(sp)])
            filters.append(f"[{idx}:a]volume=-4dB,adelay={delay_ms}|{delay_ms}[sfx{idx}]")
            mix_labels.append(f"[sfx{idx}]")
            idx += 1

        n_mix = len(mix_labels)
        fc = ";".join(filters) + f";{''.join(mix_labels)}amix=inputs={n_mix}:duration=first:normalize=0,alimiter=limit=0.95[out]"
        cmd = [ff, "-hide_banner", "-y", *inputs, "-filter_complex", fc, "-map", "[out]", "-ar", "44100", "-ac", "2", str(out)]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        if r.returncode != 0 or not out.is_file():
            return {"ok": False, "reason": f"mix_rc_{r.returncode}", "plan": plan}
        return {"ok": True, "path": str(out), "plan": plan}
    except Exception as exc:
        return {"ok": False, "reason": f"mix_exc:{type(exc).__name__}", "plan": plan}
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)
