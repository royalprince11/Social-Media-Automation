import {
  findRecentDuplicateJob,
  getGhConfig,
  getSbConfig,
  istNow,
  isWithinAwakeWindowIst,
  jsonResp,
  normalizeJobType,
  normalizeQueueSource,
  normalizeRunnerPreference,
  sanitizePublicCaption,
  sbRest,
  sbStorageGetJson,
  sbStoragePutJson,
} from "../../_lib/backend.js";
import {
  runCloudHealth as _cmdHealth,
  callCommanderBrain as _cmdBrain,
  sendTelegram as _cmdSendTg,
} from "./commander.js";
import { dispatchEditorialWorkflow as _dispatchEditorial } from "./boardroom.js";
import {
  acknowledgePrivateYtAlarm,
  appendChatHistory,
  buildEvergreenBankPayload,
  buildRescheduleMenuPayload,
  executeBrainTool,
  executeSendVideoBatch,
  executeV16ConfirmCallback,
  getDailyPostCap,
  getRenderPolicy,
  handleEpisodeCallbackAction,
  isAdOrSponsoredCopy,
  LOCAL_WORKER_OFFLINE_HELP,
  normalizeTelegramPayload,
  parseScheduleDateIst,
  performRescheduleWithCapCheck,
  performSwapSchedule,
  performUnapproveHold,
  resolveRunnerOverride,
  runSharedBrain,
  sanitizeForLog,
  scoreIndiaRelevance,
} from "../_lib/brain.js";
import { addWatchlistCreator, isInstagramConnected, loadWatchlist, removeWatchlistCreator } from "./watchlist.js";

const INPUT_MAP = {"action": "action", "niche": "niche", "topic": "topic", "style": "style", "cfg": "run_config_json", "cat": "custom_category"};
const INBOX_STATE_PATH = "_state/tg_inbox.json";
const CHAT_MEMORY_PATH = "_state/tg_chat_memory.json";
const BATCH_QUEUE_PATH = "_state/tg_batch_queue.json";
const VAULT_CFG_PATH = "_state/tg_vault_config.json";

// [PATCH] Structured multi-select Request Edit menu (stateless bitmask, 0 LLM hallucination)
const EDIT_ISSUE_OPTIONS = [
  { bit: 1, label: "Wrong/Foreign Img", inst: "Replace wrong, off-topic, or foreign/US stock photos with strict India-context, entity-accurate verified images." },
  { bit: 2, label: "Missing/Blank Img", inst: "Fix missing or blank image slots; ensure zero empty frames across all beats." },
  { bit: 4, label: "Fake/Wrong Data", inst: "Fix inaccurate, unverified, or placeholder chart numbers/stats; use only verified source data." },
  { bit: 8, label: "Weak 2D Anim", inst: "Upgrade weak/static 2D animations and swap generic StudioKit templates for punchier newspaper/motion-graphics beats." },
  { bit: 16, label: "Need 3D (Local)", inst: "Upgrade visuals using local 3D / Three.js / high-quality Antigravity rendering." },
  { bit: 32, label: "Script/Mixed Text", inst: "Fix script flow, cut-off sentences, and mixed English/Hindi text errors; keep clean Devanagari/English separation." },
  { bit: 64, label: "Voice/Captions", inst: "Regenerate voiceover pacing/pronunciation and fix caption timing or sync." },
];

function buildEditMenuPayload(queueId, mask = 0) {
  const m = Number(mask) || 0;
  const selected = EDIT_ISSUE_OPTIONS.filter((o) => (m & o.bit) !== 0);
  const runner = "local (Antigravity 3D/2.5D)";
  const btn = (opt) => ({
    text: `${(m & opt.bit) ? "✅" : "⬜"} ${opt.label}`,
    callback_data: `eq_etog:${queueId}:${m ^ opt.bit}`,
  });
  const rows = [
    [btn(EDIT_ISSUE_OPTIONS[0]), btn(EDIT_ISSUE_OPTIONS[1])],
    [btn(EDIT_ISSUE_OPTIONS[2]), btn(EDIT_ISSUE_OPTIONS[3])],
    [btn(EDIT_ISSUE_OPTIONS[4]), btn(EDIT_ISSUE_OPTIONS[5])],
    [btn(EDIT_ISSUE_OPTIONS[6]), { text: "📝 Custom Note", callback_data: `eq_enote:${queueId}:${m}` }],
    [
      { text: `✅ Submit Edit (${selected.length})`, callback_data: `eq_esub:${queueId}:${m}` },
      { text: "❌ Cancel", callback_data: `eq_ecan:${queueId}` },
    ],
  ];
  const text = [
    `🛠️ Queue #${queueId} — Kya fix karna hai?`,
    `Selected (${selected.length}): ${selected.length ? selected.map((s) => s.label).join(", ") : "None"}`,
    `Runner: ${runner}`,
    ``,
    `Options tick karo aur Submit dabao (ya extra details ke liye Custom Note dabao):`,
  ].join("\n");
  return { text, reply_markup: { inline_keyboard: rows } };
}

async function submitStructuredEdit({ env, tg, chatId, queueId, mask = 0, customNote = "" }) {
  const qid = Number(queueId) || 0;
  const m = Number(mask) || 0;
  const note = String(customNote || "").trim();
  const selected = EDIT_ISSUE_OPTIONS.filter((o) => (m & o.bit) !== 0);
  if (!selected.length && !note) {
    return { ok: false, error: "No edit options or custom note provided." };
  }
  const origRes = await sbRest(env, `episode_queue?id=eq.${qid}&select=id,job_id,topic,niche&limit=1`);
  const orig = (origRes.ok && Array.isArray(origRes.data) && origRes.data[0]) ? origRes.data[0] : null;
  const parts = selected.map((s) => `- ${s.label}: ${s.inst}`);
  if (note) parts.push(`- Custom Note: ${note}`);
  const instructions = `[PARENT:#${qid}]\n${parts.join("\n")}`;
  // Default ALL edit_episode jobs strictly to local Antigravity 3D/2.5D (never downgrade to 2D Cloud).
  const pref = "local";
  const res = await executeBrainTool(
    "create_or_edit_video",
    {
      job_type: "edit_episode",
      topic: String(orig?.topic || `Revision for Queue #${qid}`).trim(),
      niche: String(orig?.niche || "breaking_news").trim(),
      target_job_id: String(orig?.job_id || orig?.id || qid),
      edit_instructions: instructions,
      runner_preference: pref,
    },
    { env, source: "telegram", rawUserText: note }
  );
  if (!res.ok) {
    await tgApi(tg.token, "sendMessage", {
      chat_id: chatId,
      text: `❌ Edit queue fail hua (#${qid}): ${res.error || res.summary || "unknown error"}`,
    });
    return res;
  }
  const newId = res.job?.id || "?";
  const actualPref = res.job?.runner_preference || pref;
  const dispatchNote = actualPref === "github"
    ? (res.gh_dispatched ? "GitHub Cloud triggered immediately." : `Pending GH pickup (${res.gh_dispatch_error || "next cron"}).`)
    : "Waiting for local laptop worker (Antigravity 3D).";
  const summaryLines = [
    `✅ Edit Queued: #${newId} (for #${qid})`,
    `⚙️ Runner: ${actualPref}`,
    `📌 Flags: ${selected.length ? selected.map((s) => s.label).join(", ") : "Custom Note only"}`,
    note ? `📝 Note: ${note.slice(0, 200)}` : null,
    `🚀 Status: ${dispatchNote}`,
  ].filter(Boolean);
  await tgApi(tg.token, "sendMessage", { chat_id: chatId, text: summaryLines.join("\n") });
  return { ok: true, newId, runner: actualPref, res };
}

// [PATCH] Patch 4: Direct Edit Caption menu (stateless force_reply, updates seo_json, 0 LLM hallucination)
async function openCaptionEditorMenu({ env, tg, chatId, queueId }) {
  const qid = Number(queueId) || 0;
  const r = await sbRest(env, `episode_queue?id=eq.${qid}&select=id,status,topic,seo_json&limit=1`);
  const row = (r.ok && Array.isArray(r.data) && r.data[0]) ? r.data[0] : null;
  if (!row) {
    await tgApi(tg.token, "sendMessage", { chat_id: chatId, text: `❌ Queue #${qid} nahi mila.` });
    return;
  }
  const seo = (row.seo_json && typeof row.seo_json === "object") ? row.seo_json : {};
  const title = String(seo.yt_title || row.topic || "(empty)");
  const desc = sanitizePublicCaption(String(seo.description || "")) || "(empty)";
  const tags = Array.isArray(seo.yt_hashtags) ? seo.yt_hashtags.join(" ") : (Array.isArray(seo.ig_hashtags) ? seo.ig_hashtags.join(" ") : "(none)");
  const text = [
    `✏️ Edit Caption — Queue #${qid}`,
    ``,
    `📌 Title: ${title}`,
    `📝 Description: ${desc.slice(0, 700)}${desc.length > 700 ? "..." : ""}`,
    `🏷️ Hashtags: ${tags}`,
    ``,
    `Jo change karna hai us button par tap karo:`,
  ].join("\n");
  await tgApi(tg.token, "sendMessage", {
    chat_id: chatId,
    disable_web_page_preview: true,
    text,
    reply_markup: {
      inline_keyboard: [
        [
          { text: "📌 Edit Title", callback_data: `eq_capt:${qid}` },
          { text: "📝 Edit Description", callback_data: `eq_capd:${qid}` },
        ],
        [
          { text: "🏷️ Edit Hashtags", callback_data: `eq_caph:${qid}` },
          { text: "❌ Cancel", callback_data: `eq_capx:${qid}` },
        ],
      ],
    },
  });
}

async function applyCaptionFieldEdit({ env, tg, chatId, queueId, field, value }) {
  const qid = Number(queueId) || 0;
  const val = String(value || "").trim();
  if (!qid || !val) {
    await tgApi(tg.token, "sendMessage", { chat_id: chatId, text: `❌ Empty text — Queue #${qid} caption update cancelled.` });
    return;
  }
  const r = await sbRest(env, `episode_queue?id=eq.${qid}&select=id,status,seo_json,topic&limit=1`);
  const row = (r.ok && Array.isArray(r.data) && r.data[0]) ? r.data[0] : null;
  if (!row) {
    await tgApi(tg.token, "sendMessage", { chat_id: chatId, text: `❌ Queue #${qid} nahi mila.` });
    return;
  }
  const seo = (row.seo_json && typeof row.seo_json === "object") ? { ...row.seo_json } : {};
  let preview = "";
  if (field === "title") {
    seo.yt_title = val.slice(0, 95);
    preview = seo.yt_title;
  } else if (field === "description") {
    seo.description = sanitizePublicCaption(val).slice(0, 4800);
    preview = seo.description.slice(0, 350) + (seo.description.length > 350 ? "..." : "");
  } else if (field === "hashtags") {
    const tags = val
      .split(/[\s,]+/)
      .map((t) => t.trim())
      .filter(Boolean)
      .map((t) => (t.startsWith("#") ? t : `#${t}`))
      .slice(0, 15);
    if (!tags.length) {
      await tgApi(tg.token, "sendMessage", { chat_id: chatId, text: `❌ Valid hashtags nahi mile. Example: #UPI #RBI #Finance` });
      return;
    }
    seo.yt_hashtags = tags;
    seo.ig_hashtags = tags;
    preview = tags.join(" ");
  }
  const upd = await sbRest(env, `episode_queue?id=eq.${qid}`, {
    method: "PATCH",
    body: { seo_json: seo },
  });
  if (!upd.ok) {
    await tgApi(tg.token, "sendMessage", { chat_id: chatId, text: `❌ Caption save fail hua (#${qid}): ${upd.error || "unknown"}` });
    return;
  }
  const pubNote = row.status === "published"
    ? "\n⚠️ Ye video pehle hi publish ho chuka hai — DB mein save hua hai, YT/IG par manually update karna padega."
    : "\nAb publish/schedule hone par yahi updated caption use hoga.";
  await tgApi(tg.token, "sendMessage", {
    chat_id: chatId,
    disable_web_page_preview: true,
    text: `✅ Queue #${qid} ${field} updated!\n\n${preview}${pubNote}`,
  });
}

// [PATCH] Patch 5B: Interactive Morning Digest callbacks (0 LLM hallucination, respects 04:00-07:15 IST wake hold)
function _mdIstNow() {
  const d = new Date(Date.now() + 330 * 60 * 1000);
  const pad = (n) => String(n).padStart(2, "0");
  return {
    dateKey: `${d.getUTCFullYear()}-${pad(d.getUTCMonth() + 1)}-${pad(d.getUTCDate())}`,
    mins: d.getUTCHours() * 60 + d.getUTCMinutes(),
  };
}

async function _mdLoadState(env, key = "morning_digest_state") {
  const r = await sbRest(env, `system_settings?key=eq.${encodeURIComponent(key)}&select=value_json&limit=1`);
  if (r.ok && Array.isArray(r.data) && r.data[0] && typeof r.data[0].value_json === "object") {
    return { ...r.data[0].value_json };
  }
  return null;
}

async function _mdSaveState(env, state, key = "morning_digest_state") {
  await sbRest(env, "system_settings?on_conflict=key", {
    method: "POST",
    prefer: "resolution=merge-duplicates",
    body: { key, value_json: state, updated_at: new Date().toISOString() },
  });
}

async function _updateOfflineAlertUserResponse(env, queueId, userResponse) {
  const qKey = String(Number(queueId) || 0);
  if (qKey === "0") return;
  try {
    const raw = await _mdLoadState(env, "offline_alert_sent");
    let state = { last_global_alert_utc: null, jobs: {} };
    if (raw && typeof raw === "object") {
      if (raw.jobs && typeof raw.jobs === "object") {
        state = {
          last_global_alert_utc: raw.last_global_alert_utc || null,
          jobs: { ...raw.jobs },
        };
      } else {
        for (const [k, v] of Object.entries(raw)) {
          if (/^\d+$/.test(k) && typeof v === "string") {
            state.jobs[k] = {
              target_slot_utc: null,
              last_alert_utc: v,
              alert_count: 1,
              user_response: null,
              user_response_at_utc: null,
            };
          }
        }
      }
    }
    const prev = state.jobs[qKey] && typeof state.jobs[qKey] === "object" ? state.jobs[qKey] : {};
    state.jobs[qKey] = {
      target_slot_utc: prev.target_slot_utc || null,
      last_alert_utc: prev.last_alert_utc || null,
      alert_count: Number(prev.alert_count || 0),
      user_response: userResponse ? String(userResponse) : null,
      user_response_at_utc: userResponse ? new Date().toISOString() : null,
    };
    await _mdSaveState(env, state, "offline_alert_sent");
  } catch {}
}

function _formatPgError(res) {
  const data = res?.data;
  if (data && typeof data === "object") {
    const parts = [
      data.code ? `code=${data.code}` : "",
      data.message ? `message=${data.message}` : "",
      data.details ? `details=${data.details}` : "",
      data.hint ? `hint=${data.hint}` : "",
    ].filter(Boolean);
    if (parts.length) {
      return `HTTP ${res.status || 0}: ${parts.join(" | ")}`.slice(0, 450);
    }
  }
  return String(res?.error || "unknown").slice(0, 450);
}

async function enqueueDigestTopic({ env, tg, chatId, title, niche = "", source = "telegram" }) {
  const cleanTitle = String(title || "").replace(/\s+/g, " ").trim().slice(0, 200);
  if (cleanTitle.length < 4) {
    await tgApi(tg.token, "sendMessage", { chat_id: chatId, text: "❌ Topic bahut chhota hai." });
    return { ok: false };
  }
  const cleanNiche = String(niche || detectNicheHeuristic(cleanTitle) || "breaking_news").trim();
  const safeSource = normalizeQueueSource(source);
  const slug = slugifyTopic(cleanTitle);
  const dupRes = await findRecentDuplicateJob(env, cleanTitle, { days: 7 });
  if (dupRes.duplicate) {
    const d = dupRes.duplicate;
    await tgApi(tg.token, "sendMessage", { chat_id: chatId, text: `⚠️ Already queued/published as #${d.id} (${d.status}): ${d.topic}` });
    return { ok: true, deduped: true, id: d.id, job: d };
  }
  const ins = await sbRest(env, "episode_queue", {
    method: "POST",
    prefer: "return=representation",
    body: {
      job_type: normalizeJobType("create"),
      topic: cleanTitle,
      topic_slug: slug,
      niche: cleanNiche,
      status: "pending",
      source: safeSource,
      runner_preference: normalizeRunnerPreference("auto"),
      retry_count: 0,
    },
  });
  if (!ins.ok) {
    const pgErr = _formatPgError(ins);
    console.error("[enqueueDigestTopic] episode_queue POST failed:", pgErr);
    await tgApi(tg.token, "sendMessage", { chat_id: chatId, text: `❌ Queue fail hua: ${pgErr}` });
    return { ok: false, error: pgErr };
  }
  const row = Array.isArray(ins.data) ? ins.data[0] : ins.data;
  const newId = Number(row?.id || 0);
  const { dateKey, mins } = _mdIstNow();
  const state = await _mdLoadState(env);
  if (state && state.date_ist === dateKey) {
    const pIds = Array.isArray(state.picked_ids) ? [...state.picked_ids] : [];
    const pTops = Array.isArray(state.picked_topics) ? [...state.picked_topics] : [];
    if (newId) pIds.push(newId);
    pTops.push(cleanTitle);
    state.picked_ids = pIds;
    state.picked_topics = pTops;
    const cap = Number(state.daily_cap || 1);
    if (pIds.length >= cap) state.status = "done";
    await _mdSaveState(env, state);
  }
  const inHold = mins >= 240 && mins < 435;
  const renderPolicy = await getRenderPolicy(env);
  const runNote = renderPolicy === "local_only_default"
    ? "Strict Local-First lock ON hai — Antigravity 3D (laptop worker) ka wait karega; Cloud 2D automatically nahi chalega."
    : inHold
      ? "07:00 AM IST laptop wake (Antigravity) ka wait karega; 07:15 AM tak offline raha toh GitHub fallback chalega."
      : "Laptop worker online hoga toh Antigravity turant uthayega, warna agle 30-min check par GitHub Cloud chalega.";
  await tgApi(tg.token, "sendMessage", {
    chat_id: chatId,
    text: `✅ Queued #${newId} (${cleanNiche})\n📌 ${cleanTitle}\n⚙️ Runner: auto (policy=${renderPolicy})\n🚀 ${runNote}`,
  });
  return { ok: true, id: newId };
}

function getTg(env) {
  return {
    token: String(env.TELEGRAM_BOT_TOKEN || "").trim(),
    chatId: String(env.TELEGRAM_CHAT_ID || "").trim(),
  };
}

function getGeminiKeys(env) {
  const raw = [
    env.GEMINI_API_KEY,
    env.GEMINI_API_KEYS,
    env.GEMINI_API_KEY_2,
    env.GEMINI_API_KEY_3,
  ].filter(Boolean).join(",");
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

function cleanPlainText(str) {
  return String(str || "")
    .replace(/\*\*([^*]+)\*\*/g, "$1")
    .replace(/\*([^*\n]+)\*/g, "$1")
    .replace(/`([^`\n]+)`/g, "$1")
    .trim();
}

function bytesToBase64(bytes) {
  let bin = "";
  const chunk = 0x8000;
  for (let i = 0; i < bytes.length; i += chunk) {
    bin += String.fromCharCode.apply(null, bytes.subarray(i, i + chunk));
  }
  return btoa(bin);
}

async function tgApi(token, method, payload) {
  if (!token) return { ok: false };
  const bodyObj = { ...(payload || {}) };
  if (method === "sendMessage" && typeof bodyObj.text === "string") {
    delete bodyObj.parse_mode;
    const norm = normalizeTelegramPayload(bodyObj.text);
    bodyObj.text = cleanPlainText(norm.text);
    if (!bodyObj.reply_markup && norm.reply_markup) {
      bodyObj.reply_markup = norm.reply_markup;
    }
  }
  const r = await fetch(`https://api.telegram.org/bot${token}/${method}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(bodyObj),
  });
  return r.json().catch(() => ({ ok: false }));
}

async function downloadTgFile(token, fileId, maxBytes = 16 * 1024 * 1024) {
  if (!token || !fileId) return null;
  const meta = await tgApi(token, "getFile", { file_id: fileId });
  const fp = meta?.result?.file_path;
  const fsize = Number(meta?.result?.file_size || 0);
  if (!fp || (fsize > 0 && fsize > maxBytes)) return null;
  const r = await fetch(`https://api.telegram.org/file/bot${token}/${fp}`);
  if (!r.ok) return null;
  const buf = new Uint8Array(await r.arrayBuffer());
  const ext = (fp.split(".").pop() || "bin").toLowerCase().replace(/[^a-z0-9]/g, "");
  return { bytes: buf, ext, filePath: fp, size: buf.byteLength };
}

async function uploadMediaToSupabase(env, bytes, mime, ext) {
  const cfg = getSbConfig(env);
  if (!cfg?.url || !cfg?.key || !bytes?.byteLength) return "";
  const cleanUrl = String(cfg.url).replace(/\/+$/, "");
  const name = `tg_${Date.now()}_${Math.random().toString(36).slice(2, 7)}.${ext || "bin"}`;
  const objPath = `_tg_inbox/${name}`;
  const r = await fetch(`${cleanUrl}/storage/v1/object/shorts-vault/${objPath}`, {
    method: "POST",
    headers: {
      apikey: cfg.key,
      Authorization: `Bearer ${cfg.key}`,
      "Content-Type": mime || "application/octet-stream",
      "x-upsert": "true",
    },
    body: bytes,
  });
  if (!r.ok) return "";
  return `${cleanUrl}/storage/v1/object/public/shorts-vault/${objPath}`;
}

async function loadRecentInbox(env) {
  try {
    const data = await sbStorageGetJson(env, INBOX_STATE_PATH);
    const items = Array.isArray(data?.items) ? data.items : [];
    const cutoff = Date.now() - 15 * 60 * 1000;
    return items.filter((x) => Number(x?.ts || 0) >= cutoff).slice(-6);
  } catch {
    return [];
  }
}

async function saveRecentInbox(env, items) {
  try {
    await sbStoragePutJson(env, INBOX_STATE_PATH, { items: (items || []).slice(-6), updated_at: Date.now() });
  } catch {}
}

async function loadChatMemory(env) {
  try {
    const data = await sbStorageGetJson(env, CHAT_MEMORY_PATH);
    return Array.isArray(data?.turns) ? data.turns.slice(-10) : [];
  } catch {
    return [];
  }
}

async function appendChatMemory(env, prevTurns, userMsg, botReply, actionTag = "") {
  try {
    const next = [
      ...(prevTurns || []),
      { role: "user", text: String(userMsg || "").slice(0, 320), ts: istNow().display },
      { role: "bot", text: String(botReply || "").slice(0, 360), action: actionTag, ts: istNow().display },
    ].slice(-12);
    await sbStoragePutJson(env, CHAT_MEMORY_PATH, { turns: next, updated_at: Date.now() });
  } catch {}
}

async function loadBatchQueue(env) {
  try {
    const data = await sbStorageGetJson(env, BATCH_QUEUE_PATH);
    return Array.isArray(data?.items) ? data.items.filter((x) => x && x.topic) : [];
  } catch {
    return [];
  }
}

async function saveBatchQueue(env, items) {
  try {
    await sbStoragePutJson(env, BATCH_QUEUE_PATH, { items: (items || []).slice(0, 20), updated_at: istNow().display });
  } catch {}
}

function getGhDetails(env) {
  const ghCfg = typeof getGhConfig === "function" ? getGhConfig(env) || {} : {};
  return {
    token: String(ghCfg.token || ghCfg.pat || env.GH_PAT || env.GITHUB_TOKEN || env.GH_TOKEN || "").trim(),
    repo: String(ghCfg.repo || env.GITHUB_REPO || "royalprince11/Social-Media-Automation").trim(),
    workflow: String(ghCfg.workflow || env.GITHUB_WORKFLOW || "daily_shorts_autopilot.yml").trim(),
  };
}

async function getLiveGithubRuns(env) {
  const { token, repo, workflow } = getGhDetails(env);
  if (!token) return { activeCount: 0, activeRuns: [], lastRun: null };
  try {
    const r = await fetch(`https://api.github.com/repos/${repo}/actions/workflows/${workflow}/runs?per_page=8`, {
      headers: {
        Authorization: `Bearer ${token}`,
        Accept: "application/vnd.github+json",
        "User-Agent": "ShortsEmpire-V12",
      },
      signal: AbortSignal.timeout(5000),
    });
    if (!r.ok) return { activeCount: 0, activeRuns: [], lastRun: null };
    const d = await r.json().catch(() => ({}));
    const runs = Array.isArray(d.workflow_runs) ? d.workflow_runs : [];
    const activeRuns = runs
      .filter((x) => ["in_progress", "queued", "waiting"].includes(String(x.status || "")))
      .map((x) => ({
        id: x.id,
        status: x.status,
        event: x.event,
        created_at: x.created_at,
      }));
    const lastCompleted = runs.find((x) => x.status === "completed") || null;
    return {
      activeCount: activeRuns.length,
      activeRuns,
      lastRun: lastCompleted ? { conclusion: lastCompleted.conclusion, created_at: lastCompleted.created_at } : null,
    };
  } catch {
    return { activeCount: 0, activeRuns: [], lastRun: null };
  }
}

async function dispatchWorkflow(env, { action = "auto_render", niche = "tech_ai", topic = "", style = "auto", runConfig = {} }) {
  const { token, repo, workflow } = getGhDetails(env);
  if (!token) return { ok: false, error: "GITHUB_TOKEN / GH_PAT missing in Cloudflare env" };

  const inputs = {};
  if (INPUT_MAP.action) inputs[INPUT_MAP.action] = action;
  if (INPUT_MAP.niche) inputs[INPUT_MAP.niche] = niche;
  if (INPUT_MAP.topic) inputs[INPUT_MAP.topic] = topic;
  if (INPUT_MAP.style) inputs[INPUT_MAP.style] = style;
  if (INPUT_MAP.cat) inputs[INPUT_MAP.cat] = niche;
  if (INPUT_MAP.cfg) inputs[INPUT_MAP.cfg] = JSON.stringify(runConfig);

  const r = await fetch(`https://api.github.com/repos/${repo}/actions/workflows/${workflow}/dispatches`, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${token}`,
      Accept: "application/vnd.github+json",
      "Content-Type": "application/json",
      "User-Agent": "ShortsEmpire-V12",
    },
    body: JSON.stringify({ ref: "main", inputs }),
  });
  if (r.ok) return { ok: true };
  const txt = await r.text().catch(() => "");
  return { ok: false, error: `GH ${r.status}: ${txt.slice(0, 140)}` };
}

function detectNicheHeuristic(text) {
  const t = String(text || "").toLowerCase();
  if (/\b(bollywood|shah rukh|salman|aamir|ranbir|deepika|alia|box office|netflix india|ott|hindi film|movie|cinema)\b/.test(t)) return "bollywood_ent";
  if (/\b(cricket|ipl|bcci|kohli|rohit|dhoni|samson|rahul|bumrah|icc|odi|t20|vaibhav|tahir|football|sports)\b/.test(t)) return "cricket_sports";
  if (/\b(ai|openai|gemini|claude|nvidia|rtx|gpu|chip|dram|semiconductor|memory|samsung|micron|hynix|cxmt|tsmc|intel|amd|steam|gta|gaming|iphone|apple|android|tech|software|camera|nikon|sony|cyber|apache|robot|isro|nasa|space|rocket|quantum)\b/.test(t)) return "ai_tech";
  if (/\b(rbi|repo|emi|nifty|sensex|stock|ipo|rupee|gdp|inflation|tax|startup|billion|crore|finance|bank|economy|business|spicejet|market)\b/.test(t)) return "finance_business";
  if (/\b(ancient|history|fort|asi|excavat|mughal|maurya|harappa|empire|king|temple|archaeolog|alexander|underwater city|century|heritage)\b/.test(t)) return "history_culture";
  if (/\b(defence|defense|army|drdo|china|pakistan|russia|usa|israel|geopolitics|border|missile|navy|air force|diplomacy|exports|modi|parliament|baluchistan)\b/.test(t)) return "geopolitics";
  if (/\b(collapse|rescue|blast|explosion|flood|earthquake|crash|fire|disaster|ndrf|coal mine|cyclone)\b/.test(t)) return "breaking_disaster";
  return "india_stories";
}

function computeFutureIstIso(minutesFromNow) {
  const mins = Math.max(1, Math.min(10080, Number(minutesFromNow || 0)));
  const target = new Date(Date.now() + mins * 60000);
  const istMs = target.getTime() + 5.5 * 3600000;
  const d = new Date(istMs);
  const pad = (n) => String(n).padStart(2, "0");
  return `${d.getUTCFullYear()}-${pad(d.getUTCMonth() + 1)}-${pad(d.getUTCDate())}T${pad(d.getUTCHours())}:${pad(d.getUTCMinutes())}:00+05:30`;
}

function safeParseJson(raw) {
  if (!raw) return null;
  const cleaned = String(raw).replace(/^```(?:json)?\s*/i, "").replace(/\s*```$/i, "").trim();
  try {
    return JSON.parse(cleaned);
  } catch {
    const m = cleaned.match(/\{[\s\S]*\}/);
    if (m) {
      try { return JSON.parse(m[0]); } catch {}
    }
    return null;
  }
}

async function loadLiveContext(env) {
  const [sp, sv, pb, vo, liveRuns, batchQueue, chatTurns, inbox] = await Promise.all([
    sbRest(env, "scheduled_posts?select=id,niche,topic,status,scheduled_for_ist&order=id.desc&limit=5"),
    sbRest(env, "studio_videos?select=id,content_mode,topic,created_at&order=id.desc&limit=4"),
    sbRest(env, "niche_playbooks?select=*&limit=10"),
    sbRest(env, "viral_outliers?select=*&order=id.desc&limit=12"),
    getLiveGithubRuns(env),
    loadBatchQueue(env),
    loadChatMemory(env),
    loadRecentInbox(env),
  ]);

  const scheduled = sp.ok && Array.isArray(sp.data) ? sp.data : [];
  const vault = sv.ok && Array.isArray(sv.data) ? sv.data : [];
  const drafts = scheduled.length
    ? scheduled.map((d) => ({ ...d, from_vault: false }))
    : vault.map((v) => ({ id: v.id, niche: v.content_mode || detectNicheHeuristic(v.topic), topic: v.topic, status: "vault_synced", from_vault: true }));

  const trendingPool = [];
  if (pb.ok && Array.isArray(pb.data)) {
    for (const row of pb.data) {
      let ideas = row.top_ideas;
      if (typeof ideas === "string") {
        try { ideas = JSON.parse(ideas); } catch { ideas = []; }
      }
      if (Array.isArray(ideas)) {
        for (const it of ideas.slice(0, 2)) {
          if (it?.topic && !isAdOrSponsoredCopy(it.topic) && scoreIndiaRelevance(it.topic).score >= 7) {
            trendingPool.push({ niche: row.niche || "breaking_news", topic: String(it.topic), style: it.style || "auto", source: "daily_playbook" });
          }
        }
      }
    }
  }
  if (vo.ok && Array.isArray(vo.data)) {
    for (const v of vo.data.slice(0, 8)) {
      const t = String(v.title || v.topic || "").trim();
      if (t && !isAdOrSponsoredCopy(t) && scoreIndiaRelevance(t).score >= 7) {
        trendingPool.push({ niche: v.niche || detectNicheHeuristic(t), topic: t, style: "auto", source: "youtube_outlier" });
      }
    }
  }

  return { drafts, scheduled, vault, trendingPool: trendingPool.slice(0, 18), liveRuns, batchQueue, chatTurns, inbox };
}

async function callGeminiDirector(env, { userText, replyText, inlineParts, ctx }) {
  const keys = getGeminiKeys(env);
  if (!keys.length) return null;

  const draftsSummary = (ctx.drafts || []).slice(0, 4).map((d) =>
    `- Draft #${d.id} [${d.status}] (${d.niche}): ${String(d.topic || "").slice(0, 85)}`
  ).join("\n") || "(none)";

  const trendSummary = (ctx.trendingPool || []).slice(0, 14).map((t, i) =>
    `${i + 1}. [${t.niche} | ${t.source}] ${t.topic}`
  ).join("\n") || "(none)";

  const queueSummary = (ctx.batchQueue || []).map((q, i) =>
    `${i + 1}. (${q.niche}) ${q.topic}`
  ).join("\n") || "(empty)";

  const historySummary = (ctx.chatTurns || []).slice(-8).map((t) =>
    `${t.role === "user" ? "PRINCE" : "BOT"} (${t.ts || ""}): ${t.text}${t.action ? ` [ACTION=${t.action}]` : ""}`
  ).join("\n") || "(first turn)";

  const inboxSummary = (ctx.inbox || []).map((m, i) =>
    `- Media #${i + 1} [${m.type}]: ${m.summary || m.caption || "creator media"}`
  ).join("\n") || "(none)";

  const systemPrompt = `You are Shorts Empire's Human AI Studio Manager on Telegram for Prince (male creator).
LANGUAGE & PERSONA:
- Talk in natural, crisp, masculine Hinglish (ALWAYS "kar raha hoon", "bhej raha hoon", "dekh raha hoon" — NEVER feminine "rahi hoon"!).
- NEVER use Markdown asterisks (* or **) or backticks in reply_hinglish — use clean plain text + emojis only.
- NEVER lie or guess about running jobs! Report ONLY real facts from LIVE ENGINE STATE below.

CURRENT IST TIME: ${istNow().display}

LIVE ENGINE STATE (100% REAL-TIME TRUTH):
- GitHub Actions Renders Currently Running/Queued: ${ctx.liveRuns.activeCount}
- Pending Videos in Batch Queue: ${ctx.batchQueue.length}
${queueSummary !== "(empty)" ? "Queued Topics:\n" + queueSummary : ""}

RECENT CONVERSATION MEMORY:
${historySummary}

LIVE TRENDING TOPICS POOL (YouTube Outliers + 7-Niche Playbook):
${trendSummary}

RECENT DRAFTS:
${draftsSummary}

RECENTLY UPLOADED CREATOR MEDIA (last 15 min):
${inboxSummary}

REPLIED-TO MESSAGE (FULL):
${replyText ? replyText.slice(0, 2800) : "(none)"}

DECIDE THE EXACT ACTION AND RETURN STRICT JSON ONLY:
{
  "intent": "create_video | create_batch | revise_video | store_media_wait | status | scan | approve | cancel | clear_queue | chat",
  "reply_hinglish": "Honest, sharp 1-3 line plain-text Hinglish reply (NO asterisks, masculine tone).",
  "topic": "Single topic title (for create_video)",
  "brief": "Complete factual brief preserving every detail requested",
  "niche": "tech_ai | finance_business | cricket_sports | india_geopolitics | science_mystery | history_untold | breaking_news",
  "style": "auto | tech_glass | mystery_dark | aevy_doc | finance_pro | viral_fast",
  "batch_items": [
    {"topic": "Exact Individual Topic 1", "niche": "breaking_news", "style": "auto", "brief": ""}
  ],
  "approval_mode": "approval_required | auto_publish | draft_only",
  "publish_immediately": false,
  "schedule_in_minutes": 0,
  "use_attached_media": true,
  "media_summary": "1-line description of attached photo/video if any",
  "target_draft_id": 0,
  "revision_feedback": "Exact edit requested for revise_video"
}

CRITICAL RULES:
1. MULTI-VIDEO BATCH ("create_batch"):
   - If Prince replies to the Daily Viral Brain Report (or a list) saying "in sab topic pe video bnao", "top 3 banao", "sab par alag-alag video banao", or names 2+ distinct topics -> set intent="create_batch" and extract EACH distinct topic as its own object inside "batch_items" (up to 14 items, or the exact subset he asked for).
   - NEVER merge multiple report topics into one combined title!
2. "YOUTUBE TRENDING TOPIC" REQUESTS:
   - If Prince says "YouTube ke trending topic pe video banao" or "koi naya informative trending topic banao" -> DO NOT make a video about YouTube's algorithm! Pick an ACTUAL fresh, high-curiosity topic from LIVE TRENDING TOPICS POOL above that isn't already in RECENT DRAFTS.
3. HONEST STATUS & QUESTIONS:
   - If Prince asks "abhi kitne videos bana rahe ho?", "kya chal raha hai?", or "sab alag banenge na?" -> check LIVE ENGINE STATE and RECENT CONVERSATION MEMORY. If he is asking a question (not ordering a new render), use intent="status" or intent="chat" and answer with 100% honesty.
4. AUTO-PUBLISH & TIMING:
   - "bina approval ke post kar do" / "direct post" / "abhi post kar do" / "5 minute me post kar do" -> approval_mode="auto_publish", publish_immediately=true, schedule_in_minutes=0.
   - "1 ghante baad" -> approval_mode="auto_publish", publish_immediately=false, schedule_in_minutes=60.
   - Otherwise default approval_mode="approval_required".
5. MEDIA-ONLY UPLOAD: If user sends ONLY a photo/video with no text, set intent="store_media_wait".
6. CLEAR QUEUE: If user says "queue cancel karo" or "baaki videos rok do", set intent="clear_queue".`;

  const userParts = [{ text: userText ? `PRINCE MESSAGE:\n${userText}` : "PRINCE MESSAGE: (Media attached without text caption)" }];
  for (const p of (inlineParts || [])) userParts.push(p);

  const models = ["gemini-flash-lite-latest", "gemini-flash-latest", "gemini-2.5-flash"];
  let attempts = 0;
  for (const model of models) {
    for (const key of keys) {
      if (attempts >= 3) break;
      attempts++;
      try {
        const r = await fetch(
          `https://generativelanguage.googleapis.com/v1beta/models/${model}:generateContent?key=${encodeURIComponent(key)}`,
          {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            signal: AbortSignal.timeout(6500),
            body: JSON.stringify({
              systemInstruction: { parts: [{ text: systemPrompt }] },
              contents: [{ role: "user", parts: userParts }],
              generationConfig: {
                temperature: 0.2,
                maxOutputTokens: 1400,
                responseMimeType: "application/json",
                ...(model.includes("2.5") || model.includes("3.") ? { thinkingConfig: { thinkingBudget: 0 } } : {}),
              },
            }),
          }
        );
        if (!r.ok) continue;
        const d = await r.json();
        const txt = (d?.candidates?.[0]?.content?.parts || []).map((x) => x.text || "").join("").trim();
        const parsed = safeParseJson(txt);
        if (parsed && parsed.intent) return parsed;
      } catch {}
    }
  }
  return null;
}

function extractReportTopicsFallback(reportText) {
  const items = [];
  let curNiche = "breaking_news";
  for (const rawLine of String(reportText || "").split(/\r?\n/)) {
    const ln = rawLine.trim();
    const nm = ln.match(/^\[([A-Z_]+)\]/);
    if (nm) {
      curNiche = nm[1].toLowerCase();
      continue;
    }
    const tm = ln.match(/^\d+\.\s*(?:\[\d+\/100\]\s*)?(.+)$/);
    if (tm && tm[1] && tm[1].length >= 12) {
      items.push({ topic: tm[1].trim(), niche: curNiche, style: "auto", brief: "" });
    }
  }
  return items.slice(0, 14);
}

function extractDraftId(text) {
  const m = String(text || "").match(/(?:draft\s*#|#)(\d{1,6})/i);
  return m ? Number(m[1]) : 0;
}

async function getDraftById(env, draftId, fallbackDrafts = []) {
  if (draftId > 0) {
    const res = await sbRest(env, `scheduled_posts?id=eq.${draftId}&limit=1`);
    if (res.ok && Array.isArray(res.data) && res.data[0]) return { ...res.data[0], from_vault: false };
  }
  if (fallbackDrafts.length) return fallbackDrafts[0];
  const latest = await sbRest(env, "scheduled_posts?order=id.desc&limit=1");
  if (latest.ok && Array.isArray(latest.data) && latest.data[0]) return { ...latest.data[0], from_vault: false };
  return null;
}

// --- HYBRID 24/7 EPISODE QUEUE HELPERS (Supabase `episode_queue`) ---
const HYBRID_WORKFLOW_FILE = "hybrid_shorts_autopilot.yml";
const VALID_HYBRID_NICHES = [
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

function slugifyTopic(text) {
  return String(text || "")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "")
    .slice(0, 64) || "untitled";
}

function getIstDayStartUtcIso() {
  const istOffsetMs = 5.5 * 3600 * 1000;
  const nowIst = new Date(Date.now() + istOffsetMs);
  const startIstMs = Date.UTC(nowIst.getUTCFullYear(), nowIst.getUTCMonth(), nowIst.getUTCDate());
  return new Date(startIstMs - istOffsetMs).toISOString();
}

function parseTopicAndNiche(rawArg) {
  const s = String(rawArg || "").trim();
  const m = s.match(/^\[([a-z0-9_]+)\]\s+(.+)$/i);
  if (m && VALID_HYBRID_NICHES.includes(m[1].toLowerCase())) {
    return { niche: m[1].toLowerCase(), topic: m[2].trim() };
  }
  return { niche: detectNicheHeuristic(s), topic: s };
}

async function enqueueEpisodeJob(env, { topic, niche = "", source = "telegram", forceGh = false, runnerPreference = "" }) {
  const cleanTopic = String(topic || "").replace(/\s+/g, " ").trim().slice(0, 220);
  if (cleanTopic.length < 4) return { ok: false, error: "Topic too short" };
  const cleanNiche = (niche || detectNicheHeuristic(cleanTopic)).toLowerCase();
  const slug = slugifyTopic(cleanTopic);
  const finalPref = forceGh ? "github" : (["auto", "local", "github"].includes(runnerPreference) ? runnerPreference : "auto");

  const dupRes = await findRecentDuplicateJob(env, cleanTopic, { days: 7 });
  if (!dupRes.ok && dupRes.missingTable) {
    return {
      ok: false,
      error: "episode_queue table missing — run studio_v14/schema_full.sql in Supabase SQL Editor",
    };
  }
  if (dupRes.duplicate) {
    const d = dupRes.duplicate;
    return { ok: true, deduped: true, job: d, message: `Already queued/published as #${d.id} (${d.status})` };
  }

  const ins = await sbRest(env, "episode_queue", {
    method: "POST",
    prefer: "return=representation",
    body: {
      job_type: normalizeJobType("create"),
      target_job_id: null,
      topic: cleanTopic,
      topic_slug: slug,
      niche: cleanNiche,
      status: "pending",
      source: normalizeQueueSource(source),
      runner_preference: normalizeRunnerPreference(finalPref),
      retry_count: 0,
    },
  });
  if (!ins.ok) {
    const pgErr = _formatPgError(ins);
    console.error("[enqueueEpisodeJob] episode_queue POST failed:", pgErr);
    return { ok: false, error: pgErr };
  }
  const row = Array.isArray(ins.data) ? ins.data[0] : ins.data;
  return { ok: true, deduped: false, job: row };
}

async function getEpisodeQueueSummary(env) {
  const dayStart = getIstDayStartUtcIso();
  const [recentRes, allRes, compRes] = await Promise.all([
    sbRest(env, "episode_queue?select=id,topic,niche,status,source,runner_preference,runner_used,created_at&order=created_at.desc&limit=10"),
    sbRest(env, "episode_queue?select=status&order=created_at.desc&limit=200"),
    sbRest(env, `episode_queue?status=eq.completed&completed_at=gte.${encodeURIComponent(dayStart)}&select=id`),
  ]);
  if (!recentRes.ok) {
    return {
      ok: false,
      missingTable: Boolean(recentRes.missingTable),
      error: recentRes.error || "queue_query_failed",
    };
  }
  const counts = { pending: 0, claimed_local: 0, claimed_gh: 0, completed: 0, failed: 0 };
  if (allRes.ok && Array.isArray(allRes.data)) {
    for (const r of allRes.data) {
      const k = String(r?.status || "");
      counts[k] = (counts[k] || 0) + 1;
    }
  }
  return {
    ok: true,
    counts,
    completedToday: compRes.ok && Array.isArray(compRes.data) ? compRes.data.length : 0,
    recent: Array.isArray(recentRes.data) ? recentRes.data : [],
  };
}

async function getLocalWorkerHeartbeat(env, maxAgeSeconds = 240) {
  const r = await sbRest(env, "system_settings?key=eq.local_worker_heartbeat&select=value_json&limit=1");
  const hb = r.ok && Array.isArray(r.data) && r.data[0] ? r.data[0].value_json : null;
  if (!hb || typeof hb !== "object" || !hb.last_seen_at_utc) {
    return { online: false, reason: "no_heartbeat", age_sec: null, antigravity_ready: false };
  }
  const ts = Date.parse(String(hb.last_seen_at_utc));
  if (!Number.isFinite(ts)) {
    return { online: false, reason: "invalid_timestamp", age_sec: null, antigravity_ready: false };
  }
  const ageSec = (Date.now() - ts) / 1000;
  const agReady = hb.antigravity_ready === true;
  const fresh = ageSec >= -30 && ageSec <= maxAgeSeconds;
  const online = fresh && agReady;
  return {
    online,
    reason: online ? "online" : !fresh ? "stale_heartbeat" : "antigravity_not_ready",
    age_sec: Math.round(ageSec),
    antigravity_ready: agReady,
  };
}

const WATCHLIST_WORKFLOW_FILE = "watchlist_and_link_scan.yml";
const INSPECT_YT_URL_RE = /https?:\/\/(?:www\.|m\.)?(?:youtube\.com\/(?:watch\?[^\s]*v=|shorts\/)|youtu\.be\/)[A-Za-z0-9_-]{6,}[^\s]*/i;
const INSPECT_IG_URL_RE = /https?:\/\/(?:www\.|m\.)?instagram\.com\/(?:reel|p)\/[A-Za-z0-9_-]+[^\s]*/i;

export function detectInspectableVideoUrl(text) {
  const s = String(text || "");
  const ym = s.match(INSPECT_YT_URL_RE);
  if (ym) return ym[0].replace(/[),.;!?]+$/, "");
  const im = s.match(INSPECT_IG_URL_RE);
  if (im) return im[0].replace(/[),.;!?]+$/, "");
  return "";
}

async function dispatchWatchlistWorkflow(env, { mode = "inspect_link", inspectUrl = "" }) {
  const { token, repo } = getGhDetails(env);
  if (!token) return { ok: false, error: "GITHUB_PAT / GH_TOKEN missing in Cloudflare env" };
  try {
    const r = await fetch(`https://api.github.com/repos/${repo}/actions/workflows/${WATCHLIST_WORKFLOW_FILE}/dispatches`, {
      method: "POST",
      headers: {
        Authorization: `Bearer ${token}`,
        Accept: "application/vnd.github+json",
        "Content-Type": "application/json",
        "User-Agent": "ShortsEmpire-Watchlist-V2",
      },
      body: JSON.stringify({
        ref: "main",
        inputs: {
          mode: String(mode || "inspect_link"),
          inspect_url: String(inspectUrl || "").slice(0, 400),
        },
      }),
    });
    if (r.ok) return { ok: true, repo, workflow: WATCHLIST_WORKFLOW_FILE };
    const txt = await r.text().catch(() => "");
    return { ok: false, error: `GH ${r.status}: ${txt.slice(0, 140)}` };
  } catch (err) {
    return { ok: false, error: String(err?.message || err).slice(0, 120) };
  }
}

async function dispatchHybridFallback(env, { topic = "", niche = "breaking_news", forceRun = true, queueId = "" }) {
  const { token, repo } = getGhDetails(env);
  if (!token) return { ok: false, error: "GITHUB_PAT / GH_TOKEN missing in Cloudflare env" };
  try {
    const r = await fetch(`https://api.github.com/repos/${repo}/actions/workflows/${HYBRID_WORKFLOW_FILE}/dispatches`, {
      method: "POST",
      headers: {
        Authorization: `Bearer ${token}`,
        Accept: "application/vnd.github+json",
        "Content-Type": "application/json",
        "User-Agent": "ShortsEmpire-Hybrid-v15",
      },
      body: JSON.stringify({
        ref: "main",
        inputs: {
          topic: String(topic || "").slice(0, 200),
          niche: String(niche || "breaking_news"),
          force_run: Boolean(forceRun),
          queue_id: queueId ? String(queueId) : "",
        },
      }),
    });
    if (r.ok) return { ok: true, repo, workflow: HYBRID_WORKFLOW_FILE };
    const txt = await r.text().catch(() => "");
    return { ok: false, error: `GH ${r.status}: ${txt.slice(0, 140)}` };
  } catch (err) {
    return { ok: false, error: String(err?.message || err).slice(0, 120) };
  }
}

export async function onRequestGet({ env }) {
  const tg = getTg(env);
  return jsonResp({
    ok: true,
    route: "/api/tg-webhook",
    version: "v13.0_vault_enabled_brain",
    configured: Boolean(tg.token && tg.chatId),
    gemini_keys_loaded: getGeminiKeys(env).length,
    inputs_mapped: INPUT_MAP,
    time_ist: istNow().display,
  });
}

async function processTelegramUpdate(update, env, origin = "") {
  const tg = getTg(env);
  if (!tg.token) return;
  const fallbackChatId = String(update?.message?.chat?.id || update?.callback_query?.message?.chat?.id || tg.chatId || "");

  try {
    // -1. AGENT 0 COMMANDER & EDITORIAL BOARDROOM COMMANDS (2-way cloud control)
    const _cMsg = update?.message;
    const _cText = String(_cMsg?.text || "").trim();
    const _cChatId = String(_cMsg?.chat?.id || "");
    if (_cMsg && _cText && Boolean(tg.chatId) && _cChatId === tg.chatId) {
      const _cParts = _cText.split(/\s+/);
      const _cCmd = _cParts[0].split("@")[0].toLowerCase();
      const _cArg = _cText.slice(_cParts[0].length).trim();
      if (_cCmd === "/health" || _cCmd === "/status") {
        const [_h, _q, _w] = await Promise.all([_cmdHealth(env), getEpisodeQueueSummary(env), getLocalWorkerHeartbeat(env, 240)]);
        const _activeCnt = (_q.counts?.claimed_local || 0) + (_q.counts?.claimed_gh || 0);
        const _wLine = _activeCnt > 0
          ? `[LAPTOP WORKER] RENDERING (${_activeCnt} active job(s))`
          : `[LAPTOP WORKER] ${_w.online ? `ONLINE (${_w.age_sec}s ago, Antigravity ready)` : `OFFLINE (${_w.reason}${_w.age_sec !== null ? `, ${_w.age_sec}s ago` : ""})\n${LOCAL_WORKER_OFFLINE_HELP}`}`;
        const _lines = [`[COMMANDER CLOUD · ${_h.score}]`];
        for (const [_k, _v] of Object.entries(_h.checks)) {
          _lines.push(`• ${_k}: ${_v.ok ? "OK" : "FAIL"} (${_v.detail})`);
        }
        _lines.push("", _wLine, "[HYBRID EPISODE QUEUE]");
        if (_q.ok) {
          _lines.push(`• Rendering: ${_activeCnt} | Pending: ${_q.counts.pending || 0} | Awaiting: ${_q.counts.awaiting_approval || 0}`);
          _lines.push(`• Scheduled: ${_q.counts.scheduled || 0} | Done Today (IST): ${_q.completedToday} | Failed: ${_q.counts.failed || 0}`);
        } else {
          _lines.push(`• Queue unavailable: ${_q.missingTable ? "run studio_v14/episode_queue.sql" : _q.error}`);
        }
        const _hText = _lines.join("\n");
        await _cmdSendTg(env, _hText, _cChatId);
        await appendChatHistory(env, "telegram", "user", _cText, sbRest);
        await appendChatHistory(env, "telegram", "assistant", _hText, sbRest);
        return;
      }
      if (_cCmd === "/schedule") {
        const [_sRes, _cap] = await Promise.all([
          sbRest(env, "episode_queue?status=in.(scheduled,approved)&select=id,topic,niche,status,scheduled_for&order=scheduled_for.asc&limit=12"),
          getDailyPostCap(env, sbRest),
        ]);
        const _rows = _sRes.ok && Array.isArray(_sRes.data) ? _sRes.data : [];
        if (!_rows.length) {
          await _cmdSendTg(env, `📅 Schedule khaali hai (Daily cap: ${_cap}/day).`, _cChatId);
          return;
        }
        const _istFmt = (iso) => {
          if (!iso) return "immediate";
          const d = new Date(Date.parse(iso) + 330 * 60000);
          const p = (n) => String(n).padStart(2, "0");
          return `${d.getUTCFullYear()}-${p(d.getUTCMonth() + 1)}-${p(d.getUTCDate())} ${p(d.getUTCHours())}:${p(d.getUTCMinutes())} IST`;
        };
        const _sl = [`📅 Upcoming Schedule (${_rows.length} · cap ${_cap}/day):`, ""];
        const _kb = [];
        const _nowMs = Date.now();
        for (const _r of _rows.slice(0, 8)) {
          const _ov = _r.status === "scheduled" && _r.scheduled_for && Date.parse(_r.scheduled_for) < _nowMs - 15 * 60000 ? " ⚠️ OVERDUE" : "";
          _sl.push(`• #${_r.id} [${_istFmt(_r.scheduled_for)}]${_ov} ${String(_r.topic || "").slice(0, 52)}`);
          _kb.push([
            { text: `📅 Resched #${_r.id}`, callback_data: `eq_resched_menu:${_r.id}` },
            { text: `⏸️ Hold #${_r.id}`, callback_data: `eq_unapprove:${_r.id}` },
          ]);
        }
        const _sText = _sl.join("\n");
        await tgApi(tg.token, "sendMessage", { chat_id: _cChatId, text: _sText, reply_markup: { inline_keyboard: _kb } });
        await appendChatHistory(env, "telegram", "user", _cText, sbRest);
        await appendChatHistory(env, "telegram", "assistant", _sText, sbRest);
        return;
      }
      if (_cCmd === "/bank") {
        const _bOut = await buildEvergreenBankPayload(env, 0, sbRest, 15);
        await tgApi(tg.token, "sendMessage", {
          chat_id: _cChatId,
          text: _bOut.text,
          ...(_bOut.reply_markup ? { reply_markup: _bOut.reply_markup } : {}),
        });
        await appendChatHistory(env, "telegram", "user", _cText, sbRest);
        await appendChatHistory(env, "telegram", "assistant", _bOut.text, sbRest);
        return;
      }
      if (_cCmd === "/queue") {
        const _q = await getEpisodeQueueSummary(env);
        if (!_q.ok) {
          await _cmdSendTg(env, `[QUEUE] Unavailable: ${_q.missingTable ? "episode_queue table missing — run studio_v14/episode_queue.sql in Supabase." : _q.error}`, _cChatId);
          return;
        }
        const _ql = [
          `[HYBRID QUEUE · ${istNow().display}]`,
          `Pending: ${_q.counts.pending || 0} | Local: ${_q.counts.claimed_local || 0} | GH: ${_q.counts.claimed_gh || 0} | Done Today: ${_q.completedToday} | Failed: ${_q.counts.failed || 0}`,
          "",
        ];
        if (!_q.recent.length) {
          _ql.push("(Queue is empty. Send /make <topic> or /trend)");
        } else {
          for (const _it of _q.recent.slice(0, 10)) {
            const _flag = _it.runner_preference === "github" ? " [GH]" : "";
            const _run = _it.runner_used ? ` · ${_it.runner_used === "antigravity_local" ? "LOCAL" : "GH"}` : "";
            _ql.push(`#${_it.id} [${_it.status}${_flag}${_run}] (${_it.niche}) ${String(_it.topic || "").slice(0, 62)}`);
          }
        }
        const _qText = _ql.join("\n");
        await _cmdSendTg(env, _qText, _cChatId);
        await appendChatHistory(env, "telegram", "user", _cText, sbRest);
        await appendChatHistory(env, "telegram", "assistant", _qText, sbRest);
        return;
      }
      if (_cCmd === "/make") {
        if (!_cArg) {
          await _cmdSendTg(env, "Usage: /make <topic>\nOptional niche prefix: /make [tech_ai] <topic>", _cChatId);
          return;
        }
        const _parsed = parseTopicAndNiche(_cArg);
        const _pref = resolveRunnerOverride(_cArg, "auto");
        const _enq = await enqueueEpisodeJob(env, { topic: _parsed.topic, niche: _parsed.niche, source: "telegram", forceGh: _pref === "github", runnerPreference: _pref });
        if (!_enq.ok) {
          await _cmdSendTg(env, `[QUEUE] Failed to enqueue: ${_enq.error}`, _cChatId);
          return;
        }
        const _j = _enq.job || {};
        if (_enq.deduped) {
          await _cmdSendTg(env, `[QUEUE] Already exists (#${_j.id} · ${_j.status}): ${_j.topic}`, _cChatId);
          return;
        }
        if (_pref === "github") {
          const _disp = await dispatchHybridFallback(env, { topic: _j.topic, niche: _j.niche, forceRun: true, queueId: _j.id });
          await _cmdSendTg(
            env,
            _disp.ok
              ? `[QUEUE] Added #${_j.id} (forced pref=github) & triggered GitHub Cloud immediately!\nTopic: ${_j.topic}\nNiche: ${_j.niche}`
              : `[QUEUE] Added #${_j.id} (forced pref=github), dispatch skipped (${_disp.error}). 30-min takeover will pick it up.\nTopic: ${_j.topic}`,
            _cChatId
          );
          return;
        }
        if (_pref === "local") {
          await _cmdSendTg(env, `[QUEUE] Added #${_j.id} (forced pref=local) — waiting for local laptop worker.\nTopic: ${_j.topic}\nNiche: ${_j.niche}`, _cChatId);
          return;
        }
        const [_w, _rp] = await Promise.all([getLocalWorkerHeartbeat(env, 240), getRenderPolicy(env)]);
        if (_w.online) {
          await _cmdSendTg(
            env,
            `[QUEUE] Added #${_j.id} (pending, pref=auto)\nTopic: ${_j.topic}\nNiche: ${_j.niche}\nRunner: Local laptop worker is ONLINE (${_w.age_sec}s ago) and will pick it up shortly!`,
            _cChatId
          );
        } else if (_rp === "local_only_default") {
          const _aw = isWithinAwakeWindowIst(env);
          if (!_aw.active) {
            await _cmdSendTg(env, `😴 Queued #${_j.id} (${_j.topic}) — scheduled sleep window active (next awake: ${_aw.nextLabel}). Awake window mein Local 3D pickup karega.`, _cChatId);
          } else {
            await tgApi(tg.token, "sendMessage", {
              chat_id: _cChatId,
              text: `⏸️ Laptop worker offline hai — #${_j.id} (${_j.topic}) waiting for Antigravity 3D.\nLaptop ON hai toh Desktop par Start-Studio-Worker.bat chalao.`,
              reply_markup: {
                inline_keyboard: [[
                  { text: "⚡ Force Cloud 2D", callback_data: `eq_force_gh:${_j.id}` },
                  { text: "⏳ Wait for Laptop", callback_data: `eq_wait_local:${_j.id}` },
                ]],
              },
            });
          }
        } else {
          const _disp = await dispatchHybridFallback(env, { topic: _j.topic, niche: _j.niche, forceRun: true, queueId: _j.id });
          await _cmdSendTg(
            env,
            _disp.ok
              ? `[QUEUE] Added #${_j.id} (pref=auto, hybrid_auto) — Laptop OFFLINE (${_w.reason}), so GitHub Cloud was triggered immediately!\nTopic: ${_j.topic}\nNiche: ${_j.niche}`
              : `[QUEUE] Added #${_j.id} (pref=auto, hybrid_auto) — Laptop OFFLINE (${_w.reason}); immediate GH dispatch skipped (${_disp.error}). 30-min safety-net takeover will pick it up.\nTopic: ${_j.topic}`,
            _cChatId
          );
        }
        return;
      }
      if (_cCmd === "/trend") {
        const _ctxT = await loadLiveContext(env);
        const _qSum = await getEpisodeQueueSummary(env);
        const _takenSlugs = new Set((_qSum.ok ? _qSum.recent : []).map((x) => slugifyTopic(x.topic)));
        const _pick = (_ctxT.trendingPool || []).find((x) => x?.topic && !_takenSlugs.has(slugifyTopic(x.topic)));
        if (!_pick) {
          await _cmdSendTg(env, "[TREND] No unseen topic found in Supabase trending pool right now. Try /make <topic> or send 'scan'.", _cChatId);
          return;
        }
        const _enq = await enqueueEpisodeJob(env, {
          topic: _pick.topic,
          niche: _pick.niche || detectNicheHeuristic(_pick.topic),
          source: "telegram",
          forceGh: false,
        });
        if (!_enq.ok) {
          await _cmdSendTg(env, `[TREND] Enqueue failed: ${_enq.error}`, _cChatId);
          return;
        }
        const _j = _enq.job || {};
        if (_enq.deduped) {
          await _cmdSendTg(env, `[TREND] Already queued #${_j.id}\nTopic: ${_j.topic}\nNiche: ${_j.niche}`, _cChatId);
          return;
        }
        const [_w, _rp] = await Promise.all([getLocalWorkerHeartbeat(env, 240), getRenderPolicy(env)]);
        if (!_w.online && _rp === "local_only_default") {
          const _aw = isWithinAwakeWindowIst(env);
          if (!_aw.active) {
            await _cmdSendTg(env, `😴 Queued #${_j.id} (${_j.topic}) — scheduled sleep window active (next awake: ${_aw.nextLabel}). Awake window mein Local 3D pickup karega.`, _cChatId);
          } else {
            await tgApi(tg.token, "sendMessage", {
              chat_id: _cChatId,
              text: `⏸️ Laptop worker offline hai — #${_j.id} (${_j.topic}) waiting for Antigravity 3D.\nLaptop ON hai toh Desktop par Start-Studio-Worker.bat chalao.`,
              reply_markup: {
                inline_keyboard: [[
                  { text: "⚡ Force Cloud 2D", callback_data: `eq_force_gh:${_j.id}` },
                  { text: "⏳ Wait for Laptop", callback_data: `eq_wait_local:${_j.id}` },
                ]],
              },
            });
          }
          return;
        }
        let _routeMsg = `Local laptop worker is ONLINE (${_w.age_sec}s ago) — will pick it up shortly.`;
        if (!_w.online) {
          const _disp = await dispatchHybridFallback(env, { topic: _j.topic, niche: _j.niche, forceRun: true, queueId: _j.id });
          _routeMsg = _disp.ok
            ? `Laptop OFFLINE (${_w.reason}, hybrid_auto) — GitHub Cloud triggered immediately!`
            : `Laptop OFFLINE (${_w.reason}, hybrid_auto) — dispatch skipped (${_disp.error}); 30-min takeover will pick it up.`;
        }
        await _cmdSendTg(
          env,
          `[TREND] Queued #${_j.id}\nTopic: ${_j.topic}\nNiche: ${_j.niche}\nSource: ${_pick.source || "trending_pool"}\n${_routeMsg}`,
          _cChatId
        );
        return;
      }
      if (_cCmd === "/pause" || _cCmd === "/resume") {
        const _out = await runSharedBrain({ env, source: "telegram", userText: _cCmd, origin });
        await _cmdSendTg(env, _out.reply, _cChatId);
        return;
      }
      if (_cCmd === "/force_gh") {
        if (!_cArg) {
          await _cmdSendTg(env, "Usage: /force_gh <topic>", _cChatId);
          return;
        }
        const _parsed = parseTopicAndNiche(_cArg);
        const _enq = await enqueueEpisodeJob(env, { topic: _parsed.topic, niche: _parsed.niche, source: "telegram", forceGh: true });
        if (!_enq.ok) {
          await _cmdSendTg(env, `[FORCE GH] Enqueue failed: ${_enq.error}`, _cChatId);
          return;
        }
        const _j = _enq.job || {};
        const _disp = await dispatchHybridFallback(env, { topic: _j.topic, niche: _j.niche, forceRun: true, queueId: _j.id });
        await _cmdSendTg(
          env,
          _disp.ok
            ? `[FORCE GH] Queued #${_j.id} (runner_preference=github) & dispatched ${HYBRID_WORKFLOW_FILE}!\nTopic: ${_j.topic}\nTag: [GH FALLBACK]`
            : `[FORCE GH] Queued #${_j.id} (runner_preference=github), waiting for next GH run.\nDispatch skipped: ${_disp.error}`,
          _cChatId
        );
        return;
      }
      if (_cCmd === "/cmd" || _cCmd === "/commander") {
        if (!_cArg) {
          await _cmdSendTg(env, "Usage: /cmd <sawal ya bug>\nCommands: /health, /editorial <topic>, /editorial_render <topic>", _cChatId);
          return;
        }
        const _h = await _cmdHealth(env);
        const _out = await _cmdBrain(env, _cArg, _h);
        await _cmdSendTg(env, `${_out.reply}\n\n[${_out.brain}]`, _cChatId);
        return;
      }
      if (_cCmd === "/editorial" || _cCmd === "/boardroom" || _cCmd === "/editorial_render") {
        const _wantRender = _cCmd === "/editorial_render";
        if (!_cArg) {
          await _cmdSendTg(env, `Usage: ${_cCmd} <topic>`, _cChatId);
          return;
        }
        const _disp = await _dispatchEditorial(env, { topic: _cArg, niche: "editorial_real_media", renderVideo: _wantRender });
        if (_disp.ok) {
          await _cmdSendTg(env, `[COMMANDER] Editorial Boardroom dispatched!\nTopic: ${_cArg}\nMode: ${_wantRender ? "Research + 1080p Render" : "Research + Audit Only"}\nRepo: ${_disp.repo}`, _cChatId);
        } else {
          await _cmdSendTg(env, `[COMMANDER] Dispatch failed: ${_disp.error}`, _cChatId);
        }
        return;
      }
      if (_cCmd === "/watchlist") {
        const [_wl, _igOk] = await Promise.all([loadWatchlist(env), isInstagramConnected(env)]);
        if (!_wl.length) {
          await _cmdSendTg(env, "👀 Watchlist abhi khaali hai.\nAdd: /watch yt @FactTechz ya /watch ig @handle\nRemove: /unwatch @FactTechz", _cChatId);
          return;
        }
        const _wlLines = _wl.map((c, idx) => {
          const st = c.platform === "instagram" ? (_igOk ? "active" : "waiting_ig") : (c.status || "active");
          const aq = c.auto_queue !== false ? "auto" : "alert";
          return `${idx + 1}. [${c.platform.toUpperCase()}] ${c.handle} (${st}, ${aq})${c.last_video_title ? ` · last: ${String(c.last_video_title).slice(0, 44)}` : ""}`;
        });
        const _ytActiveCnt = _wl.filter((c) => c.platform === "youtube" && c.enabled !== false).length;
        await _cmdSendTg(
          env,
          [`👀 Creator Watchlist (${_wl.length}):`, ..._wlLines, "", `All ${_ytActiveCnt} YouTube RSS feeds are active (Instagram link is NOT required for YouTube tracking).`].join("\n"),
          _cChatId
        );
        return;
      }
      if (_cCmd === "/watch") {
        const toks = _cArg.split(/\s+/).filter(Boolean);
        let plat = "youtube";
        let target = "";
        let niche = "";
        if (toks.length >= 2 && ["yt", "youtube", "ig", "insta", "instagram"].includes(toks[0].toLowerCase())) {
          plat = ["ig", "insta", "instagram"].includes(toks[0].toLowerCase()) ? "instagram" : "youtube";
          target = toks[1];
          niche = toks[2] ? toks[2].replace(/^\[|\]$/g, "") : "";
        } else if (toks.length >= 1) {
          target = toks[0];
          if (/instagram\.com/i.test(target)) plat = "instagram";
          niche = toks[1] ? toks[1].replace(/^\[|\]$/g, "") : "";
        }
        if (!target) {
          await _cmdSendTg(env, "Usage:\n/watch yt @FactTechz [niche]\n/watch ig @username [niche]", _cChatId);
          return;
        }
        const resAdd = await addWatchlistCreator({ env, platform: plat, handle: target, niche, auto_queue: true });
        if (!resAdd.ok) {
          await _cmdSendTg(env, `❌ Watchlist add fail: ${resAdd.error}`, _cChatId);
          return;
        }
        const c = resAdd.creator;
        await _cmdSendTg(
          env,
          `✅ Added to Watchlist: [${c.platform.toUpperCase()}] ${c.handle} (${c.status})${c.channel_id ? `\nChannel ID: ${c.channel_id}` : ""}${c.status === "pending_ig_oauth" ? "\nNote: YouTube RSS tracking active hai; sirf IG handles ko Instagram account link chahiye." : ""}`,
          _cChatId
        );
        return;
      }
      if (_cCmd === "/unwatch") {
        const toks = _cArg.split(/\s+/).filter(Boolean);
        let plat = "";
        let target = "";
        if (toks.length >= 2 && ["yt", "youtube", "ig", "insta", "instagram"].includes(toks[0].toLowerCase())) {
          plat = ["ig", "insta", "instagram"].includes(toks[0].toLowerCase()) ? "instagram" : "youtube";
          target = toks[1];
        } else if (toks.length >= 1) {
          target = toks[0];
        }
        if (!target) {
          await _cmdSendTg(env, "Usage: /unwatch @FactTechz", _cChatId);
          return;
        }
        const resRm = await removeWatchlistCreator({ env, handle: target, platform: plat });
        await _cmdSendTg(env, resRm.ok ? `🗑️ Removed ${target} from Watchlist.` : `❌ ${resRm.error}`, _cChatId);
        return;
      }
    }

    // 0. TELEGRAM UNLIMITED VAULT CHANNEL AUTO-BIND & MANUAL ASSET INDEXING (channel_post)
    if (update.channel_post) {
      const cp = update.channel_post;
      const vChatId = String(cp.chat?.id || "");
      const vTitle = String(cp.chat?.title || "Media Vault").trim();
      const cpText = String(cp.text || cp.caption || "").trim();
      if (vChatId) {
        const prevCfg = (await sbStorageGetJson(env, VAULT_CFG_PATH).catch(() => null)) || {};
        const isFirstBind = String(prevCfg.vault_channel_id || "") !== vChatId;
        await sbStoragePutJson(env, VAULT_CFG_PATH, {
          vault_channel_id: vChatId,
          title: vTitle,
          bound_at: istNow().display,
        });
        if (isFirstBind || /hello|vault|connect|ready/i.test(cpText)) {
          await tgApi(tg.token, "sendMessage", {
            chat_id: vChatId,
            text: `✅ Shorts Empire Unlimited Media Vault CONNECTED!\nChannel: ${vTitle}\nID: ${vChatId}\nAb har ghante saare 7 niches ke real YouTube clips, photos aur verified facts yahin automatically archive honge!`,
          });
          if (tg.chatId && tg.chatId !== vChatId) {
            await tgApi(tg.token, "sendMessage", {
              chat_id: tg.chatId,
              text: `🗄️ Telegram Unlimited Vault Channel (${vTitle}) successfully connect ho gaya bhai! Ab har niche ke real creator clips & verified photos isi vault mein save aur reuse honge.`,
            });
          }
        }
        // If Prince manually drops a photo or video into the Vault Channel, auto-index it by niche!
        const hasV = Boolean(cp.video);
        const hasP = Array.isArray(cp.photo) && cp.photo.length > 0;
        if (hasV || hasP) {
          const fid = hasV ? String(cp.video.file_id || "") : String(cp.photo[cp.photo.length - 1].file_id || "");
          const nicheMatch = cpText.match(/#(breaking_news|cricket_sports|finance_business|tech_ai|india_geopolitics|science_mystery|history_untold)\b/i);
          const targetNiche = nicheMatch ? nicheMatch[1].toLowerCase() : detectNicheHeuristic(cpText);
          if (fid) {
            const idxPath = `_vault_index/${targetNiche}.json`;
            const idxData = (await sbStorageGetJson(env, idxPath).catch(() => null)) || { items: [] };
            const items = Array.isArray(idxData.items) ? idxData.items : [];
            if (!items.some((x) => x && x.file_id === fid)) {
              const tags = (cpText.toLowerCase().match(/[a-z0-9]{3,}/g) || []).slice(0, 10);
              items.push({
                file_id: fid,
                message_id: Number(cp.message_id || 0),
                niche: targetNiche,
                media_type: hasV ? "video" : "photo",
                topic: (cpText || "Creator Vault Media").slice(0, 120),
                tags,
                source: "CREATOR_VAULT",
                facts: cpText.slice(0, 240),
                quality_score: 95,
                added_at: istNow().display,
              });
              await sbStoragePutJson(env, idxPath, { niche: targetNiche, count: items.slice(-350).length, updated_at: istNow().display, items: items.slice(-350) });
            }
          }
        }
      }
      return;
    }

    // 1. INLINE BUTTONS
    if (update.callback_query) {
      const cq = update.callback_query;
      const chatId = String(cq.message?.chat?.id || cq.from?.id || "");
      if (!tg.chatId || chatId !== tg.chatId) {
        await tgApi(tg.token, "answerCallbackQuery", { callback_query_id: cq.id, text: "Unauthorized." });
        return;
      }
      const [cmd, idStr, extraArg] = String(cq.data || "").split(":");
      const draftId = Number(idStr || 0);

      // Phase v16 Universal Bot Callbacks: confirmation, pagination, private-YT alarm ack
      if (cmd === "v16_ok" || cmd === "v16_no") {
        await tgApi(tg.token, "answerCallbackQuery", {
          callback_query_id: cq.id,
          text: cmd === "v16_ok" ? "Running..." : "Cancelled",
        });
        if (cq.message?.message_id) {
          await tgApi(tg.token, "editMessageReplyMarkup", {
            chat_id: chatId,
            message_id: cq.message.message_id,
            reply_markup: { inline_keyboard: [] },
          }).catch(() => {});
        }
        const cbOut = await executeV16ConfirmCallback({
          env,
          data: String(cq.data || ""),
          tgToken: tg.token,
          chatId,
          sbRestFn: sbRest,
        });
        const norm = normalizeTelegramPayload(cbOut);
        await tgApi(tg.token, "sendMessage", {
          chat_id: chatId,
          text: norm.text,
          ...(norm.reply_markup ? { reply_markup: norm.reply_markup } : {}),
        });
        await appendChatHistory(env, "telegram", "tool", `${cmd} ${String(cq.data || "")} -> ${sanitizeForLog(cbOut)}`, sbRest);
        await appendChatHistory(env, "telegram", "assistant", norm.text, sbRest);
        return;
      }
      if (cmd === "v16_vnext") {
        const parts = String(cq.data || "").split(":");
        const off = Number(parts[1] || 0);
        const idsStr = parts.slice(2).join(":");
        await tgApi(tg.token, "answerCallbackQuery", { callback_query_id: cq.id, text: "Sending videos..." });
        const vOut = await executeSendVideoBatch({
          env,
          tgToken: tg.token,
          chatId,
          queueIds: idsStr,
          offset: off,
          restFn: sbRest,
        });
        const norm = normalizeTelegramPayload(vOut);
        await tgApi(tg.token, "sendMessage", {
          chat_id: chatId,
          text: norm.text,
          ...(norm.reply_markup ? { reply_markup: norm.reply_markup } : {}),
        });
        await appendChatHistory(env, "telegram", "tool", `v16_vnext off=${off} -> ${sanitizeForLog(vOut)}`, sbRest);
        return;
      }
      if (cmd === "v16_bnext") {
        const off = Number(idStr || 0);
        await tgApi(tg.token, "answerCallbackQuery", { callback_query_id: cq.id, text: "Loading more..." });
        const bOut = await buildEvergreenBankPayload(env, off, sbRest, 15);
        await tgApi(tg.token, "sendMessage", {
          chat_id: chatId,
          text: bOut.text,
          ...(bOut.reply_markup ? { reply_markup: bOut.reply_markup } : {}),
        });
        await appendChatHistory(env, "telegram", "assistant", bOut.text, sbRest);
        return;
      }
      if (cmd === "yt_pub_ack" || cmd === "eq_pub_ack") {
        await tgApi(tg.token, "answerCallbackQuery", { callback_query_id: cq.id, text: "Alarm stopped ✅" });
        const ackOut = await acknowledgePrivateYtAlarm({ env, queueId: draftId, sbRestFn: sbRest });
        if (ackOut.ok && cq.message?.message_id) {
          await tgApi(tg.token, "editMessageReplyMarkup", {
            chat_id: chatId,
            message_id: cq.message.message_id,
            reply_markup: { inline_keyboard: [] },
          }).catch(() => {});
        }
        await tgApi(tg.token, "sendMessage", { chat_id: chatId, text: ackOut.summary || "Alarm acknowledged." });
        await appendChatHistory(env, "telegram", "tool", `${cmd}:${draftId} -> ${sanitizeForLog(ackOut)}`, sbRest);
        await appendChatHistory(env, "telegram", "assistant", ackOut.summary || "Alarm acknowledged.", sbRest);
        return;
      }

      // Phase 3B shared episode_queue inline buttons
      if (cmd === "eq_edit") {
        await tgApi(tg.token, "answerCallbackQuery", { callback_query_id: cq.id, text: `Edit menu #${draftId}` });
        const menu = buildEditMenuPayload(draftId, 0);
        await tgApi(tg.token, "sendMessage", { chat_id: chatId, text: menu.text, reply_markup: menu.reply_markup });
        return;
      }
      if (cmd === "eq_etog") {
        const mask = Number(extraArg || 0);
        await tgApi(tg.token, "answerCallbackQuery", { callback_query_id: cq.id });
        const menu = buildEditMenuPayload(draftId, mask);
        await tgApi(tg.token, "editMessageText", {
          chat_id: chatId,
          message_id: cq.message?.message_id,
          text: menu.text,
          reply_markup: menu.reply_markup,
        });
        return;
      }
      if (cmd === "eq_ecan") {
        await tgApi(tg.token, "answerCallbackQuery", { callback_query_id: cq.id, text: "Cancelled" });
        await tgApi(tg.token, "editMessageText", {
          chat_id: chatId,
          message_id: cq.message?.message_id,
          text: `❌ Edit request cancelled for #${draftId}.`,
        });
        return;
      }
      if (cmd === "eq_enote") {
        const mask = Number(extraArg || 0);
        await tgApi(tg.token, "answerCallbackQuery", { callback_query_id: cq.id, text: "Send custom note" });
        await tgApi(tg.token, "sendMessage", {
          chat_id: chatId,
          text: `[EDIT_QUEUE #${draftId} | MASK=${mask}]\nApna custom edit note is message par reply karke bhejo (selected flags automatically include honge):`,
          reply_markup: { force_reply: true, selective: true },
        });
        return;
      }
      if (cmd === "eq_esub") {
        const mask = Number(extraArg || 0);
        if (!mask) {
          await tgApi(tg.token, "answerCallbackQuery", {
            callback_query_id: cq.id,
            text: "Kam se kam 1 option select karo ya Custom Note dabao!",
            show_alert: true,
          });
          return;
        }
        await tgApi(tg.token, "answerCallbackQuery", { callback_query_id: cq.id, text: "Queueing edit..." });
        const sub = await submitStructuredEdit({ env, tg, chatId, queueId: draftId, mask });
        if (sub.ok) {
          await tgApi(tg.token, "editMessageText", {
            chat_id: chatId,
            message_id: cq.message?.message_id,
            text: `✅ Edit submitted as #${sub.newId} (Runner: ${sub.runner}).`,
          });
        }
        return;
      }
      if (cmd === "eq_cap") {
        await tgApi(tg.token, "answerCallbackQuery", { callback_query_id: cq.id, text: `Caption #${draftId}` });
        await openCaptionEditorMenu({ env, tg, chatId, queueId: draftId });
        return;
      }
      if (["eq_capt", "eq_capd", "eq_caph"].includes(cmd)) {
        const fieldMap = { eq_capt: "title", eq_capd: "description", eq_caph: "hashtags" };
        const field = fieldMap[cmd];
        await tgApi(tg.token, "answerCallbackQuery", { callback_query_id: cq.id, text: `Edit ${field}` });
        const hint = field === "hashtags"
          ? "Space ya comma se separated hashtags is message par reply karke bhejo (e.g. #UPI #RBI #Finance):"
          : `Naya ${field} is message par reply karke bhejo:`;
        await tgApi(tg.token, "sendMessage", {
          chat_id: chatId,
          text: `[EDIT_CAPTION #${draftId} | FIELD=${field}]\n${hint}`,
          reply_markup: { force_reply: true, selective: true },
        });
        return;
      }
      if (cmd === "eq_capx") {
        await tgApi(tg.token, "answerCallbackQuery", { callback_query_id: cq.id, text: "Cancelled" });
        await tgApi(tg.token, "editMessageText", {
          chat_id: chatId,
          message_id: cq.message?.message_id,
          text: `❌ Caption edit cancelled for #${draftId}.`,
        });
        return;
      }
      // [PATCH] Patch 5B: Morning Digest inline buttons
      if (cmd === "md_pick") {
        const idx = Number(draftId || 0);
        const state = await _mdLoadState(env);
        const cands = Array.isArray(state?.candidates) ? state.candidates : [];
        const picked = cands[idx];
        if (!picked || !picked.title) {
          await tgApi(tg.token, "answerCallbackQuery", { callback_query_id: cq.id, text: "Topic expired ya nahi mila.", show_alert: true });
          return;
        }
        await tgApi(tg.token, "answerCallbackQuery", { callback_query_id: cq.id, text: `Queueing #${idx + 1}...` });
        await enqueueDigestTopic({ env, tg, chatId, title: picked.title, niche: picked.niche, source: "telegram" });
        return;
      }
      if (cmd === "md_add") {
        const { dateKey } = _mdIstNow();
        await tgApi(tg.token, "answerCallbackQuery", { callback_query_id: cq.id, text: "Send custom topic" });
        await tgApi(tg.token, "sendMessage", {
          chat_id: chatId,
          text: `[MORNING_ADD_TOPIC | DATE=${dateKey}]\nApna custom topic is message par reply karke bhejo:`,
          reply_markup: { force_reply: true, selective: true },
        });
        return;
      }
      if (cmd === "md_alarm_seen") {
        const dk = String(idStr || _mdIstNow().dateKey);
        await tgApi(tg.token, "answerCallbackQuery", { callback_query_id: cq.id, text: "Alarm stopped ✅" });
        const st = (await _mdLoadState(env)) || {};
        st.alarm_date_ist = dk;
        st.alarm_seen = true;
        st.alarm_seen_at_utc = new Date().toISOString();
        await _mdSaveState(env, st);
        if (cq.message?.message_id) {
          await tgApi(tg.token, "editMessageReplyMarkup", { chat_id: chatId, message_id: cq.message.message_id, reply_markup: { inline_keyboard: [] } }).catch(() => {});
        }
        await tgApi(tg.token, "sendMessage", { chat_id: chatId, text: `✅ Morning briefing acknowledged (${dk}) — MacroDroid alarm stopped.` });
        return;
      }
      if (cmd === "bn_queue" || cmd === "bn_skip") {
        const idx = Number(idStr || 0);
        await tgApi(tg.token, "answerCallbackQuery", { callback_query_id: cq.id, text: cmd === "bn_queue" ? "Queueing breaking..." : "Skipped" });
        if (cq.message?.message_id) {
          await tgApi(tg.token, "editMessageReplyMarkup", { chat_id: chatId, message_id: cq.message.message_id, reply_markup: { inline_keyboard: [] } }).catch(() => {});
        }
        if (cmd === "bn_skip") {
          await tgApi(tg.token, "sendMessage", { chat_id: chatId, text: "⏭️ Urgent breaking alert skipped." });
          return;
        }
        const bSt = (await _mdLoadState(env, "breaking_alarm_state")) || {};
        const items = Array.isArray(bSt.pending_items) ? bSt.pending_items : [];
        const picked = items[idx];
        if (!picked?.title) {
          await tgApi(tg.token, "sendMessage", { chat_id: chatId, text: "⚠️ Breaking topic expired ya nahi mila." });
          return;
        }
        await enqueueDigestTopic({ env, tg, chatId, title: picked.title, niche: picked.niche || "breaking_news", source: "telegram" });
        return;
      }
      if (cmd === "md_auto") {
        const state = await _mdLoadState(env);
        const cands = Array.isArray(state?.candidates) ? state.candidates : [];
        const pickedLow = new Set((state?.picked_topics || []).map((t) => String(t).trim().toLowerCase()));
        const top = cands.find((c) => c?.title && !pickedLow.has(String(c.title).trim().toLowerCase()));
        if (!top) {
          await tgApi(tg.token, "answerCallbackQuery", { callback_query_id: cq.id, text: "Koi naya topic nahi bacha.", show_alert: true });
          return;
        }
        await tgApi(tg.token, "answerCallbackQuery", { callback_query_id: cq.id, text: "Auto-picking top topic..." });
        await enqueueDigestTopic({ env, tg, chatId, title: top.title, niche: top.niche, source: "telegram" });
        return;
      }
      // [PATCH] Daytime News Pulse inline buttons (uses separate news_pulse_state)
      if (cmd === "mp_pick") {
        const idx = Number(draftId || 0);
        const pState = await _mdLoadState(env, "news_pulse_state");
        const cands = Array.isArray(pState?.candidates) ? pState.candidates : [];
        const picked = cands[idx];
        if (!picked || !picked.title) {
          await tgApi(tg.token, "answerCallbackQuery", { callback_query_id: cq.id, text: "Pulse topic expired ya nahi mila.", show_alert: true });
          return;
        }
        await tgApi(tg.token, "answerCallbackQuery", { callback_query_id: cq.id, text: `Queueing Pulse #${idx + 1}...` });
        const enqOut = await enqueueDigestTopic({ env, tg, chatId, title: picked.title, niche: picked.niche, source: "telegram" });
        if (enqOut?.ok && pState) {
          const pTops = Array.isArray(pState.picked_topics) ? [...pState.picked_topics] : [];
          if (!pTops.includes(picked.title)) pTops.push(picked.title);
          pState.picked_topics = pTops;
          await _mdSaveState(env, pState, "news_pulse_state");
        }
        return;
      }
      if (cmd === "eq_force_gh") {
        await tgApi(tg.token, "answerCallbackQuery", { callback_query_id: cq.id, text: `Forcing Cloud 2D #${draftId}...` });
        const rowRes = await sbRest(env, `episode_queue?id=eq.${draftId}&select=id,topic,niche,status&limit=1`);
        const row = rowRes.ok && Array.isArray(rowRes.data) && rowRes.data[0] ? rowRes.data[0] : null;
        if (!row) {
          await tgApi(tg.token, "sendMessage", { chat_id: chatId, text: `❌ Queue #${draftId} nahi mila.` });
          return;
        }
        if (["published", "completed", "approved", "scheduled", "claimed_local", "claimed_gh"].includes(String(row.status || ""))) {
          await tgApi(tg.token, "sendMessage", { chat_id: chatId, text: `⚠️ Queue #${draftId} already '${row.status}' hai — Cloud 2D force skip kiya.` });
          return;
        }
        const updBody = { runner_preference: "github" };
        if (row.status === "failed" || row.status === "rejected") {
          updBody.status = "pending";
          updBody.retry_count = 0;
          updBody.claimed_by = null;
          updBody.claimed_at = null;
          updBody.heartbeat_at = null;
          updBody.error_log = null;
        }
        const upd = await sbRest(env, `episode_queue?id=eq.${draftId}`, { method: "PATCH", body: updBody });
        if (!upd.ok) {
          await tgApi(tg.token, "sendMessage", { chat_id: chatId, text: `❌ Update fail hua (#${draftId}): ${upd.error || "unknown"}` });
          return;
        }
        await _updateOfflineAlertUserResponse(env, draftId, "force_gh");
        const disp = await dispatchHybridFallback(env, { topic: row.topic || "", niche: row.niche || "breaking_news", forceRun: true, queueId: draftId });
        await tgApi(tg.token, "sendMessage", {
          chat_id: chatId,
          text: disp.ok
            ? `⚡ Queue #${draftId} switched to runner_preference='github' & dispatched Cloud 2D immediately!\n📌 ${row.topic || ""}`
            : `⚠️ Queue #${draftId} set to runner_preference='github', dispatch failed (${disp.error || "GITHUB_PAT missing"}). Next 30-min check will pick it up.`,
        });
        return;
      }
      if (cmd === "eq_wait_local") {
        await tgApi(tg.token, "answerCallbackQuery", { callback_query_id: cq.id, text: `Locked Local 3D #${draftId}` });
        const rowRes = await sbRest(env, `episode_queue?id=eq.${draftId}&select=id,topic,status&limit=1`);
        const row = rowRes.ok && Array.isArray(rowRes.data) && rowRes.data[0] ? rowRes.data[0] : null;
        if (!row) {
          await tgApi(tg.token, "sendMessage", { chat_id: chatId, text: `❌ Queue #${draftId} nahi mila.` });
          return;
        }
        const updBody = { runner_preference: "local" };
        const wasFailed = String(row.status || "") === "failed";
        if (wasFailed) {
          updBody.status = "pending";
          updBody.retry_count = 0;
          updBody.claimed_by = null;
          updBody.claimed_at = null;
          updBody.heartbeat_at = null;
          updBody.error_log = null;
        }
        const upd = await sbRest(env, `episode_queue?id=eq.${draftId}`, { method: "PATCH", body: updBody });
        if (!upd.ok) {
          await tgApi(tg.token, "sendMessage", { chat_id: chatId, text: `❌ Update fail hua (#${draftId}): ${upd.error || "unknown"}` });
          return;
        }
        await _updateOfflineAlertUserResponse(env, draftId, "wait_local");
        await tgApi(tg.token, "sendMessage", {
          chat_id: chatId,
          text: `⏳ Locked #${draftId} to Local 3D${wasFailed ? " (reset failed → pending)" : ""} (laptop wake/Start-Studio-Worker.bat ka wait karega). Is job par 1h deadline auto-fallback aur 30-min alerts paused hain.`,
        });
        return;
      }
      if (cmd === "eq_resched_menu") {
        await tgApi(tg.token, "answerCallbackQuery", { callback_query_id: cq.id, text: `Reschedule #${draftId}` });
        const menu = buildRescheduleMenuPayload(draftId);
        await tgApi(tg.token, "sendMessage", { chat_id: chatId, text: menu.text, reply_markup: menu.reply_markup });
        return;
      }
      if (cmd === "eq_rcustom") {
        await tgApi(tg.token, "answerCallbackQuery", { callback_query_id: cq.id, text: "Send date/time" });
        await tgApi(tg.token, "sendMessage", {
          chat_id: chatId,
          text: `[RESCHEDULE #${draftId}]\nNayi date aur IST time reply karke bhejo (e.g. "30 Dec 7:30 pm" ya "2026-12-31 19:00"):`,
          reply_markup: { force_reply: true, selective: true },
        });
        return;
      }
      if (cmd === "eq_rcan") {
        await tgApi(tg.token, "answerCallbackQuery", { callback_query_id: cq.id, text: "Cancelled" });
        if (cq.message?.message_id) {
          await tgApi(tg.token, "editMessageText", { chat_id: chatId, message_id: cq.message.message_id, text: `❌ Reschedule cancelled for #${draftId}.` });
        }
        return;
      }
      if (cmd === "eq_need_approve") {
        await tgApi(tg.token, "answerCallbackQuery", { callback_query_id: cq.id, text: `Pehle Approve dabao (#${draftId})!`, show_alert: true });
        await tgApi(tg.token, "sendMessage", {
          chat_id: chatId,
          text: `🔒 Queue #${draftId} abhi awaiting_approval (unapproved) hai. Reschedule karne se pehle Approve dabao.`,
          reply_markup: { inline_keyboard: [[{ text: `✅ Approve #${draftId}`, callback_data: `eq_approve:${draftId}` }, { text: "❌ Cancel", callback_data: `eq_rcan:${draftId}` }]] },
        });
        return;
      }
      if (cmd === "eq_rset" || cmd === "eq_rforce") {
        const isForce = cmd === "eq_rforce";
        const parts = String(cq.data || "").split(":");
        const ds = String(parts[2] || "");
        const ts = String(parts[3] || "1930");
        await tgApi(tg.token, "answerCallbackQuery", { callback_query_id: cq.id, text: isForce ? "Forcing slot..." : "Checking cap..." });
        if (!/^\d{8}$/.test(ds)) {
          await tgApi(tg.token, "sendMessage", { chat_id: chatId, text: `❌ Invalid date for #${draftId}.` });
          return;
        }
        const dateKey = `${ds.slice(0, 4)}-${ds.slice(4, 6)}-${ds.slice(6, 8)}`;
        const hh = /^\d{4}$/.test(ts) ? Number(ts.slice(0, 2)) : 19;
        const mm = /^\d{4}$/.test(ts) ? Number(ts.slice(2, 4)) : 30;
        const rRes = await performRescheduleWithCapCheck(env, sbRest, { queueId: draftId, dateKey, hh, mm, overrideCap: isForce });
        if (rRes.ok && cq.message?.message_id) {
          await tgApi(tg.token, "editMessageReplyMarkup", { chat_id: chatId, message_id: cq.message.message_id, reply_markup: { inline_keyboard: [] } }).catch(() => {});
        }
        await tgApi(tg.token, "sendMessage", {
          chat_id: chatId,
          text: rRes.summary || "Done.",
          ...(rRes.reply_markup ? { reply_markup: rRes.reply_markup } : {}),
        });
        return;
      }
      if (cmd === "eq_rswap") {
        const otherId = Number(extraArg || 0);
        await tgApi(tg.token, "answerCallbackQuery", { callback_query_id: cq.id, text: `Swapping #${draftId} ⇄ #${otherId}...` });
        const sRes = await performSwapSchedule(env, sbRest, draftId, otherId);
        if (sRes.ok && cq.message?.message_id) {
          await tgApi(tg.token, "editMessageReplyMarkup", { chat_id: chatId, message_id: cq.message.message_id, reply_markup: { inline_keyboard: [] } }).catch(() => {});
        }
        await tgApi(tg.token, "sendMessage", {
          chat_id: chatId,
          text: sRes.summary || "Done.",
          ...(sRes.reply_markup ? { reply_markup: sRes.reply_markup } : {}),
        });
        return;
      }
      if (cmd === "eq_unapprove") {
        await tgApi(tg.token, "answerCallbackQuery", { callback_query_id: cq.id, text: `Holding #${draftId}...` });
        const uRes = await performUnapproveHold(env, sbRest, draftId);
        if (uRes.ok && cq.message?.message_id) {
          await tgApi(tg.token, "editMessageReplyMarkup", { chat_id: chatId, message_id: cq.message.message_id, reply_markup: { inline_keyboard: [] } }).catch(() => {});
        }
        await tgApi(tg.token, "sendMessage", {
          chat_id: chatId,
          text: uRes.summary || "Done.",
          ...(uRes.reply_markup ? { reply_markup: uRes.reply_markup } : {}),
        });
        return;
      }
      if (["eq_approve", "eq_schedule", "eq_post_now", "eq_reject"].includes(cmd)) {
        const eqAct = cmd.replace(/^eq_/, "");
        await tgApi(tg.token, "answerCallbackQuery", { callback_query_id: cq.id, text: `Processing ${eqAct.toUpperCase()} #${draftId}...` });
        const cbRes = await handleEpisodeCallbackAction({ env, queueId: draftId, action: eqAct });
        if (cbRes.ok && cq.message?.message_id) {
          // Double-tap guard: clear stale inline buttons on the tapped card
          await tgApi(tg.token, "editMessageReplyMarkup", { chat_id: chatId, message_id: cq.message.message_id, reply_markup: { inline_keyboard: [] } }).catch(() => {});
        }
        await tgApi(tg.token, "sendMessage", {
          chat_id: chatId,
          text: cbRes.summary || (cbRes.ok ? `Queue #${draftId}: ${eqAct} done.` : `Failed: ${cbRes.error}`),
          ...(cbRes.reply_markup ? { reply_markup: cbRes.reply_markup } : {}),
        });
        return;
      }

      const draft = await getDraftById(env, draftId);

      if (cmd === "approve") {
        if (draft && !draft.from_vault) {
          await sbRest(env, `scheduled_posts?id=eq.${draft.id}`, {
            method: "PATCH",
            body: { status: "approved", updated_at: new Date().toISOString() },
          });
        }
        await tgApi(tg.token, "answerCallbackQuery", { callback_query_id: cq.id, text: `Approved #${draftId}!` });
        await tgApi(tg.token, "sendMessage", {
          chat_id: chatId,
          text: `✅ Draft #${draft?.id || draftId} APPROVED & LOCKED!\n📌 ${draft?.topic || "Latest Short"}\n🕒 Slot: ${draft?.scheduled_for_ist || "Next publish slot"}`,
        });
      } else if (cmd === "pubnow") {
        if (draft && !draft.from_vault) {
          await sbRest(env, `scheduled_posts?id=eq.${draft.id}`, {
            method: "PATCH",
            body: { status: "approved", updated_at: new Date().toISOString() },
          });
        }
        await tgApi(tg.token, "answerCallbackQuery", { callback_query_id: cq.id, text: `Publishing #${draftId} now!` });
        const disp = await dispatchWorkflow(env, {
          action: "publish_due",
          niche: draft?.niche || "tech_ai",
          topic: draft?.topic || "",
          style: "auto",
          runConfig: { draft_id: draft?.id || draftId, publish_immediately: true, trigger_source: "telegram_pubnow" },
        });
        await tgApi(tg.token, "sendMessage", {
          chat_id: chatId,
          text: disp.ok
            ? `🚀 Draft #${draft?.id || draftId} APPROVED & IMMEDIATE PUBLISH triggered!`
            : `❌ Publish dispatch failed: ${disp.error}`,
        });
      } else if (cmd === "beatmenu") {
        await tgApi(tg.token, "answerCallbackQuery", { callback_query_id: cq.id, text: "Choose exact beat to fix" });
        await tgApi(tg.token, "sendMessage", {
          chat_id: chatId,
          text: `🎨 Draft #${draft?.id || draftId} — Kaunsa exact Beat fix karna hai?\n(Ya seedha reply likho: "Beat 3 mein photo hata kar radar sim lagao")`,
          reply_markup: {
            inline_keyboard: [
              [
                { text: "Beat 1 (Hook)", callback_data: `fixbeat:${draftId}:1` },
                { text: "Beat 2", callback_data: `fixbeat:${draftId}:2` },
                { text: "Beat 3", callback_data: `fixbeat:${draftId}:3` },
                { text: "Beat 4", callback_data: `fixbeat:${draftId}:4` },
              ],
              [
                { text: "Beat 5", callback_data: `fixbeat:${draftId}:5` },
                { text: "Beat 6", callback_data: `fixbeat:${draftId}:6` },
                { text: "Beat 7", callback_data: `fixbeat:${draftId}:7` },
                { text: "Beat 8", callback_data: `fixbeat:${draftId}:8` },
              ],
              [
                { text: "🔄 Replace ALL Weak Visuals (Fresh Media)", callback_data: `fixbeat:${draftId}:all` },
              ],
            ],
          },
        });
      } else if (cmd === "fixbeat") {
        const beatTag = String(extraArg || "all");
        await tgApi(tg.token, "answerCallbackQuery", { callback_query_id: cq.id, text: `Fixing Beat ${beatTag}...` });
        const fb = beatTag === "all"
          ? "CRITICAL REVISION: Replace EVERY weak, off-topic, or repetitive visual with 100% entity-accurate fresh photography or broadcast motion graphics (RadarCrossSection/TrueChart/WorldClock/CalendarBlocks/NationNodes). Keep narration strong."
          : `TARGETED BEAT REVISION: Keep all other beats intact. COMPLETELY REPLACE Beat ${beatTag}'s visual & archetype with a brand-new, 100% subject-accurate verified photo OR bespoke animated motion graphic (true_chart / radar_sim / world_clock / calendar_blocks / nation_nodes / editorial_highlight). Never reuse the old rejected visual for Beat ${beatTag}!`;
        const disp = await dispatchWorkflow(env, {
          action: "auto_render",
          niche: draft?.niche || "tech_ai",
          topic: draft?.topic || "",
          style: "auto",
          runConfig: {
            draft_id: draft?.from_vault ? 0 : (draft?.id || draftId),
            topic: draft?.topic || "",
            user_feedback: fb,
            force_duplicate: true,
            force_fresh_media: true,
            target_beat: beatTag,
            trigger_source: `telegram_fixbeat_${beatTag}`,
          },
        });
        await tgApi(tg.token, "sendMessage", {
          chat_id: chatId,
          text: disp.ok
            ? `🎨 Targeted Fix LIVE for Draft #${draft?.id || draftId} → Beat ${beatTag.toUpperCase()}!\n📌 ${draft?.topic || "Latest"}\n⚡ Cloud script recall + fresh media forced — updated MP4 ~4-5 min mein aayega.`
            : `❌ Beat fix dispatch failed: ${disp.error}`,
        });
      } else if (cmd === "upmotion") {
        await tgApi(tg.token, "answerCallbackQuery", { callback_query_id: cq.id, text: "Upgrading Motion Graphics!" });
        const disp = await dispatchWorkflow(env, {
          action: "auto_render",
          niche: draft?.niche || "tech_ai",
          topic: draft?.topic || "",
          style: "auto",
          runConfig: {
            draft_id: draft?.from_vault ? 0 : (draft?.id || draftId),
            topic: draft?.topic || "",
            user_feedback: "UPGRADE MOTION GRAPHICS: Convert at least 3 data/explanation beats into bespoke V17 animated motion scenes (radar_sim, true_chart with real chart_points, world_clock, calendar_blocks, nation_nodes, editorial_highlight). Zero flat text boxes!",
            force_duplicate: true,
            force_fresh_media: true,
            trigger_source: "telegram_upmotion",
          },
        });
        await tgApi(tg.token, "sendMessage", {
          chat_id: chatId,
          text: disp.ok
            ? `📊 Motion Graphics Upgrade started for Draft #${draft?.id || draftId}!\n⏳ Bespoke V17 animated scenes render ho rahe hain (~4-5 min).`
            : `❌ Upgrade dispatch failed: ${disp.error}`,
        });
      } else if (cmd === "rehook") {
        await tgApi(tg.token, "answerCallbackQuery", { callback_query_id: cq.id, text: "Rewriting Hook..." });
        const disp = await dispatchWorkflow(env, {
          action: "auto_render",
          niche: draft?.niche || "tech_ai",
          topic: draft?.topic || "",
          style: "auto",
          runConfig: {
            draft_id: draft?.from_vault ? 0 : (draft?.id || draftId),
            topic: draft?.topic || "",
            user_feedback: "REWRITE HOOK ONLY: Make Beat 1 opening 3 seconds 10x sharper with a shocking curiosity gap, bold verified hero visual, and instant tension. Keep the core facts intact.",
            force_duplicate: true,
            trigger_source: "telegram_rehook",
          },
        });
        await tgApi(tg.token, "sendMessage", {
          chat_id: chatId,
          text: disp.ok
            ? `✍️ Viral Hook Rewrite started for Draft #${draft?.id || draftId}!\n⏳ Updated video ~4-5 min mein aayega.`
            : `❌ Rewrite dispatch failed: ${disp.error}`,
        });
      } else if (cmd === "fastpace") {
        await tgApi(tg.token, "answerCallbackQuery", { callback_query_id: cq.id, text: "Switching to Fast Pace!" });
        const disp = await dispatchWorkflow(env, {
          action: "auto_render",
          niche: draft?.niche || "tech_ai",
          topic: draft?.topic || "",
          style: "auto",
          runConfig: {
            draft_id: draft?.from_vault ? 0 : (draft?.id || draftId),
            topic: draft?.topic || "",
            pace: "fast",
            user_feedback: "FASTER RETENTION PACE: Tighten every beat to punchy 7-beat rapid-fire pacing (~32-36 seconds total) with zero filler words and fast visual switches.",
            force_duplicate: true,
            trigger_source: "telegram_fastpace",
          },
        });
        await tgApi(tg.token, "sendMessage", {
          chat_id: chatId,
          text: disp.ok
            ? `⚡ Fast-Pace Re-Render started for Draft #${draft?.id || draftId}!`
            : `❌ Fast-pace dispatch failed: ${disp.error}`,
        });
      } else if (cmd === "autofix") {
        await tgApi(tg.token, "answerCallbackQuery", { callback_query_id: cq.id, text: `Auto-Fix started #${draftId}` });
        const disp = await dispatchWorkflow(env, {
          action: "auto_render",
          niche: draft?.niche || "tech_ai",
          topic: draft?.topic || "",
          style: "auto",
          runConfig: {
            draft_id: draft?.from_vault ? 0 : (draft?.id || draftId),
            topic: draft?.topic || "",
            user_feedback: "Auto-fix all weak or off-topic visuals with authentic real footage/photos and sharp pacing.",
            force_duplicate: true,
            trigger_source: "telegram_autofix",
          },
        });
        await tgApi(tg.token, "sendMessage", {
          chat_id: chatId,
          text: disp.ok
            ? `🔧 Auto-Fix start kar diya Draft #${draft?.id || draftId} ke liye!\n📌 ${draft?.topic || "Auto"}\n⏳ ~4-5 min mein fixed HD Short yahin aayega.`
            : `❌ Auto-Fix dispatch failed: ${disp.error}`,
        });
      } else if (cmd === "newidea") {
        if (draft && !draft.from_vault) {
          await sbRest(env, `scheduled_posts?id=eq.${draft.id}`, { method: "PATCH", body: { status: "cancelled" } });
        }
        await tgApi(tg.token, "answerCallbackQuery", { callback_query_id: cq.id, text: "Picking fresh idea..." });
        const niche = draft?.niche || "tech_ai";
        const disp = await dispatchWorkflow(env, {
          action: "auto_render",
          niche,
          topic: "",
          style: "auto",
          runConfig: { trigger_source: "telegram_newidea" },
        });
        await tgApi(tg.token, "sendMessage", {
          chat_id: chatId,
          text: disp.ok
            ? `💡 Purana Draft #${draftId} cancel karke '${niche}' par ek fresh viral Short start kar diya!`
            : `❌ Fresh idea dispatch failed: ${disp.error}`,
        });
      } else if (cmd === "cancel") {
        if (draft && !draft.from_vault) {
          await sbRest(env, `scheduled_posts?id=eq.${draft.id}`, { method: "PATCH", body: { status: "cancelled" } });
        }
        await tgApi(tg.token, "answerCallbackQuery", { callback_query_id: cq.id, text: `Cancelled #${draftId}.` });
        await tgApi(tg.token, "sendMessage", { chat_id: chatId, text: `🗑️ Draft #${draft?.id || draftId} cancel kar diya.` });
      }
      return;
    }

    // 2. HUMAN MULTIMODAL MESSAGE HANDLER
    const msg = update.message;
    if (!msg) return;
    const chatId = String(msg.chat?.id || "");
    if (!tg.chatId || chatId !== tg.chatId) return;

    const userText = String(msg.text || msg.caption || "").trim();
    const replyText = String(msg.reply_to_message?.caption || msg.reply_to_message?.text || "").trim();
    const hasPhoto = Array.isArray(msg.photo) && msg.photo.length > 0;
    const hasImgDoc = Boolean(msg.document && String(msg.document.mime_type || "").startsWith("image/"));
    const hasVideo = Boolean(msg.video || (msg.document && String(msg.document.mime_type || "").startsWith("video/")));
    const hasVoice = Boolean(msg.voice || msg.audio);

    if (!userText && !hasPhoto && !hasImgDoc && !hasVideo && !hasVoice) return;

    tgApi(tg.token, "sendChatAction", { chat_id: chatId, action: "typing" }).catch(() => {});

    const low = userText.toLowerCase();
    // [PATCH] Direct handler for Custom Note replies on structured edit menu (bypasses LLM)
    const _editReplyMatch = replyText.match(/\[EDIT_QUEUE\s+#(\d+)\s*\|\s*MASK=(\d+)\]/i);
    if (_editReplyMatch && userText) {
      await submitStructuredEdit({
        env,
        tg,
        chatId,
        queueId: Number(_editReplyMatch[1]),
        mask: Number(_editReplyMatch[2]),
        customNote: userText,
      });
      return;
    }
    // [PATCH] Direct handler for Edit Caption force_reply (bypasses LLM)
    const _capReplyMatch = replyText.match(/\[EDIT_CAPTION\s+#(\d+)\s*\|\s*FIELD=(title|description|hashtags)\]/i);
    if (_capReplyMatch && userText) {
      await applyCaptionFieldEdit({
        env,
        tg,
        chatId,
        queueId: Number(_capReplyMatch[1]),
        field: String(_capReplyMatch[2]).toLowerCase(),
        value: userText,
      });
      return;
    }
    // [PATCH] Direct handler for custom Reschedule force_reply (bypasses LLM)
    const _reschedReplyMatch = replyText.match(/\[RESCHEDULE\s+#(\d+)\]/i);
    if (_reschedReplyMatch && userText) {
      const rqId = Number(_reschedReplyMatch[1]);
      const parsedDt = parseScheduleDateIst(userText);
      if (!parsedDt.ok) {
        await tgApi(tg.token, "sendMessage", { chat_id: chatId, text: `❌ Date samajh nahi aayi for #${rqId}. Example: "30 Dec 7:30 pm" ya "2026-12-31 19:00".` });
        return;
      }
      const rOut = await performRescheduleWithCapCheck(env, sbRest, { queueId: rqId, dateKey: parsedDt.dateKey, hh: parsedDt.hh, mm: parsedDt.mm, overrideCap: false });
      await tgApi(tg.token, "sendMessage", { chat_id: chatId, text: rOut.summary || "Done.", ...(rOut.reply_markup ? { reply_markup: rOut.reply_markup } : {}) });
      return;
    }
    // [PATCH] Patch 5B: Direct handler for Morning Digest Add Topic reply
    const _mdAddMatch = replyText.match(/\[MORNING_ADD_TOPIC\s*\|\s*DATE=([0-9-]+)\]/i);
    if (_mdAddMatch && userText) {
      await enqueueDigestTopic({ env, tg, chatId, title: userText, source: "telegram" });
      return;
    }
    // Direct YouTube / Instagram link inspector (before AI Brain)
    const _inspectedUrl = (!hasPhoto && !hasImgDoc && !hasVideo && !hasVoice && userText)
      ? detectInspectableVideoUrl(userText)
      : "";
    if (_inspectedUrl) {
      await tgApi(tg.token, "sendMessage", {
        chat_id: chatId,
        text: "🔍 Link mila! Video scan karke topic, hook aur angle nikaal raha hoon (~30–60s)...",
      });
      const _wDisp = await dispatchWatchlistWorkflow(env, { mode: "inspect_link", inspectUrl: _inspectedUrl });
      if (!_wDisp.ok) {
        await tgApi(tg.token, "sendMessage", {
          chat_id: chatId,
          text: `❌ Link inspector dispatch fail hua: ${_wDisp.error}\n(1-line topic summary bhej do, main turant queue kar dunga.)`,
        });
      }
      return;
    }

    // Phase 3B Unified Shared AI Brain for all plain-text Telegram messages
    if (!hasPhoto && !hasImgDoc && !hasVideo && !hasVoice && userText && !low.startsWith("/start") && !low.startsWith("/help") && !replyText.includes("DAILY VIRAL BRAIN REPORT")) {
      const replyTo = msg.reply_to_message
        ? {
            text: replyText,
            sender: msg.reply_to_message?.from?.is_bot ? "bot" : "user",
            message_id: msg.reply_to_message?.message_id || 0,
          }
        : null;
      const brainOut = await runSharedBrain({ env, source: "telegram", userText, replyTo, origin, tgToken: tg.token, chatId });
      const normBrain = normalizeTelegramPayload(brainOut);
      await tgApi(tg.token, "sendMessage", {
        chat_id: chatId,
        text: normBrain.text,
        ...(normBrain.reply_markup ? { reply_markup: normBrain.reply_markup } : {}),
      });
      return;
    }

    const lowStartCheck = low;
    if (!hasPhoto && !hasVideo && !hasVoice && (lowStartCheck === "/start" || lowStartCheck === "/help")) {
      const helpMsg = [
        "🤖 Shorts Empire V12.0 — Autonomous Studio Manager LIVE hai!",
        "",
        "Seedha insaan ki tarah Hinglish mein bolo — koi command syntax nahi:",
        "🔥 Trending Video: 'Koi naya trending topic pe video banao'",
        "📦 Multi-Video Batch: Daily Report par reply karke bolo 'Top 3 par alag-alag video banao' ya 'In sab pe video banao'",
        "📸 Photo / Screenshot / Video: Bhej kar bol do 'Ispe video bana kar bina approval ke post kar do'",
        "📊 Live Check: 'Abhi kitne video ban rahe hain?' ya 'Queue clear kar do'",
      ].join("\n");
      await tgApi(tg.token, "sendMessage", { chat_id: chatId, text: helpMsg });
      return;
    }

    // Download & persist attached media
    const inlineParts = [];
    const newMediaItems = [];
    if (hasPhoto || hasImgDoc) {
      const fileId = hasPhoto ? msg.photo[msg.photo.length - 1].file_id : msg.document.file_id;
      const mime = hasImgDoc ? (msg.document.mime_type || "image/jpeg") : "image/jpeg";
      const dl = await downloadTgFile(tg.token, fileId, 8 * 1024 * 1024);
      if (dl) {
        const pubUrl = await uploadMediaToSupabase(env, dl.bytes, mime, dl.ext || "jpg");
        if (pubUrl) newMediaItems.push({ url: pubUrl, type: "image", caption: userText, ts: Date.now() });
        if (dl.size <= 4 * 1024 * 1024) inlineParts.push({ inlineData: { mimeType: mime, data: bytesToBase64(dl.bytes) } });
      }
    }
    if (hasVideo) {
      const vObj = msg.video || msg.document;
      const vMime = vObj.mime_type || "video/mp4";
      const dlVid = await downloadTgFile(tg.token, vObj.file_id, 18 * 1024 * 1024);
      if (dlVid) {
        const pubUrl = await uploadMediaToSupabase(env, dlVid.bytes, vMime, dlVid.ext || "mp4");
        if (pubUrl) newMediaItems.push({ url: pubUrl, type: "video", caption: userText, ts: Date.now() });
        if (dlVid.size <= 3.5 * 1024 * 1024) inlineParts.push({ inlineData: { mimeType: vMime, data: bytesToBase64(dlVid.bytes) } });
      }
      const thumbId = vObj.thumbnail?.file_id || vObj.thumb?.file_id;
      if (thumbId && !inlineParts.length) {
        const dlTh = await downloadTgFile(tg.token, thumbId, 2 * 1024 * 1024);
        if (dlTh) inlineParts.push({ inlineData: { mimeType: "image/jpeg", data: bytesToBase64(dlTh.bytes) } });
      }
    }
    if (hasVoice) {
      const aObj = msg.voice || msg.audio;
      const dlAud = await downloadTgFile(tg.token, aObj.file_id, 5 * 1024 * 1024);
      if (dlAud) inlineParts.push({ inlineData: { mimeType: aObj.mime_type || "audio/ogg", data: bytesToBase64(dlAud.bytes) } });
    }

    const ctx = await loadLiveContext(env);
    const combinedInbox = [...(ctx.inbox || []), ...newMediaItems].slice(-6);
    ctx.inbox = combinedInbox;

    let decision = await callGeminiDirector(env, { userText, replyText, inlineParts, ctx });

    // Smart deterministic fallback if Gemini rate-limits
    if (!decision) {
      if (!userText && newMediaItems.length) {
        decision = { intent: "store_media_wait", reply_hinglish: "📸 Media save kar liya bhai! Ab batao ispe video banana hai ya aur photo bhejoge?" };
      } else if (replyText.includes("DAILY VIRAL BRAIN REPORT") && /(sab|all|top\s*\d|alag)/i.test(userText)) {
        const repItems = extractReportTopicsFallback(replyText);
        decision = { intent: "create_batch", reply_hinglish: `🔥 Done bhai! Report ke ${repItems.length} alag-alag videos queue kar raha hoon.`, batch_items: repItems };
      } else if (/(status|kitne|chal raha|running|queue)/i.test(userText)) {
        decision = { intent: "status", reply_hinglish: "" };
      } else if (low.includes("scan")) {
        decision = { intent: "scan", reply_hinglish: "🛰️ 7 niches ka fresh Radar Scan start kar raha hoon!" };
      } else {
        const cleanTopic = userText.replace(/^\/\w+\s*/i, "").replace(/^<+|>+$/g, "").split(/\r?\n/)[0].slice(0, 110);
        const autoPub = /(?:bina\s+approval|direct\s+post|auto\s*publish|abhi\s+post|turant\s+post|5\s*min)/i.test(userText);
        decision = {
          intent: msg.reply_to_message ? "revise_video" : "create_video",
          reply_hinglish: "🎬 Samajh gaya bhai, start kar raha hoon!",
          topic: cleanTopic,
          brief: userText,
          niche: detectNicheHeuristic(userText),
          style: "auto",
          approval_mode: autoPub ? "auto_publish" : "approval_required",
          publish_immediately: autoPub,
          schedule_in_minutes: 0,
          use_attached_media: combinedInbox.length > 0,
          revision_feedback: userText,
          target_draft_id: extractDraftId(userText) || extractDraftId(replyText),
        };
      }
    }

    const intent = String(decision.intent || "chat").trim().toLowerCase();
    let finalReply = "";

    if (intent === "store_media_wait") {
      const taggedNew = newMediaItems.map((m) => ({ ...m, summary: decision.media_summary || m.caption || "" }));
      await saveRecentInbox(env, [...(ctx.inbox || []).slice(0, -newMediaItems.length), ...taggedNew]);
      finalReply = decision.reply_hinglish || "📸 Media save ho gaya bhai! Ab batao ispe video banana hai ya kuch aur add karna hai?";
      await tgApi(tg.token, "sendMessage", { chat_id: chatId, text: finalReply });
      await appendChatMemory(env, ctx.chatTurns, userText || "[Media upload]", finalReply, "store_media_wait");
      return;
    }

    if (intent === "clear_queue") {
      const prevCount = ctx.batchQueue.length;
      await saveBatchQueue(env, []);
      finalReply = prevCount > 0
        ? `🧹 Batch Queue clear kar diya bhai (${prevCount} pending videos hata diye). Jo video abhi render ho raha hai sirf wahi complete hoga.`
        : "✅ Batch Queue pehle se khali hai bhai!";
      await tgApi(tg.token, "sendMessage", { chat_id: chatId, text: finalReply });
      await appendChatMemory(env, ctx.chatTurns, userText, finalReply, "clear_queue");
      return;
    }

    if (intent === "status") {
      const lines = [
        `📊 Shorts Empire Live Status (${istNow().display})`,
        `🎬 Currently Rendering on GitHub: ${ctx.liveRuns.activeCount} video(s)`,
        `📦 Waiting in Batch Queue: ${ctx.batchQueue.length} video(s)`,
        `⏰ Daily Autopilot: 8:00 AM Scan | 10:00 AM, 4:00 PM & 8:30 PM Auto-Render`,
      ];
      if (ctx.batchQueue.length) {
        lines.push("", "Next in Batch Queue:");
        for (const [i, q] of ctx.batchQueue.slice(0, 5).entries()) {
          lines.push(`${i + 1}. (${q.niche}) ${String(q.topic || "").slice(0, 58)}`);
        }
        if (ctx.batchQueue.length > 5) lines.push(`... +${ctx.batchQueue.length - 5} more`);
      }
      if (ctx.scheduled.length) {
        lines.push("", "Latest Drafts:");
        for (const d of ctx.scheduled.slice(0, 4)) {
          lines.push(`• #${d.id} [${d.status}] (${d.niche}) ${String(d.topic || "").slice(0, 52)}`);
        }
      }
      if (ctx.vault.length) {
        lines.push("", "Latest Completed Vault Videos:");
        for (const v of ctx.vault.slice(0, 3)) {
          lines.push(`• (${v.content_mode || "short"}) ${String(v.topic || "").slice(0, 54)}`);
        }
      }
      finalReply = lines.join("\n");
      await tgApi(tg.token, "sendMessage", { chat_id: chatId, text: finalReply });
      await appendChatMemory(env, ctx.chatTurns, userText, `Active=${ctx.liveRuns.activeCount}, Queued=${ctx.batchQueue.length}`, "status");
      return;
    }

    if (intent === "scan") {
      const isCreatorScan = /\b(?:scan\s+creators?|creators?\s+ko\s+scan|watchlist\s+scan|scan\s+(?:the\s+)?watchlist|scan\s+latest\s+videos?|check\s+creators?)\b/i.test(userText);
      if (isCreatorScan) {
        const _wlAll = await loadWatchlist(env);
        const _ytCnt = _wlAll.filter((c) => c.platform === "youtube" && c.enabled !== false).length;
        const _wDisp = await dispatchWatchlistWorkflow(env, { mode: "watchlist" });
        finalReply = _wDisp.ok
          ? `YouTube watchlist scan triggered for ${_ytCnt} active creators. Agar score >= 75 ka koi fresh topic mila toh queue hokar Telegram alert aayega.`
          : `❌ Watchlist scan failed: ${_wDisp.error}`;
      } else {
        const disp = await dispatchWorkflow(env, { action: "daily_scan", niche: "all", topic: "", style: "auto", runConfig: { trigger_source: "telegram_scan" } });
        finalReply = disp.ok ? (decision.reply_hinglish || "🛰️ 7 niches ka fresh YouTube + News Radar Scan start kar diya bhai! ~2 min mein report aayegi.") : `❌ Scan failed: ${disp.error}`;
      }
      await tgApi(tg.token, "sendMessage", { chat_id: chatId, text: finalReply });
      await appendChatMemory(env, ctx.chatTurns, userText, finalReply, "scan");
      return;
    }

    if (intent === "approve" || intent === "cancel") {
      const dId = Number(decision.target_draft_id || 0) || extractDraftId(userText) || extractDraftId(replyText);
      const draft = await getDraftById(env, dId, ctx.drafts);
      if (draft && !draft.from_vault) {
        await sbRest(env, `scheduled_posts?id=eq.${draft.id}`, {
          method: "PATCH",
          body: { status: intent === "approve" ? "approved" : "cancelled", updated_at: new Date().toISOString() },
        });
      }
      finalReply = decision.reply_hinglish || (intent === "approve" ? `✅ Draft #${draft?.id || dId} approve kar diya bhai!` : `🗑️ Draft #${draft?.id || dId} cancel kar diya bhai.`);
      await tgApi(tg.token, "sendMessage", { chat_id: chatId, text: finalReply });
      await appendChatMemory(env, ctx.chatTurns, userText, finalReply, intent);
      return;
    }

    // --- MULTI-VIDEO BATCH EXECUTION (Separate Video Per Topic, Auto-Chained Sequentially!) ---
    if (intent === "create_batch") {
      let items = Array.isArray(decision.batch_items) ? decision.batch_items.filter((x) => x && String(x.topic || "").trim().length >= 6) : [];
      if (!items.length && replyText.includes("DAILY VIRAL BRAIN REPORT")) {
        items = extractReportTopicsFallback(replyText);
      }
      if (!items.length) {
        finalReply = "⚠️ Batch ke liye clear topics nahi mile bhai. Daily Report par reply karke batao kaunse topics par video banana hai.";
        await tgApi(tg.token, "sendMessage", { chat_id: chatId, text: finalReply });
        return;
      }

      const approvalMode = ["auto_publish", "approval_required", "draft_only"].includes(decision.approval_mode) ? decision.approval_mode : "approval_required";
      const pubNow = Boolean(decision.publish_immediately) && approvalMode === "auto_publish";

      const normItems = items.slice(0, 14).map((it) => {
        const tp = String(it.topic || "").replace(/^<+|>+$/g, "").trim().slice(0, 120);
        const ni = String(it.niche || detectNicheHeuristic(tp)).trim();
        const st = String(it.style || "auto").trim();
        const br = String(it.brief || "").trim().slice(0, 800);
        return {
          topic: tp,
          niche: ni,
          style: st,
          runConfig: {
            topic: tp,
            approval_mode: approvalMode,
            publish_immediately: pubNow,
            force_duplicate: true,
            trigger_source: "telegram_batch_queue",
            ...(br ? { user_feedback: `Cover these exact facts: ${br}` } : {}),
          },
        };
      });

      const mergedQueue = [...ctx.batchQueue];
      let startedNow = null;
      let dispatchErr = "";

      if (ctx.liveRuns.activeCount === 0 && normItems.length > 0) {
        const first = normItems.shift();
        const dRes = await dispatchWorkflow(env, {
          action: "auto_render",
          niche: first.niche,
          topic: first.topic,
          style: first.style,
          runConfig: first.runConfig,
        });
        if (dRes.ok) startedNow = first;
        else {
          dispatchErr = dRes.error || "dispatch failed";
          normItems.unshift(first);
        }
      }

      const finalQueue = [...mergedQueue, ...normItems].slice(0, 20);
      await saveBatchQueue(env, finalQueue);

      const previewList = [
        ...(startedNow ? [`▶️ [STARTED NOW] (${startedNow.niche}) ${startedNow.topic}`] : []),
        ...normItems.slice(0, 6).map((q, i) => `${i + (startedNow ? 2 : 1)}. [QUEUED] (${q.niche}) ${q.topic}`),
        ...(normItems.length > 6 ? [`... aur ${normItems.length - 6} aur videos queue mein hain`] : []),
      ].join("\n");

      finalReply = [
        decision.reply_hinglish || `🔥 Done bhai! Total ${(startedNow ? 1 : 0) + normItems.length} alag-alag videos ka sequential batch lock kar diya hai.`,
        "",
        previewList,
        "",
        startedNow
          ? "⚡ Jaise hi Video #1 complete hoga, agla video automatically start ho jayega (ek-ke-baad-ek, bina collision ke)!"
          : (dispatchErr ? `⚠️ Direct start error (${dispatchErr}), queue mein save kar diya hai.` : `⏳ Abhi ${ctx.liveRuns.activeCount} video already render ho raha hai — uske khatam hote hi ye queue apne aap start ho jayegi!`),
        `📦 Total Queue Size: ${finalQueue.length} | Rokne ke liye bolo: 'Queue clear kar do'`,
      ].join("\n");

      await tgApi(tg.token, "sendMessage", { chat_id: chatId, text: finalReply });
      await appendChatMemory(env, ctx.chatTurns, userText, `Batch started=${startedNow ? 1 : 0}, queued=${normItems.length}`, "create_batch");
      return;
    }

    // --- SINGLE NEW VIDEO ---
    if (intent === "create_video") {
      const topic = String(decision.topic || userText.split(/\r?\n/)[0] || "Trending Story").replace(/^<+|>+$/g, "").trim().slice(0, 120);
      const brief = String(decision.brief || userText || "").trim().slice(0, 1200);
      const niche = String(decision.niche || detectNicheHeuristic(`${topic} ${brief}`)).trim();
      const style = String(decision.style || "auto").trim();
      const approvalMode = ["auto_publish", "approval_required", "draft_only"].includes(decision.approval_mode) ? decision.approval_mode : "approval_required";
      const pubNow = Boolean(decision.publish_immediately) && approvalMode === "auto_publish";
      const schedMins = Number(decision.schedule_in_minutes || 0);
      const schedIst = (!pubNow && schedMins > 0) ? computeFutureIstIso(schedMins) : "";

      const attachedMedia = decision.use_attached_media !== false
        ? combinedInbox.map((m) => ({ url: m.url, type: m.type, caption: m.summary || m.caption || topic }))
        : [];

      const runCfg = {
        topic,
        approval_mode: approvalMode,
        publish_immediately: pubNow,
        force_duplicate: true,
        trigger_source: "telegram_human_director",
      };
      if (schedIst) runCfg.schedule_for_ist = schedIst;
      if (brief) runCfg.user_feedback = `Cover EVERY fact, entity, and exact angle requested by the creator: ${brief}`;
      if (attachedMedia.length) runCfg.user_media_urls = attachedMedia;

      const disp = await dispatchWorkflow(env, { action: "auto_render", niche, topic, style, runConfig: runCfg });
      if (disp.ok && attachedMedia.length) await saveRecentInbox(env, []);

      const modeBadge = approvalMode === "auto_publish"
        ? (pubNow ? "🚀 Auto-Publish (Bina approval turant post hoga)" : `⏰ Auto-Publish Scheduled (${schedMins} min baad)`)
        : (approvalMode === "draft_only" ? "📝 Draft Only" : "👀 Preview Approval Mode");

      finalReply = disp.ok
        ? `${decision.reply_hinglish || "🎬 Done bhai! Video production start kar diya hai."}\n\n📌 Topic: ${topic}\n🎯 Niche: ${niche} | Style: ${style}\n${modeBadge}${attachedMedia.length ? `\n🖼️ Creator Media Locked: ${attachedMedia.length} file(s)` : ""}`
        : `❌ Render dispatch failed: ${disp.error}`;

      await tgApi(tg.token, "sendMessage", { chat_id: chatId, text: finalReply });
      await appendChatMemory(env, ctx.chatTurns, userText, `Started single video: ${topic} (${niche})`, "create_video");
      return;
    }

    // --- REVISE EXISTING VIDEO ---
    if (intent === "revise_video") {
      const dId = Number(decision.target_draft_id || 0) || extractDraftId(userText) || extractDraftId(replyText);
      const draft = await getDraftById(env, dId, ctx.drafts);
      if (!draft) {
        finalReply = "⚠️ Koi pichla draft nahi mila bhai. Bas naya topic ya photo bhej kar bol do, naya HD Short bana dunga!";
        await tgApi(tg.token, "sendMessage", { chat_id: chatId, text: finalReply });
        return;
      }
      const attachedMedia = newMediaItems.map((m) => ({ url: m.url, type: m.type, caption: decision.media_summary || userText }));
      const runCfg = {
        draft_id: draft.from_vault ? 0 : draft.id,
        topic: draft.topic || "",
        user_feedback: String(decision.revision_feedback || userText).slice(0, 900),
        force_duplicate: true,
        force_fresh_media: true,
        trigger_source: "telegram_human_revision",
      };
      if (attachedMedia.length) runCfg.user_media_urls = attachedMedia;
      if (["auto_publish", "approval_required", "draft_only"].includes(decision.approval_mode)) {
        runCfg.approval_mode = decision.approval_mode;
        runCfg.publish_immediately = Boolean(decision.publish_immediately);
      }

      const disp = await dispatchWorkflow(env, {
        action: "auto_render",
        niche: draft.niche || detectNicheHeuristic(draft.topic),
        topic: draft.topic || "",
        style: String(decision.style || "auto"),
        runConfig: runCfg,
      });

      finalReply = disp.ok
        ? `${decision.reply_hinglish || "🛠️ Revision start kar diya bhai!"}\n\n📌 Video: #${draft.id} — ${draft.topic}\n✍️ Change: ${runCfg.user_feedback.slice(0, 180)}${attachedMedia.length ? `\n🖼️ New Media Attached: ${attachedMedia.length}` : ""}`
        : `❌ Revision dispatch failed: ${disp.error}`;
      await tgApi(tg.token, "sendMessage", { chat_id: chatId, text: finalReply });
      await appendChatMemory(env, ctx.chatTurns, userText, `Revised #${draft.id}: ${runCfg.user_feedback.slice(0, 120)}`, "revise_video");
      return;
    }

    // --- GENERAL CHAT ---
    finalReply = decision.reply_hinglish || "Bol bhai, kis topic par video banana hai?";
    await tgApi(tg.token, "sendMessage", { chat_id: chatId, text: finalReply });
    await appendChatMemory(env, ctx.chatTurns, userText, finalReply, "chat");
  } catch (err) {
    console.error("[tg-webhook-v120]", err);
    if (fallbackChatId && tg.chatId && fallbackChatId === tg.chatId) {
      await tgApi(tg.token, "sendMessage", {
        chat_id: fallbackChatId,
        text: `⚠️ Bot error: ${String(err?.message || err).slice(0, 160)}`,
      }).catch(() => {});
    }
  }
}

export async function onRequestPost({ request, env, waitUntil }) {
  const tg = getTg(env);
  if (!tg.token) return jsonResp({ ok: true, skipped: "no_token" });
  const update = await request.json().catch(() => ({}));
  const incomingChatId = String(
    update?.message?.chat?.id ||
      update?.callback_query?.message?.chat?.id ||
      update?.callback_query?.from?.id ||
      ""
  );
  // Strictly reject unauthorized chat IDs with HTTP 403 (leave vault channel_post unaffected)
  if (incomingChatId && (!tg.chatId || incomingChatId !== tg.chatId)) {
    return jsonResp({ ok: false, error: "Forbidden: unauthorized chat_id" }, 403);
  }
  const origin = new URL(request.url).origin;
  if (typeof waitUntil === "function") {
    waitUntil(processTelegramUpdate(update, env, origin));
    return jsonResp({ ok: true, ack: "instant_bg" });
  }
  await processTelegramUpdate(update, env, origin);
  return jsonResp({ ok: true, ack: "sync" });
}
