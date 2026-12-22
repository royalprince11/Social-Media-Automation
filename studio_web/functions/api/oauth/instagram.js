/**
 * Instagram Business/Creator OAuth (Meta Graph API v21.0)
 * - CSRF HMAC-SHA256 signed `state` (shared with brain.js)
 * - Exchanges code -> short-lived user token -> 60-day long-lived token (`fb_exchange_token`)
 * - Discovers linked Facebook Page -> `instagram_business_account`
 * - Stores token + `token_expires_at` inside Supabase `channels` (never logged/returned)
 * - Redirects cleanly to `/#channels?connected=instagram`
 */

import { jsonResp, sbRest, slugifyCategory, upsertChannelCredential } from "../../../_lib/backend.js";
import { createSignedOAuthState, verifySignedOAuthState } from "../../_lib/brain.js";

const GRAPH_VER = "v21.0";
const IG_SCOPES = [
  "instagram_basic",
  "instagram_content_publish",
  "instagram_manage_comments",
  "pages_show_list",
  "pages_read_engagement",
].join(",");

function getMetaApp(env) {
  return {
    appId: String(env.META_APP_ID || env.FB_APP_ID || env.IG_APP_ID || "").trim(),
    appSecret: String(env.META_APP_SECRET || env.FB_APP_SECRET || env.IG_APP_SECRET || "").trim(),
  };
}

function htmlBanner(title, msg, backUrl, ok = true) {
  const esc = (s) => String(s || "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  return new Response(
    `<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">` +
      `<title>${esc(title)}</title><style>body{margin:0;min-height:100vh;display:grid;place-items:center;background:#070a12;color:#f8fafc;font-family:-apple-system,BlinkMacSystemFont,Inter,sans-serif;padding:24px}` +
      `.card{max-width:460px;width:100%;background:rgba(15,23,42,.85);border:1px solid rgba(255,255,255,.14);border-radius:20px;padding:28px;text-align:center}` +
      `.btn{display:inline-block;margin-top:18px;padding:12px 22px;border-radius:12px;background:#e11d48;color:#fff;text-decoration:none;font-weight:700}</style></head>` +
      `<body><div class="card"><h2>${ok ? "✅" : "⚠️"} ${esc(title)}</h2><p style="color:#cbd5e1;line-height:1.5">${esc(msg)}</p>` +
      `<a class="btn" href="${esc(backUrl)}">Back to Channels</a></div>` +
      (ok ? `<script>setTimeout(()=>{location.href=${JSON.stringify(backUrl)};},1200);</script>` : "") +
      `</body></html>`,
    { status: ok ? 200 : 400, headers: { "Content-Type": "text/html; charset=utf-8" } }
  );
}

function buildMetaAuthUrl(appId, redirectUri, state) {
  const p = new URLSearchParams({
    client_id: appId,
    redirect_uri: redirectUri,
    response_type: "code",
    scope: IG_SCOPES,
    state,
  });
  return `https://www.facebook.com/${GRAPH_VER}/dialog/oauth?${p.toString()}`;
}

export async function onRequestPost({ request, env }) {
  const url = new URL(request.url);
  const body = await request.json().catch(() => ({}));
  const rawNiche = String(body.niche || "universal").trim().toLowerCase();
  const niche = rawNiche === "universal" ? "universal" : slugifyCategory(rawNiche);
  const redirectUri = `${url.origin}/api/oauth/instagram`;
  const app = getMetaApp(env);

  if (!app.appId || !app.appSecret) {
    return jsonResp({
      ok: false,
      setup_needed: true,
      redirect_uri: redirectUri,
      missing: [!app.appId ? "META_APP_ID" : null, !app.appSecret ? "META_APP_SECRET" : null].filter(Boolean),
      error: "Add META_APP_ID and META_APP_SECRET in Cloudflare Pages env first.",
    }, 400);
  }
  const state = await createSignedOAuthState(env, { platform: "instagram", niche, source: "web_ui" });
  return jsonResp({ ok: true, niche, redirect_uri: redirectUri, auth_url: buildMetaAuthUrl(app.appId, redirectUri, state) });
}

export async function onRequestGet({ request, env }) {
  const url = new URL(request.url);
  const backBase = `${url.origin}/#channels`;
  const redirectUri = `${url.origin}/api/oauth/instagram`;
  const app = getMetaApp(env);

  // 1-tap signed start redirect (from brain.js get_oauth_connect_link)
  if (url.searchParams.get("start") === "1") {
    const stateIn = String(url.searchParams.get("state") || "").trim();
    const ver = await verifySignedOAuthState(env, stateIn);
    if (!ver.ok) return htmlBanner("Link Expired or Invalid", `OAuth state check failed (${ver.error}). Ask bot for a fresh link.`, backBase, false);
    if (!app.appId || !app.appSecret) {
      return htmlBanner("Meta App Setup Needed", "Add META_APP_ID & META_APP_SECRET in Cloudflare Pages env first.", backBase, false);
    }
    return Response.redirect(buildMetaAuthUrl(app.appId, redirectUri, stateIn), 302);
  }

  const errParam = url.searchParams.get("error") || url.searchParams.get("error_description");
  if (errParam) return htmlBanner("Instagram Connect Cancelled", String(errParam), backBase, false);

  const code = String(url.searchParams.get("code") || "").trim();
  const stateRaw = String(url.searchParams.get("state") || "").trim();
  if (!code || !stateRaw) return htmlBanner("Invalid OAuth Callback", "Missing authorization code or state.", backBase, false);

  const ver = await verifySignedOAuthState(env, stateRaw);
  if (!ver.ok) return htmlBanner("Security Check Failed", `Invalid CSRF OAuth state (${ver.error}).`, backBase, false);
  const niche = ver.data?.niche && ver.data.niche !== "universal" ? slugifyCategory(ver.data.niche) : "universal";

  if (!app.appId || !app.appSecret) {
    return htmlBanner("Server Config Missing", "META_APP_ID or META_APP_SECRET missing in Cloudflare Pages.", backBase, false);
  }

  try {
    // Step 1: Code -> short-lived user access token
    const shortUrl = `https://graph.facebook.com/${GRAPH_VER}/oauth/access_token?` + new URLSearchParams({
      client_id: app.appId,
      redirect_uri: redirectUri,
      client_secret: app.appSecret,
      code,
    }).toString();
    const shortRes = await fetch(shortUrl);
    const shortData = await shortRes.json().catch(() => ({}));
    if (!shortRes.ok || !shortData.access_token) {
      return htmlBanner("Meta Token Exchange Failed", shortData?.error?.message || `HTTP ${shortRes.status}`, backBase, false);
    }

    // Step 2: Short-lived -> 60-day long-lived token (exact Meta param: fb_exchange_token)
    const longUrl = `https://graph.facebook.com/${GRAPH_VER}/oauth/access_token?` + new URLSearchParams({
      grant_type: "fb_exchange_token",
      client_id: app.appId,
      client_secret: app.appSecret,
      fb_exchange_token: shortData.access_token,
    }).toString();
    const longRes = await fetch(longUrl);
    const longData = await longRes.json().catch(() => ({}));
    const longToken = longData.access_token || shortData.access_token;
    const expiresInSec = Number(longData.expires_in || 60 * 86400);
    const expiresAt = new Date(Date.now() + expiresInSec * 1000).toISOString();

    // Step 3: Discover Facebook Page -> linked Instagram Business/Creator account
    const pagesUrl = `https://graph.facebook.com/${GRAPH_VER}/me/accounts?fields=id,name,access_token,instagram_business_account{id,username,name}&access_token=${encodeURIComponent(longToken)}`;
    const pagesRes = await fetch(pagesUrl);
    const pagesData = await pagesRes.json().catch(() => ({}));
    const pages = Array.isArray(pagesData?.data) ? pagesData.data : [];
    const linkedPage = pages.find((p) => p?.instagram_business_account?.id);
    if (!linkedPage) {
      return htmlBanner(
        "No Linked Instagram Business Account Found",
        "Ensure your Instagram account is Business/Creator and linked to a Facebook Page you manage, then retry.",
        backBase,
        false
      );
    }

    const ig = linkedPage.instagram_business_account;
    const igId = String(ig.id);
    const igName = ig.username ? `@${ig.username}` : String(ig.name || igId);

    const existing = await sbRest(env, `channels?platform=eq.instagram&external_id=eq.${encodeURIComponent(igId)}&select=id&limit=1`);
    const payload = {
      platform: "instagram",
      account_name: igName,
      external_id: igId,
      access_token: longToken,
      refresh_token: null,
      token_expires_at: expiresAt,
      default_niche: niche === "universal" ? "breaking_news" : niche,
      updated_at: new Date().toISOString(),
    };
    const saveRes = existing.ok && Array.isArray(existing.data) && existing.data[0]?.id
      ? await sbRest(env, `channels?id=eq.${existing.data[0].id}`, { method: "PATCH", body: payload })
      : await sbRest(env, "channels", { method: "POST", body: payload });

    await upsertChannelCredential(env, {
      key: `instagram:${niche}`,
      platform: "instagram",
      niche,
      account_name: ig.name || igName,
      account_handle: igName,
      account_id: igId,
      access_token: longToken,
      refresh_token: "",
    }).catch(() => {});

    if (!saveRes.ok) {
      return htmlBanner("Supabase Save Failed", saveRes.missingTable ? "Run studio_v14/schema_full.sql in Supabase SQL Editor first." : saveRes.error, backBase, false);
    }

    return htmlBanner(
      "Instagram Business Connected!",
      `${igName} connected with a ~${Math.round(expiresInSec / 86400)}-day token (auto-refreshes when <10 days left). Redirecting...`,
      `${backBase}?connected=instagram`,
      true
    );
  } catch (err) {
    return htmlBanner("OAuth Error", String(err?.message || err), backBase, false);
  }
}
