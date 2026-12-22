import {
  getYoutubeOAuthApp,
  jsonResp,
  loadStudioSettings,
  saveStudioSettings,
  sbRest,
  slugifyCategory,
  upsertChannelCredential,
} from "../../../_lib/backend.js";
import { createSignedOAuthState, verifySignedOAuthState } from "../../_lib/brain.js";

const YT_SCOPES = [
  "https://www.googleapis.com/auth/youtube.upload",
  "https://www.googleapis.com/auth/youtube.readonly",
  "https://www.googleapis.com/auth/youtube.force-ssl",
].join(" ");

function htmlBanner(title, msg, backUrl, ok = true) {
  const esc = (s) => String(s || "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  return new Response(
    `<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">` +
      `<title>${esc(title)}</title><style>body{margin:0;min-height:100vh;display:grid;place-items:center;background:#070a12;color:#f8fafc;font-family:-apple-system,BlinkMacSystemFont,Inter,sans-serif;padding:24px}` +
      `.card{max-width:460px;width:100%;background:rgba(15,23,42,.85);border:1px solid rgba(255,255,255,.14);border-radius:20px;padding:28px;text-align:center}` +
      `.btn{display:inline-block;margin-top:18px;padding:12px 22px;border-radius:12px;background:#3b82f6;color:#fff;text-decoration:none;font-weight:700}</style></head>` +
      `<body><div class="card"><h2>${ok ? "✅" : "⚠️"} ${esc(title)}</h2><p style="color:#cbd5e1;line-height:1.5">${esc(msg)}</p>` +
      `<a class="btn" href="${esc(backUrl)}">Back to Channels</a></div>` +
      (ok ? `<script>setTimeout(()=>{location.href=${JSON.stringify(backUrl)};},1200);</script>` : "") +
      `</body></html>`,
    { status: ok ? 200 : 400, headers: { "Content-Type": "text/html; charset=utf-8" } }
  );
}

function buildGoogleAuthUrl(cid, redirectUri, state) {
  const params = new URLSearchParams({
    client_id: cid,
    redirect_uri: redirectUri,
    response_type: "code",
    access_type: "offline",
    prompt: "consent",
    include_granted_scopes: "true",
    scope: YT_SCOPES,
    state,
  });
  return `https://accounts.google.com/o/oauth2/v2/auth?${params.toString()}`;
}

async function upsertPhase3AChannel(env, { accountName, externalId, accessToken, refreshToken, expiresIn, defaultNiche }) {
  const expiresAt = expiresIn ? new Date(Date.now() + Number(expiresIn) * 1000).toISOString() : null;
  const existing = await sbRest(env, `channels?platform=eq.youtube&external_id=eq.${encodeURIComponent(externalId)}&select=id&limit=1`);
  const payload = {
    platform: "youtube",
    account_name: accountName,
    external_id: externalId,
    access_token: accessToken || null,
    refresh_token: refreshToken || null,
    token_expires_at: expiresAt,
    default_niche: defaultNiche === "universal" ? "breaking_news" : defaultNiche,
    updated_at: new Date().toISOString(),
  };
  if (existing.ok && Array.isArray(existing.data) && existing.data[0]?.id) {
    return sbRest(env, `channels?id=eq.${existing.data[0].id}`, { method: "PATCH", body: payload });
  }
  return sbRest(env, "channels", { method: "POST", body: payload });
}

// POST /api/oauth/youtube -> Authenticated start from Web UI
export async function onRequestPost({ request, env }) {
  const url = new URL(request.url);
  const body = await request.json().catch(() => ({}));
  const rawNiche = String(body.niche || "universal").trim().toLowerCase();
  const niche = rawNiche === "universal" ? "universal" : slugifyCategory(rawNiche);
  const redirectUri = `${url.origin}/api/oauth/youtube`;

  const ytApp = await getYoutubeOAuthApp(env);
  if (!ytApp.client_id || !ytApp.client_secret) {
    return jsonResp({
      ok: false,
      setup_needed: true,
      redirect_uri: redirectUri,
      missing: [!ytApp.client_id ? "YT_CLIENT_ID" : null, !ytApp.client_secret ? "YT_CLIENT_SECRET" : null].filter(Boolean),
      error: "Configure YT_CLIENT_ID and YT_CLIENT_SECRET in Cloudflare Pages env (or Channels popup).",
    }, 400);
  }

  const state = await createSignedOAuthState(env, { platform: "youtube", niche, source: "web_ui" });
  return jsonResp({ ok: true, niche, redirect_uri: redirectUri, auth_url: buildGoogleAuthUrl(ytApp.client_id, redirectUri, state) });
}

// GET /api/oauth/youtube -> Supports ?start=1&state=... (1-tap Telegram link) AND Google OAuth callback
export async function onRequestGet({ request, env }) {
  const url = new URL(request.url);
  const backBase = `${url.origin}/#channels`;
  const redirectUri = `${url.origin}/api/oauth/youtube`;

  // 1-tap signed start redirect (from brain.js get_oauth_connect_link)
  if (url.searchParams.get("start") === "1") {
    const stateIn = String(url.searchParams.get("state") || "").trim();
    const ver = await verifySignedOAuthState(env, stateIn);
    if (!ver.ok) return htmlBanner("Link Expired or Invalid", `OAuth state check failed (${ver.error}). Ask bot for a fresh link.`, backBase, false);
    const ytApp = await getYoutubeOAuthApp(env);
    if (!ytApp.client_id || !ytApp.client_secret) {
      return htmlBanner("Google OAuth Setup Needed", "Add YT_CLIENT_ID & YT_CLIENT_SECRET in Cloudflare Pages env first.", backBase, false);
    }
    return Response.redirect(buildGoogleAuthUrl(ytApp.client_id, redirectUri, stateIn), 302);
  }

  const errParam = url.searchParams.get("error");
  if (errParam) return htmlBanner("YouTube Connect Cancelled", `Google returned: ${errParam}`, backBase, false);

  const code = String(url.searchParams.get("code") || "").trim();
  const stateRaw = String(url.searchParams.get("state") || "").trim();
  if (!code || !stateRaw) return htmlBanner("Invalid OAuth Callback", "Missing authorization code or state.", backBase, false);

  const ver = await verifySignedOAuthState(env, stateRaw);
  if (!ver.ok) return htmlBanner("Security Check Failed", `Invalid CSRF OAuth state (${ver.error}).`, backBase, false);
  const niche = ver.data?.niche && ver.data.niche !== "universal" ? slugifyCategory(ver.data.niche) : "universal";

  const ytApp = await getYoutubeOAuthApp(env);
  if (!ytApp.client_id || !ytApp.client_secret) {
    return htmlBanner("Server Config Missing", "YT_CLIENT_ID or YT_CLIENT_SECRET missing in Cloudflare Pages.", backBase, false);
  }

  try {
    const tokRes = await fetch("https://oauth2.googleapis.com/token", {
      method: "POST",
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
      body: new URLSearchParams({
        code,
        client_id: ytApp.client_id,
        client_secret: ytApp.client_secret,
        redirect_uri: redirectUri,
        grant_type: "authorization_code",
      }),
    });
    const tokData = await tokRes.json().catch(() => ({}));
    if (!tokRes.ok || !tokData.access_token) {
      return htmlBanner("Google Token Exchange Failed", tokData.error_description || tokData.error || `HTTP ${tokRes.status}`, backBase, false);
    }
    if (!tokData.refresh_token) {
      return htmlBanner("No Refresh Token Returned", "Remove app access in Google Account -> Third-party access and reconnect.", backBase, false);
    }

    const chRes = await fetch("https://www.googleapis.com/youtube/v3/channels?part=snippet&mine=true", {
      headers: { Authorization: `Bearer ${tokData.access_token}` },
    });
    const chData = await chRes.json().catch(() => ({}));
    const ch = chData?.items?.[0];
    const chId = String(ch?.id || "");
    const chName = String(ch?.snippet?.title || "YouTube Channel");
    const chHandle = String(ch?.snippet?.customUrl || chName);

    // Save into Phase 3A Supabase `channels` table (primary)
    const chSave = await upsertPhase3AChannel(env, {
      accountName: chName,
      externalId: chId,
      accessToken: tokData.access_token,
      refreshToken: tokData.refresh_token,
      expiresIn: tokData.expires_in || 3500,
      defaultNiche: niche,
    });
    // Dual-sync legacy `channel_credentials` best-effort so older UI tabs keep working
    await upsertChannelCredential(env, {
      key: `youtube:${niche}`,
      platform: "youtube",
      niche,
      account_name: chName,
      account_handle: chHandle,
      account_id: chId,
      access_token: "",
      refresh_token: tokData.refresh_token,
    }).catch(() => {});

    if (!chSave.ok) {
      return htmlBanner("Supabase Save Failed", chSave.missingTable ? "Run studio_v14/schema_full.sql in Supabase SQL Editor first." : chSave.error, backBase, false);
    }

    const loaded = await loadStudioSettings(env).catch(() => null);
    if (loaded?.settings) {
      const next = structuredClone(loaded.settings);
      if (niche === "universal" && next.platforms?.youtube) {
        next.platforms.youtube.default_channel_label = chName;
        next.platforms.youtube.default_channel_handle = chHandle;
      } else if (next.categories?.[niche]) {
        next.categories[niche].yt_channel_label = chName;
        next.categories[niche].yt_channel_handle = chHandle;
        next.categories[niche].yt_channel_id = chId;
        next.categories[niche].yt_enabled = true;
      }
      await saveStudioSettings(env, next).catch(() => {});
    }

    return htmlBanner(
      "YouTube Channel Connected!",
      `"${chName}" linked cleanly (scopes: upload, read stats, comments). Redirecting...`,
      `${backBase}?connected=youtube`,
      true
    );
  } catch (err) {
    return htmlBanner("OAuth Error", String(err?.message || err), backBase, false);
  }
}
