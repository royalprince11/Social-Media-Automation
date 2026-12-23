"""GitHub Actions Mini Coder-Agent Fallback (Phase 3A — [GH FALLBACK]).

100% ZERO-COST headless Ubuntu runner used ONLY when the local Antigravity laptop
worker has not completed (or is not actively building) today's episode, or when
explicitly dispatched (`runner_preference='github'` / `workflow_dispatch`).

Full Phase 3A pipeline:
  1. Atomic claim (`automation_paused`, `runner_preference in (auto, github)`, `retry_count <= 2`).
  2. Supports BOTH `job_type == "create"` and `job_type == "edit_episode"`.
  3. 5-agent disjoint research -> `winner_bundle.json`.
  4. Real verified open photos (gracefully skips `yt-dlp` on cloud IP bot-check).
  5. Pure 1.00x `Puck` audio (0 Latin/digits in `tts_devanagari`, readable captions, `<= 58.0s`).
  6. Social Media Policy & Compliance Agent (`PASS` | `WARN` | `BLOCK`, 1 auto-rewrite on `BLOCK`).
  7. Bespoke `Episode.tsx` coder reusing `RealGlobeArc`, `EditorialDeskKit`, `EditorialTextures`,
     `ThreeEditorialScenes`, `ViralEffectsLayer`, and `india_official_outline.json` + max 3 `tsc`
     self-heal retries (deterministic safe fallback TSX if exhausted).
  8. Software WebGL render (`--gl=swangle` — Remotion 4.0.545's valid SwiftShader/ANGLE backend;
     CLI rejects `angle-swiftshader`) + `< 48.5 MB` check.
  9. Contact-sheet Vision QA (`start+5f` & `mid-beat` tiles; honest skip on `429`, zero fake stamps).
 10. SEO Packager (`cover_frame.jpg`, `seo_package.json`, safe `cleanup_old_assets(keep_latest=3)`).
 11. Supabase `pipeline_events` telemetry throughout + Telegram `[GH FALLBACK]` MP4 upload.
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import threading
import traceback
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import httpx
from PIL import Image, ImageDraw, ImageFont

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from boardroom_engine.boardroom import run_boardroom_session  # noqa: E402
from boardroom_engine.brains import call_agent_json, load_env  # noqa: E402
from boardroom_engine.cloud_sync import sync_audit_bundle  # noqa: E402
from boardroom_engine.commander import send_telegram_alert, send_telegram_video  # noqa: E402
from studio_v14 import compliance_agent, job_queue, seo_packager  # noqa: E402
from studio_v14.telemetry import emit_event  # noqa: E402
from v2_studio.voice_engine import synthesize_v2_audio  # noqa: E402

REMOTION_DIR = ROOT_DIR / "engines" / "remotion_studio"
ROOT_TSX = REMOTION_DIR / "src" / "Root.tsx"
EPISODES_SRC_DIR = REMOTION_DIR / "src" / "episodes"
EPISODES_PUB_DIR = REMOTION_DIR / "public" / "episodes"
RECENT_STYLES_FILE = ROOT_DIR / "studio_v14" / "recent_styles.json"
BOARDROOM_OUT = ROOT_DIR / "boardroom_output"

HARD_MAX_SEC = 58.0
HEARTBEAT_SEC = 180
MAX_TSC_RETRIES = 3
TG_MAX_MB = 48.5
# Verified against engines/remotion_studio/node_modules/@remotion/renderer/dist/options/gl.d.ts:
# validOpenGlRenderers = ['swangle', 'angle', 'egl', 'swiftshader', 'vulkan', 'angle-egl'].
DEFAULT_GL_BACKEND = os.environ.get("REMOTION_GL_BACKEND", "swangle").strip() or "swangle"

NICHE_WORLD_MAP = {
    "finance_policy": "finance_policy",
    "finance_business": "finance_policy",
    "crime_noir": "crime_noir",
    "breaking_news": "crime_noir",
    "tech_ai": "tech_ai",
    "space_science": "space_science",
    "science_mystery": "space_science",
    "sports_culture": "sports_culture",
    "cricket_sports": "sports_culture",
    "history_archive": "history_archive",
    "history_untold": "history_archive",
    "india_geopolitics": "history_archive",
}

NICHE_DESK_TOKENS = {
    "finance_policy": {"bg": "#171614", "card": "#FAF2DC", "primary": "#065F46", "accent": "#F59E0B", "ink": "#1C1917", "mood": "dark_mat"},
    "crime_noir": {"bg": "#0E0D0F", "card": "#1E1D21", "primary": "#DC2626", "accent": "#F59E0B", "ink": "#F8FAFC", "mood": "corkboard"},
    "tech_ai": {"bg": "#0B1120", "card": "#1E293B", "primary": "#06B6D4", "accent": "#A3E635", "ink": "#F8FAFC", "mood": "dark_mat"},
    "space_science": {"bg": "#050814", "card": "#141B2D", "primary": "#FBBF24", "accent": "#38BDF8", "ink": "#F8FAFC", "mood": "dark_mat"},
    "sports_culture": {"bg": "#0D1117", "card": "#F8FAFC", "primary": "#F97316", "accent": "#22C55E", "ink": "#0F172A", "mood": "dark_mat"},
    "history_archive": {"bg": "#2A2118", "card": "#EFE3C8", "primary": "#9A3412", "accent": "#B45309", "ink": "#292018", "mood": "warm_archive"},
}

_UA = {"User-Agent": "ShortsEmpireHybridBot/1.0 (+educational-documentary-pipeline)"}


class _Heartbeat(threading.Thread):
    def __init__(self, queue_id: int) -> None:
        super().__init__(daemon=True)
        self.queue_id = queue_id
        self._stop_ev = threading.Event()

    def run(self) -> None:
        while not self._stop_ev.wait(HEARTBEAT_SEC):
            ok = job_queue.update_heartbeat(self.queue_id)
            print(f"[GH-FALLBACK] heartbeat queue_id={self.queue_id} ok={ok}", flush=True)

    def stop(self) -> None:
        self._stop_ev.set()
        self.join(timeout=5.0)


def _slug_comp(text: str) -> Tuple[str, str]:
    slug = re.sub(r"[^a-z0-9]+", "_", str(text or "").lower()).strip("_")[:32] or "gh_ep"
    comp = "GhEp" + "".join(part.capitalize() for part in slug.split("_") if part)[:28]
    return slug, comp


def _validate_pure_devanagari(text: str) -> Tuple[bool, str]:
    if re.search(r"[A-Za-z]", text):
        return False, "contains_latin"
    if re.search(r"[0-9]", text):
        return False, "contains_arabic_digits"
    return True, "ok"


def _npx_cmd() -> str:
    return "npx.cmd" if os.name == "nt" else "npx"


def _ffmpeg_cmd() -> str:
    return shutil.which("ffmpeg") or "ffmpeg"


def _load_recent_styles() -> Dict[str, Any]:
    if RECENT_STYLES_FILE.is_file():
        try:
            return json.loads(RECENT_STYLES_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"max_entries": 5, "episodes": []}


def _record_recent_style(job_id: str, niche_world: str, hook_prop: str, primitives: List[str]) -> None:
    data = _load_recent_styles()
    max_n = int(data.get("max_entries") or 5)
    eps = [e for e in (data.get("episodes") or []) if isinstance(e, dict) and e.get("job_id") != job_id]
    eps.insert(
        0,
        {
            "job_id": job_id,
            "version": "gh_fallback_v15",
            "date": datetime.now().strftime("%Y-%m-%d"),
            "niche_world": niche_world,
            "opening_hook_prop": hook_prop,
            "three_js_primitives_used": primitives,
            "runner": "github_mini_agent",
        },
    )
    data["episodes"] = eps[:max_n]
    RECENT_STYLES_FILE.parent.mkdir(parents=True, exist_ok=True)
    RECENT_STYLES_FILE.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def _download_verified_photos(harvest: Dict[str, Any], pub_dir: Path, max_photos: int = 5) -> List[Dict[str, Any]]:
    pub_dir.mkdir(parents=True, exist_ok=True)
    candidates: List[Dict[str, str]] = []
    for bucket in ("wikimedia_photos", "nasa", "openverse", "photos", "images"):
        rows = harvest.get(bucket)
        if isinstance(rows, list):
            for it in rows:
                if not isinstance(it, dict):
                    continue
                u = str(it.get("url") or it.get("image_url") or it.get("thumb_url") or "").strip()
                if u.startswith("http") and not compliance_agent.WATERMARK_BLOCK_RE.search(u):
                    candidates.append(
                        {
                            "url": u,
                            "source": str(it.get("source") or bucket),
                            "caption": str(it.get("title") or it.get("description") or "")[:120],
                            "license": str(it.get("license") or bucket),
                        }
                    )
    seen = set()
    uniq = [c for c in candidates if not (c["url"] in seen or seen.add(c["url"]))]
    saved: List[Dict[str, Any]] = []
    for c in uniq[: max_photos * 4]:
        if len(saved) >= max_photos:
            break
        try:
            r = httpx.get(c["url"], headers=_UA, follow_redirects=True, timeout=14.0)
            if r.status_code != 200 or len(r.content) < 18000:
                continue
            ctype = (r.headers.get("content-type") or "").lower()
            if not any(t in ctype for t in ("image/jpeg", "image/png", "image/webp")):
                continue
            ext = "png" if "png" in ctype else ("webp" if "webp" in ctype else "jpg")
            fp = pub_dir / f"photo_{len(saved)+1:02d}.{ext}"
            fp.write_bytes(r.content)
            with Image.open(fp) as im:
                w, h = im.size
                if w < 420 or h < 300:
                    fp.unlink(missing_ok=True)
                    continue
                if ext == "webp":
                    jpg_fp = pub_dir / f"photo_{len(saved)+1:02d}.jpg"
                    im.convert("RGB").save(jpg_fp, "JPEG", quality=88)
                    fp.unlink(missing_ok=True)
                    fp = jpg_fp
            saved.append(
                {
                    "filename": fp.name,
                    "static_path": f"episodes/{pub_dir.name}/{fp.name}",
                    "width": w,
                    "height": h,
                    "url": c["url"],
                    "source": c["source"],
                    "license": c["license"],
                    "caption": c["caption"],
                }
            )
        except Exception:
            continue
    return saved


def _scrub_devanagari(beats: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    cleaned: List[Dict[str, Any]] = []
    for b in beats or []:
        if not isinstance(b, dict):
            continue
        t = re.sub(r"[A-Za-z0-9]+", " ", str(b.get("tts_devanagari") or b.get("tts_text") or ""))
        t = re.sub(r"\s+", " ", t).strip()
        if not t:
            t = re.sub(r"[A-Za-z0-9]+", " ", str(b.get("caption_text") or b.get("spoken_caption") or "")).strip() or "आगे देखिए।"
        b["tts_devanagari"] = t
        b["caption_text"] = str(b.get("caption_text") or b.get("spoken_caption") or t).strip() or t
        cleaned.append(b)
    return cleaned


def _normalize_beats_for_tts(beats: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Guarantee exact beat dict schema expected by v2_studio.voice_engine.synthesize_v2_audio."""
    normalized: List[Dict[str, Any]] = []
    for idx, raw_b in enumerate(_scrub_devanagari(beats)):
        b = dict(raw_b)
        bid = b.get("beat_id")
        if bid is None or bid == "":
            bid = b.get("id")
        if bid is None or bid == "":
            bid = b.get("shot_id")
        if bid is None or bid == "":
            bid = idx + 1
        b["beat_id"] = bid
        b["id"] = b.get("id") if b.get("id") not in (None, "") else bid
        b["role"] = str(b.get("role") or "context").strip() or "context"
        b["archetype"] = str(b.get("archetype") or "real_photo").strip() or "real_photo"
        b["headline"] = str(b.get("headline") or "").strip()
        b["subline"] = str(b.get("subline") or "").strip()
        b["stat_value"] = str(b.get("stat_value") or "").strip()
        b["source_credit"] = str(b.get("source_credit") or "").strip()
        normalized.append(b)
    return normalized


def _generate_hindi_script_json(topic: str, niche_world: str, winner_bundle: Dict[str, Any], env: Dict[str, str]) -> Dict[str, Any]:
    winner_chap = ((winner_bundle.get("supervisor") or {}).get("final_chapter") or {})
    facts_snippet = json.dumps(winner_chap, ensure_ascii=False)[:4200]
    prompt = f"""You are a top Indian YouTube Shorts storyteller writing a 44-52 second Hindi/Hinglish script.
Topic: {topic}
Niche World: {niche_world}
Verified Research Winner Chapter:
{facts_snippet}

RETURN STRICT JSON ONLY:
{{
  "title": "Short English/Hinglish episode title (<= 6 words)",
  "hook_badge": "2-4 word ALL CAPS editorial badge (viewer-facing, NO dev/QA terms)",
  "beats": [
    {{
      "id": 1,
      "role": "hook | context | globe | stat | proof | climax | takeaway",
      "headline": "Short crisp English/Hinglish visual label (<= 6 words)",
      "subline": "Short factual sub-label (<= 9 words)",
      "tts_devanagari": "PURE DEVANAGARI ONLY — 10-14 natural spoken Hindi words. ZERO Latin letters A-Z, ZERO Arabic digits 0-9. Spell numbers, years, decimals & spaced acronyms like यू पी आई, ए आई, पी एम, आर बी आई, इसरो.",
      "caption_text": "Readable Hindi caption WITH joined acronyms (यूपीआई, एआई, पीएम) and Arabic digits (2026, 25.47, 12).",
      "stat_value": "Optional verified stat or empty string",
      "source_credit": "Short real source name (e.g., ISRO / PIB / Reuters)"
    }}
  ]
}}
RULES:
- Exactly 10 or 11 beats (~135-150 spoken words total).
- Attribute any accusation strictly to verified official sources (never state unverified accusations as fact).
- Zero developer text like 'SOI ALIGNED' or 'NO FAKE SPLIT'."""

    try:
        data, _meta = call_agent_json(
            "agent_6_supervisor",
            "Return strictly valid JSON scripts with 100% pure Devanagari tts_devanagari fields.",
            prompt,
            env=env,
            max_tokens=2800,
        )
    except Exception as exc:
        raise RuntimeError(f"script_llm_failed:{exc}") from exc
    if not isinstance(data, dict):
        raise RuntimeError("script_llm_failed:non_dict_response")
    beats = data.get("beats") or []
    if len(beats) < 6:
        raise RuntimeError(f"script_too_short:{len(beats)}_beats")

    bad_idx = [i for i, b in enumerate(beats) if not _validate_pure_devanagari(str(b.get("tts_devanagari") or ""))[0]]
    if bad_idx:
        try:
            fx_data, _fx_meta = call_agent_json(
                "agent_6_supervisor",
                "Return strict JSON only.",
                "Rewrite ONLY these tts_devanagari strings into 100% PURE DEVANAGARI (ZERO A-Z, ZERO 0-9). "
                'Return {"fixes":{"0":"..."}}:\n' + json.dumps({str(i): beats[i].get("tts_devanagari", "") for i in bad_idx}, ensure_ascii=False),
                env=env,
                max_tokens=1500,
            )
            fixes = fx_data.get("fixes") if isinstance(fx_data, dict) else {}
        except Exception as fx_exc:
            print(f"[GH-FALLBACK WARN] Devanagari fix LLM skipped: {fx_exc}", flush=True)
            fixes = {}
        if isinstance(fixes, dict):
            for k, val in fixes.items():
                if k.isdigit() and int(k) < len(beats):
                    beats[int(k)]["tts_devanagari"] = str(val).strip()

    data["beats"] = _scrub_devanagari(beats[:12])
    return data


def _build_episode_tsx_prompt(
    comp_name: str,
    slug: str,
    niche_world: str,
    title: str,
    hook_badge: str,
    beats: List[Dict[str, Any]],
    timings: Dict[str, Any],
    photos: List[Dict[str, Any]],
    recent_info: Dict[str, Any],
    *,
    fix_context: str = "",
    existing_tsx: str = "",
    edit_instructions: str = "",
) -> str:
    tok = NICHE_DESK_TOKENS.get(niche_world, NICHE_DESK_TOKENS["finance_policy"])
    last_ep = (recent_info.get("episodes") or [{}])[0]
    if existing_tsx and edit_instructions:
        fix_block = f"FIX ERRORS:\n{fix_context}\n" if fix_context else ""
        return f"""EDIT this existing Remotion 4.0.545 TSX file ONLY as requested below. Keep all exports (`{comp_name}`, `{comp_name.upper()}_TOTAL_FRAMES`) and untouched beats intact!
REQUESTED EDIT:
{edit_instructions}
{fix_block}
EXISTING Episode.tsx:
{existing_tsx[:12000]}

Return STRICT JSON ONLY: {{"tsx": "<complete updated TypeScript TSX>"}}"""

    beat_summary = json.dumps(
        [{"id": b.get("id"), "role": b.get("role"), "headline": b.get("headline"), "subline": b.get("subline"), "stat_value": b.get("stat_value"), "source_credit": b.get("source_credit")} for b in beats],
        ensure_ascii=False,
    )
    photo_list = json.dumps([p["static_path"] for p in photos])
    err_block = f"\n\nFIX THESE EXACT ERRORS:\n{fix_context}\n" if fix_context else ""

    return f"""Write a COMPLETE, compilable, visually dynamic Remotion 4.0.545 React TSX file for `engines/remotion_studio/src/episodes/{slug}/Episode.tsx`.

EXPORT CONTRACT:
- `export const {comp_name}: React.FC = () => ...`
- `export const {comp_name.upper()}_TOTAL_FRAMES = {int(timings.get('total_frames', 1350))};`
- `import timings from "./timings.json";` (`total_frames`, `fps`, `beats`, `captions: [{{text, startFrame, endFrame, start_frame, end_frame, words}}]`). Use `const t = timings as any;`.

SAFE BANDS (1080x1920 @ 30fps): Top 0..160px | Stage 176..1496px | Captions 1520..1780px.
NICHE WORLD `{niche_world}`: bg={tok['bg']}, card={tok['card']}, primary={tok['primary']}, accent={tok['accent']}, ink={tok['ink']}, mood="{tok['mood']}".
- Zero flat rounded SaaS cards, zero HTML tile grids, zero developer/QA labels on screen.
- Dark scrim (`rgba(10,12,16,0.72)`) behind small text on bright photos; open ALREADY ALIVE on frame 0-5.
- Avoid repeating last opening prop `{last_ep.get('opening_hook_prop', 'none')}`.

AVAILABLE REUSABLE IMPORTS:
- `ArchivalDeskSurface, RedPushpin, CorkboardString, TornPhotoPrint, InkAnnotation, TapeStripLabel, DeskStamp` from `../../components/EditorialDeskKit`
- `AnimatedFilmGrain, EditorialVignette` from `../../components/EditorialTextures`
- `RealGlobeArc` from `../../components/RealGlobeArc` (uses verified `india_official_outline.json`)
- `ThreePaymentCard3D, ThreeExtrudedBars3D, ThreeBullionStack3D` from `../../components/ThreeEditorialScenes`
- `ViralEffectsLayer` from `../../components/effects/ViralEffectsLayer`

PHOTOS IN `public/`: {photo_list} (load via `staticFile(...)`). If PHOTOS is empty (`[]`), build pure typography / ArchivalDeskSurface / InkAnnotation / TapeStripLabel / DeskStamp / RealGlobeArc / ThreeEditorialScenes beats — NEVER pass `""` to `<Img src={{staticFile(...)}} />`.
TITLE: {title} | BADGE: {hook_badge}
BEATS: {beat_summary}

Return STRICT JSON ONLY: {{"tsx": "<full raw TSX>"}}.{err_block}"""


def _generate_tsx(prompt: str, env: Dict[str, str]) -> str:
    tsx_data, _meta = call_agent_json(
        "agent_6_supervisor",
        'You are a senior Remotion 4 / TypeScript engineer. Return strictly JSON {"tsx": "..."}.',
        prompt,
        env=env,
        max_tokens=4096,
    )
    if isinstance(tsx_data, dict):
        code = str(tsx_data.get("tsx") or tsx_data.get("code") or "").strip()
        if ("export const " in code) and ('from "remotion"' in code or "from 'remotion'" in code):
            return code
    raise RuntimeError("tsx_gen_failed:empty_or_invalid_tsx")


def _build_safe_fallback_tsx(comp_name: str, niche_world: str, title: str, hook_badge: str, photos: List[Dict[str, Any]], total_frames: int) -> str:
    tok = NICHE_DESK_TOKENS.get(niche_world, NICHE_DESK_TOKENS["finance_policy"])
    photo_arr = json.dumps([p["static_path"] for p in photos])
    title_lit = json.dumps(str(title or "Episode Update"), ensure_ascii=False)
    badge_lit = json.dumps(str(hook_badge or "BRIEFING"), ensure_ascii=False)
    return f'''import React from "react";
import {{ AbsoluteFill, Img, Sequence, interpolate, staticFile, useCurrentFrame }} from "remotion";
import {{ ArchivalDeskSurface, DeskStamp, TapeStripLabel }} from "../../components/EditorialDeskKit";
import {{ AnimatedFilmGrain, EditorialVignette }} from "../../components/EditorialTextures";
import timings from "./timings.json";

export const {comp_name.upper()}_TOTAL_FRAMES = {int(total_frames)};
const PHOTOS: string[] = {photo_arr};
const EPISODE_TITLE = {title_lit};
const HOOK_BADGE = {badge_lit};

const BeatView: React.FC<{{ beat: any; idx: number }}> = ({{ beat, idx }}) => {{
  const frame = useCurrentFrame();
  const scale = interpolate(frame, [0, Math.max(12, beat.duration_frames || 90)], [1.02, 1.09], {{ extrapolateRight: "clamp" }});
  const photo = PHOTOS.length > 0 ? PHOTOS[idx % PHOTOS.length] : "";
  return (
    <AbsoluteFill style={{{{ paddingTop: 180, paddingBottom: 420, paddingLeft: 64, paddingRight: 64, justifyContent: "center" }}}}>
      {{photo ? (
        <div style={{{{ position: "absolute", top: 180, left: 48, right: 48, bottom: 430, borderRadius: 16, overflow: "hidden", boxShadow: "0 24px 60px rgba(0,0,0,0.55)" }}}}>
          <Img src={{staticFile(photo)}} style={{{{ width: "100%", height: "100%", objectFit: "cover", transform: `scale(${{scale}})` }}}} />
          <div style={{{{ position: "absolute", inset: 0, background: "linear-gradient(180deg, rgba(10,12,16,0.22) 0%, rgba(10,12,16,0.82) 100%)" }}}} />
        </div>
      ) : null}}
      <div style={{{{ position: "relative", zIndex: 10, padding: 36 }}}}>
        <TapeStripLabel text={{String(beat.source_credit || HOOK_BADGE).slice(0, 28)}} />
        <div style={{{{ marginTop: 22, fontFamily: "Anton, Impact, sans-serif", fontSize: 72, lineHeight: 1.04, color: "#FFFFFF", textShadow: "0 6px 24px rgba(0,0,0,0.85)" }}}}>
          {{String(beat.headline || EPISODE_TITLE)}}
        </div>
        {{beat.subline ? (
          <div style={{{{ marginTop: 18, fontFamily: "Poppins, sans-serif", fontSize: 34, fontWeight: 600, color: "{tok['accent']}", textShadow: "0 4px 16px rgba(0,0,0,0.9)" }}}}>
            {{String(beat.subline)}}
          </div>
        ) : null}}
        {{beat.stat_value ? (
          <div style={{{{ marginTop: 26, display: "inline-block" }}}}>
            <DeskStamp label={{String(beat.stat_value).slice(0, 20)}} color="{tok['primary']}" />
          </div>
        ) : null}}
      </div>
    </AbsoluteFill>
  );
}};

export const {comp_name}: React.FC = () => {{
  const frame = useCurrentFrame();
  const t = timings as any;
  const beats: any[] = Array.isArray(t.beats) ? t.beats : [];
  const caps: any[] = Array.isArray(t.captions) ? t.captions : [];
  const activeCap = caps.find((c) => {{
    const s = Number(c.startFrame ?? c.start_frame ?? 0);
    const e = Number(c.endFrame ?? c.end_frame ?? 0);
    return frame >= s && frame <= e;
  }});
  const prog = Math.min(100, Math.max(0, (frame / Math.max(1, Number(t.total_frames || {int(total_frames)}))) * 100));
  return (
    <ArchivalDeskSurface mood="{tok['mood']}">
      <div style={{{{ position: "absolute", top: 44, left: 48, right: 48, zIndex: 40, display: "flex", justifyContent: "space-between", alignItems: "center" }}}}>
        <div style={{{{ padding: "10px 22px", borderRadius: 999, background: "rgba(10,12,16,0.78)", color: "{tok['accent']}", fontFamily: "Consolas, monospace", fontSize: 22, fontWeight: 800, letterSpacing: 2 }}}}>
          {{HOOK_BADGE}}
        </div>
        <div style={{{{ width: 220, height: 8, borderRadius: 99, background: "rgba(255,255,255,0.22)", overflow: "hidden" }}}}>
          <div style={{{{ width: `${{prog}}%`, height: "100%", background: "{tok['accent']}" }}}} />
        </div>
      </div>
      {{beats.map((b, i) => (
        <Sequence key={{i}} from={{Math.max(0, Number(b.start_frame || 0))}} durationInFrames={{Math.max(12, Number(b.duration_frames || 90))}}>
          <BeatView beat={{b}} idx={{i}} />
        </Sequence>
      ))}}
      {{activeCap ? (
        <div style={{{{ position: "absolute", left: 48, right: 48, top: 1560, display: "flex", justifyContent: "center", zIndex: 50 }}}}>
          <div style={{{{ padding: "18px 34px", borderRadius: 20, background: "rgba(8,10,16,0.88)", border: "2px solid {tok['accent']}", color: "#FFFFFF", fontFamily: "Poppins, Noto Sans Devanagari, sans-serif", fontSize: 42, fontWeight: 800, textAlign: "center", maxWidth: 940, lineHeight: 1.25 }}}}>
            {{String(activeCap.text || "")}}
          </div>
        </div>
      ) : null}}
      <EditorialVignette strength={{0.24}} />
      <AnimatedFilmGrain opacity={{0.05}} isDark={{true}} />
    </ArchivalDeskSurface>
  );
}};
'''


def _run_tsc() -> Tuple[bool, str]:
    res = subprocess.run(
        [_npx_cmd(), "--no-install", "tsc", "--noEmit"],
        cwd=str(REMOTION_DIR),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=180,
    )
    return res.returncode == 0, ((res.stdout or "") + "\n" + (res.stderr or "")).strip()


def _register_temp_comp(root_backup: str, comp_name: str, slug: str, total_frames: int) -> None:
    imp = f'import {{ {comp_name}, {comp_name.upper()}_TOTAL_FRAMES }} from "./episodes/{slug}/Episode";\n'
    comp = (
        f'      <Composition\n'
        f'        id="{comp_name}"\n'
        f'        component={{{comp_name}}}\n'
        f'        durationInFrames={{{comp_name.upper()}_TOTAL_FRAMES || {int(total_frames)}}}\n'
        f'        fps={{30}}\n'
        f'        width={{1080}}\n'
        f'        height={{1920}}\n'
        f'      />\n'
    )
    txt = imp + root_backup
    if "</>" in txt:
        idx = txt.rfind("</>")
        txt = txt[:idx] + comp + txt[idx:]
    ROOT_TSX.write_text(txt, encoding="utf-8")


def _render_and_mux(comp_name: str, wav_path: Path, out_mp4: Path, gl_backend: str = DEFAULT_GL_BACKEND) -> Tuple[bool, str]:
    raw_mp4 = out_mp4.with_name(out_mp4.stem + "_raw.mp4")
    cmd = [
        _npx_cmd(), "--no-install", "remotion", "render", "src/index.ts", comp_name,
        str(raw_mp4.resolve()), "--codec=h264", "--pixel-format=yuv420p", "--crf=22", "--concurrency=1",
        f"--gl={gl_backend}",
    ]
    res = subprocess.run(cmd, cwd=str(REMOTION_DIR), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=1500)
    if res.returncode != 0 or not raw_mp4.is_file():
        return False, f"remotion_rc_{res.returncode}:{(res.stderr or res.stdout)[-400:]}"

    mux = subprocess.run(
        [_ffmpeg_cmd(), "-y", "-i", str(raw_mp4), "-i", str(wav_path), "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", str(out_mp4)],
        capture_output=True, text=True, timeout=180,
    )
    raw_mp4.unlink(missing_ok=True)
    if mux.returncode != 0 or not out_mp4.is_file():
        return False, f"ffmpeg_mux_failed:{(mux.stderr or '')[-260:]}"

    mb = out_mp4.stat().st_size / (1024 * 1024)
    if mb > TG_MAX_MB:
        slim = out_mp4.with_name(out_mp4.stem + "_slim.mp4")
        c_res = subprocess.run(
            [_ffmpeg_cmd(), "-y", "-i", str(out_mp4), "-c:v", "libx264", "-preset", "veryfast", "-crf", "27", "-pix_fmt", "yuv420p", "-c:a", "copy", "-movflags", "+faststart", str(slim)],
            capture_output=True, text=True, timeout=300,
        )
        if c_res.returncode == 0 and slim.is_file():
            slim.replace(out_mp4)
            mb = out_mp4.stat().st_size / (1024 * 1024)
    return True, f"rendered_{mb:.1f}MB"


def build_contact_sheets(frame_entries: List[Tuple[str, Path]], out_dir: Path, cols: int = 3) -> List[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    tile_w, tile_h, label_h, max_per_sheet = 360, 640, 36, 9
    sheets: List[Path] = []
    font = ImageFont.load_default()
    for s_idx in range(0, len(frame_entries), max_per_sheet):
        chunk = frame_entries[s_idx : s_idx + max_per_sheet]
        rows = (len(chunk) + cols - 1) // cols
        canvas = Image.new("RGB", (cols * tile_w, rows * (tile_h + label_h)), (14, 14, 18))
        draw = ImageDraw.Draw(canvas)
        for i, (label, fp) in enumerate(chunk):
            r_i, c_i = divmod(i, cols)
            x0, y0 = c_i * tile_w, r_i * (tile_h + label_h)
            try:
                with Image.open(fp) as im:
                    canvas.paste(im.convert("RGB").resize((tile_w, tile_h), Image.Resampling.LANCZOS), (x0, y0))
            except Exception:
                draw.rectangle([x0, y0, x0 + tile_w, y0 + tile_h], fill=(40, 12, 12))
            draw.rectangle([x0, y0 + tile_h, x0 + tile_w, y0 + tile_h + label_h], fill=(24, 24, 30))
            draw.text((x0 + 10, y0 + tile_h + 10), label[:36], fill=(250, 240, 210), font=font)
        sp = out_dir / f"qa_contact_sheet_{len(sheets)+1}.jpg"
        canvas.save(sp, "JPEG", quality=86)
        sheets.append(sp)
    return sheets


def _extract_qa_frames(mp4_path: Path, beat_timings: List[Dict[str, Any]], out_dir: Path, fps: int = 30) -> List[Tuple[str, Path]]:
    out_dir.mkdir(parents=True, exist_ok=True)
    entries: List[Tuple[str, Path]] = []
    idxs = list(range(len(beat_timings)))
    if len(idxs) > 6:
        step = len(idxs) / 6.0
        idxs = sorted({int(i * step) for i in range(6)})
    for idx in idxs:
        bt = beat_timings[idx]
        s_sec = float(bt.get("start_sec") or 0.0)
        e_sec = float(bt.get("end_sec") or (s_sec + 3.0))
        for tag, ts in (("s5", min(e_sec, s_sec + 5.0 / fps)), ("mid", (s_sec + e_sec) / 2.0)):
            fp = out_dir / f"qa_b{idx+1:02d}_{tag}.jpg"
            subprocess.run([_ffmpeg_cmd(), "-y", "-ss", f"{ts:.2f}", "-i", str(mp4_path), "-frames:v", "1", "-q:v", "3", str(fp)], capture_output=True, timeout=30)
            if fp.is_file():
                entries.append((f"B{idx+1:02d}_{tag} ({ts:.1f}s)", fp))
    return entries


def _vision_qa_contact_sheet(sheet_paths: List[Path], env: Dict[str, str]) -> Tuple[bool, str, str]:
    if not sheet_paths:
        return False, "VISION_QA_SKIPPED:no_frames", ""
    key = (env.get("GEMINI_API_KEY") or "").strip() or ((env.get("GEMINI_API_KEYS") or "").split(",")[0].strip())
    if not key:
        return False, "VISION_QA_SKIPPED:no_gemini_key", ""
    parts: List[Dict[str, Any]] = [
        {"text": 'Inspect these 9:16 contact sheets (Bxx_s5 and Bxx_mid). Report ONLY real defects (blank/black frame, overlap, clipped text, unreadable contrast). Return JSON: {"ok":true/false,"defects":[],"fix_instruction":""}.'}
    ]
    for sp in sheet_paths[:2]:
        parts.append({"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(sp.read_bytes()).decode("ascii")}})
    try:
        r = httpx.post(
            f"https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent?key={key}",
            json={"contents": [{"parts": parts}], "generationConfig": {"temperature": 0.1, "responseMimeType": "application/json", "maxOutputTokens": 600}},
            timeout=30.0,
        )
        if r.status_code != 200:
            return False, f"VISION_QA_SKIPPED:HTTP_{r.status_code}", ""
        txt = "".join(p.get("text", "") for p in ((r.json().get("candidates") or [{}])[0].get("content", {}).get("parts") or []))
        parsed = json.loads(txt)
        if parsed.get("ok"):
            return True, "VISION_QA_PASS", ""
        defects = "; ".join(str(x) for x in (parsed.get("defects") or [])[:4])
        return True, f"VISION_QA_DEFECTS:{defects}", str(parsed.get("fix_instruction") or defects).strip()
    except Exception as exc:
        return False, f"VISION_QA_SKIPPED:{type(exc).__name__}", ""


def run_dry_run(env: Dict[str, str]) -> int:
    print("[GH-FALLBACK DRY-RUN — Phase 3A]")
    key_names = [
        "GEMINI_API_KEY", "GEMINI_API_KEYS", "GROQ_API_KEY", "OPENROUTER_API_KEY",
        "CLOUDFLARE_ACCOUNT_ID", "CLOUDFLARE_API_TOKEN", "TAVILY_API_KEY",
        "SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY", "TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID",
    ]
    print(f"  env_present    : {', '.join(k for k in key_names if env.get(k)) or '(none)'}")
    print(f"  env_missing    : {', '.join(k for k in key_names if not env.get(k)) or '(none)'}")
    print(f"  gl_backend     : {DEFAULT_GL_BACKEND} (Remotion 4.0.545 verified)")
    print(f"  root_tsx       : {'OK' if ROOT_TSX.is_file() else 'MISSING'}")
    print(f"  ffmpeg / npx   : {'OK' if shutil.which('ffmpeg') else 'MISSING'} / {'OK' if shutil.which(_npx_cmd()) else 'MISSING'}")
    print(f"  devanagari_ok  : {_validate_pure_devanagari('नमस्ते भारत टेस्ट')} | bad={_validate_pure_devanagari('hello 2026')}")

    # Verify SEO packager + compliance agent + cleanup dry-run
    c_test = compliance_agent.evaluate_compliance(
        "RBI Pilot Update 2026",
        [{"id": 1, "headline": "RBI Pilot", "caption_text": "आरबीआई रिपोर्ट के अनुसार पायलट बढ़ा।", "source_credit": "RBI"}],
        sources=[{"url": "https://www.rbi.org.in", "source": "RBI"}],
        use_llm=False,
    )
    seo_test = seo_packager.build_seo_package("RBI Pilot Update 2026", "finance_policy", [{"headline": "RBI Pilot"}], sources_txt="- RBI: https://www.rbi.org.in", compliance_result=c_test, use_llm=False)
    clean_prev = seo_packager.cleanup_old_assets(keep_latest=3, dry_run=True)
    print(f"  compliance_chk : status={c_test['status']} score={c_test['score']} synth_flag={c_test['requires_synthetic_disclosure']}")
    print(f"  seo_packager   : title_len={len(seo_test['yt_title'])} yt_tags={len(seo_test['yt_hashtags'])} ig_tags={len(seo_test['ig_hashtags'])}")
    print(f"  cleanup_dryrun : would_prune_dirs={len(clean_prev['removed_dirs'])} files={len(clean_prev['removed_files'])}")

    tmp_dir = ROOT_DIR / "scratch" / "_gh_dryrun_test"
    shutil.rmtree(tmp_dir, ignore_errors=True)
    tmp_dir.mkdir(parents=True, exist_ok=True)
    dummies = []
    for i, col in enumerate(((25, 65, 95), (90, 45, 30)), 1):
        fp = tmp_dir / f"d_{i}.jpg"
        Image.new("RGB", (540, 960), col).save(fp, "JPEG")
        dummies.append((f"B0{i}_mid (DRY)", fp))
    sheets = build_contact_sheets(dummies, tmp_dir)
    ok_sheet = len(sheets) == 1 and sheets[0].is_file() and sheets[0].stat().st_size > 2000
    print(f"  contact_sheet  : {'OK' if ok_sheet else 'FAIL'}")
    shutil.rmtree(tmp_dir, ignore_errors=True)

    fc = shutil.which("fc-list")
    print(f"  hindi_fonts    : {('OK' if subprocess.run([fc, ':lang=hi'], capture_output=True, text=True).stdout.strip() else 'MISSING') if fc else 'skip fc-list (not Linux)'}")
    return 0 if (ROOT_TSX.is_file() and ok_sheet and c_test["status"] == "PASS") else 1


def execute_fallback_job(args: argparse.Namespace, env: Dict[str, str]) -> int:
    wid = f"gh:{socket.gethostname()}:{os.getpid()}"
    job: Optional[Dict[str, Any]] = None
    queue_id: Optional[int] = None

    if args.topic:
        topic = args.topic.strip()
        niche = (args.niche or "breaking_news").strip()
        job_type = "create"
        target_job_id = ""
        edit_instructions = ""
        if args.queue_id:
            job = job_queue.claim_next_job("gh", wid, target_queue_id=args.queue_id, env=env)
            if not job:
                print(f"[GH-FALLBACK] queue_id={args.queue_id} not claimable (already claimed/done or paused) — exiting cleanly.", flush=True)
                return 0
            queue_id = int(job["id"])
            job_type = str(job.get("job_type") or "create")
            target_job_id = str(job.get("target_job_id") or "")
            edit_instructions = str(job.get("edit_instructions") or "")
    else:
        job_queue.release_stale_claims(stale_minutes=40, env=env)
        target_qid = args.queue_id if args.queue_id > 0 else None
        job = job_queue.claim_next_job("gh", wid, target_queue_id=target_qid, env=env)
        if not job:
            print("[GH-FALLBACK] No claimable pending jobs (or automation_paused=true) — exiting cleanly.", flush=True)
            return 0
        queue_id = int(job["id"])
        topic = str(job.get("topic") or "").strip()
        niche = str(job.get("niche") or "breaking_news").strip()
        job_type = str(job.get("job_type") or "create")
        target_job_id = str(job.get("target_job_id") or "")
        edit_instructions = str(job.get("edit_instructions") or "")

    approval_mode = job_queue.get_approval_mode(env=env)
    final_status = "approved" if approval_mode == "auto_publish" else "awaiting_approval"
    niche_world = NICHE_WORLD_MAP.get(niche, "crime_noir")
    slug, comp_name = _slug_comp(target_job_id or topic)
    hb = _Heartbeat(queue_id) if queue_id else None
    if hb:
        hb.start()

    root_backup = ROOT_TSX.read_text(encoding="utf-8") if ROOT_TSX.is_file() else ""
    ep_src_dir = EPISODES_SRC_DIR / slug
    ep_pub_dir = EPISODES_PUB_DIR / slug
    try:
        send_telegram_alert(f"[GH FALLBACK] Started #{queue_id or 'dispatch'} ({job_type})\nTopic: {topic}\nWorld: {niche_world}", env=env)

        # 1. Research (5 disjoint agents)
        emit_event(queue_id, "research", 10, f"Running 5-agent disjoint research for: {topic[:70]}", env=env)
        bundle = run_boardroom_session(topic, niche=niche, verify_media_downloads=False, research_only=True)
        if not isinstance(bundle, dict):
            raise RuntimeError(f"boardroom_unexpected_return:{type(bundle).__name__}")
        job_id = str(bundle.get("job_id") or f"ed_gh_{slug}")
        job_dir = BOARDROOM_OUT / job_id
        job_dir.mkdir(parents=True, exist_ok=True)
        harvest_path = job_dir / "shared_harvest.json"
        raw_harvest = json.loads(harvest_path.read_text(encoding="utf-8")) if harvest_path.is_file() else {}
        harvest = raw_harvest if isinstance(raw_harvest, dict) else {}

        photos = _download_verified_photos(harvest, ep_pub_dir, max_photos=5)
        script_data = _generate_hindi_script_json(topic, niche_world, bundle, env)
        beats = script_data["beats"]

        # 2. Policy & Compliance Gate (+ 1 automatic rewrite if BLOCK)
        emit_event(queue_id, "policy_check", 26, "Running copyright, originality, defamation & safety gate", job_id=job_id, env=env)
        comp_res = compliance_agent.evaluate_compliance(
            topic, beats, sources=photos, bgm_source="local_generated_bgm",
            niche_world=niche_world, uses_ai_tts=True, uses_ai_visuals=False, use_llm=True, env=env,
        )
        if comp_res["status"] == "BLOCK":
            emit_event(queue_id, "policy_check", 30, f"Policy BLOCK ({comp_res['score']}) — attempting 1 rewrite", job_id=job_id, env=env)
            rewritten = compliance_agent.rewrite_script_for_compliance(topic, beats, comp_res, env=env)
            if rewritten:
                beats = _scrub_devanagari(rewritten)
                comp_res = compliance_agent.evaluate_compliance(
                    topic, beats, sources=photos, bgm_source="local_generated_bgm",
                    niche_world=niche_world, uses_ai_tts=True, uses_ai_visuals=False, use_llm=True, env=env,
                )
        (job_dir / "compliance.json").write_text(json.dumps(comp_res, indent=2, ensure_ascii=False), encoding="utf-8")
        if comp_res["status"] == "BLOCK":
            reason = f"compliance_BLOCK:{comp_res['fix_instructions'][:300]}"
            if queue_id:
                job_queue.mark_failed(queue_id, reason, release_to_pending=False, compliance_status="BLOCK", compliance_json=comp_res, env=env)
            send_telegram_alert(f"[GH FALLBACK] BLOCKED by Compliance Agent (#{queue_id or 'dispatch'})\nTopic: {topic}\n{comp_res['fix_instructions'][:400]}", env=env)
            return 1

        # 3. Pure 1.00x Puck Audio (<= 58.0s)
        emit_event(queue_id, "audio", 40, "Synthesizing 1.00x pure Devanagari Puck audio", job_id=job_id, env=env)
        audio_dir = job_dir / "_gh_audio"
        beats = _normalize_beats_for_tts(beats)
        voice_res = synthesize_v2_audio({"beats": beats}, audio_dir, fps=30, pace=1.0, voice_name="Puck")
        total_sec = float(voice_res.get("duration_sec") or 0.0)
        if total_sec > HARD_MAX_SEC:
            beats = _normalize_beats_for_tts(beats[:9])
            voice_res = synthesize_v2_audio({"beats": beats}, audio_dir, fps=30, pace=1.0, voice_name="Puck")
            total_sec = float(voice_res.get("duration_sec") or 0.0)

        wav_path = Path(voice_res["master_audio_path"])
        beat_timings = voice_res.get("beat_timings") or []
        captions = []
        for seg in (voice_res.get("captions") or []):
            raw_words = seg.get("words") or []
            norm_words = [
                {
                    "text": str(w.get("text") or w.get("word") or ""),
                    "startFrame": int(w.get("startFrame", w.get("start_frame", 0))),
                    "endFrame": int(w.get("endFrame", w.get("end_frame", 0))),
                }
                for w in raw_words
                if isinstance(w, dict)
            ]
            sf = int(seg.get("startFrame", seg.get("start_frame", 0)))
            ef = int(seg.get("endFrame", seg.get("end_frame", sf + 12)))
            txt = str(seg.get("text") or " ".join(w["text"] for w in norm_words)).strip()
            captions.append({"text": txt, "startFrame": sf, "endFrame": ef, "start_frame": sf, "end_frame": ef, "words": norm_words})
        total_frames = int(voice_res.get("total_frames") or round(total_sec * 30))

        merged_beats = []
        for i, b in enumerate(beats):
            bt = beat_timings[i] if i < len(beat_timings) else {}
            sf = int(bt["start_frame"]) if bt.get("start_frame") is not None else i * 90
            ef = int(bt["end_frame"]) if bt.get("end_frame") is not None else (sf + 90)
            s_sec = float(bt["start_sec"]) if bt.get("start_sec") is not None else sf / 30.0
            e_sec = float(bt["end_sec"]) if bt.get("end_sec") is not None else ef / 30.0
            merged_beats.append({**b, "start_frame": sf, "end_frame": ef, "duration_frames": max(12, ef - sf), "start_sec": s_sec, "end_sec": e_sec})

        timings_payload = {"total_frames": total_frames, "total_duration_sec": total_sec, "fps": 30, "beats": merged_beats, "captions": captions}
        ep_src_dir.mkdir(parents=True, exist_ok=True)
        (ep_src_dir / "timings.json").write_text(json.dumps(timings_payload, indent=2, ensure_ascii=False), encoding="utf-8")
        (job_dir / "timings.json").write_text(json.dumps(timings_payload, indent=2, ensure_ascii=False), encoding="utf-8")

        # 4. Bespoke TSX coding (+ targeted edit_episode support) & max 3 tsc self-heal retries
        emit_event(queue_id, "coding_tsx", 52, f"Generating {'edited' if job_type == 'edit_episode' else 'bespoke'} Episode.tsx", job_id=job_id, env=env)
        recent_info = _load_recent_styles()
        title = str(script_data.get("title") or topic)[:48]
        hook_badge = str(script_data.get("hook_badge") or niche_world.replace("_", " ").upper())[:28]
        tsx_path = ep_src_dir / "Episode.tsx"
        existing_tsx = tsx_path.read_text(encoding="utf-8") if (job_type == "edit_episode" and tsx_path.is_file()) else ""
        used_fallback = False
        fix_ctx = ""

        for attempt in range(1, MAX_TSC_RETRIES + 2):
            try:
                tsx_code = _generate_tsx(
                    _build_episode_tsx_prompt(
                        comp_name, slug, niche_world, title, hook_badge, merged_beats, timings_payload, photos, recent_info,
                        fix_context=fix_ctx, existing_tsx=existing_tsx, edit_instructions=edit_instructions,
                    ),
                    env,
                )
            except Exception as exc:
                print(f"[GH-FALLBACK] LLM TSX attempt {attempt} failed: {exc}", flush=True)
                tsx_code = _build_safe_fallback_tsx(comp_name, niche_world, title, hook_badge, photos, total_frames)
                used_fallback = True
            tsx_path.write_text(tsx_code, encoding="utf-8")
            _register_temp_comp(root_backup, comp_name, slug, total_frames)
            ok_tsc, tsc_out = _run_tsc()
            if ok_tsc:
                break
            if used_fallback:
                raise RuntimeError(f"fallback_tsx_tsc_failed:{tsc_out[:400]}")
            emit_event(queue_id, "tsc_fix", 58 + attempt * 2, f"tsc retry {attempt}/{MAX_TSC_RETRIES}", job_id=job_id, env=env)
            fix_ctx = tsc_out[:2400]
            if attempt >= MAX_TSC_RETRIES:
                tsx_path.write_text(_build_safe_fallback_tsx(comp_name, niche_world, title, hook_badge, photos, total_frames), encoding="utf-8")
                used_fallback = True
                ok_tsc, tsc_out = _run_tsc()
                if not ok_tsc:
                    raise RuntimeError(f"fallback_tsx_tsc_failed:{tsc_out[:400]}")
                break

        # 5. Render 1080x1920 via verified Remotion software WebGL (`swangle`)
        emit_event(queue_id, "rendering", 68, f"Rendering 1080x1920 H.264 (--gl={DEFAULT_GL_BACKEND})", job_id=job_id, env=env)
        out_mp4 = job_dir / f"{job_id}_gh_fallback_1080p.mp4"
        ok_ren, ren_info = _render_and_mux(comp_name, wav_path, out_mp4)
        if not ok_ren:
            raise RuntimeError(ren_info)

        # 6. Contact-Sheet Vision QA
        emit_event(queue_id, "qa", 82, "Running contact-sheet Vision QA (start+5f & mid-beat)", job_id=job_id, env=env)
        qa_dir = job_dir / "qa_frames"
        sheets = build_contact_sheets(_extract_qa_frames(out_mp4, merged_beats, qa_dir), job_dir)
        vision_ran, vision_status, fix_inst = _vision_qa_contact_sheet(sheets, env)
        if vision_ran and vision_status.startswith("VISION_QA_DEFECTS") and fix_inst and not used_fallback:
            prev_tsx = tsx_path.read_text(encoding="utf-8")
            try:
                patched = _generate_tsx(
                    _build_episode_tsx_prompt(comp_name, slug, niche_world, title, hook_badge, merged_beats, timings_payload, photos, recent_info, fix_context=f"Visual QA defect: {fix_inst}"),
                    env,
                )
                tsx_path.write_text(patched, encoding="utf-8")
                if _run_tsc()[0]:
                    cand_mp4 = out_mp4.with_name(out_mp4.stem + "_qafix.mp4")
                    ok_r2, r2_info = _render_and_mux(comp_name, wav_path, cand_mp4)
                    if ok_r2 and cand_mp4.is_file():
                        cand_mp4.replace(out_mp4)
                        ren_info = r2_info
                        sheets = build_contact_sheets(_extract_qa_frames(out_mp4, merged_beats, qa_dir), job_dir)
                    else:
                        cand_mp4.unlink(missing_ok=True)
                        tsx_path.write_text(prev_tsx, encoding="utf-8")
                else:
                    tsx_path.write_text(prev_tsx, encoding="utf-8")
            except Exception as exc:
                tsx_path.write_text(prev_tsx, encoding="utf-8")
                print(f"[GH-FALLBACK WARN] Vision fix pass skipped: {exc}", flush=True)

        # 7. Sources log, SEO Packaging, Cover Frame, Cleanup
        emit_event(queue_id, "packaging", 90, "Extracting sharpest cover frame & generating SEO metadata", job_id=job_id, env=env)
        src_lines = [
            f"JOB_ID: {job_id}",
            f"RUNNER: github_mini_agent ([GH FALLBACK])",
            f"TOPIC: {topic}",
            f"NICHE_WORLD: {niche_world}",
            f"COMPLIANCE: {comp_res['status']} ({comp_res['score']}/100)",
            f"TSX_MODE: {'safe_deterministic_fallback' if used_fallback else 'bespoke_llm_generated'}",
            f"VISION_QA: {vision_status}",
            f"DURATION_SEC: {total_sec:.2f}",
            f"RENDER: {ren_info}",
            "",
            "PHOTOS_USED:",
        ] + [f"- {p['filename']} ({p['source']}): {p['url']}" for p in photos]
        sources_txt = "\n".join(src_lines) + "\n"
        (job_dir / "sources_used.txt").write_text(sources_txt, encoding="utf-8")

        cover_fp = seo_packager.extract_cover_frame(out_mp4, job_dir / "cover_frame.jpg")
        cover_url = seo_packager.upload_cover_to_supabase(cover_fp, job_id, env=env) if cover_fp else ""
        seo_pkg = seo_packager.build_seo_package(
            topic, niche, merged_beats, sources_txt=sources_txt, compliance_result=comp_res, job_dir=job_dir, use_llm=True, env=env,
        )
        seo_packager.cleanup_old_assets(keep_latest=3, protected_job_ids={job_id})

        _record_recent_style(job_id, niche_world, "safe_photo_desk" if used_fallback else "llm_bespoke_desk", [])
        bundle["gh_fallback"] = {"vision_qa": vision_status, "tsx_fallback": used_fallback, "duration_sec": round(total_sec, 2), "compliance_status": comp_res["status"]}
        (job_dir / "audit_bundle.json").write_text(json.dumps(bundle, indent=2, ensure_ascii=False), encoding="utf-8")
        sync_audit_bundle(job_dir / "audit_bundle.json")

        # 8. Temp MP4 upload to Supabase `rendered-videos` (auto-deleted by social_sync.py after publish) + Telegram Upload
        try:
            from scripts.social_sync import upload_temp_video_for_publish
            ok_tmp, tmp_info = upload_temp_video_for_publish(out_mp4, job_id, env=env)
            print(f"[GH-FALLBACK] temp_video_bucket ok={ok_tmp} info={tmp_info[:80]}", flush=True)
        except Exception as tmp_exc:
            print(f"[GH-FALLBACK WARN] temp_video_bucket skipped: {type(tmp_exc).__name__}: {str(tmp_exc)[:160]}", flush=True)

        emit_event(queue_id, "uploading", 95, "Uploading final MP4 to Telegram [GH FALLBACK]", job_id=job_id, env=env)
        mb = round(out_mp4.stat().st_size / (1024 * 1024), 2)
        caption = f"[GH FALLBACK] {seo_pkg['yt_title']}\nPolicy: {comp_res['status']} ({comp_res['score']}) | {total_sec:.1f}s | {mb:.1f} MB | QA: {vision_status}"
        ok_tg, tg_info = send_telegram_video(out_mp4, caption=caption, env=env, width=1080, height=1920, duration=int(round(total_sec)))
        if not ok_tg:
            raise RuntimeError(f"telegram_upload_failed:{tg_info}")

        # Attach Phase 3B inline action buttons when tied to an episode_queue row
        if queue_id and env.get("TELEGRAM_BOT_TOKEN") and env.get("TELEGRAM_CHAT_ID"):
            try:
                httpx.post(
                    f"https://api.telegram.org/bot{env['TELEGRAM_BOT_TOKEN'].strip()}/sendMessage",
                    json={
                        "chat_id": env["TELEGRAM_CHAT_ID"].strip(),
                        "text": f"Queue #{queue_id} actions ({seo_pkg['yt_title']}):",
                        "reply_markup": {
                            "inline_keyboard": [
                                [
                                    {"text": "Approve & Publish", "callback_data": f"eq_approve:{queue_id}"},
                                    {"text": "Schedule", "callback_data": f"eq_schedule:{queue_id}"},
                                ],
                                [
                                    {"text": "Request Edit", "callback_data": f"eq_edit:{queue_id}"},
                                    {"text": "Reject", "callback_data": f"eq_reject:{queue_id}"},
                                ],
                            ]
                        },
                    },
                    timeout=15.0,
                )
            except Exception:
                pass

        if queue_id:
            job_queue.finalize_job(
                queue_id, status=final_status, runner_used="github_mini_agent", job_id=job_id,
                mp4_size_mb=mb, duration_sec=total_sec, cover_frame_url=cover_url,
                seo_json=seo_pkg, compliance_status=comp_res["status"], compliance_json=comp_res, env=env,
            )
        return 0
    except Exception as exc:
        traceback.print_exc()
        err_msg = f"{type(exc).__name__}:{str(exc)[:360]}"
        print(f"[GH-FALLBACK ERROR] {err_msg}", flush=True)
        if queue_id:
            job_queue.mark_failed(queue_id, err_msg, env=env)
        send_telegram_alert(f"[GH FALLBACK] Failed #{queue_id or 'dispatch'}\nTopic: {topic}\nError: {err_msg}", env=env)
        return 1
    finally:
        if hb:
            hb.stop()
        if root_backup and ROOT_TSX.is_file():
            ROOT_TSX.write_text(root_backup, encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser(description="GitHub Actions Mini Coder-Agent Fallback (Phase 3A)")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--queue-id", type=int, default=0)
    ap.add_argument("--topic", default="")
    ap.add_argument("--niche", default="breaking_news")
    args = ap.parse_args()
    env = load_env()
    return run_dry_run(env) if args.dry_run else execute_fallback_job(args, env)


if __name__ == "__main__":
    raise SystemExit(main())
