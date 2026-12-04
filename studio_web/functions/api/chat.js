import {
  computeNextSlotIst,
  evalPlatformReadiness,
  getGhConfig,
  ghFetch,
  istNow,
  jsonResp,
  loadLiveTelemetry,
  loadPublishQueue,
  loadStudioSettings,
  normalizeChoiceInputs,
  persistPublishQueueRow,
  requirePin,
  resolveEffectiveSettings,
  sbRest,
  slugifyCategory,
} from "../../_lib/backend.js";

function extractIstTimeFromText(text) {
  const m = String(text || "").match(/(\d{1,2})[:.](\d{2})\s*(am|pm)?|\b(\d{1,2})\s*(am|pm|baje)\b/i);
  if (!m) return "";
  let hh = Number(m[1] || m[4] || 9);
  const mm = Number(m[2] || 0);
  const ap = String(m[3] || m[5] || "").toLowerCase();
  if (ap === "pm" && hh < 12) hh += 12;
  if (ap === "am" && hh === 12) hh = 0;
  if (hh < 0 || hh > 23 || mm < 0 || mm > 59) return "";
  const isTomorrow = /\b(kal|tomorrow)\b/i.test(text);
  const base = istNow(new Date(Date.now() + (isTomorrow ? 86400000 : 0))).dateObj;
  const pad = (n) => String(n).padStart(2, "0");
  return `${base.getUTCFullYear()}-${pad(base.getUTCMonth() + 1)}-${pad(base.getUTCDate())}T${pad(hh)}:${pad(mm)}:00+05:30`;
}

function classifyFallbackIntent(msg, settings, activeDraft) {
  const low = String(msg || "").toLowerCase().trim();
  const draftMatch = msg.match(/#(\d+)/);
  const draftId = draftMatch ? Number(draftMatch[1]) : (activeDraft?.id || 0);

  if (low === "/status" || /\b(status|telemetry|kya ho raha|kya chal raha|queue|pending)\b/i.test(low)) {
    return { intent: "STATUS", draft_id: draftId };
  }
  if (low === "/scan" || /\b(radar scan|scan chalao|scan karo|playbooks train|spy radar)\b/i.test(low)) {
    return { intent: "SCAN", niche: detectNicheInText(low, settings) };
  }
  if (low.startsWith("/approve") || /\b(approve|post karo|publish karo|schedule karo|ok hai|mast hai|badiya)\b/i.test(low) && !/\b(hook|voice|style|text|script|change|badlo|tez|slow|banao|make)\b/i.test(low)) {
    return { intent: "APPROVE", draft_id: draftId };
  }
  if (low.startsWith("/cancel") || low.startsWith("/drop") || /\b(cancel|drop|hatao|delete|mat daalo|band karo)\b/i.test(low)) {
    return { intent: "CANCEL", draft_id: draftId };
  }
  if (/\b(reschedule|shift|baje|kal subah|aaj raat)\b/i.test(low) && extractIstTimeFromText(msg)) {
    return { intent: "RESCHEDULE", draft_id: draftId, scheduled_for_ist: extractIstTimeFromText(msg) };
  }
  if (/\b(new idea|naya idea|naya topic|dusra topic|replace)\b/i.test(low)) {
    return { intent: "NEW_IDEA", draft_id: draftId, niche: detectNicheInText(low, settings) || activeDraft?.niche || "tech_ai" };
  }
  if (low.startsWith("/make") || /\b(banao|bana do|render karo|create short|make short)\b/i.test(low)) {
    const cleanTopic = msg.replace(/^\/make\s*/i, "").replace(/\b(par|pe|ka|ki)?\s*(short|video|reel)?\s*(banao|bana do|render karo|create short|make short)\b/gi, "").trim();
    return {
      intent: "MAKE_CUSTOM",
      niche: detectNicheInText(low, settings) || "tech_ai",
      topic: cleanTopic.length >= 4 ? cleanTopic : msg,
    };
  }
  if (activeDraft && /\b(hook|tez|fast|slow|voice|script|map|broll|visual|style|headline|change|fix|sudo|sudhar|revise|caption|v2)\b/i.test(low)) {
    return { intent: "REVISE", draft_id: draftId, feedback: msg };
  }
  return { intent: "CHAT" };
}

function detectNicheInText(low, settings) {
  const cats = settings?.categories || {};
  for (const [slug, cfg] of Object.entries(cats)) {
    if (low.includes(slug) || low.includes(String(cfg.label || "").toLowerCase())) {
      return slug;
    }
  }
  if (/\b(isro|nasa|space|rocket|science|quantum|galaxy|mystery)\b/i.test(low)) return "science_mystery";
  if (/\b(finance|business|stock|rbi|upi|economy|startup|crore)\b/i.test(low)) return "finance_business";
  if (/\b(breaking|news|parliament|modi|election|supreme court)\b/i.test(low)) return "breaking_news";
  if (/\b(geopolitics|world|china|usa|russia|war|defence|border)\b/i.test(low)) return "india_geopolitics";
  if (/\b(history|ancient|empire|harappa|mughal|untold)\b/i.test(low)) return "history_untold";
  if (/\b(cricket|ipl|bcci|kohli|rohit|bumrah|dhoni|match)\b/i.test(low)) return "cricket_sports";
  if (/\b(ai|openai|claude|gemini|nvidia|llm|gpt|tech)\b/i.test(low)) return "tech_ai";
  return "";
}

async function callOptionalLlm(env, systemPrompt, userPrompt) {
  const gemKey = String(env.GEMINI_API_KEY || "").trim();
  if (gemKey) {
    try {
      const r = await fetch(
        `https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key=${encodeURIComponent(gemKey)}`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            contents: [{ role: "user", parts: [{ text: `${systemPrompt}\n\nUSER: ${userPrompt}` }] }],
            generationConfig: { temperature: 0.35, maxOutputTokens: 700 },
          }),
        }
      );
      if (r.ok) {
        const d = await r.json();
        const txt = d?.candidates?.[0]?.content?.parts?.[0]?.text || "";
        if (txt) return { provider: "gemini", text: txt.trim() };
      }
    } catch {}
  }

  const sarvamKey = String(env.SARVAM_API_KEY || "").trim();
  if (sarvamKey) {
    try {
      const r = await fetch("https://api.sarvam.ai/v1/chat/completions", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "api-subscription-key": sarvamKey,
        },
        body: JSON.stringify({
          model: "sarvam-m",
          messages: [
            { role: "system", content: systemPrompt },
            { role: "user", content: userPrompt },
          ],
          temperature: 0.35,
          max_tokens: 700,
        }),
      });
      if (r.ok) {
        const d = await r.json();
        const txt = d?.choices?.[0]?.message?.content || "";
        if (txt) return { provider: "sarvam", text: txt.trim() };
      }
    } catch {}
  }
  return null;
}

export async function onRequestPost({ request, env }) {
  const pinErr = requirePin(request, env);
  if (pinErr) return pinErr;

  try {
    const body = await request.json().catch(() => ({}));
    const message = String(body.message || "").trim();
    const targetDraftId = Number(body.draft_id || 0);
    if (!message) {
      return jsonResp({ ok: false, error: "Empty chat message" }, 400);
    }

    const [qLoaded, settingsLoaded, telLoaded, pbRes] = await Promise.all([
      loadPublishQueue(env),
      loadStudioSettings(env),
      loadLiveTelemetry(env),
      sbRest(env, "niche_playbooks?select=niche,recommended_style,updated_at&limit=10"),
    ]);

    const settings = settingsLoaded.settings;
    const pendingDrafts = qLoaded.items.filter((i) => i.status === "pending_approval" || i.status === "draft");
    const activeDraft = targetDraftId
      ? qLoaded.items.find((i) => Number(i.id) === targetDraftId)
      : pendingDrafts[0] || qLoaded.items[0] || null;
    const readiness = evalPlatformReadiness(env, telLoaded.telemetry);

    const intentObj = classifyFallbackIntent(message, settings, activeDraft);
    const ghCfg = getGhConfig(env);

    // Execute real backend actions!
    if (intentObj.intent === "STATUS") {
      const tel = telLoaded.telemetry;
      const lines = [
        `📊 **Live Studio Status (${istNow().display})**`,
        `• Pipeline: \`${tel?.status || tel?.overall_status || "idle"}\` — ${tel?.current_step || "No active CI render"}`,
        `• Queue: ${pendingDrafts.length} pending approval | ${qLoaded.items.filter((i) => i.status === "approved").length} approved | ${qLoaded.items.filter((i) => i.status === "published").length} published`,
        `• Playbooks synced: ${(pbRes.ok && Array.isArray(pbRes.data) ? pbRes.data.length : 0)} categories`,
        `• YouTube: **${readiness.youtube.status}** | Instagram: **${readiness.instagram.status}**`,
      ];
      if (activeDraft) {
        lines.push(`• Active Draft #${activeDraft.id}: [${activeDraft.niche}] "${activeDraft.topic}" (${activeDraft.status} @ ${activeDraft.scheduled_for_ist})`);
      }
      return jsonResp({
        ok: true,
        intent: "STATUS",
        reply: lines.join("\n"),
        refresh: ["telemetry", "queue", "vault"],
      });
    }

    if (intentObj.intent === "APPROVE") {
      if (!activeDraft) {
        return jsonResp({ ok: true, intent: "APPROVE", reply: "Koi active/pending draft nahi mila approve karne ke liye." });
      }
      const sp = typeof activeDraft.script_plan_json === "string" ? JSON.parse(activeDraft.script_plan_json || "{}") : (activeDraft.script_plan_json || {});
      const pm = sp._publish_meta || {};
      pm.yt_status = readiness.youtube.configured ? "Scheduled" : "Token/Setup Needed";
      pm.ig_status = readiness.instagram.configured ? "Queued" : "Token/Setup Needed";
      sp._publish_meta = pm;
      await persistPublishQueueRow(env, { ...activeDraft, status: "approved", script_plan: sp }, qLoaded.items);
      const warn = !readiness.youtube.configured
        ? `\n\n⚠️ Note: YouTube OAuth tokens (${readiness.youtube.missing_cf_vars.join(", ")}) abhi configured nahi hain, so publish state **Token/Setup Needed** dikhegi.`
        : "";
      return jsonResp({
        ok: true,
        intent: "APPROVE",
        reply: `✅ Draft #${activeDraft.id} ("${activeDraft.topic}") **APPROVED** for \`${activeDraft.scheduled_for_ist}\`!${warn}`,
        refresh: ["queue"],
      });
    }

    if (intentObj.intent === "CANCEL") {
      if (!activeDraft) {
        return jsonResp({ ok: true, intent: "CANCEL", reply: "Koi draft nahi mila cancel karne ke liye." });
      }
      await persistPublishQueueRow(env, { ...activeDraft, status: "cancelled" }, qLoaded.items);
      return jsonResp({
        ok: true,
        intent: "CANCEL",
        reply: `🗑️ Draft #${activeDraft.id} ("${activeDraft.topic}") cancelled aur queue se hata diya.`,
        refresh: ["queue"],
      });
    }

    if (intentObj.intent === "RESCHEDULE") {
      if (!activeDraft) {
        return jsonResp({ ok: true, intent: "RESCHEDULE", reply: "Koi active draft nahi mila reschedule karne ke liye." });
      }
      const slot = intentObj.scheduled_for_ist || computeNextSlotIst();
      await persistPublishQueueRow(env, { ...activeDraft, scheduled_for_ist: slot }, qLoaded.items);
      return jsonResp({
        ok: true,
        intent: "RESCHEDULE",
        reply: `🕒 Draft #${activeDraft.id} rescheduled -> \`${slot}\` IST!`,
        refresh: ["queue"],
      });
    }

    if (intentObj.intent === "SCAN") {
      if (!ghCfg.configured) {
        return jsonResp({ ok: false, error: "Missing GITHUB_PAT for scan dispatch" }, 500);
      }
      const targetNiche = intentObj.niche ? slugifyCategory(intentObj.niche) : "tech_ai";
      const scanInputs = normalizeChoiceInputs({
        action: "daily_scan",
        niche: targetNiche,
        style: "auto",
        channel_id: targetNiche,
        content_mode: targetNiche,
        runConfigObj: { trigger_source: "web_chat_scan" },
      });
      scanInputs.custom_category = intentObj.niche ? targetNiche : "";
      const disp = await ghFetch(
        env,
        `/repos/${ghCfg.repo}/actions/workflows/${ghCfg.workflow}/dispatches`,
        {
          method: "POST",
          body: { ref: "main", inputs: scanInputs },
        }
      );
      return jsonResp({
        ok: disp.ok,
        intent: "SCAN",
        reply: disp.ok
          ? `📡 **Spy Radar + Playbooks Scan** (${intentObj.niche ? targetNiche : "ALL categories"}) GitHub Actions pe start ho gaya hai! Live Telemetry tab dekho.`
          : `❌ Scan dispatch failed: ${disp.error}`,
        refresh: ["telemetry"],
      });
    }

    if (intentObj.intent === "MAKE_CUSTOM" || intentObj.intent === "NEW_IDEA" || intentObj.intent === "REVISE") {
      if (!ghCfg.configured) {
        return jsonResp({ ok: false, error: "Missing GITHUB_PAT in Cloudflare Pages" }, 500);
      }
      const niche = slugifyCategory(intentObj.niche || activeDraft?.niche || "tech_ai");
      const eff = resolveEffectiveSettings(settings, niche);
      const topic = intentObj.intent === "MAKE_CUSTOM"
        ? intentObj.topic
        : intentObj.intent === "REVISE"
          ? activeDraft.topic
          : "";
      const draftIdForCi = intentObj.intent === "REVISE" ? Number(activeDraft?.id || 0) : 0;
      const feedback = intentObj.intent === "REVISE" ? intentObj.feedback : "";

      if (intentObj.intent === "NEW_IDEA" && activeDraft) {
        await persistPublishQueueRow(env, { ...activeDraft, status: "cancelled" }, qLoaded.items);
      }

      const disp = await ghFetch(
        env,
        `/repos/${ghCfg.repo}/actions/workflows/${ghCfg.workflow}/dispatches`,
        {
          method: "POST",
          body: {
            ref: "main",
            inputs: normalizeChoiceInputs({
              action: "auto_render",
              niche,
              topic,
              style: eff.style,
              channel_id: niche,
              content_mode: niche,
              yt_privacy: eff.yt_privacy,
              job_id: "",
              runConfigObj: {
                trigger_source: `web_chat_${intentObj.intent.toLowerCase()}`,
                speaker: eff.speaker,
                pace: eff.pace,
                draft_id: draftIdForCi,
                user_feedback: feedback,
              },
            }),
          },
        }
      );

      const actionDesc =
        intentObj.intent === "REVISE"
          ? `🔄 Draft #${draftIdForCi} ki **Revision** ("${feedback}") render hone bhej di hai!`
          : intentObj.intent === "NEW_IDEA"
            ? `💡 Purana draft drop karke **${eff.category_label}** ka fresh viral idea render hone bhej diya hai!`
            : `🎬 **${eff.category_label}** Short ("${topic}") GitHub Actions pe render hone dispatch ho gaya hai!`;

      return jsonResp({
        ok: disp.ok,
        intent: intentObj.intent,
        reply: disp.ok ? `${actionDesc}\nLive Telemetry tab mein phase-by-phase progress dekho.` : `❌ Dispatch failed: ${disp.error}`,
        refresh: ["telemetry", "queue"],
      });
    }

    // Conversational / Strategy answer aligned with Telegram HQ
    const sysPrompt =
      `You are Shorts Empire Web AI Producer (Hinglish & English helper, aligned with Telegram HQ). ` +
      `Be concise, practical, and NEVER claim a video is published unless verified. ` +
      `Real live context: Categories=${Object.keys(settings.categories).join(", ")}; ` +
      `PendingDrafts=${pendingDrafts.length}; ActiveDraft=${activeDraft ? `#${activeDraft.id} ${activeDraft.topic} (${activeDraft.status})` : "none"}; ` +
      `YouTube=${readiness.youtube.status}; Instagram=${readiness.instagram.status}; ` +
      `LivePipeline=${telLoaded.telemetry?.status || telLoaded.telemetry?.overall_status || "idle"}.`;

    const llmRes = await callOptionalLlm(env, sysPrompt, message);
    const reply =
      llmRes?.text ||
      `Samajh gaya! Main aapke Studio ke real state se connected hun.\n\n**Try commands or natural Hinglish:**\n` +
        `• \`status kya hai?\` — Live Telemetry + Queue check\n` +
        `• \`radar scan chalao\` — All categories Spy Radar & Playbooks train\n` +
        `• \`tech_ai par Claude 4 ka short banao\` — Custom Short render\n` +
        `• \`hook aur tez karo\` — Active pending draft revise\n` +
        `• \`approve kar do\` / \`kal subah 9 baje schedule karo\` / \`drop kar do\``;

    return jsonResp({
      ok: true,
      intent: "CHAT",
      provider: llmRes?.provider || "deterministic",
      reply,
    });
  } catch (err) {
    return jsonResp({ ok: false, error: String(err) }, 500);
  }
}
