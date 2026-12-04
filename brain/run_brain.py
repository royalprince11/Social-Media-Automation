"""
Autonomous Social Media Brain CLI:
  python -m brain.run_brain --scan
  python -m brain.run_brain --scan --niches tech_ai,finance_business
  python -m brain.run_brain --auto --niche tech_ai
  python -m brain.run_brain --bot
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _load_dotenv():
    env_p = ROOT / ".env"
    if not env_p.is_file():
        return
    for ln in env_p.read_text(encoding="utf-8-sig", errors="ignore").splitlines():
        if "=" in ln and not ln.strip().startswith("#"):
            k, v = ln.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    _load_dotenv()

    from brain.memory import BrainMemory
    from brain.playbook_trainer import train_niche_playbook
    from brain.spy_radar import scan_niche_radar
    from brain.telegram_hq import TelegramHQ
    from brain.watchlist import DEFAULT_WATCHLIST

    ap = argparse.ArgumentParser(description="Shorts Empire Autonomous Self-Learning Brain")
    ap.add_argument("--scan", action="store_true", help="Scan YouTubers + live news & self-train playbooks")
    ap.add_argument("--niches", default="all", help="Comma-separated niches or 'all'")
    ap.add_argument("--auto", action="store_true", help="Auto-pick #1 viral idea from learned playbook and render Short")
    ap.add_argument("--niche", default="tech_ai", help="Target niche for --auto mode")
    ap.add_argument("--topic", default="", help="Optional custom topic override for --auto mode")
    ap.add_argument("--style", default="auto", help="Optional style override for --auto mode")
    ap.add_argument("--bot", action="store_true", help="Run interactive Telegram Command Center")
    args = ap.parse_args()

    mem = BrainMemory()
    mem.seed_watchlist(DEFAULT_WATCHLIST)
    tg = TelegramHQ()

    if args.bot:
        tg.run_polling_bot()
        return

    if args.scan:
        target_niches = list(DEFAULT_WATCHLIST.keys()) if args.niches == "all" else [x.strip() for x in args.niches.split(",") if x.strip()]
        print(f"\n=== [AUTONOMOUS BRAIN] Starting YouTuber Spy + Playbook Self-Training ({len(target_niches)} niches) ===")
        for n in target_niches:
            res = scan_niche_radar(mem, n)
            pb = train_niche_playbook(mem, n, res)
            print(f"\n--- LEARNED PLAYBOOK: {n.upper()} (Best Style: {pb['recommended_style']}) ---")
            top_out = res.get("top_outliers") or []
            if top_out:
                o0 = top_out[0]
                print(f"  #1 Spy Outlier: [{o0['outlier_score']}x | {o0['views']:,} views] {o0['channel_handle']} -> {o0['title'][:85]}")
            print("  Winning Hook Formulas:")
            for hk in (pb.get("winning_hooks") or [])[:2]:
                print(f"    * {hk}")
            print("  Top 3 Ready-to-Render Viral Ideas:")
            for i, idea in enumerate((pb.get("top_ideas") or [])[:3], 1):
                print(f"    {i}. [{idea['viral_score']}/100 | {idea['style']}] {idea['topic']}")
                if idea.get("hook_preview"):
                    print(f"       Hook: {idea['hook_preview']}")
        st = mem.stats_summary()
        print(
            f"\n=== [BRAIN MEMORY SAVED] Channels={st['channels']} | Videos Tracked={st['tracked_videos']} | "
            f"Playbooks={st['playbooks']} | Supabase Cloud={st['cloud_supabase']} | Telegram={tg.enabled} ==="
        )
        if tg.enabled:
            tg.send_text(tg.format_brief(mem))
            print("[TelegramHQ] Daily Viral Brief sent to your Telegram!")
        return

    if args.auto:
        from v2_studio.render_v2 import render_v2_short
        custom_topic = str(args.topic or "").strip()
        if custom_topic:
            chosen_topic = custom_topic
            chosen_style = args.style or "auto"
            hook_preview = ""
        else:
            pb = mem.get_playbook(args.niche)
            already = {t.strip().lower() for t in mem.get_recent_produced_topics(limit=50)}
            fresh_ideas = [it for it in ((pb or {}).get("top_ideas") or []) if str(it.get("topic") or "").strip().lower() not in already]
            if not fresh_ideas:
                res = scan_niche_radar(mem, args.niche)
                pb = train_niche_playbook(mem, args.niche, res)
                fresh_ideas = [it for it in ((pb or {}).get("top_ideas") or []) if str(it.get("topic") or "").strip().lower() not in already] or (pb.get("top_ideas") or [])
            top = fresh_ideas[0]
            chosen_topic = top["topic"]
            chosen_style = top.get("style", "aevy_doc") if args.style == "auto" else args.style
            hook_preview = top.get("hook_preview", "")

        print(f"\n=== [AUTOPILOT] Producing Short for '{args.niche}': {chosen_topic} (style={chosen_style}) ===")
        mp4 = render_v2_short(chosen_topic, style=chosen_style, niche=args.niche)
        mem.log_produced_video(args.niche, chosen_topic, chosen_style, str(mp4))
        if tg.enabled:
            cap = f"[{args.niche.upper()}] {chosen_topic}" + (f"\nHook: {hook_preview}" if hook_preview else "")
            tg.send_video(mp4, caption=cap)
        return

    ap.print_help()


if __name__ == "__main__":
    main()
