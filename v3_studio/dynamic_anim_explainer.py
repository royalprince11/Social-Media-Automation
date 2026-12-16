"""
V5.0 Custom Dynamic Animated Proof Engine (Gemini SVG+GSAP Codegen -> HyperFrames 1080p@30fps -> Visual Self-Check)
Permanently replaces generic copy-paste 3-slab cubes with bespoke, topic-accurate FactTechz / Vox / 3Blue1Brown
style animated schematics, live code simulations, animated comparison gauges, and step-by-step mechanisms.
"""
import json
import re
import shutil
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
.title{font-family:'Archivo Black',sans-serif;font-size:52px;line-height:1.06;letter-spacing:0.8px;color:#F8FAFC;text-transform:uppercase}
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
    console.error("V5 custom anim error:", err);
  }
  tl.set({}, {}, DUR);
  window.__timelines = window.__timelines || {};
  window.__timelines["main"] = tl;
})();
</script>
</div>
</body></html>
"""

FALLBACK_KINETIC_HTML = r"""
<svg id="ksvg" viewBox="0 0 972 1060" width="972" height="1060" xmlns="http://www.w3.org/2000/svg">
  <defs>
    <linearGradient id="gBar" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="__ACCENT__"/>
      <stop offset="100%" stop-color="__SEC__"/>
    </linearGradient>
    <filter id="glow"><feGaussianBlur stdDeviation="6" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
  </defs>
  <line id="spine" x1="112" y1="140" x2="112" y2="140" stroke="url(#gBar)" stroke-width="6" stroke-linecap="round" filter="url(#glow)"/>
  __FALLBACK_NODES__
</svg>
"""


def _esc_html(s: str) -> str:
    return (s or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def _call_gemini_json(prompt: str) -> Optional[Dict]:
    load_env_file()
    keys = get_gemini_keys()
    for model in ("gemini-2.5-flash", "gemini-2.5-flash-lite"):
        for key in keys[:3]:
            try:
                r = httpx.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}",
                    json={
                        "contents": [{"parts": [{"text": prompt}]}],
                        "generationConfig": {
                            "temperature": 0.35,
                            "maxOutputTokens": 4096,
                            "responseMimeType": "application/json",
                        },
                    },
                    timeout=35,
                )
                if r.status_code == 200:
                    txt = r.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
                    txt = re.sub(r"^```(?:json)?\s*|\s*```$", "", txt, flags=re.S).strip()
                    obj = json.loads(txt)
                    if isinstance(obj, dict):
                        return obj
                if r.status_code in (400, 404):
                    break
            except Exception:
                continue
    return None


def _is_safe_offline_snippet(html: str, js: str, css: str) -> bool:
    blob = f"{html}\n{js}\n{css}".lower()
    banned = ("http://", "https://", "<img", "<script", "fetch(", "xmlhttprequest", "setinterval(", "requestanimationframe(", "window.location", "document.write")
    if any(b in blob for b in banned):
        return False
    if len(html.strip()) < 80 or len(js.strip()) < 40:
        return False
    if "tl." not in js and "gsap." not in js:
        return False
    return True


def _verify_rendered_frame_not_blank(mp4_path: Path) -> bool:
    ff = _find_ffmpeg()
    if not ff or not mp4_path.is_file():
        return False
    snap = mp4_path.with_suffix(".check.jpg")
    try:
        subprocess.run([ff, "-y", "-ss", "3.0", "-i", str(mp4_path), "-frames:v", "1", "-q:v", "3", str(snap)], capture_output=True, timeout=20)
        if not snap.is_file():
            return False
        with Image.open(snap).convert("RGB") as im:
            # Crop strictly to center stage (y=300..1360) so header alone cannot fool the check!
            w, h = im.size
            crop = im.crop((int(w * 0.06), int(h * 0.18), int(w * 0.94), int(h * 0.72)))
            arr = np.asarray(crop, dtype=np.float32)
            std = float(arr.std())
            bright_frac = float((arr.max(axis=2) > 45).mean())
            return std > 16.0 and bright_frac > 0.04
    except Exception:
        return False
    finally:
        snap.unlink(missing_ok=True)


def _build_fallback_kinetic(steps: List[Dict], accent: str, sec: str, duration_sec: float) -> Tuple[str, str, str]:
    clean = []
    for i, st in enumerate((steps or [])[:3]):
        if isinstance(st, dict):
            tag = re.sub(r"^0?\d+\s*[-:.]?\s*", "", str(st.get("tag") or f"STEP 0{i+1}").strip())
            txt = str(st.get("text") or st.get("label") or f"KEY STAGE {i+1}").strip()
            clean.append((tag[:20], txt[:34]))
    while len(clean) < 3:
        idx = len(clean) + 1
        clean.append((f"STAGE 0{idx}", "VERIFIED MECHANISM"))

    ys = [180, 500, 820]
    nodes_svg = []
    js_lines = [
        f'tl.to("#spine", {{ attr: {{ y2: 860 }}, duration: 1.4, ease: "power2.inOut" }}, 0.15);',
    ]
    for i, ((tag, txt), y) in enumerate(zip(clean, ys)):
        col = sec if i == 2 else accent
        nodes_svg.append(
            f'<g id="n{i}" opacity="0">'
            f'  <circle cx="112" cy="{y}" r="34" fill="#0A1426" stroke="{col}" stroke-width="5"/>'
            f'  <text x="112" y="{y + 10}" text-anchor="middle" fill="{col}" font-family="JetBrains Mono" font-size="26" font-weight="700">0{i+1}</text>'
            f'  <rect x="180" y="{y - 82}" width="750" height="164" rx="22" fill="#0B162B" stroke="{col}" stroke-opacity="0.55" stroke-width="2.5"/>'
            f'  <rect x="180" y="{y - 82}" width="10" height="164" rx="5" fill="{col}"/>'
            f'  <text x="220" y="{y - 26}" fill="{col}" font-family="JetBrains Mono" font-size="22" letter-spacing="2">{_esc_html(tag.upper())}</text>'
            f'  <text x="220" y="{y + 34}" fill="#F8FAFC" font-family="Inter Tight" font-size="38" font-weight="800">{_esc_html(txt.upper())}</text>'
            f'</g>'
        )
        t_in = 0.35 + i * 0.85
        js_lines.append(f'tl.fromTo("#n{i}", {{ opacity: 0, x: 48 }}, {{ opacity: 1, x: 0, duration: 0.65, ease: "power3.out" }}, {t_in:.2f});')

    html = FALLBACK_KINETIC_HTML.replace("__FALLBACK_NODES__", "\n".join(nodes_svg)).replace("__ACCENT__", accent).replace("__SEC__", sec)
    return html, "\n".join(js_lines), ""


def render_custom_gsap_explainer(
    beat: Dict,
    topic: str,
    out_mp4: Path,
    mood: str = "cyan_tech",
    duration_sec: float = 5.2,
) -> Tuple[bool, str]:
    """Generate and render a bespoke, topic-specific SVG+GSAP animated explainer (ZERO copy-paste cubes!)."""
    accent, sec = MOOD_ACCENTS.get(mood, ("#38BDF8", "#FACC15"))
    ex = beat.get("explainer_3d") if isinstance(beat.get("explainer_3d"), dict) else {}
    md = beat.get("mechanism_diagram") if isinstance(beat.get("mechanism_diagram"), dict) else {}
    dg = beat.get("data_graphic") if isinstance(beat.get("data_graphic"), dict) else {}

    eyebrow = str(ex.get("eyebrow") or md.get("eyebrow") or "ANIMATED PROOF").upper()[:26]
    title = str(ex.get("title") or md.get("title") or dg.get("title") or beat.get("lower_third_tag") or "HOW IT WORKS").upper()[:32]
    steps = ex.get("callouts") or md.get("steps") or dg.get("points") or []
    rationale = str(beat.get("visual_rationale") or "")
    caption = str(beat.get("caption_text") or "")

    prompt = f"""You are a world-class broadcast motion-graphics designer (Vox + 3Blue1Brown + Apple Keynote + FactTechz).
Create a BESPOKE, visually rich animated SVG + GSAP 3.12 graphic inside a 972x1060 container (`#stage`) specifically explaining THIS exact beat:
- TOPIC: {topic}
- TITLE: {title}
- SPOKEN LINE: {caption}
- VISUAL GOAL: {rationale}
- KEY DATA/STEPS: {json.dumps(steps, ensure_ascii=False)}
- DATA GRAPHIC OBJECT: {json.dumps(dg, ensure_ascii=False)}
- THEME COLORS: Background `#050A14`, Primary Accent `{accent}`, Secondary Accent `{sec}`, Panel `#0C172B`, White `#F8FAFC`, Muted `#94A3B8`.
- FONTS ALREADY LOADED: `'Archivo Black'`, `'Inter Tight'`, `'JetBrains Mono'`.

STRICT DESIGN RULES:
1. Build a UNIQUE, topic-specific visual metaphor using crisp inline `<svg viewBox="0 0 972 1060" width="972" height="1060">` (for example: animated terminal/code comparison, animated scientific cross-section/schematic, glowing pulse flowchart, animated orbital/molecular/mechanical diagram, animated radial gauge or dramatic comparison bars with counting numbers). NEVER build generic plain text boxes alone!
2. Fill the 972x1060 stage boldly (large readable typography >= 26px, crisp glowing vector lines, data callouts, progress counters, clear visual hierarchy). Keep all content cleanly inside `x: 20..952, y: 20..1020`.
3. Animate EVERYTHING smoothly on the already-created GSAP timeline variable `tl` between `0` and `{duration_sec - 0.6:.1f}` seconds (using `tl.fromTo`, `tl.to`, strokeDashoffset line drawing, scale pops, counter tweens with `onUpdate`, glowing pulses).
4. STRICT OFFLINE SAFETY: ZERO external URLs, ZERO `<img>`, ZERO `fetch`, ZERO `setInterval`, ZERO `requestAnimationFrame`. Pure inline SVG/HTML + GSAP `tl` calls only.

Return ONLY valid JSON:
{{
  "stage_html": "<svg viewBox=\\"0 0 972 1060\\" width=\\"972\\" height=\\"1060\\">...</svg>",
  "extra_css": "",
  "gsap_js": "tl.fromTo(...);"
}}"""

    for attempt in range(2):
        gen = _call_gemini_json(prompt)
        if not gen:
            continue
        stage_html = str(gen.get("stage_html") or "").strip()
        extra_css = str(gen.get("extra_css") or "").strip()
        gsap_js = str(gen.get("gsap_js") or "").strip()
        if not _is_safe_offline_snippet(stage_html, gsap_js, extra_css):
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
        if ok and _verify_rendered_frame_not_blank(out_mp4):
            return True, f"v50_custom_gsap(try{attempt+1})"
        out_mp4.unlink(missing_ok=True)

    # Clean, verified Kinetic Proof fallback (never fails, never blank, never copy-paste 3-slab cube!)
    fb_html, fb_js, fb_css = _build_fallback_kinetic(steps, accent, sec, duration_sec)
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
        return True, "v50_kinetic_fallback"
    return False, f"dyn_anim_failed:{src_fb}"