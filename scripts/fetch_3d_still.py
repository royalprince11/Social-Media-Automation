"""Generate stylized 3D-style editorial stills via Cloudflare Workers AI (Flux-1-Schnell).

CLI:
  python scripts/fetch_3d_still.py --prompt "<scene>" --out "<path.png>" [--style editorial_3d|isometric|cutaway|dark_news] [--no-dotenv]

Reads CLOUDFLARE_ACCOUNT_ID and CLOUDFLARE_API_TOKEN from env / `.env`.
Strict JSON stdout; fail-soft; NEVER prints, logs, or returns API keys/tokens.
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import sys
from pathlib import Path
from typing import Dict, Tuple

import httpx

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

STYLE_PROMPTS: Dict[str, str] = {
    "editorial_3d": (
        "stylized 3D editorial illustration, studio softbox lighting, subtle amber rim light, "
        "crisp detail, deep dark charcoal background, clean composition for vertical 9:16 video"
    ),
    "isometric": (
        "clean isometric 3D diorama editorial illustration, sharp architectural silhouettes, "
        "studio softbox lighting, crisp detail, deep dark charcoal background"
    ),
    "cutaway": (
        "3D technical cutaway cross-section editorial illustration, clean labeled-free visual clarity, "
        "studio softbox lighting, crisp detail, deep dark charcoal background"
    ),
    "dark_news": (
        "cinematic dark editorial 3D newsroom visual, high-contrast studio softbox lighting, "
        "warm amber highlight, crisp detail, deep dark charcoal background"
    ),
}
HARD_GUARDRAILS = "NO text, NO letters, NO numbers, NO captions, NO watermark, NO logos, NO UI overlays"
CF_MODEL = "@cf/black-forest-labs/flux-1-schnell"


def _load_cf_creds(*, use_dotenv: bool = True) -> Tuple[str, str]:
    env_data: Dict[str, str] = {}
    if use_dotenv:
        try:
            from boardroom_engine.brains import load_env  # type: ignore

            env_data = dict(load_env() or {})
        except Exception:
            pass
    # Explicit process env takes precedence (including empty string to disable in tests)
    acct = os.environ["CLOUDFLARE_ACCOUNT_ID"] if "CLOUDFLARE_ACCOUNT_ID" in os.environ else env_data.get("CLOUDFLARE_ACCOUNT_ID", "")
    tok = os.environ["CLOUDFLARE_API_TOKEN"] if "CLOUDFLARE_API_TOKEN" in os.environ else env_data.get("CLOUDFLARE_API_TOKEN", "")
    return str(acct or "").strip(), str(tok or "").strip()


def generate_3d_still(
    prompt: str,
    out_path: Path,
    *,
    style: str = "editorial_3d",
    use_dotenv: bool = True,
    steps: int = 4,
) -> Dict[str, object]:
    clean_prompt = " ".join(str(prompt or "").split()).strip()
    if len(clean_prompt) < 4:
        return {"ok": False, "reason": "empty_prompt"}

    acct, tok = _load_cf_creds(use_dotenv=use_dotenv)
    if not (acct and tok):
        return {"ok": False, "reason": "cloudflare_creds_missing"}

    style_key = style if style in STYLE_PROMPTS else "editorial_3d"
    full_prompt = f"{clean_prompt}, {STYLE_PROMPTS[style_key]}, {HARD_GUARDRAILS}"

    try:
        r = httpx.post(
            f"https://api.cloudflare.com/client/v4/accounts/{acct}/ai/run/{CF_MODEL}",
            headers={"Authorization": f"Bearer {tok}", "Content-Type": "application/json"},
            json={"prompt": full_prompt, "steps": max(2, min(8, int(steps)))},
            timeout=50.0,
        )
        if r.status_code != 200:
            return {"ok": False, "reason": f"cf_flux_http_{r.status_code}"}

        img_bytes = b""
        ctype = (r.headers.get("content-type") or "").lower()
        if "image/" in ctype:
            img_bytes = r.content
        else:
            data = r.json()
            b64 = ((data.get("result") or {}).get("image") or "") if isinstance(data, dict) else ""
            if b64:
                img_bytes = base64.b64decode(b64)

        if not img_bytes or len(img_bytes) < 2048:
            return {"ok": False, "reason": "cf_flux_empty_image"}

        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(img_bytes)
        return {
            "ok": True,
            "path": str(out_path),
            "style": style_key,
            "size_kb": round(len(img_bytes) / 1024.0, 1),
        }
    except Exception as exc:
        return {"ok": False, "reason": f"cf_flux_error:{type(exc).__name__}"}


def main() -> int:
    ap = argparse.ArgumentParser(description="Generate stylized 3D editorial still via Cloudflare Flux-1-Schnell")
    ap.add_argument("--prompt", required=True, help="Scene description (text-free editorial subject)")
    ap.add_argument("--out", required=True, help="Output PNG path")
    ap.add_argument("--style", choices=list(STYLE_PROMPTS.keys()), default="editorial_3d")
    ap.add_argument("--steps", type=int, default=4)
    ap.add_argument("--no-dotenv", action="store_true", help="Read credentials only from process env")
    args = ap.parse_args()

    res = generate_3d_still(
        args.prompt,
        Path(args.out),
        style=args.style,
        use_dotenv=not bool(args.no_dotenv),
        steps=args.steps,
    )
    print(json.dumps(res, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
