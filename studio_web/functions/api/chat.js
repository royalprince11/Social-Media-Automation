import {
  computeNextSlotIst,
  evalPlatformReadiness,
  getGhConfig,
  getSbConfig,
  ghFetch,
  istNow,
  jsonResp,
  loadBrainSnapshot,
  loadChannelCredentials,
  loadLiveTelemetry,
  loadPublishQueue,
  loadStudioSettings,
  normalizeChoiceInputs,
  persistPublishQueueRow,
  requirePin,
  resolveEffectiveSettings,
  saveStudioSettings,
  sbRest,
  slugifyCategory,
} from "../../_lib/backend.js";

function parseJsonSafe(raw, fb) {
  if (raw && typeof raw === "object") return raw;
  if (typeof raw === "string") {
    try { return JSON.parse(raw); } catch { return fb; }
  }
  return fb;
}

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
  if (/\b(cricket|ipl|bcci|kohli|rohit|bumrah|dhoni|match|vaibhav|kishan|shafali)\b/i.test(low)) return "cricket_sports";
  if (/\b(ai|openai|claude|gemini|nvidia|llm|gpt|tech)\b/i.test(low)) return "tech_ai";
  return "";
}

function classifyIntent(msg, settings, activeDraft) {
  const low = String(msg || "").toLowerCase().trim();
  const draftMatch = msg.match(/#(\d+)/);
  const draftId = draftMatch ? Number(draftMatch[1]) : (activeDraft?.id || 0);
  const nicheHint = detectNicheInText(low, settings);

  // Actionable settings mutation (e.g., "@handle set karo" or "auto_publish karo")
  const handleMatch = msg.match(/@([A-Za-z0-9._-]{2,})/);
  if (handleMatch && /\b(set|connect|assign|link|jodo|rakho|update|save)\b/i.test(low) && /\b(youtube|yt|instagram|ig|insta|channel|account)\b/i.test(low)) {
    const plat = /\b(instagram|ig|insta)\b/i.test(low) ? "instagram" : "youtube";
    return { intent: "UPDATE_CHANNEL", niche: nicheHint || "tech_ai", platform: plat, handle: `@${handleMatch[1]}` };
  }

  // Past queries
  if (/\b(past|pichl[ae]|history|puran[ae]|earlier|last run|error|fail|fallback|kya hua|banaye|rendered videos)\b/i.test(low) && !/\b(make|banao|render)\b/i.test(low)) {
    return { intent: "PAST_REPORT", niche: nicheHint };
  }

  // Future queries
  if (/\b(future|aage|upcoming|next|cron|kab chalega|kab post|kab banega|next idea|queue list|planned)\b/i.test(low) && !/\b(reschedule|shift)\b/i.test(low)) {
    return { intent: "FUTURE_SCHEDULE", niche: nicheHint };
  }

  // Spy / Self-training / Storage proof queries
  if (/\b(youtuber|youtubers|spy|watchlist|seekh|train|training|playbook|outlier|store|database|sqlite|kahan save|kahan store)\b/i.test(low) && !/\b(scan chalao|scan karo|\/scan)\b/i.test(low)) {
    return { intent: "SPY_PROOF", niche: nicheHint };
  }

  // Channel connection status queries
  if (/\b(kis niche|which channel|channel status|channel.*connect|connect.*channel|kaise connect|connect kaise|youtube.*connect|instagram.*connect|token|oauth|connected|account status)\b/i.test(low) && !/\b(approve|publish karo)\b/i.test(low)) {
    return { intent: "CHANNEL_STATUS", niche: nicheHint };
  }

  // Present live status
  if (low === "/status" || /\b(status|telemetry|abhi kya|kya ho raha|kya chal|present|live)\b/i.test(low)) {
    return { intent: "STATUS", draft_id: draftId };
  }

  if (low === "/scan" || /\b(radar scan|scan chalao|scan karo|playbooks train|spy radar|train now)\b/i.test(low)) {
    return { intent: "SCAN", niche: nicheHint };
  }
  if (low.startsWith("/approve") || (/\b(approve|post karo|publish karo|schedule karo|ok hai|mast hai|badiya)\b/i.test(low) && !/\b(hook|voice|style|text|script|change|badlo|tez|slow|banao|make)\b/i.test(low))) {
    return { intent: "APPROVE", draft_id: draftId };
  }
  if (low.startsWith("/cancel") || low.startsWith("/drop") || /\b(cancel|drop|hatao|delete|mat daalo|band karo)\b/i.test(low)) {
    return { intent: "CANCEL", draft_id: draftId };
  }
  if (/\b(reschedule|shift|baje|kal subah|aaj raat)\b/i.test(low) && extractIstTimeFromText(msg)) {
    return { intent: "RESCHEDULE", draft_id: draftId, scheduled_for_ist: extractIstTimeFromText(msg) };
  }
  if (/\b(new idea|naya idea|naya topic|dusra topic|replace)\b/i.test(low)) {
    return { intent: "NEW_IDEA", draft_id: draftId, niche: nicheHint || activeDraft?.niche || "tech_ai" };
  }
  if (low.startsWith("/make") || /\b(banao|bana do|render karo|create short|make short)\b/i.test(low)) {
    const cleanTopic = msg.replace(/^\/make\s*/i, "").replace(/\b(par|pe|ka|ki)?\s*(short|video|reel)?\s*(banao|bana do|render karo|create short|make short)\b/gi, "").trim();
    return {
      intent: "MAKE_CUSTOM",
      niche: nicheHint || "tech_ai",
      topic: cleanTopic.length >= 4 ? cleanTopic : msg,
    };
  }
  if (activeDraft && /\b(hook|tez|fast|slow|voice|script|map|broll|visual|style|headline|change|fix|sudhar|revise|caption|v2)\b/i.test(low)) {
    return { intent: "REVISE", draft_id: draftId, feedback: msg };
  }
  return { intent: "CHAT", niche: nicheHint };
}

async function callOptionalLlm(env, systemPrompt, userPrompt) {
  const gemKey = String(env.GEMINI_API_KEY || "").trim();
  if (gemKey) {
    for (const model of ["gemini-3.6-flash", "gemini-flash-latest", "gemini-2.5-flash-lite", "gemini-2.5-flash"]) {
      try {
        const r = await fetch(
          `https://generativelanguage.googleapis.com/v1beta/models/${model}:generateContent?key=${encodeURIComponent(gemKey)}`,
          {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
              contents: [{ role: "user", parts: [{ text: `${systemPrompt}\n\nUSER QUESTION: ${userPrompt}` }] }],
              generationConfig: { temperature: 0.3, maxOutputTokens: 850 },
            }),
          }
        );
        if (r.ok) {
          const d = await r.json();
          const parts = d?.candidates?.[0]?.content?.parts || [];
          const txt = parts.filter((p) => !p.thought).map((p) => p.text || "").join("").trim();
          if (txt) return { provider: `gemini:${model}`, text: txt };
        }
      } catch {}
    }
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
          model: "sarvam-105b-conversations",
          messages: [
            { role: "system", content: systemPrompt },
            { role: "user", content: userPrompt },
          ],
          temperature: 0.3,
          max_tokens: 800,
        }),
      });
      if (r.ok) {
        const d = await r.json();
        const txt = d?.choices?.[0]?.message?.content || "";
        if (txt) return { provider: "sarvam", text: txt.trim() };
      }
    } catch {}
  }

  const cfAcc = String(env.CLOUDFLARE_ACCOUNT_ID || "").trim();
  const cfTok = String(env.CLOUDFLARE_API_TOKEN || "").trim();
  if (cfAcc && cfTok) {
    try {
      const r = await fetch(
        `https://api.cloudflare.com/client/v4/accounts/${cfAcc}/ai/run/@cf/meta/llama-3.3-70b-instruct-fp8-fast`,
        {
          method: "POST",
          headers: { Authorization: `Bearer ${cfTok}`, "Content-Type": "application/json" },
          body: JSON.stringify({
            messages: [
              { role: "system", content: systemPrompt },
              { role: "user", content: userPrompt },
            ],
            temperature: 0.3,
            max_tokens: 750,
          }),
        }
      );
      if (r.ok) {
        const d = await r.json();
        const txt = d?.result?.response || "";
        if (txt) return { provider: "cloudflare_llama", text: String(txt).trim() };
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

    const sbCfg = getSbConfig(env);
    const ghCfg = getGhConfig(env);

    const [
      qLoaded,
      settingsLoaded,
      telLoaded,
      brainSnapshot,
      pbRes,
      wlRes,
      outRes,
      svRes,
      pvRes,
      jobsRes,
      runsRes,
      credsLoaded,
    ] = await Promise.all([
      loadPublishQueue(env),
      loadStudioSettings(env),
      loadLiveTelemetry(env),
      loadBrainSnapshot(env),
      sbCfg.configured ? sbRest(env, "niche_playbooks?select=*&order=updated_at.desc&limit=12") : { ok: false, data: [] },
      sbCfg.configured ? sbRest(env, "watchlist_channels?select=niche,handle,display_name,median_views,last_scanned_at&order=median_views.desc&limit=80") : { ok: false, data: [] },
      sbCfg.configured ? sbRest(env, "viral_outliers?select=niche,channel_handle,title,outlier_score,views,created_at&order=outlier_score.desc&limit=25") : { ok: false, data: [] },
      sbCfg.configured ? sbRest(env, "studio_videos?select=content_mode,topic,title,created_at,video_url&order=created_at.desc&limit=10") : { ok: false, data: [] },
      sbCfg.configured ? sbRest(env, "produced_videos?select=niche,topic,style,created_at,video_path&order=id.desc&limit=10") : { ok: false, data: [] },
      sbCfg.configured ? sbRest(env, "studio_jobs?select=id,content_mode,topic,status,error_message,created_at&order=created_at.desc&limit=8") : { ok: false, data: [] },
      ghCfg.configured ? ghFetch(env, `/repos/${ghCfg.repo}/actions/workflows/${ghCfg.workflow}/runs?per_page=5`) : { ok: false, data: null },
      loadChannelCredentials(env),
    ]);

    const settings = settingsLoaded.settings;
    const readiness = evalPlatformReadiness(env, telLoaded.telemetry, settings, credsLoaded?.map);
    const queue = qLoaded.items || [];
    const pendingDrafts = queue.filter((i) => i.status === "pending_approval" || i.status === "draft" || i.status === "revising");
    const approvedUpcoming = queue.filter((i) => i.status === "approved");
    const pastPublished = queue.filter((i) => i.status === "published" || i.status === "failed" || i.status === "setup_needed");
    const activeDraft = targetDraftId
      ? queue.find((i) => Number(i.id) === targetDraftId)
      : pendingDrafts[0] || queue[0] || null;

    const playbooks = pbRes.ok && Array.isArray(pbRes.data) ? pbRes.data : [];
    const watchlist = wlRes.ok && Array.isArray(wlRes.data) ? wlRes.data : [];
    const outliers = outRes.ok && Array.isArray(outRes.data) ? outRes.data : [];
    const pastVideos = (svRes.ok && Array.isArray(svRes.data) && svRes.data.length ? svRes.data : (pvRes.ok && Array.isArray(pvRes.data) ? pvRes.data : []));
    const jobs = jobsRes.ok && Array.isArray(jobsRes.data) ? jobsRes.data : [];
    const ghRuns = runsRes.ok ? (runsRes.data?.workflow_runs || []) : [];

    const intentObj = classifyIntent(message, settings, activeDraft);

    // --- 1. UPDATE CHANNEL HANDLE DIRECTLY VIA CHAT ---
    if (intentObj.intent === "UPDATE_CHANNEL") {
      const next = structuredClone(settings);
      const slug = slugifyCategory(intentObj.niche);
      const cat = next.categories[slug];
      if (!cat) {
        return jsonResp({ ok: true, intent: "UPDATE_CHANNEL", reply: `Category '${slug}' settings mein nahi mili.` });
      }
      if (intentObj.platform === "instagram") cat.ig_account_handle = intentObj.handle;
      else cat.yt_channel_handle = intentObj.handle;
      const saved = await saveStudioSettings(env, next);
      const cr = readiness.by_category?.[slug] || readiness;
      const platRd = intentObj.platform === "instagram" ? cr.instagram : cr.youtube;
      return jsonResp({
        ok: saved.ok,
        intent: "UPDATE_CHANNEL",
        reply: saved.ok
          ? `✅ Saved! **${cat.label}** ke liye **${intentObj.platform.toUpperCase()}** handle \`${intentObj.handle}\` update ho gaya.\n• Token Status: **${platRd.status}**${platRd.missing_cf_vars?.length ? ` (Missing secrets: ${platRd.missing_cf_vars.join(", ")})` : ""}`
          : `❌ Save failed: ${saved.storage_error || saved.table_error}`,
        refresh: ["settings", "vault"],
      });
    }

    // --- 2. PRESENT STATUS ---
    if (intentObj.intent === "STATUS") {
      const tel = telLoaded.telemetry;
      const fbs = Array.isArray(tel?.fallbacks_used) ? tel.fallbacks_used : [];
      const lines = [
        `📊 **PRESENT — Live Studio Status (${istNow().display})**`,
        `• Pipeline: \`${tel?.status || tel?.overall_status || "idle"}\` | Phase: \`${tel?.current_phase || "-"}\``,
        `• Step: ${tel?.current_step || "Koi active run abhi nahi chal raha"}`,
        `• Fallbacks used (latest run): ${fbs.length ? fbs.join(", ") : "None"}`,
        `• Queue: ${pendingDrafts.length} pending approval | ${approvedUpcoming.length} scheduled upcoming | ${pastPublished.length} completed/setup-needed`,
        `• YouTube Auth: **${readiness.youtube.status}** | Instagram Auth: **${readiness.instagram.status}**`,
      ];
      if (activeDraft) {
        lines.push(`• Active Draft #${activeDraft.id}: [${activeDraft.niche}] "${activeDraft.topic}" (${activeDraft.status} @ ${activeDraft.scheduled_for_ist})`);
      }
      return jsonResp({ ok: true, intent: "STATUS", reply: lines.join("\n"), refresh: ["telemetry", "queue", "vault"] });
    }

    // --- 3. PAST REPORT ---
    if (intentObj.intent === "PAST_REPORT") {
      const pastLines = [`🕰️ **PAST — Recent Videos, Runs, Fallbacks & Errors**`];
      if (pastVideos.length) {
        pastLines.push(`**Recent Rendered Videos (${pastVideos.length}):**`);
        for (const v of pastVideos.slice(0, 5)) {
          pastLines.push(`• [${v.content_mode || v.niche}] ${v.topic || v.title}`);
        }
      } else {
        pastLines.push(`• Abhi koi synced video history nahi mili.`);
      }
      if (Array.isArray(telLoaded.runs_history) && telLoaded.runs_history.length) {
        pastLines.push(`\n**Last Telemetry Runs:**`);
        for (const r of telLoaded.runs_history.slice(0, 4)) {
          const fb = Array.isArray(r.fallbacks_used) && r.fallbacks_used.length ? ` | Fallbacks: ${r.fallbacks_used.join(", ")}` : "";
          const er = r.error_message ? ` | Err: ${r.error_message.slice(0, 90)}` : "";
          pastLines.push(`• \`${r.status}\` [${r.niche}] ${r.topic || r.action}${fb}${er}`);
        }
      }
      if (jobs.some((j) => j.error_message)) {
        pastLines.push(`\n**Recent Job Notes/Errors:**`);
        for (const j of jobs.filter((x) => x.error_message).slice(0, 3)) {
          pastLines.push(`• Job #${j.id} (${j.status}): ${String(j.error_message).slice(0, 110)}`);
        }
      }
      if (ghRuns.length) {
        pastLines.push(`\n**GitHub CI Runs:** ` + ghRuns.slice(0, 4).map((r) => `#${r.run_number}:${r.conclusion || r.status}`).join(", "));
      }
      return jsonResp({ ok: true, intent: "PAST_REPORT", reply: pastLines.join("\n") });
    }

    // --- 4. FUTURE SCHEDULE & CRON ---
    if (intentObj.intent === "FUTURE_SCHEDULE") {
      const fLines = [
        `🔮 **FUTURE — Upcoming Schedule, Cron & Next Topics**`,
        `**Automated GitHub Actions Cron:**`,
        `• **08:00 AM IST** daily — Full YouTuber Spy Radar Scan + Playbook Self-Training (all enabled niches)`,
        `• **05:00 PM IST** daily — Auto-pick #1 fresh viral idea, render 9:16 Short & send to Approval Queue`,
      ];
      if (approvedUpcoming.length) {
        fLines.push(`\n**Approved Upcoming Posts (${approvedUpcoming.length}):**`);
        for (const a of approvedUpcoming.slice(0, 6)) {
          const catRd = readiness.by_category?.[a.niche] || readiness;
          const gate = catRd.youtube.configured || catRd.instagram.configured ? "Ready to auto-publish" : "Needs YT/IG OAuth tokens";
          fLines.push(`• #${a.id} [${a.niche}] "${a.topic}" -> \`${a.scheduled_for_ist}\` (${gate})`);
        }
      } else {
        fLines.push(`\n• Abhi koi approved upcoming slot queue mein nahi hai (${pendingDrafts.length} pending approval wait kar rahe hain).`);
      }
      const nextIdeas = [];
      for (const pb of playbooks.slice(0, 5)) {
        const ideas = parseJsonSafe(pb.top_ideas_json, []);
        if (ideas[0]?.topic) nextIdeas.push(`[${pb.niche}] ${ideas[0].topic}`);
      }
      if (nextIdeas.length) {
        fLines.push(`\n**Next Queued Viral Ideas from Playbooks:**`);
        nextIdeas.forEach((t) => fLines.push(`• ${t}`));
      }
      return jsonResp({ ok: true, intent: "FUTURE_SCHEDULE", reply: fLines.join("\n") });
    }

    // --- 5. SPY & SELF-TRAINING PROOF ---
    if (intentObj.intent === "SPY_PROOF") {
      const target = intentObj.niche ? slugifyCategory(intentObj.niche) : "";
      const scopedWl = target ? watchlist.filter((w) => w.niche === target) : watchlist;
      const scopedOut = target ? outliers.filter((o) => o.niche === target) : outliers;
      const scopedPb = target ? playbooks.filter((p) => p.niche === target) : playbooks;

      const sLines = [
        `🧠 **YouTuber Spy Learning & Exact Storage Proof**`,
        `• **Local SQLite:** \`brain_data/brain_memory.db\``,
        `• **Supabase Cloud DB:** \`watchlist_channels\` (${watchlist.length} creators), \`viral_outliers\` (${outliers.length} top tracked), \`niche_playbooks\` (${playbooks.length} trained)`,
        `• **Snapshot Vault:** \`shorts-vault/_state/brain_snapshot.json\`${brainSnapshot?.updated_at ? ` (last trained: ${brainSnapshot.updated_at})` : ""}`,
      ];
      if (scopedWl.length) {
        const handles = scopedWl.slice(0, 12).map((c) => `${c.handle}(${c.median_views || 0} med)`).join(", ");
        sLines.push(`\n**Watched YouTubers${target ? ` [${target}]` : ""}:** ${handles}`);
      } else {
        sLines.push(`\n• Watchlist DB abhi empty hai — \`/scan\` ya "Run Spy Scan & Train Now" chalao!`);
      }
      if (scopedOut.length) {
        sLines.push(`\n**Top Outlier Winners Learned From:**`);
        for (const o of scopedOut.slice(0, 4)) {
          sLines.push(`• **${o.outlier_score}x** ${o.channel_handle} — "${o.title}" (${o.views} views)`);
        }
      }
      if (scopedPb.length) {
        sLines.push(`\n**Trained Playbooks:**`);
        for (const p of scopedPb.slice(0, 5)) {
          const hk = parseJsonSafe(p.winning_hooks_json, []);
          sLines.push(`• **${p.niche}** (style: \`${p.recommended_style}\`, ${hk.length} hooks, updated: \`${p.updated_at || "-"}\`)`);
        }
      }
      return jsonResp({ ok: true, intent: "SPY_PROOF", reply: sLines.join("\n") });
    }

    // --- 6. CATEGORY-WISE CHANNEL CONNECTION STATUS ---
    if (intentObj.intent === "CHANNEL_STATUS") {
      const cLines = [`🔌 **Category-Wise YouTube & Instagram Channel Status**`];
      for (const [slug, cfg] of Object.entries(settings.categories || {})) {
        if (intentObj.niche && intentObj.niche !== slug) continue;
        const rd = readiness.by_category?.[slug] || readiness;
        const ytHandle = cfg.yt_channel_handle || cfg.yt_channel_label || "Unassigned";
        const igHandle = cfg.ig_account_handle || "Unassigned";
        cLines.push(
          `• **${cfg.label || slug}** (\`${slug}\` | slots: ${(cfg.schedule_slots_ist || []).join(",") || "-"} IST | ${cfg.approval_mode})\n` +
          `  YT: \`${ytHandle}\` -> **${rd.youtube.status}** | IG: \`${igHandle}\` -> **${rd.instagram.status}**`
        );
      }
      cLines.push(`\n**Kaise Connect Karein (Easy Way):**\n1. **Channels** tab kholo.\n2. **YouTube:** Ek baar Google Cloud se \`YT_CLIENT_ID\` & \`YT_CLIENT_SECRET\` Cloudflare Pages env mein daalo, phir har niche ke card par **"Connect YouTube"** dabao (1-click Google login!).\n3. **Instagram:** Har niche par **"Connect Instagram"** dabao, IG Business Account ID + Access Token paste karke **Live Verify & Connect** dabao.`);
      return jsonResp({ ok: true, intent: "CHANNEL_STATUS", reply: cLines.join("\n") });
    }

    // --- 7. ACTION COMMANDS (APPROVE / CANCEL / RESCHEDULE / SCAN / RENDER / REVISE) ---
    if (intentObj.intent === "APPROVE") {
      if (!activeDraft) {
        return jsonResp({ ok: true, intent: "APPROVE", reply: "Koi active/pending draft nahi mila approve karne ke liye." });
      }
      const sp = parseJsonSafe(activeDraft.script_plan_json, {});
      const pm = sp._publish_meta || {};
      const catRd = readiness.by_category?.[activeDraft.niche] || readiness;
      pm.yt_status = catRd.youtube.configured ? "Scheduled" : "Token/Setup Needed";
      pm.ig_status = catRd.instagram.configured ? "Queued" : "Token/Setup Needed";
      sp._publish_meta = pm;
      await persistPublishQueueRow(env, { ...activeDraft, status: "approved", script_plan: sp }, qLoaded.items);
      const warn = !catRd.youtube.configured
        ? `\n\n⚠️ Note: \`${activeDraft.niche}\` ke liye YouTube tokens (${catRd.youtube.missing_cf_vars.join(", ")}) missing hain, so publish state **Token/Setup Needed** dikhegi.`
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
      const disp = await ghFetch(env, `/repos/${ghCfg.repo}/actions/workflows/${ghCfg.workflow}/dispatches`, {
        method: "POST",
        body: { ref: "main", inputs: scanInputs },
      });
      return jsonResp({
        ok: disp.ok,
        intent: "SCAN",
        reply: disp.ok
          ? `📡 **Spy Radar + Playbooks Scan** (${intentObj.niche ? targetNiche : "ALL categories"}) GitHub Actions pe start ho gaya hai! Live tab aur Spy tab mein proof check karo.`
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

      const disp = await ghFetch(env, `/repos/${ghCfg.repo}/actions/workflows/${ghCfg.workflow}/dispatches`, {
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
      });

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

    // --- 8. OMNISCIENT PAST + PRESENT + FUTURE CONVERSATIONAL CO-PILOT ---
    const contextDigest = {
      now_ist: istNow().display,
      past: {
        recent_videos: pastVideos.slice(0, 5).map((v) => ({ niche: v.content_mode || v.niche, topic: v.topic || v.title, at: v.created_at })),
        recent_runs: (telLoaded.runs_history || []).slice(0, 4).map((r) => ({ status: r.status, niche: r.niche, topic: r.topic, fallbacks: r.fallbacks_used, error: r.error_message })),
        watched_youtubers_count: watchlist.length,
        outliers_count: outliers.length,
        playbooks_trained: playbooks.map((p) => ({ niche: p.niche, style: p.recommended_style, updated_at: p.updated_at })),
      },
      present: {
        live_status: telLoaded.telemetry?.status || "idle",
        current_phase: telLoaded.telemetry?.current_phase || "",
        current_step: telLoaded.telemetry?.current_step || "",
        pending_approval_count: pendingDrafts.length,
        active_draft: activeDraft ? { id: activeDraft.id, niche: activeDraft.niche, topic: activeDraft.topic, status: activeDraft.status, slot: activeDraft.scheduled_for_ist } : null,
        youtube_auth: readiness.youtube.status,
        instagram_auth: readiness.instagram.status,
      },
      future: {
        cron_ist: ["08:00 AM IST daily Spy Scan + Playbooks", "05:00 PM IST daily Auto-Short"],
        scheduled_posts: approvedUpcoming.slice(0, 5).map((a) => ({ id: a.id, niche: a.niche, topic: a.topic, at: a.scheduled_for_ist })),
      },
    };

    const sysPrompt =
      `You are the Omniscient Shorts Empire AI Co-Pilot (fluent in natural Hinglish & English, aligned with Telegram HQ). ` +
      `Answer concisely, directly, and HONESTLY strictly from the REAL LIVE SYSTEM CONTEXT below (covering PAST, PRESENT, and FUTURE). ` +
      `NEVER claim YouTube or Instagram is Connected/Published unless the context explicitly says so.\n` +
      `LIVE CONTEXT:\n${JSON.stringify(contextDigest)}`;

    const llmRes = await callOptionalLlm(env, sysPrompt, message);
    const reply =
      llmRes?.text ||
      `🤖 **Shorts Empire Co-Pilot (${istNow().display})**\n` +
        `• **Past:** ${pastVideos.length} videos rendered, ${playbooks.length} playbooks trained, ${watchlist.length} YouTubers tracked in \`brain_data/brain_memory.db\` + Supabase.\n` +
        `• **Present:** Pipeline \`${contextDigest.present.live_status}\`, ${pendingDrafts.length} pending approval | YT: **${readiness.youtube.status}**, IG: **${readiness.instagram.status}**.\n` +
        `• **Future:** ${approvedUpcoming.length} scheduled posts + Daily 08:00 AM IST Spy Scan & 05:00 PM IST Auto-Short.\n\n` +
        `**Poochein:** "pichle runs aur errors batao", "aage kya schedule hai", "kaunse YouTubers se seekha aur kahan store hai", "kis niche ka kaun sa channel hai", ya "/scan" / "approve kar do".`;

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
