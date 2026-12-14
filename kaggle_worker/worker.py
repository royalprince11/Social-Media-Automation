"""
Shorts Empire — Headless Kaggle T4 GPU Render Worker (Zero-Link Queue)
Pulls queued Remotion bundle from Supabase, renders 1080x1920 MP4 in /tmp,
writes ONLY out_<job>.mp4 to /kaggle/working for instant `kaggle kernels output` pull,
deletes temp Supabase zip, marks job done, and auto-shuts off GPU cleanly.
"""
import json
import os
import shutil
import subprocess
import time
import zipfile
from datetime import datetime, timezone
from pathlib import Path

import requests

REPO_OWNER = "royalprince11"
REPO_NAME = "Social-Media-Automation"
OUT_ROOT = Path("/kaggle/working")
TMP_ROOT = Path("/tmp/shorts_empire_gpu")
REPO_DIR = TMP_ROOT / "repo"
BUCKET = "render-bundles"


def _load_secrets() -> dict:
    data = {}
    inp = Path("/kaggle/input")
    if inp.exists():
        for fp in inp.rglob("secrets.json"):
            try:
                data.update(json.loads(fp.read_text(encoding="utf-8")))
            except Exception:
                pass
    return data


SECRETS = _load_secrets()


def _secret(*names: str, default: str = "") -> str:
    for n in names:
        val = (os.getenv(n) or SECRETS.get(n) or "").strip()
        if val:
            return val
    return default


SUPABASE_URL = _secret("SUPABASE_URL").rstrip("/")
SUPABASE_KEY = _secret("SUPABASE_SERVICE_ROLE_KEY", "SUPABASE_SERVICE_KEY", "SUPABASE_KEY")
GH_TOKEN = _secret("GITHUB_TOKEN", "GH_TOKEN")

SB_HEADERS = {
    "apikey": SUPABASE_KEY,
    "Authorization": f"Bearer {SUPABASE_KEY}",
    "Content-Type": "application/json",
}


def run_cmd(cmd, cwd=None, check=True):
    print(f"[CMD] {' '.join(cmd)}", flush=True)
    res = subprocess.run(cmd, cwd=str(cwd) if cwd else None, text=True)
    if check and res.returncode != 0:
        raise RuntimeError(f"Command failed ({res.returncode}): {' '.join(cmd)}")
    return res


def setup_environment() -> Path:
    TMP_ROOT.mkdir(parents=True, exist_ok=True)

    # Install Node 20 + headless Chromium system libs + ffmpeg if needed
    deps_script = (
        "set -e; "
        "if ! command -v node >/dev/null 2>&1 || [ \"$(node -v | cut -d. -f1 | tr -d v)\" -lt 18 ]; then "
        "  curl -fsSL https://deb.nodesource.com/setup_20.x | bash - && apt-get install -y -qq nodejs; "
        "fi; "
        "apt-get update -qq && apt-get install -y -qq ffmpeg "
        "libnss3 libatk1.0-0 libatk-bridge2.0-0 libcups2 libdrm2 libxkbcommon0 "
        "libxcomposite1 libxdamage1 libxfixes3 libxrandr2 libgbm1 libpango-1.0-0 libcairo2 "
        "libasound2t64 || apt-get install -y -qq libasound2 || true"
    )
    run_cmd(["bash", "-lc", deps_script])

    clone_url = (
        f"https://x-access-token:{GH_TOKEN}@github.com/{REPO_OWNER}/{REPO_NAME}.git"
        if GH_TOKEN
        else f"https://github.com/{REPO_OWNER}/{REPO_NAME}.git"
    )
    if REPO_DIR.exists():
        run_cmd(["git", "pull", "--ff-only"], cwd=REPO_DIR)
    else:
        run_cmd(["git", "clone", "--depth", "1", clone_url, str(REPO_DIR)])

    rem_dir = REPO_DIR / "engines" / "remotion_studio"
    if not (rem_dir / "node_modules").exists():
        run_cmd(["npm", "ci", "--no-audit", "--no-fund"], cwd=rem_dir)
    run_cmd(["npx", "remotion", "browser", "ensure"], cwd=rem_dir, check=False)
    return rem_dir


def claim_next_job():
    r = requests.get(
        f"{SUPABASE_URL}/rest/v1/render_jobs",
        headers=SB_HEADERS,
        params={"status": "eq.queued", "order": "created_at.asc", "limit": "1"},
        timeout=20,
    )
    r.raise_for_status()
    rows = r.json()
    if not rows:
        return None
    jid = rows[0]["id"]
    upd = requests.patch(
        f"{SUPABASE_URL}/rest/v1/render_jobs",
        headers={**SB_HEADERS, "Prefer": "return=representation"},
        params={"id": f"eq.{jid}", "status": "eq.queued"},
        json={"status": "rendering", "updated_at": datetime.now(timezone.utc).isoformat()},
        timeout=20,
    )
    upd.raise_for_status()
    claimed = upd.json()
    return claimed[0] if claimed else None


def update_job(jid: str, payload: dict):
    payload["updated_at"] = datetime.now(timezone.utc).isoformat()
    requests.patch(
        f"{SUPABASE_URL}/rest/v1/render_jobs",
        headers=SB_HEADERS,
        params={"id": f"eq.{jid}"},
        json=payload,
        timeout=20,
    ).raise_for_status()


def download_bundle(bundle_path: str, dest_dir: Path):
    url = f"{SUPABASE_URL}/storage/v1/object/{BUCKET}/{bundle_path.lstrip('/')}"
    r = requests.get(
        url,
        headers={"apikey": SUPABASE_KEY, "Authorization": f"Bearer {SUPABASE_KEY}"},
        stream=True,
        timeout=120,
    )
    r.raise_for_status()
    zip_path = dest_dir / "bundle.zip"
    with open(zip_path, "wb") as f:
        for chunk in r.iter_content(chunk_size=1024 * 512):
            if chunk:
                f.write(chunk)
    with zipfile.ZipFile(zip_path, "r") as zf:
        zf.extractall(dest_dir)
    zip_path.unlink(missing_ok=True)


def delete_remote_bundle(bundle_path: str):
    try:
        requests.delete(
            f"{SUPABASE_URL}/storage/v1/object/{BUCKET}",
            headers=SB_HEADERS,
            json={"prefixes": [bundle_path.lstrip("/")]},
            timeout=20,
        )
    except Exception:
        pass


def find_entry(rem_dir: Path) -> str:
    for rel in ("src/index.ts", "src/index.tsx", "src/Root.tsx"):
        if (rem_dir / rel).is_file():
            return rel
    return "src/index.ts"


def process_job(job: dict, rem_dir: Path):
    jid = job["id"]
    topic = job.get("topic", "Untitled")
    out_name = f"out_{jid[:8]}.mp4"
    print(f"\n=== [KAGGLE GPU WORKER] Claimed Job {jid}: {topic} ===", flush=True)

    job_dir = TMP_ROOT / f"job_{jid[:8]}"
    if job_dir.exists():
        shutil.rmtree(job_dir)
    job_dir.mkdir(parents=True, exist_ok=True)

    download_bundle(job["bundle_path"], job_dir)
    delete_remote_bundle(job["bundle_path"])

    bundled_pub = job_dir / "public"
    rem_pub = rem_dir / "public"
    if bundled_pub.exists():
        rem_pub.mkdir(parents=True, exist_ok=True)
        shutil.copytree(bundled_pub, rem_pub, dirs_exist_ok=True)

    props_path = job_dir / "remotion_props.json"
    tmp_mp4 = job_dir / out_name
    final_out = OUT_ROOT / out_name

    t0 = time.time()
    entry = find_entry(rem_dir)
    cores = max(2, min(4, os.cpu_count() or 4))

    rendered = False
    for gl_mode in ("angle", "swangle"):
        cmd = [
            "npx", "remotion", "render",
            entry, "V2ShortStudio", str(tmp_mp4),
            f"--props={props_path}",
            "--codec=h264",
            "--crf=19",
            "--image-format=jpeg",
            "--jpeg-quality=95",
            "--x264-preset=veryfast",
            f"--gl={gl_mode}",
            f"--concurrency={cores}",
            "--overwrite",
        ]
        res = run_cmd(cmd, cwd=rem_dir, check=False)
        if res.returncode == 0 and tmp_mp4.is_file() and tmp_mp4.stat().st_size > 80_000:
            rendered = True
            print(f"[GPU RENDER OK] Rendered via --gl={gl_mode}", flush=True)
            break
        print(f"[GPU RENDER RETRY] --gl={gl_mode} failed (exit {res.returncode}), trying fallback...", flush=True)

    if not rendered:
        raise RuntimeError("Remotion failed on Kaggle under both angle and swangle GL modes")

    shutil.copy2(tmp_mp4, final_out)
    elapsed = round(time.time() - t0, 1)
    size_mb = round(final_out.stat().st_size / (1024 * 1024), 2)
    print(f"[KAGGLE GPU COMPLETE] {final_out.name} ({size_mb} MB) in {elapsed}s", flush=True)

    update_job(jid, {
        "status": "done",
        "output_video_url": out_name,
        "error_log": None,
    })
    shutil.rmtree(job_dir, ignore_errors=True)


def main():
    if not (SUPABASE_URL and SUPABASE_KEY):
        raise SystemExit("Missing SUPABASE_URL or SUPABASE_SERVICE_ROLE_KEY in private Kaggle dataset!")

    rem_dir = setup_environment()
    processed = 0
    while True:
        job = claim_next_job()
        if not job:
            print(f"[KAGGLE GPU WORKER] Queue empty after {processed} job(s). Shutting down GPU cleanly.", flush=True)
            break
        try:
            process_job(job, rem_dir)
            processed += 1
        except Exception as exc:
            err = f"{type(exc).__name__}: {str(exc)[:500]}"
            print(f"[JOB FAILED] {job['id']}: {err}", flush=True)
            update_job(job["id"], {"status": "failed", "error_log": err})


if __name__ == "__main__":
    main()
# BUILD_NONCE: init
