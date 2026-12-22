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

  const res = await sbRest(
    env,
    `published_videos?select=id,queue_id,channel_id,platform,platform_video_id,title,url,privacy_status,views,likes,comments_count,rank_position,engagement_rate,published_at,last_synced_at${filter}&order=views.desc,engagement_rate.desc&limit=50`
  );
  if (!res.ok) {
    return jsonResp({
      ok: false,
      missing_schema: Boolean(res.missingTable),
      error: res.missingTable ? "Run studio_v14/schema_full.sql in Supabase first." : res.error,
      videos: [],
      totals: { views: 0, likes: 0, comments: 0, avg_engagement_rate: 0 },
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

  return jsonResp({
    ok: true,
    platform: plat,
    github_configured: getGhConfig(env).configured,
    totals,
    videos,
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
