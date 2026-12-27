"""Commercial-safe real .glb & .hdr asset fetcher for Local Antigravity 3D renders.

CLI:
  python scripts/fetch_3d_asset.py --query "gold bar" --out-dir <episode_public_assets> [--type model|hdri] [--allow-ai-gen] [--image <path>]

Resolution chain (strictly commercial-safe, fail-soft JSON stdout):
  1. Persistent local cache: `assets/3d_library/{models|hdri}/` + `credits.json`
  2. Poly Haven API (CC0, zero API key required)
  3. Sketchfab API (optional, ONLY if SKETCHFAB_API_TOKEN set; cc0,by only)
  4. Poly Pizza API (optional, ONLY if POLY_PIZZA_API_KEY set; CC0/CC-BY only)
  5. Optional TRELLIS.2 AI image->3D (ONLY with --allow-ai-gen and existing gradio_client)

NEVER prints, logs, or stores API keys, tokens, or secrets.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple
from urllib.parse import quote

import httpx

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

CACHE_DIR = ROOT_DIR / "assets" / "3d_library"
MODELS_CACHE_DIR = CACHE_DIR / "models"
HDRI_CACHE_DIR = CACHE_DIR / "hdri"
CREDITS_FILE = CACHE_DIR / "credits.json"

UA = "NewspaperExclusiveStudio/1.0 (+editorial-3d-pipeline)"
MAX_GLB_BYTES = 25_000_000
MAX_HDRI_BYTES = 25_000_000
_STOPWORDS = {
    "a", "an", "the", "of", "in", "on", "for", "and", "or", "with", "to", "3d", "model", "glb", "hdri", "hdr", "free",
}


def _load_env_safe() -> Dict[str, str]:
    env: Dict[str, str] = {}
    try:
        from boardroom_engine.brains import load_env  # type: ignore

        env = dict(load_env() or {})
    except Exception:
        pass
    for k, v in os.environ.items():
        if v and k not in env:
            env[k] = v
    return env


def _slugify(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "_", str(text or "").lower()).strip("_")
    return s[:64] or "asset"


def _query_tokens(text: str) -> Set[str]:
    return {
        tok for tok in re.findall(r"[a-z0-9]+", str(text or "").lower())
        if len(tok) >= 2 and tok not in _STOPWORDS
    }


def _load_credits() -> Dict[str, Dict[str, Any]]:
    if not CREDITS_FILE.is_file():
        return {}
    try:
        obj = json.loads(CREDITS_FILE.read_text(encoding="utf-8"))
        return obj if isinstance(obj, dict) else {}
    except Exception:
        return {}


def _save_credits(credits: Dict[str, Dict[str, Any]]) -> None:
    try:
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        CREDITS_FILE.write_text(json.dumps(credits, indent=2, ensure_ascii=False), encoding="utf-8")
    except Exception:
        pass


def _record_credit(
    cache_key: str,
    *,
    asset_type: str,
    query: str,
    source: str,
    url: str,
    license_name: str,
    credit: str,
    filename: str,
) -> None:
    credits = _load_credits()
    credits[cache_key] = {
        "type": asset_type,
        "query": query,
        "source": source,
        "url": url,
        "license": license_name,
        "credit": credit,
        "filename": filename,
        "cached_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    _save_credits(credits)


def _is_valid_glb_bytes(data: bytes) -> Tuple[bool, str]:
    if not data or len(data) < 4096:
        return False, f"glb_too_small_{len(data)}B"
    if len(data) > MAX_GLB_BYTES:
        return False, f"glb_too_large_{len(data) // 1024}KB"
    if data[:4] != b"glTF":
        return False, "invalid_glb_magic"
    if b"KHR_draco_mesh_compression" in data[:200_000]:
        return False, "draco_unsupported"
    return True, "ok"


def _is_valid_hdr_bytes(data: bytes) -> Tuple[bool, str]:
    if not data or len(data) < 8192:
        return False, f"hdr_too_small_{len(data)}B"
    if len(data) > MAX_HDRI_BYTES:
        return False, f"hdr_too_large_{len(data) // 1024}KB"
    head = data[:64]
    if not (b"#?RADIANCE" in head or b"#?RGBE" in head or head.startswith(b"#?")):
        return False, "invalid_hdr_magic"
    return True, "ok"


def _copy_to_out_dir(cached_path: Path, out_dir: Optional[Path]) -> Path:
    if out_dir is None:
        return cached_path
    out_dir.mkdir(parents=True, exist_ok=True)
    dest = out_dir / cached_path.name
    if cached_path.resolve() != dest.resolve():
        shutil.copy2(cached_path, dest)
    return dest


def _check_local_cache(query: str, asset_type: str, out_dir: Optional[Path]) -> Optional[Dict[str, Any]]:
    slug = _slugify(query)
    ext = ".hdr" if asset_type == "hdri" else ".glb"
    base_dir = HDRI_CACHE_DIR if asset_type == "hdri" else MODELS_CACHE_DIR
    cache_key = f"{asset_type}:{slug}"
    credits = _load_credits()

    # Exact slug hit
    exact = base_dir / f"{slug}{ext}"
    if exact.is_file() and exact.stat().st_size >= (8192 if asset_type == "hdri" else 4096):
        meta = credits.get(cache_key) or {}
        final_path = _copy_to_out_dir(exact, out_dir)
        return {
            "ok": True,
            "source": "local_cache",
            "original_source": str(meta.get("source") or "local_cache"),
            "path": str(final_path),
            "cached_path": str(exact),
            "filename": exact.name,
            "license": str(meta.get("license") or "CC0"),
            "credit": str(meta.get("credit") or "Local 3D Library"),
        }
    return None


def _score_polyhaven_asset(aid: str, meta: Dict[str, Any], q_slug: str, q_tokens: Set[str]) -> int:
    if not q_tokens:
        return 0
    aid_low = aid.lower()
    name_low = str(meta.get("name") or "").lower()
    tags_blob = " ".join(str(x) for x in (meta.get("tags") or [])).lower()
    cats_blob = " ".join(str(x) for x in (meta.get("categories") or [])).lower()
    full_blob = f"{aid_low} {name_low} {tags_blob} {cats_blob}"
    blob_tokens = set(re.findall(r"[a-z0-9]+", full_blob))

    score = 0
    if q_slug and q_slug in aid_low.replace("-", "_"):
        score += 6
    for tok in q_tokens:
        if tok in blob_tokens:
            score += 3 if (tok in aid_low or tok in name_low) else 2
        elif len(tok) >= 4 and tok in full_blob:
            score += 1
    return score


def _try_polyhaven(query: str, asset_type: str, out_dir: Optional[Path]) -> Tuple[Optional[Dict[str, Any]], str]:
    slug = _slugify(query)
    q_tokens = _query_tokens(query)
    if not q_tokens:
        return None, "empty_query_tokens"
    ph_type = "hdris" if asset_type == "hdri" else "models"
    ext = ".hdr" if asset_type == "hdri" else ".glb"
    base_dir = HDRI_CACHE_DIR if asset_type == "hdri" else MODELS_CACHE_DIR
    headers = {"User-Agent": UA}

    try:
        r = httpx.get(f"https://api.polyhaven.com/assets?t={ph_type}", headers=headers, timeout=15.0)
        if r.status_code != 200:
            return None, f"polyhaven_list_http_{r.status_code}"
        catalog = r.json()
        if not isinstance(catalog, dict) or not catalog:
            return None, "polyhaven_empty_catalog"

        hits: List[Tuple[int, str]] = []
        for aid, meta in catalog.items():
            if not isinstance(meta, dict):
                continue
            sc = _score_polyhaven_asset(str(aid), meta, slug, q_tokens)
            if sc >= 2:
                hits.append((sc, str(aid)))
        hits.sort(key=lambda x: x[0], reverse=True)
        if not hits:
            return None, "polyhaven_no_match"

        for _, aid in hits[:4]:
            rf = httpx.get(f"https://api.polyhaven.com/files/{quote(aid)}", headers=headers, timeout=15.0)
            if rf.status_code != 200:
                continue
            files = rf.json()
            if not isinstance(files, dict):
                continue
            dl_url = ""
            if asset_type == "hdri":
                hdri_map = files.get("hdri") or {}
                for res in ("1k", "2k"):
                    cand = ((hdri_map.get(res) or {}).get("hdr") or {}).get("url") or ""
                    if str(cand).lower().endswith(".hdr"):
                        dl_url = str(cand)
                        break
            else:
                gltf_map = files.get("gltf") or {}
                for res in ("1k", "2k"):
                    cand = ((gltf_map.get(res) or {}).get("gltf") or {}).get("url") or ""
                    if str(cand).lower().endswith(".glb"):
                        dl_url = str(cand)
                        break
                # Fallback: Poly Haven sometimes nests .glb under direct 'glb' key
                if not dl_url:
                    glb_map = files.get("glb") or {}
                    for res in ("1k", "2k"):
                        cand = (glb_map.get(res) or {}).get("url") or ""
                        if str(cand).lower().endswith(".glb"):
                            dl_url = str(cand)
                            break
            if not dl_url:
                continue

            rd = httpx.get(dl_url, headers=headers, follow_redirects=True, timeout=30.0)
            if rd.status_code != 200:
                continue
            data = rd.content
            ok_v, why_v = _is_valid_hdr_bytes(data) if asset_type == "hdri" else _is_valid_glb_bytes(data)
            if not ok_v:
                continue

            base_dir.mkdir(parents=True, exist_ok=True)
            cached = base_dir / f"{slug}{ext}"
            cached.write_bytes(data)
            _record_credit(
                f"{asset_type}:{slug}",
                asset_type=asset_type,
                query=query,
                source="polyhaven",
                url=dl_url,
                license_name="CC0",
                credit=f"Poly Haven ({aid})",
                filename=cached.name,
            )
            final_path = _copy_to_out_dir(cached, out_dir)
            return {
                "ok": True,
                "source": "polyhaven",
                "asset_id": aid,
                "path": str(final_path),
                "cached_path": str(cached),
                "filename": cached.name,
                "size_kb": round(len(data) / 1024, 1),
                "license": "CC0",
                "credit": f"Poly Haven ({aid})",
            }, "ok"
        return None, "polyhaven_no_direct_binary"
    except Exception as exc:
        return None, f"polyhaven_error:{type(exc).__name__}"


def _try_sketchfab(query: str, out_dir: Optional[Path], env: Dict[str, str]) -> Tuple[Optional[Dict[str, Any]], str]:
    tok = str(env.get("SKETCHFAB_API_TOKEN") or "").strip()
    if not tok:
        return None, "sketchfab_token_missing"
    slug = _slugify(query)
    headers = {"User-Agent": UA, "Authorization": f"Token {tok}"}
    try:
        r = httpx.get(
            "https://api.sketchfab.com/v3/search",
            params={"type": "models", "q": query, "downloadable": "true", "licenses": "cc0,by", "count": 6},
            headers=headers,
            timeout=15.0,
        )
        if r.status_code != 200:
            return None, f"sketchfab_http_{r.status_code}"
        results = (r.json() or {}).get("results") or []
        for item in results:
            if not isinstance(item, dict):
                continue
            uid = str(item.get("uid") or "").strip()
            lic_obj = item.get("license") or {}
            lic_slug = str(lic_obj.get("slug") or lic_obj.get("label") or "").lower()
            if not uid or ("nc" in lic_slug) or ("nd" in lic_slug):
                continue
            dl_r = httpx.get(f"https://api.sketchfab.com/v3/models/{uid}/download", headers=headers, timeout=15.0)
            if dl_r.status_code != 200:
                continue
            glb_url = str(((dl_r.json() or {}).get("glb") or {}).get("url") or "").strip()
            if not glb_url:
                continue
            rd = httpx.get(glb_url, headers={"User-Agent": UA}, follow_redirects=True, timeout=35.0)
            if rd.status_code != 200:
                continue
            ok_v, _ = _is_valid_glb_bytes(rd.content)
            if not ok_v:
                continue
            MODELS_CACHE_DIR.mkdir(parents=True, exist_ok=True)
            cached = MODELS_CACHE_DIR / f"{slug}.glb"
            cached.write_bytes(rd.content)
            author = str(((item.get("user") or {}).get("username") or "Sketchfab Creator")).strip()
            lic_label = "CC0" if "cc0" in lic_slug else "CC-BY"
            credit = f"{author} via Sketchfab ({lic_label})"
            _record_credit(
                f"model:{slug}",
                asset_type="model",
                query=query,
                source="sketchfab",
                url=str(item.get("viewerUrl") or glb_url),
                license_name=lic_label,
                credit=credit,
                filename=cached.name,
            )
            final_path = _copy_to_out_dir(cached, out_dir)
            return {
                "ok": True,
                "source": "sketchfab",
                "path": str(final_path),
                "cached_path": str(cached),
                "filename": cached.name,
                "size_kb": round(len(rd.content) / 1024, 1),
                "license": lic_label,
                "credit": credit,
            }, "ok"
        return None, "sketchfab_no_match"
    except Exception as exc:
        return None, f"sketchfab_error:{type(exc).__name__}"


def _try_poly_pizza(query: str, out_dir: Optional[Path], env: Dict[str, str]) -> Tuple[Optional[Dict[str, Any]], str]:
    api_key = str(env.get("POLY_PIZZA_API_KEY") or "").strip()
    if not api_key:
        return None, "poly_pizza_key_missing"
    slug = _slugify(query)
    headers = {"User-Agent": UA, "X-Auth-Token": api_key}
    try:
        r = httpx.get(
            f"https://api.poly.pizza/v1.1/search/{quote(query)}",
            params={"Limit": 6},
            headers=headers,
            timeout=15.0,
        )
        if r.status_code != 200:
            return None, f"poly_pizza_http_{r.status_code}"
        body = r.json()
        items = body.get("results") if isinstance(body, dict) else body
        if not isinstance(items, list):
            return None, "poly_pizza_empty"
        for it in items:
            if not isinstance(it, dict):
                continue
            lic = str(it.get("Licence") or it.get("license") or "").upper()
            # Strictly commercial-safe: CC0 or CC-BY only (never NC/ND)
            if ("NC" in lic) or ("ND" in lic) or not ("CC0" in lic or "CC-BY" in lic or "CC BY" in lic):
                continue
            dl_url = str(it.get("Download") or it.get("download_url") or "").strip()
            if not dl_url:
                continue
            rd = httpx.get(dl_url, headers={"User-Agent": UA}, follow_redirects=True, timeout=30.0)
            if rd.status_code != 200:
                continue
            ok_v, _ = _is_valid_glb_bytes(rd.content)
            if not ok_v:
                continue
            MODELS_CACHE_DIR.mkdir(parents=True, exist_ok=True)
            cached = MODELS_CACHE_DIR / f"{slug}.glb"
            cached.write_bytes(rd.content)
            author = str(it.get("Creator", {}).get("Username") if isinstance(it.get("Creator"), dict) else "Poly Pizza").strip()
            lic_label = "CC0" if "CC0" in lic else "CC-BY"
            credit = f"{author} via Poly Pizza ({lic_label})"
            _record_credit(
                f"model:{slug}",
                asset_type="model",
                query=query,
                source="poly_pizza",
                url=dl_url,
                license_name=lic_label,
                credit=credit,
                filename=cached.name,
            )
            final_path = _copy_to_out_dir(cached, out_dir)
            return {
                "ok": True,
                "source": "poly_pizza",
                "path": str(final_path),
                "cached_path": str(cached),
                "filename": cached.name,
                "size_kb": round(len(rd.content) / 1024, 1),
                "license": lic_label,
                "credit": credit,
            }, "ok"
        return None, "poly_pizza_no_match"
    except Exception as exc:
        return None, f"poly_pizza_error:{type(exc).__name__}"


def _generate_cf_reference_image(query: str, out_img: Path, env: Dict[str, str]) -> Tuple[bool, str]:
    acct = str(env.get("CLOUDFLARE_ACCOUNT_ID") or "").strip()
    tok = str(env.get("CLOUDFLARE_API_TOKEN") or "").strip()
    if not (acct and tok):
        return False, "cloudflare_creds_missing"
    prompt = (
        f"Single isolated 3D-ready product render of {query}, centered on pure solid white background, "
        "clean studio softbox lighting, full object visible, sharp silhouette, NO text, NO logos, NO watermark."
    )
    try:
        r = httpx.post(
            f"https://api.cloudflare.com/client/v4/accounts/{acct}/ai/run/@cf/black-forest-labs/flux-1-schnell",
            headers={"Authorization": f"Bearer {tok}", "Content-Type": "application/json"},
            json={"prompt": prompt, "steps": 4},
            timeout=45.0,
        )
        if r.status_code != 200:
            return False, f"cf_flux_http_{r.status_code}"
        ctype = (r.headers.get("content-type") or "").lower()
        if "image/" in ctype:
            out_img.write_bytes(r.content)
            return True, "ok"
        data = r.json()
        import base64

        b64 = ((data.get("result") or {}).get("image") or "") if isinstance(data, dict) else ""
        if b64:
            out_img.write_bytes(base64.b64decode(b64))
            return True, "ok"
        return False, "cf_flux_empty_image"
    except Exception as exc:
        return False, f"cf_flux_error:{type(exc).__name__}"


def _find_glb_in_gradio_result(obj: Any) -> Optional[Path]:
    if isinstance(obj, str):
        p = Path(obj)
        if p.is_file() and p.suffix.lower() == ".glb":
            return p
    elif isinstance(obj, dict):
        for v in obj.values():
            found = _find_glb_in_gradio_result(v)
            if found:
                return found
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            found = _find_glb_in_gradio_result(v)
            if found:
                return found
    return None


def _try_trellis_ai(
    query: str,
    image_path: Optional[Path],
    out_dir: Optional[Path],
    env: Dict[str, str],
) -> Tuple[Optional[Dict[str, Any]], str]:
    try:
        from gradio_client import Client, handle_file  # type: ignore
    except Exception:
        return None, "gradio_client_not_installed"

    slug = _slugify(query)
    hf_tok = str(env.get("HF_TOKEN") or "").strip() or None
    tmp_dir_obj = None
    ref_img = image_path
    try:
        if ref_img is None or not ref_img.is_file():
            tmp_dir_obj = tempfile.TemporaryDirectory()
            cand_img = Path(tmp_dir_obj.name) / f"{slug}.png"
            ok_img, img_reason = _generate_cf_reference_image(query, cand_img, env)
            if not ok_img:
                return None, f"trellis_no_reference_image:{img_reason}"
            ref_img = cand_img

        client = Client("microsoft/TRELLIS.2", token=hf_tok, httpx_kwargs={"timeout": 90.0})
        res = client.predict(handle_file(str(ref_img)), api_name="/predict")
        glb_src = _find_glb_in_gradio_result(res)
        if not glb_src:
            return None, "trellis_no_glb_returned"
        data = glb_src.read_bytes()
        ok_v, why_v = _is_valid_glb_bytes(data)
        if not ok_v:
            return None, f"trellis_{why_v}"
        MODELS_CACHE_DIR.mkdir(parents=True, exist_ok=True)
        cached = MODELS_CACHE_DIR / f"{slug}.glb"
        cached.write_bytes(data)
        credit = "AI-generated via microsoft/TRELLIS.2"
        _record_credit(
            f"model:{slug}",
            asset_type="model",
            query=query,
            source="trellis2_ai",
            url="https://huggingface.co/spaces/microsoft/TRELLIS.2",
            license_name="AI-Generated",
            credit=credit,
            filename=cached.name,
        )
        final_path = _copy_to_out_dir(cached, out_dir)
        return {
            "ok": True,
            "source": "trellis2_ai",
            "path": str(final_path),
            "cached_path": str(cached),
            "filename": cached.name,
            "size_kb": round(len(data) / 1024, 1),
            "license": "AI-Generated",
            "credit": credit,
        }, "ok"
    except Exception as exc:
        return None, f"trellis_error:{type(exc).__name__}"
    finally:
        if tmp_dir_obj is not None:
            tmp_dir_obj.cleanup()


def fetch_asset(
    query: str,
    *,
    asset_type: str = "model",
    out_dir: Optional[Path] = None,
    allow_ai_gen: bool = False,
    image_path: Optional[Path] = None,
    env: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    e = env if env is not None else _load_env_safe()
    q_clean = re.sub(r"\s+", " ", str(query or "")).strip()
    atype = "hdri" if str(asset_type or "").lower() == "hdri" else "model"
    if not q_clean:
        return {"ok": False, "reason": "empty_query", "attempts": []}

    # 1. Local persistent cache
    cached_hit = _check_local_cache(q_clean, atype, out_dir)
    if cached_hit:
        return cached_hit

    attempts: List[str] = []

    # 2. Poly Haven (CC0, zero key required)
    ph_res, ph_why = _try_polyhaven(q_clean, atype, out_dir)
    if ph_res:
        return ph_res
    attempts.append(ph_why)

    if atype == "model":
        # 3. Sketchfab (optional, cc0/by only)
        sf_res, sf_why = _try_sketchfab(q_clean, out_dir, e)
        if sf_res:
            return sf_res
        attempts.append(sf_why)

        # 4. Poly Pizza (optional, CC0/CC-BY only)
        pp_res, pp_why = _try_poly_pizza(q_clean, out_dir, e)
        if pp_res:
            return pp_res
        attempts.append(pp_why)

        # 5. Optional TRELLIS.2 AI image->3D
        if allow_ai_gen:
            tr_res, tr_why = _try_trellis_ai(q_clean, image_path, out_dir, e)
            if tr_res:
                return tr_res
            attempts.append(tr_why)

    return {
        "ok": False,
        "query": q_clean,
        "type": atype,
        "reason": attempts[0] if attempts else "not_found",
        "attempts": attempts,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Fetch commercial-safe .glb/.hdr 3D assets for Local Antigravity 3D")
    ap.add_argument("--query", required=True, help="Object or environment query (e.g. 'gold bar', 'studio')")
    ap.add_argument("--out-dir", default="", help="Optional episode public/ assets folder to copy resolved file into")
    ap.add_argument("--type", dest="asset_type", choices=["model", "hdri"], default="model")
    ap.add_argument("--allow-ai-gen", action="store_true", help="Allow optional TRELLIS.2 fallback if gradio_client is installed")
    ap.add_argument("--image", default="", help="Optional reference image path for --allow-ai-gen")
    args = ap.parse_args()

    out_dir = Path(args.out_dir) if args.out_dir else None
    img_path = Path(args.image) if args.image else None
    result = fetch_asset(
        args.query,
        asset_type=args.asset_type,
        out_dir=out_dir,
        allow_ai_gen=bool(args.allow_ai_gen),
        image_path=img_path,
    )
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
