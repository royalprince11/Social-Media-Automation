"""
Shorts Empire V22.0 — Full Autonomous 4-Core Kaggle Cloud Studio (Zero GitHub Dependency)
100% Private Repo + Unlimited Free 4-Core CPU Hours + Instant 10-sec Boot.
Runs end-to-end: Research -> V22 Multi-Format Script -> TTS -> Visuals -> 4-Core Remotion ->
Supabase Studio Dashboard Sync -> Telegram Media Vault Upload -> Clean Auto-Shutdown.
"""
import json
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

REPO_OWNER = "royalprince11"
REPO_NAME = "Social-Media-Automation"
TMP_ROOT = Path("/tmp/shorts_empire_cloud")
REPO_DIR = TMP_ROOT / "repo"

# Trigger config (updated automatically when pushed via CLI or Cloudflare Cron)
DIRECT_JOB = {
    "niche": "india_geopolitics",
    "topic": "Asia Power Index 2026: How India locked Rank 3 ahead of Japan and why Pakistan dropped to 16th place",
    "style": "auto",
}


def load_private_secrets() -> dict:
    data = {}
    inp = Path("/kaggle/input")
    if inp.exists():
        for fp in inp.rglob("secrets.json"):
            try:
                loaded = json.loads(fp.read_text(encoding="utf-8"))
                if isinstance(loaded, dict):
                    data.update(loaded)
            except Exception as exc:
                print(f"[Secrets WARN] {fp}: {exc}", flush=True)
    for k, v in data.items():
        if v is not None and str(v).strip():
            os.environ[str(k)] = str(v).strip()
    os.environ["CLOUD_MODE"] = "1"
    os.environ["PYTHONUNBUFFERED"] = "1"
    os.environ["RENDER_BACKEND"] = "local_cpu"  # Render directly on Kaggle's 4 CPU cores!
    return data


def run_cmd(cmd, cwd=None, check=True):
    safe_cmd = " ".join(c if "x-access-token:" not in c else "https://x-access-token:***@github.com/..." for c in cmd)
    print(f"[CMD] {safe_cmd}", flush=True)
    res = subprocess.run(cmd, cwd=str(cwd) if cwd else None, text=True)
    if check and res.returncode != 0:
        raise RuntimeError(f"Command failed ({res.returncode}): {' '.join(cmd)}")
    return res


def setup_cloud_studio() -> Path:
    TMP_ROOT.mkdir(parents=True, exist_ok=True)
    gh_tok = os.getenv("GITHUB_TOKEN", "").strip()

    # 1. Node 20 + ffmpeg + Chromium libs
    deps = (
        "set -e; "
        "if ! command -v node >/dev/null 2>&1 || [ \"$(node -v | cut -d. -f1 | tr -d v)\" -lt 18 ]; then "
        "  curl -fsSL https://deb.nodesource.com/setup_20.x | bash - && apt-get install -y -qq nodejs; "
        "fi; "
        "apt-get update -qq && apt-get install -y -qq ffmpeg "
        "libnss3 libatk1.0-0 libatk-bridge2.0-0 libcups2 libdrm2 libxkbcommon0 "
        "libxcomposite1 libxdamage1 libxfixes3 libxrandr2 libgbm1 libpango-1.0-0 libcairo2 "
        "libasound2t64 || apt-get install -y -qq libasound2 || true"
    )
    run_cmd(["bash", "-lc", deps])

    # 2. Lightweight Python deps for brain/v2_studio
    run_cmd([
        sys.executable, "-m", "pip", "install", "--quiet",
        "httpx", "python-dotenv", "numpy", "pillow", "yt-dlp",
        "beautifulsoup4", "trafilatura", "ddgs", "edge-tts", "gradio_client",
    ])

    # 3. Clone PRIVATE repo cleanly into /tmp
    clone_url = (
        f"https://x-access-token:{gh_tok}@github.com/{REPO_OWNER}/{REPO_NAME}.git"
        if gh_tok
        else f"https://github.com/{REPO_OWNER}/{REPO_NAME}.git"
    )
    if REPO_DIR.exists():
        run_cmd(["git", "pull", "--ff-only"], cwd=REPO_DIR)
    else:
        run_cmd(["git", "clone", "--depth", "1", clone_url, str(REPO_DIR)])

    # 4. Install Remotion Studio & Chromium browser
    rem_dir = REPO_DIR / "engines" / "remotion_studio"
    if not (rem_dir / "node_modules").exists():
        run_cmd(["npm", "ci", "--no-audit", "--no-fund"], cwd=rem_dir)
    run_cmd(["npx", "remotion", "browser", "ensure"], cwd=rem_dir, check=False)
    return REPO_DIR


def claim_autopilot_job():
    sb_url = (os.getenv("SUPABASE_URL") or "").rstrip("/")
    sb_key = os.getenv("SUPABASE_SERVICE_ROLE_KEY") or os.getenv("SUPABASE_KEY") or ""
    if not (sb_url and sb_key):
        return None
    hdrs = {"apikey": sb_key, "Authorization": f"Bearer {sb_key}", "Content-Type": "application/json"}
    r = requests.get(
        f"{sb_url}/rest/v1/render_jobs",
        headers=hdrs,
        params={"status": "eq.autopilot_queued", "order": "created_at.asc", "limit": "1"},
        timeout=20,
    )
    if not r.ok or not r.json():
        return None
    row = r.json()[0]
    jid = row["id"]
    upd = requests.patch(
        f"{sb_url}/rest/v1/render_jobs",
        headers={**hdrs, "Prefer": "return=representation"},
        params={"id": f"eq.{jid}", "status": "eq.autopilot_queued"},
        json={"status": "rendering", "updated_at": datetime.now(timezone.utc).isoformat()},
        timeout=20,
    )
    return upd.json()[0] if upd.ok and upd.json() else None


def mark_job(jid: str, status: str, err: str = None):
    sb_url = (os.getenv("SUPABASE_URL") or "").rstrip("/")
    sb_key = os.getenv("SUPABASE_SERVICE_ROLE_KEY") or os.getenv("SUPABASE_KEY") or ""
    if not (sb_url and sb_key and jid):
        return
    hdrs = {"apikey": sb_key, "Authorization": f"Bearer {sb_key}", "Content-Type": "application/json"}
    requests.patch(
        f"{sb_url}/rest/v1/render_jobs",
        headers=hdrs,
        params={"id": f"eq.{jid}"},
        json={"status": status, "error_log": err, "updated_at": datetime.now(timezone.utc).isoformat()},
        timeout=20,
    )


def run_studio_production(repo_dir: Path, niche: str, topic: str, style: str):
    cmd = [sys.executable, "-m", "brain.run_brain", "--auto", "--niche", niche, "--style", style]
    if topic and topic.strip().upper() != "AUTO":
        cmd.extend(["--topic", topic.strip()])
    print(f"\n=== [KAGGLE AUTONOMOUS STUDIO] Starting: niche={niche} | topic={topic} ===", flush=True)
    t0 = time.time()
    run_cmd(cmd, cwd=repo_dir, check=True)
    print(f"=== [KAGGLE AUTONOMOUS STUDIO] COMPLETED in {round(time.time() - t0, 1)}s! ===", flush=True)


def main():
    secrets = load_private_secrets()
    print(f"[KAGGLE STUDIO V22] Loaded {len(secrets)} private env keys | CPU cores={os.cpu_count()}", flush=True)
    repo_dir = setup_cloud_studio()

    ran_any = False
    while True:
        job = claim_autopilot_job()
        if not job:
            break
        jid = job["id"]
        try:
            run_studio_production(
                repo_dir,
                niche=str(job.get("niche") or "india_geopolitics"),
                topic=str(job.get("topic") or "AUTO"),
                style=str(job.get("style") or "auto"),
            )
            mark_job(jid, "done")
            ran_any = True
        except Exception as exc:
            mark_job(jid, "failed", str(exc)[:500])
            raise

    if not ran_any and DIRECT_JOB.get("topic"):
        run_studio_production(
            repo_dir,
            niche=DIRECT_JOB["niche"],
            topic=DIRECT_JOB["topic"],
            style=DIRECT_JOB["style"],
        )


if __name__ == "__main__":
    main()
# BUILD_NONCE: v250_1797270795
