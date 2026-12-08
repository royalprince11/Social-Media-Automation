"""
Shorts Empire V20.2 — Bulletproof Fast-Failover JSON LLM Router
Cascade:
  1. Google Gemini (5 live 2026 Flash models x all GEMINI_API_KEYS, 1 quick retry on 503/429)
  2. NVIDIA NIM (auto-discovers FAST 8B-72B models only; blocks giant 1T/405B/671B timeout traps!)
  3. Cloudflare Workers AI (4 models with fast JSON extraction)
"""
from __future__ import annotations

import json
import os
import re
import time
from typing import Any, Dict, List, Tuple

import httpx

GEMINI_MODELS = (
    "gemini-flash-lite-latest",
    "gemini-flash-latest",
    "gemini-3.8-flash",
    "gemini-3.8-flash-lite",
    "gemini-3.7-flash",
)

NVIDIA_FALLBACK_MODELS = (
    "meta/llama-3.3-70b-instruct",
    "nvidia/llama-3.3-nemotron-super-49b-v1.5",
    "meta/llama-3.1-70b-instruct",
)

CF_MODELS = (
    "@cf/meta/llama-3.3-70b-instruct-fp8-fast",
    "@cf/meta/llama-3.1-8b-instruct",
    "@cf/mistralai/mistral-small-3.1-24b-instruct",
    "@cf/qwen/qwen2.5-coder-32b-instruct",
)


def _get_gemini_keys() -> List[str]:
    raw = ",".join([os.getenv("GEMINI_API_KEYS") or "", os.getenv("GEMINI_API_KEY") or ""])
    keys: List[str] = []
    for part in re.split(r"[\s,;]+", raw):
        k = part.strip().strip('"').strip("'")
        if k and k not in keys:
            keys.append(k)
    return keys


def extract_json_object(raw: str, require_beats: bool = False) -> Dict[str, Any]:
    txt = str(raw or "").strip()
    if not txt:
        raise ValueError("Empty LLM response")
    txt = re.sub(r"^```(?:json)?\s*", "", txt, flags=re.I)
    txt = re.sub(r"\s*```$", "", txt)

    candidates = [txt]
    s = txt.find("{")
    e = txt.rfind("}")
    if s != -1 and e > s:
        candidates.append(txt[s : e + 1])

    last_err: Exception = ValueError("No valid JSON object found")
    for cand in candidates:
        cleaned = re.sub(r",\s*([}\]])", r"\1", cand)
        try:
            obj = json.loads(cleaned)
            if isinstance(obj, dict):
                if require_beats and not (isinstance(obj.get("beats"), list) and len(obj["beats"]) >= 3):
                    last_err = ValueError("JSON missing valid 'beats' array")
                    continue
                return obj
        except Exception as exc:
            last_err = exc
    raise ValueError(f"JSON parse failed: {last_err}")


def _try_gemini(system_prompt: str, user_msg: str, temperature: float, max_tokens: int, require_beats: bool) -> Tuple[Dict[str, Any], str]:
    keys = _get_gemini_keys()
    if not keys:
        raise RuntimeError("No GEMINI_API_KEY(S) configured")
    errs: List[str] = []
    with httpx.Client(timeout=26.0) as client:
        for model in GEMINI_MODELS:
            model_dead = False
            for ki, key in enumerate(keys, 1):
                if model_dead:
                    break
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
                payload = {
                    "system_instruction": {"parts": [{"text": system_prompt}]},
                    "contents": [{"role": "user", "parts": [{"text": user_msg}]}],
                    "generationConfig": {
                        "temperature": float(temperature),
                        "maxOutputTokens": int(max_tokens),
                        "responseMimeType": "application/json",
                    },
                }
                for attempt in range(2):
                    try:
                        r = client.post(url, json=payload)
                        if r.status_code == 200:
                            data = r.json()
                            parts = (((data.get("candidates") or [{}])[0].get("content") or {}).get("parts") or [])
                            raw = "".join(str(p.get("text") or "") for p in parts if isinstance(p, dict))
                            obj = extract_json_object(raw, require_beats=require_beats)
                            return obj, f"gemini:k{ki}/{model}"
                        if r.status_code == 404:
                            errs.append(f"{model}:404")
                            model_dead = True
                            break
                        if r.status_code in (429, 500, 502, 503, 504):
                            errs.append(f"k{ki}/{model}:HTTP{r.status_code}")
                            if attempt == 0 and ki == 1:
                                time.sleep(2.0)
                                continue
                            break
                        errs.append(f"k{ki}/{model}:HTTP{r.status_code}")
                        break
                    except Exception as exc:
                        errs.append(f"k{ki}/{model}:{str(exc)[:60]}")
                        break
    raise RuntimeError("Gemini failed: " + ", ".join(errs[:8]))


def _discover_nvidia_models(client: httpx.Client, hdrs: Dict[str, str]) -> List[str]:
    blocked = ("1t", "405b", "671b", "235b", "embed", "guard", "reward", "vision", "vl-", "parse", "ocr", "audio", "whisper", "rerank")
    fast_hints = ("llama-3.3-70b", "nemotron-super-49b", "llama-3.1-70b", "qwen2.5-72b", "gemma-3-27b", "mistral-small", "llama-3.1-8b")
    try:
        r = client.get("https://integrate.api.nvidia.com/v1/models", headers=hdrs, timeout=8.0)
        if r.status_code == 200:
            ids = [str(m.get("id") or "") for m in (r.json().get("data") or []) if isinstance(m, dict)]
            scored: List[Tuple[int, str]] = []
            for mid in ids:
                lo = mid.lower()
                if any(b in lo for b in blocked):
                    continue
                for rank, hint in enumerate(fast_hints):
                    if hint in lo:
                        scored.append((rank, mid))
                        break
            scored.sort(key=lambda x: x[0])
            picked = [m for _, m in scored[:3]]
            if picked:
                return picked
    except Exception:
        pass
    return list(NVIDIA_FALLBACK_MODELS[:2])


def _try_nvidia(system_prompt: str, user_msg: str, temperature: float, max_tokens: int, require_beats: bool) -> Tuple[Dict[str, Any], str]:
    nv_key = (os.getenv("NVIDIA_API_KEY") or "").strip()
    if not nv_key:
        raise RuntimeError("No NVIDIA_API_KEY")
    errs: List[str] = []
    hdrs = {"Authorization": f"Bearer {nv_key}", "Content-Type": "application/json"}
    with httpx.Client(timeout=30.0) as client:
        for model in _discover_nvidia_models(client, hdrs):
            try:
                r = client.post(
                    "https://integrate.api.nvidia.com/v1/chat/completions",
                    headers=hdrs,
                    json={
                        "model": model,
                        "messages": [
                            {"role": "system", "content": system_prompt + "\nReturn STRICT valid JSON object ONLY."},
                            {"role": "user", "content": user_msg},
                        ],
                        "temperature": float(temperature),
                        "max_tokens": int(max_tokens),
                    },
                )
                if r.status_code == 200:
                    raw = (((r.json().get("choices") or [{}])[0].get("message") or {}).get("content") or "")
                    obj = extract_json_object(raw, require_beats=require_beats)
                    return obj, f"nvidia:{model}"
                errs.append(f"{model}:HTTP{r.status_code}")
            except Exception as exc:
                errs.append(f"{model}:{str(exc)[:60]}")
    raise RuntimeError("NVIDIA failed: " + ", ".join(errs[:5]))


def _try_cloudflare(system_prompt: str, user_msg: str, temperature: float, max_tokens: int, require_beats: bool) -> Tuple[Dict[str, Any], str]:
    acct = (os.getenv("CLOUDFLARE_ACCOUNT_ID") or "").strip()
    tok = (os.getenv("CLOUDFLARE_API_TOKEN") or "").strip()
    if not (acct and tok):
        raise RuntimeError("No Cloudflare AI env")
    errs: List[str] = []
    hdrs = {"Authorization": f"Bearer {tok}", "Content-Type": "application/json"}
    with httpx.Client(timeout=45.0) as client:
        for model in CF_MODELS:
            try:
                r = client.post(
                    f"https://api.cloudflare.com/client/v4/accounts/{acct}/ai/run/{model}",
                    headers=hdrs,
                    json={
                        "messages": [
                            {"role": "system", "content": system_prompt + "\nReturn STRICT valid JSON object ONLY."},
                            {"role": "user", "content": user_msg},
                        ],
                        "temperature": float(temperature),
                        "max_tokens": int(min(max_tokens, 4096)),
                    },
                )
                if r.status_code == 200:
                    res = r.json().get("result") or {}
                    raw = res.get("response") if isinstance(res, dict) else str(res)
                    if isinstance(raw, dict):
                        if not require_beats or (isinstance(raw.get("beats"), list) and len(raw["beats"]) >= 3):
                            return raw, f"cf:{model}"
                    obj = extract_json_object(str(raw or ""), require_beats=require_beats)
                    return obj, f"cf:{model}"
                errs.append(f"{model}:HTTP{r.status_code}")
                if r.status_code == 429:
                    time.sleep(1.5)
            except Exception as exc:
                errs.append(f"{model}:{str(exc)[:60]}")
    raise RuntimeError("Cloudflare AI failed: " + ", ".join(errs[:4]))


def call_json_llm(
    system_prompt: str,
    user_msg: str,
    temperature: float = 0.4,
    max_tokens: int = 4096,
    require_beats: bool = False,
) -> Tuple[Dict[str, Any], str]:
    errors: List[str] = []
    for name, fn in (("gemini", _try_gemini), ("nvidia", _try_nvidia), ("cloudflare", _try_cloudflare)):
        try:
            obj, used = fn(system_prompt, user_msg, temperature, max_tokens, require_beats)
            print(f"[LLM-Router V20.2 OK] Provider={used}")
            return obj, used
        except Exception as exc:
            msg = f"{name}: {str(exc)[:140]}"
            errors.append(msg)
            print(f"[LLM-Router V20.2 FALLBACK] {msg}")
    raise RuntimeError("All V20.2 LLM providers failed: " + " | ".join(errors))
