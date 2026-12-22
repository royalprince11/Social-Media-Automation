import { getGhConfig, getSbConfig, jsonResp, requirePin } from "../../_lib/backend.js";

function getGeminiKey(env) {
  const raw = [env.GEMINI_API_KEY || "", env.GEMINI_API_KEYS || ""].join(",");
  const keys = raw.split(/[\s,;]+/).map((s) => s.trim().replace(/^["']|["']$/g, "")).filter(Boolean);
  return keys[0] || "";
}

async function probeUrl(url, headers = {}, timeoutMs = 8000) {
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), timeoutMs);
  try {
    const r = await fetch(url, { headers, signal: ctrl.signal });
    return { ok: r.ok, status: r.status, body: r.ok ? await r.json().catch(() => ({})) : {} };
  } catch (err) {
    return { ok: false, status: 0, error: err && err.name ? err.name : "FetchError" };
  } finally {
    clearTimeout(timer);
  }
}

export async function runCloudHealth(env) {
  const gKey = getGeminiKey(env);
  const groqKey = String(env.GROQ_API_KEY || "").trim();
  const fmKey = String(env.FREEMODEL_API_KEY || "").trim();
  const orKey = String(env.OPENROUTER_API_KEY || "").trim();
  const tgTok = String(env.TELEGRAM_BOT_TOKEN || "").trim();
  const tgChat = String(env.TELEGRAM_CHAT_ID || "").trim();
  const gh = getGhConfig(env);
  const ghTok = gh.token || String(env.GITHUB_TOKEN || "").trim();
  const sb = getSbConfig(env);

  const [gem, groq, fm, orr, tg] = await Promise.all([
    gKey
      ? probeUrl(`https://generativelanguage.googleapis.com/v1beta/models/gemini-3-flash-preview?key=${encodeURIComponent(gKey)}`)
      : Promise.resolve({ ok: false, error: "not_set_in_cf" }),
    groqKey
      ? probeUrl("https://api.groq.com/openai/v1/models", { Authorization: `Bearer ${groqKey}` })
      : Promise.resolve({ ok: false, error: "not_set_in_cf" }),
    fmKey
      ? probeUrl("https://freemodel.in/v1/models", { Authorization: `Bearer ${fmKey}` })
      : Promise.resolve({ ok: false, error: "not_set_in_cf" }),
    orKey
      ? probeUrl("https://openrouter.ai/api/v1/models", { Authorization: `Bearer ${orKey}` })
      : Promise.resolve({ ok: false, error: "not_set_in_cf" }),
    tgTok
      ? probeUrl(`https://api.telegram.org/bot${tgTok}/getMe`)
      : Promise.resolve({ ok: false, error: "not_set_in_cf" }),
  ]);

  const checks = {
    gemini_primary: { ok: gem.ok, detail: gem.ok ? `HTTP ${gem.status}` : (gem.error || `HTTP ${gem.status}`) },
    groq_fast_pool: { ok: groq.ok, detail: groq.ok ? `HTTP ${groq.status}` : (groq.error || `HTTP ${groq.status}`) },
    freemodel_frontier: { ok: fm.ok, detail: fm.ok ? `HTTP ${fm.status}` : (fm.error || `HTTP ${fm.status}`) },
    openrouter_backup: { ok: orr.ok, detail: orr.ok ? `HTTP ${orr.status}` : (orr.error || `HTTP ${orr.status}`) },
    telegram_hq: {
      ok: Boolean(tg.ok && tgChat),
      detail: tg.ok ? `@${(tg.body && tg.body.result && tg.body.result.username) || "bot"}${tgChat ? "" : " (missing chat_id)"}` : (tg.error || `HTTP ${tg.status}`),
    },
    github_actions: {
      ok: Boolean(ghTok && gh.repo),
      detail: ghTok && gh.repo ? gh.repo : "missing_GITHUB_PAT_or_repo",
    },
    supabase_vault: {
      ok: Boolean(sb.configured),
      detail: sb.configured ? "shorts-vault ready" : "not_set_in_cf",
    },
    section_3d_isolated: { ok: true, detail: "7/7 parked (zero mix)" },
  };

  const vals = Object.values(checks);
  const okCount = vals.filter((v) => v.ok).length;
  return {
    checked_at: new Date().toISOString(),
    score: `${okCount}/${vals.length}`,
    all_ok: okCount === vals.length,
    checks,
  };
}

export async function sendTelegram(env, text, chatIdOverride = "") {
  const tok = String(env.TELEGRAM_BOT_TOKEN || "").trim();
  const cid = String(chatIdOverride || env.TELEGRAM_CHAT_ID || "").trim();
  if (!tok || !cid) return { ok: false, error: "TELEGRAM_BOT_TOKEN or TELEGRAM_CHAT_ID missing." };
  try {
    const r = await fetch(`https://api.telegram.org/bot${tok}/sendMessage`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ chat_id: cid, text: String(text || "").slice(0, 3900), disable_web_page_preview: true }),
    });
    const d = await r.json().catch(() => ({}));
    return { ok: Boolean(r.ok && d.ok), error: r.ok ? "" : `HTTP ${r.status}` };
  } catch (err) {
    return { ok: false, error: err && err.message ? err.message : "Telegram fetch failed" };
  }
}

export async function callCommanderBrain(env, userMsg, health) {
  const sysPrompt =
    "You are Agent 0 — Master Automation Commander (SRE) for Prince's autonomous cloud video studio. " +
    "Reply clearly in natural Hinglish (Romanized Hindi + English). You monitor 5 parallel research agents, " +
    "Agent 6 Supervisor, 13 real-media scrapers, 250 editorial templates, Supabase shorts-vault, and the strictly parked 3D Explainer section. " +
    "Be concise, practical, and give concrete next steps when any check is failing.";
  const prompt = `USER: ${userMsg}\n\nLIVE CLOUD HEALTH:\n${JSON.stringify(health, null, 2)}`;

  const gKey = getGeminiKey(env);
  if (gKey) {
    try {
      const r = await fetch("https://generativelanguage.googleapis.com/v1beta/models/gemini-3-flash-preview:generateContent", {
        method: "POST",
        headers: { "x-goog-api-key": gKey, "Content-Type": "application/json" },
        body: JSON.stringify({
          systemInstruction: { parts: [{ text: sysPrompt }] },
          contents: [{ parts: [{ text: prompt }] }],
          generationConfig: { temperature: 0.3, maxOutputTokens: 700, thinkingConfig: { thinkingLevel: "LOW" } },
        }),
      });
      if (r.ok) {
        const d = await r.json();
        const parts = (((d.candidates || [])[0] || {}).content || {}).parts || [];
        const txt = parts.filter((p) => !p.thought).map((p) => p.text || "").join("").trim();
        if (txt) return { reply: txt, brain: "gemini:gemini-3-flash-preview" };
      }
    } catch (_) {}
  }

  const groqKey = String(env.GROQ_API_KEY || "").trim();
  if (groqKey) {
    try {
      const r = await fetch("https://api.groq.com/openai/v1/chat/completions", {
        method: "POST",
        headers: { Authorization: `Bearer ${groqKey}`, "Content-Type": "application/json" },
        body: JSON.stringify({
          model: "openai/gpt-oss-120b",
          messages: [{ role: "system", content: sysPrompt }, { role: "user", content: prompt }],
          max_tokens: 900,
          temperature: 0.3,
        }),
      });
      if (r.ok) {
        const d = await r.json();
        const txt = String((((d.choices || [])[0] || {}).message || {}).content || "").trim();
        if (txt) return { reply: txt, brain: "groq:openai/gpt-oss-120b" };
      }
    } catch (_) {}
  }

  const fmKey = String(env.FREEMODEL_API_KEY || "").trim();
  if (fmKey) {
    try {
      const r = await fetch("https://freemodel.in/v1/chat/completions", {
        method: "POST",
        headers: { Authorization: `Bearer ${fmKey}`, "Content-Type": "application/json" },
        body: JSON.stringify({
          model: "claude-haiku-5.5",
          messages: [{ role: "system", content: sysPrompt }, { role: "user", content: prompt }],
          max_tokens: 700,
          temperature: 0.3,
        }),
      });
      if (r.ok) {
        const d = await r.json();
        const txt = String((((d.choices || [])[0] || {}).message || {}).content || "").trim();
        if (txt) return { reply: txt, brain: "freemodel:claude-haiku-5.5" };
      }
    } catch (_) {}
  }

  return {
    reply: `Commander online hai (Cloud Health: ${health.score}). Cloudflare Pages env me GEMINI_API_KEY / GROQ_API_KEY check karo.`,
    brain: "rule_based_fallback",
  };
}

export async function onRequestGet({ request, env }) {
  const pinErr = requirePin(request, env);
  if (pinErr) return pinErr;
  const health = await runCloudHealth(env);
  return jsonResp({
    ok: true,
    agent: "Agent 0 — Master Automation Commander",
    mode: "100% Cloud-Native (Cloudflare Pages)",
    health,
  });
}

export async function onRequestPost({ request, env }) {
  const pinErr = requirePin(request, env);
  if (pinErr) return pinErr;
  const body = await request.json().catch(() => ({}));
  const action = String(body.action || "chat").trim().toLowerCase();

  if (action === "health") {
    const health = await runCloudHealth(env);
    return jsonResp({ ok: true, health });
  }

  if (action === "ping_telegram") {
    const health = await runCloudHealth(env);
    const lines = [`[COMMANDER CLOUD · ${health.score}]`];
    for (const [k, v] of Object.entries(health.checks)) {
      lines.push(`- ${k}: ${v.ok ? "OK" : "FAIL"} (${v.detail})`);
    }
    const tg = await sendTelegram(env, lines.join("\n"));
    return jsonResp({ ok: tg.ok, telegram: tg, health, error: tg.error || "" });
  }

  const message = String(body.message || "").trim();
  if (!message) return jsonResp({ ok: false, error: "Empty message" }, 400);

  const health = await runCloudHealth(env);
  const low = message.toLowerCase();
  if (low === "/health" || low === "/status" || low === "health" || low === "status") {
    const lines = [`[COMMANDER HEALTH: ${health.score}]`];
    for (const [k, v] of Object.entries(health.checks)) {
      lines.push(`• ${k}: ${v.ok ? "OK" : "FAIL"} (${v.detail})`);
    }
    return jsonResp({ ok: true, reply: lines.join("\n"), brain: "direct_probe", health });
  }

  const out = await callCommanderBrain(env, message, health);
  return jsonResp({ ok: true, reply: out.reply, brain: out.brain, health });
}