/**
 * Web Studio Chat API (`/api/chat`) — Phase 3B Unified Brain
 * Shares the EXACT same Gemini function-calling brain & Supabase `chat_history`
 * memory as the 24/7 Telegram webhook (`studio_web/functions/_lib/brain.js`).
 */

import { jsonResp } from "../../_lib/backend.js";
import { runSharedBrain } from "../_lib/brain.js";

export async function onRequestPost({ request, env }) {

  try {
    const body = await request.json().catch(() => ({}));
    const message = String(body.message || "").trim();
    if (!message) return jsonResp({ ok: false, error: "Empty chat message" }, 400);

    const origin = new URL(request.url).origin;
    const out = await runSharedBrain({
      env,
      source: "web_ui",
      userText: message,
      origin,
    });

    return jsonResp({
      ok: Boolean(out.ok),
      intent: out.tool_used ? `TOOL:${out.tool_used}` : "AI_CHAT",
      provider: out.provider || "brain",
      tool_used: out.tool_used || "",
      tool_result: out.tool_result || null,
      reply: out.reply || "",
      refresh: out.tool_used ? ["telemetry", "queue", "channels"] : [],
    });
  } catch (err) {
    return jsonResp({ ok: false, error: String(err?.message || err) }, 500);
  }
}
