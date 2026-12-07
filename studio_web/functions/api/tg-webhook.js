import {
  getGhConfig,
  getSbConfig,
  istNow,
  jsonResp,
  sbRest,
  sbStorageGetJson,
  sbStoragePutJson,
} from "../../_lib/backend.js";

const INPUT_MAP = {"action": "action", "niche": "niche", "topic": "topic", "style": "style", "cfg": "run_config_json", "cat": "custom_category"};
const INBOX_STATE_PATH = "_state/tg_inbox.json";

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
  const sendOnce = async (bodyObj) => {
    const r = await fetch(`https://api.telegram.org/bot${token}/${method}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(bodyObj),
    });
    return r.json().catch(() => ({ ok: false }));
  };
  const res = await sendOnce(payload);
  // Bulletproof fallback: if Telegram rejects Markdown/HTML entities (e.g. '_' in tech_ai), retry as clean plain text!
  if (!res?.ok && payload && payload.parse_mode) {
    const plain = { ...payload };
    delete plain.parse_mode;
    if (typeof plain.text === "string") {
      plain.text = plain.text.replace(/[*_`]/g, "");
    }
    return sendOnce(plain);
  }
  return res;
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
    const cutoff = Date.now() - 15 * 60 * 1000; // 15-min rolling window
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

async function dispatchWorkflow(env, { action = "auto_render", niche = "tech_ai", topic = "", style = "auto", runConfig = {} }) {
  const ghCfg = typeof getGhConfig === "function" ? getGhConfig(env) || {} : {};
  const token = String(ghCfg.token || ghCfg.pat || env.GH_PAT || env.GITHUB_TOKEN || env.GH_TOKEN || "").trim();
  const repo = String(ghCfg.repo || env.GITHUB_REPO || "royalprince11/Social-Media-Automation").trim();
  const workflow = String(ghCfg.workflow || env.GITHUB_WORKFLOW || "daily_shorts_autopilot.yml").trim();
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
      "User-Agent": "ShortsEmpire-HumanDirector",
    },
    body: JSON.stringify({ ref: "main", inputs }),
  });
  if (r.ok) return { ok: true };
  const txt = await r.text().catch(() => "");
  return { ok: false, error: `GH ${r.status}: ${txt.slice(0, 140)}` };
}

function detectNicheHeuristic(text) {
  const t = String(text || "").toLowerCase();
  if (/\b(cricket|ipl|bcci|kohli|rohit|dhoni|samson|rahul|bumrah|icc|odi|t20|football|sports)\b/.test(t)) return "cricket_sports";
  if (/\b(ai|openai|gemini|claude|nvidia|rtx|gpu|chip|dram|semiconductor|memory|samsung|micron|hynix|cxmt|tsmc|intel|amd|steam|gta|gaming|iphone|apple|android|tech|software|camera|nikon|sony|cyber|robot)\b/.test(t)) return "tech_ai";
  if (/\b(rbi|repo|emi|nifty|sensex|stock|ipo|rupee|gdp|inflation|tax|startup|billion|crore|finance|bank|economy|business|price crash|market)\b/.test(t)) return "finance_business";
  if (/\b(isro|nasa|black hole|space|bacteria|science|quantum|dna|mars|planet|mystery|universe|ocean|physics|psychology|love|relationship)\b/.test(t)) return "science_mystery";
  if (/\b(ancient|history|fort|asi|excavat|mughal|maurya|harappa|empire|king|temple|archaeolog|century)\b/.test(t)) return "history_untold";
  if (/\b(defence|defense|army|drdo|china|pakistan|russia|usa|geopolitics|border|missile|navy|air force|diplomacy|exports|modi|parliament)\b/.test(t)) return "india_geopolitics";
  return "breaking_news";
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

async function callGeminiDirector(env, { userText, replyText, inlineParts, recentDrafts, inboxMedia }) {
  const keys = getGeminiKeys(env);
  if (!keys.length) return null;

  const draftsSummary = (recentDrafts || []).slice(0, 4).map((d) =>
    `- Draft #${d.id} (${d.niche || "short"}, status=${d.status}): ${String(d.topic || "").slice(0, 90)}`
  ).join("\n") || "(none)";

  const inboxSummary = (inboxMedia || []).map((m, i) =>
    `- Media #${i + 1} [${m.type}]: ${m.summary || m.caption || "creator uploaded media"}`
  ).join("\n") || "(none)";

  const systemPrompt = `You are Shorts Empire's Human AI Studio Director on Telegram.
The creator (Prince) talks to you like a real human partner in Hindi, Hinglish, or English — NEVER ask him to use slash commands like /make or coder syntax!
You obey whatever he instructs accurately and proactively.

CURRENT IST TIME: ${istNow().display}
RECENT DRAFTS / VIDEOS:
${draftsSummary}

RECENTLY UPLOADED MEDIA IN INBOX (last 15 min):
${inboxSummary}

REPLIED-TO MESSAGE (if any):
${replyText ? replyText.slice(0, 500) : "(none)"}

DECIDE THE EXACT ACTION AND RETURN STRICT JSON ONLY (no markdown fences):
{
  "intent": "create_video | revise_video | store_media_wait | status | scan | approve | cancel | chat",
  "reply_hinglish": "Warm, direct 1-3 line reply in natural Hinglish confirming exactly what you understood & started.",
  "topic": "Crisp 6-14 word English viral documentary title covering the FULL topic from text/image/voice",
  "brief": "Complete factual brief (every fact, company name, number, year, angle from the user's text, voice, or screenshot/photo so the Script Director misses NOTHING)",
  "niche": "tech_ai | finance_business | cricket_sports | india_geopolitics | science_mystery | history_untold | breaking_news",
  "style": "auto | tech_glass | mystery_dark | aevy_doc | finance_pro | viral_fast",
  "approval_mode": "approval_required | auto_publish | draft_only",
  "publish_immediately": false,
  "schedule_in_minutes": 0,
  "use_attached_media": true,
  "media_summary": "1-sentence description of any image/video/screenshot attached now",
  "target_draft_id": 0,
  "revision_feedback": "Exact change requested if intent is revise_video"
}

CRITICAL OBEDIENCE RULES:
1. SCREENSHOTS / PHOTOS / VIDEOS WITH CAPTION OR TOPIC TEXT: If the user sends a photo/screenshot/video AND gives any instruction to make a video (e.g. "ispe video banao", "isme se topic nikalo", "post kar do"), set intent="create_video", read ALL text/visual details in the image/video into "topic" & "brief", and set use_attached_media=true (set false ONLY if user explicitly says not to use the image).
2. MEDIA-ONLY UPLOAD (NO CAPTION / NO INSTRUCTION): If the user sends ONLY a photo or video with empty text, set intent="store_media_wait", describe what you see in media_summary & reply_hinglish, and ask briefly if he wants a video made on this or wants to send more photos/instructions first.
3. TEXT/VOICE TOPIC WITHOUT SLASH COMMAND: If the user pastes news/facts or asks in Hinglish/Hindi/English to make a video ("iss topic pe video bnao", "CXMT pe video banao", etc.) OR sends a voice note asking for a video, set intent="create_video" and preserve EVERY fact in "brief".
4. AUTO-PUBLISH & TIMING ORDERS:
   - If user says "bina approval ke post kar do", "direct post kar do", "auto publish", "abhi post kar do", or "5 minute ke andar post kar do" -> set approval_mode="auto_publish" and publish_immediately=true, schedule_in_minutes=0 (since render takes ~4-5 min, posting immediately after render fulfills "within 5 minutes"!).
   - If user specifies a later delay like "1 ghante baad post karna" or "30 minute baad" -> set approval_mode="auto_publish", publish_immediately=false, schedule_in_minutes=60 (or 30).
   - If user says "sirf draft rakho" -> approval_mode="draft_only".
   - Otherwise default approval_mode="approval_required" so it comes to Telegram for preview.
5. REVISIONS: If user replies to a previous video OR asks to fix/change a beat, photo, caption, or style of an existing video ("beat 3 ki photo badlo", "dark style mein dobara banao", "pichle video me..."), set intent="revise_video", set target_draft_id (from reply/draft list, or 0 for latest), and put exact instructions in revision_feedback.
6. APPROVAL / CANCEL / STATUS / SCAN: Handle natural Hinglish ("approve kar do", "cancel karo", "status batao", "trending scan karo") cleanly.`;

  const userParts = [];
  if (userText) {
    userParts.push({ text: `CREATOR MESSAGE:\n${userText}` });
  } else {
    userParts.push({ text: "CREATOR MESSAGE: (No text caption — analyze the attached media carefully.)" });
  }
  for (const p of (inlineParts || [])) {
    userParts.push(p);
  }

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
            signal: AbortSignal.timeout(6000),
            body: JSON.stringify({
              systemInstruction: { parts: [{ text: systemPrompt }] },
              contents: [{ role: "user", parts: userParts }],
              generationConfig: {
                temperature: 0.2,
                maxOutputTokens: 900,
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
        if (parsed && parsed.intent) {
          parsed._model = model;
          return parsed;
        }
      } catch {}
    }
  }
  return null;
}

async function loadRecentDrafts(env) {
  const [sp, sv] = await Promise.all([
    sbRest(env, "scheduled_posts?select=id,niche,topic,status,scheduled_for_ist&order=id.desc&limit=4"),
    sbRest(env, "studio_videos?select=id,content_mode,topic,created_at&order=id.desc&limit=4"),
  ]);
  const out = [];
  if (sp.ok && Array.isArray(sp.data)) {
    for (const d of sp.data) out.push({ ...d, from_vault: false });
  }
  if (!out.length && sv.ok && Array.isArray(sv.data)) {
    for (const v of sv.data) {
      out.push({
        id: v.id,
        niche: v.content_mode || detectNicheHeuristic(v.topic),
        topic: v.topic,
        status: "vault_synced",
        from_vault: true,
      });
    }
  }
  return { drafts: out, scheduled: sp.ok ? (sp.data || []) : [], vault: sv.ok ? (sv.data || []) : [] };
}

async function getDraftById(env, draftId) {
  if (draftId > 0) {
    const res = await sbRest(env, `scheduled_posts?id=eq.${draftId}&limit=1`);
    if (res.ok && Array.isArray(res.data) && res.data[0]) return { ...res.data[0], from_vault: false };
  }
  const { drafts } = await loadRecentDrafts(env);
  return drafts[0] || null;
}

function extractDraftId(text) {
  const m = String(text || "").match(/(?:draft\s*#|#)(\d{1,6})/i);
  return m ? Number(m[1]) : 0;
}

export async function onRequestGet({ env }) {
  const tg = getTg(env);
  return jsonResp({
    ok: true,
    route: "/api/tg-webhook",
    version: "v10.4_instant_ack",
    configured: Boolean(tg.token && tg.chatId),
    gemini_keys_loaded: getGeminiKeys(env).length,
    inputs_mapped: INPUT_MAP,
    time_ist: istNow().display,
  });
}

async function processTelegramUpdate(update, env) {
  const tg = getTg(env);
  if (!tg.token) return;
  const fallbackChatId = String(update?.message?.chat?.id || update?.callback_query?.message?.chat?.id || tg.chatId || "");

  try {
    // =====================================================================
    // 1. INLINE BUTTON CLICKS (Approve / Auto-Fix / Fresh Idea / Cancel)
    // =====================================================================
    if (update.callback_query) {
      const cq = update.callback_query;
      const chatId = String(cq.message?.chat?.id || cq.from?.id || "");
      if (tg.chatId && chatId !== tg.chatId) {
        await tgApi(tg.token, "answerCallbackQuery", { callback_query_id: cq.id, text: "Unauthorized." });
        return;
      }
      const [cmd, idStr] = String(cq.data || "").split(":");
      const draftId = Number(idStr || 0);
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
            user_feedback: "Auto-fix all weak/off-topic visuals with authentic real photos and clean pacing.",
            force_duplicate: true,
            trigger_source: "telegram_autofix",
          },
        });
        await tgApi(tg.token, "sendMessage", {
          chat_id: chatId,
          text: disp.ok
            ? `🔧 Auto-Fix start ho gaya Draft #${draft?.id || draftId} ke liye!\n📌 ${draft?.topic || "Auto"}\n⏳ ~4-5 min mein fixed HD Short yahin aayega.`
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
            ? `💡 Purana Draft #${draftId} hata kar '${niche}' par ek FRESH viral Short start kar diya!`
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

    // =====================================================================
    // 2. HUMAN MULTIMODAL MESSAGE HANDLER (Text / Photo / Video / Voice)
    // =====================================================================
    const msg = update.message;
    if (!msg) return;
    const chatId = String(msg.chat?.id || "");
    if (tg.chatId && chatId !== tg.chatId) return;

    const userText = String(msg.text || msg.caption || "").trim();
    const replyText = String(msg.reply_to_message?.caption || msg.reply_to_message?.text || "").trim();
    const hasPhoto = Array.isArray(msg.photo) && msg.photo.length > 0;
    const hasImgDoc = Boolean(msg.document && String(msg.document.mime_type || "").startsWith("image/"));
    const hasVideo = Boolean(msg.video || (msg.document && String(msg.document.mime_type || "").startsWith("video/")));
    const hasVoice = Boolean(msg.voice || msg.audio);

    if (!userText && !hasPhoto && !hasImgDoc && !hasVideo && !hasVoice) {
      return;
    }

    // Show typing indicator immediately so it feels alive
    tgApi(tg.token, "sendChatAction", { chat_id: chatId, action: "typing" }).catch(() => {});

    // Quick instant commands (still supported if ever tapped, zero AI latency)
    const low = userText.toLowerCase();
    if (!hasPhoto && !hasVideo && !hasVoice && (low === "/start" || low === "/help")) {
      await tgApi(tg.token, "sendMessage", {
        chat_id: chatId,
        text: [
          "🤖 *Shorts Empire V10.2 — Aapka Human AI Studio Director LIVE hai!*",
          "",
          "Koi `/make` ya coder command yaad rakhne ki zaroorat nahi — bilkul insaan ki tarah bolo:",
          "📸 *Photo / Instagram Screenshot bhejo* — topic khud nikal lunga aur photo video mein use kar lunga.",
          "🎥 *Video clip bhejo* — uske hisaab se Short banaunga aur clip bhi include karunga.",
          "🎙️ *Voice Note bhejo* — Hindi/Hinglish mein bol do kya banana ya badalna hai.",
          "⚡ *Exact Order do:* e.g. _\"Is photo pe video bana kar bina approval ke turant post kar do\"_ ya _\"Beat 3 ki photo badal do\"_.",
        ].join("\n"),
      });
      return;
    }

    // Download & persist any attached photo / video / voice note
    const inlineParts = [];
    const newMediaItems = [];

    if (hasPhoto || hasImgDoc) {
      const fileId = hasPhoto ? msg.photo[msg.photo.length - 1].file_id : msg.document.file_id;
      const mime = hasImgDoc ? (msg.document.mime_type || "image/jpeg") : "image/jpeg";
      const dl = await downloadTgFile(tg.token, fileId, 8 * 1024 * 1024);
      if (dl) {
        const pubUrl = await uploadMediaToSupabase(env, dl.bytes, mime, dl.ext || "jpg");
        if (pubUrl) newMediaItems.push({ url: pubUrl, type: "image", caption: userText, ts: Date.now() });
        if (dl.size <= 4 * 1024 * 1024) {
          inlineParts.push({ inlineData: { mimeType: mime, data: bytesToBase64(dl.bytes) } });
        }
      }
    }

    if (hasVideo) {
      const vObj = msg.video || msg.document;
      const vMime = vObj.mime_type || "video/mp4";
      const dlVid = await downloadTgFile(tg.token, vObj.file_id, 18 * 1024 * 1024);
      if (dlVid) {
        const pubUrl = await uploadMediaToSupabase(env, dlVid.bytes, vMime, dlVid.ext || "mp4");
        if (pubUrl) newMediaItems.push({ url: pubUrl, type: "video", caption: userText, ts: Date.now() });
        if (dlVid.size <= 3.5 * 1024 * 1024) {
          inlineParts.push({ inlineData: { mimeType: vMime, data: bytesToBase64(dlVid.bytes) } });
        }
      }
      // Also send thumbnail to Gemini Vision if video was larger than 3.5MB
      const thumbId = vObj.thumbnail?.file_id || vObj.thumb?.file_id;
      if (thumbId && !inlineParts.length) {
        const dlTh = await downloadTgFile(tg.token, thumbId, 2 * 1024 * 1024);
        if (dlTh) {
          inlineParts.push({ inlineData: { mimeType: "image/jpeg", data: bytesToBase64(dlTh.bytes) } });
        }
      }
    }

    if (hasVoice) {
      const aObj = msg.voice || msg.audio;
      const aMime = aObj.mime_type || "audio/ogg";
      const dlAud = await downloadTgFile(tg.token, aObj.file_id, 5 * 1024 * 1024);
      if (dlAud) {
        inlineParts.push({ inlineData: { mimeType: aMime, data: bytesToBase64(dlAud.bytes) } });
      }
    }

    const [{ drafts, scheduled, vault }, prevInbox] = await Promise.all([
      loadRecentDrafts(env),
      loadRecentInbox(env),
    ]);

    const combinedInbox = [...prevInbox, ...newMediaItems].slice(-6);

    // Ask Gemini Multimodal Director to understand the human request + media
    let decision = await callGeminiDirector(env, {
      userText,
      replyText,
      inlineParts,
      recentDrafts: drafts,
      inboxMedia: combinedInbox,
    });

    // Safe fallback if all Gemini keys hit transient 429
    if (!decision) {
      if (!userText && newMediaItems.length) {
        decision = {
          intent: "store_media_wait",
          reply_hinglish: "📸 Media save kar liya! Ab batao ispe video bana du ya aur photo/instruction bhejoge?",
        };
      } else if (low.includes("status")) {
        decision = { intent: "status", reply_hinglish: "" };
      } else if (low.includes("scan")) {
        decision = { intent: "scan", reply_hinglish: "" };
      } else {
        const cleanTopic = userText.replace(/^\/\w+\s*/i, "").replace(/^<+|>+$/g, "").split(/\r?\n/)[0].slice(0, 110);
        const autoPub = /(?:bina\s+approval|direct\s+post|auto\s*publish|abhi\s+post|turant\s+post|5\s*min)/i.test(userText);
        decision = {
          intent: msg.reply_to_message ? "revise_video" : "create_video",
          reply_hinglish: msg.reply_to_message ? "🛠️ Samajh gaya, video update kar raha hoon!" : "🎬 Samajh gaya, is topic par HD Short start kar raha hoon!",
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

    // --- INTENT: STORE MEDIA & WAIT FOR FOLLOW-UP INSTRUCTION ---
    if (intent === "store_media_wait") {
      const taggedNew = newMediaItems.map((m) => ({ ...m, summary: decision.media_summary || m.caption || "" }));
      await saveRecentInbox(env, [...prevInbox, ...taggedNew]);
      await tgApi(tg.token, "sendMessage", {
        chat_id: chatId,
        text: decision.reply_hinglish || "📸 Media save ho gaya! Ab bata do ispe video banana hai, turant post karna hai, ya kuch aur add karna hai.",
      });
      return;
    }

    // --- INTENT: STATUS ---
    if (intent === "status") {
      const lines = [
        `📊 *Shorts Empire Live Status* (${istNow().display})`,
        "⏰ *Autopilot:* 8:00 AM Scan | 10:00 AM, 4:00 PM & 8:30 PM Auto-Render",
      ];
      if (scheduled.length) {
        lines.push("", "*Latest Drafts:*");
        for (const d of scheduled) lines.push(`• #${d.id} [${d.status}] (${d.niche}) ${String(d.topic || "").slice(0, 52)}`);
      }
      if (vault.length) {
        lines.push("", "*Latest Vault Videos:*");
        for (const v of vault) lines.push(`• (${v.content_mode || "short"}) ${String(v.topic || "").slice(0, 54)}`);
      }
      await tgApi(tg.token, "sendMessage", { chat_id: chatId, text: lines.join("\n") });
      return;
    }

    // --- INTENT: SCAN ---
    if (intent === "scan") {
      const disp = await dispatchWorkflow(env, {
        action: "daily_scan",
        niche: "all",
        topic: "",
        style: "auto",
        runConfig: { trigger_source: "telegram_scan" },
      });
      await tgApi(tg.token, "sendMessage", {
        chat_id: chatId,
        text: disp.ok ? (decision.reply_hinglish || "🛰️ 7 niches ka live Radar Scan start kar diya hai!") : `❌ Scan failed: ${disp.error}`,
      });
      return;
    }

    // --- INTENT: APPROVE / CANCEL ---
    if (intent === "approve" || intent === "cancel") {
      const dId = Number(decision.target_draft_id || 0) || extractDraftId(userText) || extractDraftId(replyText);
      const draft = await getDraftById(env, dId);
      if (draft && !draft.from_vault) {
        await sbRest(env, `scheduled_posts?id=eq.${draft.id}`, {
          method: "PATCH",
          body: { status: intent === "approve" ? "approved" : "cancelled", updated_at: new Date().toISOString() },
        });
      }
      await tgApi(tg.token, "sendMessage", {
        chat_id: chatId,
        text: decision.reply_hinglish || (intent === "approve" ? `✅ Draft #${draft?.id || dId} approve kar diya!` : `🗑️ Draft #${draft?.id || dId} cancel kar diya.`),
      });
      return;
    }

    // --- INTENT: CREATE NEW VIDEO (Full Topic + Brief + Attached Media + Auto-Publish Obedience!) ---
    if (intent === "create_video") {
      const topic = String(decision.topic || userText.split(/\r?\n/)[0] || "Trending Story").replace(/^<+|>+$/g, "").trim().slice(0, 120);
      const brief = String(decision.brief || userText || "").trim().slice(0, 1200);
      const niche = String(decision.niche || detectNicheHeuristic(`${topic} ${brief}`)).trim();
      const style = String(decision.style || "auto").trim();
      const approvalMode = ["auto_publish", "approval_required", "draft_only"].includes(decision.approval_mode)
        ? decision.approval_mode
        : "approval_required";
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

      const disp = await dispatchWorkflow(env, {
        action: "auto_render",
        niche,
        topic,
        style,
        runConfig: runCfg,
      });

      if (disp.ok && attachedMedia.length) {
        await saveRecentInbox(env, []); // Clear consumed inbox media
      }

      const modeBadge = approvalMode === "auto_publish"
        ? (pubNow ? "🚀 Auto-Publish (Bina approval turant post hoga!)" : `⏰ Auto-Publish Scheduled (${schedMins} min baad)`)
        : (approvalMode === "draft_only" ? "📝 Draft Only" : "👀 Preview Approval Mode");

      await tgApi(tg.token, "sendMessage", {
        chat_id: chatId,
        text: disp.ok
          ? `${decision.reply_hinglish || "🎬 Done! Video production shuru kar diya hai."}\n\n📌 *Topic:* ${topic}\n🎯 *Niche:* ${niche} | *Style:* ${style}\n${modeBadge}${attachedMedia.length ? `\n🖼️ *Creator Media Attached:* ${attachedMedia.length} file(s) priority slot mein locked!` : ""}`
          : `❌ Render dispatch failed: ${disp.error}`,
      });
      return;
    }

    // --- INTENT: REVISE EXISTING VIDEO ---
    if (intent === "revise_video") {
      const dId = Number(decision.target_draft_id || 0) || extractDraftId(userText) || extractDraftId(replyText);
      const draft = await getDraftById(env, dId);
      if (!draft) {
        await tgApi(tg.token, "sendMessage", {
          chat_id: chatId,
          text: "⚠️ Koi pichla video draft nahi mila. Bas naya topic ya photo bhej kar bol do, main turant naya Short bana dunga!",
        });
        return;
      }
      const attachedMedia = newMediaItems.map((m) => ({ url: m.url, type: m.type, caption: decision.media_summary || userText }));
      const runCfg = {
        draft_id: draft.from_vault ? 0 : draft.id,
        topic: draft.topic || "",
        user_feedback: String(decision.revision_feedback || userText).slice(0, 900),
        force_duplicate: true,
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

      await tgApi(tg.token, "sendMessage", {
        chat_id: chatId,
        text: disp.ok
          ? `${decision.reply_hinglish || "🛠️ Revision shuru kar diya!"}\n\n📌 *Video:* #${draft.id} — ${draft.topic}\n✍️ *Change:* ${runCfg.user_feedback.slice(0, 180)}${attachedMedia.length ? `\n🖼️ *New Photo/Clip Attached:* ${attachedMedia.length}` : ""}`
          : `❌ Revision dispatch failed: ${disp.error}`,
      });
      return;
    }

    // --- INTENT: GENERAL CHAT ---
    await tgApi(tg.token, "sendMessage", {
      chat_id: chatId,
      text: decision.reply_hinglish || "Bol bhai, kis topic ya photo par video banana hai?",
    });
    return;
  } catch (err) {
    console.error("[tg-webhook-v104]", err);
    if (fallbackChatId && (!tg.chatId || fallbackChatId === tg.chatId)) {
      await tgApi(tg.token, "sendMessage", {
        chat_id: fallbackChatId,
        text: `?? Bot error: ${String(err?.message || err).slice(0, 160)}`,
      }).catch(() => {});
    }
  }
}

export async function onRequestPost({ request, env, waitUntil }) {
  const tg = getTg(env);
  if (!tg.token) return jsonResp({ ok: true, skipped: "no_token" });
  const update = await request.json().catch(() => ({}));
  if (typeof waitUntil === "function") {
    waitUntil(processTelegramUpdate(update, env));
    return jsonResp({ ok: true, ack: "instant_bg" });
  }
  await processTelegramUpdate(update, env);
  return jsonResp({ ok: true, ack: "sync" });
}
