"""Book-Chapter Story Dossier Builder & Telegram Vault Publisher (V2 Core).

Creates a structured Markdown chapter dossier (`chapter_dossier.md`) in each job folder
and posts a cleanly chunked copy (<= 3,900 chars/msg) to `TELEGRAM_VAULT_CHANNEL_ID`
(fail-soft if unconfigured).

100% zero-cost & strictly free of secrets.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import httpx

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from boardroom_engine.brains import load_env  # noqa: E402


def _extract_facts(bundle: Dict[str, Any], beats: List[Dict[str, Any]]) -> List[str]:
    facts: List[str] = []
    seen = set()

    def _add(val: Any) -> None:
        s = str(val or "").strip()
        if not s or len(s) < 12:
            return
        low = s.lower()[:80]
        if low in seen:
            return
        seen.add(low)
        facts.append(s[:220])

    for key in ("verified_facts", "key_facts", "facts"):
        arr = bundle.get(key)
        if isinstance(arr, list):
            for it in arr:
                _add(it.get("fact") if isinstance(it, dict) else it)

    winner = bundle.get("winner") if isinstance(bundle.get("winner"), dict) else {}
    for key in ("verified_facts", "key_facts", "facts"):
        arr = winner.get(key)
        if isinstance(arr, list):
            for it in arr:
                _add(it.get("fact") if isinstance(it, dict) else it)

    for rep in (bundle.get("agents") or []):
        if not isinstance(rep, dict):
            continue
        prop = rep.get("proposal") if isinstance(rep.get("proposal"), dict) else {}
        for key in ("verified_facts", "key_facts", "facts", "highlights"):
            arr = prop.get(key)
            if isinstance(arr, list):
                for it in arr:
                    _add(it.get("fact") if isinstance(it, dict) else it)
        if len(facts) >= 5:
            break

    if len(facts) < 4:
        for b in beats:
            if not isinstance(b, dict):
                continue
            _add(b.get("caption_text") or b.get("narration") or b.get("headline"))
            if len(facts) >= 5:
                break
    return facts[:5]


def _extract_sources(bundle: Dict[str, Any], harvest: Dict[str, Any]) -> List[Dict[str, str]]:
    out: List[Dict[str, str]] = []
    seen = set()

    def _push(title: Any, pub: Any, date: Any, url: Any) -> None:
        u = str(url or "").strip()
        t = str(title or "").strip()
        if not (u or t):
            return
        key = (u or t).lower()[:120]
        if key in seen:
            return
        seen.add(key)
        out.append({
            "title": t[:120] or "(untitled)",
            "publisher": str(pub or "Web").strip()[:60],
            "date": str(date or "-").strip()[:32],
            "url": u[:300],
        })

    for pool_name in ("articles", "news", "sources", "search_results"):
        arr = harvest.get(pool_name)
        if isinstance(arr, list):
            for it in arr:
                if isinstance(it, dict):
                    _push(
                        it.get("title") or it.get("headline"),
                        it.get("source") or it.get("publisher") or it.get("domain"),
                        it.get("date") or it.get("published_at") or it.get("published"),
                        it.get("url") or it.get("link"),
                    )
    for rep in (bundle.get("agents") or []):
        if not isinstance(rep, dict):
            continue
        for key in ("sources", "articles"):
            arr = rep.get(key)
            if isinstance(arr, list):
                for it in arr:
                    if isinstance(it, dict):
                        _push(
                            it.get("title") or it.get("headline"),
                            it.get("source") or it.get("publisher"),
                            it.get("date") or it.get("published_at"),
                            it.get("url") or it.get("link"),
                        )
    return out[:12]


def build_chapter_dossier(
    *,
    queue_id: int = 0,
    job_id: str = "",
    topic: str = "",
    niche: str = "",
    age_hours: Optional[float] = None,
    recommended_slot_ist: str = "",
    runner: str = "",
    duration_sec: float = 0.0,
    beats: Optional[List[Dict[str, Any]]] = None,
    photos: Optional[List[Dict[str, Any]]] = None,
    clips: Optional[List[Dict[str, Any]]] = None,
    bundle: Optional[Dict[str, Any]] = None,
    harvest: Optional[Dict[str, Any]] = None,
    seo: Optional[Dict[str, Any]] = None,
    env: Optional[Dict[str, str]] = None,
) -> str:
    """Build structured Book-Chapter Story Dossier Markdown."""
    b_obj = bundle if isinstance(bundle, dict) else {}
    h_obj = harvest if isinstance(harvest, dict) else {}
    beat_list = [b for b in (beats or []) if isinstance(b, dict)]
    photo_list = [p for p in (photos or []) if isinstance(p, dict)]
    clip_list = [c for c in (clips or []) if isinstance(c, dict)]
    seo_obj = seo if isinstance(seo, dict) else {}

    t_clean = str(topic or b_obj.get("topic") or seo_obj.get("yt_title") or "Untitled Story").strip()
    n_clean = str(niche or b_obj.get("niche") or "breaking_news").strip()
    r_clean = str(runner or "studio").strip()
    slot_lbl = str(recommended_slot_ist or "").strip()
    if not slot_lbl and env is not None:
        try:
            from scripts.social_sync import _compute_smart_slot_ist
            urgent = n_clean.lower() in ("breaking_news", "breaking_disaster")
            _, slot_lbl = _compute_smart_slot_ist(env, exclude_qid=int(queue_id or 0), use_jitter=False, urgent=urgent)
        except Exception:
            slot_lbl = "Next peak IST slot"
    if not slot_lbl:
        slot_lbl = "Next peak IST slot"

    fresh_txt = f"{float(age_hours):.1f}h ago" if age_hours is not None else "n/a"
    ep_tag = f"Queue #{queue_id}" if queue_id else (job_id or "Standalone")
    facts = _extract_facts(b_obj, beat_list)
    sources = _extract_sources(b_obj, h_obj)

    what_happened = ""
    if seo_obj.get("description"):
        what_happened = str(seo_obj["description"]).splitlines()[0].strip()[:280]
    if not what_happened and beat_list:
        what_happened = str(beat_list[0].get("caption_text") or beat_list[0].get("headline") or "").strip()[:280]
    if not what_happened:
        what_happened = t_clean

    why_india = str(
        b_obj.get("india_angle")
        or (b_obj.get("winner") or {}).get("india_angle")
        or f"Explains core impact and key context for Indian viewers under `{n_clean}`."
    ).strip()[:240]

    lines = [
        f"📖 STORY CHAPTER DOSSIER — {ep_tag}",
        f"Topic: {t_clean}",
        f"Job ID: {job_id or '-'} | Niche: {n_clean} | Freshness: {fresh_txt}",
        f"Recommended IST Slot: {slot_lbl}",
        "",
        "## 1. Story Brief",
        f"- **What Happened:** {what_happened}",
        "- **Key Verified Facts:**",
    ]
    if facts:
        for fc in facts:
            lines.append(f"  - {fc}")
    else:
        lines.append("  - (See linked sources below.)")
    lines.append(f"- **Why It Matters to India:** {why_india}")

    lines.extend(["", "## 2. Sources & Articles"])
    if sources:
        for s in sources:
            u_part = f" — {s['url']}" if s["url"] else ""
            lines.append(f"- {s['title']} | {s['publisher']} | {s['date']}{u_part}")
    else:
        lines.append("- (No structured article list recorded; check sources_used.txt.)")

    lines.extend(["", "## 3. Media Inventory"])
    if photo_list or clip_list:
        for p in photo_list[:14]:
            lines.append(f"- [PHOTO] {p.get('filename') or '-'} | Credit: {p.get('source') or 'Verified'}")
        for c in clip_list[:8]:
            lines.append(f"- [CLIP] {c.get('filename') or '-'} | Credit: {c.get('source') or 'Archive'}")
    else:
        lines.append("- (No media inventory attached.)")

    lines.extend([
        "",
        "## 4. Render Blueprint",
        f"- Runner: {r_clean} | Duration: {float(duration_sec or 0.0):.1f}s | Beats: {len(beat_list)}",
    ])
    for i, b in enumerate(beat_list[:14], 1):
        tpl = str(b.get("template") or b.get("visual_type") or b.get("scene_type") or "beat").strip()
        hl = str(b.get("headline") or b.get("caption_text") or "").replace("\n", " ").strip()[:80]
        lines.append(f"  {i}. [{tpl}] {hl}")

    return "\n".join(lines).strip() + "\n"


def save_chapter_dossier(job_dir: Path, dossier_md: str) -> Path:
    jp = Path(job_dir)
    jp.mkdir(parents=True, exist_ok=True)
    out = jp / "chapter_dossier.md"
    out.write_text(str(dossier_md or ""), encoding="utf-8")
    return out


def _split_telegram_chunks(text: str, max_len: int = 3900) -> List[str]:
    raw = str(text or "").strip()
    if not raw:
        return []
    if len(raw) <= max_len:
        return [raw]
    chunks: List[str] = []
    cur = ""
    for line in raw.splitlines(keepends=True):
        if len(line) > max_len:
            if cur.strip():
                chunks.append(cur.strip())
                cur = ""
            for i in range(0, len(line), max_len):
                chunks.append(line[i : i + max_len].strip())
            continue
        if len(cur) + len(line) > max_len:
            if cur.strip():
                chunks.append(cur.strip())
            cur = line
        else:
            cur += line
    if cur.strip():
        chunks.append(cur.strip())
    return chunks


def publish_dossier_to_vault(dossier_text: str, env: Optional[Dict[str, str]] = None) -> Tuple[bool, str]:
    """Send Story Chapter Dossier to TELEGRAM_VAULT_CHANNEL_ID (gated off by default; VAULT_POST_DOSSIERS=true to enable)."""
    e = env if env is not None else load_env()
    if str(e.get("VAULT_POST_DOSSIERS") or os.environ.get("VAULT_POST_DOSSIERS") or "false").strip().lower() not in ("1", "true", "yes"):
        return False, "vault_dossier_posting_disabled"
    tok = str(e.get("TELEGRAM_BOT_TOKEN") or "").strip()
    vcid = str(e.get("TELEGRAM_VAULT_CHANNEL_ID") or os.environ.get("TELEGRAM_VAULT_CHANNEL_ID") or "").strip()
    if not vcid:  # [PATCH] vault_id_supabase_fallback
        _u = str(e.get("SUPABASE_URL") or os.environ.get("SUPABASE_URL") or "").strip().rstrip("/")
        _k = str(e.get("SUPABASE_SERVICE_ROLE_KEY") or e.get("SUPABASE_KEY") or os.environ.get("SUPABASE_SERVICE_ROLE_KEY") or "").strip()
        if _u and _k:
            try:
                _rv = httpx.get(
                    f"{_u}/rest/v1/vault_packs?select=vault_chat_id&vault_chat_id=not.is.null&vault_chat_id=neq.&order=id.desc&limit=1",
                    headers={"apikey": _k, "Authorization": f"Bearer {_k}"},
                    timeout=10.0,
                )
                if _rv.status_code == 200 and _rv.json():
                    vcid = str(_rv.json()[0].get("vault_chat_id") or "").strip()
            except Exception:
                pass
    if not (tok and vcid):
        return False, "vault_channel_not_configured"
    chunks = _split_telegram_chunks(dossier_text, max_len=3900)
    if not chunks:
        return False, "empty_dossier"
    sent = 0
    for idx, ch in enumerate(chunks, 1):
        prefix = f"[{idx}/{len(chunks)}]\n" if len(chunks) > 1 else ""
        try:
            r = httpx.post(
                f"https://api.telegram.org/bot{tok}/sendMessage",
                json={
                    "chat_id": vcid,
                    "text": (prefix + ch)[:3950],
                    "disable_web_page_preview": True,
                },
                timeout=20.0,
            )
            if r.status_code == 200 and bool(r.json().get("ok")):
                sent += 1
            else:
                return False, f"HTTP_{r.status_code}:sent_{sent}/{len(chunks)}"
        except Exception as exc:
            return False, f"{type(exc).__name__}:sent_{sent}/{len(chunks)}"
    return True, f"sent_{sent}/{len(chunks)}"


def build_dossier_from_job_dir(job_dir: Path, *, queue_id: int = 0, runner: str = "", env: Optional[Dict[str, str]] = None) -> Tuple[Path, str]:
    jp = Path(job_dir)

    def _read_json(name: str) -> Dict[str, Any]:
        fp = jp / name
        if fp.is_file():
            try:
                d = json.loads(fp.read_text(encoding="utf-8"))
                return d if isinstance(d, dict) else {}
            except Exception:
                return {}
        return {}

    bundle = _read_json("audit_bundle.json")
    harvest = _read_json("shared_harvest.json")
    timings = _read_json("timings.json")
    seo = _read_json("seo_package.json") or _read_json("seo_pkg.json")
    sk_props = _read_json("studio_kit_props.json")
    beats = sk_props.get("beats") or timings.get("beats") or []
    photos = bundle.get("photos") or []
    if not photos and isinstance(bundle.get("winner"), dict):
        photos = bundle["winner"].get("photos_pool") or []
    clips = bundle.get("clips") or []
    md = build_chapter_dossier(
        queue_id=queue_id,
        job_id=jp.name,
        topic=str(bundle.get("topic") or seo.get("yt_title") or ""),
        niche=str(bundle.get("niche") or ""),
        age_hours=bundle.get("age_hours"),
        runner=runner or str((bundle.get("gh_fallback") or {}).get("render_mode") or "antigravity_local"),
        duration_sec=float(timings.get("total_duration_sec") or 0.0),
        beats=beats if isinstance(beats, list) else [],
        photos=photos if isinstance(photos, list) else [],
        clips=clips if isinstance(clips, list) else [],
        bundle=bundle,
        harvest=harvest,
        seo=seo,
        env=env,
    )
    out_fp = save_chapter_dossier(jp, md)
    return out_fp, md


def main() -> int:
    ap = argparse.ArgumentParser(description="Build & publish Story Chapter Dossier")
    ap.add_argument("--job-dir", required=True)
    ap.add_argument("--queue-id", type=int, default=0)
    ap.add_argument("--runner", default="")
    ap.add_argument("--no-vault", action="store_true")
    args = ap.parse_args()
    env = load_env()
    out_fp, md = build_dossier_from_job_dir(Path(args.job_dir), queue_id=args.queue_id, runner=args.runner, env=env)
    ok_v, info_v = (False, "skipped") if args.no_vault else publish_dossier_to_vault(md, env=env)
    print(json.dumps({"ok": True, "path": str(out_fp), "chars": len(md), "vault_ok": ok_v, "vault_info": info_v}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
