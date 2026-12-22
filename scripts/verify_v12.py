"""Automated v12 Regression Guard Suite (Zero paid API calls, runs in <10s)."""
from __future__ import annotations

import inspect
import os
import re
import sys
import tempfile
import warnings
import wave
from pathlib import Path

from PIL import Image, ImageDraw

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from boardroom_engine import editorial_renderer as er
from boardroom_engine.animations_1600 import match_scenario_animation
from boardroom_engine.niche_sources import get_niche_source_config, list_all_niches, load_health_cache
from boardroom_engine.templates_250 import pick_video_profile
from v2_studio.voice_engine import (
    SAMPLE_RATE,
    _build_beat_captions,
    _ensure_devanagari_lead,
    ensure_phase3_sfx_assets,
    normalize_tts_hindi,
    resolve_gemini_voice_name,
)


def main() -> int:
    # 1. Zero banned services enabled/recommended in ANTIGRAVITY_UPGRADE_PLAN.md & Sarvam blocked by default
    plan_txt = (ROOT_DIR / "ANTIGRAVITY_UPGRADE_PLAN.md").read_text(encoding="utf-8")
    banned = re.findall(r"sarvam|elevenlabs|pexels|pixabay|firecrawl", plan_txt, re.I)
    assert not banned, f"Banned services found in plan: {banned}"
    ve_src = inspect.getsource(sys.modules["v2_studio.voice_engine"].synthesize_v2_audio)
    assert 'FORCE_PAID_SARVAM' in ve_src and 'FORCE_PAID_ELEVENLABS' in ve_src, "Sarvam/ElevenLabs hard guard missing!"
    print("[PASS] 1. Zero banned services in plan + Sarvam/ElevenLabs hard-guarded in voice_engine")

    # 2. _infer_location regression guards
    loc1 = er._infer_location("", "", "", "James Webb space telescope in orbit", "In orbit", "")
    assert loc1[0] != "Mumbai", f"orbit->Mumbai bug regressed: {loc1}"
    loc2 = er._infer_location("", "", "", "Scientists observe distant galaxy", "Observe sky", "")
    assert loc2[0] != "Mumbai", f"observe->Mumbai bug regressed: {loc2}"
    loc3 = er._infer_location("", "", "", "Worldwide health emergency sleep", "Sleep crisis", "")
    assert "Hatton" not in loc3[0] and loc3[0] != "India" and loc3 == ("", "", []), f"Worldwide health false geo: {loc3}"
    loc4 = er._infer_location("", "", "", "1983 Cricket World Cup at Lord's London", "Lord's Final", "")
    assert "Lord's" in loc4[0], f"Expected Lord's, London, got: {loc4}"
    loc5 = er._infer_location("", "", "", "Theranos Silicon Valley Palo Alto", "Silicon Valley", "")
    assert loc5[0] == "Silicon Valley", f"Expected Silicon Valley, got: {loc5}"
    loc6 = er._infer_location("", "", "", "Quantum computer in Helsinki Finland", "Helsinki Lab", "")
    assert loc6[0] == "Helsinki", f"Expected Helsinki, got: {loc6}"
    print("[PASS] 2. _infer_location guards (6/6 passed)")

    # 3. Dummy chart & bad label guards
    a1, e1 = er._resolve_beat_archetype("horizontal_bar_vs", "compare", 2, {"compare_bars": [{"label": "HUBBLE", "value": "0"}, {"label": "WEBB", "value": "0"}]}, True, False)
    assert a1 == "split_compare", f"HUBBLE 0 vs WEBB 0 expected split_compare, got {a1}"
    a2, e2 = er._resolve_beat_archetype("horizontal_bar_vs", "compare", 3, {"compare_bars": [{"label": "CLASSICAL", "value": "0"}, {"label": "QUANTUM", "value": "0"}]}, True, False)
    assert a2 == "split_compare", f"CLASSICAL 0 vs QUANTUM 0 expected split_compare, got {a2}"
    a3, _ = er._resolve_beat_archetype("concept_vs", "compare", 4, {"compare_items": []}, True, False)
    assert a3 in ("proof_card", "real_photo"), f"Empty concept_vs should not stay concept_vs: {a3}"
    a4, _ = er._resolve_beat_archetype("calendar_blocks", "timeline", 5, {"stat_value": "", "items": []}, True, False)
    assert a4 in ("proof_card", "real_photo"), f"Empty calendar_blocks should not stay calendar_blocks: {a4}"
    a5, _ = er._resolve_beat_archetype("web_evidence", "proof", 6, {}, True, False)
    assert a5 == "proof_card", f"web_evidence with photo should map to proof_card: {a5}"
    m_blood = match_scenario_animation("1 drop blood volume test", slot="data", beat_idx=1)
    assert m_blood["scenario"] != "finance_cut" and m_blood["label"] != "RATE CUT", f"Blood drop matched finance_cut: {m_blood}"
    print("[PASS] 3. Dummy chart & bad label guards (6/6 passed)")

    # 4. normalize_tts_hindi (Latin transliteration, possessives, digit-by-digit decimals, acronyms, accent lock)
    sv = _ensure_devanagari_lead(normalize_tts_hindi("Silicon Valley's सबसे बड़ा धोखा"))
    assert re.search(r"[\u0900-\u097F]", sv.split()[0]), f"First word not Devanagari: {sv}"
    assert not re.search(r"[A-Za-z]", sv), f"Stray Latin left in TTS text: {sv}"
    assert normalize_tts_hindi("5.25%") == "पाँच पॉइंट दो पाँच प्रतिशत", normalize_tts_hindi("5.25%")
    assert normalize_tts_hindi("6.00%") == "छह प्रतिशत", normalize_tts_hindi("6.00%")
    assert normalize_tts_hindi("5.50%") == "पाँच पॉइंट पाँच प्रतिशत", normalize_tts_hindi("5.50%")
    assert normalize_tts_hindi("66-1") == "छियासठ से एक", normalize_tts_hindi("66-1")
    assert "बेसिस पॉइंट्स" in normalize_tts_hindi("50 bps"), normalize_tts_hindi("50 bps")
    assert normalize_tts_hindi("₹30L") == "तीस लाख रुपये", normalize_tts_hindi("₹30L")
    assert normalize_tts_hindi("$9B") == "नौ बिलियन डॉलर", normalize_tts_hindi("$9B")
    for abbr, exp in (("RBI", "आर बी आई"), ("EMI", "ई एम आई"), ("ISRO", "इसरो"), ("SDF", "एस डी एफ"), ("MSF", "एम एस एफ"), ("UPI", "यू पी आई"), ("GST", "जी एस टी")):
        got = normalize_tts_hindi(abbr)
        assert got == exp, f"{abbr} -> {got!r} != {exp!r}"
    fy = normalize_tts_hindi("FY 2024-25 data")
    assert "2024-25" in fy and "से" not in fy, f"FY 2024-25 mangled: {fy}"
    print("[PASS] 4. normalize_tts_hindi transliteration, decimals, acronyms & FY guard (all passed)")

    # 5. Deduplication + Pillow 14 zero DeprecationWarning
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always", DeprecationWarning)
        with tempfile.TemporaryDirectory() as td:
            tp = Path(td)
            im = Image.new("RGB", (600, 600), (24, 36, 72))
            dr = ImageDraw.Draw(im)
            dr.rectangle([100, 100, 500, 500], fill=(220, 160, 40))
            dr.ellipse([200, 180, 400, 380], fill=(30, 30, 30))
            p_orig = tp / "orig.jpg"
            p_crop = tp / "crop.jpg"
            p_diff = tp / "diff.jpg"
            im.save(p_orig, "JPEG", quality=95)
            # Slightly cropped + resized copy (simulates Elizabeth Holmes re-crop)
            im.crop((35, 35, 565, 565)).resize((420, 420)).save(p_crop, "JPEG", quality=84)
            im2 = Image.new("RGB", (600, 600), (230, 230, 220))
            ImageDraw.Draw(im2).polygon([(50, 50), (550, 200), (150, 550)], fill=(15, 110, 40))
            im2.save(p_diff, "JPEG", quality=95)
            uh, udh = set(), []
            d1, s1, h1 = er._is_duplicate_photo_hash(p_orig, uh, udh)
            assert not d1
            er._register_photo_hash(s1, h1, uh, udh)
            d2, _, _ = er._is_duplicate_photo_hash(p_crop, uh, udh)
            assert d2, "Cropped/resized duplicate photo slipped past center-crop dHash!"
            d3, _, _ = er._is_duplicate_photo_hash(p_diff, uh, udh)
            assert not d3, "Distinct photo falsely flagged as duplicate!"
        dep_warns = [w for w in caught if issubclass(w.category, DeprecationWarning) and "getdata" in str(w.message)]
        assert not dep_warns, f"Pillow getdata DeprecationWarning emitted: {dep_warns}"
    print("[PASS] 5. Center-crop dHash dedupe + zero Pillow getdata DeprecationWarning")

    # 6. Niche sources + health cache
    niches = list_all_niches()
    assert len(niches) >= 14, f"Expected >=14 niches, got {len(niches)}"
    hc = load_health_cache()
    assert hc.get("skipped_domains"), "source_health_cache.json missing/empty"
    print(f"[PASS] 6. niche_sources ({len(niches)} niches) + health cache ({len(hc.get('skipped_domains',[]))} skipped domains)")

    # 7. Caption sync check (mirrors spoken Devanagari text, NOT unrelated English summary)
    spoken = "सोचिए... एक ही रात में आर बी आई ने बड़ा फैसला ले लिया।"
    segs = _build_beat_captions(spoken, 0.0, 4.0, fps=30)
    joined_caps = " ".join(w["text"] for s in segs for w in s["words"])
    assert "सोचिए" in joined_caps and "आर" in joined_caps and "फैसला" in joined_caps, f"Captions did not mirror spoken Hindi: {joined_caps}"
    assert "।" not in joined_caps, f"Danda leaked into caption pills: {joined_caps}"
    print(f"[PASS] 7. Caption sync ({len(segs)} pills): {joined_caps}")

    # 8. All 4 SFX WAVs exist and are non-empty + 5 BGM tracks mapped
    sfx_map = ensure_phase3_sfx_assets()
    for fn, fp in sfx_map.items():
        assert fp.is_file() and fp.stat().st_size > 2000, f"SFX missing/empty: {fp}"
        with wave.open(str(fp), "rb") as wf:
            assert wf.getframerate() == SAMPLE_RATE and wf.getnframes() > 100
    bgm_dir = ROOT_DIR / "assets" / "bgm" / "generated_v2"
    picked_bgms = {
        er._pick_bgm_for_profile("crime_mystery", "scam", "newspaper_noir", "noir_dossier"),
        er._pick_bgm_for_profile("sports_win", "IPL match", "", "modern_creator"),
        er._pick_bgm_for_profile("tech_ai", "AI chip", "", "apple_bento"),
        er._pick_bgm_for_profile("geopolitics", "missile crisis", "", "newsroom_split"),
        er._pick_bgm_for_profile("finance_econ", "budget", "", "newsroom_split"),
    }
    for bname in picked_bgms:
        assert (bgm_dir / f"{bname}.mp3").is_file(), f"Mapped BGM missing: {bname}.mp3"
    assert len(picked_bgms) == 5, f"Expected all 5 BGM tracks used, got {picked_bgms}"
    print(f"[PASS] 8. SFX WAVs (4/4 OK) + all 5 BGM tracks mapped distinctly: {sorted(picked_bgms)}")

    # 9. Distinct 7-niche profiles
    probes = [
        ("tech_ai", "AI chip"), ("space_science", "ISRO rocket"),
        ("health_medical", "brain sleep"), ("sports_win", "cricket IPL"),
        ("finance_econ", "RBI repo"), ("historical_docu", "1989 rescue"),
        ("crime_mystery", "fraud scam"),
    ]
    prof_pairs = {(pick_video_profile(m, t)["architecture"], pick_video_profile(m, t)["palette_id"]) for m, t in probes}
    assert len(prof_pairs) == 7, f"7 niche profiles collided: {prof_pairs}"
    print("[PASS] 9. 7/7 distinct niche profiles verified")

    # 10. v13 Master styles, non-repeating stage effects, SEBI label fix & honest SRE/Vision guards
    sebi_anim = match_scenario_animation("SEBI warns investors against unregulated real estate platforms", slot="hook", beat_idx=0)
    assert sebi_anim["id"] != "home_loan" and sebi_anim["label"] != "HOME LOAN", f"SEBI matched HOME LOAN: {sebi_anim}"
    seen_masters = {
        pick_video_profile("tech_ai", "AI model")["master_style"],
        pick_video_profile("crime_mystery", "fraud scam")["master_style"],
        pick_video_profile("finance_econ", "GDP outlook")["master_style"],
        pick_video_profile("sports_win", "cricket IPL")["master_style"],
        pick_video_profile("breaking_news", "SEBI warns investors")["master_style"],
    }
    assert seen_masters == {"docu_kinetic", "newspaper_noir", "briefing_finance", "pulse_sports", "newspaper_cream"}, f"Missing master styles: {seen_masters}"
    for ms in seen_masters:
        prev_fx = ""
        for bi in range(12):
            fx = er._select_stage_effect(ms, bi, "real_photo" if bi % 3 else "proof_card", True, bi in (2, 7), prev_fx)
            assert fx != prev_fx, f"Duplicate consecutive stage_effect {fx} at beat {bi} in {ms}"
            prev_fx = fx
    v_src = inspect.getsource(sys.modules["boardroom_engine.brains"].verify_image_with_vision)
    assert "vision_rate_limited" in v_src and '"approved": False' in v_src, "Vision QA 429 blind-approval leak still present!"
    from boardroom_engine import cutout_helper as _ch
    assert hasattr(_ch, "generate_subject_cutout")
    print("[PASS] 10. v13 guards: 5 master styles, non-repeating stage effects, SEBI!=HOME LOAN, Vision 429 guard, cutout_helper OK")
    print("\nALL v12 + v13 REGRESSION GUARDS PASSED!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
