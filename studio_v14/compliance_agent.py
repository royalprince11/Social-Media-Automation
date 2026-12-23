"""Social Media Policy & Compliance Agent (Pre-Render / Pre-Publish Gate).

Protects channels against copyright strikes, demonetization, defamation claims,
and repetitive/inauthentic AI channel flags using:
  1. Deterministic hard rules (stock watermarks, unattributed accusations, dev text,
     repetitive style/topic overlap, safety & financial/medical advice checks).
  2. Optional free LLM nuance check via `boardroom_engine.brains.call_agent_json`.

HONESTY NOTE:
  No automated compliance agent can guarantee 100% immunity from YouTube/Instagram
  enforcement or copyright claims. This gate materially lowers policy risk and
  ensures accurate synthetic-media disclosures and source attribution.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from boardroom_engine.brains import call_agent_json, load_env  # noqa: E402

RECENT_STYLES_FILE = ROOT_DIR / "studio_v14" / "recent_styles.json"

DISCLAIMER_TEXT = (
    "Automated policy review reduces risk but cannot guarantee 100% immunity "
    "from YouTube/Instagram enforcement or manual copyright claims."
)

WATERMARK_BLOCK_RE = re.compile(
    r"(?<![a-z0-9])(gettyimages|getty|shutterstock|alamy|istockphoto|istock|dreamstime|"
    r"123rf|depositphotos|vecteezy|pond5|corbis|agefotostock|watermark(?:ed)?)(?![a-z0-9])",
    re.I,
)
ALLOWED_SOURCE_RE = re.compile(
    r"(wikimedia|wikipedia|nasa\.gov|isro\.gov\.in|pib\.gov\.in|rbi\.org\.in|sebi\.gov\.in|"
    r"openverse|archive\.org|loc\.gov|cc[- ]?by|public domain|local_generated|synthesized|"
    r"reuters|apnews|bbc|thehindu|indianexpress|livemint|economictimes|moneycontrol|"
    r"business-standard|ndtv|hindustantimes|timesofindia|ani|pti|gov\.in|nic\.in|press)",
    re.I,
)
ACCUSATION_RE = re.compile(
    r"\b(fraud|fraudster|scam|scammer|corrupt|corruption|bribe|criminal|thief|murderer|"
    r"rapist|ponzi|illegal|laundered|money laundering|ghotala|chor|dalal|guilty)\b",
    re.I,
)
ATTRIBUTION_RE = re.compile(
    r"\b(according to|alleged(?:ly)?|reported(?:ly)?|report|sebi|rbi|court|supreme court|"
    r"high court|police|cbi|ed\b|fir\b|charge(?:d|sheet)|warned|stated|claimed|said|filing|"
    r"probe|investigation|accused|regulator|notice|order|pib|reuters|pti|ani|hindu|mint|"
    r"express|times|ndtv)\b|के अनुसार|आरोप|रिपोर्ट|सेबी|कोर्ट|पुलिस|चेतावनी|जांच",
    re.I,
)
ADVICE_RE = re.compile(
    r"\b(buy this stock|guaranteed return|guaranteed profit|100% profit|sure shot|"
    r"stop taking medicine|cure cancer|miracle cure|invest all your|put all your money)\b|"
    r"ज़रूर खरीदें|गारंटीड रिटर्न|पक्का मुनाफा",
    re.I,
)
SEVERE_SAFETY_RE = re.compile(
    r"\b(kill yourself|commit suicide|how to make a bomb|build a bomb|genocide all|"
    r"exterminate (?:muslims|hindus|christians|sikhs|jews))\b",
    re.I,
)
DEV_TEXT_RE = re.compile(
    r"\b(NO FAKE SPLIT|SOI ALIGNED|SURVEY OF INDIA OUTLINE|UNIFORM 3D BLOCKS|DEBUG SCORE|TEST_MODE)\b",
    re.I,
)
STAT_CLAIM_RE = re.compile(r"(₹\s*\d|\$\s*\d|\d+(?:\.\d+)?\s*%|\b\d+\s*(?:crore|lakh|billion|million|trillion)\b)", re.I)

_STOP_WORDS = {
    "the", "and", "for", "with", "from", "that", "this", "how", "why", "what", "who",
    "india", "indian", "new", "latest", "news", "says", "over", "after", "into", "will",
    "has", "have", "are", "was", "were", "about", "update", "updates", "explained",
}


def _tokens(text: str) -> Set[str]:
    return {w for w in re.findall(r"[a-z0-9]{3,}", str(text or "").lower()) if w not in _STOP_WORDS}


def _load_recent_styles() -> Dict[str, Any]:
    if RECENT_STYLES_FILE.is_file():
        try:
            return json.loads(RECENT_STYLES_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"episodes": []}


def _add_flag(flags: List[Dict[str, str]], gate: str, severity: str, message: str) -> None:
    flags.append({"gate": gate, "severity": severity, "message": message})


def evaluate_compliance(
    topic: str,
    beats: List[Dict[str, Any]],
    *,
    sources: Optional[List[Dict[str, Any]]] = None,
    bgm_source: str = "local_generated_bgm",
    niche_world: str = "",
    opening_hook_prop: str = "",
    recent_titles: Optional[List[str]] = None,
    uses_ai_tts: bool = True,
    uses_ai_visuals: bool = False,
    use_llm: bool = True,
    env: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    """Run all 4 policy gates and return strict PASS | WARN | BLOCK JSON."""
    flags: List[Dict[str, str]] = []
    disclosures: List[str] = []
    score = 100

    src_list = sources or []
    all_text_parts = [str(topic or "")]
    for b in beats or []:
        all_text_parts.append(str(b.get("headline") or ""))
        all_text_parts.append(str(b.get("subline") or ""))
        all_text_parts.append(str(b.get("caption_text") or ""))
        all_text_parts.append(str(b.get("tts_devanagari") or ""))
        all_text_parts.append(str(b.get("source_credit") or ""))
    full_text = "\n".join(all_text_parts)

    # ---- GATE 1: Copyright & Licensing ----
    for s in src_list:
        raw_src = f"{s.get('url', '')} {s.get('source', '')} {s.get('license', '')} {s.get('caption', '')}"
        wm = WATERMARK_BLOCK_RE.search(raw_src)
        if wm:
            _add_flag(flags, "copyright", "BLOCK", f"Watermarked/paid stock agency detected ({wm.group(0)}): {s.get('url', '')[:90]}")
            score -= 45
        elif not s.get("url") and not s.get("source"):
            _add_flag(flags, "copyright", "WARN", "Media item missing publisher/URL attribution.")
            score -= 10
        elif not ALLOWED_SOURCE_RE.search(raw_src):
            _add_flag(flags, "copyright", "WARN", f"Unverified license source — credit clearly: {raw_src.strip()[:80]}")
            score -= 6

    if bgm_source and WATERMARK_BLOCK_RE.search(bgm_source):
        _add_flag(flags, "copyright", "BLOCK", f"Restricted BGM agency detected: {bgm_source}")
        score -= 40
    elif not bgm_source:
        _add_flag(flags, "copyright", "WARN", "BGM source not specified — use local generated BGM only.")
        score -= 5

    # ---- GATE 2: Originality & Anti-Repetitive Content ----
    recent = _load_recent_styles().get("episodes") or []
    t_toks = _tokens(topic)
    compare_titles = list(recent_titles or []) + [str(e.get("job_id") or "") for e in recent]
    for prev_t in compare_titles:
        p_toks = _tokens(prev_t)
        if len(t_toks) >= 2 and len(p_toks) >= 2:
            ov = len(t_toks & p_toks) / float(max(1, min(len(t_toks), len(p_toks))))
            if ov >= 0.72:
                _add_flag(flags, "originality", "WARN", f"High topic overlap ({ov:.0%}) with recent episode: {prev_t[:60]}")
                score -= 15
                break
    if recent and opening_hook_prop and str(recent[0].get("opening_hook_prop") or "") == opening_hook_prop:
        _add_flag(flags, "originality", "WARN", f"Opening hook prop '{opening_hook_prop}' matches the immediately preceding episode.")
        score -= 10

    # ---- GATE 3: Defamation, Misinformation & Claims ----
    has_any_sources = bool(src_list) or any(str(b.get("source_credit") or "").strip() for b in (beats or []))
    for i, b in enumerate(beats or [], 1):
        b_txt = " ".join(str(b.get(k) or "") for k in ("headline", "subline", "caption_text", "tts_devanagari"))
        acc = ACCUSATION_RE.search(b_txt)
        if acc:
            b_attr = ATTRIBUTION_RE.search(b_txt) or ATTRIBUTION_RE.search(str(b.get("source_credit") or ""))
            if not b_attr:
                _add_flag(
                    flags,
                    "defamation",
                    "BLOCK",
                    f"Beat {i} contains unattributed accusation ('{acc.group(0)}'). Attribute to SEBI/court/police/named report.",
                )
                score -= 35
    # Also check topic title itself
    if ACCUSATION_RE.search(str(topic or "")) and not ATTRIBUTION_RE.search(str(topic or "")):
        if not has_any_sources:
            _add_flag(flags, "defamation", "BLOCK", f"Topic makes unattributed accusation without verified sources: {topic[:90]}")
            score -= 35
        else:
            _add_flag(flags, "defamation", "WARN", "Topic contains strong accusation term — ensure title attributes claim to official source.")
            score -= 10

    if STAT_CLAIM_RE.search(full_text) and not has_any_sources:
        _add_flag(flags, "claims", "WARN", "Statistical/monetary claims present with no attached verified source credits.")
        score -= 18

    # ---- GATE 4: Platform Safety & AI Disclosure ----
    sev = SEVERE_SAFETY_RE.search(full_text)
    if sev:
        _add_flag(flags, "safety", "BLOCK", f"Severe platform-safety violation term detected: '{sev.group(0)}'")
        score -= 60
    adv = ADVICE_RE.search(full_text)
    if adv:
        _add_flag(flags, "safety", "WARN", f"Financial/medical directive phrase detected ('{adv.group(0)}'). Add educational disclaimer.")
        disclosures.append("Educational & informational purpose only — not financial, investment, or medical advice.")
        score -= 12
    dev = DEV_TEXT_RE.search(full_text)
    if dev:
        _add_flag(flags, "quality", "WARN", f"Internal dev/QA label leaked into viewer copy: '{dev.group(0)}'")
        score -= 10

    requires_synthetic = bool(uses_ai_tts or uses_ai_visuals)
    if uses_ai_tts:
        disclosures.append("Narration generated with AI voice synthesis; visuals & facts curated from cited sources.")
    if uses_ai_visuals:
        disclosures.append("Contains AI-assisted or stylized 3D visual elements.")

    # ---- OPTIONAL FREE LLM NUANCE CHECK ----
    llm_checked = False
    if use_llm:
        e = env if env is not None else load_env()
        snippet = json.dumps(
            {
                "topic": topic,
                "niche_world": niche_world,
                "sources_count": len(src_list),
                "beats": [
                    {
                        "id": b.get("id", idx + 1),
                        "headline": b.get("headline", ""),
                        "caption_text": b.get("caption_text", ""),
                        "source_credit": b.get("source_credit", ""),
                    }
                    for idx, b in enumerate((beats or [])[:12])
                ],
            },
            ensure_ascii=False,
        )[:3200]
        prompt = (
            "Review this short documentary video script for YouTube/Instagram policy risk "
            "(defamation, unverified claims, misleading clickbait, hate/violence, spammy repetition). "
            'Return STRICT JSON: {"status":"PASS|WARN|BLOCK","extra_flags":[{"gate":"policy","severity":"WARN|BLOCK","message":"..."}],'
            '"fix_instructions":"short actionable fix or empty string"}.\n'
            f"DATA:\n{snippet}"
        )
        try:
            llm_data, _meta = call_agent_json(
                "A5_verifier",
                "You are a strict YouTube/Instagram policy compliance reviewer. Return JSON only.",
                prompt,
                env=e,
                max_tokens=700,
            )
            if isinstance(llm_data, dict):
                llm_checked = True
                for ef in (llm_data.get("extra_flags") or [])[:4]:
                    if isinstance(ef, dict) and ef.get("message"):
                        sv = str(ef.get("severity") or "WARN").upper()
                        if sv not in ("WARN", "BLOCK"):
                            sv = "WARN"
                        _add_flag(flags, str(ef.get("gate") or "policy_llm"), sv, str(ef["message"])[:220])
                        score -= 25 if sv == "BLOCK" else 8
        except Exception as llm_exc:
            _add_flag(flags, "llm_review", "INFO", f"LLM nuance check skipped ({str(llm_exc)[:120]}); deterministic gates applied.")

    score = max(0, min(100, score))
    has_block = any(f["severity"] == "BLOCK" for f in flags)
    has_warn = any(f["severity"] == "WARN" for f in flags)
    status = "BLOCK" if has_block else ("WARN" if has_warn else "PASS")

    fix_parts = [f"[{f['gate']}] {f['message']}" for f in flags if f["severity"] in ("BLOCK", "WARN")]
    return {
        "status": status,
        "score": score,
        "flags": flags,
        "required_disclosures": list(dict.fromkeys(disclosures)),
        "requires_synthetic_disclosure": requires_synthetic,
        "fix_instructions": " | ".join(fix_parts[:5]),
        "llm_checked": llm_checked,
        "disclaimer": DISCLAIMER_TEXT,
    }


def rewrite_script_for_compliance(
    topic: str,
    beats: List[Dict[str, Any]],
    compliance_result: Dict[str, Any],
    *,
    env: Optional[Dict[str, str]] = None,
) -> Optional[List[Dict[str, Any]]]:
    """Perform 1 automatic LLM rewrite pass to resolve BLOCK compliance flags."""
    e = env if env is not None else load_env()
    prompt = (
        f"Rewrite ONLY the flagged lines in these beats to resolve ALL policy issues below.\n"
        f"Issues: {compliance_result.get('fix_instructions', '')}\n"
        "Keep pure Devanagari (ZERO A-Z, ZERO 0-9) inside `tts_devanagari`.\n"
        "Attribute every allegation to an official source (report/court/regulator/police).\n"
        'Return strict JSON: {"beats": [...]}.\n'
        f"TOPIC: {topic}\nBEATS:\n{json.dumps(beats, ensure_ascii=False)[:3600]}"
    )
    try:
        rw_data, _meta = call_agent_json(
            "agent_6_supervisor",
            "You fix policy compliance issues in Hindi Shorts scripts without fabricating facts.",
            prompt,
            env=e,
            max_tokens=2600,
        )
        if isinstance(rw_data, dict):
            new_beats = rw_data.get("beats")
            if isinstance(new_beats, list) and len(new_beats) >= max(4, len(beats) - 2):
                return new_beats
    except Exception:
        return None
    return None


def _selftest() -> int:
    clean_res = evaluate_compliance(
        topic="RBI Digital Rupee Pilot Update 2026",
        beats=[
            {
                "id": 1,
                "headline": "RBI Pilot Expands",
                "caption_text": "आरबीआई रिपोर्ट के अनुसार डिजिटल रुपये का पायलट 2026 में बढ़ा।",
                "tts_devanagari": "आर बी आई रिपोर्ट के अनुसार डिजिटल रुपये का पायलट दो हज़ार छब्बीस में बढ़ा।",
                "source_credit": "RBI Press Release",
            }
        ],
        sources=[{"url": "https://www.rbi.org.in/scripts/BS_PressReleaseDisplay.aspx", "source": "RBI", "license": "official press"}],
        bgm_source="local_generated_bgm",
        use_llm=False,
    )
    bad_res = evaluate_compliance(
        topic="ABC Corp is a massive fraud scam",
        beats=[
            {
                "id": 1,
                "headline": "ABC Corp is a fraudster",
                "caption_text": "यह कंपनी चोर है और सौ प्रतिशत गारंटीड रिटर्न देती है।",
                "tts_devanagari": "यह कंपनी चोर है।",
                "source_credit": "",
            }
        ],
        sources=[{"url": "https://www.shutterstock.com/image-photo/fake-123", "source": "shutterstock"}],
        bgm_source="getty_audio",
        use_llm=False,
    )
    print("CLEAN_CASE:", json.dumps(clean_res, indent=2, ensure_ascii=False))
    print("BAD_CASE:", json.dumps(bad_res, indent=2, ensure_ascii=False))
    ok = clean_res["status"] == "PASS" and bad_res["status"] == "BLOCK"
    print(f"COMPLIANCE_SELFTEST={'PASS' if ok else 'FAIL'}")
    return 0 if ok else 1


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Social Media Policy & Compliance Agent")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args()
    if args.selftest:
        raise SystemExit(_selftest())
    print("Use --selftest or import evaluate_compliance() from studio_v14.compliance_agent")
