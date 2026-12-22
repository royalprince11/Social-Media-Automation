/**
 * Admin Session Auth API (`/api/auth`)
 * Issues/verifies/clears HMAC-SHA256 signed HttpOnly cookie using STUDIO_ADMIN_PASSWORD.
 */

import {
  SESSION_COOKIE,
  createSessionToken,
  getAdminSecret,
  isAuthenticatedRequest,
} from "../_middleware.js";

function jsonResp(data, status = 200, extraHeaders = {}) {
  return new Response(JSON.stringify(data), {
    status,
    headers: { "Content-Type": "application/json; charset=utf-8", "Cache-Control": "no-store", ...extraHeaders },
  });
}

function cookieAttr(requestUrl) {
  const isLocal = /^http:\/\/(localhost|127\.0\.0\.1)(:|\/|$)/i.test(requestUrl);
  return `Path=/; HttpOnly; SameSite=Lax; Max-Age=${7 * 86400}${isLocal ? "" : "; Secure"}`;
}

export async function onRequestGet({ request, env }) {
  const auth = await isAuthenticatedRequest(request, env);
  return jsonResp({
    ok: true,
    authenticated: Boolean(auth.ok),
    configured: Boolean(getAdminSecret(env)),
    method: auth.method || null,
  });
}

export async function onRequestPost({ request, env }) {
  const expected = getAdminSecret(env);
  if (!expected) {
    return jsonResp({ ok: false, error: "Set STUDIO_ADMIN_PASSWORD in Cloudflare Pages env vars first." }, 503);
  }
  const body = await request.json().catch(() => ({}));
  if (String(body.action || "").toLowerCase() === "logout") {
    return jsonResp(
      { ok: true, authenticated: false },
      200,
      { "Set-Cookie": `${SESSION_COOKIE}=; Path=/; HttpOnly; SameSite=Lax; Max-Age=0` }
    );
  }

  const provided = String(body.password || "").trim();
  if (!provided || provided.length !== expected.length) {
    return jsonResp({ ok: false, error: "Invalid admin password." }, 401);
  }
  let diff = 0;
  for (let i = 0; i < provided.length; i++) diff |= provided.charCodeAt(i) ^ expected.charCodeAt(i);
  if (diff !== 0) {
    return jsonResp({ ok: false, error: "Invalid admin password." }, 401);
  }

  const token = await createSessionToken(env);
  return jsonResp(
    { ok: true, authenticated: true },
    200,
    { "Set-Cookie": `${SESSION_COOKIE}=${encodeURIComponent(token)}; ${cookieAttr(request.url)}` }
  );
}

export async function onRequestDelete() {
  return jsonResp(
    { ok: true, authenticated: false },
    200,
    { "Set-Cookie": `${SESSION_COOKIE}=; Path=/; HttpOnly; SameSite=Lax; Max-Age=0` }
  );
}
