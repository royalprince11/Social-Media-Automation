"""6-Agent Top-Brain Boardroom: 5 Parallel Researchers + 6th Supervisor Voting + Per-Beat Real Media."""
from __future__ import annotations

import html as html_lib
import json
import re
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

from .brains import (
    call_agent_json,
    get_provider_breaker_snapshot,
    load_env,
    reset_provider_breakers,
    verify_image_with_vision,
)
from .engine_3d_parked import get_parked_3d_manifest
from .scrapers import (
    _dedup_by_url,
    download_real_video_clip_with_meta,
    extract_video_keyframe,
    harvest_agent_slice,
    is_historical_topic,
    download_verified_photo,
    fetch_beat_media_candidates,
)
from .templates_250 import (
    DATA_CAPABLE_ARCHETYPES,
    pick_template_for_shot,
    pick_video_profile,
)

ROOT_DIR = Path(__file__).resolve().parent.parent
REPORTS_DIR = ROOT_DIR / "boardroom_output"

# Option A: Exclusive 1-owner-per-scraper partition across all 13 cloud-native scrapers (ZERO duplicate scrapes!)
AGENT_SCRAPER_OWNERSHIP: Dict[str, Tuple[str, ...]] = {
    "A1_archival": ("wikipedia", "internet_archive", "loc"),
    "A2_breaking": ("tavily", "google_news_rss", "gdelt"),
    "A3_narrative": ("reddit", "hackernews", "openverse"),
    "A4_data_geo": ("duckduckgo", "nasa", "wikimedia_photos", "wikimedia_videos"),
    "A5_verifier": (),  # 0 scrapes — audits combined shared_harvest.json strictly!
}

FIVE_AGENTS: List[Dict[str, str]] = [
    {
        "agent_id": "A1_archival",
        "name": "Agent 1 — Archival & Deep History Lead",
        "angle": "Primary historical/archival facts, exact dates, official records, archival photography & footage.",
        "focus": "archival",
    },
    {
        "agent_id": "A2_breaking",
        "name": "Agent 2 — Breaking News & Live Media Scout",
        "angle": "Real-time newsroom reports, credible journalism outlets, eyewitness statements, real news clips/photos.",
        "focus": "breaking",
    },
    {
        "agent_id": "A3_narrative",
        "name": "Agent 3 — Documentary Story & Script Director",
        "angle": "High-retention 10-12 beat Hindi storytelling (45-56s total), community pulse, crisp visual-to-script pairing.",
        "focus": "narrative",
    },
    {
        "agent_id": "A4_data_geo",
        "name": "Agent 4 — Data, Metrics & Geopolitics Analyst",
        "angle": "Hard verified numbers, scale comparisons, space/science/NASA visuals, timeline milestones & locations.",
        "focus": "data",
    },
    {
        "agent_id": "A5_verifier",
        "name": "Agent 5 — Fact-Checker & Relevance Gatekeeper",
        "angle": "Cross-verification across shared_harvest.json, relevance scoring (0-5) of every article, myth-busting & contradiction checks.",
        "focus": "verify",
    },
]


def _topic_core_tokens(topic: str) -> Set[str]:
    stop = {
        "the", "and", "for", "with", "that", "this", "from", "into", "over", "after",
        "about", "what", "when", "where", "how", "why", "will", "could", "would",
        "new", "latest", "news", "report", "india", "indian", "know", "said", "says",
        "more", "than", "have", "has", "been", "being", "their", "they", "amid",
    }
    toks = {w.lower() for w in re.findall(r"[A-Za-z0-9]{3,}", str(topic or ""))}
    return {t for t in toks if t not in stop}


def _lexical_relevance_fallback(topic: str, article: Dict[str, Any]) -> Tuple[int, str]:
    core = _topic_core_tokens(topic)
    if not core:
        return 3, "fallback_no_tokens"
    blob = f"{article.get('title','')} {article.get('snippet','')}".lower()
    hits = [t for t in core if t in blob]
    if len(hits) >= 2:
        return 4, f"lexical_hits:{','.join(sorted(hits)[:3])}"
    if len(hits) == 1:
        return 2, f"lexical_hit:{hits[0]}"
    return 0, "lexical_off_topic_0_hits"


def _agent_worker(
    agent: Dict[str, str],
    topic: str,
    niche: str,
    env: Dict[str, str],
    stagger_sec: float = 0.0,
    shared_harvest: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    if stagger_sec > 0:
        time.sleep(stagger_sec)
    t0 = time.time()
    aid = agent["agent_id"]
    owned = AGENT_SCRAPER_OWNERSHIP.get(aid, ())
    q_map = {
        "archival": [f"{topic} history archival facts timeline", f"{topic} archival photographs"],
        "breaking": [f"{topic} news report details", f"{topic} real photos footage"],
        "narrative": [f"{topic} full story explained", f"{topic} real life scene"],
        "data": [f"{topic} statistics numbers data timeline", f"{topic} location map facts"],
        "verify": [],
    }
    today_str = datetime.now().strftime("%B %d, %Y")
    cur_year = datetime.now().year
    if not is_historical_topic(topic):
        q_map["breaking"][0] = f"{topic} latest news {cur_year}"
        q_map["data"][0] = f"{topic} latest rate statistics {cur_year}"

    if shared_harvest is not None and aid == "A5_verifier":
        harvest = shared_harvest
    else:
        harvest = harvest_agent_slice(
            topic,
            q_map.get(agent["focus"], [topic]),
            env,
            allowed_scrapers=owned,
            niche=niche,
        )

    art_limit = 22 if aid == "A5_verifier" else 9
    art_lines = [
        f"[{i+1}] ({a.get('source','')}) {a.get('title','')} | {str(a.get('snippet',''))[:180]} | URL: {a.get('url','')}"
        for i, a in enumerate((harvest.get("articles") or [])[:art_limit])
    ]
    photo_lines = [
        f"[P{i+1}] ({p.get('source','')}) {str(p.get('title',''))[:70]} | {p.get('url','')}"
        for i, p in enumerate((harvest.get("photos") or [])[:10])
    ]
    clip_lines = [
        f"[C{i+1}] ({c.get('source','')}) {str(c.get('title',''))[:70]} | {c.get('url','')}"
        for i, c in enumerate((harvest.get("clips") or [])[:5])
    ]

    sys_prompt = (
        f"You are {agent['name']} ({aid}) inside a 6-Agent Editorial Documentary Boardroom.\n"
        f"Your specialty: {agent['angle']}\n"
        f"TODAY IS {today_str}. Ground every fact, date, and number strictly in the scraped evidence below. "
        f"For current/trending topics, prioritize {cur_year} facts; NEVER present old data as current. "
        "Verify all arithmetic. Never invent facts. "
        "Select real photo/clip URLs ONLY from the provided list. "
        "Write punchy, everyday spoken Indian Hindi/Hinglish inside Devanagari `tts_text` (no Latin/digits inside `tts_text`). "
        "Return STRICT JSON ONLY."
    )
    extra_verifier_schema = ""
    if aid == "A5_verifier":
        sys_prompt += (
            "\nCRITICAL VERIFIER DUTY: Score EVERY numbered scraped article [1..N] strictly from 0 to 5 on topic relevance:\n"
            "  5 = exact core story/entity, 4 = strongly relevant fact/data, 3 = useful context, "
            "2 = borderline related, 1 = weak/tangential noise, 0 = COMPLETELY OFF-TOPIC (MUST BE DROPPED).\n"
            "Flag any contradictions or stale-year numbers clearly."
        )
        extra_verifier_schema = (
            '  "article_relevance": [{"idx": 1, "url": "string", "score": 5, "reason": "short reason"}],\n'
            '  "contradictions": ["string"],\n'
            '  "stale_year_warnings": ["string"],\n'
        )
    user_prompt = (
        f"TOPIC: {topic}\nNICHE: {niche}\nOWNED SCRAPERS: {list(owned)}\n\n"
        "SCRAPED ARTICLES & SOURCES:\n" + ("\n".join(art_lines) or "None") + "\n\n"
        "SCRAPED REAL PHOTOS:\n" + ("\n".join(photo_lines) or "None") + "\n\n"
        "SCRAPED ARCHIVAL VIDEO CLIPS:\n" + ("\n".join(clip_lines) or "None") + "\n\n"
        "Return JSON with this exact schema:\n"
        "{\n"
        '  "chapter_title": "string",\n'
        '  "hook_thesis": "1-sentence angle why your chapter wins",\n'
        f"{extra_verifier_schema}"
        '  "verified_facts": [{"fact": "string", "source_url": "string", "date": "string"}],\n'
        '  "key_metrics": [{"label": "string", "value": "string", "context": "string"}],\n'
        '  "timeline": [{"date": "string", "event": "string"}],\n'
        '  "selected_photos": [{"url": "string", "source": "string", "caption": "string", "beat_fit": 1}],\n'
        '  "selected_clips": [{"url": "string", "source": "string", "title": "string", "beat_fit": 1}],\n'
        '  "beats": [\n'
        '    {"beat": 1, "slot": "hook|news|archival|proof|data|compare|timeline|geo|quote|outro", '
        '"headline": "3-6 word headline", "caption": "concise Hindi/Hinglish with Arabic digits", '
        '"tts_text": "10-12 words Devanagari Hindi (0 Latin, 0 digits)", '
        '"preferred_media_url": "URL from list or empty", "visual_note": "specific visual"}\n'
        "  ]  (keep to 5-6 concise beats so JSON never truncates)\n"
        "}"
    )

    try:
        proposal, brain_meta = call_agent_json(
            aid, sys_prompt, user_prompt, env=env, max_tokens=2400, temperature=0.25, timeout_sec=18
        )
        status, error = "SUCCESS", ""
    except Exception as exc:
        proposal, brain_meta = {}, {"provider": "error", "model": "none", "latency_ms": 0}
        status, error = "FAILED", str(exc)

    return {
        "agent_id": aid,
        "agent_name": agent["name"],
        "angle": agent["angle"],
        "owned_scrapers": list(owned),
        "status": status,
        "error": error,
        "elapsed_sec": round(time.time() - t0, 2),
        "brain": brain_meta,
        "scrape_summary": {
            "queries": harvest.get("queries_used", []),
            "scrapers_executed": harvest.get("scrapers_executed", list(owned)),
            "niche_key": harvest.get("niche_key", ""),
            "include_domains_count": harvest.get("include_domains_count", 0),
            "rss_feeds_count": harvest.get("rss_feeds_count", 0),
            "excluded_domains_count": harvest.get("excluded_domains_count", 0),
            "include_domains": harvest.get("include_domains", []),
            "rss_feeds": harvest.get("rss_feeds", []),
            "source_counts": harvest.get("source_counts", {}),
            "articles_found": len(harvest.get("articles") or []),
            "photos_found": len(harvest.get("photos") or []),
            "clips_found": len(harvest.get("clips") or []),
        },
        "raw_scraped_articles": (harvest.get("articles") or [])[:12],
        "raw_scraped_photos": (harvest.get("photos") or [])[:18],
        "raw_scraped_clips": (harvest.get("clips") or [])[:8],
        "proposal": proposal,
    }


def _run_supervisor_vote(
    topic: str,
    niche: str,
    agent_reports: List[Dict[str, Any]],
    env: Dict[str, str],
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    valid = [a for a in agent_reports if a["status"] == "SUCCESS" and a.get("proposal")]
    if not valid:
        raise RuntimeError("No research agents returned a valid chapter proposal.")

    dossier_digest = []
    for a in valid:
        p = a["proposal"]
        compact_beats = []
        for b in (p.get("beats") or [])[:10]:
            if isinstance(b, dict):
                compact_beats.append({
                    "beat": b.get("beat"),
                    "slot": b.get("slot"),
                    "headline": str(b.get("headline") or "")[:60],
                    "tts_text": str(b.get("tts_text") or "")[:140],
                    "visual_note": str(b.get("visual_note") or "")[:90],
                    "media_url": str(b.get("preferred_media_url") or "")[:160],
                })
        dossier_digest.append({
            "agent_id": a["agent_id"],
            "agent_name": a["agent_name"],
            "brain_used": f"{a['brain'].get('provider')}:{a['brain'].get('model')}",
            "chapter_title": str(p.get("chapter_title") or "")[:80],
            "hook_thesis": str(p.get("hook_thesis") or "")[:140],
            "verified_facts": [str(x)[:160] for x in (p.get("verified_facts") or [])[:4]],
            "key_metrics": (p.get("key_metrics") or [])[:3],
            "timeline": (p.get("timeline") or [])[:4],
            "selected_photos": (p.get("selected_photos") or [])[:4],
            "selected_clips": (p.get("selected_clips") or [])[:2],
            "beats": compact_beats,
        })

    _today = datetime.now().strftime("%B %d, %Y")
    _cy = datetime.now().year
    sys_prompt = (
        f"You are Agent 6 — Chief Editorial Supervisor. TODAY IS {_today}.\n"
        f"CRITICAL RECENCY & MATH: Never present 2024/2025 stats as current or write 'Future Outlook 2025' in {_cy}. "
        "Double-check ALL arithmetic (100 bps = 1.00%, e.g. 6.0% to 5.5% is 50 bps, NOT 5.25%). Verify EMI/loan math before writing.\n"
        "For horizontal_bar_vs, set chart_mode to 'delta' for rates/prices/before-after comparisons, and 'composition' ONLY for whole-number part-to-whole counts (e.g. saved vs lost).\n"
        "1. Review ALL 5 agents' proposals and score EVERY agent_id in voting_matrix (do not skip any agent).\n"
        "2. Check strict FACT & NUMBER CONSISTENCY (never contradict counts between headline, caption, and tts_text).\n"
        "3. Assemble a punchy 12-beat Real-Media Editorial Short voiced like a top Indian YouTube Shorts storyteller — "
        "everyday spoken Hindi/Hinglish in Devanagari script, Indian-audience framing! "
        "HARD-BAN textbook Hindi (प्रणालियों->सिस्टम, वैश्विक->ग्लोबल, वर्चस्व->दबदबा, अत्याधुनिक->एडवांस, महत्वपूर्ण->बड़ा/ज़रूरी, "
        "परिणामस्वरूप->इसी वजह से, अनुसंधान->रिसर्च, उपभोक्ता->आम लोग/ग्राहक, प्रौद्योगिकी->टेक्नोलॉजी, अर्थव्यवस्था->इकॉनमी). "
        "EVERY beat's `tts_text` MUST START WITH DEVANAGARI (never Latin English). Beat 1 MUST open with an 8-12 word curiosity hook ('सोचिए...', 'क्या आपको पता है...'). "
        "Use natural pause markers (—, ..., commas). Target 130-145 spoken words across 12 beats (10-13 words/beat so final MP4 runs 45-54s, NEVER >58s!). "
        "MUST include AT LEAST 2-3 concrete facts, exact numbers, dates, or specific examples grounded in the scraped articles (ZERO vague filler!). "
        "Include `spoken_caption` mirroring `tts_text` verbatim for synced bottom captions (keep `headline` crisp English/Hinglish card title). "
        "Include 3-4 `real_video` beats (`media_type: 'video_clip'`) so the Short feels dynamic — NOT a static slideshow!\n"
        "4. Assign a VARIED real 2D editorial `archetype` AND distinct visual subjects per beat (mix people, documents, smartphone apps, skyline, crowd, office meeting, chart — NEVER repeat the same building photo!). "
        "Never repeat the same archetype twice in a row; never 3 proof_cards in a row; ZERO 3D archetypes! Choose from: headline_cutout, real_video, real_photo, news_collage, editorial_highlight, "
        "web_evidence, proof_card, stat_card, split_compare, horizontal_bar_vs, timeline_reveal, calendar_blocks, "
        "hand_date_circle, map_zoom, spec_grid, concept_vs, true_chart, report_bars_zoom.\n"
        "5. For data/compare/timeline beats, populate the matching structured fields (stat_value/stat_label, compare_bars, "
        "timeline_items, split_left_title/val + split_right_title/val, spec_items). "
        "Give every beat a sharp, unique 2-4 word `fallback_query` for photo/clip search. Return STRICT JSON ONLY."
    )
    user_prompt = (
        f"TOPIC: {topic}\nNICHE: {niche}\n\n"
        f"FIVE AGENT PACKAGES:\n{json.dumps(dossier_digest, ensure_ascii=False)[:10500]}\n\n"
        "Return JSON with this exact schema:\n"
        "{\n"
        '  "winning_agent_id": "agent_X_...",\n'
        '  "executive_verdict": "Why this chapter won & what was merged",\n'
        '  "mood": "historical_docu|breaking_news|finance_econ|geopolitics|india_story|archival_press|tech_science|investigative|human_story|ai_future",\n'
        '  "voting_matrix": [\n'
        '    {"agent_id": "string", "fact_accuracy": 9, "research_depth": 8, "media_relevance": 8, "script_hook": 9, "total_score": 34, "vote_notes": "string"}\n'
        '  ],\n'
        '  "final_chapter": {\n'
        '    "title": "string",\n'
        '    "hook_top": "2-4 words uppercase",\n'
        '    "hook_yellow": "2-4 words uppercase",\n'
        '    "beats": [\n'
        '      {\n'
        '        "shot_id": 1,\n'
        '        "slot": "hook|news|archival|proof|data|compare|timeline|geo|quote|outro",\n'
        '        "archetype": "headline_cutout",\n'
        '        "headline": "3-6 words punchy headline",\n'
        '        "highlight_phrase": "2-3 key words from headline",\n'
        '        "caption": "4-10 words matching spoken line or brief Hinglish subhead",\n'
        '        "spoken_caption": "Exact Devanagari spoken line matching tts_text for synced bottom caption pills",\n'
        '        "tts_text": "7-11 words everyday spoken Devanagari Hindi starting with Devanagari (—, ...)",\n'
        '        "media_type": "photo|video_clip|data_overlay|map",\n'
        '        "media_url": "real URL from scraped list or empty",\n'
        '        "fallback_query": "2-4 specific English words for photo search",\n'
        '        "video_clip_query": "2-3 specific English words for B-roll clip",\n'
        '        "source_credit": "short publisher name e.g. SBS Australia / Wikimedia",\n'
        '        "eyebrow": "short editorial tag e.g. NOVEMBER 1989 (NO template codes!)",\n'
        '        "stat_value": "optional e.g. 350 ft",\n'
        '        "stat_label": "optional e.g. UNDERGROUND DEPTH",\n'
        '        "compare_bars": [{"label": "optional", "pct": 75, "value": "65"}],\n'
        '        "timeline_items": [{"year": "1989", "label": "optional"}],\n'
        '        "split_left_title": "", "split_left_val": "", "split_right_title": "", "split_right_val": "",\n'
        '        "quote": "", "publisher": "", "card_headline": ""\n'
        '      }\n'
        '    ]\n'
        '  }\n'
        "}"
    )
    import time as _st
    _last_sup_err = None
    for _sa in range(2):
        try:
            res, meta = call_agent_json(
                "agent_6_supervisor", sys_prompt, user_prompt, env=env,
                max_tokens=4096, temperature=0.25, timeout_sec=18,
            )
            break
        except Exception as _se:
            _last_sup_err = _se
            if _sa == 0:
                print(f"  [SUPERVISOR RETRY] Attempt 1 failed ({_se}), retrying in 17s (cooldown clear)...", flush=True)
                _st.sleep(17)
    else:
        raise _last_sup_err
    valid_ids = {a["agent_id"] for a in valid}
    raw_vm = res.get("voting_matrix") if isinstance(res.get("voting_matrix"), list) else []
    vm = [x for x in raw_vm if isinstance(x, dict) and str(x.get("agent_id") or "") in valid_ids]
    scored_ids = {str(x.get("agent_id") or "") for x in vm}
    for a in valid:
        if a["agent_id"] not in scored_ids:
            has_ph = a["scrape_summary"]["photos_found"] > 0
            vm.append({
                "agent_id": a["agent_id"],
                "fact_accuracy": 7,
                "research_depth": 7,
                "media_relevance": 6 if has_ph else 4,
                "script_hook": 7,
                "total_score": 27 if has_ph else 25,
                "vote_notes": "Auto-audited by Supervisor schema guard (secondary contributor).",
            })
    res["voting_matrix"] = sorted(vm, key=lambda x: float(x.get("total_score") or 0), reverse=True)
    return res, meta


def _render_audit_html(bundle: Dict[str, Any]) -> str:
    esc = html_lib.escape
    sup = bundle.get("supervisor") or {}
    votes = sup.get("voting_matrix") or []
    agents = bundle.get("agents") or []
    beats = ((sup.get("final_chapter") or {}).get("beats") or [])
    winner = sup.get("winning_agent_id", "")
    vp = bundle.get("video_profile") or {}
    cov = bundle.get("media_coverage") or {}

    vote_rows = ""
    for v in votes:
        is_w = v.get("agent_id") == winner
        badge = '<span class="win-pill">WINNER</span>' if is_w else ""
        vote_rows += (
            f"<tr class=\"{'win-row' if is_w else ''}\">"
            f"<td><b>{esc(str(v.get('agent_id','')))}</b> {badge}</td>"
            f"<td>{esc(str(v.get('fact_accuracy','-')))}/10</td>"
            f"<td>{esc(str(v.get('research_depth','-')))}/10</td>"
            f"<td>{esc(str(v.get('media_relevance','-')))}/10</td>"
            f"<td>{esc(str(v.get('script_hook','-')))}/10</td>"
            f"<td><b>{esc(str(v.get('total_score','-')))}/40</b></td>"
            f"<td>{esc(str(v.get('vote_notes','')))}</td></tr>"
        )

    agent_cards = ""
    for a in agents:
        p = a.get("proposal") or {}
        br = a.get("brain") or {}
        sc = a.get("scrape_summary") or {}
        facts_li = "".join(
            f"<li>{esc(str(f.get('fact','')))} <span class='muted'>({esc(str(f.get('date','')))})</span></li>"
            for f in (p.get("verified_facts") or [])[:6]
        )
        photos_li = "".join(
            f"<li><a href='{esc(str(ph.get('url','')))}' target='_blank'>{esc(str(ph.get('source','photo')))}: {esc(str(ph.get('caption') or ph.get('url',''))[:70])}</a></li>"
            for ph in (p.get("selected_photos") or [])[:5]
        )
        clips_li = "".join(
            f"<li><a href='{esc(str(cl.get('url','')))}' target='_blank'>{esc(str(cl.get('source','clip')))}: {esc(str(cl.get('title') or cl.get('url',''))[:70])}</a></li>"
            for cl in (p.get("selected_clips") or [])[:4]
        )
        beats_li = "".join(
            f"<li><b>Beat {b.get('beat')} [{esc(str(b.get('slot','')))}]:</b> {esc(str(b.get('headline','')))} — <span class='hi'>{esc(str(b.get('tts_text','')))}</span></li>"
            for b in (p.get("beats") or [])[:8]
        )
        agent_cards += f"""
        <div class="card {'winner-card' if a.get('agent_id')==winner else ''}">
          <div class="card-head">
            <div>
              <h3>{esc(str(a.get('agent_name','')))}</h3>
              <div class="muted">{esc(str(a.get('angle','')))}</div>
            </div>
            <div class="pill">{esc(str(br.get('provider','')))} · {esc(str(br.get('model','')))} ({a.get('elapsed_sec')}s)</div>
          </div>
          <div class="meta-bar">
            <span>Status: <b>{esc(str(a.get('status')))}</b></span>
            <span>Scraped Articles: <b>{sc.get('articles_found',0)}</b></span>
            <span>Real Photos: <b>{sc.get('photos_found',0)}</b></span>
            <span>Archival Clips: <b>{sc.get('clips_found',0)}</b></span>
          </div>
          <p><b>Chapter Pitch:</b> {esc(str(p.get('chapter_title','')))} — <i>{esc(str(p.get('hook_thesis','')))}</i></p>
          <div class="grid2">
            <div><h4>Verified Facts Brought</h4><ul>{facts_li or '<li>None</li>'}</ul></div>
            <div><h4>Real Photos &amp; Clips Brought</h4><ul>{photos_li}{clips_li or '<li>None</li>'}</ul></div>
          </div>
          <details><summary>View Full Script Draft ({len(p.get('beats') or [])} beats)</summary><ul class="script-ul">{beats_li}</ul></details>
        </div>
        """

    beat_rows = ""
    for b in beats:
        tpl = b.get("template") or {}
        vg = b.get("vision_gate") or {}
        sid_num = int(b.get("shot_id", 1))
        thumb_html = (
            f"<br><img src='verified_media/s{sid_num:02d}_real.jpg' "
            "style='width:96px;height:60px;object-fit:cover;border-radius:6px;margin:4px 0;border:1px solid rgba(255,255,255,0.18)'>"
            if b.get("local_media_path")
            else ""
        )
        clip_badge = " <span class='win-pill'>MP4 CLIP</span>" if b.get("local_video_path") else ""
        beat_rows += (
            f"<tr><td><b>#{sid_num}</b></td>"
            f"<td><span class='pill'>{esc(str(tpl.get('archetype', b.get('archetype',''))))}</span><br>"
            f"<span class='muted'>{esc(str(tpl.get('architecture','')))} · {esc(str(tpl.get('palette_id','')))}</span></td>"
            f"<td><b>{esc(str(b.get('headline','')))}</b><br><span class='hi'>{esc(str(b.get('tts_text','')))}</span></td>"
            f"<td>{esc(str(b.get('media_type','')))}{clip_badge}{thumb_html}<br>"
            f"<a href='{esc(str(b.get('media_url','')))}' target='_blank'>{esc(str(b.get('media_url',''))[:42])}</a></td>"
            f"<td>{esc(str(vg.get('score','-')))}/10 · {esc(str(vg.get('reason',''))[:48])}</td></tr>"
        )

    prof_line = f"{vp.get('template_id','')} · {vp.get('architecture','')} · {vp.get('palette_id','')} · {vp.get('caption_engine','')} · {vp.get('motion_pack','')}"
    cov_line = f"Photos: {cov.get('photos',0)}/{cov.get('total',len(beats))} | Clips: {cov.get('clips',0)} | Data Cards: {cov.get('data_cards',0)}"
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Boardroom Audit Report — {esc(str(bundle.get('topic','')))}</title>
<style>
  :root{{--bg:#090d16;--card:rgba(255,255,255,0.04);--border:rgba(255,255,255,0.10);--text:#f8fafc;--muted:#94a3b8;--acc:#38bdf8;--win:#10b981;}}
  body{{margin:0;background:radial-gradient(circle at top,#111827,#090d16 65%);color:var(--text);font-family:Inter,system-ui,-apple-system,sans-serif;line-height:1.55;padding:28px;}}
  .wrap{{max-width:1180px;margin:0 auto;}}
  .hero{{display:flex;justify-content:space-between;align-items:flex-start;gap:16px;padding:24px;border-radius:18px;background:var(--card);border:1px solid var(--border);backdrop-filter:blur(12px);margin-bottom:22px;flex-wrap:wrap;}}
  h1{{margin:0 0 6px;font-size:24px;}} h2{{margin:26px 0 12px;font-size:18px;color:var(--acc);}} h3{{margin:0 0 4px;font-size:16px;}} h4{{margin:10px 0 6px;font-size:13px;color:var(--muted);text-transform:uppercase;letter-spacing:.04em;}}
  .muted{{color:var(--muted);font-size:12.5px;}} .hi{{color:#fde68a;}}
  .btn{{background:var(--acc);color:#06101c;border:0;padding:10px 16px;border-radius:10px;font-weight:700;cursor:pointer;text-decoration:none;font-size:13px;display:inline-block;}}
  .pill{{display:inline-block;padding:4px 10px;border-radius:999px;background:rgba(56,189,248,0.14);border:1px solid rgba(56,189,248,0.35);color:#bae6fd;font-size:12px;}}
  .win-pill{{padding:2px 8px;border-radius:999px;background:rgba(16,185,129,0.2);color:#6ee7b7;font-size:11px;margin-left:6px;}}
  .card{{padding:18px 20px;border-radius:16px;background:var(--card);border:1px solid var(--border);margin-bottom:14px;}}
  .winner-card{{border-color:rgba(16,185,129,0.55);box-shadow:0 0 0 1px rgba(16,185,129,0.25);}}
  .card-head{{display:flex;justify-content:space-between;align-items:flex-start;gap:12px;flex-wrap:wrap;}}
  .meta-bar{{display:flex;gap:18px;flex-wrap:wrap;margin:10px 0;padding:8px 12px;background:rgba(0,0,0,0.25);border-radius:10px;font-size:12.5px;}}
  .grid2{{display:grid;grid-template-columns:1fr 1fr;gap:16px;}} @media(max-width:800px){{.grid2{{grid-template-columns:1fr;}}}}
  table{{width:100%;border-collapse:collapse;background:var(--card);border:1px solid var(--border);border-radius:14px;overflow:hidden;font-size:13px;}}
  th,td{{padding:10px 12px;border-bottom:1px solid var(--border);text-align:left;vertical-align:top;}} th{{background:rgba(255,255,255,0.05);color:var(--muted);font-size:12px;text-transform:uppercase;}}
  .win-row{{background:rgba(16,185,129,0.08);}} a{{color:#7dd3fc;text-decoration:none;}} ul{{margin:4px 0 8px;padding-left:18px;}} li{{margin-bottom:4px;font-size:13px;}}
  details summary{{cursor:pointer;color:var(--acc);font-weight:600;margin-top:8px;font-size:13px;}}
  @media print{{body{{background:#fff;color:#111;}} .btn{{display:none;}} .card,table{{border-color:#ccc;background:#fff;}} .hi{{color:#92400e;}}}}
</style></head><body><div class="wrap">
  <div class="hero">
    <div>
      <div class="pill">SECTION: EDITORIAL REAL-MEDIA (V2ShortStudio) · ZERO 3D MIX</div>
      <h1>{esc(str(bundle.get('topic','')))}</h1>
      <div class="muted">Job ID: {esc(str(bundle.get('job_id','')))} · Generated: {esc(str(bundle.get('created_at','')))} · Supervisor: {esc(str((bundle.get('supervisor_brain') or {}).get('provider','')))}/{esc(str((bundle.get('supervisor_brain') or {}).get('model','')))}</div>
      <div class="muted" style="margin-top:4px"><b>Template Profile:</b> {esc(prof_line)} | <b>Media Coverage:</b> {esc(cov_line)}</div>
      <p style="margin-top:10px"><b>Supervisor Verdict:</b> {esc(str(sup.get('executive_verdict','')))}</p>
    </div>
    <div style="display:flex;gap:8px;flex-wrap:wrap;">
      <button class="btn" onclick="window.print()">Download / Print PDF</button>
      <a class="btn" style="background:#10b981;color:#051410;" href="audit_bundle.json" download>Download Full JSON</a>
    </div>
  </div>

  <h2>1. Supervisor Voting Matrix (Agent 6 Audit)</h2>
  <table><thead><tr><th>Agent</th><th>Facts</th><th>Depth</th><th>Media</th><th>Hook</th><th>Total</th><th>Supervisor Notes</th></tr></thead>
  <tbody>{vote_rows}</tbody></table>

  <h2>2. Final Locked Chapter Blueprint (300-Template V2 Matrix + Vision QA)</h2>
  <table><thead><tr><th>Shot</th><th>V2 Archetype &amp; Theme</th><th>Headline &amp; Hindi Narration</th><th>Real Media Source</th><th>Vision QA</th></tr></thead>
  <tbody>{beat_rows}</tbody></table>

  <h2>3. Individual Work of All 5 Research Agents</h2>
  {agent_cards}
</div></body></html>"""


_BAD_MEDIA_URL_RE = re.compile(
    r"(?:junk[_ -]?mail|nft|web3|metaverse|cryptopunk|memecoin|poster|flyer|[\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af]|%[ef][0-9a-f]%[89ab][0-9a-f])",
    re.I,
)
_SHOT_ANGLE_DIVERSIFIERS = (
    "headquarters exterior",
    "official press conference people",
    "financial chart document report",
    "smartphone app screen investor",
    "city skyline india aerial",
    "office team meeting",
    "public crowd india street",
    "regulatory document signing",
)


def _is_trusted_article_domain(url: str, trusted_domains: Optional[Set[str]]) -> bool:
    if not trusted_domains:
        return False
    try:
        from urllib.parse import urlparse as _up
        host = _up(url).netloc.lower().lstrip("www.")
        if any(host.endswith(d) or d in host for d in ("wikimedia.org", "wikipedia.org")):
            return False
        return any(host == td or host.endswith("." + td) or td.split(".")[0] in host for td in trusted_domains if td and "." in td)
    except Exception:
        return False


def _try_pick_photo_for_beat(
    candidates: List[str],
    dst: Path,
    used_hashes: Set[str],
    tried_urls: Set[str],
    topic: str,
    subject: str,
    env: Dict[str, str],
    min_score: float = 7.0,
    max_checks: int = 6,
    used_dhashes: Optional[List[Tuple[int, int]]] = None,
    trusted_domains: Optional[Set[str]] = None,
) -> Tuple[Optional[Path], str, Dict[str, Any]]:
    last_vg: Dict[str, Any] = {"approved": False, "score": 0, "reason": "no_candidate", "vision_verified": False}
    best_fallback: Optional[Tuple[bytes, str, Dict[str, Any]]] = None
    unverified_trusted_fallback: Optional[Tuple[bytes, str, Dict[str, Any]]] = None
    checked = 0
    for cand_u in candidates:
        if checked >= max_checks:
            break
        u = str(cand_u or "").strip()
        if not u.startswith("http") or u in tried_urls:
            continue
        # Reject CJK / non-Latin / NFT-junk filenames upfront!
        from urllib.parse import unquote as _unq
        if _BAD_MEDIA_URL_RE.search(_unq(u)):
            tried_urls.add(u)
            continue
        tried_urls.add(u)
        ok_dl, dl_msg = download_verified_photo(u, dst, used_hashes, used_dhashes=used_dhashes)
        if not ok_dl:
            continue
        checked += 1
        vg = verify_image_with_vision(dst, topic, subject, env=env)
        score = float(vg.get("score") or 0)
        is_verified = bool(vg.get("vision_verified"))
        is_rl = bool(vg.get("vision_rate_limited"))
        bad = (
            bool(vg.get("has_watermark"))
            or bool(vg.get("has_heavy_text_overlay"))
            or bool(vg.get("is_cropped_graphic"))
            or bool(vg.get("is_generic_cliche"))
            or (vg.get("is_relevant") is False)
        )
        if is_verified and (not bad) and score >= min_score:
            vg["approved"] = True
            return dst, u, vg
        if is_verified and (not bad) and score >= 5.5 and (best_fallback is None or score > float(best_fallback[2].get("score") or 0)):
            try:
                best_fallback = (dst.read_bytes(), u, dict(vg, approved=True, fallback_under_7=True))
            except Exception:
                pass
        elif (not is_verified or is_rl) and _is_trusted_article_domain(u, trusted_domains) and unverified_trusted_fallback is None:
            # STRICT v13 RULE: On HTTP_429 / vision outage, ONLY allow trusted publisher/article og:image — NO Wikimedia junk & NO VERIFIED stamp!
            try:
                unverified_trusted_fallback = (
                    dst.read_bytes(),
                    u,
                    dict(vg, approved=False, vision_verified=False, trusted_unverified_fallback=True, score=0.0),
                )
            except Exception:
                pass
        dst.unlink(missing_ok=True)
        last_vg = vg
    if best_fallback is not None:
        raw_b, fu, fvg = best_fallback
        dst.write_bytes(raw_b)
        return dst, fu, fvg
    if unverified_trusted_fallback is not None:
        raw_b, fu, fvg = unverified_trusted_fallback
        dst.write_bytes(raw_b)
        return dst, fu, fvg
    return None, "", last_vg


def _filter_articles_by_a5_verifier(
    topic: str,
    articles: List[Dict[str, Any]],
    a5_report: Optional[Dict[str, Any]],
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], str]:
    """
    Drop every off-topic article scored < 2 by A5_verifier.
    If A5 missed an article or failed via rate-limit, apply strict lexical topic-token check honestly.
    """
    a5_ok = bool(a5_report and a5_report.get("status") == "SUCCESS" and a5_report.get("proposal"))
    score_by_idx: Dict[int, Tuple[float, str]] = {}
    score_by_url: Dict[str, Tuple[float, str]] = {}
    if a5_ok:
        rel_list = (a5_report.get("proposal") or {}).get("article_relevance") or []
        for item in rel_list:
            if not isinstance(item, dict):
                continue
            try:
                sc = float(item.get("score"))
            except Exception:
                continue
            rsn = str(item.get("reason") or "a5_scored")[:80]
            if item.get("idx") is not None:
                try:
                    score_by_idx[int(item["idx"])] = (sc, rsn)
                except Exception:
                    pass
            u = str(item.get("url") or "").strip()
            if u:
                score_by_url[u] = (sc, rsn)

    kept: List[Dict[str, Any]] = []
    dropped: List[Dict[str, Any]] = []
    mode = "a5_verifier" if (score_by_idx or score_by_url) else "lexical_fallback"

    for i, a in enumerate(articles, 1):
        u = str(a.get("url") or "").strip()
        if i in score_by_idx:
            sc, rsn = score_by_idx[i]
            src_tag = "a5_verifier"
        elif u in score_by_url:
            sc, rsn = score_by_url[u]
            src_tag = "a5_verifier"
        else:
            sc, rsn = _lexical_relevance_fallback(topic, a)
            src_tag = "lexical_fallback"
        rec = dict(a, relevance_score=sc, relevance_reason=rsn, relevance_source=src_tag)
        if sc < 2.0:
            dropped.append(rec)
        else:
            kept.append(rec)

    return kept, dropped, mode


def run_boardroom_session(
    topic: str,
    niche: str = "editorial_real_media",
    verify_media_downloads: bool = True,
    template_id: str = "",
    research_only: bool = False,
) -> Dict[str, Any]:
    t0 = time.time()
    env = load_env()
    reset_provider_breakers()
    slug = re.sub(r"[^a-z0-9]+", "-", topic.lower()).strip("-")[:36] or "chapter"
    job_id = f"ed_{time.strftime('%Y%m%d_%H%M%S')}_{slug}"
    out_dir = REPORTS_DIR / job_id
    media_dir = out_dir / "verified_media"
    media_dir.mkdir(parents=True, exist_ok=True)

    if research_only:
        verify_media_downloads = False

    print(
        f"\n[BOARDROOM 1/4] Option A Disjoint 5-Agent Harvest (0 duplicate scrapes, max_inflight=1, 18s timeout) for: {topic}",
        flush=True,
    )
    _t_s1 = time.time()
    scraper_agents = [a for a in FIVE_AGENTS if a["agent_id"] != "A5_verifier"]
    verifier_agent = next(a for a in FIVE_AGENTS if a["agent_id"] == "A5_verifier")

    agent_reports: List[Dict[str, Any]] = []
    # Stage 1A: Staggered disjoint harvest + analysis across A1..A4
    with ThreadPoolExecutor(max_workers=2) as pool:
        futs = {
            pool.submit(_agent_worker, ag, topic, niche, env, idx * 0.45): ag["agent_id"]
            for idx, ag in enumerate(scraper_agents)
        }
        for fut in as_completed(futs):
            rep = fut.result()
            agent_reports.append(rep)
            br = rep["brain"]
            sc = rep["scrape_summary"]
            print(
                f"  [{rep['status']}] {rep['agent_id']} owned={sc.get('scrapers_executed',[])} "
                f"({br.get('provider')}:{br.get('model')}) in {rep['elapsed_sec']}s | "
                f"arts={sc['articles_found']} photos={sc['photos_found']} clips={sc['clips_found']}"
                + (f" | err={str(rep.get('error') or '')}" if rep["status"] != "SUCCESS" else ""),
                flush=True,
            )

    # Assemble single shared_harvest.json & prove 0 duplicate scrapes
    scrape_invocations: Dict[str, List[str]] = {}
    all_arts: List[Dict[str, Any]] = []
    all_photos_raw: List[Dict[str, Any]] = []
    all_clips_raw: List[Dict[str, Any]] = []
    merged_counts: Dict[str, int] = {}
    first_sc: Dict[str, Any] = {}
    for rep in sorted(agent_reports, key=lambda x: x["agent_id"]):
        sc = rep["scrape_summary"]
        if not first_sc and sc.get("niche_key"):
            first_sc = sc
        for s_name in sc.get("scrapers_executed") or []:
            scrape_invocations.setdefault(s_name, []).append(rep["agent_id"])
        for k, v in (sc.get("source_counts") or {}).items():
            merged_counts[k] = merged_counts.get(k, 0) + int(v or 0)
        all_arts.extend(rep.get("raw_scraped_articles") or [])
        all_photos_raw.extend(rep.get("raw_scraped_photos") or [])
        all_clips_raw.extend(rep.get("raw_scraped_clips") or [])

    dup_scrapers = {k: v for k, v in scrape_invocations.items() if len(v) > 1}
    shared_harvest: Dict[str, Any] = {
        "job_id": job_id,
        "topic": topic,
        "niche": niche,
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "niche_key": first_sc.get("niche_key", ""),
        "include_domains_count": first_sc.get("include_domains_count", 0),
        "rss_feeds_count": first_sc.get("rss_feeds_count", 0),
        "excluded_domains_count": first_sc.get("excluded_domains_count", 0),
        "include_domains": first_sc.get("include_domains", []),
        "rss_feeds": first_sc.get("rss_feeds", []),
        "scrape_invocations": scrape_invocations,
        "duplicate_scrape_count": len(dup_scrapers),
        "duplicate_scrapers": dup_scrapers,
        "source_counts": merged_counts,
        "articles": _dedup_by_url(all_arts)[:26],
        "photos": _dedup_by_url(all_photos_raw)[:32],
        "clips": _dedup_by_url(all_clips_raw)[:14],
    }
    (out_dir / "shared_harvest.json").write_text(json.dumps(shared_harvest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(
        f"  [SHARED_HARVEST] scrapers={len(scrape_invocations)} dupes={len(dup_scrapers)} | "
        f"arts={len(shared_harvest['articles'])} photos={len(shared_harvest['photos'])} clips={len(shared_harvest['clips'])}",
        flush=True,
    )

    # Stage 1B: A5_verifier runs with 0 new scrapes strictly over shared_harvest.json
    a5_rep = _agent_worker(verifier_agent, topic, niche, env, stagger_sec=0.2, shared_harvest=shared_harvest)
    agent_reports.append(a5_rep)
    a5_br = a5_rep["brain"]
    print(
        f"  [{a5_rep['status']}] A5_verifier owned=[] ({a5_br.get('provider')}:{a5_br.get('model')}) "
        f"in {a5_rep['elapsed_sec']}s | audited={len(shared_harvest['articles'])} arts"
        + (f" | err={str(a5_rep.get('error') or '')}" if a5_rep["status"] != "SUCCESS" else ""),
        flush=True,
    )

    agent_reports.sort(key=lambda x: x["agent_id"])
    stage1_sec = round(time.time() - _t_s1, 1)

    kept_articles, dropped_articles, filter_mode = _filter_articles_by_a5_verifier(
        topic, shared_harvest["articles"], a5_rep
    )
    print(
        f"  [RELEVANCE GATE ({filter_mode})] kept={len(kept_articles)} dropped_off_topic(<2)={len(dropped_articles)}",
        flush=True,
    )

    print(f"[BOARDROOM 2/4] Agent 6 (Supervisor) auditing all 5 packages & conducting vote... (S1 took {stage1_sec}s)", flush=True)
    _t_s2 = time.time()
    sup_result, sup_brain = _run_supervisor_vote(topic, niche, agent_reports, env)
    stage2_sec = round(time.time() - _t_s2, 1)
    mood = str(sup_result.get("mood") or "historical_docu")
    video_profile = pick_video_profile(mood, topic=topic, template_id=template_id)
    beats = ((sup_result.get("final_chapter") or {}).get("beats") or [])
    ok_agents = sum(1 for r in agent_reports if r["status"] == "SUCCESS")
    print(
        f"  [SUPERVISOR OK] {sup_brain.get('provider')}:{sup_brain.get('model')} in {stage2_sec}s | "
        f"Agents={ok_agents}/5 | Winner={sup_result.get('winning_agent_id')} | Beats={len(beats)}",
        flush=True,
    )

    print(
        "[BOARDROOM 3/4] " + ("RESEARCH-ONLY mode -> skipping media downloads/Vision QA." if research_only else "Per-beat real media fetch (photos + clips), Vision QA & V2 template mapping..."),
        flush=True,
    )
    _t_s3 = time.time()
    all_photo_pool: List[str] = []
    all_clip_pool: List[Dict[str, Any]] = []
    seen_clip_ids: Set[str] = set()
    for rep in agent_reports:
        for ph in (rep.get("raw_scraped_photos") or []):
            u = (ph.get("url") or "").strip()
            if u and u not in all_photo_pool:
                all_photo_pool.append(u)
        for cl in (rep.get("raw_scraped_clips") or []):
            cu = (cl.get("url") or "").strip()
            if cu and cu not in seen_clip_ids:
                seen_clip_ids.add(cu)
                all_clip_pool.append(cl)
    print(f"  Initial shared pool: {len(all_photo_pool)} unique photos | {len(all_clip_pool)} archival/CC clips", flush=True)
    # Log active niche_sources counts transparently
    _first_sc = next((r.get("scrape_summary") or {} for r in agent_reports if r.get("scrape_summary")), {})
    print(
        f"  [NICHE SOURCES] key={_first_sc.get('niche_key','?')} | "
        f"include_domains={_first_sc.get('include_domains_count',0)} | "
        f"rss_feeds={_first_sc.get('rss_feeds_count',0)} | "
        f"excluded_403_paywall={_first_sc.get('excluded_domains_count',0)}",
        flush=True,
    )

    used_hashes: Set[str] = set()
    used_dhashes: List[Tuple[int, int]] = []
    tried_urls: Set[str] = set()
    used_queries: Set[str] = set()
    trusted_domains: Set[str] = set()
    for _d in (_first_sc.get("include_domains") or []):
        trusted_domains.add(str(_d).lower().lstrip("www."))
    for _d in ("moneycontrol.com", "economictimes.indiatimes.com", "livemint.com", "business-standard.com", "thehindu.com", "indianexpress.com", "ndtv.com", "reuters.com", "cnbctv18.com"):
        trusted_domains.add(_d)
    photo_count, clip_count, data_count = 0, 0, 0
    prev_arch = ""
    proof_run = 0

    for idx, b in enumerate(beats):
        sid = int(b.get("shot_id") or (idx + 1))
        b["shot_id"] = sid
        slot = str(b.get("slot") or "proof").strip().lower()
        req_arch = str(b.get("archetype") or "").strip().lower()
        fq_raw = str(b.get("fallback_query") or b.get("headline") or topic).strip()
        # Diversify image queries so 5 beats don't pull the exact same building photo!
        angle_hint = _SHOT_ANGLE_DIVERSIFIERS[idx % len(_SHOT_ANGLE_DIVERSIFIERS)]
        fq = fq_raw
        if fq_raw.lower() in used_queries or re.search(r"\b(headquarters|building|logo)\b", fq_raw, re.I) and idx >= 2:
            short_topic = " ".join(re.findall(r"[A-Za-z0-9]+", topic)[:3])
            fq = f"{short_topic} {angle_hint}".strip()
        used_queries.add(fq.lower())
        vq = str(b.get("video_clip_query") or fq_raw).strip()
        m_url = str(b.get("media_url") or "").strip()
        _reg_hint = " (Indian context: reject US dollar $ UI/calculators, unrelated Western stock people, Taj Mahal filler, non-Latin/CJK posters, or visible newsroom logo watermarks)" if re.search(r"\b(india|rbi|rupee|nifty|sensex|delhi|mumbai|bihar|bengal|bharat|sebi)\b|₹", topic, re.I) else ""
        subject = f"{b.get('headline', '')} — {fq}{_reg_hint}"

        local_img: Optional[Path] = None
        chosen_u = ""
        vg_res: Dict[str, Any] = {"approved": True, "score": 0, "reason": "data_card", "vision_verified": False}

        if verify_media_downloads:
            dst_img = media_dir / f"s{sid:02d}_real.jpg"
            beat_cands = fetch_beat_media_candidates(fq, env, niche=niche, topic=topic)
            beat_photos = [p["url"] for p in beat_cands["photos"] if p.get("url")]
            beat_clips = beat_cands["clips"] + all_clip_pool
            cands_p1 = ([m_url] if m_url.startswith("http") else []) + beat_photos
            local_img, chosen_u, vg_res = _try_pick_photo_for_beat(
                cands_p1, dst_img, used_hashes, tried_urls, topic, subject, env,
                min_score=7.0, max_checks=5, used_dhashes=used_dhashes, trusted_domains=trusted_domains,
            )
            if not local_img:
                local_img, chosen_u, vg_res = _try_pick_photo_for_beat(
                    all_photo_pool, dst_img, used_hashes, tried_urls, topic, subject, env,
                    min_score=6.0, max_checks=4, used_dhashes=used_dhashes, trusted_domains=trusted_domains,
                )
            if local_img:
                b["media_url"] = chosen_u
                b["local_media_path"] = str(local_img.relative_to(ROOT_DIR))
                from urllib.parse import urlparse as _up
                dom = _up(chosen_u).netloc.lower().lstrip("www.")
                b["photo_source_meta"] = {
                    "url": chosen_u,
                    "domain": dom,
                    "vision_score": vg_res.get("score", 0),
                    "vision_verified": bool(vg_res.get("vision_verified")),
                    "vision_reason": vg_res.get("reason", ""),
                    "vision_model": vg_res.get("vision_model", ""),
                    "local_file": str(local_img.relative_to(ROOT_DIR)),
                }
                if not b.get("source_credit") and dom:
                    b["source_credit"] = dom
                photo_count += 1

            # Actively target 2-4 copyright-safe video clips (NASA/Wikimedia/Archive/YouTube CC-BY)
            want_clip = (
                req_arch == "real_video"
                or b.get("media_type") == "video_clip"
                or (clip_count < 3 and slot not in ("data", "compare", "timeline", "geo") and idx in (1, 3, 6, 9))
            )
            if want_clip and clip_count < 4:
                dst_mp4 = media_dir / f"s{sid:02d}_clip.mp4"
                ok_v, v_info, v_meta = download_real_video_clip_with_meta(vq, dst_mp4, duration_sec=6.0, archive_clips=beat_clips)
                if ok_v:
                    _kf = media_dir / f"s{sid:02d}_clip_kf.jpg"
                    _clip_pass = False
                    _cvg: Dict[str, Any] = {}
                    if extract_video_keyframe(dst_mp4, _kf, seek_sec=1.5):
                        _cvg = verify_image_with_vision(_kf, topic, subject, env=env)
                        _csc = float(_cvg.get("score") or 0)
                        _cbad = bool(_cvg.get("has_watermark")) or bool(_cvg.get("has_heavy_text_overlay")) or bool(_cvg.get("is_generic_cliche"))
                        if (not _cbad) and _csc >= 6.5:
                            _clip_pass = True
                        else:
                            print(f"    [CLIP REJECT] Beat {sid:02d} ({_csc}/10: {str(_cvg.get('reason',''))[:48]}) -> using photo", flush=True)
                            b["clip_rejected_reason"] = f"vision_{_csc}/10:{_cvg.get('reason','')}"
                        _kf.unlink(missing_ok=True)
                    if _clip_pass:
                        b["local_video_path"] = str(dst_mp4.relative_to(ROOT_DIR))
                        b["video_source"] = v_info
                        b["clip_source_meta"] = dict(
                            v_meta,
                            vision_score=_cvg.get("score", 0),
                            vision_reason=_cvg.get("reason", ""),
                            local_file=str(dst_mp4.relative_to(ROOT_DIR)),
                        )
                        req_arch = "real_video"
                        clip_count += 1
                    else:
                        dst_mp4.unlink(missing_ok=True)
                        if req_arch == "real_video":
                            req_arch = "real_photo" if local_img else "editorial_highlight"
                else:
                    b["clip_rejected_reason"] = v_info
                    if req_arch == "real_video":
                        req_arch = "real_photo" if local_img else "editorial_highlight"

        # Break repetitive proof_card runs cleanly
        if req_arch == "proof_card" and (prev_arch == "proof_card" or proof_run >= 1):
            req_arch = "news_collage" if idx % 2 == 0 else "real_photo"
        tpl = pick_template_for_shot(slot, mood, idx, image_path=local_img, requested_archetype=req_arch)
        if tpl["archetype"] == "proof_card":
            proof_run += 1
        else:
            proof_run = 0
        prev_arch = tpl["archetype"]
        if not local_img and not b.get("local_video_path") and tpl["archetype"] in DATA_CAPABLE_ARCHETYPES:
            data_count += 1
        b["vision_gate"] = vg_res
        b["template"] = tpl
        b["archetype"] = tpl["archetype"]
        src_dom = (b.get("photo_source_meta") or {}).get("domain") or "none"
        clip_tag = (b.get("clip_source_meta") or {}).get("provider") or "none"
        print(
            f"  Beat {sid:02d} [{tpl['archetype']:19s}] photo={'OK' if local_img else 'NO'}({src_dom[:18]}) "
            f"clip={clip_tag} vision={vg_res.get('score','-')}/10",
            flush=True,
        )

    stage3_sec = round(time.time() - _t_s3, 1)
    bundle = {
        "job_id": job_id,
        "section": "editorial_real_media",
        "topic": topic,
        "niche": niche,
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "elapsed_sec": round(time.time() - t0, 2),
        "stage_timings": {
            "stage1_agents_sec": stage1_sec,
            "stage2_supervisor_sec": stage2_sec,
            "stage3_media_qa_sec": stage3_sec,
        },
        "video_profile": video_profile,
        "media_coverage": {"total": len(beats), "photos": photo_count, "clips": clip_count, "data_cards": data_count},
        "niche_source_audit": {
            "niche_key": _first_sc.get("niche_key", ""),
            "include_domains_count": _first_sc.get("include_domains_count", 0),
            "rss_feeds_count": _first_sc.get("rss_feeds_count", 0),
            "excluded_domains_count": _first_sc.get("excluded_domains_count", 0),
            "include_domains": _first_sc.get("include_domains", []),
            "rss_feeds": _first_sc.get("rss_feeds", []),
        },
        "supervisor_brain": sup_brain,
        "agents": agent_reports,
        "supervisor": sup_result,
        "parked_3d_section": get_parked_3d_manifest(),
    }

    winner_bundle = {
        "job_id": job_id,
        "topic": topic,
        "niche": niche,
        "research_only": research_only,
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "elapsed_sec": round(time.time() - t0, 2),
        "agents_ok": f"{ok_agents}/5",
        "agent_statuses": {
            r["agent_id"]: {
                "status": r["status"],
                "owned_scrapers": r.get("owned_scrapers", []),
                "provider": (r.get("brain") or {}).get("provider", ""),
                "model": (r.get("brain") or {}).get("model", ""),
                "elapsed_sec": r.get("elapsed_sec", 0),
                "error": r.get("error", ""),
            }
            for r in agent_reports
        },
        "breaker_cooldowns_sec": get_provider_breaker_snapshot(),
        "scrape_invocations": scrape_invocations,
        "duplicate_scrape_count": len(dup_scrapers),
        "relevance_filter_mode": filter_mode,
        "kept_articles_count": len(kept_articles),
        "dropped_off_topic_count": len(dropped_articles),
        "kept_articles": kept_articles,
        "dropped_off_topic_articles": [
            {"title": d.get("title", ""), "url": d.get("url", ""), "score": d.get("relevance_score", 0), "reason": d.get("relevance_reason", "")}
            for d in dropped_articles
        ],
        "photos_pool": shared_harvest["photos"],
        "clips_pool": shared_harvest["clips"],
        "winning_agent_id": sup_result.get("winning_agent_id", ""),
        "executive_verdict": sup_result.get("executive_verdict", ""),
        "voting_matrix": sup_result.get("voting_matrix", []),
        "final_chapter": sup_result.get("final_chapter") or {},
        "supervisor_brain": sup_brain,
    }
    (out_dir / "winner_bundle.json").write_text(json.dumps(winner_bundle, indent=2, ensure_ascii=False), encoding="utf-8")

    (out_dir / "audit_bundle.json").write_text(json.dumps(bundle, indent=2, ensure_ascii=False), encoding="utf-8")
    (out_dir / "chapter_blueprint.json").write_text(json.dumps(sup_result.get("final_chapter") or {}, indent=2, ensure_ascii=False), encoding="utf-8")
    (out_dir / "audit_report.html").write_text(_render_audit_html(bundle), encoding="utf-8")

    print(
        f"[BOARDROOM 4/4] Complete in {bundle['elapsed_sec']}s | Agents={ok_agents}/5 | "
        f"DupScrapes={len(dup_scrapers)} | KeptArts={len(kept_articles)} Dropped={len(dropped_articles)} -> {out_dir}",
        flush=True,
    )
    return bundle


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("topic", nargs="*", help="Topic string")
    ap.add_argument("--niche", default="editorial_real_media")
    ap.add_argument("--research-only", action="store_true")
    args = ap.parse_args()
    t_arg = " ".join(args.topic).strip() or "ISRO Gaganyaan human spaceflight mission 2026 updates"
    run_boardroom_session(t_arg, niche=args.niche, research_only=args.research_only)