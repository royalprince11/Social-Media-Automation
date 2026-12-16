"""
V5.1 Custom Dynamic Animated Proof Engine (Gemini SVG+GSAP Codegen -> HyperFrames 1080p@30fps -> Visual Self-Check)
- Fixes SVG xmlns false-positive ban so bespoke animated diagrams actually render!
- Dedicated kinetic stat-focus graphic so data beats NEVER show dummy "VERIFIED MECHANISM" placeholders.
"""
import json
import re
import subprocess
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import httpx
import numpy as np
from PIL import Image

from .config import get_gemini_keys, load_env_file
from .threejs_explainer import MOOD_ACCENTS, _find_ffmpeg, _render_hyperframes_template

SHELL_HTML = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<style>
@font-face{font-family:'Archivo Black';font-weight:400;src:url(fonts/archivo-black-400-normal.woff2) format('woff2')}
@font-face{font-family:'Inter Tight';font-weight:800;src:url(fonts/inter-tight-latin-800-normal.woff2) format('woff2')}
@font-face{font-family:'JetBrains Mono';font-weight:500;src:url(fonts/jetbrains-mono-latin-500-normal.woff2) format('woff2')}
*{margin:0;padding:0;box-sizing:border-box}
html,body,#root{width:1080px;height:1920px;overflow:hidden;background:#050A14;color:#F8FAFC;font-family:'Inter Tight',sans-serif}
.bg-grid{position:absolute;inset:0;background-image:radial-gradient(circle at 50% 38%, __ACCENT__22 0%, transparent 58%), linear-gradient(rgba(148,163,184,0.06) 1px, transparent 1px), linear-gradient(90deg, rgba(148,163,184,0.06) 1px, transparent 1px);background-size:100% 100%, 54px 54px, 54px 54px}
.hdr{position:absolute;top:102px;left:58px;right:58px;z-index:20}
.eyebrow{display:inline-flex;align-items:center;gap:10px;padding:7px 16px;border-radius:999px;background:rgba(8,15,28,0.92);border:1.5px solid __ACCENT__66;font-family:'JetBrains Mono',monospace;font-size:18px;letter-spacing:2px;color:__ACCENT__;text-transform:uppercase;margin-bottom:12px}
.dot{width:9px;height:9px;border-radius:99px;background:__ACCENT__;box-shadow:0 0 12px __ACCENT__}
.title{font-family:'Archivo Black',sans-serif;font-size:50px;line-height:1.06;letter-spacing:0.8px;color:#F8FAFC;text-transform:uppercase}
#stage{position:absolute;left:54px;top:300px;width:972px;height:1060px;overflow:hidden}
__EXTRA_CSS__
</style>
<script src="vendor/gsap.min.js"></script>
</head>
<body>
<div id="root" data-composition-id="main" data-start="0" data-duration="__DURATION__" data-fps="30" data-width="1080" data-height="1920">
<div class="bg-grid"></div>
<div class="hdr">
  <div class="eyebrow"><span class="dot"></span><span>__EYEBROW__</span></div>
  <div class="title">__TITLE__</div>
</div>
<div id="stage">
__STAGE_HTML__
</div>
<script>
(function(){
  const tl = gsap.timeline({ paused: true });
  const ACCENT = "__ACCENT__";
  const SEC = "__SEC__";
  const DUR = __DURATION__;
  try {
__GSAP_JS__
  } catch (err) {
    console.error("V5.1 custom anim error:", err);
  }
  tl.set({}, {}, DUR);
  window.__timelines = window.__timelines || {};
  window.__timelines["main"] = tl;
})();
</script>
</div>
</body></html>
"""


def _esc_html(s: str) -> str:
    return (s or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def _call_gemini_json(prompt: str) -> Tuple[Optional[Dict], str]:
    load_env_file()
    keys = get_gemini_keys()
    last_err = "no_keys"
    for model in ("gemini-2.5-flash", "gemini-2.5-flash-lite"):
        for key in keys[:3]:
            try:
                r = httpx.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}",
                    json={
                        "contents": [{"parts": [{"text": prompt}]}],
                        "generationConfig": {
                            "temperature": 0.3,
                            "maxOutputTokens": 6144,
                            "responseMimeType": "application/json",
                        },
                    },
                    timeout=45,
                )
                if r.status_code == 200:
                    txt = r.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
                    txt = re.sub(r"^```(?:json)?\s*|\s*```$", "", txt, flags=re.S).strip()
                    obj = json.loads(txt)
                    if isinstance(obj, dict):
                        return obj, "ok"
                else:
                    last_err = f"{model}:HTTP_{r.status_code}"
                    if r.status_code in (400, 404):
                        break
            except Exception as exc:
                last_err = f"{model}:{str(exc)[:90]}"
                continue
    return None, last_err


def _is_safe_offline_snippet(html: str, js: str, css: str) -> Tuple[bool, str]:
    # Strip standard harmless SVG XML namespace URIs before checking for external URLs!
    cleaned = re.sub(r"https?://www\.w3\.org/\d+/(?:svg|xlink|xhtml)", "", f"{html}\n{js}\n{css}", flags=re.I)
    blob = cleaned.lower()
    banned = ("http://", "https://", "<img", "<script", "fetch(", "xmlhttprequest", "setinterval(", "requestanimationframe(", "window.location", "document.write")
    for b in banned:
        if b in blob:
            return False, f"banned_token:{b}"
    if len(html.strip()) < 80:
        return False, "html_too_short"
    if len(js.strip()) < 30:
        return False, "js_too_short"
    if "tl." not in js and "gsap." not in js:
        return False, "no_gsap_calls"
    return True, "ok"


def _verify_rendered_frame_not_blank(mp4_path: Path) -> Tuple[bool, str]:
    ff = _find_ffmpeg()
    if not ff or not mp4_path.is_file():
        return False, "missing_mp4"
    best_std = 0.0
    for ts in ("2.4", "3.8"):
        snap = mp4_path.with_suffix(f".chk{ts}.jpg")
        try:
            subprocess.run([ff, "-y", "-ss", ts, "-i", str(mp4_path), "-frames:v", "1", "-q:v", "3", str(snap)], capture_output=True, timeout=20)
            if not snap.is_file():
                continue
            with Image.open(snap).convert("RGB") as im:
                w, h = im.size
                crop = im.crop((int(w * 0.06), int(h * 0.18), int(w * 0.94), int(h * 0.72)))
                arr = np.asarray(crop, dtype=np.float32)
                std = float(arr.std())
                bright_frac = float((arr.max(axis=2) > 45).mean())
                best_std = max(best_std, std)
                if std > 14.0 and bright_frac > 0.03:
                    return True, f"ok(std={std:.1f})"
        except Exception:
            continue
        finally:
            snap.unlink(missing_ok=True)
    return False, f"blank_stage(std={best_std:.1f})"


def _build_stat_focus_fallback(dg: Dict, beat: Dict, accent: str, sec: str) -> Tuple[str, str, str]:
    """Rich animated stat-focus radar/gauge fallback for data beats (ZERO dummy 'VERIFIED MECHANISM' text!)."""
    val = str(dg.get("primary_value") or dg.get("value") or "").strip()
    sub = str(dg.get("subtitle") or dg.get("label") or dg.get("title") or beat.get("lower_third_tag") or "").strip()
    ctx = str(dg.get("context") or dg.get("source") or beat.get("caption_text") or "").strip()[:68]
    if not val:
        m = re.search(r"(\d[\d,\.%+kKmMbB]*)", f"{sub} {ctx}")
        val = m.group(1) if m else "KEY FACT"

    html = f"""
<svg viewBox="0 0 972 1060" width="972" height="1060">
  <defs>
    <radialGradient id="rg" cx="50%" cy="44%" r="48%">
      <stop offset="0%" stop-color="{accent}" stop-opacity="0.28"/>
      <stop offset="100%" stop-color="{accent}" stop-opacity="0"/>
    </radialGradient>
  </defs>
  <circle cx="486" cy="430" r="360" fill="url(#rg)"/>
  <circle id="ringOuter" cx="486" cy="430" r="290" fill="none" stroke="{accent}" stroke-opacity="0.22" stroke-width="4" stroke-dasharray="14 10"/>
  <circle id="ringArc" cx="486" cy="430" r="245" fill="none" stroke="{accent}" stroke-width="14" stroke-linecap="round" stroke-dasharray="1540" stroke-dashoffset="1540" transform="rotate(-90 486 430)"/>
  <circle id="ringInner" cx="486" cy="430" r="205" fill="#081224" stroke="{sec}" stroke-opacity="0.45" stroke-width="3"/>
  <text id="bigVal" x="486" y="458" text-anchor="middle" fill="#F8FAFC" font-family="Archivo Black" font-size="112" opacity="0">{_esc_html(val[:10].upper())}</text>
  <text id="subTxt" x="486" y="520" text-anchor="middle" fill="{sec}" font-family="JetBrains Mono" font-size="26" letter-spacing="2" opacity="0">{_esc_html(sub[:28].upper())}</text>
  <g id="ctxCard" opacity="0">
    <rect x="66" y="790" width="840" height="150" rx="22" fill="#0B162B" stroke="{accent}" stroke-opacity="0.55" stroke-width="2.5"/>
    <rect x="66" y="790" width="10" height="150" rx="5" fill="{sec}"/>
    <text x="110" y="845" fill="{accent}" font-family="JetBrains Mono" font-size="21" letter-spacing="2">VERIFIED DATA POINT</text>
    <text x="110" y="902" fill="#F8FAFC" font-family="Inter Tight" font-size="31" font-weight="800">{_esc_html(ctx[:42].upper())}</text>
  </g>
</svg>
"""
    js = """
tl.to("#ringArc", { attr: { "stroke-dashoffset": 180 }, duration: 1.5, ease: "power3.out" }, 0.15);
tl.to("#ringOuter", { rotation: 45, transformOrigin: "486px 430px", duration: 4.5, ease: "none" }, 0);
tl.fromTo("#bigVal", { opacity: 0, scale: 0.72, transformOrigin: "486px 430px" }, { opacity: 1, scale: 1, duration: 0.75, ease: "back.out(1.7)" }, 0.35);
tl.fromTo("#subTxt", { opacity: 0, y: 20 }, { opacity: 1, y: 0, duration: 0.55, ease: "power2.out" }, 0.85);
tl.fromTo("#ctxCard", { opacity: 0, y: 36 }, { opacity: 1, y: 0, duration: 0.65, ease: "power3.out" }, 1.25);
"""
    return html, js, ""


def _build_steps_fallback(steps: List[Dict], beat: Dict, accent: str, sec: str) -> Tuple[str, str, str]:
    """Clean animated flow fallback derived strictly from real beat content (ZERO dummy strings)."""
    clean: List[Tuple[str, str]] = []
    for i, st in enumerate((steps or [])[:3]):
        if isinstance(st, dict):
            tag = re.sub(r"^0?\d+\s*[-:.]?\s*", "", str(st.get("tag") or f"STEP 0{i+1}").strip())
            txt = str(st.get("text") or st.get("label") or "").strip()
            if txt:
                clean.append((tag[:20], txt[:34]))
    if not clean:
        return _build_stat_focus_fallback(beat.get("data_graphic") or {}, beat, accent, sec)

    ys = [200, 500, 800][: len(clean)]
    nodes_svg = []
    js_lines = [f'tl.to("#spine", {{ attr: {{ y2: {ys[-1] + 20} }}, duration: 1.3, ease: "power2.inOut" }}, 0.15);']
    for i, ((tag, txt), y) in enumerate(zip(clean, ys)):
        col = sec if i == len(clean) - 1 else accent
        nodes_svg.append(
            f'<g id="n{i}" opacity="0">'
            f'  <circle cx="112" cy="{y}" r="34" fill="#0A1426" stroke="{col}" stroke-width="5"/>'
            f'  <text x="112" y="{y + 10}" text-anchor="middle" fill="{col}" font-family="JetBrains Mono" font-size="26" font-weight="700">0{i+1}</text>'
            f'  <rect x="180" y="{y - 82}" width="750" height="164" rx="22" fill="#0B162B" stroke="{col}" stroke-opacity="0.55" stroke-width="2.5"/>'
            f'  <rect x="180" y="{y - 82}" width="10" height="164" rx="5" fill="{col}"/>'
            f'  <text x="220" y="{y - 26}" fill="{col}" font-family="JetBrains Mono" font-size="22" letter-spacing="2">{_esc_html(tag.upper())}</text>'
            f'  <text x="220" y="{y + 34}" fill="#F8FAFC" font-family="Inter Tight" font-size="36" font-weight="800">{_esc_html(txt.upper())}</text>'
            f'</g>'
        )
        js_lines.append(f'tl.fromTo("#n{i}", {{ opacity: 0, x: 48 }}, {{ opacity: 1, x: 0, duration: 0.65, ease: "power3.out" }}, {0.35 + i * 0.85:.2f});')

    html = (
        '<svg viewBox="0 0 972 1060" width="972" height="1060">'
        f'<line id="spine" x1="112" y1="160" x2="112" y2="160" stroke="{accent}" stroke-width="6" stroke-linecap="round"/>'
        + "\n".join(nodes_svg)
        + "</svg>"
    )
    return html, "\n".join(js_lines), ""


def render_custom_gsap_explainer(
    beat: Dict,
    topic: str,
    out_mp4: Path,
    mood: str = "cyan_tech",
    duration_sec: float = 5.2,
) -> Tuple[bool, str]:
    """Generate and render a bespoke, topic-specific SVG+GSAP animated explainer."""
    accent, sec = MOOD_ACCENTS.get(mood, ("#38BDF8", "#FACC15"))
    ex = beat.get("explainer_3d") if isinstance(beat.get("explainer_3d"), dict) else {}
    md = beat.get("mechanism_diagram") if isinstance(beat.get("mechanism_diagram"), dict) else {}
    dg = beat.get("data_graphic") if isinstance(beat.get("data_graphic"), dict) else {}

    eyebrow = str(ex.get("eyebrow") or md.get("eyebrow") or ("VERIFIED DATA" if dg else "ANIMATED MECHANISM")).upper()[:26]
    title = str(ex.get("title") or md.get("title") or dg.get("title") or beat.get("lower_third_tag") or "HOW IT WORKS").upper()[:32]
    steps = ex.get("callouts") or md.get("steps") or dg.get("points") or []
    rationale = str(beat.get("visual_rationale") or "")
    caption = str(beat.get("caption_text") or "")

    prompt = f"""You are a world-class Vox / 3Blue1Brown / FactTechz broadcast motion-graphics designer.
Design a BESPOKE, visually rich animated inline SVG + GSAP 3.12 explainer inside a 972x1060 container (`#stage`) specifically illustrating THIS beat:
- TOPIC: {topic}
- TITLE: {title}
- SPOKEN LINE: {caption}
- VISUAL GOAL: {rationale}
- STEPS: {json.dumps(steps, ensure_ascii=False)}
- DATA OBJECT: {json.dumps(dg, ensure_ascii=False)}
- COLORS: Dark bg `#050A14`, Primary Accent `{accent}`, Secondary `{sec}`, Danger `#EF4444`, Panel `#0C172B`, White `#F8FAFC`, Muted `#94A3B8`.
- LOADED FONTS: `'Archivo Black'`, `'Inter Tight'`, `'JetBrains Mono'`.

MANDATORY VISUAL RULES:
1. Draw an actual TOPIC-SPECIFIC VISUAL SCHEMATIC / METAPHOR inside `<svg viewBox="0 0 972 1060" width="972" height="1060">` (e.g., for naval mines: hull cross-section + tethered underwater mine + shockwave rings + pressure arrows; for oil chokepoint: narrow strait channel + tanker icons + animated 25% global oil radial gauge; for code/science: terminal comparison or molecular reaction diagram). NEVER draw 3 plain identical stacked text rectangles!
2. Keep ALL graphics & text cleanly inside `x: 24..948, y: 24..1010`, large legible typography (`>= 24px`), zero overlapping text labels.
3. Animate elements step-by-step on the existing GSAP timeline `tl` from `0` to `{duration_sec - 0.6:.1f}s` (use `tl.fromTo`, `tl.to`, `strokeDashoffset` path drawing, glowing pulse rings, animated arrows, counter tweens).
4. Pure inline SVG + GSAP JS only — NO external URLs, NO `<img>`, NO `fetch`, NO `setInterval`.

Return ONLY valid JSON:
{{
  "stage_html": "<svg viewBox=\\"0 0 972 1060\\" width=\\"972\\" height=\\"1060\\">...</svg>",
  "extra_css": "",
  "gsap_js": "tl.fromTo(...);"
}}"""

    for attempt in range(2):
        gen, g_err = _call_gemini_json(prompt)
        if not gen:
            print(f"    [V5.1-CustomAnim try {attempt+1}] gemini_fail: {g_err}", flush=True)
            continue
        stage_html = str(gen.get("stage_html") or "").strip()
        extra_css = str(gen.get("extra_css") or "").strip()
        gsap_js = str(gen.get("gsap_js") or "").strip()
        ok_safe, why_safe = _is_safe_offline_snippet(stage_html, gsap_js, extra_css)
        if not ok_safe:
            print(f"    [V5.1-CustomAnim try {attempt+1}] rejected: {why_safe}", flush=True)
            continue

        full_html = (
            SHELL_HTML
            .replace("__ACCENT__", accent)
            .replace("__SEC__", sec)
            .replace("__EYEBROW__", _esc_html(eyebrow))
            .replace("__TITLE__", _esc_html(title))
            .replace("__EXTRA_CSS__", extra_css)
            .replace("__STAGE_HTML__", stage_html)
            .replace("__GSAP_JS__", gsap_js)
        )
        ok, src = _render_hyperframes_template(full_html, {}, duration_sec, out_mp4, three=False)
        if ok:
            ok_v, why_v = _verify_rendered_frame_not_blank(out_mp4)
            if ok_v:
                return True, f"v51_custom_gsap(try{attempt+1},{why_v})"
            print(f"    [V5.1-CustomAnim try {attempt+1}] visual_check_fail: {why_v}", flush=True)
        else:
            print(f"    [V5.1-CustomAnim try {attempt+1}] hf_render_fail: {src[:120]}", flush=True)
        out_mp4.unlink(missing_ok=True)

    # Smart data-aware fallback (Stat-Focus Radial Gauge for data beats, real steps for mechanism beats — NEVER dummy text!)
    if dg and not steps:
        fb_html, fb_js, fb_css = _build_stat_focus_fallback(dg, beat, accent, sec)
        fb_tag = "v51_stat_gauge_fallback"
    else:
        fb_html, fb_js, fb_css = _build_steps_fallback(steps, beat, accent, sec)
        fb_tag = "v51_steps_fallback"

    full_fb = (
        SHELL_HTML
        .replace("__ACCENT__", accent)
        .replace("__SEC__", sec)
        .replace("__EYEBROW__", _esc_html(eyebrow))
        .replace("__TITLE__", _esc_html(title))
        .replace("__EXTRA_CSS__", fb_css)
        .replace("__STAGE_HTML__", fb_html)
        .replace("__GSAP_JS__", fb_js)
    )
    ok_fb, src_fb = _render_hyperframes_template(full_fb, {}, duration_sec, out_mp4, three=False)
    if ok_fb:
        return True, fb_tag
    return False, f"dyn_anim_failed:{src_fb}"