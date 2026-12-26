/**
 * Cloudflare Pages Functions Auth Middleware (Phase 3C Security Lock)
 * Protects ALL `/api/*` routes with fail-closed authentication via:
 *   1. Signed HttpOnly session cookie (`empire_session`) created by POST /api/auth
 *   2. Authorization: Bearer <STUDIO_ADMIN_PASSWORD>
 *   3. x-studio-pin: <STUDIO_PIN> (legacy compatibility)
 *
 * Public exceptions ONLY:
 *   - /api/auth (login/logout/session status)
 *   - /api/tg-webhook (enforces strict TELEGRAM_CHAT_ID -> HTTP 403)
 *   - /api/oauth/youtube GET (HMAC CSRF-signed start/callback)
 *   - /api/oauth/instagram GET (HMAC CSRF-signed start/callback)
 *
 * Extra hardening: layer Cloudflare Zero Trust Access in front of the Pages domain.
 */

export const SESSION_COOKIE = "empire_session";

function b64uEnc(bytes) {
  let bin = "";
  for (const b of bytes) bin += String.fromCharCode(b);
  return btoa(bin).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}

function b64uDec(str) {
  const pad = "=".repeat((4 - (str.length % 4)) % 4);
  const bin = atob(str.replace(/-/g, "+").replace(/_/g, "/") + pad);
  const out = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
  return out;
}

function constTimeEq(a, b) {
  const sa = String(a || "");
  const sb = String(b || "");
  if (sa.length !== sb.length) return false;
  let diff = 0;
  for (let i = 0; i < sa.length; i++) diff |= sa.charCodeAt(i) ^ sb.charCodeAt(i);
  return diff === 0;
}

export function getAdminSecret(env) {
  return String(env?.STUDIO_ADMIN_PASSWORD || env?.STUDIO_PIN || "").trim();
}

function getSigningKey(env) {
  return String(env?.OAUTH_STATE_SECRET || getAdminSecret(env) || env?.SUPABASE_SERVICE_ROLE_KEY || "").trim();
}

async function hmacSign(secret, data) {
  const enc = new TextEncoder();
  const key = await crypto.subtle.importKey("raw", enc.encode(secret), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  const sig = await crypto.subtle.sign("HMAC", key, enc.encode(data));
  return b64uEnc(new Uint8Array(sig));
}

export async function createSessionToken(env, ttlSec = 7 * 86400) {
  const now = Math.floor(Date.now() / 1000);
  const payload = b64uEnc(new TextEncoder().encode(JSON.stringify({ role: "admin", iat: now, exp: now + ttlSec })));
  const sig = await hmacSign(getSigningKey(env), payload);
  return `${payload}.${sig}`;
}

export async function verifySessionToken(env, token) {
  const key = getSigningKey(env);
  if (!key || !token) return false;
  const parts = String(token).split(".");
  if (parts.length !== 2) return false;
  const [payload, sig] = parts;
  const expected = await hmacSign(key, payload);
  if (!constTimeEq(sig, expected)) return false;
  try {
    const obj = JSON.parse(new TextDecoder().decode(b64uDec(payload)));
    return Boolean(obj?.role === "admin" && Number(obj.exp || 0) > Math.floor(Date.now() / 1000));
  } catch {
    return false;
  }
}

export function parseCookie(headerVal, name) {
  for (const part of String(headerVal || "").split(";")) {
    const idx = part.indexOf("=");
    if (idx === -1) continue;
    const k = part.slice(0, idx).trim();
    if (k === name) return decodeURIComponent(part.slice(idx + 1).trim());
  }
  return "";
}

export async function isAuthenticatedRequest(request, env) {
  const adminPw = getAdminSecret(env);
  if (!adminPw) return { ok: false, unconfigured: true };

  const authHdr = String(request.headers.get("authorization") || "").trim();
  if (authHdr.toLowerCase().startsWith("bearer ")) {
    const tok = authHdr.slice(7).trim();
    if (constTimeEq(tok, adminPw)) return { ok: true, method: "bearer" };
  }

  const pinHdr = String(request.headers.get("x-studio-pin") || "").trim();
  if (pinHdr && constTimeEq(pinHdr, adminPw)) return { ok: true, method: "pin_header" };

  const cookieTok = parseCookie(request.headers.get("cookie"), SESSION_COOKIE);
  if (cookieTok && (await verifySessionToken(env, cookieTok))) return { ok: true, method: "cookie" };

  return { ok: false, unconfigured: false };
}

const PUBLIC_STATIC_PATHS = new Set([
  "/",
  "/index.html",
  "/privacy",
  "/privacy.html",
  "/terms",
  "/terms.html",
]);
const GOOGLE_VERIFICATION_HTML_RE = /^\/google[a-z0-9_-]*\.html$/i;

function isPublicRoute(pathname, method) {
  if (method === "GET" || method === "HEAD") {
    if (PUBLIC_STATIC_PATHS.has(pathname) || GOOGLE_VERIFICATION_HTML_RE.test(pathname)) return true;
  }
  if (!pathname.startsWith("/api/")) return true;
  if (pathname === "/api/auth") return true;
  if (pathname === "/api/tg-webhook") return true;
  if ((pathname === "/api/oauth/youtube" || pathname === "/api/oauth/instagram") && method === "GET") return true;
  return false;
}

export async function onRequest(context) {
  const { request, env, next } = context;
  const url = new URL(request.url);
  if (request.method === "OPTIONS" || isPublicRoute(url.pathname, request.method)) {
    return next();
  }
  const auth = await isAuthenticatedRequest(request, env);
  if (!auth.ok) {
    return new Response(
      JSON.stringify({
        ok: false,
        auth_required: true,
        error: auth.unconfigured
          ? "STUDIO_ADMIN_PASSWORD not configured in Cloudflare Pages env."
          : "Authentication required.",
      }),
      {
        status: 401,
        headers: { "Content-Type": "application/json; charset=utf-8", "Cache-Control": "no-store" },
      }
    );
  }
  // Prevent double-auth 401 inside legacy routes calling requirePin() when session cookie/Bearer already passed
  const pin = String(env?.STUDIO_PIN || "").trim();
  if (pin && !request.headers.get("x-studio-pin")) {
    const hdrs = new Headers(request.headers);
    hdrs.set("x-studio-pin", pin);
    return next(new Request(request, { headers: hdrs }));
  }
  return next();
}
