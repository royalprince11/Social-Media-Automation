/**
 * Channel Analytics & Ranking API (`/api/analytics`) — Phase 3C
 * 100% live data from Supabase `published_videos` (zero mocks).
 */

import { getGhConfig, getSbConfig, ghFetch, jsonResp, sbRest } from "../../_lib/backend.js";

export async function onRequestGet({ request, env }) {
  const sb = getSbConfig(env);
  if (!sb.configured) return jsonResp({ ok: false, error: "Supabase not configured", videos: [], totals: { views: 0, likes: 0, comments: 0, avg_engagement_rate: 0 } });

  const url = new URL(request.url);
  const plat = String(url.searchParams.get("platform") || "all").toLowerCase();
  const filter = ["youtube", "instagram"].includes(plat) ? `&platform=eq.${plat}` : "";

  const cutoff30Iso = new Date(Date.now() - 30 * 86400 * 1000).toISOString();
  const [res, eqRes] = await Promise.all([
    sbRest(
      env,
      `published_videos?select=id,queue_id,channel_id,platform,platform_video_id,title,url,privacy_status,views,likes,comments_count,rank_position,engagement_rate,published_at,last_synced_at${filter}&order=views.desc,engagement_rate.desc&limit=50`
    ),
    sbRest(
      env,
      `episode_queue?select=id,status,niche,runner_used,created_at&created_at=gte.${encodeURIComponent(cutoff30Iso)}&order=created_at.desc&limit=500`
    ),
  ]);
  if (!res.ok) {
    return jsonResp({
      ok: false,
      missing_schema: Boolean(res.missingTable),
      error: res.missingTable ? "Run studio_v14/schema_full.sql in Supabase first." : res.error,
      videos: [],
      totals: { views: 0, likes: 0, comments: 0, avg_engagement_rate: 0 },
      pipeline: { total: 0, by_status: {}, by_niche: [], by_runner: { antigravity_local: 0, github_mini_agent: 0, other: 0 }, private_count: 0 },
    });
  }

  const videos = Array.isArray(res.data) ? res.data : [];
  const totals = videos.reduce(
    (acc, v) => ({
      views: acc.views + Number(v.views || 0),
      likes: acc.likes + Number(v.likes || 0),
      comments: acc.comments + Number(v.comments_count || 0),
    }),
    { views: 0, likes: 0, comments: 0 }
  );
  totals.avg_engagement_rate = videos.length
    ? Number((videos.reduce((s, v) => s + Number(v.engagement_rate || 0), 0) / videos.length).toFixed(2))
    : 0;

  const eqRows = eqRes?.ok && Array.isArray(eqRes.data) ? eqRes.data : [];
  const byStatus = {
    published: 0,
    scheduled: 0,
    awaiting_approval: 0,
    pending: 0,
    failed: 0,
    rejected: 0,
  };
  const nicheCounts = new Map();
  const byRunner = { antigravity_local: 0, github_mini_agent: 0, other: 0 };
  for (const r of eqRows) {
    const st = String(r?.status || "").toLowerCase();
    if (st in byStatus) byStatus[st] += 1;
    const nk = String(r?.niche || "breaking_news").trim() || "breaking_news";
    nicheCounts.set(nk, (nicheCounts.get(nk) || 0) + 1);
    const ru = String(r?.runner_used || "").toLowerCase();
    if (ru === "antigravity_local") byRunner.antigravity_local += 1;
    else if (ru === "github_mini_agent") byRunner.github_mini_agent += 1;
    else byRunner.other += 1;
  }
  const byNiche = [...nicheCounts.entries()]
    .map(([niche, count]) => ({ niche, count }))
    .sort((a, b) => b.count - a.count)
    .slice(0, 8);
  const privateCount = videos.filter((v) => String(v?.privacy_status || "").toLowerCase() === "private").length;

  return jsonResp({
    ok: true,
    platform: plat,
    github_configured: getGhConfig(env).configured,
    totals,
    videos,
    pipeline: {
      total: eqRows.length,
      by_status: byStatus,
      by_niche: byNiche,
      by_runner: byRunner,
      private_count: privateCount,
    },
  });
}

export async function onRequestPost({ env }) {
  const gh = getGhConfig(env);
  if (!gh.configured) return jsonResp({ ok: false, error: "GITHUB_PAT missing in Cloudflare Pages env." }, 400);
  const d = await ghFetch(env, `/repos/${gh.repo}/actions/workflows/social_sync_and_publish.yml/dispatches`, {
    method: "POST",
    body: { ref: "main", inputs: { mode: "analytics" } },
  });
  return jsonResp({ ok: d.ok, message: d.ok ? "Analytics sync dispatched!" : d.error, error: d.error }, d.ok ? 200 : 502);
}
