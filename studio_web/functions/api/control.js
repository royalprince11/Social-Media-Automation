/**
 * Phase 3C Control Room Unified Backend (`/api/control`)
 * 100% live Supabase data — ZERO mocks, ZERO tokens/secrets exposed.
 * Protected automatically by `studio_web/functions/_middleware.js`.
 */

import { getGhConfig, getSbConfig, ghFetch, istNow, isWithinAwakeWindowIst, jsonResp, sbRest } from "../../_lib/backend.js";
import { executeBrainTool } from "../_lib/brain.js";

const ACTIVE_NICHES = [
  "breaking_news",
  "finance_policy",
  "tech_ai",
  "space_science",
  "sports_culture",
  "history_archive",
  "crime_noir",
];

function parseSettingsRows(rows, env = {}) {
  const out = {
    automation_paused: false,
    approval_mode: "approve_first",
    render_policy: "local_only_default",
    daily_post_cap: 1,
    yt_daily_quota_used: 0,
    yt_daily_quota_date: "",
    custom_design_notes: [],
  };
  let hb = null;
  if (Array.isArray(rows)) {
    for (const r of rows) {
      if (!r?.key) continue;
      if (r.key === "local_worker_heartbeat") {
        hb = r.value_json && typeof r.value_json === "object" ? r.value_json : null;
      } else if (r.key in out) {
        out[r.key] = r.value_json;
      }
    }
  }
  out.automation_paused = Boolean(out.automation_paused);
  out.approval_mode = out.approval_mode === "auto_publish" ? "auto_publish" : "approve_first";
  out.render_policy = out.render_policy === "hybrid_auto" ? "hybrid_auto" : "local_only_default";
  out.yt_daily_quota_used = Number(out.yt_daily_quota_used || 0);
  out.custom_design_notes = Array.isArray(out.custom_design_notes) ? out.custom_design_notes : [];
  if (typeof out.daily_post_cap === "string" && out.daily_post_cap.trim().toLowerCase() === "auto") {
    out.daily_post_cap = "auto";
  } else {
    const n = Number(out.daily_post_cap);
    out.daily_post_cap = Number.isFinite(n) && n >= 1 ? Math.floor(n) : 1;
  }

  const awake = isWithinAwakeWindowIst(env);
  let localWorker = {
    online: false,
    hibernating: !awake.active,
    awake_window_active: awake.active,
    next_awake_ist: awake.nextLabel,
    reason: "no_heartbeat",
    age_sec: null,
    host: "",
    antigravity_ready: false,
    last_seen_at_utc: "",
  };
  if (hb && hb.last_seen_at_utc) {
    const ts = Date.parse(String(hb.last_seen_at_utc));
    if (Number.isFinite(ts)) {
      const ageSec = Math.round((Date.now() - ts) / 1000);
      const agReady = hb.antigravity_ready === true;
      const fresh = ageSec >= -30 && ageSec <= 240;
      const online = fresh && agReady;
      localWorker = {
        online,
        hibernating: !online && !awake.active,
        awake_window_active: awake.active,
        next_awake_ist: awake.nextLabel,
        reason: online ? "online" : !fresh ? "stale_heartbeat" : "antigravity_not_ready",
        age_sec: ageSec,
        host: String(hb.host || ""),
        antigravity_ready: agReady,
        last_seen_at_utc: String(hb.last_seen_at_utc),
      };
    }
  }
  return { settings: out, localWorker };
}

export async function onRequestGet({ env }) {
  const sb = getSbConfig(env);
  const gh = getGhConfig(env);
  if (!sb.configured) {
    return jsonResp({ ok: false, supabase_configured: false, error: "Supabase env vars missing in Cloudflare Pages." }, 200);
  }

  const [setRes, eqRes, evRes, chRes, chatRes] = await Promise.all([
    sbRest(env, "system_settings?select=key,value_json"),
    sbRest(
      env,
      "episode_queue?select=id,job_type,target_job_id,edit_instructions,topic,niche,channel_id,status,source,runner_preference,runner_used,claimed_by,claimed_at,heartbeat_at,retry_count,job_id,mp4_size_mb,duration_sec,cover_frame_url,seo_json,compliance_status,compliance_json,scheduled_for,error_log,created_at&order=created_at.desc&limit=60"
    ),
    sbRest(env, "pipeline_events?select=id,queue_id,job_id,stage,progress_pct,message,created_at&order=created_at.desc&limit=40"),
    // STRICTLY omit access_token & refresh_token
    sbRest(env, "channels?select=id,platform,account_name,external_id,token_expires_at,is_verified_app,auto_publish,auto_reply_comments,default_niche,updated_at&order=updated_at.desc&limit=30"),
    sbRest(env, "chat_history?select=id,source,role,content,created_at&order=created_at.desc&limit=30"),
  ]);

  const { settings, localWorker } = parseSettingsRows(setRes.ok ? setRes.data : [], env);
  const queue = eqRes.ok && Array.isArray(eqRes.data) ? eqRes.data : [];
  const events = evRes.ok && Array.isArray(evRes.data) ? evRes.data : [];
  const channels = chRes.ok && Array.isArray(chRes.data) ? chRes.data : [];
  const chatHistory = chatRes.ok && Array.isArray(chatRes.data) ? [...chatRes.data].reverse() : [];

  const missingSchema = Boolean(setRes.missingTable || eqRes.missingTable || evRes.missingTable || chRes.missingTable);
  const activeJob = queue.find((q) => q.status === "claimed_local" || q.status === "claimed_gh") || null;

  return jsonResp({
    ok: true,
    supabase_configured: true,
    github_configured: gh.configured,
    yt_oauth_configured: Boolean(env.YT_CLIENT_ID && env.YT_CLIENT_SECRET),
    meta_oauth_configured: Boolean((env.META_APP_ID || env.FB_APP_ID) && (env.META_APP_SECRET || env.FB_APP_SECRET)),
    missing_schema: missingSchema,
    time_ist: istNow().display,
    niches: ACTIVE_NICHES,
    settings,
    local_worker: localWorker,
    active_job: activeJob,
    queue,
    events,
    channels,
    chat_history: chatHistory,
  });
}

export async function onRequestPost({ request, env }) {
  const body = await request.json().catch(() => ({}));
  const action = String(body.action || "").trim().toLowerCase();
  const origin = new URL(request.url).origin;
  const ctx = { env, source: "web_ui", origin, autoPublishConfirmed: Boolean(body.confirmed) };

  if (action === "create_video") {
    const res = await executeBrainTool(
      "create_or_edit_video",
      {
        job_type: "create",
        topic: String(body.topic || "").trim(),
        niche: String(body.niche || "breaking_news").trim(),
        channel_id: body.channel_id ? Number(body.channel_id) : undefined,
        runner_preference: ["local", "auto", "github"].includes(String(body.runner_preference || "").trim().toLowerCase())
          ? String(body.runner_preference).trim().toLowerCase()
          : "local",
      },
      ctx
    );
    return jsonResp(res, res.ok ? 200 : 400);
  }

  if (action === "request_edit") {
    const res = await executeBrainTool(
      "create_or_edit_video",
      {
        job_type: "edit_episode",
        topic: String(body.topic || "Episode Revision").trim(),
        niche: String(body.niche || "breaking_news").trim(),
        target_job_id: String(body.target_job_id || "").trim(),
        edit_instructions: String(body.edit_instructions || "").trim(),
        runner_preference: ["local", "auto", "github"].includes(String(body.runner_preference || "").trim().toLowerCase())
          ? String(body.runner_preference).trim().toLowerCase()
          : "local",
      },
      ctx
    );
    return jsonResp(res, res.ok ? 200 : 400);
  }

  if (action === "queue_top_trend") {
    const res = await executeBrainTool("queue_top_trend", { niche: String(body.niche || "all") }, ctx);
    return jsonResp(res, res.ok ? 200 : 400);
  }

  if (action === "cancel_job") {
    const qid = Number(body.queue_id || 0);
    if (!qid) return jsonResp({ ok: false, error: "queue_id required" }, 400);
    const r = await sbRest(env, `episode_queue?id=eq.${qid}`, { method: "PATCH", body: { status: "rejected", error_log: "Cancelled from Web UI" } });
    return jsonResp({ ok: r.ok, error: r.error });
  }

  if (action === "retry_job" || action === "retry") {
    const qid = Number(body.queue_id || 0);
    if (!qid) return jsonResp({ ok: false, error: "queue_id required" }, 400);
    const curRes = await sbRest(env, `episode_queue?id=eq.${qid}&select=id,job_type,target_job_id,runner_preference,runner_used,topic,niche&limit=1`);
    const cur = curRes.ok && Array.isArray(curRes.data) && curRes.data[0] ? curRes.data[0] : null;
    if (!cur) return jsonResp({ ok: false, error: `Queue #${qid} not found.` }, 404);

    const reqPref = String(body.runner_preference || "").trim().toLowerCase();
    // STRICT: default to 'local' on retry; NEVER silently switch to 'github' or dispatch GH Actions.
    const nextPref = ["local", "auto", "github"].includes(reqPref) ? reqPref : "local";
    const patch = {
      status: "pending",
      runner_preference: nextPref,
      retry_count: 0,
      claimed_by: null,
      claimed_at: null,
      heartbeat_at: null,
      error_log: null,
    };

    let convertedToCreate = false;
    if (String(cur.job_type || "").toLowerCase() === "edit_episode") {
      const targetId = String(cur.target_job_id || "").trim();
      let parentIsLocal = false;
      if (targetId && !/^ed_(?:gh|surg)_/i.test(targetId)) {
        const pRes = await sbRest(env, `episode_queue?job_id=eq.${encodeURIComponent(targetId)}&select=id,job_id,runner_used&limit=1`);
        const pRow = pRes.ok && Array.isArray(pRes.data) && pRes.data[0] ? pRes.data[0] : null;
        parentIsLocal = Boolean(pRow && String(pRow.runner_used || "").toLowerCase() === "antigravity_local");
      }
      if (!parentIsLocal) {
        patch.job_type = "create";
        patch.target_job_id = null;
        convertedToCreate = true;
      }
    }

    const r = await sbRest(env, `episode_queue?id=eq.${qid}`, { method: "PATCH", body: patch });
    return jsonResp({
      ok: r.ok,
      queue_id: qid,
      runner_preference: nextPref,
      converted_to_create: convertedToCreate,
      error: r.error,
    });
  }

  if (action === "switch_runner") {
    const qid = Number(body.queue_id || 0);
    const pref = String(body.runner_preference || "").trim().toLowerCase();
    if (!qid) return jsonResp({ ok: false, error: "queue_id required" }, 400);
    if (!["local", "auto", "github"].includes(pref)) {
      return jsonResp({ ok: false, error: "runner_preference must be one of: local, auto, github" }, 400);
    }
    const rowRes = await sbRest(env, `episode_queue?id=eq.${qid}&select=id,topic,niche,status&limit=1`);
    const row = rowRes.ok && Array.isArray(rowRes.data) && rowRes.data[0] ? rowRes.data[0] : null;
    if (!row) return jsonResp({ ok: false, error: `Queue #${qid} not found.` }, 404);
    const patch = { runner_preference: pref };
    const r = await sbRest(env, `episode_queue?id=eq.${qid}`, { method: "PATCH", body: patch });
    if (!r.ok) return jsonResp({ ok: false, error: r.error }, 500);

    let ghDispatched = false;
    let ghDispatchError = "";
    const shouldDispatch = pref === "github" && body.dispatch !== false && String(row.status || "") === "pending";
    if (shouldDispatch) {
      const gh = getGhConfig(env);
      if (!gh.configured) {
        ghDispatchError = "GITHUB_PAT missing in Cloudflare Pages env.";
      } else {
        const d = await ghFetch(env, `/repos/${gh.repo}/actions/workflows/hybrid_shorts_autopilot.yml/dispatches`, {
          method: "POST",
          body: {
            ref: "main",
            inputs: {
              topic: String(row.topic || "").slice(0, 200),
              niche: String(row.niche || "breaking_news"),
              force_run: true,
              queue_id: String(qid),
            },
          },
        });
        ghDispatched = Boolean(d.ok);
        if (!d.ok) ghDispatchError = d.error || "dispatch_failed";
      }
    }
    return jsonResp({
      ok: true,
      queue_id: qid,
      runner_preference: pref,
      gh_dispatched: ghDispatched,
      gh_dispatch_error: ghDispatchError,
    });
  }

  if (action === "inspect_link") {
    const rawUrl = String(body.url || "").trim();
    const ytRe = /^https?:\/\/(?:www\.|m\.)?(?:youtube\.com\/(?:watch\?[^\s]*v=|shorts\/)|youtu\.be\/)[A-Za-z0-9_-]{6,}[^\s]*$/i;
    const igRe = /^https?:\/\/(?:www\.|m\.)?instagram\.com\/(?:reel|p)\/[A-Za-z0-9_-]+[^\s]*$/i;
    const cleanUrl = rawUrl.replace(/[),.;!?]+$/, "");
    if (!cleanUrl || (!ytRe.test(cleanUrl) && !igRe.test(cleanUrl))) {
      return jsonResp({ ok: false, error: "Enter a valid YouTube or Instagram video/reel URL." }, 400);
    }
    const gh = getGhConfig(env);
    if (!gh.configured) return jsonResp({ ok: false, error: "GITHUB_PAT missing in Cloudflare Pages env." }, 400);
    const d = await ghFetch(env, `/repos/${gh.repo}/actions/workflows/watchlist_and_link_scan.yml/dispatches`, {
      method: "POST",
      body: {
        ref: "main",
        inputs: {
          mode: "inspect_link",
          inspect_url: cleanUrl.slice(0, 400),
        },
      },
    });
    return jsonResp(
      {
        ok: d.ok,
        url: cleanUrl,
        workflow: "watchlist_and_link_scan.yml",
        message: d.ok ? "Link scan dispatched! Check Telegram in ~30-60s." : d.error,
        error: d.error,
      },
      d.ok ? 200 : 502
    );
  }

  if (action === "approve_or_schedule") {
    const res = await executeBrainTool(
      "approve_schedule_or_reject",
      { queue_id: Number(body.queue_id || 0), action: String(body.sub_action || "approve"), scheduled_for: body.scheduled_for || "" },
      ctx
    );
    return jsonResp(res, res.ok ? 200 : 400);
  }

  if (action === "toggle_setting") {
    const res = await executeBrainTool("toggle_setting", { key: body.key, value: String(body.value) }, ctx);
    return jsonResp(res, res.ok ? 200 : (res.confirm_required ? 409 : 400));
  }

  if (action === "add_design_note") {
    const res = await executeBrainTool("add_design_preference", { note: String(body.note || "") }, ctx);
    return jsonResp(res, res.ok ? 200 : 400);
  }

  if (action === "remove_design_note") {
    const idx = Number(body.index ?? -1);
    const sRes = await sbRest(env, "system_settings?key=eq.custom_design_notes&select=value_json&limit=1");
    const list = sRes.ok && Array.isArray(sRes.data?.[0]?.value_json) ? [...sRes.data[0].value_json] : [];
    if (idx < 0 || idx >= list.length) return jsonResp({ ok: false, error: "Invalid index" }, 400);
    list.splice(idx, 1);
    const u = await sbRest(env, "system_settings?on_conflict=key", {
      method: "POST",
      prefer: "resolution=merge-duplicates",
      body: { key: "custom_design_notes", value_json: list, updated_at: new Date().toISOString() },
    });
    return jsonResp({ ok: u.ok, custom_design_notes: list, error: u.error });
  }

  if (action === "update_seo") {
    const qid = Number(body.queue_id || 0);
    if (!qid || !body.seo_json) return jsonResp({ ok: false, error: "queue_id and seo_json required" }, 400);
    const r = await sbRest(env, `episode_queue?id=eq.${qid}`, { method: "PATCH", body: { seo_json: body.seo_json } });
    return jsonResp({ ok: r.ok, error: r.error });
  }

  if (action === "update_channel_flags") {
    const cid = Number(body.channel_id || 0);
    if (!cid) return jsonResp({ ok: false, error: "channel_id required" }, 400);
    const patch = { updated_at: new Date().toISOString() };
    if (typeof body.auto_publish === "boolean") patch.auto_publish = body.auto_publish;
    if (typeof body.auto_reply_comments === "boolean") patch.auto_reply_comments = body.auto_reply_comments;
    const r = await sbRest(env, `channels?id=eq.${cid}`, { method: "PATCH", body: patch });
    return jsonResp({ ok: r.ok, error: r.error });
  }

  if (action === "disconnect_channel") {
    const cid = Number(body.channel_id || 0);
    if (!cid) return jsonResp({ ok: false, error: "channel_id required" }, 400);
    const r = await sbRest(env, `channels?id=eq.${cid}`, { method: "DELETE" });
    return jsonResp({ ok: r.ok, error: r.error });
  }

  if (action === "sync_now") {
    const gh = getGhConfig(env);
    if (!gh.configured) return jsonResp({ ok: false, error: "GITHUB_PAT missing in Cloudflare Pages env." }, 400);
    const d = await ghFetch(env, `/repos/${gh.repo}/actions/workflows/social_sync_and_publish.yml/dispatches`, {
      method: "POST",
      body: { ref: "main", inputs: { mode: String(body.mode || "all") } },
    });
    return jsonResp({ ok: d.ok, message: d.ok ? "Social sync dispatched!" : d.error, error: d.error }, d.ok ? 200 : 502);
  }

  if (action === "run_digest") {
    const gh = getGhConfig(env);
    if (!gh.configured) return jsonResp({ ok: false, error: "GITHUB_PAT missing in Cloudflare Pages env." }, 400);
    const d = await ghFetch(env, `/repos/${gh.repo}/actions/workflows/hybrid_shorts_autopilot.yml/dispatches`, {
      method: "POST",
      body: { ref: "main", inputs: { topic: "", niche: "breaking_news", force_run: false, queue_id: "" } },
    });
    return jsonResp({ ok: d.ok, message: d.ok ? "Morning Digest dispatched! Check Telegram in ~15-30s." : d.error, error: d.error }, d.ok ? 200 : 502);
  }

  if (action === "run_vault") {
    const gh = getGhConfig(env);
    if (!gh.configured) return jsonResp({ ok: false, error: "GITHUB_PAT missing in Cloudflare Pages env." }, 400);
    const d = await ghFetch(env, `/repos/${gh.repo}/actions/workflows/vault_curator_autopilot.yml/dispatches`, {
      method: "POST",
      body: { ref: "main", inputs: { max_packs: "1", niche: String(body.niche || "").trim() } },
    });
    return jsonResp({ ok: d.ok, message: d.ok ? "Vault Curator dispatched!" : d.error, error: d.error }, d.ok ? 200 : 502);
  }

  return jsonResp({ ok: false, error: `Unknown control action: ${action}` }, 400);
}
