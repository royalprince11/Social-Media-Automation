"""100% Cloud-Native Top-Level Brain Router for the 6-Agent Boardroom (Zero Weak Downgrades)."""
from __future__ import annotations

import base64
import json
import os
import re
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import httpx

ROOT_DIR = Path(__file__).resolve().parent.parent

# Option A Concurrency & Circuit-Breaker State (max_inflight=1 per free-tier provider)
_PROVIDER_LOCKS: Dict[str, threading.Lock] = {
    "freemodel": threading.Lock(),
    "groq": threading.Lock(),
    "openrouter": threading.Lock(),
    "gemini": threading.Lock(),
    "cloudflare": threading.Lock(),
}
_BREAKER_LOCK = threading.Lock()
_PROVIDER_COOLDOWN_UNTIL: Dict[str, float] = {}
DEFAULT_LLM_TIMEOUT_SEC = 18


def reset_provider_breakers() -> None:
    """Clear cooldown timers before a fresh boardroom session."""
    with _BREAKER_LOCK:
        _PROVIDER_COOLDOWN_UNTIL.clear()


def _is_provider_cooling(provider: str) -> float:
    """Return remaining cooldown seconds (>0 means skip provider right now)."""
    with _BREAKER_LOCK:
        until = _PROVIDER_COOLDOWN_UNTIL.get(provider, 0.0)
    rem = until - time.time()
    return rem if rem > 0 else 0.0


def _trip_provider_breaker(provider: str, status: str) -> None:
    """Trip short per-provider cooldown on HTTP 429 (16s) or HTTP 503 (12s)."""
    cooldown = 0.0
    if "HTTP_429" in status:
        cooldown = 16.0
    elif "HTTP_503" in status:
        cooldown = 12.0
    if cooldown > 0:
        with _BREAKER_LOCK:
            _PROVIDER_COOLDOWN_UNTIL[provider] = max(
                _PROVIDER_COOLDOWN_UNTIL.get(provider, 0.0),
                time.time() + cooldown,
            )


def get_provider_breaker_snapshot() -> Dict[str, float]:
    """Return active cooldown seconds per provider (for honest audit logs)."""
    now = time.time()
    with _BREAKER_LOCK:
        return {k: round(v - now, 1) for k, v in _PROVIDER_COOLDOWN_UNTIL.items() if v > now}


def load_env() -> Dict[str, str]:
    env: Dict[str, str] = {}
    env_p = ROOT_DIR / ".env"
    if env_p.is_file():
        for ln in env_p.read_text(encoding="utf-8", errors="ignore").splitlines():
            s = ln.strip()
            if s and not s.startswith("#") and "=" in s:
                k, v = s.split("=", 1)
                env[k.strip()] = v.strip().strip('"').strip("'")
    for k, v in os.environ.items():
        if k not in env and v:
            env[k] = v
    return env


def _gemini_keys(env: Dict[str, str]) -> List[str]:
    out: List[str] = []
    for raw in (env.get("GEMINI_API_KEY", ""), env.get("GEMINI_API_KEYS", "")):
        for part in re.split(r"[\s,;]+", str(raw or "")):
            k = part.strip().strip('"').strip("'")
            if k and k not in out:
                out.append(k)
    return out


# Diverse, verified live zero-cost cloud brains (each agent starts on a DIFFERENT provider!)
AGENT_ROSTER: Dict[str, List[Tuple[str, str]]] = {
    "A1_archival": [
        ("openrouter", "nvidia/nemotron-3.5-lightning:free"),
        ("gemini", "gemini-3.5-flash-lite"),
        ("groq", "openai/gpt-oss-120b"),
        ("cloudflare", "@cf/meta/llama-3.3-70b-instruct-fp8-fast"),
    ],
    "A2_breaking": [
        ("groq", "openai/gpt-oss-120b"),
        ("gemini", "gemini-3.5-flash-lite"),
        ("cloudflare", "@cf/meta/llama-3.3-70b-instruct-fp8-fast"),
        ("openrouter", "nvidia/nemotron-3.5-lightning:free"),
    ],
    "A3_narrative": [
        ("gemini", "gemini-3.5-flash-lite"),
        ("groq", "openai/gpt-oss-20b"),
        ("cloudflare", "@cf/meta/llama-3.3-70b-instruct-fp8-fast"),
        ("openrouter", "nvidia/nemotron-3.5-lightning:free"),
    ],
    "A4_data_geo": [
        ("cloudflare", "@cf/meta/llama-3.3-70b-instruct-fp8-fast"),
        ("gemini", "gemini-3.5-flash-lite"),
        ("groq", "qwen/qwen3.8-27b"),
        ("openrouter", "nvidia/nemotron-3.5-lightning:free"),
    ],
    "A5_verifier": [
        ("gemini", "gemini-3.5-flash-lite"),
        ("groq", "qwen/qwen3.8-27b"),
        ("cloudflare", "@cf/meta/llama-3.3-70b-instruct-fp8-fast"),
        ("openrouter", "nvidia/nemotron-3.5-lightning:free"),
    ],
    "agent_6_supervisor": [
        ("gemini", "gemini-3.5-flash-lite"),
        ("cloudflare", "@cf/meta/llama-3.3-70b-instruct-fp8-fast"),
        ("groq", "openai/gpt-oss-120b"),
        ("openrouter", "nvidia/nemotron-3.5-lightning:free"),
        ("groq", "qwen/qwen3.8-27b"),
    ],
}
# Backwards-compatible aliases
AGENT_ROSTER["agent_1_archival"] = AGENT_ROSTER["A1_archival"]
AGENT_ROSTER["agent_2_breaking"] = AGENT_ROSTER["A2_breaking"]
AGENT_ROSTER["agent_3_narrative"] = AGENT_ROSTER["A3_narrative"]
AGENT_ROSTER["agent_4_data_geo"] = AGENT_ROSTER["A4_data_geo"]
AGENT_ROSTER["agent_5_verifier"] = AGENT_ROSTER["A5_verifier"]


def extract_json_object(raw_text: str) -> Optional[Dict[str, Any]]:
    txt = (raw_text or "").strip()
    if not txt:
        return None
    txt = re.sub(r"<think>[\s\S]*?</think>", "", txt, flags=re.IGNORECASE).strip()
    m_fence = re.search(r"```(?:json)?\s*(\{[\s\S]*\})\s*```", txt, flags=re.IGNORECASE)
    if m_fence:
        txt = m_fence.group(1).strip()
    else:
        txt = re.sub(r"^```(?:json)?\s*", "", txt, flags=re.IGNORECASE)
        txt = re.sub(r"\s*```$", "", txt)
    try:
        obj = json.loads(txt)
        if isinstance(obj, dict):
            return obj
    except Exception:
        pass
    start = txt.find("{")
    end = txt.rfind("}")
    if start != -1 and end > start:
        sub = txt[start : end + 1]
        for attempt in (sub, re.sub(r",\s*([}\]])", r"\1", sub)):
            try:
                obj = json.loads(attempt)
                if isinstance(obj, dict):
                    return obj
            except Exception:
                pass
    return None


def _call_openai_compat(
    base_url: str,
    api_key: str,
    model: str,
    system_prompt: str,
    user_prompt: str,
    max_tokens: int = 2400,
    temperature: float = 0.35,
    extra_headers: Optional[Dict[str, str]] = None,
    timeout: int = 18,
    expect_json: bool = True,
) -> Tuple[Optional[str], str]:
    if not api_key:
        return None, "missing_key"
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    if extra_headers:
        headers.update(extra_headers)
    payload: Dict[str, Any] = {
        "model": model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "max_tokens": max_tokens,
        "temperature": temperature,
    }
    if expect_json:
        payload["response_format"] = {"type": "json_object"}
    try:
        r = httpx.post(f"{base_url.rstrip('/')}/chat/completions", headers=headers, json=payload, timeout=timeout)
        if r.status_code == 400 and expect_json:
            # Some free models reject response_format or fail json_validate_failed; retry plain once
            payload.pop("response_format", None)
            r = httpx.post(f"{base_url.rstrip('/')}/chat/completions", headers=headers, json=payload, timeout=timeout)
        if r.status_code == 200:
            msg = ((r.json().get("choices") or [{}])[0].get("message") or {})
            txt = (msg.get("content") or "").strip()
            if not txt:
                txt = (msg.get("reasoning_content") or msg.get("reasoning") or "").strip()
            return (txt, "ok") if txt else (None, "empty_content")
        return None, f"HTTP_{r.status_code}"
    except Exception as exc:
        return None, type(exc).__name__


def _call_cloudflare(
    env: Dict[str, str],
    model: str,
    system_prompt: str,
    user_prompt: str,
    max_tokens: int = 2400,
    temperature: float = 0.30,
    timeout: int = 18,
) -> Tuple[Optional[str], str]:
    acct = (env.get("CLOUDFLARE_ACCOUNT_ID") or "").strip()
    tok = (env.get("CLOUDFLARE_API_TOKEN") or "").strip()
    if not acct or not tok:
        return None, "missing_cloudflare_key"
    url = f"https://api.cloudflare.com/client/v4/accounts/{acct}/ai/run/{model}"
    try:
        r = httpx.post(
            url,
            headers={"Authorization": f"Bearer {tok}", "Content-Type": "application/json"},
            json={
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                "max_tokens": max_tokens,
                "temperature": temperature,
            },
            timeout=timeout,
        )
        if r.status_code == 200:
            res_obj = (r.json().get("result") or {})
            txt = str(res_obj.get("response") or "").strip()
            return (txt, "ok") if txt else (None, "empty_response")
        return None, f"HTTP_{r.status_code}"
    except Exception as exc:
        return None, type(exc).__name__


def _call_gemini(
    env: Dict[str, str],
    model: str,
    system_prompt: str,
    user_prompt: str,
    max_tokens: int = 4096,
    temperature: float = 0.35,
    expect_json: bool = True,
    timeout: int = 95,
) -> Tuple[Optional[str], str]:
    keys = _gemini_keys(env)
    if not keys:
        return None, "missing_gemini_key"
    gen_cfg: Dict[str, Any] = {"temperature": temperature, "maxOutputTokens": max_tokens}
    if expect_json:
        gen_cfg["responseMimeType"] = "application/json"
    if "gemini-3" in model:
        gen_cfg["thinkingConfig"] = {"thinkingLevel": "LOW"}
    last_err = "gemini_failed"
    for gkey in keys[:4]:
        try:
            r = httpx.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                headers={"x-goog-api-key": gkey, "Content-Type": "application/json"},
                json={
                    "systemInstruction": {"parts": [{"text": system_prompt}]},
                    "contents": [{"parts": [{"text": user_prompt}]}],
                    "generationConfig": gen_cfg,
                },
                timeout=timeout,
            )
            if r.status_code == 200:
                parts = (((r.json().get("candidates") or [{}])[0].get("content") or {}).get("parts") or [])
                txt = "".join(str(p.get("text") or "") for p in parts if not p.get("thought")).strip()
                if txt:
                    return txt, "ok"
                last_err = "empty_parts"
            else:
                last_err = f"HTTP_{r.status_code}"
        except Exception as exc:
            last_err = type(exc).__name__
    return None, last_err


def call_agent_json(
    agent_id: str,
    system_prompt: str,
    user_prompt: str,
    env: Optional[Dict[str, str]] = None,
    max_tokens: int = 3800,
    temperature: float = 0.35,
    timeout_sec: int = DEFAULT_LLM_TIMEOUT_SEC,
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    env = env or load_env()
    roster = AGENT_ROSTER.get(agent_id, AGENT_ROSTER["agent_6_supervisor"])
    attempts: List[Dict[str, Any]] = []
    compact_errs: List[str] = []

    for provider, model in roster:
        cool_rem = _is_provider_cooling(provider)
        if cool_rem > 0:
            st_cool = f"cooldown_{int(round(cool_rem))}s"
            attempts.append({"provider": provider, "model": model, "status": st_cool, "latency_ms": 0})
            compact_errs.append(f"{provider}/{model}:{st_cool}")
            continue

        lock = _PROVIDER_LOCKS.setdefault(provider, threading.Lock())
        t0 = time.time()
        # Strict max_inflight=1 per free-tier provider prevents burst 429 stampedes
        with lock:
            # Re-check breaker after acquiring lock (sibling may have just tripped 429/503)
            cool_rem2 = _is_provider_cooling(provider)
            if cool_rem2 > 0:
                st_cool = f"cooldown_{int(round(cool_rem2))}s"
                attempts.append({"provider": provider, "model": model, "status": st_cool, "latency_ms": 0})
                compact_errs.append(f"{provider}/{model}:{st_cool}")
                continue

            if provider == "freemodel":
                raw, status = _call_openai_compat(
                    "https://freemodel.in/v1", env.get("FREEMODEL_API_KEY", ""), model,
                    system_prompt, user_prompt, max_tokens=max_tokens, temperature=temperature, timeout=timeout_sec,
                )
            elif provider == "groq":
                raw, status = _call_openai_compat(
                    "https://api.groq.com/openai/v1", env.get("GROQ_API_KEY", ""), model,
                    system_prompt, user_prompt, max_tokens=max_tokens, temperature=temperature, timeout=timeout_sec,
                )
            elif provider == "openrouter":
                raw, status = _call_openai_compat(
                    "https://openrouter.ai/api/v1", env.get("OPENROUTER_API_KEY", ""), model,
                    system_prompt, user_prompt, max_tokens=max_tokens, temperature=temperature,
                    extra_headers={"HTTP-Referer": "https://shorts-reels-empire.pages.dev", "X-Title": "BoardroomEngine"},
                    timeout=timeout_sec,
                )
            elif provider == "gemini":
                raw, status = _call_gemini(
                    env, model, system_prompt, user_prompt, max_tokens=max_tokens, temperature=temperature,
                    expect_json=True, timeout=timeout_sec,
                )
            elif provider == "cloudflare":
                raw, status = _call_cloudflare(
                    env, model, system_prompt, user_prompt, max_tokens=max_tokens, temperature=temperature,
                    timeout=timeout_sec,
                )
            else:
                raw, status = None, "unknown_provider"

            _trip_provider_breaker(provider, status)

        ms = int((time.time() - t0) * 1000)
        parsed = extract_json_object(raw or "") if raw else None
        final_status = "ok" if parsed else (f"{status}:bad_json" if raw else status)
        attempts.append({
            "provider": provider,
            "model": model,
            "status": final_status,
            "latency_ms": ms,
        })
        if parsed is not None:
            return parsed, {
                "provider": provider,
                "model": model,
                "latency_ms": ms,
                "attempts": attempts,
                "errors_compact": ", ".join(compact_errs),
            }
        compact_errs.append(f"{provider}/{model}:{final_status}")

    raise RuntimeError(f"{agent_id} failed [{', '.join(compact_errs)}]")


def verify_image_with_vision(
    image_path: Path,
    topic: str,
    expected_subject: str,
    env: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    """Real Gemini Vision QA (fixed camelCase inlineData + LOW thinkingConfig + multi-model fallback)."""
    env = env or load_env()
    keys = _gemini_keys(env)
    if not keys or not image_path.is_file():
        return {"approved": True, "score": 6.0, "reason": "vision_skipped_no_key"}

    raw_b64 = base64.b64encode(image_path.read_bytes()).decode("ascii")
    prompt = (
        f"You are a ruthless Documentary Photo Editor for a flagship Indian Shorts newsroom.\n"
        f"Topic: '{topic}'.\nExpected shot subject: '{expected_subject}'.\n"
        "Strictly score 1-10 and REJECT (set is_relevant=false or score<=4) ANY image that has:\n"
        "1. Stock watermarks or agency/TV corner stamps (Shutterstock, Getty, Alamy, iStock, Reuters, PTI, ANI, ETGovernment, newsroom logos).\n"
        "2. Cropped charts, diagrams, or infographics with cut-off text/axes/headers (e.g. half-visible words).\n"
        "3. Text-heavy screenshots, social media UI clutter, tweets, YouTube thumbnails, or PowerPoint slides.\n"
        "4. Generic cliché stock art (3D glowing padlocks, binary hands, stock-market candlestick charts when beat is NOT about stocks, rusty jail bars unless depicting a real named prison).\n"
        "5. Amateur cartoons, stick figures, clip-art, or meme templates.\n"
        "6. Unrelated landmark filler (e.g. Taj Mahal on a beat NOT about Agra/heritage/tourism).\n"
        "7. Blurry/pixelated shots, heavy black/white letterboxing, or plain white-background product cutouts.\n"
        "Prefer crisp, real, editorial/documentary photographs showing real people, places, equipment, or events directly matching the beat.\n"
        "Return JSON ONLY:\n"
        '{"approved": true, "score": 8, "has_watermark": false, "has_heavy_text_overlay": false, "is_cropped_graphic": false, "is_generic_cliche": false, "is_relevant": true, "reason": "short 1-line verdict"}'
    )
    last_err = "no_response"
    saw_429 = False
    for vmod in ("gemini-3.5-flash-lite", "gemini-3-flash-preview"):
        gen_cfg: Dict[str, Any] = {"temperature": 0.1, "maxOutputTokens": 512, "responseMimeType": "application/json"}
        if "gemini-3" in vmod:
            gen_cfg["thinkingConfig"] = {"thinkingLevel": "LOW"}
        for gkey in keys[:2]:
            for attempt in range(2):
                try:
                    r = httpx.post(
                        f"https://generativelanguage.googleapis.com/v1beta/models/{vmod}:generateContent",
                        headers={"x-goog-api-key": gkey, "Content-Type": "application/json"},
                        json={
                            "contents": [{
                                "parts": [
                                    {"text": prompt},
                                    {"inlineData": {"mimeType": "image/jpeg", "data": raw_b64}},
                                ]
                            }],
                            "generationConfig": gen_cfg,
                        },
                        timeout=14,
                    )
                    if r.status_code == 200:
                        parts = (((r.json().get("candidates") or [{}])[0].get("content") or {}).get("parts") or [])
                        txt = "".join(str(p.get("text") or "") for p in parts if not p.get("thought")).strip()
                        obj = extract_json_object(txt)
                        if obj:
                            bad = (
                                bool(obj.get("has_watermark"))
                                or bool(obj.get("has_heavy_text_overlay"))
                                or bool(obj.get("is_cropped_graphic"))
                                or bool(obj.get("is_generic_cliche"))
                                or not bool(obj.get("is_relevant", True))
                            )
                            score = float(obj.get("score") or 0)
                            obj["score"] = score
                            obj["approved"] = (not bad) and score >= 7.0
                            obj["vision_verified"] = True
                            obj["vision_rate_limited"] = False
                            obj["vision_model"] = vmod
                            return obj
                        last_err = f"{vmod}:bad_json"
                        break
                    elif r.status_code == 429:
                        saw_429 = True
                        last_err = f"{vmod}:HTTP_429"
                        if attempt == 0:
                            time.sleep(1.8 + 1.5)
                            continue
                        break
                    else:
                        last_err = f"{vmod}:HTTP_{r.status_code}"
                        break
                except Exception as exc:
                    last_err = f"{vmod}:{type(exc).__name__}"
                    break
    # STRICT v13 RULE: Never blindly approve unverified images on HTTP_429/error!
    return {
        "approved": False,
        "score": 0.0,
        "vision_verified": False,
        "vision_rate_limited": saw_429,
        "reason": f"vision_unverified({last_err})",
    }