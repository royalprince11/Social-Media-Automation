import {
  getGhConfig,
  istNow,
  jsonResp,
  sbRest,
} from "../../_lib/backend.js";

const INPUT_MAP = {"action": "action", "niche": "niche", "topic": "topic", "style": "style", "cfg": "run_config_json", "cat": "custom_category"};

function getTg(env) {
  return {
    token: String(env.TELEGRAM_BOT_TOKEN || "").trim(),
    chatId: String(env.TELEGRAM_CHAT_ID || "").trim(),
  };
}

async function tgApi(token, method, payload) {
  if (!token) return { ok: false };
  const r = await fetch(`https://api.telegram.org/bot${token}/${method}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return r.json().catch(() => ({ ok: false }));
}

async function dispatchWorkflow(env, { action = "auto_render", niche = "tech_ai", topic = "", style = "auto", runConfig = {} }) {
  const ghCfg = typeof getGhConfig === "function" ? getGhConfig(env) || {} : {};
  const token = String(ghCfg.token || ghCfg.pat || env.GH_PAT || env.GITHUB_TOKEN || env.GH_TOKEN || "").trim();
  const repo = String(ghCfg.repo || env.GITHUB_REPO || "royalprince11/Social-Media-Automation").trim();
  const workflow = String(ghCfg.workflow || env.GITHUB_WORKFLOW || "daily_shorts_autopilot.yml").trim();
  if (!token) return { ok: false, error: "GITHUB_TOKEN / GH_PAT missing in Cloudflare Pages env" };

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
      "User-Agent": "ShortsEmpire-TelegramHQ",
    },
    body: JSON.stringify({ ref: "main", inputs }),
  });
  if (r.ok) return { ok: true };
  const txt = await r.text().catch(() => "");
  return { ok: false, error: `GH ${r.status}: ${txt.slice(0, 140)}` };
}

function detectNicheFromText(text) {
  const t = String(text || "").toLowerCase();
  if (/\b(cricket|ipl|bcci|kohli|rohit|dhoni|samson|rahul|bumrah|icc|test match|odi|t20|football|sports)\b/.test(t)) return "cricket_sports";
  if (/\b(ai|openai|gemini|claude|nvidia|rtx|gpu|chip|dram|semiconductor|memory|samsung|micron|hynix|cxmt|tsmc|intel|amd|steam|gta|gaming|iphone|apple|android|tech|software|camera|nikon|sony|cyber|robot)\b/.test(t)) return "tech_ai";
  if (/\b(rbi|repo|emi|nifty|sensex|stock|ipo|rupee|gdp|inflation|tax|startup|billion|crore|finance|bank|economy|business|price crash|market)\b/.test(t)) return "finance_business";
  if (/\b(isro|nasa|black hole|space|bacteria|science|quantum|dna|mars|planet|mystery|universe|ocean|physics|psychology|love|relationship)\b/.test(t)) return "science_mystery";
  if (/\b(ancient|history|fort|asi|excavat|mughal|maurya|harappa|empire|king|temple|archaeolog|century)\b/.test(t)) return "history_untold";
  if (/\b(defence|defense|army|drdo|china|pakistan|russia|usa|geopolitics|border|missile|navy|air force|diplomacy|exports|modi|parliament)\b/.test(t)) return "india_geopolitics";
  return "breaking_news";
}

function detectStyleOverride(text) {
  const t = String(text || "").toLowerCase();
  if (/\b(dark|noir|mystery)\s+(?:style|theme|template)\b/.test(t)) return "mystery_dark";
  if (/\b(glass|apple|bento)\s+(?:style|theme|template)\b/.test(t)) return "tech_glass";
  if (/\b(light|editorial|vox)\s+(?:style|theme|template)\b/.test(t)) return "aevy_doc";
  if (/\b(fast|viral|hype|sports)\s+(?:style|theme|template)\b/.test(t)) return "viral_fast";
  return "auto";
}

function trimWords(str, maxLen) {
  const words = String(str || "").replace(/\s+/g, " ").trim().split(" ");
  let out = "";
  for (const w of words) {
    if (out && (out.length + 1 + w.length) > maxLen) break;
    out = out ? `${out} ${w}` : w;
  }
  return out.replace(/[,:;.\-]+$/, "").trim();
}

export function parseCreateCommand(rawText, hasReply) {
  const text = String(rawText || "").trim();
  if (!text) return null;

  // 1. Explicit slash command (supports multi-line paragraphs AND <...> angle brackets!)
  const slashMatch = text.match(/^\/(?:make|video|short|render)(?:@\w+)?\s+([\s\S]+)$/i);
  // 2. Natural Hinglish / English create intent ANYWHERE in the message (start OR end!)
  const naturalRe = /(?:^|\n|\s)(?:(?:iss?|ye|yeh|es|this)\s+topic\s+(?:pe|par|pr|me|mein|on)\s+(?:ek\s+)?(?:video|short|reel)\s+b(?:a)?na(?:o|do|ye|iye|de)|(?:video|short|reel)\s+b(?:a)?na(?:o|do|de)\s*(?:on|par|pe|:)?|make\s+(?:a\s+)?(?:video|short|reel)\s+(?:on|about)(?:\s+this(?:\s+topic)?)?)\s*:?/i;
  const hasNatural = !hasReply && naturalRe.test(text);

  if (!slashMatch && !hasNatural) return null;

  let body = slashMatch ? slashMatch[1].trim() : text.replace(naturalRe, " ").trim();
  // Strip accidental < ... > copied from /help example
  body = body.replace(/^<+/, "").replace(/>+$/, "").trim();
  body = body.replace(/^[:\-–•]+\s*/, "").trim();
  if (!body || body.length < 3) return null;

  const lines = body.split(/\r?\n/).map((l) => l.trim()).filter(Boolean);
  let topicTitle = "";
  let brief = "";

  if (lines.length >= 2 && lines[0].length <= 130) {
    topicTitle = trimWords(lines[0], 115);
    brief = lines.slice(1).join(" ").trim();
  } else {
    const flat = lines.join(" ").replace(/\s+/g, " ").trim();
    const firstSent = flat.split(/(?<=[.!?])\s+/)[0] || flat;
    topicTitle = trimWords(firstSent.length <= 120 ? firstSent : flat, 110);
    if (flat.length > topicTitle.length + 12) brief = flat;
  }

  return {
    topic: topicTitle,
    brief: brief.slice(0, 900),
  };
}

async function getDraftById(env, draftId) {
  if (draftId > 0) {
    const res = await sbRest(env, `scheduled_posts?id=eq.${draftId}&limit=1`);
    if (res.ok && Array.isArray(res.data) && res.data[0]) return res.data[0];
  }
  const latest = await sbRest(env, "scheduled_posts?order=id.desc&limit=1");
  if (latest.ok && Array.isArray(latest.data) && latest.data[0]) return latest.data[0];

  // Fallback to latest synced Vault video if scheduled_posts is empty
  const sv = await sbRest(env, "studio_videos?select=id,content_mode,topic,created_at&order=id.desc&limit=1");
  if (sv.ok && Array.isArray(sv.data) && sv.data[0]) {
    return {
      id: sv.data[0].id,
      niche: sv.data[0].content_mode || detectNicheFromText(sv.data[0].topic),
      topic: sv.data[0].topic,
      status: "vault_synced",
      from_vault: true,
    };
  }
  return null;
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
    version: "v10.1_multiline",
    configured: Boolean(tg.token && tg.chatId),
    inputs_mapped: INPUT_MAP,
    time_ist: istNow().display,
  });
}

export async function onRequestPost({ request, env }) {
  const tg = getTg(env);
  if (!tg.token) return jsonResp({ ok: true, skipped: "no_token" });

  const update = await request.json().catch(() => ({}));

  try {
    // --- 1. INLINE BUTTON CLICKS (callback_query) ---
    if (update.callback_query) {
      const cq = update.callback_query;
      const chatId = String(cq.message?.chat?.id || cq.from?.id || "");
      if (tg.chatId && chatId !== tg.chatId) {
        await tgApi(tg.token, "answerCallbackQuery", { callback_query_id: cq.id, text: "Unauthorized chat." });
        return jsonResp({ ok: true });
      }
      const rawData = String(cq.data || "");
      const [cmd, idStr] = rawData.split(":");
      const draftId = Number(idStr || 0);
      const draft = await getDraftById(env, draftId);

      if (cmd === "approve") {
        if (draft && !draft.from_vault) {
          await sbRest(env, `scheduled_posts?id=eq.${draft.id}`, {
            method: "PATCH",
            body: { status: "approved", updated_at: new Date().toISOString() },
          });
        }
        await tgApi(tg.token, "answerCallbackQuery", { callback_query_id: cq.id, text: `Approved Draft #${draftId}!` });
        await tgApi(tg.token, "sendMessage", {
          chat_id: chatId,
          text: `✅ Draft #${draft?.id || draftId} APPROVED & LOCKED!\n📌 Topic: ${draft?.topic || "Latest Short"}\n🕒 Slot: ${draft?.scheduled_for_ist || "Next publish slot"}`,
        });
      } else if (cmd === "autofix") {
        await tgApi(tg.token, "answerCallbackQuery", { callback_query_id: cq.id, text: `Starting Auto-Fix for #${draftId}...` });
        const disp = await dispatchWorkflow(env, {
          action: "auto_render",
          niche: draft?.niche || "tech_ai",
          topic: draft?.topic || "",
          style: "auto",
          runConfig: {
            draft_id: draft?.from_vault ? 0 : (draft?.id || draftId),
            topic: draft?.topic || "",
            user_feedback: "Auto-fix all weak or off-topic visuals, avoid duplicate cards, upgrade visual variety & pacing, and verify every beat cleanly.",
            force_duplicate: true,
            trigger_source: "telegram_autofix",
          },
        });
        await tgApi(tg.token, "sendMessage", {
          chat_id: chatId,
          text: disp.ok
            ? `🔧 Auto-Fix dispatched for Draft #${draft?.id || draftId}!\n📌 Topic: ${draft?.topic || "Auto"}\n⏳ Naya improved HD video ~4-5 min mein yahin aa jayega.`
            : `❌ Auto-Fix dispatch failed: ${disp.error}`,
        });
      } else if (cmd === "newidea") {
        if (draft && !draft.from_vault) {
          await sbRest(env, `scheduled_posts?id=eq.${draft.id}`, {
            method: "PATCH",
            body: { status: "cancelled" },
          });
        }
        await tgApi(tg.token, "answerCallbackQuery", { callback_query_id: cq.id, text: "Picking fresh viral idea..." });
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
            ? `💡 Purana Draft #${draftId} cancel kar diya aur '${niche}' ke liye FRESH viral Short start ho gaya hai!`
            : `❌ Fresh idea dispatch failed: ${disp.error}`,
        });
      } else if (cmd === "cancel") {
        if (draft && !draft.from_vault) {
          await sbRest(env, `scheduled_posts?id=eq.${draft.id}`, {
            method: "PATCH",
            body: { status: "cancelled" },
          });
        }
        await tgApi(tg.token, "answerCallbackQuery", { callback_query_id: cq.id, text: `Cancelled Draft #${draftId}.` });
        await tgApi(tg.token, "sendMessage", {
          chat_id: chatId,
          text: `🗑️ Draft #${draft?.id || draftId} cancelled & removed from queue.`,
        });
      } else {
        await tgApi(tg.token, "answerCallbackQuery", { callback_query_id: cq.id, text: "Action received." });
      }
      return jsonResp({ ok: true });
    }

    // --- 2. DIRECT TEXT MESSAGES & REPLIES TO VIDEOS ---
    const msg = update.message;
    if (!msg || !msg.text) return jsonResp({ ok: true });
    const chatId = String(msg.chat?.id || "");
    if (tg.chatId && chatId !== tg.chatId) return jsonResp({ ok: true });

    const text = String(msg.text || "").trim();
    const low = text.toLowerCase();

    if (low === "/start" || low === "/help" || low === "help") {
      await tgApi(tg.token, "sendMessage", {
        chat_id: chatId,
        text: [
          "🤖 *Shorts Empire V10.1 Command Center (LIVE)*",
          "",
          "1️⃣ *Naya Video Banana (Multi-line supported!):*",
          "   `/make China Memory Price Masterplan` (+ neeche poori news paste kar sakte ho)",
          "   ya seedha news paste karke neeche likho: `Iss topic pe video bnao`",
          "2️⃣ *Video Fix Karna:* Kisi bhi video par Reply karke likho — e.g. `Beat 4 ki photo badlo`",
          "3️⃣ *Radar Scan:* `/scan` (7 niches ka fresh trend scan)",
          "4️⃣ *Live Status:* `/status` (latest drafts, vault & cron schedule)",
        ].join("\n"),
        parse_mode: "Markdown",
      });
      return jsonResp({ ok: true });
    }

    if (low === "/status" || low === "status") {
      const [sp, sv] = await Promise.all([
        sbRest(env, "scheduled_posts?select=id,niche,topic,status,scheduled_for_ist&order=id.desc&limit=4"),
        sbRest(env, "studio_videos?select=id,content_mode,topic,created_at&order=id.desc&limit=4"),
      ]);
      const lines = [
        `📊 *Shorts Empire Live Status* (${istNow().display})`,
        "⏰ *Autopilot Cron:* 8:00 AM Scan | 10:00 AM, 4:00 PM & 8:30 PM Auto-Render",
      ];
      if (sp.ok && Array.isArray(sp.data) && sp.data.length) {
        lines.push("", "*Latest Scheduled Drafts:*");
        for (const d of sp.data) {
          lines.push(`• #${d.id} [${d.status}] (${d.niche}) ${String(d.topic || "").slice(0, 52)}`);
        }
      }
      if (sv.ok && Array.isArray(sv.data) && sv.data.length) {
        lines.push("", "*Latest Synced Vault Videos:*");
        for (const v of sv.data) {
          lines.push(`• (${v.content_mode || "short"}) ${String(v.topic || "").slice(0, 54)}`);
        }
      }
      await tgApi(tg.token, "sendMessage", { chat_id: chatId, text: lines.join("\n"), parse_mode: "Markdown" });
      return jsonResp({ ok: true });
    }

    if (low === "/scan" || low.startsWith("/scan ")) {
      const disp = await dispatchWorkflow(env, {
        action: "daily_scan",
        niche: "all",
        topic: "",
        style: "auto",
        runConfig: { trigger_source: "telegram_scan" },
      });
      await tgApi(tg.token, "sendMessage", {
        chat_id: chatId,
        text: disp.ok ? "🛰️ Full 7-Niche Radar Scan dispatched! Daily Brief ~2 min mein aayega." : `❌ Scan failed: ${disp.error}`,
      });
      return jsonResp({ ok: true });
    }

    // Check CREATE NEW VIDEO intent (supports multi-line /make, <...>, and Hinglish "Iss topic pe video bnao"!)
    const parsedCreate = parseCreateCommand(text, Boolean(msg.reply_to_message));
    if (parsedCreate) {
      const fullContext = `${parsedCreate.topic} ${parsedCreate.brief}`.trim();
      const niche = detectNicheFromText(fullContext);
      const style = detectStyleOverride(text);
      const runCfg = {
        topic: parsedCreate.topic,
        force_duplicate: true,
        trigger_source: "telegram_make",
      };
      if (parsedCreate.brief) {
        runCfg.user_feedback = `Cover these exact facts and angle requested by the creator: ${parsedCreate.brief}`;
      }
      const disp = await dispatchWorkflow(env, {
        action: "auto_render",
        niche,
        topic: parsedCreate.topic,
        style,
        runConfig: runCfg,
      });
      await tgApi(tg.token, "sendMessage", {
        chat_id: chatId,
        text: disp.ok
          ? `🎬 Naya HD Short start ho gaya!\n📌 Topic: ${parsedCreate.topic}\n🎯 Niche: ${niche} | Style: ${style}${parsedCreate.brief ? "\n📝 Full news brief attached to Script Director!" : ""}\n⏳ ~4-5 min mein yahin Telegram par deliver ho jayega.`
          : `❌ Render dispatch failed: ${disp.error}`,
      });
      return jsonResp({ ok: true });
    }

    // Otherwise treat as a REVISION / FIX instruction
    const replySrc = String(msg.reply_to_message?.caption || msg.reply_to_message?.text || "");
    const draftId = extractDraftId(text) || extractDraftId(replySrc);
    const draft = await getDraftById(env, draftId);
    if (!draft) {
      await tgApi(tg.token, "sendMessage", {
        chat_id: chatId,
        text: "⚠️ Koi recent draft nahi mila. Naya video banane ke liye `/make <topic>` bhejo ya news paste karke neeche `Iss topic pe video bnao` likho.",
        parse_mode: "Markdown",
      });
      return jsonResp({ ok: true });
    }

    const styleOverride = detectStyleOverride(text);
    const disp = await dispatchWorkflow(env, {
      action: "auto_render",
      niche: draft.niche || detectNicheFromText(draft.topic),
      topic: draft.topic || "",
      style: styleOverride,
      runConfig: {
        draft_id: draft.from_vault ? 0 : draft.id,
        topic: draft.topic || "",
        user_feedback: text,
        force_duplicate: true,
        trigger_source: "telegram_revision",
      },
    });
    await tgApi(tg.token, "sendMessage", {
      chat_id: chatId,
      text: disp.ok
        ? `🛠️ Revision started for #${draft.id}!\n📌 Topic: ${draft.topic}\n✍️ Your Fix: "${text.slice(0, 180)}"\n⏳ Fixed HD video ~4-5 min mein yahin aa jayega.`
        : `❌ Revision dispatch failed: ${disp.error}`,
    });
    return jsonResp({ ok: true });
  } catch (err) {
    console.error("[tg-webhook]", err);
    return jsonResp({ ok: true, err: String(err?.message || err).slice(0, 120) });
  }
}
