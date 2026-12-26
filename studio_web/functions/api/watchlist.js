/**
 * Creator Watchlist API (`/api/watchlist`) — V2 Intelligence (Part B)
 * Zero manual SQL migration: persisted in Supabase `system_settings.creator_watchlist`.
 * Protected by `functions/_middleware.js` admin auth gate.
 *
 * Official sources ONLY:
 * - YouTube: public channel ID resolution -> hourly RSS (`videos.xml?channel_id=UC...`).
 * - Instagram: Meta Business Discovery API (requires connected IG Business channel).
 * NEVER stores or requests cookies/passwords.
 */

import { getSbConfig, jsonResp, sbRest } from "../../_lib/backend.js";

export const WATCHLIST_KEY = "creator_watchlist";
const VALID_NICHES = [
  "",
  "ai_tech",
  "geopolitics",
  "cricket_sports",
  "bollywood_ent",
  "finance_business",
  "breaking_disaster",
  "india_stories",
  "history_culture",
  "breaking_news",
  "tech_ai",
  "finance_policy",
  "sports_culture",
  "crime_noir",
];

function normalizePlatform(raw) {
  const s = String(raw || "").trim().toLowerCase();
  if (["yt", "youtube"].includes(s)) return "youtube";
  if (["ig", "insta", "instagram"].includes(s)) return "instagram";
  return "";
}

export function normalizeHandleInput(platform, raw) {
  let s = String(raw || "").trim();
  if (!s) return { handle: "", channelId: "", urlHint: "" };
  const plat = normalizePlatform(platform);

  if (plat === "youtube") {
    if (/^UC[A-Za-z0-9_-]{20,}$/.test(s)) {
      return { handle: s, channelId: s, urlHint: `https://www.youtube.com/channel/${s}` };
    }
    const chMatch = s.match(/youtube\.com\/channel\/(UC[A-Za-z0-9_-]{20,})/i);
    if (chMatch) {
      return { handle: chMatch[1], channelId: chMatch[1], urlHint: `https://www.youtube.com/channel/${chMatch[1]}` };
    }
    const atUrl = s.match(/youtube\.com\/(@[A-Za-z0-9._-]+)/i);
    if (atUrl) {
      return { handle: atUrl[1], channelId: "", urlHint: `https://www.youtube.com/${atUrl[1]}` };
    }
    const customUrl = s.match(/youtube\.com\/(c|user)\/([A-Za-z0-9._-]+)/i);
    if (customUrl) {
      return { handle: `@${customUrl[2]}`, channelId: "", urlHint: `https://www.youtube.com/${customUrl[1]}/${customUrl[2]}` };
    }
    const clean = s.replace(/^@+/, "").replace(/[^A-Za-z0-9._-]/g, "");
    if (!clean) return { handle: "", channelId: "", urlHint: "" };
    return { handle: `@${clean}`, channelId: "", urlHint: `https://www.youtube.com/@${clean}` };
  }

  // Instagram
  const igUrl = s.match(/instagram\.com\/([A-Za-z0-9._]+)/i);
  if (igUrl && !["reel", "p", "stories", "explore"].includes(igUrl[1].toLowerCase())) {
    s = igUrl[1];
  }
  const cleanIg = s.replace(/^@+/, "").replace(/\/.*$/, "").replace(/[^A-Za-z0-9._]/g, "");
  return { handle: cleanIg ? `@${cleanIg}` : "", channelId: "", urlHint: cleanIg ? `https://www.instagram.com/${cleanIg}/` : "" };
}

export async function isInstagramConnected(env, restFn = sbRest) {
  const res = await restFn(env, "channels?platform=eq.instagram&select=id,external_id,access_token&limit=5");
  if (!res.ok || !Array.isArray(res.data)) return false;
  return res.data.some((c) => Boolean(c?.external_id && c?.access_token));
}

export async function loadWatchlist(env, restFn = sbRest) {
  const res = await restFn(env, `system_settings?key=eq.${WATCHLIST_KEY}&select=value_json&limit=1`);
  if (res.ok && Array.isArray(res.data) && res.data[0] && Array.isArray(res.data[0].value_json)) {
    return res.data[0].value_json.filter((x) => x && typeof x === "object" && x.handle);
  }
  return [];
}

export async function saveWatchlist(env, creators, restFn = sbRest) {
  return restFn(env, "system_settings?on_conflict=key", {
    method: "POST",
    prefer: "resolution=merge-duplicates,return=representation",
    body: {
      key: WATCHLIST_KEY,
      value_json: Array.isArray(creators) ? creators : [],
      updated_at: new Date().toISOString(),
    },
  });
}

function decodeHtmlEntity(s) {
  return String(s || "")
    .replace(/&amp;/g, "&")
    .replace(/&quot;/g, '"')
    .replace(/&#39;/g, "'")
    .replace(/&lt;/g, "<")
    .replace(/&gt;/g, ">")
    .trim();
}

export async function resolveYouTubeChannel(rawInput) {
  const norm = normalizeHandleInput("youtube", rawInput);
  if (!norm.handle) return { ok: false, error: "Invalid YouTube handle, URL, or UC channel ID." };
  const targetUrl = norm.urlHint;
  try {
    const r = await fetch(targetUrl, {
      headers: {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
        "Accept-Language": "en-US,en;q=0.9",
      },
      redirect: "follow",
      signal: AbortSignal.timeout(10000),
    });
    if (!r.ok) {
      if (norm.channelId) {
        return { ok: true, handle: norm.handle, channel_id: norm.channelId, name: norm.handle };
      }
      return { ok: false, error: `YouTube channel not found (HTTP ${r.status}). Try pasting the full UC... channel ID.` };
    }
    const html = await r.text();
    let cid = norm.channelId;
    if (!cid) {
      const m =
        html.match(/"channelId":"(UC[A-Za-z0-9_-]{20,})"/) ||
        html.match(/"externalId":"(UC[A-Za-z0-9_-]{20,})"/) ||
        html.match(/itemprop="identifier"\s+content="(UC[A-Za-z0-9_-]{20,})"/) ||
        html.match(/channel_id=(UC[A-Za-z0-9_-]{20,})/);
      if (m) cid = m[1];
    }
    if (!cid) {
      return { ok: false, error: "Could not resolve YouTube channel_id (UC...). Paste the channel ID directly." };
    }
    const titleMatch =
      html.match(/<meta\s+property="og:title"\s+content="([^"]{1,100})"/) ||
      html.match(/<title>([^<]{1,100}?)\s*-\s*YouTube<\/title>/i);
    const name = titleMatch ? decodeHtmlEntity(titleMatch[1]) : norm.handle;
    const handleOut = norm.handle.startsWith("@") ? norm.handle : (norm.channelId === norm.handle ? norm.handle : `@${norm.handle}`);
    return { ok: true, handle: handleOut, channel_id: cid, name };
  } catch (err) {
    if (norm.channelId) {
      return { ok: true, handle: norm.handle, channel_id: norm.channelId, name: norm.handle };
    }
    return { ok: false, error: `YouTube lookup failed: ${String(err?.message || err).slice(0, 80)}` };
  }
}

export async function addWatchlistCreator({ env, platform, handle, niche = "", auto_queue = true, restFn = sbRest, resolveYtFn = resolveYouTubeChannel }) {
  const plat = normalizePlatform(platform);
  if (!plat) return { ok: false, status: 400, error: "Platform must be 'youtube' or 'instagram'." };
  const cleanNiche = VALID_NICHES.includes(String(niche || "").trim().toLowerCase())
    ? String(niche || "").trim().toLowerCase()
    : "";

  const [existing, igConnected] = await Promise.all([
    loadWatchlist(env, restFn),
    plat === "instagram" ? isInstagramConnected(env, restFn) : Promise.resolve(false),
  ]);

  let finalHandle = "";
  let channelId = "";
  let name = "";
  let status = "active";

  if (plat === "youtube") {
    const resYt = await resolveYtFn(handle);
    if (!resYt.ok) return { ok: false, status: 404, error: resYt.error };
    finalHandle = resYt.handle;
    channelId = resYt.channel_id;
    name = resYt.name || finalHandle;
    status = "active";
  } else {
    const norm = normalizeHandleInput("instagram", handle);
    if (!norm.handle) return { ok: false, status: 400, error: "Invalid Instagram username." };
    finalHandle = norm.handle;
    name = norm.handle.replace(/^@/, "");
    status = igConnected ? "active" : "pending_ig_oauth";
  }

  const dup = existing.find(
    (c) =>
      String(c.platform || "").toLowerCase() === plat &&
      (String(c.handle || "").toLowerCase() === finalHandle.toLowerCase() ||
        (channelId && String(c.channel_id || "") === channelId))
  );
  if (dup) {
    return { ok: false, status: 409, deduped: true, creator: dup, error: `${finalHandle} is already in your ${plat} watchlist.` };
  }

  const item = {
    id: `${plat}_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 6)}`,
    platform: plat,
    handle: finalHandle,
    name,
    channel_id: channelId || null,
    niche: cleanNiche,
    auto_queue: auto_queue !== false,
    status,
    added_at: new Date().toISOString(),
    last_checked_at: null,
    last_video_title: null,
  };

  const next = [...existing, item];
  const saved = await saveWatchlist(env, next, restFn);
  if (!saved.ok) return { ok: false, status: 502, error: saved.error || "Failed to save watchlist." };
  return { ok: true, status: 201, creator: item, creators: next, ig_connected: igConnected };
}

export async function removeWatchlistCreator({ env, id = "", handle = "", platform = "", restFn = sbRest }) {
  const existing = await loadWatchlist(env, restFn);
  const tid = String(id || "").trim();
  const th = String(handle || "").trim().toLowerCase().replace(/^@+/, "");
  const tp = normalizePlatform(platform);

  const next = existing.filter((c) => {
    if (tid && String(c.id || "") === tid) return false;
    if (!tid && th) {
      const ch = String(c.handle || "").trim().toLowerCase().replace(/^@+/, "");
      const platOk = !tp || String(c.platform || "").toLowerCase() === tp;
      if (ch === th && platOk) return false;
    }
    return true;
  });

  if (next.length === existing.length) {
    return { ok: false, status: 404, error: "Creator not found in watchlist." };
  }
  const saved = await saveWatchlist(env, next, restFn);
  if (!saved.ok) return { ok: false, status: 502, error: saved.error || "Failed to update watchlist." };
  return { ok: true, status: 200, removed: existing.length - next.length, creators: next };
}

export async function onRequestGet({ env }) {
  const sb = getSbConfig(env);
  if (!sb.configured) return jsonResp({ ok: false, error: "Supabase not configured", creators: [], ig_connected: false });
  const [creators, igConnected] = await Promise.all([loadWatchlist(env), isInstagramConnected(env)]);
  const enriched = creators.map((c) => {
    if (String(c.platform || "").toLowerCase() === "instagram") {
      return { ...c, status: igConnected ? "active" : "pending_ig_oauth" };
    }
    return { ...c, status: c.status || "active" };
  });
  return jsonResp({ ok: true, creators: enriched, ig_connected: igConnected });
}

export async function onRequestPost({ request, env }) {
  const sb = getSbConfig(env);
  if (!sb.configured) return jsonResp({ ok: false, error: "Supabase not configured" }, 500);
  const body = await request.json().catch(() => ({}));
  const res = await addWatchlistCreator({
    env,
    platform: body.platform || "youtube",
    handle: body.handle || "",
    niche: body.niche || "",
    auto_queue: body.auto_queue !== false,
  });
  return jsonResp(res, res.status || (res.ok ? 201 : 400));
}

export async function onRequestPatch({ request, env }) {
  const sb = getSbConfig(env);
  if (!sb.configured) return jsonResp({ ok: false, error: "Supabase not configured" }, 500);
  const body = await request.json().catch(() => ({}));
  const id = String(body.id || "").trim();
  if (!id) return jsonResp({ ok: false, error: "Creator id required." }, 400);

  const existing = await loadWatchlist(env);
  const idx = existing.findIndex((c) => String(c.id || "") === id);
  if (idx === -1) return jsonResp({ ok: false, error: "Creator not found." }, 404);

  const cur = { ...existing[idx] };
  if (typeof body.auto_queue === "boolean") cur.auto_queue = body.auto_queue;
  if (typeof body.niche === "string") {
    const nn = body.niche.trim().toLowerCase();
    cur.niche = VALID_NICHES.includes(nn) ? nn : cur.niche;
  }
  const next = [...existing];
  next[idx] = cur;
  const saved = await saveWatchlist(env, next);
  if (!saved.ok) return jsonResp({ ok: false, error: saved.error || "Save failed." }, 502);
  return jsonResp({ ok: true, creator: cur, creators: next });
}

export async function onRequestDelete({ request, env }) {
  const sb = getSbConfig(env);
  if (!sb.configured) return jsonResp({ ok: false, error: "Supabase not configured" }, 500);
  const url = new URL(request.url);
  let id = String(url.searchParams.get("id") || "").trim();
  let handle = String(url.searchParams.get("handle") || "").trim();
  let platform = String(url.searchParams.get("platform") || "").trim();
  if (!id && !handle) {
    const body = await request.json().catch(() => ({}));
    id = String(body.id || "").trim();
    handle = String(body.handle || "").trim();
    platform = String(body.platform || "").trim();
  }
  const res = await removeWatchlistCreator({ env, id, handle, platform });
  return jsonResp(res, res.status || (res.ok ? 200 : 400));
}
