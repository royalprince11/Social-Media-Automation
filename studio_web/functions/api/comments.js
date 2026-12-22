/**
 * Comments & Sentiment Inbox API (`/api/comments`) — Phase 3C
 * 100% live data from Supabase `comments_inbox` (zero mocks).
 */

import { getGhConfig, getSbConfig, ghFetch, jsonResp, sbRest } from "../../_lib/backend.js";

export async function onRequestGet({ request, env }) {
  const sb = getSbConfig(env);
  if (!sb.configured) return jsonResp({ ok: false, error: "Supabase not configured", comments: [], breakdown: {} });

  const url = new URL(request.url);
  const sent = String(url.searchParams.get("sentiment") || "all").toLowerCase();
  const status = String(url.searchParams.get("status") || "all").toLowerCase();
  const channelId = String(url.searchParams.get("channel_id") || "").trim();
  const videoId = String(url.searchParams.get("video_id") || "").trim();

  const filters = [];
  if (["positive", "question", "negative", "neutral", "spam"].includes(sent)) filters.push(`sentiment=eq.${sent}`);
  if (status === "unreplied") filters.push("reply_status=in.(pending,approved)");
  else if (["pending", "approved", "replied", "ignored"].includes(status)) filters.push(`reply_status=eq.${status}`);
  if (channelId && /^\d+$/.test(channelId)) filters.push(`channel_id=eq.${channelId}`);
  if (videoId) filters.push(`platform_video_id=eq.${encodeURIComponent(videoId)}`);

  const [listRes, allRes, chRes] = await Promise.all([
    sbRest(
      env,
      `comments_inbox?select=id,channel_id,platform_video_id,platform_comment_id,author_name,comment_text,sentiment,ai_draft_reply,reply_status,replied_at,fetched_at${filters.length ? "&" + filters.join("&") : ""}&order=fetched_at.desc&limit=80`
    ),
    sbRest(env, "comments_inbox?select=sentiment,reply_status&limit=500"),
    sbRest(env, "channels?select=id,platform,account_name&limit=30"),
  ]);

  if (!listRes.ok) {
    return jsonResp({
      ok: false,
      missing_schema: Boolean(listRes.missingTable),
      error: listRes.missingTable ? "Run studio_v14/schema_full.sql in Supabase first." : listRes.error,
      comments: [],
      breakdown: { positive: 0, question: 0, negative: 0, neutral: 0, spam: 0, total: 0 },
    });
  }

  const breakdown = { positive: 0, question: 0, negative: 0, neutral: 0, spam: 0, total: 0, replied: 0, unreplied: 0 };
  if (allRes.ok && Array.isArray(allRes.data)) {
    for (const r of allRes.data) {
      breakdown.total++;
      if (r.sentiment in breakdown) breakdown[r.sentiment]++;
      if (r.reply_status === "replied") breakdown.replied++;
      else if (r.reply_status === "pending" || r.reply_status === "approved") breakdown.unreplied++;
    }
  }

  return jsonResp({
    ok: true,
    comments: Array.isArray(listRes.data) ? listRes.data : [],
    channels: chRes.ok && Array.isArray(chRes.data) ? chRes.data : [],
    breakdown,
  });
}

export async function onRequestPost({ request, env }) {
  const body = await request.json().catch(() => ({}));
  const action = String(body.action || "").trim().toLowerCase();
  const cid = Number(body.comment_id || 0);
  if (!cid) return jsonResp({ ok: false, error: "comment_id required" }, 400);

  if (action === "ignore") {
    const r = await sbRest(env, `comments_inbox?id=eq.${cid}`, { method: "PATCH", body: { reply_status: "ignored" } });
    return jsonResp({ ok: r.ok, error: r.error });
  }

  if (action === "send_reply" || action === "approve_reply") {
    const replyText = String(body.reply_text || "").trim().slice(0, 500);
    if (!replyText) return jsonResp({ ok: false, error: "Reply text cannot be empty." }, 400);
    const r = await sbRest(env, `comments_inbox?id=eq.${cid}`, {
      method: "PATCH",
      body: { ai_draft_reply: replyText, reply_status: "approved" },
    });
    if (!r.ok) return jsonResp({ ok: false, error: r.error }, 502);
    const gh = getGhConfig(env);
    let dispatched = false;
    if (gh.configured) {
      const d = await ghFetch(env, `/repos/${gh.repo}/actions/workflows/social_sync_and_publish.yml/dispatches`, {
        method: "POST",
        body: { ref: "main", inputs: { mode: "comments" } },
      });
      dispatched = d.ok;
    }
    return jsonResp({
      ok: true,
      dispatched,
      message: dispatched ? "Reply approved & posting dispatched!" : "Reply approved — will post on next scheduled sync.",
    });
  }

  return jsonResp({ ok: false, error: `Unknown comment action: ${action}` }, 400);
}
