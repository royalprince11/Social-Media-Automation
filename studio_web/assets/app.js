(() => {
  "use strict";

  const state = {
    tab: "mission",
    vaultTab: "awaiting_approval",
    analyticsPlat: "all",
    pollPaused: false,
    pollTimer: null,
    data: null,
  };

  const TITLES = {
    mission: ["Mission Control", "Live Supabase queue & pipeline feed"],
    chat: ["AI Brain Chat", "Shared memory with Telegram webhook"],
    channels: ["Channels & Connect", "YouTube & Instagram OAuth + quota"],
    vault: ["Vault, Policy & Scheduler", "Compliance gates, SEO & approvals"],
    watchlist: ["Creator Watchlist", "Hourly YouTube RSS & official IG Business Discovery"],
    analytics: ["Analytics & Ranking", "Real synced channel performance"],
    comments: ["Comments & Sentiment", "Audience breakdown & draft replies"],
    settings: ["Settings", "Design notes, niches & recent logs"],
  };

  const $ = (id) => document.getElementById(id);
  const esc = (s) =>
    String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

  function toast(msg) {
    const el = $("toast");
    el.textContent = msg;
    el.classList.remove("hidden");
    clearTimeout(toast._t);
    toast._t = setTimeout(() => el.classList.add("hidden"), 3600);
  }

  async function api(path, opts = {}) {
    const res = await fetch(path, {
      credentials: "same-origin",
      headers: { "Content-Type": "application/json", ...(opts.headers || {}) },
      ...opts,
      body: opts.body && typeof opts.body !== "string" ? JSON.stringify(opts.body) : opts.body,
    });
    if (res.status === 401 && path !== "/api/auth") {
      showAuthGate();
      throw new Error("auth_required");
    }
    const data = await res.json().catch(() => ({ ok: false, error: `HTTP ${res.status}` }));
    return { status: res.status, data };
  }

  function showAuthGate() {
    stopPolling();
    $("appShell").classList.add("hidden");
    $("authGate").classList.remove("hidden");
  }

  function showApp() {
    $("authGate").classList.add("hidden");
    $("appShell").classList.remove("hidden");
    startPolling();
  }

  function setTab(tab) {
    if (!TITLES[tab]) tab = "mission";
    state.tab = tab;
    document.querySelectorAll(".tab-view").forEach((el) => el.classList.toggle("active", el.id === `tab-${tab}`));
    document.querySelectorAll("#sideNav button, #mobileNav button").forEach((b) => b.classList.toggle("active", b.dataset.tab === tab));
    $("pageTitle").textContent = TITLES[tab][0];
    $("pageSub").textContent = TITLES[tab][1];
    if (tab === "watchlist") loadWatchlist();
    if (tab === "analytics") loadAnalytics();
    if (tab === "comments") loadComments();
  }

  function elapsedStr(iso) {
    if (!iso) return "0m";
    const ms = Math.max(0, Date.now() - Date.parse(iso));
    const s = Math.floor(ms / 1000);
    return s < 60 ? `${s}s` : `${Math.floor(s / 60)}m ${s % 60}s`;
  }

  // ---------------------------------------------------------------------------
  // Renderers (100% live Supabase data — zero mocks)
  // ---------------------------------------------------------------------------
  function renderAll(d) {
    state.data = d;
    $("schemaBanner").classList.toggle("hidden", !d.missing_schema);
    $("sidebarTime").textContent = d.time_ist || "Live";

    const q = d.queue || [];
    const chs = d.channels || [];
    const awaitingCount = q.filter((x) => x.status === "awaiting_approval").length;
    const pendingCount = q.filter((x) => x.status === "pending").length;
    $("navQueueBadge").textContent = String(pendingCount);
    $("navChBadge").textContent = String(chs.length);
    $("navVaultBadge").textContent = String(awaitingCount);

    renderMission(d);
    renderChatHistory(d.chat_history || []);
    renderChannels(d);
    renderVault(q);
    renderSettings(d);
    populateDropdowns(d);
  }

  function populateDropdowns(d) {
    const niches = d.niches || [];
    const cvN = $("cvNiche");
    if (cvN && cvN.options.length !== niches.length) {
      cvN.innerHTML = niches.map((n) => `<option value="${esc(n)}">${esc(n.replace(/_/g, " "))}</option>`).join("");
    }
    const wlN = $("wlNiche");
    if (wlN && wlN.options.length !== niches.length + 1) {
      wlN.innerHTML =
        `<option value="">Auto-detect</option>` +
        niches.map((n) => `<option value="${esc(n)}">${esc(n.replace(/_/g, " "))}</option>`).join("");
    }
    const chs = d.channels || [];
    const cvC = $("cvChannel");
    if (cvC) {
      const prev = cvC.value;
      cvC.innerHTML =
        `<option value="">All Connected</option>` +
        chs.map((c) => `<option value="${esc(c.id)}">${esc(c.platform.toUpperCase())} · ${esc(c.account_name)}</option>`).join("");
      cvC.value = prev;
    }
    const cfC = $("cfChannel");
    if (cfC) {
      const prev = cfC.value;
      cfC.innerHTML =
        `<option value="">All Channels</option>` +
        chs.map((c) => `<option value="${esc(c.id)}">${esc(c.platform.toUpperCase())} · ${esc(c.account_name)}</option>`).join("");
      cfC.value = prev;
    }
  }

  function renderMission(d) {
    const s = d.settings || {};
    const paused = Boolean(s.automation_paused);
    const btn = $("automationToggle");
    btn.textContent = paused ? "PAUSED" : "ON";
    btn.classList.toggle("paused", paused);
    $("automationDesc").textContent = paused ? "All new claims & cron runs stopped" : "Local v15 + GH fallback active";

    document.querySelectorAll("#approvalModeSeg button").forEach((b) => b.classList.toggle("active", b.dataset.mode === s.approval_mode));

    const active = d.active_job;
    const badge = $("activeRunnerBadge");
    if (active) {
      const isLocal = active.status === "claimed_local";
      badge.className = `pill ${isLocal ? "pill-green" : "pill-violet"}`;
      badge.textContent = isLocal ? "LOCAL v15" : "GH FALLBACK";
      const jobEvs = (d.events || []).filter((e) => Number(e.queue_id) === Number(active.id));
      const pct = jobEvs[0] ? Number(jobEvs[0].progress_pct || 0) : 5;
      const stage = jobEvs[0] ? `${jobEvs[0].stage}: ${jobEvs[0].message}` : "Starting worker…";
      $("activeJobBox").className = "stack";
      $("activeJobBox").innerHTML = `
        <div class="row-gap" style="justify-content:space-between">
          <strong>#${esc(active.id)} ${esc(active.topic)}</strong>
          <span class="muted sm">Elapsed ${esc(elapsedStr(active.claimed_at))}</span>
        </div>
        <div class="progress-track"><div class="progress-fill" style="width:${pct}%"></div></div>
        <div class="muted sm">${esc(pct)}% — ${esc(stage)}</div>
      `;
    } else {
      badge.className = "pill pill-muted";
      badge.textContent = "Idle";
      $("activeJobBox").className = "empty-state";
      $("activeJobBox").textContent = "No active job running right now.";
    }

    const evs = (d.events || []).slice(0, 10);
    $("eventsFeed").innerHTML = evs.length
      ? evs
          .map(
            (e) =>
              `<div class="event-row"><span><strong>#${esc(e.queue_id || "-")}</strong> <span class="pill pill-blue">${esc(e.stage)}</span> ${esc(e.message)}</span><span class="muted">${esc(e.progress_pct)}%</span></div>`
          )
          .join("")
      : `<div class="muted sm" style="margin-top:8px">No pipeline events recorded yet.</div>`;

    const q = d.queue || [];
    $("queueSummary").textContent = `${q.length} recent job(s)`;
    $("fifoQueueList").innerHTML = q.length
      ? q
          .slice(0, 14)
          .map((j) => {
            const pCls = j.status === "failed" || j.status === "rejected" ? "pill-red" : j.status === "published" || j.status === "approved" ? "pill-green" : j.status.startsWith("claimed") ? "pill-violet" : "pill-amber";
            const runTag = j.runner_used ? (j.runner_used === "antigravity_local" ? "LOCAL v15" : "GH FALLBACK") : j.runner_preference;
            return `
              <div class="item-row">
                <div style="min-width:200px;flex:1">
                  <div class="item-title">#${esc(j.id)} ${esc(j.topic)}</div>
                  <div class="muted sm">${esc(j.job_type)} · ${esc(j.niche)} · runner: ${esc(runTag)}${j.compliance_status ? ` · policy: ${esc(j.compliance_status)}` : ""}</div>
                </div>
                <div class="row-gap">
                  <span class="pill ${pCls}">${esc(j.status)}</span>
                  ${j.status === "pending" ? `<button class="btn btn-danger btn-sm" data-qact="cancel" data-qid="${esc(j.id)}">Cancel</button>` : ""}
                  ${j.status === "failed" || j.status === "rejected" ? `<button class="btn btn-ghost btn-sm" data-qact="retry" data-qid="${esc(j.id)}">Retry</button>` : ""}
                </div>
              </div>`;
          })
          .join("")
      : `<div class="empty-state">Queue is empty. Create a video or queue top trend above.</div>`;
  }

  function renderChatHistory(rows) {
    const box = $("chatMessages");
    if (!rows.length) {
      box.innerHTML = `<div class="empty-state">No chat history yet. Say "Status batao" or "ISRO trend queue karo"!</div>`;
      return;
    }
    box.innerHTML = rows
      .map(
        (m) => `<div class="bubble ${esc(m.role)}">${esc(m.content)}<small>${esc(m.source)} · ${esc(m.role)}</small></div>`
      )
      .join("");
    box.scrollTop = box.scrollHeight;
  }

  function renderChannels(d) {
    const s = d.settings || {};
    const used = Number(s.yt_daily_quota_used || 0);
    const pct = Math.min(100, Math.round((used / 10000) * 100));
    $("ytQuotaLabel").textContent = `${used.toLocaleString()} / 10,000 units`;
    $("ytQuotaBar").style.width = `${pct}%`;

    const chs = d.channels || [];
    const renderPlat = (plat, elId, oauthOk) => {
      const list = chs.filter((c) => c.platform === plat);
      if (!list.length) {
        $(elId).innerHTML = `<div class="empty-state">No ${esc(plat)} account connected yet.${oauthOk ? "" : " Add OAuth keys in Cloudflare Pages env first."}</div>`;
        return;
      }
      $(elId).innerHTML = list
        .map((c) => {
          const exp = c.token_expires_at ? new Date(c.token_expires_at).toLocaleDateString() : "Auto-refresh";
          const auditBadge = plat === "youtube" && !c.is_verified_app ? `<span class="pill pill-amber">Private-only until Google audit</span>` : "";
          return `
            <div class="item-row" style="flex-direction:column;align-items:stretch">
              <div class="row-gap" style="justify-content:space-between">
                <div>
                  <div class="item-title">${esc(c.account_name)}</div>
                  <div class="muted sm">Connected · Token expiry: ${esc(exp)}</div>
                </div>
                <div class="row-gap">
                  <span class="pill pill-green">Connected</span>
                  ${auditBadge}
                </div>
              </div>
              <div class="row-gap" style="justify-content:space-between;margin-top:8px">
                <label class="row-gap sm"><input type="checkbox" style="width:auto" data-chflag="auto_publish" data-chid="${esc(c.id)}" ${c.auto_publish ? "checked" : ""} /> Auto Publish</label>
                <label class="row-gap sm"><input type="checkbox" style="width:auto" data-chflag="auto_reply_comments" data-chid="${esc(c.id)}" ${c.auto_reply_comments ? "checked" : ""} /> Auto Reply</label>
                <div class="row-gap">
                  <button class="btn btn-ghost btn-sm" data-oauth="${esc(plat)}">Reconnect</button>
                  <button class="btn btn-danger btn-sm" data-disconnect="${esc(c.id)}">Disconnect</button>
                </div>
              </div>
            </div>`;
        })
        .join("");
    };
    renderPlat("youtube", "ytChannelsList", d.yt_oauth_configured);
    renderPlat("instagram", "igChannelsList", d.meta_oauth_configured);
  }

  function renderVault(queue) {
    const t = state.vaultTab;
    const rows = queue.filter((j) => {
      if (t === "awaiting_approval") return j.status === "awaiting_approval";
      if (t === "scheduled") return j.status === "scheduled" || j.status === "approved";
      if (t === "published") return j.status === "published" || j.status === "completed";
      return j.status === "failed" || j.status === "rejected";
    });
    if (!rows.length) {
      $("vaultCards").innerHTML = `<div class="empty-state">No videos in "${esc(t.replace(/_/g, " "))}".</div>`;
      return;
    }
    $("vaultCards").innerHTML = rows
      .map((j) => {
        const comp = j.compliance_json || {};
        const cs = String(j.compliance_status || comp.status || "PENDING").toUpperCase();
        const cCls = cs === "PASS" ? "pill-green" : cs === "BLOCK" ? "pill-red" : "pill-amber";
        const flags = Array.isArray(comp.flags) ? comp.flags : [];
        const seo = j.seo_json || {};
        const coverHtml = j.cover_frame_url
          ? `<img class="cover-box" src="${esc(j.cover_frame_url)}" alt="Cover" loading="lazy" />`
          : `<div class="cover-box">No cover frame uploaded yet</div>`;
        return `
          <div class="vault-card glass">
            ${coverHtml}
            <div class="vault-body">
              <div class="row-gap" style="justify-content:space-between">
                <span class="pill pill-blue">${esc(j.niche)}</span>
                <span class="pill ${cCls}">Policy: ${esc(cs)}${comp.score != null ? ` (${esc(comp.score)})` : ""}</span>
              </div>
              <div class="item-title">#${esc(j.id)} ${esc(j.topic)}</div>
              <div class="muted sm">${j.duration_sec ? `${esc(j.duration_sec)}s` : "-"} · ${j.mp4_size_mb ? `${esc(j.mp4_size_mb)} MB` : "-"} · ${esc(j.status)}</div>

              <details>
                <summary>Compliance Flags (${flags.length})</summary>
                <div class="stack" style="margin-top:6px">
                  ${flags.length ? flags.map((f) => `<div class="sm"><strong>[${esc(f.severity || f.gate)}]</strong> ${esc(f.message || f)}</div>`).join("") : `<div class="muted sm">Zero flags.</div>`}
                </div>
              </details>

              <details>
                <summary>SEO Metadata (editable)</summary>
                <div class="stack" style="margin-top:8px">
                  <input id="seoTitle-${esc(j.id)}" value="${esc(seo.yt_title || j.topic)}" placeholder="YouTube Title" />
                  <textarea id="seoDesc-${esc(j.id)}" placeholder="Description & sources">${esc(seo.description || "")}</textarea>
                  <input id="seoTags-${esc(j.id)}" value="${esc((seo.yt_hashtags || []).join(" "))}" placeholder="#Shorts #India" />
                  <button class="btn btn-ghost btn-sm" data-saveseo="${esc(j.id)}">Save SEO</button>
                </div>
              </details>

              <details>
                <summary>Sources &amp; Error Notes</summary>
                <div class="muted sm" style="margin-top:6px;white-space:pre-wrap">${esc(j.error_log || seo.description || "Sources logged in job bundle.")}</div>
              </details>

              <div class="row-gap">
                <button class="btn btn-ok btn-sm" data-vact="approve" data-qid="${esc(j.id)}">Approve &amp; Publish</button>
                <button class="btn btn-danger btn-sm" data-vact="reject" data-qid="${esc(j.id)}">Reject</button>
              </div>
              <div class="row-gap">
                <input id="schedAt-${esc(j.id)}" type="datetime-local" style="flex:1;padding:7px" />
                <button class="btn btn-ghost btn-sm" data-vact="schedule" data-qid="${esc(j.id)}">Schedule</button>
              </div>
              <div class="row-gap">
                <input id="editNote-${esc(j.id)}" type="text" placeholder="Edit instructions (e.g., enlarge Beat 3 title)" style="flex:1;padding:7px" />
                <button class="btn btn-ghost btn-sm" data-vact="edit" data-qid="${esc(j.id)}" data-target="${esc(j.job_id || "")}" data-topic="${esc(j.topic)}" data-niche="${esc(j.niche)}">Request Edit</button>
              </div>
            </div>
          </div>`;
      })
      .join("");
  }

  function renderSettings(d) {
    const notes = (d.settings && d.settings.custom_design_notes) || [];
    $("designNotesList").innerHTML = notes.length
      ? notes
          .map(
            (n, i) => `
              <div class="item-row">
                <div class="sm">${esc(typeof n === "string" ? n : n.note)}</div>
                <button class="btn btn-danger btn-sm" data-delnote="${i}">Remove</button>
              </div>`
          )
          .join("")
      : `<div class="empty-state">No custom design notes yet.</div>`;

    $("activeNichesChips").innerHTML = (d.niches || []).map((n) => `<span class="chip">${esc(n)}</span>`).join("");

    const bad = (d.queue || []).filter((j) => j.error_log || j.compliance_status === "BLOCK" || j.compliance_status === "WARN");
    $("errorLogsList").innerHTML = bad.length
      ? bad
          .slice(0, 10)
          .map((j) => `<div class="item-row"><div class="sm"><strong>#${esc(j.id)} ${esc(j.topic)}</strong><br><span class="muted">${esc(j.error_log || `Compliance: ${j.compliance_status}`)}</span></div></div>`)
          .join("")
      : `<div class="empty-state">No compliance warnings or errors logged.</div>`;
  }

  function fmtShortTime(iso) {
    if (!iso) return "Never";
    const ts = Date.parse(iso);
    if (!Number.isFinite(ts)) return String(iso);
    return new Date(ts).toLocaleString();
  }

  async function loadWatchlist() {
    const { data } = await api("/api/watchlist");
    const list = Array.isArray(data?.creators) ? data.creators : [];
    const igConn = Boolean(data?.ig_connected);
    const badge = $("wlIgStateBadge");
    if (badge) {
      badge.className = `pill ${igConn ? "pill-green" : "pill-amber"}`;
      badge.textContent = igConn ? "IG Business Connected" : "IG Waiting for OAuth";
    }
    const navB = $("navWatchBadge");
    if (navB) navB.textContent = String(list.length);
    const cntL = $("wlCountLabel");
    if (cntL) cntL.textContent = `${list.length} creator(s)`;
    const box = $("watchlistList");
    if (!box) return;
    if (!list.length) {
      box.innerHTML = `<div class="empty-state">No creators tracked yet. Add a YouTube handle (e.g. @FactTechz) or Instagram username above.</div>`;
      return;
    }
    box.innerHTML = list
      .map((c) => {
        const isYt = c.platform === "youtube";
        const isActive = c.status === "active";
        return `
          <div class="item-row wl-row">
            <div style="min-width:220px;flex:1">
              <div class="row-gap" style="margin-bottom:4px">
                <span class="pill ${isYt ? "pill-red" : "pill-violet"}">${isYt ? "YouTube" : "Instagram"}</span>
                <strong>${esc(c.handle)}</strong>
                <span class="pill ${isActive ? "pill-green" : "pill-amber"}">${isActive ? "Active" : "Waiting for IG"}</span>
                ${c.niche ? `<span class="pill pill-blue">${esc(c.niche.replace(/_/g, " "))}</span>` : ""}
              </div>
              <div class="muted sm">
                ${c.name && c.name !== c.handle ? `${esc(c.name)} · ` : ""}Last checked: ${esc(fmtShortTime(c.last_checked_at))}
              </div>
              <div class="muted sm" style="margin-top:2px">
                Last spotted: ${esc(c.last_video_title || "None yet")}
              </div>
            </div>
            <div class="row-gap">
              <label class="row-gap sm" style="cursor:pointer">
                <input type="checkbox" style="width:auto" data-wlauto="${esc(c.id)}" ${c.auto_queue !== false ? "checked" : ""} />
                <span>Auto-Queue</span>
              </label>
              <button class="btn btn-danger btn-sm" data-wldel="${esc(c.id)}">Remove</button>
            </div>
          </div>`;
      })
      .join("");
  }

  async function loadControl() {
    const { data } = await api("/api/control");
    if (data?.ok) renderAll(data);
    else if (data && !data.supabase_configured) {
      $("schemaBanner").classList.remove("hidden");
      $("schemaBanner").textContent = data.error || "Supabase not configured.";
    }
  }

  async function loadAnalytics() {
    const { data } = await api(`/api/analytics?platform=${encodeURIComponent(state.analyticsPlat)}`);
    const t = data?.totals || {};
    $("kpiViews").textContent = Number(t.views || 0).toLocaleString();
    $("kpiLikes").textContent = Number(t.likes || 0).toLocaleString();
    $("kpiComments").textContent = Number(t.comments || 0).toLocaleString();
    $("kpiEng").textContent = `${Number(t.avg_engagement_rate || 0)}%`;
    const vids = data?.videos || [];
    $("rankingBoard").innerHTML = vids.length
      ? vids
          .map(
            (v) => `
              <div class="item-row">
                <div class="row-gap" style="flex:1;min-width:220px">
                  <div class="rank-badge">#${esc(v.rank_position || "-")}</div>
                  <div>
                    <div class="item-title">${esc(v.title || v.platform_video_id)}</div>
                    <div class="muted sm">${esc(v.platform.toUpperCase())} · ${Number(v.views || 0).toLocaleString()} views · ${Number(v.likes || 0).toLocaleString()} likes · ${Number(v.comments_count || 0)} comments · ${esc(v.engagement_rate || 0)}% eng</div>
                  </div>
                </div>
                ${v.url ? `<a class="btn btn-ghost btn-sm" href="${esc(v.url)}" target="_blank" rel="noopener">Open ↗</a>` : ""}
              </div>`
          )
          .join("")
      : `<div class="empty-state">No published videos synced yet. Connect YouTube/Instagram and press Sync Now.</div>`;
  }

  async function loadComments() {
    const q = new URLSearchParams({
      channel_id: $("cfChannel").value,
      video_id: $("cfVideo").value.trim(),
      sentiment: $("cfSentiment").value,
      status: $("cfStatus").value,
    });
    const { data } = await api(`/api/comments?${q.toString()}`);
    const b = data?.breakdown || {};
    const tot = Number(b.total || 0);
    $("cmtTotalLabel").textContent = `${tot} comments (${b.replied || 0} replied, ${b.unreplied || 0} unreplied)`;
    $("navCmtBadge").textContent = String(b.unreplied || 0);

    const pct = (k) => (tot ? Math.round(((b[k] || 0) / tot) * 100) : 0);
    $("sentimentBar").innerHTML = tot
      ? `<div class="seg-pos" style="width:${pct("positive")}%"></div><div class="seg-q" style="width:${pct("question")}%"></div><div class="seg-neg" style="width:${pct("negative")}%"></div><div class="seg-neu" style="width:${pct("neutral")}%"></div><div class="seg-spam" style="width:${pct("spam")}%"></div>`
      : "";
    $("sentimentLegend").innerHTML = ["positive", "question", "negative", "neutral", "spam"]
      .map((k) => `<span>${esc(k)}: <strong>${b[k] || 0}</strong> (${pct(k)}%)</span>`)
      .join("");

    const cmts = data?.comments || [];
    $("commentsList").innerHTML = cmts.length
      ? cmts
          .map((c) => {
            const sCls = c.sentiment === "positive" ? "pill-green" : c.sentiment === "negative" ? "pill-red" : c.sentiment === "question" ? "pill-blue" : c.sentiment === "spam" ? "pill-violet" : "pill-muted";
            return `
              <div class="card glass">
                <div class="row-gap" style="justify-content:space-between;margin-bottom:6px">
                  <div><strong>${esc(c.author_name || "Viewer")}</strong> <span class="muted sm">· video ${esc(c.platform_video_id)}</span></div>
                  <div class="row-gap">
                    <span class="pill ${sCls}">${esc(c.sentiment)}</span>
                    <span class="pill ${c.reply_status === "replied" ? "pill-green" : "pill-amber"}">${esc(c.reply_status)}</span>
                  </div>
                </div>
                <div style="margin-bottom:10px;font-size:13.5px">${esc(c.comment_text)}</div>
                ${
                  c.reply_status !== "replied" && c.reply_status !== "ignored"
                    ? `<textarea id="cmtReply-${esc(c.id)}">${esc(c.ai_draft_reply || "")}</textarea>
                       <div class="row-gap" style="margin-top:8px">
                         <button class="btn btn-primary btn-sm" data-cmtact="send_reply" data-cmtid="${esc(c.id)}">Send Reply</button>
                         <button class="btn btn-ghost btn-sm" data-cmtact="ignore" data-cmtid="${esc(c.id)}">Ignore</button>
                       </div>`
                    : `<div class="muted sm">${c.ai_draft_reply ? `Reply: "${esc(c.ai_draft_reply)}"` : "Ignored"}</div>`
                }
              </div>`;
          })
          .join("")
      : `<div class="empty-state">No comments synced yet matching these filters.</div>`;
  }

  function startPolling() {
    stopPolling();
    state.pollTimer = setInterval(() => {
      if (!state.pollPaused && state.tab === "mission") loadControl().catch(() => {});
    }, 9000);
  }
  function stopPolling() {
    if (state.pollTimer) clearInterval(state.pollTimer);
    state.pollTimer = null;
  }

  // ---------------------------------------------------------------------------
  // Event Wiring
  // ---------------------------------------------------------------------------
  document.addEventListener("click", async (e) => {
    const tabBtn = e.target.closest("#sideNav button[data-tab], #mobileNav button[data-tab]");
    if (tabBtn) return setTab(tabBtn.dataset.tab);

    const vBtn = e.target.closest("#vaultFilterSeg button");
    if (vBtn) {
      state.vaultTab = vBtn.dataset.vtab;
      document.querySelectorAll("#vaultFilterSeg button").forEach((b) => b.classList.toggle("active", b === vBtn));
      return renderVault(state.data?.queue || []);
    }

    const aBtn = e.target.closest("#analyticsPlatSeg button");
    if (aBtn) {
      state.analyticsPlat = aBtn.dataset.plat;
      document.querySelectorAll("#analyticsPlatSeg button").forEach((b) => b.classList.toggle("active", b === aBtn));
      return loadAnalytics();
    }

    const modeBtn = e.target.closest("#approvalModeSeg button");
    if (modeBtn) {
      const mode = modeBtn.dataset.mode;
      let confirmed = false;
      if (mode === "auto_publish") {
        if (!confirm("Switch to AUTO PUBLISH? Future passing videos will publish publicly without waiting for your tap.")) return;
        confirmed = true;
      }
      const { data } = await api("/api/control", { method: "POST", body: { action: "toggle_setting", key: "approval_mode", value: mode, confirmed } });
      toast(data.summary || data.error || "Updated");
      return loadControl();
    }

    const chip = e.target.closest("#chatChips button[data-msg]");
    if (chip) {
      $("chatInput").value = chip.dataset.msg;
      $("chatForm").requestSubmit();
      return;
    }

    const oauthBtn = e.target.closest("[data-oauth]");
    if (oauthBtn) {
      const plat = oauthBtn.dataset.oauth;
      const { data } = await api(`/api/oauth/${plat}`, { method: "POST", body: { niche: "universal" } });
      if (data.ok && data.auth_url) location.href = data.auth_url;
      else toast(data.error || "OAuth setup required.");
      return;
    }

    const discBtn = e.target.closest("[data-disconnect]");
    if (discBtn) {
      if (!confirm("Disconnect this channel?")) return;
      await api("/api/control", { method: "POST", body: { action: "disconnect_channel", channel_id: Number(discBtn.dataset.disconnect) } });
      toast("Channel disconnected.");
      return loadControl();
    }

    const qBtn = e.target.closest("[data-qact]");
    if (qBtn) {
      const act = qBtn.dataset.qact === "cancel" ? "cancel_job" : "retry_job";
      await api("/api/control", { method: "POST", body: { action: act, queue_id: Number(qBtn.dataset.qid) } });
      toast(act === "cancel_job" ? "Job cancelled." : "Job re-queued.");
      return loadControl();
    }

    const seoBtn = e.target.closest("[data-saveseo]");
    if (seoBtn) {
      const qid = seoBtn.dataset.saveseo;
      const orig = (state.data?.queue || []).find((x) => String(x.id) === String(qid))?.seo_json || {};
      const seo_json = {
        ...orig,
        yt_title: $(`seoTitle-${qid}`).value.trim(),
        description: $(`seoDesc-${qid}`).value.trim(),
        yt_hashtags: $(`seoTags-${qid}`).value.trim().split(/\s+/).filter(Boolean),
      };
      const { data } = await api("/api/control", { method: "POST", body: { action: "update_seo", queue_id: Number(qid), seo_json } });
      toast(data.ok ? "SEO metadata saved." : data.error);
      return loadControl();
    }

    const vAct = e.target.closest("[data-vact]");
    if (vAct) {
      const qid = Number(vAct.dataset.qid);
      const act = vAct.dataset.vact;
      if (act === "edit") {
        const note = $(`editNote-${qid}`).value.trim();
        if (!note) return toast("Enter edit instructions first.");
        const { data } = await api("/api/control", {
          method: "POST",
          body: { action: "request_edit", target_job_id: vAct.dataset.target, topic: vAct.dataset.topic, niche: vAct.dataset.niche, edit_instructions: note },
        });
        toast(data.summary || data.error || "Edit job queued!");
      } else {
        const scheduled_for = act === "schedule" && $(`schedAt-${qid}`).value ? new Date($(`schedAt-${qid}`).value).toISOString() : "";
        const { data } = await api("/api/control", { method: "POST", body: { action: "approve_or_schedule", queue_id: qid, sub_action: act, scheduled_for } });
        toast(data.summary || data.error || "Updated!");
      }
      return loadControl();
    }

    const cmtBtn = e.target.closest("[data-cmtact]");
    if (cmtBtn) {
      const cid = Number(cmtBtn.dataset.cmtid);
      const act = cmtBtn.dataset.cmtact;
      const reply_text = act === "send_reply" ? $(`cmtReply-${cid}`).value.trim() : "";
      const { data } = await api("/api/comments", { method: "POST", body: { action: act, comment_id: cid, reply_text } });
      toast(data.message || data.error || "Updated.");
      return loadComments();
    }

    const delNote = e.target.closest("[data-delnote]");
    if (delNote) {
      await api("/api/control", { method: "POST", body: { action: "remove_design_note", index: Number(delNote.dataset.delnote) } });
      toast("Note removed.");
      return loadControl();
    }

    const wlDel = e.target.closest("[data-wldel]");
    if (wlDel) {
      if (!confirm("Remove this creator from the Watchlist?")) return;
      const { data } = await api(`/api/watchlist?id=${encodeURIComponent(wlDel.dataset.wldel)}`, { method: "DELETE" });
      toast(data.ok ? "Creator removed." : (data.error || "Remove failed."));
      return loadWatchlist();
    }
  });

  document.addEventListener("change", async (e) => {
    const chCb = e.target.closest("[data-chflag]");
    if (chCb) {
      const body = { action: "update_channel_flags", channel_id: Number(chCb.dataset.chid) };
      body[chCb.dataset.chflag] = chCb.checked;
      const { data } = await api("/api/control", { method: "POST", body });
      toast(data.ok ? "Channel setting saved." : data.error);
    }

    const wlAuto = e.target.closest("[data-wlauto]");
    if (wlAuto) {
      const { data } = await api("/api/watchlist", {
        method: "PATCH",
        body: { id: wlAuto.dataset.wlauto, auto_queue: wlAuto.checked },
      });
      toast(data.ok ? `Auto-Queue ${wlAuto.checked ? "enabled" : "disabled"}.` : (data.error || "Update failed."));
    }
  });

  $("loginForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    $("loginError").classList.add("hidden");
    const res = await fetch("/api/auth", {
      method: "POST",
      credentials: "same-origin",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ password: $("loginPassword").value }),
    });
    const d = await res.json().catch(() => ({}));
    if (res.ok && d.ok) {
      $("loginPassword").value = "";
      showApp();
      await loadControl();
    } else {
      $("loginError").textContent = d.error || "Invalid password.";
      $("loginError").classList.remove("hidden");
    }
  });

  $("logoutBtn").addEventListener("click", async () => {
    await fetch("/api/auth", { method: "DELETE", credentials: "same-origin" });
    showAuthGate();
  });

  $("pausePollBtn").addEventListener("click", () => {
    state.pollPaused = !state.pollPaused;
    $("pausePollBtn").textContent = state.pollPaused ? "▶ Resume Live Poll" : "⏸ Pause Live Poll";
  });

  $("refreshBtn").addEventListener("click", () => {
    loadControl();
    if (state.tab === "watchlist") loadWatchlist();
    if (state.tab === "analytics") loadAnalytics();
    if (state.tab === "comments") loadComments();
  });

  const wlForm = $("watchlistAddForm");
  if (wlForm) {
    wlForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      const handle = $("wlHandle").value.trim();
      if (!handle) return;
      const { data } = await api("/api/watchlist", {
        method: "POST",
        body: {
          platform: $("wlPlatform").value,
          handle,
          niche: $("wlNiche").value,
          auto_queue: $("wlAutoQueue").checked,
        },
      });
      if (data.ok) {
        $("wlHandle").value = "";
        toast(`Added ${data.creator?.handle || handle} (${data.creator?.status || "active"}).`);
        loadWatchlist();
      } else {
        toast(data.error || "Could not add creator.");
      }
    });
  }

  $("automationToggle").addEventListener("click", async () => {
    const cur = Boolean(state.data?.settings?.automation_paused);
    const { data } = await api("/api/control", { method: "POST", body: { action: "toggle_setting", key: "automation_paused", value: !cur } });
    toast(data.summary || data.error || "Updated.");
    loadControl();
  });

  $("createVideoForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const { data } = await api("/api/control", {
      method: "POST",
      body: {
        action: "create_video",
        topic: $("cvTopic").value.trim(),
        niche: $("cvNiche").value,
        channel_id: $("cvChannel").value || null,
        runner_preference: $("cvRunner").value,
      },
    });
    if (data.ok) {
      $("cvTopic").value = "";
      toast(data.summary || "Video job queued!");
      loadControl();
    } else toast(data.error || "Failed to queue.");
  });

  $("queueTrendBtn").addEventListener("click", async () => {
    const { data } = await api("/api/control", { method: "POST", body: { action: "queue_top_trend", niche: $("cvNiche").value || "all" } });
    toast(data.summary || data.error || "Trend processed.");
    loadControl();
  });

  $("chatForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const msg = $("chatInput").value.trim();
    if (!msg) return;
    $("chatInput").value = "";
    const box = $("chatMessages");
    box.insertAdjacentHTML("beforeend", `<div class="bubble user">${esc(msg)}<small>web_ui · user</small></div>`);
    box.scrollTop = box.scrollHeight;
    const { data } = await api("/api/chat", { method: "POST", body: { message: msg } });
    box.insertAdjacentHTML("beforeend", `<div class="bubble assistant">${esc(data.reply || data.error || "Error")}<small>${esc(data.provider || "brain")}</small></div>`);
    box.scrollTop = box.scrollHeight;
    if (data.tool_used) loadControl();
  });

  $("syncAnalyticsBtn").addEventListener("click", async () => {
    const { data } = await api("/api/analytics", { method: "POST" });
    toast(data.message || data.error || "Sync triggered.");
  });

  $("cfApplyBtn").addEventListener("click", loadComments);

  $("designNoteForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const note = $("designNoteInput").value.trim();
    if (!note) return;
    const { data } = await api("/api/control", { method: "POST", body: { action: "add_design_note", note } });
    if (data.ok) {
      $("designNoteInput").value = "";
      toast("Design note saved.");
      loadControl();
    } else toast(data.error || "Save failed.");
  });

  // Boot: handle #channels?connected=youtube|instagram redirect banner & check session
  (async function boot() {
    if (location.hash.startsWith("#channels")) {
      const m = location.hash.match(/connected=(youtube|instagram)/i);
      if (m) {
        $("oauthToast").textContent = `${m[1].toUpperCase()} connected successfully!`;
        $("oauthToast").classList.remove("hidden");
      }
      setTab("channels");
    }
    const res = await fetch("/api/auth", { credentials: "same-origin" });
    const d = await res.json().catch(() => ({}));
    if (d.authenticated) {
      showApp();
      await loadControl();
      loadWatchlist().catch(() => {});
    } else {
      showAuthGate();
    }
  })();
})();
