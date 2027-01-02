/**
 * Shared Conversational 24/7 AI Brain (Phase 3B)
 * Used identically by BOTH Telegram (`api/tg-webhook.js`) AND Web Studio (`api/chat.js`).
 *
 * - Powered by free Gemini API native Function Calling (`tools.functionDeclarations`),
 *   with Groq/Cloudflare JSON fallback if Gemini returns 429.
 * - Reads & persists shared short memory in Supabase `chat_history`.
 * - Never exposes OAuth tokens, API keys, or secrets in replies or logs.
 * - 100% zero-cost (no paid APIs).
 */

import { findRecentDuplicateJob, getGhConfig, getSbConfig, ghFetch, istNow, isWithinAwakeWindowIst, normalizeJobType, normalizeQueueSource, normalizeRunnerPreference, sbRest } from "../../_lib/backend.js";
import { addWatchlistCreator, isInstagramConnected, loadWatchlist, removeWatchlistCreator } from "../api/watchlist.js";

const HYBRID_WORKFLOW = "hybrid_shorts_autopilot.yml";
const SOCIAL_WORKFLOW = "social_sync_and_publish.yml";
const WATCHLIST_WORKFLOW = "watchlist_and_link_scan.yml";
const WATCHLIST_SCAN_RE =
  /\b(?:scan\s+creators?|creators?\s+ko\s+scan|watchlist\s+scan|scan\s+(?:the\s+)?watchlist|scan\s+latest\s+videos?|check\s+creators?)\b/i;
const NEXT_GH_FALLBACK_DESC = "30-min GitHub Cloud safety-net check";
const WORKER_ONLINE_MAX_AGE_SEC = 240; // 4 min heartbeat threshold
const MIN_POST_SPACING_MIN = 120;
const YT_DAILY_QUOTA_SOFT_CAP = 8200;
const YT_COST_UPLOAD = 1600;
const AUTO_MODE_MAX_CAP = 8;
export const LOCAL_WORKER_OFFLINE_HELP =
  "Local worker offline hai (last heartbeat purana hai). Agar laptop ON hai toh Desktop par 'Start-Studio-Worker.bat' double-click karo ya PowerShell mein 'Start-ScheduledTask -TaskName \"Run-Local-Worker-Studio\"' chalao. Sleep mein hai toh 07:00 AM wake par chalega.";

const AD_SPONSORED_RE =
  /\b(sponsored|advertisement|advertorial|paid partnership|partner content|promoted post|brand post|press release|pr wire|affiliate|promo code|discount code|coupon code|use code|giveaway|limited[- ]time offer|helps us grow|helps you grow|our ideas into|buy now|shop now|order now|sign up free|book a demo|start free trial|free trial|get started today|learn more at|click the link|link in bio|download now|upgrade now|save up to|flat \d+% off|lowest price|best price|unleash your|power your|reimagine your|elevate your|transform your business|next level|built for pros|made for creators|designed to help you|introducing the all[- ]new|dell pro precision|we help|our mission|our vision|our product|our brand)\b/i;
const BRAND_SLOGAN_RE = /^\s*the\s+[a-z0-9 ]{2,36}\s+helps\s+(?:us|you|teams|businesses)\b/i;
const NEWS_SIGNAL_RE =
  /\b(india|indian|bharat|isro|drdo|rbi|sebi|upi|gdp|nifty|sensex|parliament|lok sabha|supreme court|high court|govt|government|ministry|police|cbi|ed|nasa|spacex|openai|google|apple|microsoft|meta|nvidia|tesla|tata|reliance|adani|air india|indigo|railway|metro|ipo|crore|lakh|billion|million|percent|launches?|launch|launched|approved?|ban(?:s|ned)?|cut(?:s)?|hike(?:s|d)?|arrest(?:s|ed)?|verdict|probe|deal|mission|record|crisis|strike|war|tariff|policy|bill|law|tax|budget|election|match|cup|ipl|bcci|ai|chip|semiconductor|breach|hack|crash|rescue|recall|fine(?:d)?|penalty|warning|warns?|orders?|announces?|reports?|unveils?|discovers?|202[4-9]|203\d)\b|₹|\$|\d+%/i;

const INDIA_DIRECT_RE =
  /\b(india|indian|bharat|delhi|mumbai|bengaluru|bangalore|chennai|kolkata|hyderabad|pune|ahmedabad|gujarat|maharashtra|bihar|bengal|kerala|rajasthan|tamil nadu|karnataka|rbi|sebi|isro|drdo|upi|gst|nifty|sensex|bse|nse|rupee|crore|lakh|modi|parliament|lok sabha|rajya sabha|supreme court|ipl|bcci|team india|ind\s+vs?\.?|kohli|rohit|bumrah|tata|reliance|infosys|tcs|swiggy|zomato|zepto|flipkart|air india|indigo|vande bharat|railways|aadhaar|epfo|npci|dgca|trai|meity|pmo|nirmala|sitharaman|jaishankar|iit|iim|chandrayaan|gaganyaan|cepa|bollywood|tollywood|kollywood|box office|hindi film|hindi movie|shah rukh|srk|salman khan|aamir khan|prabhas|allu arjun|ranbir|deepika|alia bhatt|rajamouli|amitabh|hrithik|akshay kumar|siddharth anand|yrf|arattai|zoho)\b|₹/i;
const GLOBAL_INDIA_IMPACT_RE =
  /\b(world cup|icc|champions trophy|wtc|olympics?|openai|chatgpt|gemini|claude|anthropic|nvidia|apple|iphone|google|microsoft|meta|tesla|spacex|nasa|us tariff|trump tariff|fed rate|crude oil|brent|opec|dollar|bitcoin|semiconductor|tsmc|ai launch|gpt[- ]?5|gpt[- ]?4)\b/i;
const NON_INDIA_BILATERAL_RE =
  /\b(?:aus|australia|eng|england|sa|south africa|nz|new zealand|pak|pakistan|sl|sri lanka|wi|west indies|ban|bangladesh|zim|zimbabwe|afg|afghanistan|ire|ireland|sco|scotland)\s+(?:vs?\.?|v)\s+(?:aus|australia|eng|england|sa|south africa|nz|new zealand|pak|pakistan|sl|sri lanka|wi|west indies|ban|bangladesh|zim|zimbabwe|afg|afghanistan|ire|ireland|sco|scotland)\b/i;
const FOREIGN_DOMESTIC_RE =
  /\b(nfl|nba|mlb|nhl|afl|nrl|premier league|la liga|bundesliga|county cricket|sheffield shield|big bash|bbl|us senate|governor of|mayor of|uk parliament|french election)\b/i;

export function scoreIndiaRelevance(text) {
  const s = String(text || "").trim();
  if (!s || isAdOrSponsoredCopy(s)) return { score: 0, reason: "ad_or_empty" };
  const hasIndia = INDIA_DIRECT_RE.test(s);
  if (NON_INDIA_BILATERAL_RE.test(s) && !hasIndia) {
    if (!/\b(world cup|icc knockout|final|semi[- ]?final|wtc|champions trophy)\b/i.test(s)) {
      return { score: 2, reason: "non_india_bilateral_sport" };
    }
  }
  if (hasIndia) return { score: 10, reason: "india_direct" };
  if (GLOBAL_INDIA_IMPACT_RE.test(s)) return { score: 8, reason: "global_mega_event_india_impact" };
  if (FOREIGN_DOMESTIC_RE.test(s)) return { score: 2, reason: "foreign_domestic_no_india_angle" };
  return { score: 4, reason: "no_india_angle" };
}

export function isAdOrSponsoredCopy(text) {
  const s = String(text || "").trim();
  if (!s || s.length < 12) return true;
  if (AD_SPONSORED_RE.test(s)) return true;
  if (BRAND_SLOGAN_RE.test(s)) return true;
  if (/\b#ad\b|\b#sponsored\b|\b#promoted\b/i.test(s)) return true;
  return false;
}

export function hasActualNewsSignal(text) {
  const s = String(text || "").trim();
  if (isAdOrSponsoredCopy(s)) return false;
  return NEWS_SIGNAL_RE.test(s);
}

const ACTION_CLAIM_RE =
  /\b(queued|re-?queued|dispatched|already dispatched|triggered|updated|switched|moved to github|cancelled|canceled|rejected|approved|scheduled|paused|resumed|in progress|already running|running on github|processing chal rahi hai|process ho raha hai|render chal raha hai|run ho raha hai|chal raha hai|chal rahi hai|ban raha hai|ban rahi hai|workflow dispatch ho rakha hai|dispatch ho rakha hai|dispatch ho chuka|dispatch ho gaya|ho rakha hai|queue kar diya|cancel kar diya|update kar diya|dispatch kar diya|switch kar diya|start kar diya|shuru kar diya|chala diya|bhej diya(?: hai)?|hata diya|reject kar diya)\b/i;

// Pure acknowledgments / reactions — MUST NEVER trigger ANY tool call!
const PURE_ACK_RE =
  /^(?:ok|okay|k|kk|okey|okey dokey|thik hai|theek hai|sahi hai|accha|acha|achha|hmm+|hm+|nice|great|cool|done|thanks|thank you|thx|ty|shukriya|dhanyavaad|noted|got it|👍|👌|✅|🙏|❤️|🔥)+[!.,\s]*$/iu;

// Explicit destructive intent required in the CURRENT user message before cancel/reject/pause/delete tools may run.
const DESTRUCTIVE_INTENT_RE =
  /\b(cancel|stop|ruko|rok\s*do|roko|band(?:\s+karo)?|reject|delete|hatao|hata(?:\s+do)?|kill|abort|pause|mat\s+banao)\b/i;

// Narrow explicit go-ahead regex (never includes "ok"/"okay"/"theek hai"!).
const SHORT_CONFIRM_RE = /^(hn|haan|han|ha|yes|yep|yeah|sure|kar do|kardo|kr do|krdo|go ahead|chalao|do it|confirm)[!. ]*$/i;

const GH_OVERRIDE_RE =
  /\b(github|cloud|gh\s+(?:se|pe|par)|antigravity\s+mat|laptop\s+mat|system\s+off|pc\s+off|laptop\s+off)\b/i;
const LOCAL_OVERRIDE_RE =
  /\b(local\s+(?:se|pe|par)|laptop\s+(?:se|pe|par)|antigravity\s+(?:se|pe|par)|pc\s+se)\b/i;

export function isPureAcknowledgment(text) {
  const s = String(text || "").trim();
  if (!s || s.length > 40) return false;
  return PURE_ACK_RE.test(s);
}

export function hasExplicitDestructiveIntent(text) {
  return DESTRUCTIVE_INTENT_RE.test(String(text || ""));
}

export function resolveRunnerOverride(userText = "", explicitPref = "") {
  const t = String(userText || "");
  if (GH_OVERRIDE_RE.test(t)) return "github";
  if (LOCAL_OVERRIDE_RE.test(t)) return "local";
  if (["auto", "local", "github"].includes(explicitPref)) return explicitPref;
  return "auto";
}

export function formatPromptWithReply(userText, replyTo = null) {
  const clean = String(userText || "").trim();
  const rTxt = String(replyTo?.text || "").replace(/\s+/g, " ").trim().slice(0, 500);
  if (!rTxt) return clean;
  const senderLabel = replyTo?.sender === "bot" ? "bot" : "user";
  const idTag = replyTo?.message_id ? ` (id=${replyTo.message_id})` : "";
  return `[User is replying directly to this previous ${senderLabel} message${idTag}: "${rTxt}"]\n${clean}`;
}
const VALID_NICHES = [
  "ai_tech",
  "geopolitics",
  "cricket_sports",
  "bollywood_ent",
  "finance_business",
  "breaking_disaster",
  "india_stories",
  "history_culture",
  "finance_policy",
  "crime_noir",
  "tech_ai",
  "sports_culture",
  "history_archive",
  "breaking_news",
  "india_geopolitics",
  "science_mystery",
  "history_untold",
];

// ---------------------------------------------------------------------------
// Helpers: Keys, Slug, HMAC-SHA256 Signed OAuth State
// ---------------------------------------------------------------------------
function getGeminiKeys(env) {
  const raw = [env.GEMINI_API_KEY, env.GEMINI_API_KEYS, env.GEMINI_API_KEY_2, env.GEMINI_API_KEY_3]
    .filter(Boolean)
    .join(",");
  const seen = new Set();
  const out = [];
  for (const tok of raw.split(/[\s,;]+/)) {
    const k = tok.trim().replace(/^["']|["']$/g, "");
    if (k.length >= 16 && !seen.has(k)) {
      seen.add(k);
      out.push(k);
    }
  }
  return out;
}

export function slugifyTopic(text) {
  return String(text || "")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "")
    .slice(0, 64) || "untitled";
}

const ROTATION_BUCKETS = [
  "ai_tech",
  "geopolitics",
  "cricket_sports",
  "bollywood_ent",
  "finance_business",
  "breaking_disaster",
  "india_stories",
  "history_culture",
];

export function canonicalNicheBucket(niche) {
  const n = String(niche || "").trim().toLowerCase();
  if (["finance_policy", "finance_business", "economy", "markets", "business"].includes(n)) return "finance_business";
  if (["cricket_sports", "sports_culture", "sports", "cricket"].includes(n)) return "cricket_sports";
  if (["bollywood_ent", "bollywood", "entertainment", "cinema", "movies"].includes(n)) return "bollywood_ent";
  if (["india_geopolitics", "geopolitics", "diplomacy", "defense_security", "defense"].includes(n)) return "geopolitics";
  if (["ai_tech", "tech_ai", "space_science", "science_mystery", "tech", "ai", "science"].includes(n)) return "ai_tech";
  if (["history_culture", "history_archive", "history_untold", "history", "culture"].includes(n)) return "history_culture";
  if (["india_stories", "health_medical", "society", "human_interest"].includes(n)) return "india_stories";
  return "breaking_disaster";
}

export function pickDiverseTrendCandidate(pool, recentNiches = []) {
  if (!Array.isArray(pool) || pool.length === 0) return null;
  const rec = recentNiches.slice(0, 2).map(canonicalNicheBucket);
  if (rec.length === 0) return pool[0];
  const sameTwice = rec.length >= 2 && rec[0] === rec[1];
  const scored = pool.map((cand, idx) => {
    const bkt = canonicalNicheBucket(cand.niche);
    const base = Number(cand.score ?? (pool.length - idx));
    let delta = 0;
    if (sameTwice && bkt === rec[0]) delta = -9;
    else if (bkt === rec[0]) delta = -5.5;
    else if (rec.length >= 2 && bkt === rec[1]) delta = -3;
    else if (ROTATION_BUCKETS.includes(bkt)) delta = 2;
    return { ...cand, niche_bucket: bkt, rotation_score: base + delta };
  });
  scored.sort((a, b) => b.rotation_score - a.rotation_score);
  return scored[0];
}

function detectNicheHeuristic(text) {
  const t = String(text || "").toLowerCase();
  if (/\b(isro|nasa|gaganyaan|chandrayaan|space|rocket|orbit|quantum|science|mars|satellite)\b/.test(t)) return "ai_tech";
  if (/\b(ai|llm|openai|gemini|chip|semiconductor|gpu|nvidia|apple|tech|cyber|software|robot)\b/.test(t)) return "tech_ai";
  if (/\b(rbi|sebi|upi|repo|emi|gdp|nifty|sensex|stock|rupee|finance|bank|tax|economy|startup|tariff|trade)\b/.test(t)) return "finance_policy";
  if (/\b(cricket|ipl|bcci|kohli|rohit|bumrah|icc|t20|odi|football|olympic|sports)\b/.test(t)) return "sports_culture";
  if (/\b(history|ancient|empire|mughal|maurya|harappa|war|fort|archive|19\d\d)\b/.test(t)) return "history_archive";
  if (/\b(scam|fraud|arrest|police|cbi|ed|court|murder|crime|fir|probe|case)\b/.test(t)) return "crime_noir";
  return "breaking_news";
}

function b64uEncode(bytes) {
  let bin = "";
  for (const b of bytes) bin += String.fromCharCode(b);
  return btoa(bin).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}

function b64uDecode(str) {
  const pad = "=".repeat((4 - (str.length % 4)) % 4);
  const bin = atob(str.replace(/-/g, "+").replace(/_/g, "/") + pad);
  const out = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
  return out;
}

async function hmacSignHex(secret, payload) {
  const enc = new TextEncoder();
  const key = await crypto.subtle.importKey(
    "raw",
    enc.encode(secret),
    { name: "HMAC", hash: "SHA-256" },
    false,
    ["sign"]
  );
  const sig = await crypto.subtle.sign("HMAC", key, enc.encode(payload));
  return b64uEncode(new Uint8Array(sig));
}

function getStateSecret(env) {
  return String(
    env.OAUTH_STATE_SECRET ||
      env.STUDIO_PIN ||
      env.SUPABASE_SERVICE_ROLE_KEY ||
      env.TELEGRAM_BOT_TOKEN ||
      ""
  ).trim();
}

export async function createSignedOAuthState(env, payloadObj) {
  const secret = getStateSecret(env);
  const data = { ...payloadObj, ts: Date.now(), nonce: Math.random().toString(36).slice(2, 10) };
  const payloadB64 = b64uEncode(new TextEncoder().encode(JSON.stringify(data)));
  if (!secret) return `${payloadB64}.unsigned`;
  const sig = await hmacSignHex(secret, payloadB64);
  return `${payloadB64}.${sig}`;
}

export async function verifySignedOAuthState(env, stateStr, maxAgeMs = 20 * 60 * 1000) {
  const parts = String(stateStr || "").split(".");
  if (parts.length !== 2) return { ok: false, error: "malformed_state" };
  const [payloadB64, sig] = parts;
  const secret = getStateSecret(env);
  if (secret) {
    const expected = await hmacSignHex(secret, payloadB64);
    if (sig !== expected) return { ok: false, error: "invalid_state_signature" };
  }
  try {
    const obj = JSON.parse(new TextDecoder().decode(b64uDecode(payloadB64)));
    if (!obj || typeof obj !== "object") return { ok: false, error: "invalid_state_payload" };
    if (obj.ts && Date.now() - Number(obj.ts) > maxAgeMs) return { ok: false, error: "state_expired" };
    return { ok: true, data: obj };
  } catch {
    return { ok: false, error: "state_decode_error" };
  }
}

function getSiteOrigin(env, origin = "") {
  const clean = String(origin || env.PUBLIC_SITE_URL || "https://shorts-empire-studio.pages.dev").trim().replace(/\/+$/, "");
  return clean.startsWith("http") ? clean : `https://${clean}`;
}

// ---------------------------------------------------------------------------
// Supabase Chat Memory & Settings Helpers
// ---------------------------------------------------------------------------
async function loadChatHistory(env, limit = 35, sbRestFn = sbRest) {
  const res = await sbRestFn(env, `chat_history?select=source,role,content,created_at&order=created_at.desc&limit=${limit}`);
  if (!res.ok || !Array.isArray(res.data)) return [];
  return [...res.data].reverse();
}

export async function appendChatHistory(env, source, role, content, sbRestFn = sbRest) {
  const src = source === "telegram" ? "telegram" : "web_ui";
  const rl = ["user", "assistant", "tool"].includes(role) ? role : "assistant";
  const safe = sanitizeSecretText(String(content || "")).slice(0, 1800);
  if (!safe.trim()) return;
  await sbRestFn(env, "chat_history", {
    method: "POST",
    body: { source: src, role: rl, content: safe },
  }).catch(() => {});
}

export function sanitizeSecretText(raw) {
  return String(raw || "")
    .replace(/AIza[0-9A-Za-z_-]{16,}/g, "[REDACTED_KEY]")
    .replace(/ghp_[0-9A-Za-z]{16,}/g, "[REDACTED_TOKEN]")
    .replace(/github_pat_[0-9A-Za-z_]{16,}/g, "[REDACTED_TOKEN]")
    .replace(/sk-[0-9A-Za-z_-]{16,}/g, "[REDACTED_KEY]")
    .replace(/eyJ[0-9A-Za-z_-]{25,}\.[0-9A-Za-z_-]{15,}\.[0-9A-Za-z_-]{10,}/g, "[REDACTED_JWT]")
    .replace(/Bearer\s+[0-9A-Za-z_.-]{16,}/gi, "Bearer [REDACTED]");
}

export function sanitizeForLog(value) {
  try {
    if (value == null) return "";
    if (typeof value === "string") return sanitizeSecretText(value).slice(0, 900);
    const cleaned = JSON.stringify(value, (k, v) => {
      if (/(token|secret|password|api_?key|authorization|csrf)/i.test(k)) return "[REDACTED]";
      return typeof v === "string" ? sanitizeSecretText(v) : v;
    });
    return sanitizeSecretText(cleaned).slice(0, 900);
  } catch {
    return "[unserializable]";
  }
}

export function normalizeTelegramPayload(out) {
  if (!out) return { text: "Done.", reply_markup: null };
  if (typeof out === "string") {
    const trimmed = out.trim();
    if (trimmed.startsWith("{") && trimmed.endsWith("}")) {
      try {
        const parsed = JSON.parse(trimmed);
        if (parsed && typeof parsed === "object" && (parsed.text || parsed.summary || parsed.reply_markup)) {
          return {
            text: String(parsed.text || parsed.summary || "Done."),
            reply_markup: parsed.reply_markup && typeof parsed.reply_markup === "object" ? parsed.reply_markup : null,
          };
        }
      } catch {}
    }
    return { text: out, reply_markup: null };
  }
  if (typeof out === "object") {
    return {
      text: String(out.reply || out.text || out.summary || "Done."),
      reply_markup: out.reply_markup && typeof out.reply_markup === "object" ? out.reply_markup : null,
    };
  }
  return { text: String(out), reply_markup: null };
}

export function isEvergreenReadyRow(row) {
  const seo = row?.seo_json && typeof row.seo_json === "object" ? row.seo_json : {};
  const ei = String(row?.edit_instructions || "").toUpperCase();
  const isBank = Boolean(seo.is_evergreen_bank) || ei.includes("[EVERGREEN_BANK]");
  const st = String(row?.status || "").toLowerCase();
  return isBank && seo.bank_ready !== false && !["rejected", "failed"].includes(st);
}

export async function buildEvergreenBankPayload(env, offset = 0, restFn = sbRest, pageSize = 15) {
  const safeOff = Math.max(0, Number(offset) || 0);
  const safePg = Math.max(1, Math.min(25, Number(pageSize) || 15));
  const [bRes, capRes] = await Promise.all([
    restFn(env, "episode_queue?status=in.(pending,claimed_local,claimed_gh,awaiting_approval,approved,scheduled)&select=id,status,topic,niche,seo_json,edit_instructions,compliance_status,job_id&order=id.desc&limit=200"),
    restFn(env, "system_settings?key=eq.evergreen_bank_cap&select=value_json&limit=1"),
  ]);
  const cap = Number(capRes.ok && capRes.data?.[0]?.value_json) || 30;
  const allRows = bRes.ok && Array.isArray(bRes.data) ? bRes.data : [];
  const bankRows = allRows.filter((r) => {
    const seo = r?.seo_json && typeof r.seo_json === "object" ? r.seo_json : {};
    const ei = String(r?.edit_instructions || "").toUpperCase();
    return Boolean(seo.is_evergreen_bank) || ei.includes("[EVERGREEN_BANK]");
  });
  const ready = bankRows.filter((r) => isEvergreenReadyRow(r) && r.status === "awaiting_approval");
  const heldCount = bankRows.filter((r) => r?.seo_json?.bank_ready === false).length;
  const backed = ready.filter((r) => Boolean(r?.seo_json?.vault_video_msg_id || r?.seo_json?.vault_video_file_id));
  const slice = ready.slice(safeOff, safeOff + safePg);
  const lines = [
    `🏦 Evergreen Bank: ${ready.length}/${cap} ready (${backed.length} Vault-backed${heldCount ? `, ${heldCount} held excluded` : ""})`,
  ];
  if (!ready.length) {
    lines.push("", "(Ready bank abhi khaali hai — AC + idle par auto-fill hoga.)");
  } else {
    lines.push(`Showing ${safeOff + 1}–${safeOff + slice.length} of ${ready.length}:`, "");
    for (const r of slice) {
      const seo = r?.seo_json && typeof r.seo_json === "object" ? r.seo_json : {};
      const vMark = seo.vault_video_msg_id || seo.vault_video_file_id ? "Vault✅" : "Local";
      lines.push(`• #${r.id} [${vMark} · ${r.compliance_status || "QA"}] ${String(r.topic || "").slice(0, 56)}`);
    }
  }
  const kbRows = [];
  if (slice.length) {
    const sendIds = slice.slice(0, 15).map((r) => r.id).join(",");
    kbRows.push([{ text: `🎬 Send Videos (${Math.min(5, slice.length)})`, callback_data: `v16_vnext:0:${sendIds}`.slice(0, 64) }]);
  }
  if (safeOff + safePg < ready.length) {
    kbRows.push([{ text: `➡️ Show More (${ready.length - (safeOff + safePg)} left)`, callback_data: `v16_bnext:${safeOff + safePg}` }]);
  }
  return {
    ok: true,
    total_ready: ready.length,
    held_excluded: heldCount,
    offset: safeOff,
    items: slice,
    text: lines.join("\n"),
    reply_markup: kbRows.length ? { inline_keyboard: kbRows } : null,
  };
}

const SETTING_SHORT_KEY = {
  daily_post_cap: "dc",
  evergreen_daily_render_cap: "ec",
  max_heavy_3d_per_day: "hc",
  render_policy: "rp",
  approval_mode: "am",
};
const SHORT_TO_SETTING_KEY = {
  dc: "daily_post_cap",
  ec: "evergreen_daily_render_cap",
  hc: "max_heavy_3d_per_day",
  rp: "render_policy",
  am: "approval_mode",
};
const SHORT_TO_VAL = {
  lo: "local_only_default",
  ha: "hybrid_auto",
  af: "approve_first",
  at: "approve_with_timeout",
  ap: "auto_publish",
};
const VAL_TO_SHORT = {
  local_only_default: "lo",
  hybrid_auto: "ha",
  approve_first: "af",
  approve_with_timeout: "at",
  auto_publish: "ap",
};
const V16_SETTING_ALLOWLIST = new Set([
  "daily_post_cap",
  "evergreen_daily_render_cap",
  "max_heavy_3d_per_day",
  "render_policy",
  "approval_mode",
]);

function buildV16ConfirmCard(actionKey, promptLine) {
  return {
    ok: true,
    confirm_required: true,
    action_key: actionKey,
    summary: promptLine,
    reply_markup: {
      inline_keyboard: [[
        { text: "✅ Haan, kar do", callback_data: `v16_ok:${actionKey}`.slice(0, 64) },
        { text: "❌ Cancel", callback_data: `v16_no:${actionKey}`.slice(0, 64) },
      ]],
    },
  };
}

export function decodeV16ConfirmCallback(data) {
  const parts = String(data || "").split(":");
  if (parts[0] !== "v16_ok" && parts[0] !== "v16_no") return null;
  const kind = parts[0] === "v16_ok" ? "confirm" : "cancel";
  const op = parts[1] || "";
  if (op === "pn") return { kind, tool: "manage_job", args: { action: "post_now", queue_id: Number(parts[2] || 0), confirmed: true } };
  if (op === "cn") return { kind, tool: "manage_job", args: { action: "cancel", queue_id: Number(parts[2] || 0), confirmed: true } };
  if (op === "ap") return { kind, tool: "manage_job", args: { action: "approve", queue_id: Number(parts[2] || 0), confirmed: true } };
  if (op === "rt") return { kind, tool: "manage_job", args: { action: "retry", queue_id: Number(parts[2] || 0), confirmed: true } };
  if (op === "mt") return { kind, tool: "manage_job", args: { action: "move_to_tomorrow", queue_id: Number(parts[2] || 0), confirmed: true } };
  if (op === "rs") {
    const ds = String(parts[3] || "");
    const ts = String(parts[4] || "1930");
    const ist = /^\d{8}$/.test(ds) && /^\d{4}$/.test(ts)
      ? `${ds.slice(0, 4)}-${ds.slice(4, 6)}-${ds.slice(6, 8)} ${ts.slice(0, 2)}:${ts.slice(2, 4)}`
      : "";
    return { kind, tool: "manage_job", args: { action: "reschedule", queue_id: Number(parts[2] || 0), scheduled_for_ist: ist, confirmed: true } };
  }
  if (op === "pa") return { kind, tool: "manage_system", args: { action: "pause", confirmed: true } };
  if (op === "rm") return { kind, tool: "manage_system", args: { action: "resume", confirmed: true } };
  if (op === "tp") return { kind, tool: "manage_system", args: { action: "trigger_publish_due", confirmed: true } };
  if (op === "st") {
    const fullKey = SHORT_TO_SETTING_KEY[parts[2]] || parts[2];
    const fullVal = SHORT_TO_VAL[parts[3]] || parts[3];
    return { kind, tool: "manage_system", args: { action: "update_setting", key: fullKey, value: fullVal, confirmed: true } };
  }
  if (op === "qt") {
    return { kind, tool: "queue_pending_reply", args: { token: String(parts[2] || ""), runner: parts[3] === "gh" ? "github" : "local" } };
  }
  return null;
}

export async function executeSendVideoBatch({ env, tgToken, chatId, queueIds, offset = 0, restFn = sbRest, fetchFn = fetch }) {
  const rawList = Array.isArray(queueIds)
    ? queueIds
    : String(queueIds || "").split(/[\s,]+/).filter(Boolean);
  const allIds = [...new Set(rawList.map((x) => Number(x)).filter((n) => Number.isFinite(n) && n > 0))];
  if (!allIds.length) {
    return { ok: false, summary: "Kaunsa video bhejun? Koi valid queue_id nahi mila." };
  }
  const safeOff = Math.max(0, Number(offset) || 0);
  const batchIds = allIds.slice(safeOff, safeOff + 5);
  const remaining = Math.max(0, allIds.length - (safeOff + batchIds.length));
  const vaultChatId = String(env.TELEGRAM_VAULT_CHANNEL_ID || "").trim();

  const [eqR, pvR] = await Promise.all([
    restFn(env, `episode_queue?id=in.(${batchIds.join(",")})&select=id,job_id,topic,status,seo_json`),
    restFn(env, `published_videos?queue_id=in.(${batchIds.join(",")})&select=queue_id,platform,url`),
  ]);
  const eqRows = eqR.ok && Array.isArray(eqR.data) ? eqR.data : [];
  const pvRows = pvR.ok && Array.isArray(pvR.data) ? pvR.data : [];
  const pvMap = new Map();
  for (const p of pvRows) {
    const qk = Number(p.queue_id || 0);
    if (qk && p.url) {
      if (!pvMap.has(qk)) pvMap.set(qk, []);
      pvMap.get(qk).push(`${p.platform || "YT"}: ${p.url}`);
    }
  }

  let copiedCount = 0;
  const notes = [];
  for (const qid of batchIds) {
    const row = eqRows.find((r) => Number(r.id) === qid);
    if (!row) {
      notes.push(`• #${qid}: row nahi mila.`);
      continue;
    }
    const seo = row?.seo_json && typeof row.seo_json === "object" ? row.seo_json : {};
    const vMsgId = Number(seo.vault_video_msg_id || 0);
    if (vaultChatId && vMsgId > 0 && tgToken && chatId) {
      try {
        const cr = await fetchFn(`https://api.telegram.org/bot${tgToken}/copyMessage`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            chat_id: chatId,
            from_chat_id: vaultChatId,
            message_id: vMsgId,
          }),
        });
        const cd = await cr.json().catch(() => ({ ok: false }));
        if (cd?.ok) {
          copiedCount += 1;
          notes.push(`• #${qid}: Vault se bhej diya ✅`);
          continue;
        }
      } catch {}
    }
    const links = pvMap.get(qid) || [];
    const localPath = row.job_id ? `boardroom_output\\${row.job_id}` : "(no local job_id)";
    notes.push(`• #${qid} (${String(row.topic || "").slice(0, 48)}): Vault msg_id missing.\n  Local: ${localPath}${links.length ? `\n  Link: ${links.join(" | ")}` : ""}`);
  }

  const nextMarkup = remaining > 0
    ? {
        inline_keyboard: [[{
          text: `➡️ Send Next (${Math.min(5, remaining)} of ${remaining} left)`,
          callback_data: `v16_vnext:${safeOff + batchIds.length}:${allIds.join(",")}`.slice(0, 64),
        }]],
      }
    : null;
  const header = `🎬 Videos batch ${safeOff + 1}–${safeOff + batchIds.length} of ${allIds.length} (Vault copied: ${copiedCount}):`;
  return {
    ok: true,
    copied_count: copiedCount,
    remaining,
    batch_ids: batchIds,
    summary: [header, ...notes].join("\n"),
    reply_markup: nextMarkup,
  };
}

export async function executeV16ConfirmCallback({ env, data, tgToken = "", chatId = "", sbRestFn = null, fetchFn = fetch }) {
  const dec = decodeV16ConfirmCallback(data);
  if (!dec) return { ok: false, summary: "Invalid confirmation button." };
  if (dec.kind === "cancel") return { ok: true, cancelled: true, summary: "Theek hai bhai, cancel kar diya." };
  const rest = sbRestFn || sbRest;
  const cbCtx = {
    env,
    source: "telegram",
    tgToken,
    chatId,
    sbRestFn: rest,
    fetchFn,
    explicitDestructiveConfirmed: true,
    explicitApproveConfirmed: true,
    autoPublishConfirmed: true,
  };
  if (dec.tool === "queue_pending_reply") {
    const store = await getSystemSetting(env, "tg_pending_reply_actions", {}, rest);
    const rec = store && typeof store === "object" ? store[dec.args.token] : null;
    if (!rec?.topic) return { ok: false, summary: "Yeh pending alert expire ho gaya — topic dobara bhej do bhai." };
    return executeBrainTool("create_or_edit_video", {
      job_type: "create",
      topic: rec.topic,
      niche: rec.niche || "breaking_news",
      runner_preference: dec.args.runner,
      bypass_india_gate: true,
    }, cbCtx);
  }
  return executeBrainTool(dec.tool, dec.args, cbCtx);
}

export async function acknowledgePrivateYtAlarm({ env, queueId, sbRestFn = sbRest }) {
  const qid = Number(queueId || 0);
  if (!qid) return { ok: false, summary: "Valid queue_id nahi mila." };
  const r = await sbRestFn(env, `episode_queue?id=eq.${qid}&select=id,topic,seo_json&limit=1`);
  const row = r.ok && Array.isArray(r.data) && r.data[0] ? r.data[0] : null;
  if (!row) return { ok: false, summary: `Queue #${qid} nahi mila.` };
  const seo = row.seo_json && typeof row.seo_json === "object" ? { ...row.seo_json } : {};
  seo.private_call_alarm_acked = true;
  seo.private_call_alarm_acked_at_utc = new Date().toISOString();
  const upd = await sbRestFn(env, `episode_queue?id=eq.${qid}`, {
    method: "PATCH",
    body: { seo_json: seo },
  });
  if (!upd.ok) return { ok: false, summary: `Ack save nahi hua (#${qid}): ${upd.error || "unknown"}` };
  return { ok: true, queue_id: qid, seo_json: seo, summary: `✅ Queue #${qid} private-YT alarm stopped (seen/public acknowledged). Ab dobara call nahi aayegi.` };
}

async function getSystemSetting(env, key, fallback, sbRestFn = sbRest) {
  const r = await sbRestFn(env, `system_settings?key=eq.${encodeURIComponent(key)}&select=value_json&limit=1`);
  if (r.ok && Array.isArray(r.data) && r.data[0]) return r.data[0].value_json;
  return fallback;
}

export async function getRenderPolicy(env, sbRestFn = sbRest) {
  const val = String(await getSystemSetting(env, "render_policy", "local_only_default", sbRestFn) || "local_only_default").trim().toLowerCase();
  return val === "hybrid_auto" ? "hybrid_auto" : "local_only_default";
}

async function setSystemSetting(env, key, value) {
  return sbRest(env, "system_settings?on_conflict=key", {
    method: "POST",
    prefer: "resolution=merge-duplicates,return=representation",
    body: { key, value_json: value, updated_at: new Date().toISOString() },
  });
}

export async function getLocalWorkerStatus(env, maxAgeSeconds = WORKER_ONLINE_MAX_AGE_SEC, sbRestFn = sbRest) {
  const r = await sbRestFn(env, "system_settings?key=eq.local_worker_heartbeat&select=value_json&limit=1");
  const hb = r.ok && Array.isArray(r.data) && r.data[0] ? r.data[0].value_json : null;
  const awake = isWithinAwakeWindowIst(env);
  if (!hb || typeof hb !== "object" || !hb.last_seen_at_utc) {
    return { online: false, hibernating: !awake.active, awake_window_active: awake.active, next_awake_ist: awake.nextLabel, reason: "no_heartbeat", age_sec: null, antigravity_ready: false, host: "", last_seen_at_utc: "" };
  }
  const ts = Date.parse(String(hb.last_seen_at_utc));
  if (!Number.isFinite(ts)) {
    return { online: false, hibernating: !awake.active, awake_window_active: awake.active, next_awake_ist: awake.nextLabel, reason: "invalid_timestamp", age_sec: null, antigravity_ready: false, host: String(hb.host || ""), last_seen_at_utc: String(hb.last_seen_at_utc || "") };
  }
  const ageSec = (Date.now() - ts) / 1000;
  const agReady = hb.antigravity_ready === true;
  const fresh = ageSec >= -30 && ageSec <= maxAgeSeconds;
  const online = fresh && agReady;
  return {
    online,
    hibernating: !online && !awake.active,
    awake_window_active: awake.active,
    next_awake_ist: awake.nextLabel,
    reason: online ? "online" : !fresh ? "stale_heartbeat" : "antigravity_not_ready",
    age_sec: Math.round(ageSec),
    antigravity_ready: agReady,
    host: String(hb.host || ""),
    last_seen_at_utc: String(hb.last_seen_at_utc),
  };
}

async function dispatchHybridWorkflow(env, { topic = "", niche = "breaking_news", forceRun = true, queueId = "" }) {
  const gh = getGhConfig(env);
  if (!gh.configured) return { ok: false, error: "GITHUB_PAT / GH_TOKEN missing in Cloudflare env" };
  const inputs = {
    topic: String(topic || "").slice(0, 200),
    niche: String(niche || "breaking_news"),
    force_run: Boolean(forceRun),
  };
  if (queueId) inputs.queue_id = String(queueId);
  return ghFetch(env, `/repos/${gh.repo}/actions/workflows/${HYBRID_WORKFLOW}/dispatches`, {
    method: "POST",
    body: { ref: "main", inputs },
  });
}

async function dispatchWatchlistScan(env, { mode = "watchlist", inspectUrl = "" } = {}) {
  const gh = getGhConfig(env);
  if (!gh.configured) return { ok: false, error: "GITHUB_PAT / GH_TOKEN missing in Cloudflare env" };
  return ghFetch(env, `/repos/${gh.repo}/actions/workflows/${WATCHLIST_WORKFLOW}/dispatches`, {
    method: "POST",
    body: {
      ref: "main",
      inputs: {
        mode: String(mode || "watchlist"),
        inspect_url: String(inspectUrl || "").slice(0, 400),
      },
    },
  });
}

// [PATCH] Smart IST Scheduler (peak windows + analytics boost + jitter + daily cap)
const _IST_OFFSET_MS = 330 * 60 * 1000;
function _istParts(msUtc) {
  const d = new Date(msUtc + _IST_OFFSET_MS);
  const pad = (n) => String(n).padStart(2, "0");
  return {
    y: d.getUTCFullYear(),
    m: d.getUTCMonth() + 1,
    d: d.getUTCDate(),
    dow: d.getUTCDay(), // 0=Sun, 6=Sat
    hh: d.getUTCHours(),
    mm: d.getUTCMinutes(),
    dateKey: `${d.getUTCFullYear()}-${pad(d.getUTCMonth() + 1)}-${pad(d.getUTCDate())}`,
    label: `${d.getUTCFullYear()}-${pad(d.getUTCMonth() + 1)}-${pad(d.getUTCDate())} ${pad(d.getUTCHours())}:${pad(d.getUTCMinutes())} IST`,
  };
}
function _istToUtcMs(y, m, d, hh, mm) {
  return Date.UTC(y, m - 1, d, hh, mm, 0) - _IST_OFFSET_MS;
}

const _MONTH_MAP = {
  jan: 1, january: 1, feb: 2, february: 2, mar: 3, march: 3,
  apr: 4, april: 4, may: 5, jun: 6, june: 6, jul: 7, july: 7,
  aug: 8, august: 8, sep: 9, sept: 9, september: 9, oct: 10, october: 10,
  nov: 11, november: 11, dec: 12, december: 12,
};

export function buildScheduledCardMarkup(queueId) {
  const qid = Number(queueId) || 0;
  return {
    inline_keyboard: [
      [
        { text: "📅 Reschedule", callback_data: `eq_resched_menu:${qid}` },
        { text: "⚡ Post Now", callback_data: `eq_post_now:${qid}` },
      ],
      [
        { text: "⏸️ Unapprove (Hold)", callback_data: `eq_unapprove:${qid}` },
      ],
    ],
  };
}

export function buildRescheduleMenuPayload(queueId, nowMs = Date.now()) {
  const qid = Number(queueId) || 0;
  const pad = (n) => String(n).padStart(2, "0");
  const fmtKey = (offsetDays) => {
    const p = _istParts(nowMs + offsetDays * 86400000);
    return { compact: `${p.y}${pad(p.m)}${pad(p.d)}`, pretty: `${pad(p.d)}/${pad(p.m)}` };
  };
  const d0 = fmtKey(0);
  const d1 = fmtKey(1);
  const d2 = fmtKey(2);
  return {
    text: `📅 Queue #${qid} — Kab schedule karna hai?\n(Button tap karo ya custom date/time reply karo jaise: "30 Dec 7:30 pm" ya "2026-12-31 19:00")`,
    reply_markup: {
      inline_keyboard: [
        [
          { text: `Today (${d0.pretty})`, callback_data: `eq_rset:${qid}:${d0.compact}:1930` },
          { text: `Tomorrow (${d1.pretty})`, callback_data: `eq_rset:${qid}:${d1.compact}:1930` },
          { text: `+2 Days (${d2.pretty})`, callback_data: `eq_rset:${qid}:${d2.compact}:1930` },
        ],
        [
          { text: "✍️ Custom Date/Time", callback_data: `eq_rcustom:${qid}` },
          { text: "❌ Cancel", callback_data: `eq_rcan:${qid}` },
        ],
      ],
    },
  };
}

export function parseScheduleDateIst(text, nowMs = Date.now()) {
  const raw = String(text || "").trim();
  if (!raw) return { ok: false };
  const low = raw.toLowerCase();
  const base = _istParts(nowMs);
  const pad = (n) => String(n).padStart(2, "0");
  let y = 0, m = 0, d = 0;

  const isoM = low.match(/\b(20\d{2})-(\d{1,2})-(\d{1,2})\b/);
  if (isoM) {
    y = Number(isoM[1]); m = Number(isoM[2]); d = Number(isoM[3]);
  } else {
    const dm1 = low.match(/\b(\d{1,2})(?:st|nd|rd|th)?\s+(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:t|tember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)(?:\s+(20\d{2}))?\b/);
    const dm2 = low.match(/\b(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:t|tember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\s+(\d{1,2})(?:st|nd|rd|th)?(?:,?\s+(20\d{2}))?\b/);
    if (dm1) {
      d = Number(dm1[1]); m = _MONTH_MAP[dm1[2]]; y = dm1[3] ? Number(dm1[3]) : base.y;
    } else if (dm2) {
      m = _MONTH_MAP[dm2[1]]; d = Number(dm2[2]); y = dm2[3] ? Number(dm2[3]) : base.y;
    } else if (/\b(?:parso|day\s+after\s+tomorrow)\b/.test(low)) {
      const p = _istParts(nowMs + 2 * 86400000); y = p.y; m = p.m; d = p.d;
    } else if (/\b(?:tomorrow|kal)\b/.test(low)) {
      const p = _istParts(nowMs + 86400000); y = p.y; m = p.m; d = p.d;
    } else if (/\b(?:today|aaj)\b/.test(low)) {
      y = base.y; m = base.m; d = base.d;
    }
  }
  if (!(y && m >= 1 && m <= 12 && d >= 1 && d <= 31)) return { ok: false };
  // If explicit day/month without year is > 1 day in the past, roll to next year
  if (!isoM && !/\b20\d{2}\b/.test(low)) {
    const testUtc = _istToUtcMs(y, m, d, 23, 59);
    if (testUtc < nowMs - 86400000) y += 1;
  }

  let hh = 19, mm = 30, hasExplicitTime = false;
  const t12 = low.match(/\b(\d{1,2})(?::(\d{2}))?\s*(am|pm)\b/);
  const t24 = low.match(/\b([01]?\d|2[0-3]):([0-5]\d)\b/);
  if (t12) {
    let h = Number(t12[1]);
    const min = Number(t12[2] || 0);
    if (t12[3] === "pm" && h < 12) h += 12;
    if (t12[3] === "am" && h === 12) h = 0;
    if (h >= 0 && h <= 23 && min >= 0 && min <= 59) { hh = h; mm = min; hasExplicitTime = true; }
  } else if (t24) {
    hh = Number(t24[1]); mm = Number(t24[2]); hasExplicitTime = true;
  } else if (/\b(?:morning|subah)\b/.test(low)) {
    hh = 8; mm = 30; hasExplicitTime = true;
  } else if (/\b(?:afternoon|dopahar)\b/.test(low)) {
    hh = 13; mm = 30; hasExplicitTime = true;
  } else if (/\b(?:evening|shaam|sham)\b/.test(low)) {
    hh = 19; mm = 30; hasExplicitTime = true;
  } else if (/\b(?:night|raat)\b/.test(low)) {
    hh = 21; mm = 15; hasExplicitTime = true;
  }
  const msUtc = _istToUtcMs(y, m, d, hh, mm);
  const dateKey = `${y}-${pad(m)}-${pad(d)}`;
  return {
    ok: true,
    y, m, d, hh, mm,
    dateKey,
    compactDate: `${y}${pad(m)}${pad(d)}`,
    compactTime: `${pad(hh)}${pad(mm)}`,
    hasExplicitTime,
    iso: new Date(msUtc).toISOString(),
    istLabel: `${dateKey} ${pad(hh)}:${pad(mm)} IST`,
  };
}

export function extractTargetQueueId(text = "", replyTo = null, candidateRows = []) {
  const s = String(text || "");
  const mText = s.match(/(?:queue\s*#|#)(\d{1,6})\b/i);
  if (mText) return Number(mText[1]);
  const rTxt = String(replyTo?.text || "");
  const mReply = rTxt.match(/(?:queue\s*#|#)(\d{1,6})\b/i);
  if (mReply) return Number(mReply[1]);
  const rMid = Number(replyTo?.message_id || 0);
  if (rMid > 0 && Array.isArray(candidateRows)) {
    for (const row of candidateRows) {
      const seo = row?.seo_json && typeof row.seo_json === "object" ? row.seo_json : {};
      if (Number(seo.tg_review_msg_id || 0) === rMid || Number(seo.tg_video_msg_id || 0) === rMid || Number(seo.tg_sched_msg_id || 0) === rMid) {
        return Number(row.id);
      }
    }
  }
  return 0;
}

export async function getDailyPostCap(env, rest) {
  let dailyCap = 2;
  try {
    const capR = await rest(env, "system_settings?key=eq.daily_post_cap&select=value_json&limit=1");
    const rawCap = capR.ok && Array.isArray(capR.data) && capR.data[0] != null ? capR.data[0].value_json : null;
    if (typeof rawCap === "string" && rawCap.trim().toLowerCase() === "auto") {
      return 6;
    }
    const n = Number(rawCap);
    if (Number.isFinite(n) && n >= 1 && n <= 10) dailyCap = Math.floor(n);
  } catch {}
  return dailyCap;
}

export async function checkDateCapAndConflicts(env, rest, dateKey, excludeQid = 0) {
  const dailyCap = await getDailyPostCap(env, rest);
  const [eqR, pvR] = await Promise.all([
    rest(env, "episode_queue?status=in.(scheduled,approved,published)&select=id,topic,status,scheduled_for,completed_at,created_at&order=scheduled_for.asc&limit=80"),
    rest(env, "published_videos?select=queue_id,title,published_at&limit=50"),
  ]);
  const seen = new Map();
  const addOcc = (id, topic, status, msUtc, iso) => {
    if (!Number.isFinite(msUtc)) return;
    if (excludeQid && Number(id) === Number(excludeQid)) return;
    const p = _istParts(msUtc);
    if (p.dateKey !== dateKey) return;
    const k = String(id);
    if (!seen.has(k)) {
      const pad = (n) => String(n).padStart(2, "0");
      seen.set(k, {
        id: Number(id),
        topic: String(topic || `Queue #${id}`).slice(0, 60),
        status: String(status || ""),
        istTime: `${pad(p.hh)}:${pad(p.mm)} IST`,
        iso: iso || new Date(msUtc).toISOString(),
        msUtc,
      });
    }
  };
  if (eqR.ok && Array.isArray(eqR.data)) {
    for (const r of eqR.data) {
      const ref = r.status === "scheduled" ? r.scheduled_for : (r.completed_at || r.scheduled_for || r.created_at);
      addOcc(r.id, r.topic, r.status, ref ? Date.parse(ref) : NaN, ref);
    }
  }
  if (pvR.ok && Array.isArray(pvR.data)) {
    for (const v of pvR.data) {
      if (!v.queue_id) continue;
      addOcc(v.queue_id, v.title, "published", v.published_at ? Date.parse(v.published_at) : NaN, v.published_at);
    }
  }
  const occupied = [...seen.values()].sort((a, b) => a.msUtc - b.msUtc);
  return { dateKey, dailyCap, occupiedJobs: occupied, isFull: occupied.length >= dailyCap };
}

export async function findNextFreeDateIst(env, rest, startDateKey, excludeQid = 0, hh = 19, mm = 30) {
  const pad = (n) => String(n).padStart(2, "0");
  const [sy, sm, sd] = String(startDateKey || "").split("-").map(Number);
  const startUtc = (sy && sm && sd) ? _istToUtcMs(sy, sm, sd, hh, mm) : Date.now();
  for (let off = 1; off <= 14; off++) {
    const p = _istParts(startUtc + off * 86400000);
    const chk = await checkDateCapAndConflicts(env, rest, p.dateKey, excludeQid);
    if (!chk.isFull) {
      const candMs = _istToUtcMs(p.y, p.m, p.d, hh, mm);
      return {
        dateKey: p.dateKey,
        compactDate: `${p.y}${pad(p.m)}${pad(p.d)}`,
        compactTime: `${pad(hh)}${pad(mm)}`,
        iso: new Date(candMs).toISOString(),
        istLabel: `${p.dateKey} ${pad(hh)}:${pad(mm)} IST`,
      };
    }
  }
  const fb = _istParts(startUtc + 15 * 86400000);
  return {
    dateKey: fb.dateKey,
    compactDate: `${fb.y}${pad(fb.m)}${pad(fb.d)}`,
    compactTime: `${pad(hh)}${pad(mm)}`,
    iso: new Date(_istToUtcMs(fb.y, fb.m, fb.d, hh, mm)).toISOString(),
    istLabel: `${fb.dateKey} ${pad(hh)}:${pad(mm)} IST`,
  };
}

export async function performRescheduleWithCapCheck(env, rest, { queueId, dateKey, hh = 19, mm = 30, overrideCap = false }) {
  const qid = Number(queueId) || 0;
  const pad = (n) => String(n).padStart(2, "0");
  const rRes = await rest(env, `episode_queue?id=eq.${qid}&select=id,status,topic,niche,scheduled_for&limit=1`);
  const row = (rRes.ok && Array.isArray(rRes.data) && rRes.data[0]) ? rRes.data[0] : null;
  if (!row) return { ok: false, summary: `❌ Queue #${qid} nahi mila.` };
  if (row.status === "published") return { ok: false, summary: `⚠️ Queue #${qid} already published hai.` };
  if (row.status === "awaiting_approval") {
    return {
      ok: false,
      blocked_reason: "needs_approval_first",
      summary: `🔒 Queue #${qid} abhi awaiting_approval (unapproved) hai. Reschedule se pehle Approve dabao.`,
      reply_markup: {
        inline_keyboard: [[
          { text: `✅ Approve #${qid}`, callback_data: `eq_approve:${qid}` },
          { text: "❌ Cancel", callback_data: `eq_rcan:${qid}` },
        ]],
      },
    };
  }
  if (!["scheduled", "approved"].includes(String(row.status || ""))) {
    return { ok: false, summary: `⚠️ Queue #${qid} status '${row.status}' hai — sirf scheduled/approved video reschedule hota hai.` };
  }
  const [y, m, d] = String(dateKey || "").split("-").map(Number);
  if (!(y && m && d)) return { ok: false, summary: "❌ Invalid date format." };
  const targetMs = _istToUtcMs(y, m, d, hh, mm);
  const targetIso = new Date(targetMs).toISOString();
  const targetLbl = `${dateKey} ${pad(hh)}:${pad(mm)} IST`;
  const compactDate = `${y}${pad(m)}${pad(d)}`;
  const compactTime = `${pad(hh)}${pad(mm)}`;

  if (!overrideCap) {
    const chk = await checkDateCapAndConflicts(env, rest, dateKey, qid);
    if (chk.isFull) {
      const nextFree = await findNextFreeDateIst(env, rest, dateKey, qid, hh, mm);
      const listLines = chk.occupiedJobs.map((j) => `• #${j.id} (${j.istTime} · ${j.status}): ${j.topic}`);
      const kbRows = [
        [{ text: `⚠️ Force ${dateKey} (Override Cap)`, callback_data: `eq_rforce:${qid}:${compactDate}:${compactTime}` }],
      ];
      for (const j of chk.occupiedJobs.filter((x) => x.status === "scheduled" || x.status === "approved").slice(0, 3)) {
        kbRows.push([{ text: `🔄 Swap with #${j.id} (${j.istTime})`, callback_data: `eq_rswap:${qid}:${j.id}` }]);
      }
      kbRows.push([{ text: `➡️ Next Free Slot (${nextFree.dateKey})`, callback_data: `eq_rset:${qid}:${nextFree.compactDate}:${nextFree.compactTime}` }]);
      kbRows.push([{ text: "❌ Cancel", callback_data: `eq_rcan:${qid}` }]);
      return {
        ok: false,
        conflict: true,
        dateKey,
        dailyCap: chk.dailyCap,
        occupiedJobs: chk.occupiedJobs,
        nextFree,
        summary: [
          `⚠️ ${dateKey} FULL hai (${chk.occupiedJobs.length}/${chk.dailyCap} daily cap):`,
          ...listLines,
          "",
          `Queue #${qid} ke liye kya karna hai? (Chupchap Jan mein nahi bhej raha!)`,
        ].join("\n"),
        reply_markup: { inline_keyboard: kbRows },
      };
    }
  }

  const upd = await rest(env, `episode_queue?id=eq.${qid}&status=in.(scheduled,approved)`, {
    method: "PATCH",
    prefer: "return=representation",
    body: { status: "scheduled", scheduled_for: targetIso },
  });
  if (!upd.ok || !(Array.isArray(upd.data) && upd.data.length)) {
    return { ok: false, summary: `❌ Reschedule update fail hua (#${qid}): ${upd.error || "status changed"}` };
  }
  const ovTag = overrideCap ? " (Cap override)" : "";
  return {
    ok: true,
    queue_id: qid,
    new_status: "scheduled",
    scheduled_for: targetIso,
    summary: `🔄 Queue #${qid} Rescheduled → ${targetLbl}${ovTag}\n📌 ${String(row.topic || "").slice(0, 100)}`,
    reply_markup: buildScheduledCardMarkup(qid),
  };
}

export async function performUnapproveHold(env, rest, queueId) {
  const qid = Number(queueId) || 0;
  const pvR = await rest(env, `published_videos?queue_id=eq.${qid}&select=id&limit=1`);
  if (pvR.ok && Array.isArray(pvR.data) && pvR.data.length) {
    return { ok: false, summary: `⚠️ Queue #${qid} already YouTube par uploaded hai — unapprove nahi ho sakta.` };
  }
  const upd = await rest(env, `episode_queue?id=eq.${qid}&status=in.(scheduled,approved)`, {
    method: "PATCH",
    prefer: "return=representation",
    body: { status: "awaiting_approval", scheduled_for: null },
  });
  if (!upd.ok) return { ok: false, summary: `❌ Unapprove fail hua (#${qid}): ${upd.error}` };
  const row = Array.isArray(upd.data) ? upd.data[0] : null;
  if (!row) return { ok: false, summary: `⚠️ Queue #${qid} scheduled/approved state mein nahi hai.` };
  return {
    ok: true,
    queue_id: qid,
    new_status: "awaiting_approval",
    scheduled_for: null,
    summary: `⏸️ Queue #${qid} Unapproved (Hold) — wapas awaiting_approval mein hai, scheduled_for cleared, video file safe hai.`,
    reply_markup: {
      inline_keyboard: [
        [
          { text: "✅ Approve & Auto-Post", callback_data: `eq_approve:${qid}` },
          { text: "⚡ Post Now", callback_data: `eq_post_now:${qid}` },
        ],
        [
          { text: "❌ Reject", callback_data: `eq_reject:${qid}` },
        ],
      ],
    },
  };
}

export async function performSwapSchedule(env, rest, qidA, qidB) {
  const a = Number(qidA) || 0;
  const b = Number(qidB) || 0;
  if (!a || !b || a === b) return { ok: false, summary: "❌ Invalid swap IDs." };
  const r = await rest(env, `episode_queue?id=in.(${a},${b})&select=id,status,scheduled_for,topic`);
  const rows = r.ok && Array.isArray(r.data) ? r.data : [];
  const rowA = rows.find((x) => Number(x.id) === a);
  const rowB = rows.find((x) => Number(x.id) === b);
  if (!rowA || !rowB) return { ok: false, summary: "❌ Dono jobs swap ke liye nahi mile." };
  if (!["scheduled", "approved"].includes(rowA.status) || !["scheduled", "approved"].includes(rowB.status)) {
    return { ok: false, summary: "⚠️ Sirf scheduled/approved jobs swap ho sakte hain." };
  }
  const slotA = rowA.scheduled_for;
  const slotB = rowB.scheduled_for;
  if (!slotA || !slotB) return { ok: false, summary: "⚠️ Dono jobs ke paas scheduled_for slot hona chahiye." };
  const uA = await rest(env, `episode_queue?id=eq.${a}`, { method: "PATCH", body: { status: "scheduled", scheduled_for: slotB } });
  const uB = await rest(env, `episode_queue?id=eq.${b}`, { method: "PATCH", body: { status: "scheduled", scheduled_for: slotA } });
  if (!uA.ok || !uB.ok) return { ok: false, summary: "❌ Swap update fail hua." };
  const lblB = _istParts(Date.parse(slotB)).label;
  const lblA = _istParts(Date.parse(slotA)).label;
  return {
    ok: true,
    summary: `🔄 Swapped!\n• #${a} → ${lblB}\n• #${b} → ${lblA}`,
    reply_markup: buildScheduledCardMarkup(a),
  };
}
async function computeSmartSlotIst(env, rest, { urgent = false, excludeQid = 0 } = {}) {
  const nowMs = Date.now();
  const minLeadMs = 20 * 60 * 1000;
  const spacingMs = MIN_POST_SPACING_MIN * 60 * 1000;
  let dailyCap = 1;
  let isAuto = false;
  try {
    const [capR, qDateR, qUsedR] = await Promise.all([
      rest(env, "system_settings?key=eq.daily_post_cap&select=value_json&limit=1"),
      rest(env, "system_settings?key=eq.yt_daily_quota_date&select=value_json&limit=1"),
      rest(env, "system_settings?key=eq.yt_daily_quota_used&select=value_json&limit=1"),
    ]);
    const rawCap = capR.ok && Array.isArray(capR.data) && capR.data[0] != null ? capR.data[0].value_json : null;
    if (typeof rawCap === "string" && rawCap.trim().toLowerCase() === "auto") {
      isAuto = true;
      const todayUtc = new Date(nowMs).toISOString().slice(0, 10);
      const qDate = qDateR.ok && qDateR.data?.[0]?.value_json ? String(qDateR.data[0].value_json) : "";
      const qUsed = qDate === todayUtc && qUsedR.ok && qUsedR.data?.[0]?.value_json != null ? Number(qUsedR.data[0].value_json) || 0 : 0;
      const remUploads = Math.min(AUTO_MODE_MAX_CAP, Math.floor(Math.max(0, YT_DAILY_QUOTA_SOFT_CAP - qUsed) / YT_COST_UPLOAD));
      dailyCap = remUploads;
    } else if (rawCap != null) {
      const n = Number(rawCap);
      if (Number.isFinite(n) && n >= 1 && n <= 10) dailyCap = Math.floor(n);
    }
  } catch {}

  const dayCounts = new Map();
  const occupiedMs = [];
  const pastPostMs = [];
  const addDay = (msUtc, keyId) => {
    if (!Number.isFinite(msUtc)) return;
    const dk = _istParts(msUtc).dateKey;
    if (!dayCounts.has(dk)) dayCounts.set(dk, new Set());
    dayCounts.get(dk).add(String(keyId));
  };

  let bestHour = null;
  try {
    const [eqR, pvR] = await Promise.all([
      rest(env, "episode_queue?status=in.(scheduled,approved,published)&select=id,status,scheduled_for,completed_at,created_at&order=id.desc&limit=60"),
      rest(env, "published_videos?select=queue_id,published_at,engagement_rate&order=published_at.desc&limit=50"),
    ]);
    if (eqR.ok && Array.isArray(eqR.data)) {
      for (const r of eqR.data) {
        if (excludeQid && Number(r.id) === Number(excludeQid)) continue;
        const ref = r.status === "scheduled" ? r.scheduled_for : (r.completed_at || r.scheduled_for || r.created_at);
        const ms = ref ? Date.parse(ref) : NaN;
        if (Number.isFinite(ms)) {
          addDay(ms, `q:${r.id}`);
          occupiedMs.push(ms);
          if (r.status === "published" || r.status === "approved") pastPostMs.push(ms);
        }
      }
    }
    if (pvR.ok && Array.isArray(pvR.data)) {
      const hourStats = new Map();
      for (const v of pvR.data) {
        if (excludeQid && Number(v.queue_id) === Number(excludeQid)) continue;
        const ms = v.published_at ? Date.parse(v.published_at) : NaN;
        if (!Number.isFinite(ms)) continue;
        if (v.queue_id) addDay(ms, `q:${v.queue_id}`);
        occupiedMs.push(ms);
        pastPostMs.push(ms);
        const h = _istParts(ms).hh;
        const cur = hourStats.get(h) || { sum: 0, cnt: 0 };
        cur.sum += Number(v.engagement_rate || 0);
        cur.cnt += 1;
        hourStats.set(h, cur);
      }
      if (pvR.data.length >= 5 && hourStats.size) {
        let bestAvg = -1;
        for (const [h, st] of hourStats.entries()) {
          const avg = st.sum / st.cnt;
          if (avg > bestAvg) { bestAvg = avg; bestHour = h; }
        }
      }
    }
  } catch {}

  const todayDk = _istParts(nowMs).dateKey;
  const publishedToday = pastPostMs.filter((ms) => _istParts(ms).dateKey === todayDk).length;
  const effectiveTodayCap = isAuto ? Math.min(AUTO_MODE_MAX_CAP, publishedToday + dailyCap) : dailyCap;

  if (urgent && effectiveTodayCap > 0 && (dayCounts.get(todayDk)?.size || 0) < effectiveTodayCap) {
    const immMs = nowMs + 2 * 60000;
    const spacingOk = occupiedMs.every((oms) => Math.abs(oms - immMs) >= spacingMs);
    if (spacingOk) {
      const p = _istParts(immMs);
      return {
        iso: new Date(immMs).toISOString(),
        istLabel: p.label,
        immediate: true,
        reason: `urgent breaking news, spacing>=${MIN_POST_SPACING_MIN}m (${isAuto ? "AUTO" : `cap ${dailyCap}/day`})`,
      };
    }
  }

  for (let dayOff = 0; dayOff < 10; dayOff++) {
    const base = _istParts(nowMs + dayOff * 86400000);
    const dayCapLimit = dayOff === 0 ? effectiveTodayCap : Math.max(1, isAuto ? Math.min(AUTO_MODE_MAX_CAP, Math.floor(YT_DAILY_QUOTA_SOFT_CAP / YT_COST_UPLOAD)) : dailyCap);
    if (dayCapLimit <= 0 || (dayCounts.get(base.dateKey)?.size || 0) >= dayCapLimit) continue;
    const isWknd = base.dow === 0 || base.dow === 6;
    const windows = isAuto
      ? [[8, 30], [11, 0], [13, 30], [16, 0], [19, 0], [21, 30]]
      : (isWknd ? [[19, 30], [10, 30], [21, 15], [14, 0]] : [[19, 30], [21, 0], [8, 30], [13, 0]]);
    if (bestHour !== null) {
      windows.sort((a, b) => Math.abs(a[0] - bestHour) - Math.abs(b[0] - bestHour));
    }
    for (const [hh, mm] of windows) {
      const jitterMin = Math.floor(Math.random() * 31) - 12; // -12 to +18 min
      const jitterSec = Math.floor(Math.random() * 50);
      const candMs = _istToUtcMs(base.y, base.m, base.d, hh, mm) + jitterMin * 60000 + jitterSec * 1000;
      if (candMs < nowMs + minLeadMs) continue;
      if (occupiedMs.some((oms) => Math.abs(oms - candMs) < spacingMs)) continue;
      const p = _istParts(candMs);
      const jStr = jitterMin >= 0 ? `+${jitterMin}m` : `${jitterMin}m`;
      const tag = isAuto ? "AUTO peak" : (bestHour !== null ? "analytics-weighted peak" : (isWknd ? "weekend peak" : "weekday peak"));
      return {
        iso: new Date(candMs).toISOString(),
        istLabel: p.label,
        immediate: false,
        reason: `${tag}, ${jStr} jitter, spacing ${MIN_POST_SPACING_MIN}m, cap ${dayCapLimit}/day`,
      };
    }
  }
  const fbMs = nowMs + 2 * 3600000;
  return { iso: new Date(fbMs).toISOString(), istLabel: _istParts(fbMs).label, immediate: false, reason: "fallback +2h" };
}

async function dispatchSocialSync(env, mode = "all") {
  const gh = getGhConfig(env);
  if (!gh.configured) return { ok: false, error: "GITHUB_PAT missing" };
  return ghFetch(env, `/repos/${gh.repo}/actions/workflows/${SOCIAL_WORKFLOW}/dispatches`, {
    method: "POST",
    body: { ref: "main", inputs: { mode: String(mode || "all") } },
  });
}

// ---------------------------------------------------------------------------
// 9 EXACT TOOL DECLARATIONS (Gemini Function Calling Schema)
// ---------------------------------------------------------------------------
export const TOOL_DECLARATIONS = [
  {
    name: "create_or_edit_video",
    description: "Enqueue a NEW video creation job or an edit request in Supabase episode_queue. Do NOT use this to modify runner_preference or cancel an existing pending job — use update_job_runner or cancel_job instead. Never pass ads, PR slogans, or sponsored copy. When the user critiques, replies to, or asks to fix/improve a delivered or existing video (even if they say you decide), you MUST call this with job_type=edit_episode and concrete edit_instructions (you may also call add_design_preference for future videos, but NEVER only save a note when an edit was requested).",
    parameters: {
      type: "OBJECT",
      properties: {
        job_type: { type: "STRING", enum: ["create", "edit_episode"] },
        topic: { type: "STRING", description: "Actual news/event headline (NO ad slogans or sponsored copy)" },
        niche: { type: "STRING", enum: VALID_NICHES },
        edit_instructions: { type: "STRING", description: "Exact edit instructions if job_type=edit_episode" },
        target_job_id: { type: "STRING", description: "Existing job_id to edit (optional; latest episode used if omitted)" },
        channel_id: { type: "INTEGER", description: "Optional channels.id target" },
        runner_preference: { type: "STRING", enum: ["auto", "local", "github"] },
      },
      required: ["job_type", "topic"],
    },
  },
  {
    name: "update_job_runner",
    description: "PATCH one or multiple existing pending episode_queue rows in one turn to change runner_preference ('auto' | 'local' | 'github'). Supports single job_id, bulk queue_ids array, or apply_to_all_pending=true. If switched to 'github' and GITHUB_PAT is set, immediately dispatches hybrid_shorts_autopilot.yml. Use this whenever user wants to move/switch/run already-queued jobs on GitHub or laptop instead of re-enqueuing.",
    parameters: {
      type: "OBJECT",
      properties: {
        job_id: { type: "INTEGER", description: "Existing episode_queue.id (0 = latest pending job)" },
        queue_ids: { type: "ARRAY", items: { type: "INTEGER" }, description: "Optional array of pending episode_queue.id values for bulk switch" },
        apply_to_all_pending: { type: "BOOLEAN", description: "Set true to switch ALL pending jobs in one turn" },
        runner_preference: { type: "STRING", enum: ["auto", "local", "github"] },
      },
      required: ["runner_preference"],
    },
  },
  {
    name: "cancel_job",
    description: "Cancel/reject an unwanted pending episode_queue row by setting status='rejected'.",
    parameters: {
      type: "OBJECT",
      properties: {
        job_id: { type: "INTEGER", description: "Existing episode_queue.id to cancel (0 = latest pending job)" },
      },
      required: ["job_id"],
    },
  },
  {
    name: "queue_top_trend",
    description: "Pick the top unseen Indian trending topic for a niche and enqueue it into episode_queue (or dispatch scout workflow if pool is empty).",
    parameters: {
      type: "OBJECT",
      properties: {
        niche: { type: "STRING", description: "Canonical niche Theme Pack key: ai_tech, geopolitics, cricket_sports, bollywood_ent, finance_business, breaking_disaster, india_stories, history_culture, or all" },
      },
    },
  },
  {
    name: "get_live_status",
    description: "Fetch real-time automation status: active claimed job, latest pipeline_events progress, queue counts, runner used, and automation_paused state.",
    parameters: { type: "OBJECT", properties: {} },
  },
  {
    name: "get_oauth_connect_link",
    description: "Generate a CSRF-signed 1-tap browser OAuth connect link for YouTube or Instagram.",
    parameters: {
      type: "OBJECT",
      properties: {
        platform: { type: "STRING", enum: ["youtube", "instagram"] },
      },
      required: ["platform"],
    },
  },
  {
    name: "approve_schedule_or_reject",
    description: "Manage an episode_queue row ONLY when user explicitly gives a #ID (NEVER guess or silently approve): 'approve' (ONLY via explicit 'approve #ID'), 'schedule' / 'reschedule' (already scheduled/approved row ONLY), 'unapprove' (hold back to awaiting_approval), 'post_now', 'reject', or 'request_edit'.",
    parameters: {
      type: "OBJECT",
      properties: {
        queue_id: { type: "INTEGER", description: "Explicit episode_queue.id required (never pass 0 for approve/schedule/post_now)" },
        action: { type: "STRING", enum: ["approve", "schedule", "reschedule", "unapprove", "post_now", "reject", "request_edit"] },
        scheduled_for: { type: "STRING", description: "Optional ISO-8601 timestamp or date string override if action=schedule/reschedule" },
      },
      required: ["action"],
    },
  },
  {
    name: "toggle_setting",
    description: "Change system_settings: automation_paused (bool), approval_mode ('approve_first'|'approve_with_timeout'|'auto_publish'), render_policy ('local_only_default'|'hybrid_auto'), or auto_reply_comments (bool on channels). Confirm with user before switching to auto_publish unless user already confirmed.",
    parameters: {
      type: "OBJECT",
      properties: {
        key: { type: "STRING", enum: ["automation_paused", "approval_mode", "render_policy", "auto_reply_comments"] },
        value: { type: "STRING", description: "true/false, approve_first/approve_with_timeout/auto_publish, or local_only_default/hybrid_auto" },
      },
      required: ["key", "value"],
    },
  },
  {
    name: "add_design_preference",
    description: "Save a permanent/upcoming visual or storytelling preference note into system_settings.custom_design_notes. Use ONLY for global/future preferences; if the user asked to fix or improve an existing/delivered video, you MUST also call create_or_edit_video with job_type=edit_episode.",
    parameters: {
      type: "OBJECT",
      properties: {
        note: { type: "STRING" },
      },
      required: ["note"],
    },
  },
  {
    name: "get_channel_analytics",
    description: "Read published_videos to summarize views, likes, comments, top-ranked video, and overall engagement rate.",
    parameters: {
      type: "OBJECT",
      properties: {
        platform: { type: "STRING", enum: ["all", "youtube", "instagram"] },
      },
    },
  },
  {
    name: "manage_comments",
    description: "List comments from comments_inbox (sentiment breakdown + replied vs unreplied) OR approve/queue a reply for a comment_id.",
    parameters: {
      type: "OBJECT",
      properties: {
        action: { type: "STRING", enum: ["list", "approve_reply", "queue_reply", "ignore"] },
        filter_sentiment: { type: "STRING", enum: ["all", "positive", "question", "negative", "spam", "neutral"] },
        comment_id: { type: "INTEGER" },
        reply_text: { type: "STRING" },
      },
      required: ["action"],
    },
  },
  {
    name: "manage_watchlist",
    description: "Manage Creator Watchlist (list, add, remove, or live scan YouTube creators stored in system_settings.creator_watchlist).",
    parameters: {
      type: "OBJECT",
      properties: {
        action: { type: "STRING", enum: ["list", "add", "remove", "scan"] },
        platform: { type: "STRING", enum: ["youtube", "instagram"] },
        handle: { type: "STRING", description: "Channel @handle, URL, UC... ID (YouTube) or @username (Instagram)" },
        niche: { type: "STRING", description: "Optional niche tag" },
        auto_queue: { type: "BOOLEAN", description: "Auto-queue high-score topics (default true)" },
      },
      required: ["action"],
    },
  },
  {
    name: "search_videos",
    description: "Search episode_queue and published_videos by keyword, topic, status, or niche (e.g., 'cricket', 'evergreen bank', 'aaj raat', 'failed'). NEVER truncates silently to 4-5 rows.",
    parameters: {
      type: "OBJECT",
      properties: {
        query: { type: "STRING", description: "Keyword/topic phrase (empty returns recent matching rows)" },
        status: { type: "STRING", description: "Optional status filter (e.g. pending, awaiting_approval, scheduled, published, failed)" },
        niche: { type: "STRING", description: "Optional niche filter" },
        limit: { type: "INTEGER", description: "Max rows to return (default 25, max 100)" },
      },
    },
  },
  {
    name: "send_video_to_chat",
    description: "Send playable videos to Telegram chat via Vault copyMessage (batches of 5 with Send Next pagination button). Falls back to exact YouTube URL / local boardroom_output folder path when no Vault msg_id exists.",
    parameters: {
      type: "OBJECT",
      properties: {
        queue_ids: { type: "ARRAY", items: { type: "INTEGER" }, description: "One or more episode_queue.id values to send" },
        offset: { type: "INTEGER", description: "Pagination offset (default 0)" },
      },
      required: ["queue_ids"],
    },
  },
  {
    name: "get_schedule",
    description: "Get the FULL upcoming IST schedule grouped by day, plus any overdue scheduled rows and failed/stuck rows with exact error_log.",
    parameters: {
      type: "OBJECT",
      properties: {
        days_ahead: { type: "INTEGER", description: "Days ahead to show (default 14, max 30)" },
      },
    },
  },
  {
    name: "manage_job",
    description: "Manage a specific episode_queue job: post_now, reschedule, cancel, retry, move_to_tomorrow, approve, or get_local_path. Mutating actions return confirmation inline buttons unless confirmed=true.",
    parameters: {
      type: "OBJECT",
      properties: {
        action: { type: "STRING", enum: ["post_now", "reschedule", "cancel", "retry", "move_to_tomorrow", "approve", "get_local_path"] },
        queue_id: { type: "INTEGER" },
        scheduled_for_ist: { type: "STRING", description: "Optional IST date/time for reschedule (e.g. '2027-01-03 19:30')" },
        runner: { type: "STRING", enum: ["local", "auto", "github"] },
        confirmed: { type: "BOOLEAN" },
      },
      required: ["action", "queue_id"],
    },
  },
  {
    name: "get_analytics_report",
    description: "Full analytics report from published_videos (real synced privacy_status, views, likes, comments) + system_settings.growth_strategy_state (top niches, best IST slots, pending private videos).",
    parameters: { type: "OBJECT", properties: {} },
  },
  {
    name: "manage_system",
    description: "Inspect or update system state: get_system_state (incl. 7-agent live status from pipeline_events), pause, resume, update_setting (allowlist: daily_post_cap, evergreen_daily_render_cap, max_heavy_3d_per_day, render_policy, approval_mode), or trigger_publish_due.",
    parameters: {
      type: "OBJECT",
      properties: {
        action: { type: "STRING", enum: ["get_system_state", "pause", "resume", "update_setting", "trigger_publish_due"] },
        key: { type: "STRING" },
        value: { type: "STRING" },
        confirmed: { type: "BOOLEAN" },
      },
      required: ["action"],
    },
  },
];

// ---------------------------------------------------------------------------
// Tool Executor (Exported for direct unit testing & webhook callbacks)
// ---------------------------------------------------------------------------
export async function executeBrainTool(toolName, rawArgs, ctx = {}) {
  const env = ctx.env || {};
  const source = ctx.source === "telegram" ? "telegram" : "web_ui";
  const origin = getSiteOrigin(env, ctx.origin);
  const args = rawArgs && typeof rawArgs === "object" ? rawArgs : {};
  const name = String(toolName || "").trim();
  const rest = ctx.sbRestFn || sbRest;

  if (name === "cancel_job" || (name === "approve_schedule_or_reject" && String(args.action || "").toLowerCase() === "reject") || (name === "toggle_setting" && String(args.key || "") === "automation_paused" && String(args.value || "").toLowerCase() === "true")) {
    if (!ctx.explicitDestructiveConfirmed && !hasExplicitDestructiveIntent(ctx.rawUserText || "")) {
      return {
        ok: false,
        blocked_reason: "missing_explicit_destructive_intent",
        summary: "Confirm karo bhai — bina explicit command (cancel/reject/stop/pause/hatao) ke main koi job cancel ya automation pause nahi karunga. Agar waqai karna hai toh seedha likho jaise 'cancel job #7' ya 'pause automation'.",
      };
    }
  }

  if (name === "create_or_edit_video") {
    const jobType = args.job_type === "edit_episode" ? "edit_episode" : "create";
    const topic = String(args.topic || "").trim().slice(0, 220) || (jobType === "edit_episode" ? "Episode Revision" : "");
    if (!topic) return { ok: false, error: "Topic missing" };
    const niche = VALID_NICHES.includes(args.niche) ? args.niche : detectNicheHeuristic(`${topic} ${args.edit_instructions || ""}`);
    const explicitCloudEdit =
      GH_OVERRIDE_RE.test(String(ctx.rawUserText || "")) ||
      /\bforce_gh\b/i.test(`${ctx.rawUserText || ""} ${args.edit_instructions || ""}`);
    // Default ALL edit_episode jobs strictly to local Antigravity 3D/2.5D unless user explicitly requested cloud/github/force_gh.
    const pref = jobType === "edit_episode"
      ? (explicitCloudEdit ? "github" : "local")
      : resolveRunnerOverride(`${ctx.rawUserText || ""} ${args.edit_instructions || ""}`, args.runner_preference);
    let targetJobId = String(args.target_job_id || "").trim();
    let editInst = args.edit_instructions ? String(args.edit_instructions).trim().slice(0, 2000) : "";
    let parentQueueId = 0;

    if (jobType === "edit_episode") {
      const pTag = editInst.match(/\[PARENT:#(\d+)\]/i);
      if (pTag) parentQueueId = Number(pTag[1]) || 0;
      if (!parentQueueId && /^\d+$/.test(targetJobId)) {
        parentQueueId = Number(targetJobId) || 0;
      }
      if (!targetJobId) {
        const latest = await rest(env, "episode_queue?job_id=not.is.null&select=id,job_id,topic,niche&order=created_at.desc&limit=1");
        if (latest.ok && Array.isArray(latest.data) && latest.data[0]?.job_id) {
          targetJobId = String(latest.data[0].job_id);
          if (!parentQueueId && latest.data[0].id) parentQueueId = Number(latest.data[0].id) || 0;
        }
      } else if (!parentQueueId) {
        const pLookup = await rest(env, `episode_queue?job_id=eq.${encodeURIComponent(targetJobId)}&select=id&limit=1`);
        if (pLookup.ok && Array.isArray(pLookup.data) && pLookup.data[0]?.id) {
          parentQueueId = Number(pLookup.data[0].id) || 0;
        }
      }
      if (parentQueueId > 0 && !/\[PARENT:#\d+\]/i.test(editInst)) {
        editInst = `[PARENT:#${parentQueueId}] ${editInst}`.trim().slice(0, 2000);
      }
    }

    if (jobType === "create" && isAdOrSponsoredCopy(topic)) {
      return {
        ok: false,
        blocked_reason: "ad_or_sponsored_copy",
        error: "Blocked: promotional slogan / ad / sponsored copy cannot be queued as a video topic. Provide an actual breaking/trending news event or headline.",
      };
    }
    if (jobType === "create" && !args.bypass_india_gate) {
      const ind = scoreIndiaRelevance(topic);
      if (ind.score < 7) {
        return {
          ok: false,
          blocked_reason: `india_relevance_low:${ind.reason}`,
          india_score: ind.score,
          error: `Blocked by India-First Audience Gate (score=${ind.score}/10, ${ind.reason}): "${topic}". Pick an India-relevant story or a global mega-event with direct Indian impact.`,
        };
      }
    }

    const slug = slugifyTopic(topic);
    if (jobType === "create") {
      const dupRes = await findRecentDuplicateJob(env, topic, { days: 7, sbRestFn: rest });
      if (dupRes.duplicate) {
        const dRow = dupRes.duplicate;
        return {
          ok: true,
          deduped: true,
          job: dRow,
          summary: `Already queued/published as #${dRow.id} (${dRow.status} · pref=${dRow.runner_preference}): ${dRow.topic}\nUse update_job_runner(job_id=${dRow.id}, runner_preference='github') to switch runner, or cancel_job(job_id=${dRow.id}) to reject it.`,
        };
      }
    }

    const ins = await rest(env, "episode_queue", {
      method: "POST",
      prefer: "return=representation",
      body: {
        job_type: normalizeJobType(jobType),
        target_job_id: targetJobId || null,
        edit_instructions: editInst || null,
        topic,
        topic_slug: slug,
        niche,
        channel_id: args.channel_id ? Number(args.channel_id) : null,
        status: "pending",
        source: normalizeQueueSource(source),
        runner_preference: normalizeRunnerPreference(pref),
        retry_count: 0,
      },
    });
    if (!ins.ok) return { ok: false, error: ins.error };
    const row = Array.isArray(ins.data) ? ins.data[0] : ins.data;
    if (jobType === "edit_episode" && parentQueueId > 0 && row?.id) {
      await rest(env, "pipeline_events", {
        method: "POST",
        body: {
          queue_id: parentQueueId,
          job_id: targetJobId || null,
          stage: "queued",
          progress_pct: 0,
          message: `Edit #${row.id} requested (auto-approve locked for #${parentQueueId})`,
        },
      }).catch(() => {});
    }

    let dispatched = null;
    let workerStatus = null;
    const renderPolicy = await getRenderPolicy(env, rest);
    if (pref === "github") {
      dispatched = await dispatchHybridWorkflow(env, { topic, niche, forceRun: true, queueId: row?.id || "" });
    } else if (pref === "auto") {
      workerStatus = await getLocalWorkerStatus(env, WORKER_ONLINE_MAX_AGE_SEC, rest);
      if (!workerStatus.online && renderPolicy === "hybrid_auto") {
        // Only auto-dispatch GitHub Cloud when user explicitly enabled hybrid_auto policy.
        dispatched = await dispatchHybridWorkflow(env, { topic, niche, forceRun: true, queueId: row?.id || "" });
      }
    }
    const autoRouteNote =
      pref === "auto"
        ? workerStatus?.online
          ? "Local laptop worker is online and will pick it up shortly."
          : renderPolicy === "local_only_default"
            ? workerStatus?.hibernating
              ? `😴 Queued #${row?.id} for Local 3D — laptop scheduled sleep mein hai (next awake: ${workerStatus.next_awake_ist || "next IST window"}). Awake window mein Antigravity khud pickup karega.`
              : `⏸️ Laptop worker offline hai — #${row?.id} waiting for Antigravity 3D (render_policy=local_only_default: 30-min offline alerts + automatic GitHub Cloud 2D fallback 1h before target slot if no reply).\n${LOCAL_WORKER_OFFLINE_HELP}`
            : dispatched?.ok
              ? `${LOCAL_WORKER_OFFLINE_HELP}\nIsliye GitHub Cloud immediately trigger kar diya (queue_id=${row?.id}, hybrid_auto).`
              : `${LOCAL_WORKER_OFFLINE_HELP}\nImmediate GH dispatch skipped (${dispatched?.error || "GITHUB_PAT missing"}; ${NEXT_GH_FALLBACK_DESC}).`
        : pref === "github"
          ? dispatched?.ok
            ? `GitHub Cloud triggered immediately (queue_id=${row?.id}).`
            : `GH dispatch failed: ${dispatched?.error || "unknown"}; ${NEXT_GH_FALLBACK_DESC}.`
          : `Waiting for local laptop worker (pref=local).\n${LOCAL_WORKER_OFFLINE_HELP}`;
    return {
      ok: true,
      job: row,
      render_policy: renderPolicy,
      local_worker: workerStatus,
      gh_dispatched: Boolean(dispatched?.ok),
      gh_dispatch_error: dispatched && !dispatched.ok ? dispatched.error : "",
      needs_laptop_note: pref === "local" || (pref === "auto" && renderPolicy === "local_only_default") ? "Note: cloud/Telegram cannot wake a sleeping laptop — local_hybrid_worker.py runs only when your laptop is awake." : "",
      summary: `Queued #${row?.id} (${jobType}, ${niche}, pref=${pref}, policy=${renderPolicy}): ${topic}\n${autoRouteNote}`,
    };
  }

  if (name === "update_job_runner") {
    // Reply-to guard: if user replied to a bot message without queue_id and didn't type #ID, NEVER touch an unrelated pending job!
    if (ctx.replyTo && !Number(args.job_id || 0) && !(Array.isArray(args.queue_ids) && args.queue_ids.length) && args.apply_to_all_pending !== true) {
      const rQid = extractTargetQueueId(ctx.rawUserText || "", ctx.replyTo, []);
      if (!rQid) {
        return {
          ok: false,
          blocked_reason: "reply_missing_queue_id",
          summary: "Reply kiye gaye message mein koi queue #ID nahi tha — kisi random job ko touch nahi kiya. Topic bhejo ya #ID batao bhai!",
        };
      }
      args.job_id = rQid;
    }
    const pref = resolveRunnerOverride(ctx.rawUserText || "", args.runner_preference);
    if (!["auto", "local", "github"].includes(pref)) return { ok: false, error: "Invalid runner_preference (must be 'auto', 'local', or 'github')." };

    const wantAll =
      args.apply_to_all_pending === true ||
      String(args.job_id || "").trim().toLowerCase() === "all" ||
      String(args.queue_ids || "").trim().toLowerCase() === "all";
    const bulkIds = Array.isArray(args.queue_ids)
      ? [...new Set(args.queue_ids.map((x) => Number(x)).filter((n) => Number.isFinite(n) && n > 0))]
      : [];

    let targetRows = [];
    if (wantAll) {
      const allRes = await rest(env, "episode_queue?status=eq.pending&select=id,topic,niche,status,runner_preference&order=id.asc&limit=50");
      targetRows = allRes.ok && Array.isArray(allRes.data) ? allRes.data : [];
      if (!targetRows.length) return { ok: false, error: "No pending jobs found in episode_queue to update." };
    } else if (bulkIds.length > 0) {
      const listRes = await rest(env, `episode_queue?id=in.(${bulkIds.join(",")})&status=eq.pending&select=id,topic,niche,status,runner_preference&order=id.asc`);
      targetRows = listRes.ok && Array.isArray(listRes.data) ? listRes.data : [];
      if (!targetRows.length) return { ok: false, error: `None of jobs [${bulkIds.map((x) => `#${x}`).join(", ")}] are currently pending.` };
    } else {
      let qid = Number(args.job_id || 0);
      if (!qid) {
        const latest = await rest(env, "episode_queue?status=eq.pending&select=id,topic,niche,status,runner_preference&order=created_at.desc&limit=1");
        if (latest.ok && Array.isArray(latest.data) && latest.data[0]) qid = Number(latest.data[0].id);
      }
      if (!qid) return { ok: false, error: "No pending job found in episode_queue to update." };
      const prevCheck = await rest(env, `episode_queue?id=eq.${qid}&status=eq.pending&select=id,topic,niche,status,runner_preference&limit=1`);
      const prevRow = prevCheck.ok && Array.isArray(prevCheck.data) ? prevCheck.data[0] : null;
      if (!prevRow) {
        return { ok: false, error: `Job #${qid} could not be updated (it may no longer be pending).` };
      }
      targetRows = [prevRow];
    }

    const idsToPatch = targetRows.map((r) => Number(r.id));
    const alreadySamePref = targetRows.length === 1 && targetRows[0].runner_preference === pref;
    const upd = await rest(
      env,
      targetRows.length === 1
        ? `episode_queue?id=eq.${idsToPatch[0]}&status=eq.pending`
        : `episode_queue?id=in.(${idsToPatch.join(",")})&status=eq.pending`,
      {
        method: "PATCH",
        prefer: "return=representation",
        body: { runner_preference: pref },
      }
    );
    if (!upd.ok) return { ok: false, error: `DB update failed: ${upd.error}` };
    const updatedRows = Array.isArray(upd.data) && upd.data.length ? upd.data : targetRows;
    const firstRow = updatedRows[0] || targetRows[0];

    let dispatched = null;
    if (pref === "github") {
      // Trigger first row immediately (GitHub concurrency serializes runs cleanly without dropping queued jobs)
      dispatched = await dispatchHybridWorkflow(env, { topic: firstRow.topic, niche: firstRow.niche, forceRun: true, queueId: firstRow.id });
    }
    const idLabel = idsToPatch.length === 1 ? `#${idsToPatch[0]}` : `${idsToPatch.length} pending job(s) (${idsToPatch.map((x) => `#${x}`).join(", ")})`;
    const statusLead = alreadySamePref
      ? `Job ${idLabel} already had runner_preference='${pref}'.`
      : `Updated ${idLabel} runner_preference -> '${pref}'.`;
    const restNote = idsToPatch.length > 1 ? " Baaki switched jobs sequentially next takeover run mein uthenge." : "";
    const renderPolicyNow = await getRenderPolicy(env, rest);
    const dispatchNote =
      pref === "github"
        ? dispatched?.ok
          ? `GitHub Actions workflow_dispatch triggered right now (queue_id=${firstRow.id}).${restNote}`
          : `Could not trigger immediate dispatch (${dispatched?.error || "GITHUB_PAT missing"}). Next scheduled GitHub fallback run: ${NEXT_GH_FALLBACK_DESC}.`
        : pref === "local"
          ? LOCAL_WORKER_OFFLINE_HELP
          : renderPolicyNow === "local_only_default"
            ? `Laptop-first lock active (render_policy=local_only_default): 30-min offline alerts + automatic GitHub Cloud 2D fallback 1h before target slot if no reply.`
            : "Laptop-first heartbeat routing (hybrid_auto): local worker picks it up immediately if online; otherwise GitHub Cloud 30-min takeover.";
    return {
      ok: true,
      job: firstRow,
      updated_ids: idsToPatch,
      bulk_count: idsToPatch.length,
      already_same_pref: alreadySamePref,
      runner_preference: pref,
      gh_dispatched: Boolean(dispatched?.ok),
      gh_dispatch_error: dispatched && !dispatched.ok ? dispatched.error : "",
      summary: `${statusLead} ${dispatchNote}`,
    };
  }

  if (name === "cancel_job") {
    let qid = Number(args.job_id || 0);
    if (!qid) {
      const latest = await rest(env, "episode_queue?status=eq.pending&select=id,topic&order=created_at.desc&limit=1");
      if (latest.ok && Array.isArray(latest.data) && latest.data[0]) qid = Number(latest.data[0].id);
    }
    if (!qid) return { ok: false, error: "No pending job found to cancel." };

    const upd = await rest(env, `episode_queue?id=eq.${qid}&status=in.(pending,claimed_local,claimed_gh)`, {
      method: "PATCH",
      prefer: "return=representation",
      body: { status: "rejected", error_log: "Cancelled via AI Brain" },
    });
    if (!upd.ok) return { ok: false, error: `Cancel failed: ${upd.error}` };
    const row = Array.isArray(upd.data) ? upd.data[0] : null;
    if (!row) {
      return { ok: false, error: `Job #${qid} was not cancelled (not found or already finished/rejected).` };
    }
    return {
      ok: true,
      job: row,
      summary: `Cancelled job #${row.id} (status='rejected'): ${row.topic}`,
    };
  }

  if (name === "queue_top_trend") {
    const reqNiche = String(args.niche || "all").trim().toLowerCase();
    const filter = reqNiche && reqNiche !== "all" ? `&niche=eq.${encodeURIComponent(reqNiche)}` : "";
    const [vo, pb, eq] = await Promise.all([
      rest(env, `viral_outliers?select=title,niche,outlier_score${filter}&order=outlier_score.desc&limit=20`),
      rest(env, `niche_playbooks?select=niche,top_ideas_json&limit=10`),
      rest(env, "episode_queue?select=topic_slug,niche,status,created_at&order=created_at.desc&limit=60"),
    ]);
    const eqRows = eq.ok && Array.isArray(eq.data) ? eq.data : [];
    const taken = new Set(eqRows.map((r) => r.topic_slug));
    const recentNiches = eqRows
      .filter((r) => ["pending", "claimed_local", "claimed_gh", "awaiting_approval", "approved", "scheduled", "published", "completed"].includes(String(r.status || "")))
      .slice(0, 2)
      .map((r) => r.niche)
      .filter(Boolean);
    const pool = [];
    let skippedAds = 0;
    if (vo.ok && Array.isArray(vo.data)) {
      for (const r of vo.data) {
        if (!r?.title) continue;
        if (!hasActualNewsSignal(r.title) || scoreIndiaRelevance(r.title).score < 7) { skippedAds++; continue; }
        pool.push({ topic: String(r.title), niche: r.niche || detectNicheHeuristic(r.title), from: "viral_outliers", score: Number(r.outlier_score || 5) });
      }
    }
    if (pb.ok && Array.isArray(pb.data)) {
      for (const r of pb.data) {
        if (reqNiche !== "all" && r.niche !== reqNiche) continue;
        let ideas = r.top_ideas_json;
        if (typeof ideas === "string") { try { ideas = JSON.parse(ideas); } catch { ideas = []; } }
        if (Array.isArray(ideas)) {
          for (const it of ideas.slice(0, 2)) {
            if (!it?.topic) continue;
            if (!hasActualNewsSignal(it.topic) || scoreIndiaRelevance(it.topic).score < 7) { skippedAds++; continue; }
            pool.push({ topic: String(it.topic), niche: r.niche || reqNiche, from: "niche_playbooks", score: 5 });
          }
        }
      }
    }
    const unseen = pool.filter((p) => !taken.has(slugifyTopic(p.topic)));
    const pick = reqNiche === "all" ? pickDiverseTrendCandidate(unseen, recentNiches) : unseen[0] || null;
    if (!pick) {
      const disp = await dispatchHybridWorkflow(env, { topic: "", niche: reqNiche === "all" ? "breaking_news" : reqNiche, forceRun: false });
      return {
        ok: true,
        queued: false,
        skipped_ads: skippedAds,
        scout_dispatched: Boolean(disp.ok),
        summary: `No unseen real news headline found in DB pool for '${reqNiche}'${skippedAds ? ` (filtered ${skippedAds} ad/PR/non-news item(s))` : ""}.${disp.ok ? " Dispatched trend scout workflow." : " Send an exact breaking news headline to queue immediately."}`,
      };
    }
    return executeBrainTool("create_or_edit_video", { job_type: "create", topic: pick.topic, niche: pick.niche, runner_preference: "auto" }, ctx);
  }

  if (name === "get_live_status") {
    const [activeRes, eq, ev, pausedRes, modeRes, rpRes, workerStatus] = await Promise.all([
      rest(env, "episode_queue?status=in.(claimed_local,claimed_gh,pending,awaiting_approval)&select=id,topic,niche,status,runner_preference,runner_used,compliance_status,scheduled_for,created_at&order=id.asc&limit=50"),
      rest(env, "episode_queue?select=id,topic,niche,status,runner_preference,runner_used,compliance_status,created_at&order=created_at.desc&limit=50"),
      rest(env, "pipeline_events?select=queue_id,stage,progress_pct,message,created_at&order=created_at.desc&limit=6"),
      rest(env, "system_settings?key=eq.automation_paused&select=value_json&limit=1"),
      rest(env, "system_settings?key=eq.approval_mode&select=value_json&limit=1"),
      rest(env, "system_settings?key=eq.render_policy&select=value_json&limit=1"),
      getLocalWorkerStatus(env, WORKER_ONLINE_MAX_AGE_SEC, rest),
    ]);
    const openRows = activeRes.ok && Array.isArray(activeRes.data) ? activeRes.data : [];
    const rows = eq.ok && Array.isArray(eq.data) ? eq.data : [];
    const counts = {};
    for (const r of rows) counts[r.status] = (counts[r.status] || 0) + 1;
    const claimed = openRows.filter((r) => r.status === "claimed_local" || r.status === "claimed_gh");
    const pendingRows = openRows.filter((r) => r.status === "pending");
    const awaitingRows = openRows.filter((r) => r.status === "awaiting_approval");
    const active = claimed[0] || null;
    const paused = pausedRes.ok && pausedRes.data?.[0] ? Boolean(pausedRes.data[0].value_json) : false;
    const mode = modeRes.ok && modeRes.data?.[0] ? String(modeRes.data[0].value_json) : "approve_first";
    const renderPolicy = rpRes.ok && rpRes.data?.[0]?.value_json === "hybrid_auto" ? "hybrid_auto" : "local_only_default";
    return {
      ok: true,
      time_ist: istNow().display,
      automation_paused: paused,
      approval_mode: mode,
      render_policy: renderPolicy,
      local_worker: workerStatus,
      active_job: active,
      claimed_jobs: claimed,
      pending_jobs: pendingRows,
      awaiting_jobs: awaitingRows,
      counts,
      latest_events: ev.ok && Array.isArray(ev.data) ? ev.data : [],
      recent_jobs: rows.slice(0, 5),
    };
  }

  if (name === "get_oauth_connect_link") {
    const plat = args.platform === "instagram" ? "instagram" : "youtube";
    const state = await createSignedOAuthState(env, { platform: plat, niche: "universal", source });
    const startPath = plat === "youtube" ? `/api/oauth/youtube?start=1&state=${encodeURIComponent(state)}` : `/api/oauth/instagram?start=1&state=${encodeURIComponent(state)}`;
    return {
      ok: true,
      platform: plat,
      connect_url: `${origin}${startPath}`,
      manual_login_required: true,
      summary: `Open this 1-tap ${plat === "youtube" ? "Google/YouTube" : "Meta/Instagram"} login link in your browser (expires in 20 min): ${origin}${startPath}`,
    };
  }

  if (name === "approve_schedule_or_reject") {
    const act = String(args.action || "").trim().toLowerCase();
    const qid = Number(args.queue_id || 0);
    // STRICT: Never guess latest awaiting_approval for approve / schedule / post_now / reject / unapprove!
    if (!qid) {
      return {
        ok: false,
        blocked_reason: "explicit_queue_id_required",
        summary: "Kaunsa video? Explicit #ID do ya inline button tap karo (bina #ID ke main kisi video ko approve/schedule nahi karunga).",
      };
    }

    if (act === "unapprove") {
      return performUnapproveHold(env, rest, qid);
    }

    if (act === "request_edit") {
      return {
        ok: true,
        queue_id: qid,
        action: "request_edit",
        summary: `Reply with what you want changed on queue #${qid} (e.g., "Beat 3 headline bigger and darker scrim") and I'll queue an edit_episode job right away.`,
      };
    }

    const explicitTextApprove = new RegExp(`\\bapprove\\s*#?${qid}\\b`, "i").test(String(ctx.rawUserText || ""));
    if (["approve", "post_now"].includes(act) && !ctx.explicitApproveConfirmed && !explicitTextApprove) {
      return {
        ok: false,
        blocked_reason: "explicit_approval_required",
        summary: `Approval sirf Approve button ya explicit 'approve #${qid}' se hi hota hai — generic text se auto-approve nahi karunga.`,
      };
    }

    const metaR = await rest(env, `episode_queue?id=eq.${qid}&select=id,status,niche,topic,scheduled_for&limit=1`);
    const curRow = metaR.ok && Array.isArray(metaR.data) && metaR.data[0] ? metaR.data[0] : null;
    if (!curRow) return { ok: false, error: `Queue #${qid} not found.` };
    const wasAlreadyApproved = ["scheduled", "approved"].includes(String(curRow.status || ""));
    if (act === "approve" && wasAlreadyApproved) {
      const slotLbl = curRow.scheduled_for ? _istParts(Date.parse(curRow.scheduled_for)).label : "immediate";
      return {
        ok: true,
        deduped: true,
        queue_id: qid,
        new_status: curRow.status,
        scheduled_for: curRow.scheduled_for || null,
        summary: `ℹ️ Queue #${qid} already '${curRow.status}' hai (${slotLbl}) — duplicate Approve tap ignored.`,
        reply_markup: buildScheduledCardMarkup(qid),
      };
    }

    if (act === "reschedule" || (act === "schedule" && wasAlreadyApproved)) {
      if (args.scheduled_for) {
        const parsed = parseScheduleDateIst(String(args.scheduled_for));
        if (parsed.ok) {
          return performRescheduleWithCapCheck(env, rest, { queueId: qid, dateKey: parsed.dateKey, hh: parsed.hh, mm: parsed.mm, overrideCap: false });
        }
      }
      return { ok: true, queue_id: qid, ...buildRescheduleMenuPayload(qid) };
    }

    if (act === "schedule" && String(curRow.status || "") === "awaiting_approval" && !ctx.explicitApproveConfirmed && !explicitTextApprove) {
      return {
        ok: false,
        blocked_reason: "needs_approval_first",
        summary: `🔒 Queue #${qid} abhi unapproved (awaiting_approval) hai. Reschedule/schedule se pehle Approve dabao.`,
        reply_markup: {
          inline_keyboard: [[
            { text: `✅ Approve #${qid}`, callback_data: `eq_approve:${qid}` },
            { text: "❌ Cancel", callback_data: `eq_rcan:${qid}` },
          ]],
        },
      };
    }

    let patchBody = { status: "rejected" };
    let schedNote = "";
    let shouldDispatchNow = false;
    let outMarkup = null;

    if (act === "post_now") {
      patchBody = { status: "approved" };
      shouldDispatchNow = true;
    } else if (act === "approve" || act === "schedule") {
      const niche = String(curRow.niche || "").toLowerCase();
      const isUrgent = niche === "breaking_news" || niche === "breaking_disaster";

      if (act === "schedule" && args.scheduled_for) {
        const ms = Date.parse(String(args.scheduled_for));
        const istLbl = Number.isFinite(ms) ? _istParts(ms).label : String(args.scheduled_for);
        patchBody = { status: "scheduled", scheduled_for: args.scheduled_for };
        schedNote = `${istLbl} (custom override)`;
      } else {
        const smart = await computeSmartSlotIst(env, rest, { urgent: isUrgent, excludeQid: qid });
        if (smart.immediate) {
          patchBody = { status: "approved", scheduled_for: smart.iso };
          shouldDispatchNow = true;
          schedNote = `${smart.istLabel} — urgent breaking news, immediate post (${smart.reason})`;
        } else {
          patchBody = { status: "scheduled", scheduled_for: smart.iso };
          schedNote = `${smart.istLabel} (${smart.reason})`;
        }
      }
      outMarkup = buildScheduledCardMarkup(qid);
    }

    const guardFilter = act === "reject" ? "" : `&status=in.(awaiting_approval,scheduled,approved)`;
    const upd = await rest(env, `episode_queue?id=eq.${qid}${guardFilter}`, {
      method: "PATCH",
      prefer: "return=representation",
      body: patchBody,
    });
    if (!upd.ok) return { ok: false, error: upd.error };
    if (act !== "reject" && !(Array.isArray(upd.data) && upd.data.length)) {
      return { ok: false, error: `Queue #${qid} status changed (currently '${curRow.status}'). Double-tap ignored.` };
    }
    if (shouldDispatchNow) await dispatchSocialSync(env, "publish").catch(() => {});
    if (act === "reject") {  // [PATCH] cleanup_storage_on_reject
      const rejRow = Array.isArray(upd.data) ? upd.data[0] : upd.data;
      const rejJobId = String(rejRow?.job_id || "").trim();
      const sbUrl = String(env.SUPABASE_URL || "").trim().replace(/\/+$/, "");
      const sbKey = String(env.SUPABASE_SERVICE_ROLE_KEY || env.SUPABASE_KEY || "").trim();
      if (rejJobId && sbUrl && sbKey) {
        const hdr = { apikey: sbKey, Authorization: `Bearer ${sbKey}` };
        const safeId = encodeURIComponent(rejJobId.replace(/[^A-Za-z0-9_.-]/g, "_"));
        await Promise.allSettled([
          fetch(`${sbUrl}/storage/v1/object/rendered-videos/${safeId}.mp4`, { method: "DELETE", headers: hdr, signal: AbortSignal.timeout(8000) }),
          fetch(`${sbUrl}/storage/v1/object/rendered-videos/bundles/${safeId}.zip`, { method: "DELETE", headers: hdr, signal: AbortSignal.timeout(8000) }),
        ]);
      }
    }
    const leadText = wasAlreadyApproved && (act === "approve" || act === "schedule")
      ? `🔄 Queue #${qid} Rescheduled → ${schedNote}`
      : (act === "approve" || act === "schedule")
        ? `✅ Queue #${qid} Approved & Scheduled → ${schedNote}`
        : act === "post_now"
          ? `⚡ Queue #${qid} Post Now — approved & uploading immediately (~1-2 min).`
          : `Queue #${qid} updated to ${patchBody.status}.`;
    return {
      ok: true,
      queue_id: qid,
      new_status: patchBody.status,
      scheduled_for: patchBody.scheduled_for || null,
      summary: leadText,
      reply_markup: outMarkup,
    };
  }

  if (name === "toggle_setting") {
    const key = String(args.key || "").trim();
    const rawVal = String(args.value ?? "").trim().toLowerCase();
    if (key === "automation_paused") {
      const val = rawVal === "true" || rawVal === "1" || rawVal === "yes";
      const s = await setSystemSetting(env, "automation_paused", val);
      return { ok: s.ok, key, value: val, summary: val ? "Automation PAUSED (local worker + GitHub cron will skip new runs)." : "Automation RESUMED." };
    }
    if (key === "approval_mode") {
      const mode = rawVal === "auto_publish" ? "auto_publish" : (rawVal === "approve_with_timeout" ? "approve_with_timeout" : "approve_first");
      if (mode === "auto_publish" && !ctx.autoPublishConfirmed) {
        return {
          ok: false,
          confirm_required: true,
          key,
          pending_value: "auto_publish",
          summary: "Switching to auto_publish posts future videos publicly without waiting for your tap. Reply 'confirm auto_publish' to enable it.",
        };
      }
      const s = await setSystemSetting(env, "approval_mode", mode);
      return { ok: s.ok, key, value: mode, summary: `approval_mode set to ${mode}.` };
    }
    if (key === "render_policy") {
      const rp = rawVal === "hybrid_auto" ? "hybrid_auto" : "local_only_default";
      const s = await setSystemSetting(env, "render_policy", rp);
      return {
        ok: s.ok,
        key,
        value: rp,
        summary: rp === "local_only_default"
          ? "render_policy set to local_only_default (30-min offline alerts + automatic GitHub Cloud 2D fallback 1h before target slot if no reply)."
          : "render_policy set to hybrid_auto (auto jobs may fail over to GitHub Cloud when laptop is offline outside 04:00-07:15 IST).",
      };
    }
    if (key === "auto_reply_comments") {
      const val = rawVal === "true" || rawVal === "1" || rawVal === "yes";
      const u = await rest(env, "channels?id=gt.0", { method: "PATCH", body: { auto_reply_comments: val, updated_at: new Date().toISOString() } });
      return { ok: u.ok, key, value: val, summary: `auto_reply_comments set to ${val} across connected channels.` };
    }
    return { ok: false, error: `Unknown setting key: ${key}` };
  }

  if (name === "add_design_preference") {
    const note = String(args.note || "").trim().slice(0, 320);
    if (!note) return { ok: false, error: "Empty design note" };
    const prev = await getSystemSetting(env, "custom_design_notes", []);
    const list = Array.isArray(prev) ? prev : [];
    const next = [{ note, added_at: istNow().display, source }, ...list].slice(0, 20);
    const s = await setSystemSetting(env, "custom_design_notes", next);
    return { ok: s.ok, count: next.length, summary: `Saved design preference (${next.length} active notes): "${note}"` };
  }

  if (name === "get_channel_analytics") {
    const plat = ["youtube", "instagram"].includes(args.platform) ? args.platform : "all";
    const filter = plat === "all" ? "" : `&platform=eq.${plat}`;
    const res = await rest(env, `published_videos?select=platform,title,views,likes,comments_count,rank_position,engagement_rate,url,published_at${filter}&order=views.desc&limit=15`);
    if (!res.ok) return { ok: false, error: res.error };
    const rows = Array.isArray(res.data) ? res.data : [];
    const totals = rows.reduce(
      (acc, r) => ({
        views: acc.views + Number(r.views || 0),
        likes: acc.likes + Number(r.likes || 0),
        comments: acc.comments + Number(r.comments_count || 0),
      }),
      { views: 0, likes: 0, comments: 0 }
    );
    const avgEng = rows.length ? Number((rows.reduce((s, r) => s + Number(r.engagement_rate || 0), 0) / rows.length).toFixed(2)) : 0;
    return {
      ok: true,
      platform: plat,
      count: rows.length,
      totals,
      avg_engagement_rate: avgEng,
      top_video: rows[0] || null,
      videos: rows.slice(0, 8),
    };
  }

  if (name === "manage_comments") {
    const act = String(args.action || "list").trim().toLowerCase();
    if (act === "list") {
      const sent = ["positive", "question", "negative", "spam", "neutral"].includes(args.filter_sentiment) ? args.filter_sentiment : "all";
      const sf = sent === "all" ? "" : `&sentiment=eq.${sent}`;
      const res = await rest(env, `comments_inbox?select=id,author_name,comment_text,sentiment,ai_draft_reply,reply_status,fetched_at${sf}&order=fetched_at.desc&limit=20`);
      if (!res.ok) return { ok: false, error: res.error };
      const rows = Array.isArray(res.data) ? res.data : [];
      const breakdown = { positive: 0, question: 0, negative: 0, spam: 0, neutral: 0, pending: 0, replied: 0 };
      for (const r of rows) {
        if (r.sentiment in breakdown) breakdown[r.sentiment]++;
        if (r.reply_status === "replied") breakdown.replied++;
        else if (r.reply_status === "pending" || r.reply_status === "approved") breakdown.pending++;
      }
      return { ok: true, filter: sent, breakdown, comments: rows.slice(0, 8) };
    }
    const cid = Number(args.comment_id || 0);
    if (!cid) return { ok: false, error: "comment_id required" };
    if (act === "ignore") {
      const u = await rest(env, `comments_inbox?id=eq.${cid}`, { method: "PATCH", body: { reply_status: "ignored" } });
      return { ok: u.ok, summary: `Comment #${cid} marked ignored.` };
    }
    const patch = { reply_status: "approved" };
    if (args.reply_text) patch.ai_draft_reply = String(args.reply_text).slice(0, 500);
    const u = await rest(env, `comments_inbox?id=eq.${cid}`, { method: "PATCH", body: patch });
    if (u.ok) await dispatchSocialSync(env, "comments").catch(() => {});
    return { ok: u.ok, summary: `Comment #${cid} reply approved & queued for posting.` };
  }

  if (name === "manage_watchlist") {
    const act = String(args.action || "list").trim().toLowerCase();
    if (act === "scan") {
      const creators = await loadWatchlist(env, rest);
      const ytActive = creators.filter((c) => c.platform === "youtube" && c.enabled !== false).length;
      const disp = await dispatchWatchlistScan(env, { mode: "watchlist" });
      if (!disp.ok) {
        return { ok: false, active_youtube: ytActive, error: disp.error, summary: `❌ Watchlist scan dispatch fail: ${disp.error}` };
      }
      return {
        ok: true,
        active_youtube: ytActive,
        workflow: WATCHLIST_WORKFLOW,
        summary: `YouTube watchlist scan triggered for ${ytActive} active creators. Agar score >= 75 ka koi fresh topic mila toh queue hokar Telegram alert aayega.`,
      };
    }
    if (act === "list") {
      const [creators, igConn] = await Promise.all([loadWatchlist(env, rest), isInstagramConnected(env, rest)]);
      if (!creators.length) {
        return { ok: true, creators: [], ig_connected: igConn, summary: "Watchlist abhi khaali hai. Add karne ke liye bolo: '/watch yt @FactTechz' ya '/watch ig @username'." };
      }
      const ytActive = creators.filter((c) => c.platform === "youtube" && c.enabled !== false).length;
      const lines = creators.map((c, i) => {
        const effSt = c.platform === "instagram" ? (igConn ? "active" : "pending_ig_oauth") : (c.status || "active");
        const aq = c.auto_queue !== false ? "auto" : "alert";
        return `${i + 1}. [${c.platform.toUpperCase()}] ${c.handle} (${effSt}, ${aq}${c.niche ? `, ${c.niche}` : ""})${c.last_video_title ? ` · last: ${String(c.last_video_title).slice(0, 42)}` : ""}`;
      });
      return {
        ok: true,
        creators,
        ig_connected: igConn,
        summary: `Creator Watchlist (${creators.length}):\n${lines.join("\n")}\n\nAll ${ytActive} YouTube RSS feeds are active (Instagram link is NOT required for YouTube tracking).`,
      };
    }
    if (act === "add") {
      const res = await addWatchlistCreator({
        env,
        platform: args.platform || (String(args.handle || "").includes("instagram.com") ? "instagram" : "youtube"),
        handle: args.handle || "",
        niche: args.niche || "",
        auto_queue: args.auto_queue !== false,
        restFn: rest,
      });
      if (!res.ok) return { ok: false, error: res.error, summary: `❌ Watchlist add fail: ${res.error}` };
      const c = res.creator;
      return {
        ok: true,
        creator: c,
        summary: `✅ Added to Watchlist: [${c.platform.toUpperCase()}] ${c.handle} (${c.status})${c.channel_id ? ` · ${c.channel_id}` : ""}${c.status === "pending_ig_oauth" ? "\nNote: YouTube RSS tracking active hai; sirf IG handles ko Instagram account link chahiye." : ""}`,
      };
    }
    if (act === "remove") {
      const res = await removeWatchlistCreator({
        env,
        handle: args.handle || "",
        platform: args.platform || "",
        restFn: rest,
      });
      if (!res.ok) return { ok: false, error: res.error, summary: `❌ Watchlist remove fail: ${res.error}` };
      return { ok: true, removed: res.removed, summary: `🗑️ Removed ${args.handle} from Watchlist.` };
    }
    return { ok: false, error: `Unknown manage_watchlist action: ${act}` };
  }

  if (name === "search_videos") {
    const qRaw = String(args.query || "").trim().toLowerCase();
    const wantStatus = String(args.status || "").trim().toLowerCase();
    const wantNiche = String(args.niche || "").trim().toLowerCase();
    const lim = Math.max(1, Math.min(100, Number(args.limit || 25)));
    const qFilters = [];
    if (wantStatus) qFilters.push(`status=eq.${encodeURIComponent(wantStatus)}`);
    if (wantNiche) qFilters.push(`niche=eq.${encodeURIComponent(wantNiche)}`);
    const filterStr = qFilters.length ? `${qFilters.join("&")}&` : "";
    const [eqR, pvR] = await Promise.all([
      rest(env, `episode_queue?${filterStr}select=id,job_id,topic,niche,status,scheduled_for,error_log,seo_json,edit_instructions,compliance_status,created_at&order=id.desc&limit=150`),
      rest(env, "published_videos?select=queue_id,title,platform,privacy_status,views,url,published_at&order=published_at.desc&limit=80"),
    ]);
    const rows = eqR.ok && Array.isArray(eqR.data) ? eqR.data : [];
    const pubs = pvR.ok && Array.isArray(pvR.data) ? pvR.data : [];
    const pubByQ = new Map();
    for (const p of pubs) {
      if (p.queue_id && !pubByQ.has(Number(p.queue_id))) pubByQ.set(Number(p.queue_id), p);
    }

    const isEvergreenQuery = /\b(evergreen|bank)\b/i.test(qRaw);
    const isTonightQuery = /\b(aaj\s+raat|tonight|last\s+night)\b/i.test(qRaw);
    const tonightCutoffMs = _istToUtcMs(_istParts(Date.now()).y, _istParts(Date.now()).m, _istParts(Date.now()).d, 0, 0) - 4 * 3600000;
    const kwTokens = qRaw
      .replace(/\b(wala|wali|ka|ki|ke|do|de|bhejo|dikhao|sara|saare|all|video|videos|se|bane|hua|the|list|show)\b/gi, " ")
      .split(/\s+/)
      .map((t) => t.trim())
      .filter((t) => t.length >= 2);

    const matched = rows.filter((r) => {
      if (isEvergreenQuery && !isEvergreenReadyRow(r)) return false;
      if (isTonightQuery) {
        const cms = r.created_at ? Date.parse(r.created_at) : 0;
        if (!cms || cms < tonightCutoffMs) return false;
      }
      if (!kwTokens.length || isEvergreenQuery) return true;
      const pv = pubByQ.get(Number(r.id));
      const hay = `${r.topic || ""} ${r.niche || ""} ${r.status || ""} ${r.job_id || ""} ${pv?.title || ""}`.toLowerCase();
      return kwTokens.some((tok) => hay.includes(tok));
    });
    const outRows = matched.slice(0, lim);
    const lines = [
      outRows.length
        ? `🔎 Found ${matched.length} video(s)${qRaw ? ` for "${String(args.query).trim()}"` : ""}${matched.length > outRows.length ? ` (showing ${outRows.length})` : ""}:`
        : `🔎 Koi video nahi mila${qRaw ? ` for "${String(args.query).trim()}"` : ""}.`,
    ];
    for (const r of outRows) {
      const pv = pubByQ.get(Number(r.id));
      const slot = r.scheduled_for ? ` · ${_istParts(Date.parse(r.scheduled_for)).label}` : "";
      const vTag = r.seo_json?.vault_video_msg_id ? " [Vault]" : "";
      const errTag = r.error_log ? ` · err: ${String(r.error_log).slice(0, 60)}` : "";
      const urlTag = pv?.url ? ` · ${pv.url}` : "";
      lines.push(`• #${r.id} [${r.status}${vTag}] (${r.niche || "-"}) ${String(r.topic || "").slice(0, 56)}${slot}${errTag}${urlTag}`);
    }
    const kbRows = [];
    if (outRows.length) {
      const ids = outRows.slice(0, 15).map((r) => r.id).join(",");
      kbRows.push([{ text: `🎬 Send Videos (${Math.min(5, outRows.length)})`, callback_data: `v16_vnext:0:${ids}`.slice(0, 64) }]);
    }
    return {
      ok: true,
      total_matches: matched.length,
      videos: outRows,
      summary: lines.join("\n"),
      reply_markup: kbRows.length ? { inline_keyboard: kbRows } : null,
    };
  }

  if (name === "send_video_to_chat") {
    return executeSendVideoBatch({
      env,
      tgToken: ctx.tgToken || String(env.TELEGRAM_BOT_TOKEN || "").trim(),
      chatId: ctx.chatId || String(env.TELEGRAM_CHAT_ID || "").trim(),
      queueIds: args.queue_ids,
      offset: Number(args.offset || 0),
      restFn: rest,
      fetchFn: ctx.fetchFn || fetch,
    });
  }

  if (name === "get_schedule") {
    const daysAhead = Math.max(1, Math.min(30, Number(args.days_ahead || 14)));
    const nowMs = Date.now();
    const horizonMs = nowMs + daysAhead * 86400000;
    const [schedR, failR, cap] = await Promise.all([
      rest(env, "episode_queue?status=in.(scheduled,approved)&select=id,topic,niche,status,scheduled_for,error_log&order=scheduled_for.asc&limit=100"),
      rest(env, "episode_queue?status=eq.failed&select=id,topic,niche,status,error_log,updated_at,created_at&order=id.desc&limit=15"),
      getDailyPostCap(env, rest),
    ]);
    const schedRows = schedR.ok && Array.isArray(schedR.data) ? schedR.data : [];
    const failRows = failR.ok && Array.isArray(failR.data) ? failR.data : [];
    const overdue = [];
    const byDay = new Map();
    for (const r of schedRows) {
      const ms = r.scheduled_for ? Date.parse(r.scheduled_for) : NaN;
      if (r.status === "scheduled" && Number.isFinite(ms) && ms < nowMs - 15 * 60000) {
        overdue.push(r);
      }
      if (Number.isFinite(ms) && ms > horizonMs) continue;
      const p = Number.isFinite(ms) ? _istParts(ms) : { dateKey: "IMMEDIATE", label: "immediate" };
      if (!byDay.has(p.dateKey)) byDay.set(p.dateKey, []);
      byDay.get(p.dateKey).push({ ...r, _istLabel: p.label });
    }
    const lines = [`📅 Schedule (next ${daysAhead}d · cap ${cap}/day · total ${schedRows.length}):`];
    if (!byDay.size) {
      lines.push("(Abhi koi upcoming scheduled video nahi hai.)");
    } else {
      for (const [dk, list] of [...byDay.entries()].sort()) {
        lines.push("", `📆 ${dk} (${list.length}):`);
        for (const it of list) {
          const ov = it.status === "scheduled" && it.scheduled_for && Date.parse(it.scheduled_for) < nowMs - 15 * 60000 ? " ⚠️ OVERDUE" : "";
          const err = it.error_log ? ` | err: ${String(it.error_log).slice(0, 90)}` : "";
          lines.push(`  • #${it.id} [${it._istLabel} · ${it.status}]${ov} ${String(it.topic || "").slice(0, 52)}${err}`);
        }
      }
    }
    if (overdue.length) {
      lines.push("", `⚠️ Overdue Scheduled (${overdue.length}): ${overdue.map((x) => `#${x.id}${x.error_log ? ` (${String(x.error_log).slice(0, 60)})` : ""}`).join(", ")}`);
    }
    if (failRows.length) {
      lines.push("", `❌ Failed Rows (${failRows.length}):`);
      for (const f of failRows.slice(0, 8)) {
        lines.push(`  • #${f.id}: ${String(f.topic || "").slice(0, 44)} — err: ${String(f.error_log || "(no error_log)").slice(0, 120)}`);
      }
    }
    return { ok: true, scheduled_count: schedRows.length, overdue, failed: failRows, summary: lines.join("\n") };
  }

  if (name === "manage_job") {
    const act = String(args.action || "").trim().toLowerCase();
    const qid = Number(args.queue_id || 0);
    if (!qid) return { ok: false, summary: "Kaunsa job? Exact #ID batao bhai." };
    const rRes = await rest(env, `episode_queue?id=eq.${qid}&select=id,job_id,topic,niche,status,scheduled_for,runner_preference,runner_used,error_log,seo_json&limit=1`);
    const row = rRes.ok && Array.isArray(rRes.data) && rRes.data[0] ? rRes.data[0] : null;
    if (!row) return { ok: false, summary: `Queue #${qid} nahi mila bhai.` };

    if (act === "get_local_path") {
      const pvR = await rest(env, `published_videos?queue_id=eq.${qid}&select=platform,url,privacy_status`);
      const links = pvR.ok && Array.isArray(pvR.data) ? pvR.data.filter((x) => x.url).map((x) => `${x.platform} (${x.privacy_status || "?"}): ${x.url}`) : [];
      const pth = row.job_id ? `boardroom_output\\${row.job_id}` : "(no local folder yet)";
      return {
        ok: true,
        queue_id: qid,
        local_path: pth,
        vault_msg_id: row.seo_json?.vault_video_msg_id || null,
        summary: [
          `📁 Queue #${qid} (${row.status}): ${String(row.topic || "").slice(0, 70)}`,
          `Local: ${pth}`,
          row.seo_json?.vault_video_msg_id ? `Vault msg_id: ${row.seo_json.vault_video_msg_id}` : "Vault msg_id: (not archived)",
          links.length ? `Links: ${links.join(" | ")}` : "",
        ].filter(Boolean).join("\n"),
      };
    }

    const isMutating = ["post_now", "reschedule", "cancel", "retry", "move_to_tomorrow", "approve"].includes(act);
    if (!isMutating) return { ok: false, summary: `Unknown manage_job action: ${act}` };

    if (args.confirmed !== true) {
      if (act === "post_now") return buildV16ConfirmCard(`pn:${qid}`, `⚡ Queue #${qid} abhi publish_due workflow se post kar du? ("${String(row.topic || "").slice(0, 56)}")`);
      if (act === "cancel") return buildV16ConfirmCard(`cn:${qid}`, `🗑️ Queue #${qid} cancel/reject kar du? ("${String(row.topic || "").slice(0, 56)}")`);
      if (act === "approve") return buildV16ConfirmCard(`ap:${qid}`, `✅ Queue #${qid} approve & smart-schedule kar du? ("${String(row.topic || "").slice(0, 56)}")`);
      if (act === "retry") return buildV16ConfirmCard(`rt:${qid}`, `🔁 Queue #${qid} retry (status→pending) kar du? ("${String(row.topic || "").slice(0, 56)}")`);
      if (act === "move_to_tomorrow") return buildV16ConfirmCard(`mt:${qid}`, `📅 Queue #${qid} kal ke slot par shift kar du?`);
      if (act === "reschedule") {
        const parsed = parseScheduleDateIst(String(args.scheduled_for_ist || ""));
        if (parsed.ok) {
          return buildV16ConfirmCard(`rs:${qid}:${parsed.compactDate}:${parsed.compactTime}`, `📅 Queue #${qid} ko ${parsed.istLabel} par reschedule kar du?`);
        }
        return { ok: true, queue_id: qid, ...buildRescheduleMenuPayload(qid) };
      }
    }

    if (act === "post_now") {
      if (String(row.status) === "published") return { ok: false, summary: `⚠️ Queue #${qid} pehle hi published hai.` };
      const upd = await rest(env, `episode_queue?id=eq.${qid}`, { method: "PATCH", body: { status: "approved" } });
      if (!upd.ok) return { ok: false, summary: `❌ Queue #${qid} approve update fail: ${upd.error}` };
      const disp = await dispatchSocialSync(env, "publish_due");
      return {
        ok: true,
        queue_id: qid,
        new_status: "approved",
        dispatched: Boolean(disp?.ok),
        summary: disp?.ok
          ? `⚡ Queue #${qid} approved & GitHub Actions publish_due triggered! (~1–2 min mein live ho jayega, laptop worker ki zaroorat nahi hai.)`
          : `⚠️ Queue #${qid} marked approved, par GH dispatch error (${disp?.error || "GITHUB_PAT missing"}). Next publish_due run mein post hoga.`,
      };
    }
    if (act === "cancel") {
      const upd = await rest(env, `episode_queue?id=eq.${qid}`, { method: "PATCH", body: { status: "rejected", error_log: "Cancelled via Super Brain" } });
      return { ok: upd.ok, queue_id: qid, summary: upd.ok ? `🗑️ Queue #${qid} cancel (rejected) kar diya.` : `❌ Cancel fail: ${upd.error}` };
    }
    if (act === "retry") {
      const safePref = args.runner && ["local", "auto", "github"].includes(args.runner)
        ? args.runner
        : (row.runner_used === "antigravity_local" ? "local" : (row.runner_preference || "local"));
      const upd = await rest(env, `episode_queue?id=eq.${qid}`, {
        method: "PATCH",
        body: { status: "pending", retry_count: 0, error_log: null, claimed_by: null, claimed_at: null, heartbeat_at: null, runner_preference: safePref },
      });
      return { ok: upd.ok, queue_id: qid, runner_preference: safePref, summary: upd.ok ? `🔁 Queue #${qid} retry ke liye pending kar diya (runner=${safePref}).` : `❌ Retry fail: ${upd.error}` };
    }
    if (act === "approve") {
      return executeBrainTool("approve_schedule_or_reject", { queue_id: qid, action: "approve" }, { ...ctx, explicitApproveConfirmed: true });
    }
    if (act === "move_to_tomorrow") {
      const baseMs = row.scheduled_for ? Date.parse(row.scheduled_for) : NaN;
      const oldIst = Number.isFinite(baseMs) ? _istParts(baseMs) : { hh: 19, mm: 30 };
      const tom = _istParts(Date.now() + 86400000);
      return performRescheduleWithCapCheck(env, rest, { queueId: qid, dateKey: tom.dateKey, hh: oldIst.hh, mm: oldIst.mm, overrideCap: false });
    }
    if (act === "reschedule") {
      const parsed = parseScheduleDateIst(String(args.scheduled_for_ist || ""));
      if (!parsed.ok) return { ok: true, queue_id: qid, ...buildRescheduleMenuPayload(qid) };
      return performRescheduleWithCapCheck(env, rest, { queueId: qid, dateKey: parsed.dateKey, hh: parsed.hh, mm: parsed.mm, overrideCap: false });
    }
  }

  if (name === "get_analytics_report") {
    const [pvR, gsRaw] = await Promise.all([
      rest(env, "published_videos?select=queue_id,platform,title,views,likes,comments_count,engagement_rate,privacy_status,url,published_at&order=published_at.desc&limit=40"),
      getSystemSetting(env, "growth_strategy_state", null, rest),
    ]);
    const rows = pvR.ok && Array.isArray(pvR.data) ? pvR.data : [];
    const totals = rows.reduce(
      (a, r) => ({ views: a.views + Number(r.views || 0), likes: a.likes + Number(r.likes || 0), comments: a.comments + Number(r.comments_count || 0) }),
      { views: 0, likes: 0, comments: 0 }
    );
    const privRows = rows.filter((r) => String(r.privacy_status || "").toLowerCase() === "private");
    const gs = gsRaw && typeof gsRaw === "object" ? gsRaw : null;
    const lines = [
      `📊 Analytics Report (${rows.length} synced videos):`,
      `• Totals: ${totals.views} views | ${totals.likes} likes | ${totals.comments} comments`,
    ];
    if (gs) {
      const topN = Array.isArray(gs.top_niches) ? gs.top_niches.map((x) => (typeof x === "string" ? x : x.niche)).filter(Boolean).join(", ") : "";
      const bestSlots = Array.isArray(gs.recommended_slots_ist || gs.best_slots_ist) ? (gs.recommended_slots_ist || gs.best_slots_ist).join(", ") : "";
      if (topN) lines.push(`• Top Niches: ${topN}`);
      if (bestSlots) lines.push(`• Best IST Slots: ${bestSlots}`);
    }
    if (rows.length) {
      lines.push("", "Recent Performance:");
      for (const r of rows.slice(0, 5)) {
        lines.push(`  • #${r.queue_id || "-"} [${r.privacy_status || "?"}] ${r.views || 0} views · ${String(r.title || "").slice(0, 48)}`);
      }
    }
    const kbRows = [];
    if (privRows.length) {
      lines.push("", `🔒 Private YT Videos Pending Public (${privRows.length}):`);
      for (const pr of privRows.slice(0, 5)) {
        lines.push(`  • #${pr.queue_id || "-"}: ${String(pr.title || "").slice(0, 48)}${pr.url ? ` (${pr.url})` : ""}`);
        if (pr.queue_id && kbRows.length < 3) {
          kbRows.push([{ text: `✅ Public Kar Diya / Seen (#${pr.queue_id})`, callback_data: `yt_pub_ack:${pr.queue_id}` }]);
        }
      }
    }
    return {
      ok: true,
      totals,
      private_videos: privRows,
      growth_strategy_state: gs,
      summary: lines.join("\n"),
      reply_markup: kbRows.length ? { inline_keyboard: kbRows } : null,
    };
  }

  if (name === "manage_system") {
    const act = String(args.action || "get_system_state").trim().toLowerCase();
    if (act === "get_system_state") {
      const [paused, cap, rp, am, ec, hc, evR, worker] = await Promise.all([
        getSystemSetting(env, "automation_paused", false, rest),
        getDailyPostCap(env, rest),
        getRenderPolicy(env, rest),
        getSystemSetting(env, "approval_mode", "approve_first", rest),
        getSystemSetting(env, "evergreen_daily_render_cap", 2, rest),
        getSystemSetting(env, "max_heavy_3d_per_day", 1, rest),
        rest(env, "pipeline_events?select=queue_id,stage,progress_pct,message,created_at&order=created_at.desc&limit=12"),
        getLocalWorkerStatus(env, WORKER_ONLINE_MAX_AGE_SEC, rest),
      ]);
      const evs = evR.ok && Array.isArray(evR.data) ? evR.data : [];
      const agentMap = {};
      for (const ev of evs) {
        const msg = String(ev.message || "");
        const m = msg.match(/\b(Super Brain|Growth Agent|Scout Agent|Script Director|Visual Producer|Audio Engineer|Boss QA & Publisher)\b/i);
        if (m && !agentMap[m[1]]) agentMap[m[1]] = `#${ev.queue_id || "-"} ${ev.stage} (${ev.progress_pct}%) ${msg.slice(0, 48)}`;
      }
      const lines = [
        `⚙️ System State (${istNow().display}):`,
        `• automation_paused: ${Boolean(paused)} (publishing via GitHub Actions stays independent!)`,
        `• daily_post_cap: ${cap} | render_policy: ${rp} | approval_mode: ${am}`,
        `• evergreen_daily_render_cap: ${ec} | max_heavy_3d_per_day: ${hc}`,
        `• laptop_worker: ${worker.online ? `ONLINE (${worker.age_sec}s ago)` : `OFFLINE (${worker.reason})`}`,
      ];
      if (Object.keys(agentMap).length) {
        lines.push("", "Live 7-Agent Activity:");
        for (const [k, v] of Object.entries(agentMap)) lines.push(`  • ${k}: ${v}`);
      }
      return { ok: true, paused: Boolean(paused), cap, render_policy: rp, approval_mode: am, worker, agents: agentMap, summary: lines.join("\n") };
    }

    if (act === "pause") {
      if (args.confirmed !== true) return buildV16ConfirmCard("pa:1", "⏸️ Rendering automation pause kar du? (Already-scheduled GH uploads unaffected rahenge.)");
      const s = await setSystemSetting(env, "automation_paused", true);
      return { ok: s.ok, summary: "⏸️ automation_paused = true set kar diya." };
    }
    if (act === "resume") {
      if (args.confirmed !== true) return buildV16ConfirmCard("rm:1", "▶️ Rendering automation resume kar du?");
      const s = await setSystemSetting(env, "automation_paused", false);
      return { ok: s.ok, summary: "▶️ automation_paused = false (resumed!)." };
    }
    if (act === "trigger_publish_due") {
      if (args.confirmed !== true) return buildV16ConfirmCard("tp:1", "🚀 GitHub Actions social_sync_and_publish.yml (mode=publish_due) abhi trigger kar du?");
      const disp = await dispatchSocialSync(env, "publish_due");
      return { ok: Boolean(disp?.ok), summary: disp?.ok ? "🚀 publish_due triggered on GitHub Actions!" : `❌ Dispatch fail: ${disp?.error || "GITHUB_PAT missing"}` };
    }
    if (act === "update_setting") {
      const k = String(args.key || "").trim();
      const rawV = String(args.value ?? "").trim();
      if (!V16_SETTING_ALLOWLIST.has(k)) {
        return { ok: false, summary: `❌ "${k}" allowlist mein nahi hai. Allowed: ${[...V16_SETTING_ALLOWLIST].join(", ")}` };
      }
      let typedV = rawV;
      if (["daily_post_cap", "evergreen_daily_render_cap", "max_heavy_3d_per_day"].includes(k)) {
        const n = Number(rawV);
        if (!Number.isFinite(n) || n < 0 || n > 15) return { ok: false, summary: `❌ Invalid number for ${k}: ${rawV}` };
        typedV = Math.floor(n);
      } else if (k === "render_policy") {
        typedV = rawV === "hybrid_auto" ? "hybrid_auto" : "local_only_default";
      } else if (k === "approval_mode") {
        typedV = ["approve_first", "approve_with_timeout", "auto_publish"].includes(rawV) ? rawV : "approve_first";
      }
      if (args.confirmed !== true) {
        const sk = SETTING_SHORT_KEY[k] || k;
        const sv = VAL_TO_SHORT[String(typedV)] || String(typedV);
        return buildV16ConfirmCard(`st:${sk}:${sv}`, `⚙️ Setting update kar du: ${k} → ${typedV}?`);
      }
      const s = await setSystemSetting(env, k, typedV);
      return { ok: s.ok, key: k, value: typedV, summary: s.ok ? `✅ ${k} = ${typedV} update ho gaya.` : `❌ Update fail: ${s.error}` };
    }
    return { ok: false, summary: `Unknown manage_system action: ${act}` };
  }

  return { ok: false, error: `Unknown tool: ${name}` };
}

// ---------------------------------------------------------------------------
// Inline Callback Button Handler (Telegram)
// ---------------------------------------------------------------------------
export async function handleEpisodeCallbackAction({ env, queueId, action, sbRestFn = null }) {
  const act = String(action || "").trim().toLowerCase();
  const cbCtx = { env, source: "telegram", explicitDestructiveConfirmed: true, explicitApproveConfirmed: true, sbRestFn: sbRestFn || sbRest };
  if (act === "approve" || act === "schedule") {
    return executeBrainTool("approve_schedule_or_reject", { queue_id: queueId, action: act }, cbCtx);
  }
  if (act === "unapprove") return performUnapproveHold(env, cbCtx.sbRestFn, queueId);
  if (act === "post_now") {
    return executeBrainTool("approve_schedule_or_reject", { queue_id: queueId, action: "post_now" }, cbCtx);
  }
  if (act === "reject") return executeBrainTool("approve_schedule_or_reject", { queue_id: queueId, action: "reject" }, cbCtx);
  if (act === "edit") return executeBrainTool("approve_schedule_or_reject", { queue_id: queueId, action: "request_edit" }, cbCtx);
  return { ok: false, error: `Unknown callback action: ${act}` };
}

function buildConversationTurns(historyRows, currentUserText, maxTurns = 35) {
  const merged = [];
  const pushTurn = (role, text) => {
    const t = String(text || "").trim();
    if (!t) return;
    if (merged.length && merged[merged.length - 1].role === role) {
      merged[merged.length - 1].text += `\n${t}`;
    } else {
      merged.push({ role, text: t });
    }
  };
  for (const h of (historyRows || []).slice(-maxTurns)) {
    const ts = h?.created_at ? String(h.created_at).slice(11, 16) : "";
    const tag = ts ? `[${ts} UTC] ` : "";
    if (h?.role === "assistant") {
      pushTurn("model", `${tag}${String(h.content || "").slice(0, 700)}`);
    } else if (h?.role === "tool") {
      pushTurn("user", `${tag}[TOOL_LOG] ${String(h.content || "").slice(0, 500)}`);
    } else {
      pushTurn("user", `${tag}${String(h.content || "").slice(0, 700)}`);
    }
  }
  pushTurn("user", currentUserText);
  return merged;
}

// ---------------------------------------------------------------------------
// Gemini Native Function Calling + Groq Fallback
// ---------------------------------------------------------------------------
async function callGeminiWithTools(env, systemPrompt, historyRows, userText) {
  const keys = getGeminiKeys(env);
  if (!keys.length) return { ok: false, error: "no_gemini_key" };

  const turns = buildConversationTurns(historyRows, userText, 35);
  const contents = turns.map((t) => ({ role: t.role, parts: [{ text: t.text }] }));

  const models = ["gemini-3.5-flash-lite", "gemini-flash-lite-latest", "gemini-flash-latest"];
  const errs = [];
  for (const model of models) {
    for (const key of keys.slice(0, 2)) {
      try {
        const r = await fetch(
          `https://generativelanguage.googleapis.com/v1beta/models/${model}:generateContent?key=${encodeURIComponent(key)}`,
          {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            signal: AbortSignal.timeout(12000),
            body: JSON.stringify({
              systemInstruction: { parts: [{ text: systemPrompt }] },
              contents,
              tools: [{ functionDeclarations: TOOL_DECLARATIONS }],
              generationConfig: { temperature: 0.4, maxOutputTokens: 1000 },
            }),
          }
        );
        if (!r.ok) {
          errs.push(`${model}:HTTP_${r.status}`);
          continue;
        }
        const d = await r.json();
        const parts = d?.candidates?.[0]?.content?.parts || [];
        const fnPart = parts.find((p) => p?.functionCall?.name);
        const textPart = parts.filter((p) => p?.text).map((p) => p.text).join("\n").trim();
        return {
          ok: true,
          provider: `gemini:${model}`,
          functionCall: fnPart ? fnPart.functionCall : null,
          text: textPart,
        };
      } catch {
        errs.push(`${model}:net_err`);
      }
    }
  }
  return { ok: false, error: errs.join(",") || "gemini_failed" };
}

async function callGroqFallback(env, systemPrompt, historyRows, userText) {
  const key = String(env.GROQ_API_KEY || "").trim();
  if (!key) return { ok: false, error: "no_groq_key" };
  try {
    const turns = buildConversationTurns(historyRows, userText, 35);
    const messages = [
      {
        role: "system",
        content:
          `${systemPrompt}\nReturn STRICT JSON ONLY: {"reply":"...","tool":null|{"name":"<tool_name>","args":{...}}}.\n` +
          `Available tools: ${TOOL_DECLARATIONS.map((t) => t.name).join(", ")}.`,
      },
      ...turns.map((t) => ({ role: t.role === "model" ? "assistant" : "user", content: t.text })),
    ];
    const r = await fetch("https://api.groq.com/openai/v1/chat/completions", {
      method: "POST",
      headers: { Authorization: `Bearer ${key}`, "Content-Type": "application/json" },
      signal: AbortSignal.timeout(12000),
      body: JSON.stringify({
        model: "openai/gpt-oss-120b",
        temperature: 0.4,
        max_tokens: 900,
        response_format: { type: "json_object" },
        messages,
      }),
    });
    if (!r.ok) return { ok: false, error: `groq:HTTP_${r.status}` };
    const d = await r.json();
    const raw = d?.choices?.[0]?.message?.content || "{}";
    const parsed = JSON.parse(raw);
    return {
      ok: true,
      provider: "groq:gpt-oss-120b",
      functionCall: parsed.tool?.name ? { name: parsed.tool.name, args: parsed.tool.args || {} } : null,
      text: String(parsed.reply || ""),
    };
  } catch (err) {
    return { ok: false, error: `groq:${String(err?.message || err).slice(0, 60)}` };
  }
}

function summarizeToolResultForUser(toolName, res) {
  if (!res || typeof res !== "object") return "Done.";
  if (res.summary) return res.summary;
  if (!res.ok) return `Action failed: ${res.error || "unknown error"}`;
  if (toolName === "get_live_status") {
    const claimed = Array.isArray(res.claimed_jobs) ? res.claimed_jobs : (res.active_job ? [res.active_job] : []);
    const pendingRows = Array.isArray(res.pending_jobs) ? res.pending_jobs : [];
    const awaitingRows = Array.isArray(res.awaiting_jobs) ? res.awaiting_jobs : [];
    const ev = (res.latest_events || [])[0];
    const cnt = Object.entries(res.counts || {}).map(([k, v]) => `${k}:${v}`).join(", ") || "empty";
    // NEVER falsely print OFFLINE/sleep help when a claimed_local render is actively running!
    const isRendering = claimed.some((r) => r.status === "claimed_local" || r.status === "claimed_gh");
    const wLine = isRendering
      ? `Worker: RENDERING (${claimed.map((r) => `#${r.id}`).join(", ")})`
      : (res.local_worker?.online ? `Worker: ONLINE (${res.local_worker.age_sec}s ago)` : `Worker: ${res.local_worker?.hibernating ? "SLEEP WINDOW" : "OFFLINE"}\n${LOCAL_WORKER_OFFLINE_HELP}`);
    const lines = [
      `Status (${res.time_ist}) | Paused: ${res.automation_paused} | Policy: ${res.render_policy || "local_only_default"}`,
      wLine,
      claimed.length ? `🎬 Rendering (${claimed.length}):\n${claimed.map((r) => `  • #${r.id} [${r.status}] ${String(r.topic || "").slice(0, 62)}`).join("\n")}` : `🎬 Rendering: None`,
      pendingRows.length ? `⏳ Pending (${pendingRows.length}):\n${pendingRows.map((r) => `  • #${r.id} [${r.runner_preference || "auto"}] ${String(r.topic || "").slice(0, 62)}`).join("\n")}` : `⏳ Pending: 0`,
      awaitingRows.length ? `👀 Awaiting Approval (${awaitingRows.length}):\n${awaitingRows.map((r) => `  • #${r.id} [${r.compliance_status || "REVIEW"}] ${String(r.topic || "").slice(0, 62)}`).join("\n")}` : `👀 Awaiting Approval: 0`,
      ev ? `Latest Event: #${ev.queue_id || "-"} ${ev.stage} (${ev.progress_pct}%) — ${ev.message}` : "Latest Event: (none)",
      `Totals: ${cnt}`,
    ];
    return lines.join("\n");
  }
  if (toolName === "get_channel_analytics") {
    if (!res.count) return `No published videos synced yet for ${res.platform}.`;
    const top = res.top_video;
    return [
      `Analytics (${res.platform} | ${res.count} videos)`,
      `Totals: ${res.totals.views} views | ${res.totals.likes} likes | ${res.totals.comments} comments | Avg Eng: ${res.avg_engagement_rate}%`,
      top ? `Top #${top.rank_position || 1}: "${top.title}" (${top.views} views)` : "",
    ].filter(Boolean).join("\n");
  }
  if (toolName === "manage_comments") {
    const b = res.breakdown || {};
    const head = `Comments (${res.filter}): pos=${b.positive || 0}, q=${b.question || 0}, neg=${b.negative || 0}, spam=${b.spam || 0} | pending=${b.pending || 0}, replied=${b.replied || 0}`;
    const lines = (res.comments || []).slice(0, 5).map((c) => `• #${c.id} [${c.sentiment}/${c.reply_status}] ${c.author_name}: ${String(c.comment_text || "").slice(0, 80)}`);
    return [head, ...lines].join("\n");
  }
  if (typeof res.text === "string" && res.text.trim()) return res.text;
  if (typeof res.message === "string" && res.message.trim()) return res.message;
  if (typeof res.error === "string" && res.error.trim()) return `Action failed: ${res.error}`;
  return "Done bhai! Update ho gaya.";
}

// ---------------------------------------------------------------------------
// Short-Confirmation Resolver (STRICT: NEVER fires on "Ok" or status lines!)
// ---------------------------------------------------------------------------
export function detectShortConfirmAction(userMsg, historyRows) {
  const clean = String(userMsg || "").trim();
  if (isPureAcknowledgment(clean)) return null;
  if (!SHORT_CONFIRM_RE.test(clean)) return null;
  const lastAssistant = [...(historyRows || [])].reverse().find((h) => h?.role === "assistant" && String(h.content || "").trim());
  if (!lastAssistant) return null;
  const txt = String(lastAssistant.content || "");
  // Only confirm when the assistant actually ASKED/OFFERED an action (never raw status readouts!).
  const looksLikeOffer = /\?|\b(kya main|should i|chahte ho|kar du|bhej du|confirm)\b/i.test(txt);
  if (!looksLikeOffer) return null;
  const idMatch = txt.match(/(?:job|queue)\s*#?\s*(\d{1,6})/i) || txt.match(/#(\d{1,6})\b/);
  const jobId = idMatch ? Number(idMatch[1]) : 0;

  if (/\bconfirm\s+auto[_\s-]?publish\b/i.test(txt)) {
    return { tool: "toggle_setting", args: { key: "approval_mode", value: "auto_publish" }, confirmAutoPublish: true };
  }
  // Never trigger cancel_job or pause from a bare confirmation word — require explicit destructive intent!
  if (/(github|cloud|switch.*github|run on github)/i.test(txt) && jobId > 0) {
    return { tool: "update_job_runner", args: { job_id: jobId, runner_preference: "github" } };
  }
  return null;
}

async function fetchLivePipelineSnapshot(env, rest) {
  const [activeRes, schedRes, failedRes, recentRes, evRes, pausedRes, modeRes, rpRes, capRes, gsRes, worker] = await Promise.all([
    rest(env, "episode_queue?status=in.(pending,claimed_local,claimed_gh,awaiting_approval)&select=id,status,niche,runner_preference,runner_used,topic,error_log,created_at&order=id.asc&limit=50"),
    rest(env, "episode_queue?status=in.(scheduled,approved)&select=id,status,niche,topic,scheduled_for,error_log&order=scheduled_for.asc&limit=40"),
    rest(env, "episode_queue?status=eq.failed&select=id,status,niche,topic,error_log,created_at&order=id.desc&limit=10"),
    rest(env, "episode_queue?select=id,status,niche,runner_preference,runner_used,topic,error_log,created_at&order=created_at.desc&limit=8"),
    rest(env, "pipeline_events?select=queue_id,stage,progress_pct,message,created_at&order=created_at.desc&limit=10"),
    rest(env, "system_settings?key=eq.automation_paused&select=value_json&limit=1"),
    rest(env, "system_settings?key=eq.approval_mode&select=value_json&limit=1"),
    rest(env, "system_settings?key=eq.render_policy&select=value_json&limit=1"),
    getDailyPostCap(env, rest),
    rest(env, "system_settings?key=eq.growth_strategy_state&select=value_json&limit=1"),
    getLocalWorkerStatus(env, WORKER_ONLINE_MAX_AGE_SEC, rest),
  ]);
  const activeRows = activeRes.ok && Array.isArray(activeRes.data) ? activeRes.data : [];
  const schedRows = schedRes.ok && Array.isArray(schedRes.data) ? schedRes.data : [];
  const failedRows = failedRes.ok && Array.isArray(failedRes.data) ? failedRes.data : [];
  const recentRows = recentRes.ok && Array.isArray(recentRes.data) ? recentRes.data : [];
  const seen = new Set();
  const jobs = [];
  for (const r of [...activeRows, ...schedRows, ...failedRows, ...recentRows]) {
    if (r?.id == null || seen.has(r.id)) continue;
    seen.add(r.id);
    jobs.push(r);
  }
  const events = evRes.ok && Array.isArray(evRes.data) ? evRes.data : [];
  const paused = pausedRes.ok && pausedRes.data?.[0] ? Boolean(pausedRes.data[0].value_json) : false;
  const approvalMode = modeRes.ok && modeRes.data?.[0] ? String(modeRes.data[0].value_json) : "approve_first";
  const renderPolicy = rpRes.ok && rpRes.data?.[0]?.value_json === "hybrid_auto" ? "hybrid_auto" : "local_only_default";
  const growthState = gsRes.ok && gsRes.data?.[0]?.value_json && typeof gsRes.data[0].value_json === "object" ? gsRes.data[0].value_json : null;
  return { jobs, activeRows, schedRows, failedRows, recentRows, events, paused, approvalMode, renderPolicy, dailyPostCap: capRes, growthState, worker };
}

function _extractNewsTopicFromReply(replyText) {
  const clean = String(replyText || "").replace(/\s+/g, " ").trim();
  const stripped = clean
    .replace(/^(?:🚨|🔥|⚡|📰|URGENT\s*BREAKING|BREAKING\s*NEWS|NEWS\s*PULSE)[:\s\-–—]*/i, "")
    .replace(/\[(?:SKIP|QUEUE)\].*$/i, "")
    .trim();
  return stripped.slice(0, 140);
}

// ---------------------------------------------------------------------------
// Main Entrypoint: Unified Conversational AI Brain
// ---------------------------------------------------------------------------
export async function runSharedBrain({ env, source = "telegram", userText = "", replyTo = null, origin = "", sbRestFn = null, tgToken = "", chatId = "", fetchFn = fetch }) {
  const msg = String(userText || "").trim();
  if (!msg) return { ok: false, reply: "Kuch likho bhai!", tool_used: "", provider: "guard" };

  const src = source === "telegram" ? "telegram" : "web_ui";
  const rest = sbRestFn || sbRest;
  const promptText = formatPromptWithReply(msg, replyTo);
  const ctx = {
    env,
    source: src,
    origin,
    sbRestFn: rest,
    tgToken: tgToken || String(env.TELEGRAM_BOT_TOKEN || "").trim(),
    chatId: chatId || String(env.TELEGRAM_CHAT_ID || "").trim(),
    fetchFn,
    replyTo,
    rawUserText: msg,
    explicitDestructiveConfirmed: false,
    autoPublishConfirmed: /\bconfirm\s+auto[_\s-]?publish\b/i.test(msg),
  };

  // Instant slash shortcuts (zero LLM latency)
  const low = msg.toLowerCase();
  if (low === "/status" || low === "/health") {
    const res = await executeBrainTool("get_live_status", {}, ctx);
    const reply = summarizeToolResultForUser("get_live_status", res);
    await appendChatHistory(env, src, "user", promptText, rest);
    await appendChatHistory(env, src, "assistant", reply, rest);
    return { ok: true, reply, tool_used: "get_live_status", tool_result: res, provider: "shortcut" };
  }
  if (low === "/bank") {
    const bOut = await buildEvergreenBankPayload(env, 0, rest);
    await appendChatHistory(env, src, "user", promptText, rest);
    await appendChatHistory(env, src, "assistant", bOut.text, rest);
    return { ok: true, reply: bOut.text, reply_markup: bOut.reply_markup, tool_used: "evergreen_bank", tool_result: bOut, provider: "shortcut" };
  }
  // Reply-To Context Guard: if user replies to a bot alert WITHOUT queue_id (e.g. URGENT BREAKING) asking to render on GitHub/local,
  // NEVER mutate an unrelated pending job (#53 etc.) — offer confirmation buttons to queue THAT topic!
  const RENDER_DIRECTIVE_RE = /\b(github|cloud|gh|local|laptop|antigravity)\b.*\b(render|bana|bna|run|kar|kro|karo|chalao)\b|\b(render|bana|bna|chalao)\b.*\b(github|cloud|gh|local|laptop|antigravity)\b/i;
  if (replyTo && String(replyTo.text || "").trim() && RENDER_DIRECTIVE_RE.test(msg)) {
    const explicitMsgId = extractTargetQueueId(msg, null, []);
    const replyQid = extractTargetQueueId("", replyTo, []);
    if (!explicitMsgId && !replyQid) {
      const topicGuess = _extractNewsTopicFromReply(replyTo.text);
      const wantGh = GH_OVERRIDE_RE.test(msg);
      const tok = Math.random().toString(36).slice(2, 8);
      const prev = (await getSystemSetting(env, "tg_pending_reply_actions", {}, rest)) || {};
      const next = { ...(typeof prev === "object" ? prev : {}), [tok]: { topic: topicGuess, niche: detectNicheHeuristic(topicGuess), ts: Date.now() } };
      await setSystemSetting(env, "tg_pending_reply_actions", next).catch(() => {});
      const reply = `Is alert mein koi queue #ID nahi tha, isliye maine kisi purane job ko touch nahi kiya.\nKya "${topicGuess.slice(0, 90)}" ko naya job bana kar ${wantGh ? "GitHub Cloud" : "Local 3D"} par queue kar du?`;
      const markup = {
        inline_keyboard: [[
          { text: wantGh ? "⚡ Haan, GitHub par queue karo" : "💻 Haan, Local par queue karo", callback_data: `v16_ok:qt:${tok}:${wantGh ? "gh" : "lo"}` },
          { text: "❌ Cancel", callback_data: `v16_no:qt:${tok}` },
        ]],
      };
      await appendChatHistory(env, src, "user", promptText, rest);
      await appendChatHistory(env, src, "assistant", reply, rest);
      return { ok: true, reply, reply_markup: markup, tool_used: "reply_context_guard", provider: "guard" };
    }
  }
  // Explicit 'approve #ID' text shortcut (strictly requires explicit ID)
  const expApproveMatch = msg.match(/^approve\s*#?(\d{1,6})[.!\s]*$/i);
  if (expApproveMatch) {
    ctx.explicitApproveConfirmed = true;
    const res = await executeBrainTool("approve_schedule_or_reject", { queue_id: Number(expApproveMatch[1]), action: "approve" }, ctx);
    const reply = summarizeToolResultForUser("approve_schedule_or_reject", res);
    await appendChatHistory(env, src, "user", promptText, rest);
    await appendChatHistory(env, src, "assistant", reply, rest);
    return { ok: true, reply, reply_markup: res.reply_markup || null, tool_used: "approve_schedule_or_reject", tool_result: res, provider: "explicit_approve" };
  }
  // Deterministic generic-start guard: NEVER create a blank/new job when pending/rendering exists
  const GENERIC_START_RE = /^(?:please\s+)?(?:start(?:\s+(?:kro|karo|krdo|kardo))?(?:\s+video\s+b(?:a)?nana)?|video\s+b(?:a)?nao|b(?:a)?nao|chalu\s+karo|shuru\s+karo)[!.?\s]*$/i;
  if (GENERIC_START_RE.test(msg)) {
    const qRes = await rest(env, "episode_queue?status=in.(claimed_local,claimed_gh,pending,awaiting_approval)&select=id,status,topic,runner_preference&order=id.asc&limit=20");
    const open = qRes.ok && Array.isArray(qRes.data) ? qRes.data : [];
    const rendering = open.filter((r) => r.status === "claimed_local" || r.status === "claimed_gh");
    const pend = open.filter((r) => r.status === "pending");
    let reply = "";
    if (rendering.length || pend.length) {
      const parts = ["Naya job nahi banaya — queue mein pehle se active/pending kaam hai:"];
      if (rendering.length) parts.push("🎬 Rendering:\n" + rendering.map((r) => `  • #${r.id} [${r.status}] ${String(r.topic || "").slice(0, 62)}`).join("\n"));
      if (pend.length) parts.push("⏳ Pending:\n" + pend.map((r) => `  • #${r.id} [${r.runner_preference || "auto"}] ${String(r.topic || "").slice(0, 62)}`).join("\n"));
      reply = parts.join("\n");
    } else {
      reply = "Abhi koi claimed/pending video nahi hai. Kaunsa topic par video banana hai? Topic ya YouTube/IG link bhejo (ya /trend dabao).";
    }
    await appendChatHistory(env, src, "user", promptText, rest);
    await appendChatHistory(env, src, "assistant", reply, rest);
    return { ok: true, reply, tool_used: "generic_start_guard", provider: "guard" };
  }
  // Deterministic read/fetch routing for Evergreen Bank / video-list phrases (NEVER hijack into reschedule!)
  const READ_FETCH_RE = /\b(list|show|do|bhejo|dikhao|location|videos?|sara|saare|kab\s+hai|schedule\s+dikhao|schedule\s+batao)\b/i;
  const RESCHED_MUTATION_RE = /\b(reschedule|re-?schedule|shift|move|postpone|time\s+badlo|slot\s+badlo|schedule\s+(?:it|this|kar|kro|karo))\b/i;
  if (/\b(evergreen|bank)\b/i.test(msg) && READ_FETCH_RE.test(msg) && !RESCHED_MUTATION_RE.test(msg)) {
    const bOut = await buildEvergreenBankPayload(env, 0, rest);
    await appendChatHistory(env, src, "user", promptText, rest);
    await appendChatHistory(env, src, "assistant", bOut.text, rest);
    return { ok: true, reply: bOut.text, reply_markup: bOut.reply_markup, tool_used: "search_videos", tool_result: bOut, provider: "bank_read_guard" };
  }
  // Deterministic status query guard (lists ALL claimed/pending/awaiting_approval; never says offline while rendering)
  const STATUS_QUERY_RE = /^(?:hua\s+nhi|hua\s+nahi|kya\s+hua|avi\s+tak|abhi\s+tak|status|update|progress|kitna\s+hua|video\s+hua)\b|\b(?:hua\s+nhi\s+kya|hua\s+nahi\s+kya|avi\s+tak\s+nhi|abhi\s+tak\s+nahi)\b/i;
  if (STATUS_QUERY_RE.test(msg) && !/\b(?:reschedule|approve|cancel|reject|post\s+now)\b/i.test(msg)) {
    const res = await executeBrainTool("get_live_status", {}, ctx);
    const reply = summarizeToolResultForUser("get_live_status", res);
    await appendChatHistory(env, src, "user", promptText, rest);
    await appendChatHistory(env, src, "assistant", reply, rest);
    return { ok: true, reply, tool_used: "get_live_status", tool_result: res, provider: "status_guard" };
  }
  // Deterministic reschedule guard: ONLY triggers on EXPLICIT mutation verbs (never on list/show/do/bhejo/dikhao/kab hai!)
  if (RESCHED_MUTATION_RE.test(msg) && !/^\s*(?:\/make|\/trend|\/force_gh|make\s+video|video\s+banao)\b/i.test(msg) && !(READ_FETCH_RE.test(msg) && !/\b(reschedule|re-?schedule|shift|move|postpone|time\s+badlo|slot\s+badlo)\b/i.test(msg))) {
    const qAll = await rest(env, "episode_queue?status=in.(scheduled,approved,awaiting_approval)&select=id,status,topic,scheduled_for,seo_json&order=id.desc&limit=40");
    const rows = qAll.ok && Array.isArray(qAll.data) ? qAll.data : [];
    const targetId = extractTargetQueueId(msg, replyTo, rows);
    if (!targetId) {
      const schedRows = rows.filter((r) => r.status === "scheduled" || r.status === "approved").slice(0, 6);
      const waitRows = rows.filter((r) => r.status === "awaiting_approval").slice(0, 4);
      const kbRows = [];
      for (const r of schedRows) {
        const dtLbl = r.scheduled_for ? _istParts(Date.parse(r.scheduled_for)).dateKey.slice(5) : "";
        kbRows.push([{ text: `📅 #${r.id} (${dtLbl}) ${String(r.topic || "").slice(0, 28)}`, callback_data: `eq_resched_menu:${r.id}` }]);
      }
      for (const r of waitRows) {
        kbRows.push([{ text: `🔒 #${r.id} [Unapproved] ${String(r.topic || "").slice(0, 24)}`, callback_data: `eq_need_approve:${r.id}` }]);
      }
      const reply = [
        "Kaunsa video reschedule karna hai? (Chupchap kisi video ko approve/schedule nahi kar raha.)",
        schedRows.length ? `Scheduled: ${schedRows.map((r) => `#${r.id}`).join(", ")}` : "Scheduled: (none)",
        waitRows.length ? `Unapproved (pehle Approve dabana hoga): ${waitRows.map((r) => `#${r.id}`).join(", ")}` : "",
      ].filter(Boolean).join("\n");
      await appendChatHistory(env, src, "user", promptText, rest);
      await appendChatHistory(env, src, "assistant", reply, rest);
      return { ok: true, reply, reply_markup: kbRows.length ? { inline_keyboard: kbRows } : null, tool_used: "reschedule_disambiguate", provider: "reschedule_guard" };
    }
    const parsedDt = parseScheduleDateIst(msg);
    let out;
    if (parsedDt.ok) {
      out = await performRescheduleWithCapCheck(env, rest, { queueId: targetId, dateKey: parsedDt.dateKey, hh: parsedDt.hh, mm: parsedDt.mm, overrideCap: false });
    } else {
      const targetRow = rows.find((r) => Number(r.id) === targetId);
      if (targetRow && targetRow.status === "awaiting_approval") {
        out = {
          ok: false,
          blocked_reason: "needs_approval_first",
          summary: `🔒 Queue #${targetId} abhi awaiting_approval (unapproved) hai. Reschedule se pehle Approve dabao.`,
          reply_markup: { inline_keyboard: [[{ text: `✅ Approve #${targetId}`, callback_data: `eq_approve:${targetId}` }, { text: "❌ Cancel", callback_data: `eq_rcan:${targetId}` }]] },
        };
      } else {
        const menu = buildRescheduleMenuPayload(targetId);
        out = { ok: true, summary: menu.text, reply_markup: menu.reply_markup };
      }
    }
    const reply = out.summary || "Done.";
    await appendChatHistory(env, src, "user", promptText, rest);
    await appendChatHistory(env, src, "assistant", reply, rest);
    return { ok: true, reply, reply_markup: out.reply_markup || null, tool_used: "reschedule_guard", tool_result: out, provider: "reschedule_guard" };
  }
  if (low === "/pause") {
    ctx.explicitDestructiveConfirmed = true;
    const res = await executeBrainTool("toggle_setting", { key: "automation_paused", value: "true" }, ctx);
    const reply = summarizeToolResultForUser("toggle_setting", res);
    await appendChatHistory(env, src, "user", promptText, rest);
    await appendChatHistory(env, src, "assistant", reply, rest);
    return { ok: true, reply, tool_used: "toggle_setting", tool_result: res, provider: "shortcut" };
  }
  if (low === "/resume") {
    const res = await executeBrainTool("toggle_setting", { key: "automation_paused", value: "false" }, ctx);
    const reply = summarizeToolResultForUser("toggle_setting", res);
    await appendChatHistory(env, src, "user", promptText, rest);
    await appendChatHistory(env, src, "assistant", reply, rest);
    return { ok: true, reply, tool_used: "toggle_setting", tool_result: res, provider: "shortcut" };
  }
  if (WATCHLIST_SCAN_RE.test(msg)) {
    const res = await executeBrainTool("manage_watchlist", { action: "scan" }, ctx);
    const reply = summarizeToolResultForUser("manage_watchlist", res);
    await appendChatHistory(env, src, "user", promptText, rest);
    await appendChatHistory(env, src, "assistant", reply, rest);
    return { ok: true, reply, tool_used: "manage_watchlist", tool_result: res, provider: "shortcut" };
  }

  // HARD ACKNOWLEDGMENT GUARD: Pure reactions ("Ok", "Thanks", "👍", etc.) NEVER invoke any tool!
  if (isPureAcknowledgment(msg)) {
    const snap = await fetchLivePipelineSnapshot(env, rest);
    const active = snap.jobs.find((j) => j.status === "claimed_local" || j.status === "claimed_gh");
    const ackReply = active
      ? `Done bhai, #${active.id} (${active.status}) chal raha hai — jaise hi update aayega bata dunga.`
      : "Theek hai bhai, jaise hi koi update aayega ya naya kaam ho bata dena.";
    await appendChatHistory(env, src, "user", promptText, rest);
    await appendChatHistory(env, src, "assistant", ackReply, rest);
    return { ok: true, reply: ackReply, tool_used: "", tool_result: null, provider: "ack_guard" };
  }

  const [history, snap] = await Promise.all([
    loadChatHistory(env, 20, rest),
    fetchLivePipelineSnapshot(env, rest),
  ]);

  // Narrow explicit offer confirmation (never cancels/pauses, never fires on "Ok" or status lines!)
  const confirmAction = detectShortConfirmAction(msg, history);
  if (confirmAction) {
    if (confirmAction.confirmAutoPublish) ctx.autoPublishConfirmed = true;
    await appendChatHistory(env, src, "user", promptText, rest);
    const toolResult = await executeBrainTool(confirmAction.tool, confirmAction.args, ctx);
    await appendChatHistory(env, src, "tool", `${confirmAction.tool} -> ${sanitizeForLog(toolResult)}`, rest);
    const reply = summarizeToolResultForUser(confirmAction.tool, toolResult);
    await appendChatHistory(env, src, "assistant", reply, rest);
    return { ok: true, reply, reply_markup: toolResult?.reply_markup || null, tool_used: confirmAction.tool, tool_result: toolResult, provider: "short_confirm" };
  }

  const fmtJob = (j) => `#${j.id} [${j.status}|pref=${j.runner_preference || "-"}|used=${j.runner_used || "-"}|${j.niche || "-"}] ${String(j.topic || "").slice(0, 64)}${j.error_log ? ` (error_log=${String(j.error_log).slice(0, 96)})` : ""}`;
  const fmtSched = (j) => {
    const slot = j.scheduled_for ? _istParts(Date.parse(j.scheduled_for)).label : "immediate";
    const ov = j.status === "scheduled" && j.scheduled_for && Date.parse(j.scheduled_for) < Date.now() - 15 * 60000 ? " OVERDUE" : "";
    return `#${j.id} [${slot} · ${j.status}${ov}] ${String(j.topic || "").slice(0, 56)}${j.error_log ? ` (error_log=${String(j.error_log).slice(0, 96)})` : ""}`;
  };
  const activeLine = (snap.activeRows || []).length
    ? snap.activeRows.map(fmtJob).join("\n  ")
    : "(none)";
  const schedLine = (snap.schedRows || []).length
    ? snap.schedRows.map(fmtSched).join("\n  ")
    : "(none)";
  const failLine = (snap.failedRows || []).length
    ? snap.failedRows.map(fmtJob).join("\n  ")
    : "(none)";
  const growthLine = snap.growthState
    ? JSON.stringify(snap.growthState).slice(0, 280)
    : "(not computed yet)";
  const eventsLine = snap.events.length
    ? snap.events
        .map((e) => `#${e.queue_id || "-"} ${e.stage} ${e.progress_pct}% (${String(e.created_at || "").slice(11, 16)} UTC): ${String(e.message || "").slice(0, 72)}`)
        .join("\n  ")
    : "(none)";
  const wLine = snap.worker.online
    ? `ONLINE (${snap.worker.age_sec}s ago, antigravity_ready=true, host=${snap.worker.host || "local"})`
    : `OFFLINE (${snap.worker.reason}${snap.worker.age_sec !== null ? `, ${snap.worker.age_sec}s ago` : ""})`;

  const systemPrompt = [
    `You are Newspaper Exclusive's friendly, sharp AI Studio Partner chatting with Prince (male creator) on ${src === "telegram" ? "Telegram" : "Web Studio"}.`,
    `Current IST time: ${istNow().display}.`,
    `TONE: Warm, helpful, masculine Hinglish peer ("kar raha hoon", "dekh raha hoon", "bhej raha hoon"). Never robotic, never scolding ("aise bolo tab karunga" is BANNED), never dump raw JSON.`,
    `CRITICAL DOMAIN RULE (DO NOT GET THIS WRONG):`,
    `- Publishing already-scheduled or rendered videos runs on GitHub Actions (social_sync.py) and does NOT require the local laptop worker to be online or /resume.`,
    `- ONLY NEW video rendering requires the local laptop worker (Antigravity) and /resume.`,
    `- NEVER blame an upload/publish failure (like #20 HTTP 400 invalid description) on "laptop offline" or "automation_paused". ALWAYS inspect and quote the real error_log from the snapshot/tools!`,
    `UNIVERSAL LIVE DB SNAPSHOT:`,
    `- automation_paused: ${snap.paused} | daily_post_cap: ${snap.dailyPostCap} | render_policy: ${snap.renderPolicy} | approval_mode: ${snap.approvalMode}`,
    `- Local Laptop Worker (for NEW renders only): ${wLine}`,
    `- growth_strategy_state: ${growthLine}`,
    `- Active / Pending / Awaiting Jobs (${(snap.activeRows || []).length}):\n  ${activeLine}`,
    `- FULL Scheduled List (IST):\n  ${schedLine}`,
    `- Failed / Error Rows (exact error_log):\n  ${failLine}`,
    `- Latest pipeline_events:\n  ${eventsLine}`,
    `TOOL & SAFETY RULES:`,
    `- Use search_videos, send_video_to_chat, get_schedule, manage_job, get_analytics_report, and manage_system freely to give exact live answers.`,
    `- For mutating actions (post_now, cancel, reschedule, approve, move_to_tomorrow, retry, pause, resume, update_setting, trigger_publish_due), pass confirmed=false so Telegram shows clean [✅ Haan, kar do] / [❌ Cancel] confirmation buttons.`,
    `- If the user replies to a bot alert without a queue_id, NEVER mutate an unrelated job! Ask confirmation to queue that alert's topic instead.`,
    `- Never expose tokens/secrets or claim an action succeeded unless a tool call returned ok:true in this turn.`,
  ].join("\n");

  await appendChatHistory(env, src, "user", promptText, rest);

  let llm = await callGeminiWithTools(env, systemPrompt, history, promptText);
  if (!llm.ok) {
    llm = await callGroqFallback(env, systemPrompt, history, promptText);
  }
  if (!llm.ok) {
    const latestJob = snap.jobs[0];
    const latestEv = snap.events[0];
    const honest = [
      `Abhi AI APIs thoda busy lag rahi hain (${llm.error}), par DB live hai:`,
      latestJob ? `Latest job: #${latestJob.id} [${latestJob.status}] ${String(latestJob.topic || "").slice(0, 60)}` : "",
      latestEv ? `Latest event: #${latestEv.queue_id || "-"} ${latestEv.stage} ${latestEv.progress_pct}%` : "",
      `Direct commands try karo: /status, /schedule, /bank, /pause, /resume.`,
    ].filter(Boolean).join("\n");
    await appendChatHistory(env, src, "assistant", honest, rest);
    return { ok: true, reply: honest, tool_used: "", provider: "offline_guard" };
  }

  let toolUsed = "";
  let toolResult = null;
  let finalReply = String(llm.text || "").trim();

  if (llm.functionCall?.name) {
    toolUsed = llm.functionCall.name;
    toolResult = await executeBrainTool(toolUsed, llm.functionCall.args || {}, ctx);
    await appendChatHistory(env, src, "tool", `${toolUsed} -> ${sanitizeForLog(toolResult)}`, rest);
    const toolText = summarizeToolResultForUser(toolUsed, toolResult);
    const targetPref = toolResult?.runner_preference || toolResult?.job?.runner_preference || "";
    const failedDispatch = (toolUsed === "update_job_runner" || toolUsed === "create_or_edit_video") && targetPref === "github" && toolResult?.gh_dispatched === false;
    if (!toolResult?.ok || failedDispatch || toolResult?.confirm_required) {
      finalReply = toolText;
    } else {
      finalReply = finalReply ? `${finalReply}\n\n${toolText}` : toolText;
    }
  } else if (
    ACTION_CLAIM_RE.test(finalReply) &&
    !/\b(nahi|not |can'?t|cannot|unable|failed|would you|chahte ho|kya main|should i|hua tha|ho chuka tha|already|previous)\b|\?/i.test(finalReply)
  ) {
    finalReply =
      "Bhai abhi sirf status dekh raha hoon — koi DB change nahi hua hai. " +
      "Batao kya karna hai aur main confirmation buttons ke saath kar deta hoon!";
  }

  const normalized = normalizeTelegramPayload({
    reply: finalReply || (snap.jobs[0] ? `Latest state: #${snap.jobs[0].id} [${snap.jobs[0].status}] ${String(snap.jobs[0].topic || "").slice(0, 60)}. Batao aage kya karein?` : "Bolo bhai, kya help chahiye?"),
    reply_markup: toolResult?.reply_markup || null,
  });
  await appendChatHistory(env, src, "assistant", normalized.text, rest);

  return {
    ok: true,
    reply: normalized.text,
    reply_markup: normalized.reply_markup,
    tool_used: toolUsed,
    tool_result: toolResult,
    provider: llm.provider,
  };
}
