(() => {
  "use strict";

  const state = {
    tab: "mission",
    overviewStatusFilter: "all",
    queueStatusFilter: "all",
    queueRunnerFilter: "all",
    queueSort: "newest",
    queueSearch: "",
    selectedDayKey: "",
    openJobId: null,
    vaultTab: "awaiting_approval",
    analyticsPlat: "all",
    pollPaused: false,
    pollTimer: null,
    data: null,
    watchlist: [],
    comments: [],
    globalQuery: "",
  };

  const TITLES = {
    mission: "Overview",
    queue: "Episode Queue",
    chat: "AI Commander",
    watchlist: "Creator Watchlist",
    vault: "Vault & Approvals",
    comments: "Comments & Sentiment",
    analytics: "Analytics & Ranking",
    channels: "Channels & Quota",
    settings: "Settings & Logs",
  };

  const STATUS_FILTERS = [
    { key: "all", label: "All" },
    { key: "active", label: "Active" },
    { key: "pending", label: "Pending" },
    { key: "awaiting_approval", label: "Awaiting" },
    { key: "scheduled", label: "Scheduled" },
    { key: "published", label: "Published" },
    { key: "failed", label: "Failed" },
  ];

  const SUN_SVG = '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M6.34 17.66l-1.41 1.41M19.07 4.93l-1.41 1.41"/></svg>';
  const MOON_SVG = '<svg viewBox="0 0 24 24"><path d="M21 12.79A9 9 0 1 1 11.21 3a7 7 0 0 0 9.79 9.79z"/></svg>';

  const $ = (id) => document.getElementById(id);
  const esc = (s) =>
    String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

  // ---------------------------------------------------------------------------
  // Notifications, Clipboard & Async Loading Feedback
  // ---------------------------------------------------------------------------
  function toast(msg, kind = "info") {
    const el = $("toast");
    if (!el) return;
    const tone = kind === "ok" || kind === "err" ? kind : "info";
    el.textContent = String(msg || "Done");
    el.className = `toast ${tone}`;
    clearTimeout(toast._t);
    toast._t = setTimeout(() => el.classList.add("hidden"), 3400);
  }

  async function copyText(str, okMsg = "Copied!") {
    const text = String(str ?? "");
    if (!text) return toast("Nothing to copy.", "info");
    try {
      if (navigator.clipboard && navigator.clipboard.writeText) {
        await navigator.clipboard.writeText(text);
        toast(okMsg, "ok");
        return;
      }
    } catch {}
    try {
      const ta = document.createElement("textarea");
      ta.value = text;
      ta.setAttribute("readonly", "");
      ta.style.position = "fixed";
      ta.style.top = "-9999px";
      document.body.appendChild(ta);
      ta.select();
      document.execCommand("copy");
      ta.remove();
      toast(okMsg, "ok");
    } catch {
      toast("Copy failed — select text manually.", "err");
    }
  }

  async function withBusy(btn, busyLabel, fn) {
    if (!btn) return fn();
    if (btn.disabled) return;
    const swapText = busyLabel != null && busyLabel !== "";
    const prevHtml = swapText ? btn.innerHTML : "";
    btn.disabled = true;
    if (swapText) btn.textContent = busyLabel;
    try {
      return await fn();
    } finally {
      btn.disabled = false;
      if (swapText && btn.isConnected) btn.innerHTML = prevHtml;
    }
  }

  // ---------------------------------------------------------------------------
  // Theme & Collapsible Sidebar Persistence
  // ---------------------------------------------------------------------------
  function normalizeTheme(raw) {
    return raw === "claret-frost" || raw === "broadsheet-paper" ? "broadsheet-paper" : "editorial-obsidian";
  }

  function applyTheme(theme) {
    const next = normalizeTheme(theme);
    document.documentElement.dataset.theme = next;
    try {
      localStorage.setItem("ne_theme", next);
    } catch {}
    document.querySelectorAll('[data-action="toggle-theme"]').forEach((btn) => {
      if (btn.closest(".more-sheet")) return;
      btn.innerHTML = next === "editorial-obsidian" ? SUN_SVG : MOON_SVG;
      const tip = next === "editorial-obsidian" ? "Switch to Broadsheet Paper (light)" : "Switch to Editorial Obsidian (dark)";
      btn.setAttribute("aria-label", tip);
      btn.setAttribute("title", tip);
    });
  }

  function applySidebarCollapsed(collapsed) {
    const shell = $("appShell");
    const btn = $("sidebarCollapseBtn");
    const isCol = Boolean(collapsed);
    if (shell) shell.classList.toggle("sidebar-collapsed", isCol);
    if (btn) {
      btn.setAttribute("aria-label", isCol ? "Expand sidebar" : "Collapse sidebar");
      btn.setAttribute("title", isCol ? "Expand sidebar" : "Collapse sidebar");
    }
    try {
      localStorage.setItem("ne_sidebar_collapsed", isCol ? "1" : "0");
    } catch {}
  }

  // ---------------------------------------------------------------------------
  // Date / Status Helpers (IST)
  // ---------------------------------------------------------------------------
  const IST_OFFSET_MS = 330 * 60000;

  function istDayKey(dt = new Date()) {
    const p = new Date(dt.getTime() + IST_OFFSET_MS);
    return `${p.getUTCFullYear()}-${String(p.getUTCMonth() + 1).padStart(2, "0")}-${String(p.getUTCDate()).padStart(2, "0")}`;
  }

  function fmtIst(iso, opts = {}) {
    if (!iso) return "—";
    const ts = Date.parse(iso);
    if (!Number.isFinite(ts)) return String(iso);
    return new Intl.DateTimeFormat("en-IN", {
      timeZone: "Asia/Kolkata",
      day: "2-digit",
      month: "short",
      hour: "2-digit",
      minute: "2-digit",
      hour12: true,
      ...opts,
    }).format(new Date(ts));
  }

  function elapsedStr(iso) {
    if (!iso) return "0s";
    const ms = Math.max(0, Date.now() - Date.parse(iso));
    const s = Math.floor(ms / 1000);
    if (s < 60) return `${s}s`;
    const m = Math.floor(s / 60);
    if (m < 60) return `${m}m ${s % 60}s`;
    return `${Math.floor(m / 60)}h ${m % 60}m`;
  }

  function ageStr(sec) {
    if (sec == null || !Number.isFinite(Number(sec))) return "—";
    const s = Math.max(0, Math.round(Number(sec)));
    if (s < 60) return `${s}s ago`;
    const m = Math.floor(s / 60);
    if (m < 60) return `${m}m ago`;
    return `${Math.floor(m / 60)}h ${m % 60}m ago`;
  }

  function matchesStatusGroup(status, group) {
    if (!group || group === "all") return true;
    const s = String(status || "");
    if (group === "active") return s === "claimed_local" || s === "claimed_gh";
    if (group === "pending") return s === "pending";
    if (group === "awaiting_approval") return s === "awaiting_approval";
    if (group === "scheduled") return s === "scheduled" || s === "approved";
    if (group === "published") return s === "published" || s === "completed";
    if (group === "failed") return s === "failed" || s === "rejected";
    return s === group;
  }

  function statusPillClass(status) {
    const s = String(status || "");
    if (s === "failed" || s === "rejected") return "pill-rose";
    if (s === "published" || s === "completed" || s === "approved") return "pill-green";
    if (s === "claimed_local" || s === "claimed_gh" || s === "scheduled") return "pill-sky";
    if (s === "awaiting_approval" || s === "pending") return "pill-amber";
    return "pill-muted";
  }

  function runnerLabel(j) {
    if (j.runner_used === "antigravity_local") return "Local v15";
    if (j.runner_used === "gh_fallback" || j.runner_used === "github_actions") return "GitHub 2D";
    if (j.runner_used) return String(j.runner_used);
    if (j.runner_preference === "local") return "Local v15";
    if (j.runner_preference === "github") return "GitHub 2D";
    return "Auto";
  }

  function runnerMatches(j, filterVal) {
    if (!filterVal || filterVal === "all") return true;
    const used = String(j.runner_used || "").toLowerCase();
    const pref = String(j.runner_preference || "auto").toLowerCase();
    if (filterVal === "local") return used.includes("local") || (!used && pref === "local");
    if (filterVal === "github") return used.includes("gh") || used.includes("github") || (!used && pref === "github");
    if (filterVal === "auto") return !used && pref === "auto";
    return true;
  }

  function safeExternalUrl(raw) {
    const s = String(raw || "").trim();
    if (/^https:\/\//i.test(s)) return s;
    return "";
  }

  function creatorProfileUrl(c) {
    const handle = String(c.handle || "").trim();
    if (/^https?:\/\//i.test(handle)) return safeExternalUrl(handle.replace(/^http:\/\//i, "https://"));
    const clean = handle.replace(/^@+/, "").replace(/[^a-zA-Z0-9._-]/g, "");
    if (c.platform === "youtube") {
      if (c.channel_id && /^UC[\w-]{10,}$/.test(String(c.channel_id))) {
        return `https://www.youtube.com/channel/${encodeURIComponent(c.channel_id)}`;
      }
      return clean ? `https://www.youtube.com/@${encodeURIComponent(clean)}` : "";
    }
    return clean ? `https://www.instagram.com/${encodeURIComponent(clean)}/` : "";
  }

  function countStatusGroups(queue) {
    const c = { all: 0, active: 0, pending: 0, awaiting_approval: 0, scheduled: 0, published: 0, failed: 0 };
    for (const j of queue || []) {
      c.all += 1;
      for (const f of STATUS_FILTERS) {
        if (f.key !== "all" && matchesStatusGroup(j.status, f.key)) c[f.key] += 1;
      }
    }
    return c;
  }

  function setBadgeCount(elId, count, tipId, baseLabel, suffix = "") {
    const el = $(elId);
    const n = Number(count) || 0;
    if (el) {
      el.textContent = String(n);
      el.classList.toggle("is-zero", n <= 0);
    }
    if (tipId && $(tipId)) {
      $(tipId).textContent = n > 0 ? `${baseLabel} · ${n}${suffix}` : baseLabel;
    }
  }

  // ---------------------------------------------------------------------------
  // API & Auth
  // ---------------------------------------------------------------------------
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
    closeOverlays();
    stopPolling();
    $("appShell").classList.add("hidden");
    $("authGate").classList.remove("hidden");
  }

  function showApp() {
    $("authGate").classList.add("hidden");
    $("appShell").classList.remove("hidden");
    startPolling();
  }

  // ---------------------------------------------------------------------------
  // Overlays (Episode Drawer, + New Video Modal, Worker Popover, More Sheet)
  // ---------------------------------------------------------------------------
  function closeOverlays() {
    ["jobDrawer", "newVideoModal", "workerPopover", "mobileMoreSheet", "overlayBackdrop"].forEach((id) => {
      const el = $(id);
      if (!el) return;
      el.classList.add("hidden");
      el.setAttribute("aria-hidden", "true");
    });
    const wpBtn = $("workerStatusPill");
    if (wpBtn) wpBtn.setAttribute("aria-expanded", "false");
    const moreBtn = $("mobileMoreBtn");
    if (moreBtn) moreBtn.setAttribute("aria-expanded", "false");
    state.openJobId = null;
  }

  function showBackdrop() {
    const bd = $("overlayBackdrop");
    if (bd) {
      bd.classList.remove("hidden");
      bd.setAttribute("aria-hidden", "false");
    }
  }

  function openNewVideoModal(mode = "create") {
    closeOverlays();
    const modal = $("newVideoModal");
    if (!modal) return;
    if (state.data) populateDropdowns(state.data);
    setModalMode(mode);
    modal.classList.remove("hidden");
    modal.setAttribute("aria-hidden", "false");
    showBackdrop();
    if (mode === "create") {
      setTimeout(() => $("mvTopic")?.focus(), 40);
    }
  }

  function setModalMode(mode) {
    const isLink = mode === "link";
    document.querySelectorAll("#modalModeSeg button").forEach((b) => b.classList.toggle("active", b.dataset.modalTab === (isLink ? "link" : "create")));
    $("modalCreateForm")?.classList.toggle("hidden", isLink);
    $("modalLinkPane")?.classList.toggle("hidden", !isLink);
  }

  function toggleWorkerPopover() {
    const pop = $("workerPopover");
    const btn = $("workerStatusPill");
    if (!pop || !btn) return;
    const isClosed = pop.classList.contains("hidden");
    closeOverlays();
    if (isClosed) {
      if (state.data) renderWorkerPopover(state.data);
      pop.classList.remove("hidden");
      pop.setAttribute("aria-hidden", "false");
      btn.setAttribute("aria-expanded", "true");
      showBackdrop();
    }
  }

  function toggleMoreSheet() {
    const sheet = $("mobileMoreSheet");
    const btn = $("mobileMoreBtn");
    if (!sheet || !btn) return;
    const isClosed = sheet.classList.contains("hidden");
    closeOverlays();
    if (isClosed) {
      sheet.classList.remove("hidden");
      sheet.setAttribute("aria-hidden", "false");
      btn.setAttribute("aria-expanded", "true");
      showBackdrop();
    }
  }

  function openJobDrawer(queueId) {
    const id = Number(queueId);
    const job = (state.data?.queue || []).find((x) => Number(x.id) === id);
    if (!job) {
      toast(`Job #${id} not found in current queue snapshot.`, "info");
      return;
    }
    const alreadyOpen = state.openJobId === id && !$("jobDrawer").classList.contains("hidden");
    if (!alreadyOpen) closeOverlays();
    state.openJobId = id;
    renderJobDrawer(job);
    const drawer = $("jobDrawer");
    drawer.classList.remove("hidden");
    drawer.setAttribute("aria-hidden", "false");
    showBackdrop();
  }

  function buildCopyBox(label, text, copyBtnLabel = "Copy") {
    const val = String(text || "").trim();
    if (!val) return "";
    return `
      <div class="copy-box">
        <div class="copy-box-head">
          <span class="muted xs mono">${esc(label)}</span>
          <button type="button" class="btn btn-ghost btn-xs" data-action="copy-text" data-copy="${esc(val)}">${esc(copyBtnLabel)}</button>
        </div>
        <pre>${esc(val)}</pre>
      </div>`;
  }

  function renderJobDrawer(j) {
    const metaTop = $("drawerMetaTop");
    const titleEl = $("drawerTitle");
    const bodyEl = $("drawerBody");
    const footEl = $("drawerFoot");
    if (!metaTop || !titleEl || !bodyEl || !footEl) return;

    const pCls = statusPillClass(j.status);
    metaTop.innerHTML =
      `<span class="q-id">#${esc(j.id)}</span>` +
      `<span class="pill ${pCls}">${esc(j.status)}</span>` +
      `<span class="pill pill-muted">${esc(j.job_type || "create")}</span>` +
      `<span class="pill pill-muted">${esc(String(j.niche || "").replace(/_/g, " "))}</span>`;
    titleEl.textContent = j.topic || `Episode #${j.id}`;

    const seo = j.seo_json && typeof j.seo_json === "object" ? j.seo_json : {};
    const comp = j.compliance_json && typeof j.compliance_json === "object" ? j.compliance_json : {};
    const jobEvs = (state.data?.events || []).filter((e) => Number(e.queue_id) === Number(j.id));

    const ytTitle = String(seo.yt_title || "").trim();
    const ytDesc = String(seo.yt_description || seo.description || "").trim();
    const igTags = Array.isArray(seo.ig_hashtags) ? seo.ig_hashtags : Array.isArray(seo.yt_hashtags) ? seo.yt_hashtags : [];
    const igCaption = String(seo.ig_caption || seo.caption || "").trim() || (ytTitle && igTags.length ? `${ytTitle}\n\n${igTags.join(" ")}` : "");
    const firstComment = String(seo.first_comment || seo.pinned_comment || "").trim();

    const parts = [];
    if (j.cover_frame_url) {
      parts.push(`<img class="cover-box" style="border-radius:10px" src="${esc(j.cover_frame_url)}" alt="Cover preview" loading="lazy" />`);
    }

    parts.push(`
      <div class="meta-grid">
        <div class="meta-cell"><small>Runner</small><strong>${esc(runnerLabel(j))}</strong></div>
        <div class="meta-cell"><small>Policy Gate</small><strong>${esc(String(j.compliance_status || comp.status || "PENDING").toUpperCase())}${comp.score != null ? ` (${esc(comp.score)})` : ""}</strong></div>
        <div class="meta-cell"><small>Created (IST)</small><strong>${esc(fmtIst(j.created_at))}</strong></div>
        <div class="meta-cell"><small>Scheduled (IST)</small><strong>${esc(j.scheduled_for ? fmtIst(j.scheduled_for) : "—")}</strong></div>
        <div class="meta-cell"><small>Duration / Size</small><strong>${esc(j.duration_sec ? `${j.duration_sec}s` : "—")} / ${esc(j.mp4_size_mb ? `${j.mp4_size_mb} MB` : "—")}</strong></div>
        <div class="meta-cell"><small>Retries / Source</small><strong>${esc(j.retry_count ?? 0)} · ${esc(j.source || "—")}</strong></div>
      </div>`);

    if (j.error_log) {
      parts.push(`<div class="err-box"><strong>Error / Note:</strong> ${esc(j.error_log)}</div>`);
    }
    if (j.edit_instructions) {
      parts.push(buildCopyBox("EDIT INSTRUCTIONS", j.edit_instructions));
    }

    const seoBoxes = [
      buildCopyBox("YOUTUBE TITLE", ytTitle),
      buildCopyBox("YOUTUBE DESCRIPTION", ytDesc),
      buildCopyBox("INSTAGRAM CAPTION", igCaption),
      buildCopyBox("FIRST COMMENT PROMPT", firstComment),
    ].filter(Boolean);
    if (seoBoxes.length) {
      parts.push(`<div class="stack" style="gap:8px"><h3 style="margin:0;font-size:12px;color:var(--muted);text-transform:uppercase;letter-spacing:0.06em">Publishing Copy</h3>${seoBoxes.join("")}</div>`);
    }

    if (j.status === "pending") {
      const ghCmd = `job #${j.id} ko github pe switch karo`;
      const locCmd = `job #${j.id} ko local pe switch karo`;
      parts.push(`
        <div class="copy-box">
          <div class="copy-box-head">
            <span class="muted xs mono">SWITCH RUNNER (VIA TELEGRAM / AI COMMANDER)</span>
          </div>
          <div class="muted xs">Direct runner switching runs through Telegram / AI Commander tools:</div>
          <div class="row-gap" style="margin-top:4px">
            <button type="button" class="btn btn-ghost btn-xs" data-action="copy-text" data-copy="${esc(ghCmd)}">Copy GH Command</button>
            <button type="button" class="btn btn-ghost btn-xs" data-action="copy-text" data-copy="${esc(locCmd)}">Copy Local Command</button>
          </div>
        </div>`);
    }

    parts.push(`
      <div class="stack" style="gap:6px">
        <h3 style="margin:0;font-size:12px;color:var(--muted);text-transform:uppercase;letter-spacing:0.06em">Job Events (${jobEvs.length})</h3>
        ${
          jobEvs.length
            ? jobEvs
                .map(
                  (e) => `
                  <div class="item-row" style="padding:8px 10px;align-items:flex-start">
                    <div style="min-width:0;flex:1">
                      <div class="row-gap" style="gap:6px"><span class="pill pill-sky">${esc(e.stage)}</span><span class="muted xs mono">${esc(fmtIst(e.created_at))}</span></div>
                      <div class="sm" style="margin-top:4px;color:var(--text-2);word-break:break-word">${esc(e.message)}</div>
                    </div>
                    <span class="mono xs muted">${esc(e.progress_pct ?? 0)}%</span>
                  </div>`
                )
                .join("")
            : `<div class="muted sm">No pipeline events recorded for #${esc(j.id)} yet.</div>`
        }
      </div>`);

    bodyEl.innerHTML = parts.join("");

    const btns = [];
    if (j.status === "awaiting_approval") {
      btns.push(`<button type="button" class="btn btn-ok btn-sm" data-vact="approve" data-qid="${esc(j.id)}">Approve &amp; Auto-Post</button>`);
      btns.push(`<button type="button" class="btn btn-primary btn-sm" data-vact="post_now" data-qid="${esc(j.id)}">Post Now</button>`);
      btns.push(`<button type="button" class="btn btn-danger btn-sm" data-vact="reject" data-qid="${esc(j.id)}">Reject</button>`);
    } else if (j.status === "scheduled" || j.status === "approved") {
      btns.push(`<button type="button" class="btn btn-primary btn-sm" data-vact="post_now" data-qid="${esc(j.id)}">Post Now</button>`);
      btns.push(`<button type="button" class="btn btn-danger btn-sm" data-qact="cancel" data-qid="${esc(j.id)}">Cancel</button>`);
    } else if (j.status === "pending" || j.status === "claimed_local" || j.status === "claimed_gh") {
      btns.push(`<button type="button" class="btn btn-danger btn-sm" data-qact="cancel" data-qid="${esc(j.id)}">Cancel Job</button>`);
    } else if (j.status === "failed" || j.status === "rejected") {
      btns.push(`<button type="button" class="btn btn-primary btn-sm" data-qact="retry" data-qid="${esc(j.id)}">Retry Job</button>`);
    }
    if (["awaiting_approval", "scheduled", "approved", "published", "completed", "failed", "rejected"].includes(j.status)) {
      const vt =
        j.status === "awaiting_approval"
          ? "awaiting_approval"
          : j.status === "scheduled" || j.status === "approved"
            ? "scheduled"
            : j.status === "published" || j.status === "completed"
              ? "published"
              : "failed";
      btns.push(`<button type="button" class="btn btn-ghost btn-sm" data-jump-vault="${esc(vt)}">Open in Vault</button>`);
    }
    footEl.innerHTML = btns.length ? btns.join("") : `<span class="muted sm">No actions available for status "${esc(j.status)}".</span>`;
  }

  // ---------------------------------------------------------------------------
  // Navigation
  // ---------------------------------------------------------------------------
  function setTab(tab) {
    if (!TITLES[tab]) tab = "mission";
    state.tab = tab;
    closeOverlays();
    document.querySelectorAll(".tab-view").forEach((el) => el.classList.toggle("active", el.id === `tab-${tab}`));
    document.querySelectorAll("#sideNav button[data-tab], #mobileNav button[data-tab]").forEach((b) => {
      b.classList.toggle("active", b.dataset.tab === tab);
    });
    const pt = $("pageTitle");
    if (pt) pt.textContent = TITLES[tab];
    if (tab === "queue" && state.data) renderQueueTab(state.data.queue || []);
    if (tab === "watchlist") loadWatchlist().catch(() => {});
    if (tab === "analytics") loadAnalytics().catch(() => {});
    if (tab === "comments") loadComments().catch(() => {});
  }

  // ---------------------------------------------------------------------------
  // Renderers (100% Live Data from `/api/control`)
  // ---------------------------------------------------------------------------
  function renderAll(d) {
    state.data = d;
    $("schemaBanner")?.classList.toggle("hidden", !d.missing_schema);
    if ($("sidebarTime")) $("sidebarTime").textContent = d.time_ist ? `${d.time_ist}` : "IST · Live";

    const q = d.queue || [];
    const chs = d.channels || [];
    const counts = countStatusGroups(q);

    setBadgeCount("navQueueBadge", counts.pending, "tipQueue", "Queue", " pending");
    setBadgeCount("navVaultBadge", counts.awaiting_approval, "tipVault", "Vault", " awaiting");
    setBadgeCount("navChBadge", chs.length, "tipCh", "Channels");

    renderWorkerStatus(d);
    if (!$("workerPopover")?.classList.contains("hidden")) renderWorkerPopover(d);
    renderMission(d, counts);
    renderQueueTab(q);
    renderChatHistory(d.chat_history || []);
    renderChannels(d);
    renderVault(q);
    renderSettings(d);
    populateDropdowns(d);

    if (state.openJobId != null && !$("jobDrawer")?.classList.contains("hidden")) {
      const fresh = q.find((x) => Number(x.id) === Number(state.openJobId));
      if (fresh) renderJobDrawer(fresh);
    }
  }

  function renderWorkerStatus(d) {
    const pill = $("workerStatusPill");
    const txt = $("workerStatusText");
    if (!pill || !txt) return;
    pill.classList.remove("online", "cloud");
    const lw = d.local_worker || {};
    const active = d.active_job;
    if (active && active.status === "claimed_local") {
      pill.classList.add("online");
      txt.textContent = `Local #${active.id}`;
      return;
    }
    if (active && active.status === "claimed_gh") {
      pill.classList.add("cloud");
      txt.textContent = `Cloud #${active.id}`;
      return;
    }
    if (lw.online) {
      pill.classList.add("online");
      txt.textContent = "Worker Online";
      return;
    }
    txt.textContent = lw.reason === "antigravity_not_ready" ? "AG Not Ready" : "Worker Offline";
  }

  function renderWorkerPopover(d) {
    const box = $("workerPopoverContent");
    if (!box) return;
    const lw = d.local_worker || {};
    const active = d.active_job;
    const statusTone = lw.online ? "pill-green" : lw.reason === "antigravity_not_ready" ? "pill-amber" : "pill-rose";
    const statusText = lw.online ? "Online" : lw.reason === "stale_heartbeat" ? "Stale Heartbeat" : lw.reason === "antigravity_not_ready" ? "Antigravity Not Ready" : "Offline";
    box.innerHTML = `
      <div class="row-gap" style="justify-content:space-between">
        <span class="muted sm">Heartbeat</span>
        <span class="pill ${statusTone}">${esc(statusText)}</span>
      </div>
      <div class="meta-grid">
        <div class="meta-cell"><small>Last Seen</small><strong>${esc(ageStr(lw.age_sec))}</strong></div>
        <div class="meta-cell"><small>AG Ready</small><strong>${lw.antigravity_ready ? "Yes" : "No"}</strong></div>
        <div class="meta-cell"><small>Host</small><strong>${esc(lw.host || "—")}</strong></div>
        <div class="meta-cell"><small>Active Job</small><strong>${active ? `#${esc(active.id)}` : "None"}</strong></div>
      </div>
      ${lw.last_seen_at_utc ? `<div class="muted xs mono">UTC: ${esc(lw.last_seen_at_utc)}</div>` : `<div class="muted xs">No heartbeat written to <code>system_settings.local_worker_heartbeat</code> yet.</div>`}
    `;
  }

  function renderStatusPills(containerId, counts, activeKey) {
    const box = $(containerId);
    if (!box) return;
    box.innerHTML = STATUS_FILTERS.map((f) => {
      const cnt = counts[f.key] ?? 0;
      const isAct = activeKey === f.key;
      return `<button type="button" class="filter-pill${isAct ? " active" : ""}" data-filter-status="${esc(f.key)}">${esc(f.label)} <span class="cnt">${cnt}</span></button>`;
    }).join("");
  }

  function renderQueueRow(j) {
    const pCls = statusPillClass(j.status);
    const meta = [
      esc(runnerLabel(j)),
      esc(String(j.niche || "").replace(/_/g, " ")),
      j.compliance_status ? `policy: ${esc(j.compliance_status)}` : "",
      j.scheduled_for ? `sched ${esc(fmtIst(j.scheduled_for))}` : esc(fmtIst(j.created_at)),
    ].filter(Boolean);
    return `
      <div class="q-row" role="button" tabindex="0" data-open-job="${esc(j.id)}">
        <div class="q-row-main">
          <div class="q-row-title-line">
            <span class="q-id">#${esc(j.id)}</span>
            <span class="q-title">${esc(j.topic || "Untitled")}</span>
          </div>
          <div class="q-meta">${meta.map((m) => `<span>${m}</span>`).join("<span>·</span>")}</div>
        </div>
        <div class="q-actions">
          <span class="pill ${pCls}">${esc(j.status)}</span>
          ${j.status === "pending" ? `<button type="button" class="btn btn-danger btn-xs" data-qact="cancel" data-qid="${esc(j.id)}">Cancel</button>` : ""}
          ${j.status === "failed" || j.status === "rejected" ? `<button type="button" class="btn btn-ghost btn-xs" data-qact="retry" data-qid="${esc(j.id)}">Retry</button>` : ""}
        </div>
      </div>`;
  }

  function renderWeekStripAndAgenda(queue) {
    const strip = $("miniWeekStrip");
    const agenda = $("dayAgendaList");
    const lbl = $("selectedDayLabel");
    if (!strip || !agenda) return;

    const todayKey = istDayKey();
    if (!state.selectedDayKey) state.selectedDayKey = todayKey;

    const jobsByDay = new Map();
    for (const j of queue || []) {
      const ref = j.scheduled_for || j.created_at;
      if (!ref) continue;
      const dt = new Date(ref);
      if (!Number.isFinite(dt.getTime())) continue;
      const dk = istDayKey(dt);
      if (!jobsByDay.has(dk)) jobsByDay.set(dk, []);
      jobsByDay.get(dk).push(j);
    }

    const nowIst = new Date(Date.now() + IST_OFFSET_MS);
    const dayNames = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
    const html = [];
    for (let off = -3; off <= 3; off++) {
      const dtUtc = new Date(Date.UTC(nowIst.getUTCFullYear(), nowIst.getUTCMonth(), nowIst.getUTCDate() + off) - IST_OFFSET_MS);
      const p = new Date(dtUtc.getTime() + IST_OFFSET_MS);
      const dk = istDayKey(dtUtc);
      const isToday = dk === todayKey;
      const isSel = dk === state.selectedDayKey;
      const hasJob = jobsByDay.has(dk);
      html.push(
        `<button type="button" role="tab" aria-selected="${isSel}" class="day-btn${isToday ? " is-today" : ""}${isSel ? " selected" : ""}${hasJob ? " has-job" : ""}" data-day="${esc(dk)}">` +
          `<span>${dayNames[p.getUTCDay()]}</span>` +
          `<strong>${p.getUTCDate()}</strong>` +
          `<span class="day-dot"></span>` +
        `</button>`
      );
    }
    strip.innerHTML = html.join("");

    if (lbl) lbl.textContent = state.selectedDayKey === todayKey ? "Today · IST" : `${state.selectedDayKey} · IST`;
    const list = jobsByDay.get(state.selectedDayKey) || [];
    agenda.innerHTML = list.length
      ? list
          .slice(0, 6)
          .map(
            (j) => `
            <button type="button" class="agenda-item" data-open-job="${esc(j.id)}">
              <span class="truncate" style="min-width:0;flex:1"><strong class="mono" style="color:var(--amber-fg)">#${esc(j.id)}</strong> ${esc(j.topic)}</span>
              <span class="pill ${statusPillClass(j.status)}">${esc(j.status)}</span>
            </button>`
          )
          .join("")
      : `<div class="empty-state" style="padding:14px"><span>No episodes on ${esc(state.selectedDayKey)}.</span><button type="button" class="btn btn-ghost btn-xs" data-action="open-new-video">+ Schedule one</button></div>`;
  }

  function renderStageBars(counts) {
    const box = $("stageBreakdownBars");
    if (!box) return;
    const rows = [
      { key: "active", label: "Active", val: counts.active, color: "var(--sky)" },
      { key: "pending", label: "Pending", val: counts.pending, color: "var(--amber)" },
      { key: "awaiting_approval", label: "Awaiting", val: counts.awaiting_approval, color: "var(--amber)" },
      { key: "scheduled", label: "Scheduled", val: counts.scheduled, color: "var(--sky)" },
      { key: "published", label: "Published", val: counts.published, color: "var(--green)" },
      { key: "failed", label: "Failed", val: counts.failed, color: "var(--rose)" },
    ];
    const maxV = Math.max(1, ...rows.map((r) => r.val));
    box.innerHTML = rows
      .map((r) => {
        const pct = r.val > 0 ? Math.max(8, Math.round((r.val / maxV) * 100)) : 0;
        return `
          <button type="button" class="stage-bar-btn" data-action="jump-queue" data-filter-status="${esc(r.key)}">
            <span class="stage-bar-lbl">${esc(r.label)}</span>
            <span class="stage-bar-track"><span class="stage-bar-fill" style="display:block;width:${pct}%;background:${r.color}"></span></span>
            <span class="stage-bar-val">${r.val}</span>
          </button>`;
      })
      .join("");
  }

  function renderMission(d, counts) {
    const s = d.settings || {};
    const q = d.queue || [];
    const paused = Boolean(s.automation_paused);

    const autoBtn = $("automationToggle");
    if (autoBtn) {
      autoBtn.textContent = paused ? "PAUSED" : "ON";
      autoBtn.classList.toggle("paused", paused);
    }
    if ($("sideAutoLabel")) $("sideAutoLabel").textContent = paused ? "Automation: PAUSED" : "Automation: ON";
    if ($("automationDesc")) $("automationDesc").textContent = paused ? "All new claims & scheduled runs paused." : "Local v15 priority → GitHub 2D fallback active.";

    document.querySelectorAll("#approvalModeSeg button").forEach((b) => b.classList.toggle("active", b.dataset.mode === s.approval_mode));

    // KPI tiles
    const active = d.active_job;
    if ($("kpiActiveVal")) $("kpiActiveVal").textContent = String(counts.active);
    if ($("kpiActiveBadge")) {
      $("kpiActiveBadge").className = `pill ${active ? "pill-sky" : "pill-muted"}`;
      $("kpiActiveBadge").textContent = active ? (active.status === "claimed_local" ? "Local" : "Cloud") : "Idle";
    }
    if ($("kpiActiveFoot")) {
      $("kpiActiveFoot").textContent = active ? `#${active.id} running · ${elapsedStr(active.claimed_at)}` : "Click to inspect active jobs";
    }

    if ($("kpiPendingVal")) $("kpiPendingVal").textContent = String(counts.pending);
    if ($("kpiPendingFoot")) $("kpiPendingFoot").textContent = counts.pending > 0 ? "Waiting for next claim" : "Queue clear right now";

    if ($("kpiAwaitVal")) $("kpiAwaitVal").textContent = String(counts.awaiting_approval);
    $("kpiAwaitingTile")?.classList.toggle("is-alert", counts.awaiting_approval > 0);
    if ($("kpiAwaitBadge")) {
      $("kpiAwaitBadge").className = `pill ${counts.awaiting_approval > 0 ? "pill-amber" : "pill-green"}`;
      $("kpiAwaitBadge").textContent = counts.awaiting_approval > 0 ? "Needs Tap" : "Clear";
    }
    if ($("kpiPubSubFoot")) $("kpiPubSubFoot").textContent = `${counts.published} published total`;

    const used = Number(s.yt_daily_quota_used || 0);
    const quotaPct = Math.min(100, Math.round((used / 10000) * 100));
    const capMode = s.daily_post_cap === "auto" ? "AUTO" : `CAP ${s.daily_post_cap || 1}`;
    if ($("kpiCapModeBadge")) $("kpiCapModeBadge").textContent = capMode;
    if ($("kpiQuotaVal")) $("kpiQuotaVal").textContent = used.toLocaleString();
    if ($("kpiQuotaBar")) {
      $("kpiQuotaBar").style.width = `${quotaPct}%`;
      $("kpiQuotaBar").className = `progress-fill${used >= 8200 ? " warn" : used > 0 ? " ok" : ""}`;
    }

    renderStatusPills("overviewStatusPills", counts, state.overviewStatusFilter);
    renderOverviewQueue(q);
    renderWeekStripAndAgenda(q);
    renderStageBars(counts);

    // Events feed (clickable -> Episode Inspector)
    const evs = (d.events || []).slice(0, 12);
    const feed = $("eventsFeed");
    if (feed) {
      feed.innerHTML = evs.length
        ? evs
            .map(
              (e) => `
              <button type="button" class="event-btn"${e.queue_id ? ` data-open-job="${esc(e.queue_id)}"` : " disabled"}>
                <span style="min-width:0;flex:1">
                  <strong class="mono" style="color:var(--amber-fg)">#${esc(e.queue_id || "-")}</strong>
                  <span class="pill pill-sky" style="margin:0 4px">${esc(e.stage)}</span>
                  <span style="color:var(--text-2)">${esc(e.message)}</span>
                </span>
                <span class="mono muted xs">${esc(e.progress_pct ?? 0)}%</span>
              </button>`
            )
            .join("")
        : `<div class="muted sm">No pipeline events recorded yet.</div>`;
    }
  }

  function renderOverviewQueue(queue) {
    const q = queue || [];
    const qry = state.globalQuery.trim().toLowerCase();
    const filtered = q.filter((j) => {
      if (!matchesStatusGroup(j.status, state.overviewStatusFilter)) return false;
      if (qry && !`${j.id} ${j.topic} ${j.niche} ${j.status} ${runnerLabel(j)}`.toLowerCase().includes(qry)) return false;
      return true;
    });
    const sum = $("queueSummary");
    if (sum) sum.textContent = filtered.length === q.length ? `${q.length} items` : `${filtered.length} / ${q.length}`;
    const box = $("fifoQueueList");
    if (!box) return;
    box.innerHTML = filtered.length
      ? filtered.slice(0, 12).map(renderQueueRow).join("")
      : `<div class="empty-state">${qry ? `No jobs match "${esc(state.globalQuery)}".` : "No jobs in this filter."}</div>`;
  }

  function renderQueueTab(queue) {
    const q = queue || [];
    const counts = countStatusGroups(q);
    renderStatusPills("queueStatusPills", counts, state.queueStatusFilter);
    const qry = (state.queueSearch || state.globalQuery).trim().toLowerCase();
    const filtered = q.filter((j) => {
      if (!matchesStatusGroup(j.status, state.queueStatusFilter)) return false;
      if (!runnerMatches(j, state.queueRunnerFilter)) return false;
      if (qry && !`${j.id} ${j.topic} ${j.niche} ${j.status} ${runnerLabel(j)}`.toLowerCase().includes(qry)) return false;
      return true;
    });
    filtered.sort((a, b) => {
      const ta = Date.parse(a.created_at || 0) || 0;
      const tb = Date.parse(b.created_at || 0) || 0;
      return state.queueSort === "oldest" ? ta - tb : tb - ta;
    });
    const sum = $("queueTabSummary");
    if (sum) sum.textContent = filtered.length === q.length ? `${q.length} jobs` : `${filtered.length} / ${q.length} jobs`;
    const box = $("fullQueueList");
    if (!box) return;
    box.innerHTML = filtered.length
      ? filtered.map(renderQueueRow).join("")
      : `<div class="empty-state"><span>No episodes match these filters.</span><button type="button" class="btn btn-ghost btn-xs" data-action="open-new-video">+ Create Episode</button></div>`;
  }

  function renderChatHistory(rows) {
    const box = $("chatMessages");
    if (!box) return;
    if (!rows.length) {
      box.innerHTML = `<div class="empty-state">No chat history yet. Say "Live status batao" or queue a topic!</div>`;
      return;
    }
    box.innerHTML = rows
      .map((m) => `<div class="bubble ${esc(m.role)}">${esc(m.content)}<small>${esc(m.source)} · ${esc(m.role)}</small></div>`)
      .join("");
    box.scrollTop = box.scrollHeight;
  }

  function renderChannels(d) {
    const s = d.settings || {};
    const used = Number(s.yt_daily_quota_used || 0);
    const pct = Math.min(100, Math.round((used / 10000) * 100));
    if ($("ytQuotaLabel")) $("ytQuotaLabel").textContent = `${used.toLocaleString()} / 10,000 units`;
    if ($("ytQuotaBar")) {
      $("ytQuotaBar").style.width = `${pct}%`;
      $("ytQuotaBar").className = `progress-fill${used >= 8200 ? " warn" : used > 0 ? " ok" : ""}`;
    }

    const chs = d.channels || [];
    const renderPlat = (plat, elId, oauthOk) => {
      const box = $(elId);
      if (!box) return;
      const list = chs.filter((c) => c.platform === plat);
      if (!list.length) {
        box.innerHTML = `<div class="empty-state">No ${esc(plat)} account connected yet.${oauthOk ? "" : " Add OAuth keys in Cloudflare Pages env first."}</div>`;
        return;
      }
      box.innerHTML = list
        .map((c) => {
          const exp = c.token_expires_at ? new Date(c.token_expires_at).toLocaleDateString() : "Auto-refresh";
          const auditBadge = plat === "youtube" && !c.is_verified_app ? `<span class="pill pill-amber">Private-only until audit</span>` : "";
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
                <label class="switch-label"><input type="checkbox" data-chflag="auto_publish" data-chid="${esc(c.id)}" ${c.auto_publish ? "checked" : ""} /> Auto Publish</label>
                <label class="switch-label"><input type="checkbox" data-chflag="auto_reply_comments" data-chid="${esc(c.id)}" ${c.auto_reply_comments ? "checked" : ""} /> Auto Reply</label>
                <div class="row-gap">
                  <button type="button" class="btn btn-ghost btn-sm" data-oauth="${esc(plat)}">Reconnect</button>
                  <button type="button" class="btn btn-danger btn-sm" data-disconnect="${esc(c.id)}">Disconnect</button>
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
    const box = $("vaultCards");
    if (!box) return;
    const t = state.vaultTab;
    const rows = (queue || []).filter((j) => matchesStatusGroup(j.status, t));
    if (!rows.length) {
      box.innerHTML = `<div class="empty-state" style="grid-column:1/-1">No videos in "${esc(t.replace(/_/g, " "))}".</div>`;
      return;
    }
    box.innerHTML = rows
      .map((j) => {
        const comp = j.compliance_json || {};
        const cs = String(j.compliance_status || comp.status || "PENDING").toUpperCase();
        const cCls = cs === "PASS" ? "pill-green" : cs === "BLOCK" ? "pill-rose" : "pill-amber";
        const flags = Array.isArray(comp.flags) ? comp.flags : [];
        const seo = j.seo_json || {};
        const coverHtml = j.cover_frame_url
          ? `<img class="cover-box" src="${esc(j.cover_frame_url)}" alt="Cover" loading="lazy" />`
          : `<div class="cover-box">No cover frame uploaded yet</div>`;
        return `
          <div class="vault-card">
            ${coverHtml}
            <div class="vault-body">
              <div class="row-gap" style="justify-content:space-between">
                <span class="pill pill-sky">${esc(String(j.niche || "").replace(/_/g, " "))}</span>
                <span class="pill ${cCls}">Policy: ${esc(cs)}${comp.score != null ? ` (${esc(comp.score)})` : ""}</span>
              </div>
              <div class="item-title" style="cursor:pointer" data-open-job="${esc(j.id)}">#${esc(j.id)} ${esc(j.topic)}</div>
              <div class="muted sm mono">${j.duration_sec ? `${esc(j.duration_sec)}s` : "—"} · ${j.mp4_size_mb ? `${esc(j.mp4_size_mb)} MB` : "—"} · ${esc(j.status)}</div>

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
                  <textarea id="seoDesc-${esc(j.id)}" placeholder="Description & sources">${esc(seo.description || seo.yt_description || "")}</textarea>
                  <input id="seoTags-${esc(j.id)}" value="${esc((seo.yt_hashtags || []).join(" "))}" placeholder="#Shorts #India" />
                  <button type="button" class="btn btn-ghost btn-sm" data-saveseo="${esc(j.id)}">Save SEO</button>
                </div>
              </details>

              <details>
                <summary>Sources &amp; Error Notes</summary>
                <div class="muted sm" style="margin-top:6px;white-space:pre-wrap">${esc(j.error_log || seo.description || "Sources logged in job bundle.")}</div>
              </details>

              <div class="row-gap">
                <button type="button" class="btn btn-ok btn-sm" data-vact="approve" data-qid="${esc(j.id)}">Approve &amp; Auto-Post</button>
                <button type="button" class="btn btn-primary btn-sm" data-vact="post_now" data-qid="${esc(j.id)}">Post Now</button>
                <button type="button" class="btn btn-danger btn-sm" data-vact="reject" data-qid="${esc(j.id)}">Reject</button>
              </div>
              <div class="row-gap">
                <input id="schedAt-${esc(j.id)}" type="datetime-local" style="flex:1;padding:6px 10px" />
                <button type="button" class="btn btn-ghost btn-sm" data-vact="schedule" data-qid="${esc(j.id)}">Schedule</button>
              </div>
              <div class="row-gap">
                <input id="editNote-${esc(j.id)}" type="text" placeholder="Edit instructions (e.g., enlarge Beat 3 title)" style="flex:1;padding:6px 10px" />
                <button type="button" class="btn btn-ghost btn-sm" data-vact="edit" data-qid="${esc(j.id)}" data-target="${esc(j.job_id || "")}" data-topic="${esc(j.topic)}" data-niche="${esc(j.niche)}">Request Edit</button>
              </div>
            </div>
          </div>`;
      })
      .join("");
  }

  function renderSettings(d) {
    const notes = (d.settings && d.settings.custom_design_notes) || [];
    if ($("designNotesList")) {
      $("designNotesList").innerHTML = notes.length
        ? notes
            .map(
              (n, i) => `
              <div class="item-row">
                <div class="sm" style="flex:1;min-width:160px">${esc(typeof n === "string" ? n : n.note)}</div>
                <button type="button" class="btn btn-danger btn-xs" data-delnote="${i}">Remove</button>
              </div>`
            )
            .join("")
        : `<div class="empty-state">No custom design notes yet.</div>`;
    }

    if ($("activeNichesChips")) {
      $("activeNichesChips").innerHTML = (d.niches || []).map((n) => `<span class="chip">${esc(n)}</span>`).join("");
    }

    const bad = (d.queue || []).filter((j) => j.error_log || j.compliance_status === "BLOCK" || j.compliance_status === "WARN");
    if ($("errorLogsList")) {
      $("errorLogsList").innerHTML = bad.length
        ? bad
            .slice(0, 10)
            .map(
              (j) =>
                `<div class="item-row" style="cursor:pointer" data-open-job="${esc(j.id)}"><div class="sm"><strong>#${esc(j.id)} ${esc(j.topic)}</strong><br><span class="muted">${esc(j.error_log || `Compliance: ${j.compliance_status}`)}</span></div><span class="pill ${j.compliance_status === "BLOCK" ? "pill-rose" : "pill-amber"}">${esc(j.compliance_status || "ERR")}</span></div>`
            )
            .join("")
        : `<div class="empty-state">No compliance warnings or errors logged.</div>`;
    }
  }

  function populateDropdowns(d) {
    const niches = d.niches || [];
    const fillNiches = (el, withAuto) => {
      if (!el) return;
      const expected = niches.length + (withAuto ? 1 : 0);
      if (el.options.length === expected) return;
      const prev = el.value;
      el.innerHTML =
        (withAuto ? `<option value="">Auto-detect</option>` : "") +
        niches.map((n) => `<option value="${esc(n)}">${esc(n.replace(/_/g, " "))}</option>`).join("");
      if (prev) el.value = prev;
    };
    fillNiches($("cvNiche"), false);
    fillNiches($("mvNiche"), false);
    fillNiches($("wlNiche"), true);

    const chs = d.channels || [];
    const fillCh = (el, allLabel) => {
      if (!el) return;
      const prev = el.value;
      el.innerHTML =
        `<option value="">${esc(allLabel)}</option>` +
        chs.map((c) => `<option value="${esc(c.id)}">${esc(c.platform.toUpperCase())} · ${esc(c.account_name)}</option>`).join("");
      el.value = prev;
    };
    fillCh($("mvChannel"), "All Connected");
    fillCh($("cfChannel"), "All Channels");
  }

  // ---------------------------------------------------------------------------
  // Watchlist, Analytics, Comments
  // ---------------------------------------------------------------------------
  function renderWatchlistCards() {
    const list = state.watchlist || [];
    const qry = state.globalQuery.trim().toLowerCase();
    const filtered = qry
      ? list.filter((c) => `${c.handle} ${c.name || ""} ${c.platform} ${c.niche || ""} ${c.last_video_title || ""}`.toLowerCase().includes(qry))
      : list;
    const cntL = $("wlCountLabel");
    if (cntL) cntL.textContent = qry ? `${filtered.length} / ${list.length} matching` : `${list.length} creator(s)`;
    const box = $("watchlistList");
    if (!box) return;
    if (!filtered.length) {
      box.innerHTML = `<div class="empty-state" style="grid-column:1/-1">${qry ? `No creators match "${esc(state.globalQuery)}".` : "No creators tracked yet. Add a YouTube handle (e.g. @FactTechz) or Instagram username above."}</div>`;
      return;
    }
    box.innerHTML = filtered
      .map((c) => {
        const isYt = c.platform === "youtube";
        const isActive = c.status === "active";
        const url = creatorProfileUrl(c);
        const handleHtml = url
          ? `<a class="wl-handle-link" href="${esc(url)}" target="_blank" rel="noopener noreferrer">${esc(c.handle)} ↗</a>`
          : `<span class="item-title">${esc(c.handle)}</span>`;
        return `
          <div class="wl-card">
            <div class="stack" style="gap:8px">
              <div class="row-gap" style="justify-content:space-between">
                <span class="pill ${isYt ? "pill-rose" : "pill-sky"}">${isYt ? "YouTube" : "Instagram"}</span>
                <span class="pill ${isActive ? "pill-green" : "pill-amber"}">${isActive ? "Active" : "Waiting for IG"}</span>
              </div>
              <div>
                <div>${handleHtml}</div>
                ${c.name && c.name !== c.handle ? `<div class="muted sm">${esc(c.name)}</div>` : ""}
              </div>
              ${c.niche ? `<div><span class="pill pill-muted">${esc(c.niche.replace(/_/g, " "))}</span></div>` : ""}
              <div class="muted xs mono">Checked: ${esc(c.last_checked_at ? fmtIst(c.last_checked_at) : "Never")}</div>
              <div class="sm" style="color:var(--text-2);line-height:1.45">Last spotted: ${esc(c.last_video_title || "None yet")}</div>
            </div>
            <div class="wl-foot">
              <label class="switch-label">
                <input type="checkbox" data-wlauto="${esc(c.id)}" ${c.auto_queue !== false ? "checked" : ""} />
                <span>Auto-Queue</span>
              </label>
              <button type="button" class="btn btn-danger btn-xs" data-wldel="${esc(c.id)}">Remove</button>
            </div>
          </div>`;
      })
      .join("");
  }

  async function loadWatchlist() {
    const { data } = await api("/api/watchlist");
    const list = Array.isArray(data?.creators) ? data.creators : [];
    state.watchlist = list;
    const igConn = Boolean(data?.ig_connected);
    const badge = $("wlIgStateBadge");
    if (badge) {
      badge.className = `pill ${igConn ? "pill-green" : "pill-amber"}`;
      badge.textContent = igConn ? "IG Business Connected" : "IG Waiting for OAuth";
    }
    setBadgeCount("navWatchBadge", list.length, "tipWatch", "Watchlist");
    renderWatchlistCards();
  }

  async function loadControl() {
    const { data } = await api("/api/control");
    if (data?.ok) renderAll(data);
    else if (data && !data.supabase_configured && $("schemaBanner")) {
      $("schemaBanner").classList.remove("hidden");
      $("schemaBanner").textContent = data.error || "Supabase not configured.";
    }
  }

  async function loadAnalytics() {
    const { data } = await api(`/api/analytics?platform=${encodeURIComponent(state.analyticsPlat)}`);
    const t = data?.totals || {};
    if ($("kpiViews")) $("kpiViews").textContent = Number(t.views || 0).toLocaleString();
    if ($("kpiLikes")) $("kpiLikes").textContent = Number(t.likes || 0).toLocaleString();
    if ($("kpiComments")) $("kpiComments").textContent = Number(t.comments || 0).toLocaleString();
    if ($("kpiEng")) $("kpiEng").textContent = `${Number(t.avg_engagement_rate || 0).toFixed(1)}%`;
    const vids = data?.videos || [];
    const board = $("rankingBoard");
    if (!board) return;
    board.innerHTML = vids.length
      ? vids
          .map(
            (v) => `
              <div class="item-row">
                <div class="row-gap" style="flex:1;min-width:220px">
                  <div class="rank-badge">#${esc(v.rank_position || "-")}</div>
                  <div style="min-width:0">
                    <div class="item-title">${esc(v.title || v.platform_video_id)}</div>
                    <div class="muted sm mono">${esc(v.platform.toUpperCase())} · ${Number(v.views || 0).toLocaleString()} views · ${Number(v.likes || 0).toLocaleString()} likes · ${Number(v.comments_count || 0)} comments · ${esc(v.engagement_rate || 0)}% eng</div>
                  </div>
                </div>
                ${safeExternalUrl(v.url) ? `<a class="btn btn-ghost btn-sm" href="${esc(safeExternalUrl(v.url))}" target="_blank" rel="noopener noreferrer">Open ↗</a>` : ""}
              </div>`
          )
          .join("")
      : `<div class="empty-state">No published videos synced yet. Connect YouTube/Instagram and press Sync Now.</div>`;
  }

  function renderCommentsCards() {
    const box = $("commentsList");
    if (!box) return;
    const cmts = state.comments || [];
    const qry = state.globalQuery.trim().toLowerCase();
    const filtered = qry
      ? cmts.filter((c) => `${c.author_name || ""} ${c.comment_text || ""} ${c.sentiment || ""} ${c.platform_video_id || ""}`.toLowerCase().includes(qry))
      : cmts;
    box.innerHTML = filtered.length
      ? filtered
          .map((c) => {
            const sCls =
              c.sentiment === "positive"
                ? "pill-green"
                : c.sentiment === "negative"
                  ? "pill-rose"
                  : c.sentiment === "question"
                    ? "pill-sky"
                    : "pill-muted";
            return `
              <div class="panel">
                <div class="row-gap" style="justify-content:space-between;margin-bottom:6px">
                  <div><strong>${esc(c.author_name || "Viewer")}</strong> <span class="muted xs mono">· video ${esc(c.platform_video_id)}</span></div>
                  <div class="row-gap">
                    <span class="pill ${sCls}">${esc(c.sentiment)}</span>
                    <span class="pill ${c.reply_status === "replied" ? "pill-green" : "pill-amber"}">${esc(c.reply_status)}</span>
                  </div>
                </div>
                <div style="margin-bottom:10px;font-size:13.5px;line-height:1.5;color:var(--text-2)">${esc(c.comment_text)}</div>
                ${
                  c.reply_status !== "replied" && c.reply_status !== "ignored"
                    ? `<textarea id="cmtReply-${esc(c.id)}">${esc(c.ai_draft_reply || "")}</textarea>
                       <div class="row-gap" style="margin-top:8px">
                         <button type="button" class="btn btn-primary btn-sm" data-cmtact="send_reply" data-cmtid="${esc(c.id)}">Send Reply</button>
                         <button type="button" class="btn btn-ghost btn-sm" data-cmtact="ignore" data-cmtid="${esc(c.id)}">Ignore</button>
                       </div>`
                    : `<div class="muted sm">${c.ai_draft_reply ? `Reply: "${esc(c.ai_draft_reply)}"` : "Ignored"}</div>`
                }
              </div>`;
          })
          .join("")
      : `<div class="empty-state">${qry ? `No comments match "${esc(state.globalQuery)}".` : "No comments synced yet matching these filters."}</div>`;
  }

  async function loadComments() {
    const q = new URLSearchParams({
      channel_id: $("cfChannel")?.value || "",
      video_id: ($("cfVideo")?.value || "").trim(),
      sentiment: $("cfSentiment")?.value || "all",
      status: $("cfStatus")?.value || "all",
    });
    const { data } = await api(`/api/comments?${q.toString()}`);
    const b = data?.breakdown || {};
    const tot = Number(b.total || 0);
    if ($("cmtTotalLabel")) $("cmtTotalLabel").textContent = `${tot} comments (${b.replied || 0} replied, ${b.unreplied || 0} unreplied)`;
    setBadgeCount("navCmtBadge", Number(b.unreplied || 0), "tipCmt", "Comments", " unread");

    const pct = (k) => (tot ? Math.round(((b[k] || 0) / tot) * 100) : 0);
    if ($("sentimentBar")) {
      $("sentimentBar").innerHTML = tot
        ? `<div class="seg-pos" style="width:${pct("positive")}%"></div><div class="seg-q" style="width:${pct("question")}%"></div><div class="seg-neg" style="width:${pct("negative")}%"></div><div class="seg-neu" style="width:${pct("neutral")}%"></div><div class="seg-spam" style="width:${pct("spam")}%"></div>`
        : "";
    }
    if ($("sentimentLegend")) {
      $("sentimentLegend").innerHTML = ["positive", "question", "negative", "neutral", "spam"]
        .map((k) => `<span>${esc(k)}: <strong>${b[k] || 0}</strong> (${pct(k)}%)</span>`)
        .join("");
    }
    state.comments = data?.comments || [];
    renderCommentsCards();
  }

  function applyGlobalFilter(val) {
    state.globalQuery = String(val || "");
    if (state.data) {
      renderOverviewQueue(state.data.queue || []);
      renderQueueTab(state.data.queue || []);
    }
    if (state.watchlist.length || $("watchlistList")) renderWatchlistCards();
    if (state.comments.length) renderCommentsCards();
  }

  // ---------------------------------------------------------------------------
  // Polling
  // ---------------------------------------------------------------------------
  function startPolling() {
    stopPolling();
    state.pollTimer = setInterval(() => {
      if (!state.pollPaused && (state.tab === "mission" || state.tab === "queue")) {
        loadControl().catch(() => {});
      }
    }, 9000);
  }

  function stopPolling() {
    if (state.pollTimer) clearInterval(state.pollTimer);
    state.pollTimer = null;
  }

  // ---------------------------------------------------------------------------
  // Actions (Shared handlers)
  // ---------------------------------------------------------------------------
  async function handleToggleAutomation(btn) {
    const cur = Boolean(state.data?.settings?.automation_paused);
    await withBusy(btn, null, async () => {
      const { data } = await api("/api/control", {
        method: "POST",
        body: { action: "toggle_setting", key: "automation_paused", value: !cur },
      });
      toast(data.summary || data.error || "Automation updated.", data.ok ? "ok" : "err");
      await loadControl();
    });
  }

  async function handleLogout() {
    closeOverlays();
    await fetch("/api/auth", { method: "DELETE", credentials: "same-origin" }).catch(() => {});
    showAuthGate();
  }

  async function handleRefresh() {
    const rb = $("refreshBtn");
    if (rb) {
      rb.classList.remove("spinning");
      void rb.offsetWidth;
      rb.classList.add("spinning");
    }
    try {
      await loadControl();
      if (state.tab === "watchlist") await loadWatchlist();
      if (state.tab === "analytics") await loadAnalytics();
      if (state.tab === "comments") await loadComments();
      toast("Synced latest data.", "ok");
    } catch {
      toast("Refresh failed.", "err");
    }
  }

  async function submitCreateVideo({ topic, niche, runner, channelId, btn, onDone }) {
    const cleanTopic = String(topic || "").trim();
    if (!cleanTopic) return toast("Enter a topic headline first.", "info");
    await withBusy(btn, "Queuing…", async () => {
      const { data } = await api("/api/control", {
        method: "POST",
        body: {
          action: "create_video",
          topic: cleanTopic,
          niche: niche || "breaking_news",
          channel_id: channelId || null,
          runner_preference: runner || "auto",
        },
      });
      if (data.ok) {
        toast(data.summary || "Video job queued!", "ok");
        if (onDone) onDone();
        await loadControl();
      } else {
        toast(data.error || "Failed to queue episode.", "err");
      }
    });
  }

  // ---------------------------------------------------------------------------
  // Delegated Event Wiring
  // ---------------------------------------------------------------------------
  document.addEventListener("click", async (e) => {
    const target = e.target;

    // 1. Stop propagation action buttons inside queue rows first
    const qBtn = target.closest("[data-qact]");
    if (qBtn) {
      e.stopPropagation();
      const act = qBtn.dataset.qact === "cancel" ? "cancel_job" : "retry_job";
      const qid = Number(qBtn.dataset.qid);
      if (act === "cancel_job" && !confirm(`Cancel job #${qid}?`)) return;
      await withBusy(qBtn, "…", async () => {
        const { data } = await api("/api/control", { method: "POST", body: { action: act, queue_id: qid } });
        toast(data.ok ? (act === "cancel_job" ? `Job #${qid} cancelled.` : `Job #${qid} re-queued.`) : (data.error || "Action failed."), data.ok ? "ok" : "err");
        await loadControl();
      });
      return;
    }

    // 2. Named data-action controls
    const actEl = target.closest("[data-action]");
    if (actEl) {
      const act = actEl.dataset.action;
      if (act === "toggle-theme") {
        const cur = normalizeTheme(document.documentElement.dataset.theme);
        applyTheme(cur === "editorial-obsidian" ? "broadsheet-paper" : "editorial-obsidian");
        return;
      }
      if (act === "toggle-sidebar") {
        const col = !$("appShell")?.classList.contains("sidebar-collapsed");
        applySidebarCollapsed(col);
        return;
      }
      if (act === "toggle-automation") return handleToggleAutomation(actEl);
      if (act === "toggle-worker-popover") return toggleWorkerPopover();
      if (act === "toggle-more-sheet") return toggleMoreSheet();
      if (act === "close-overlays") return closeOverlays();
      if (act === "refresh") return handleRefresh();
      if (act === "open-new-video") return openNewVideoModal("create");
      if (act === "logout") return handleLogout();
      if (act === "copy-text") return copyText(actEl.dataset.copy || "");
      if (act === "toggle-poll") {
        state.pollPaused = !state.pollPaused;
        if ($("pausePollBtn")) $("pausePollBtn").textContent = state.pollPaused ? "Resume Poll" : "Pause Poll";
        toast(state.pollPaused ? "Auto-poll paused." : "Auto-poll resumed (9s).", "info");
        return;
      }
      if (act === "queue-top-trend") {
        await withBusy(actEl, "Finding trend…", async () => {
          const { data } = await api("/api/control", {
            method: "POST",
            body: { action: "queue_top_trend", niche: $("cvNiche")?.value || "all" },
          });
          toast(data.summary || data.error || "Trend processed.", data.ok ? "ok" : "err");
          await loadControl();
        });
        return;
      }
      if (act === "jump-queue") {
        state.queueStatusFilter = actEl.dataset.filterStatus || "all";
        setTab("queue");
        if (state.data) renderQueueTab(state.data.queue || []);
        return;
      }
    }

    // 3. Vault jump from drawer
    const jumpVault = target.closest("[data-jump-vault]");
    if (jumpVault) {
      state.vaultTab = jumpVault.dataset.jumpVault || "awaiting_approval";
      document.querySelectorAll("#vaultFilterSeg button").forEach((b) => b.classList.toggle("active", b.dataset.vtab === state.vaultTab));
      setTab("vault");
      if (state.data) renderVault(state.data.queue || []);
      return;
    }

    // 4. Tab buttons anywhere (sidebar, mobile dock, more sheet, KPI tiles, links)
    const tabBtn = target.closest("[data-tab]");
    if (tabBtn) return setTab(tabBtn.dataset.tab);

    // 5. Status filter pill strips
    const filterPill = target.closest("[data-filter-status]");
    if (filterPill) {
      const f = filterPill.dataset.filterStatus || "all";
      if (filterPill.closest("#overviewStatusPills")) {
        state.overviewStatusFilter = f;
        if (state.data) {
          const c = countStatusGroups(state.data.queue || []);
          renderStatusPills("overviewStatusPills", c, f);
          renderOverviewQueue(state.data.queue || []);
        }
        return;
      }
      if (filterPill.closest("#queueStatusPills")) {
        state.queueStatusFilter = f;
        if (state.data) renderQueueTab(state.data.queue || []);
        return;
      }
    }

    // 6. 7-day IST schedule strip
    const dayBtn = target.closest("[data-day]");
    if (dayBtn) {
      state.selectedDayKey = dayBtn.dataset.day || istDayKey();
      if (state.data) renderWeekStripAndAgenda(state.data.queue || []);
      return;
    }

    // 7. Episode Inspector open
    const openJob = target.closest("[data-open-job]");
    if (openJob) return openJobDrawer(openJob.dataset.openJob);

    // 8. Segmented controls
    const mBtn = target.closest("#modalModeSeg button[data-modal-tab]");
    if (mBtn) return setModalMode(mBtn.dataset.modalTab);

    const vBtn = target.closest("#vaultFilterSeg button[data-vtab]");
    if (vBtn) {
      state.vaultTab = vBtn.dataset.vtab;
      document.querySelectorAll("#vaultFilterSeg button").forEach((b) => b.classList.toggle("active", b === vBtn));
      if (state.data) renderVault(state.data.queue || []);
      return;
    }

    const aBtn = target.closest("#analyticsPlatSeg button[data-plat]");
    if (aBtn) {
      state.analyticsPlat = aBtn.dataset.plat;
      document.querySelectorAll("#analyticsPlatSeg button").forEach((b) => b.classList.toggle("active", b === aBtn));
      return loadAnalytics();
    }

    const modeBtn = target.closest("#approvalModeSeg button[data-mode]");
    if (modeBtn) {
      const mode = modeBtn.dataset.mode;
      let confirmed = false;
      if (mode === "auto_publish") {
        if (!confirm("Switch to AUTO PUBLISH? Future passing videos will publish publicly without waiting for your tap.")) return;
        confirmed = true;
      }
      await withBusy(modeBtn, null, async () => {
        const { data } = await api("/api/control", {
          method: "POST",
          body: { action: "toggle_setting", key: "approval_mode", value: mode, confirmed },
        });
        toast(data.summary || data.error || "Mode updated.", data.ok ? "ok" : "err");
        await loadControl();
      });
      return;
    }

    // 9. Chat prompt chips
    const chip = target.closest("#chatChips button[data-msg]");
    if (chip) {
      if ($("chatInput")) $("chatInput").value = chip.dataset.msg || "";
      $("chatForm")?.requestSubmit();
      return;
    }

    // 10. OAuth & Channel actions
    const oauthBtn = target.closest("[data-oauth]");
    if (oauthBtn) {
      const plat = oauthBtn.dataset.oauth;
      await withBusy(oauthBtn, "Opening…", async () => {
        const { data } = await api(`/api/oauth/${plat}`, { method: "POST", body: { niche: "universal" } });
        if (data.ok && data.auth_url) location.href = data.auth_url;
        else toast(data.error || "OAuth setup required.", "err");
      });
      return;
    }

    const discBtn = target.closest("[data-disconnect]");
    if (discBtn) {
      if (!confirm("Disconnect this channel?")) return;
      await withBusy(discBtn, "…", async () => {
        const { data } = await api("/api/control", {
          method: "POST",
          body: { action: "disconnect_channel", channel_id: Number(discBtn.dataset.disconnect) },
        });
        toast(data.ok ? "Channel disconnected." : (data.error || "Disconnect failed."), data.ok ? "ok" : "err");
        await loadControl();
      });
      return;
    }

    // 11. Vault SEO & approval actions (works inside Vault cards AND #jobDrawer)
    const seoBtn = target.closest("[data-saveseo]");
    if (seoBtn) {
      const qid = seoBtn.dataset.saveseo;
      const orig = (state.data?.queue || []).find((x) => String(x.id) === String(qid))?.seo_json || {};
      const seo_json = {
        ...orig,
        yt_title: $(`seoTitle-${qid}`)?.value.trim() || orig.yt_title || "",
        description: $(`seoDesc-${qid}`)?.value.trim() || "",
        yt_hashtags: ($(`seoTags-${qid}`)?.value || "").trim().split(/\s+/).filter(Boolean),
      };
      await withBusy(seoBtn, "Saving…", async () => {
        const { data } = await api("/api/control", { method: "POST", body: { action: "update_seo", queue_id: Number(qid), seo_json } });
        toast(data.ok ? "SEO metadata saved." : (data.error || "Save failed."), data.ok ? "ok" : "err");
        await loadControl();
      });
      return;
    }

    const vAct = target.closest("[data-vact]");
    if (vAct) {
      const qid = Number(vAct.dataset.qid);
      const act = vAct.dataset.vact;
      if (act === "reject" && !confirm(`Reject episode #${qid}?`)) return;
      if (act === "post_now" && !confirm(`Publish episode #${qid} immediately to connected channels?`)) return;
      await withBusy(vAct, "Working…", async () => {
        if (act === "edit") {
          const note = $(`editNote-${qid}`)?.value.trim() || "";
          if (!note) {
            toast("Enter edit instructions first.", "info");
            return;
          }
          const { data } = await api("/api/control", {
            method: "POST",
            body: {
              action: "request_edit",
              target_job_id: vAct.dataset.target,
              topic: vAct.dataset.topic,
              niche: vAct.dataset.niche,
              edit_instructions: note,
            },
          });
          toast(data.summary || data.error || "Edit job queued!", data.ok ? "ok" : "err");
        } else {
          const schedInput = $(`schedAt-${qid}`);
          const scheduled_for = act === "schedule" && schedInput?.value ? new Date(schedInput.value).toISOString() : "";
          const { data } = await api("/api/control", {
            method: "POST",
            body: { action: "approve_or_schedule", queue_id: qid, sub_action: act, scheduled_for },
          });
          toast(data.summary || data.error || "Updated!", data.ok ? "ok" : "err");
        }
        await loadControl();
      });
      return;
    }

    // 12. Comments actions
    const cmtBtn = target.closest("[data-cmtact]");
    if (cmtBtn) {
      const cid = Number(cmtBtn.dataset.cmtid);
      const act = cmtBtn.dataset.cmtact;
      const reply_text = act === "send_reply" ? ($(`cmtReply-${cid}`)?.value || "").trim() : "";
      if (act === "send_reply" && !reply_text) return toast("Write a reply first.", "info");
      await withBusy(cmtBtn, "Sending…", async () => {
        const { data } = await api("/api/comments", { method: "POST", body: { action: act, comment_id: cid, reply_text } });
        toast(data.message || data.error || "Updated.", data.ok ? "ok" : "err");
        await loadComments();
      });
      return;
    }

    // 13. Design notes & Watchlist delete
    const delNote = target.closest("[data-delnote]");
    if (delNote) {
      await withBusy(delNote, "…", async () => {
        const { data } = await api("/api/control", {
          method: "POST",
          body: { action: "remove_design_note", index: Number(delNote.dataset.delnote) },
        });
        toast(data.ok ? "Note removed." : (data.error || "Remove failed."), data.ok ? "ok" : "err");
        await loadControl();
      });
      return;
    }

    const wlDel = target.closest("[data-wldel]");
    if (wlDel) {
      if (!confirm("Remove this creator from the Watchlist?")) return;
      await withBusy(wlDel, "…", async () => {
        const { data } = await api(`/api/watchlist?id=${encodeURIComponent(wlDel.dataset.wldel)}`, { method: "DELETE" });
        toast(data.ok ? "Creator removed." : (data.error || "Remove failed."), data.ok ? "ok" : "err");
        await loadWatchlist();
      });
    }
  });

  // Keyboard support for clickable .q-row cards + global shortcuts
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") {
      closeOverlays();
      return;
    }
    const row = e.target.closest?.(".q-row[data-open-job]");
    if (row && (e.key === "Enter" || e.key === " ")) {
      if (e.target.closest("button")) return;
      e.preventDefault();
      openJobDrawer(row.dataset.openJob);
      return;
    }
    const gf = $("globalFilter");
    if (gf && (e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
      e.preventDefault();
      gf.focus();
      gf.select();
    } else if (gf && e.key === "/" && !/^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement?.tagName || "")) {
      e.preventDefault();
      gf.focus();
    }
  });

  document.addEventListener("change", async (e) => {
    const chCb = e.target.closest("[data-chflag]");
    if (chCb) {
      const body = { action: "update_channel_flags", channel_id: Number(chCb.dataset.chid) };
      body[chCb.dataset.chflag] = chCb.checked;
      const { data } = await api("/api/control", { method: "POST", body });
      toast(data.ok ? "Channel setting saved." : (data.error || "Update failed."), data.ok ? "ok" : "err");
      return;
    }

    const wlAuto = e.target.closest("[data-wlauto]");
    if (wlAuto) {
      const { data } = await api("/api/watchlist", {
        method: "PATCH",
        body: { id: wlAuto.dataset.wlauto, auto_queue: wlAuto.checked },
      });
      toast(data.ok ? `Auto-Queue ${wlAuto.checked ? "enabled" : "disabled"}.` : (data.error || "Update failed."), data.ok ? "ok" : "err");
    }
  });

  // Search & Queue toolbar controls
  $("globalFilter")?.addEventListener("input", (e) => applyGlobalFilter(e.target.value));
  $("queueSearchInput")?.addEventListener("input", (e) => {
    state.queueSearch = e.target.value || "";
    if (state.data) renderQueueTab(state.data.queue || []);
  });
  $("queueRunnerFilter")?.addEventListener("change", (e) => {
    state.queueRunnerFilter = e.target.value || "all";
    if (state.data) renderQueueTab(state.data.queue || []);
  });
  $("queueSortSelect")?.addEventListener("change", (e) => {
    state.queueSort = e.target.value || "newest";
    if (state.data) renderQueueTab(state.data.queue || []);
  });

  // Forms
  $("loginForm")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    $("loginError")?.classList.add("hidden");
    const submitBtn = e.target.querySelector('button[type="submit"]');
    await withBusy(submitBtn, "Unlocking…", async () => {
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
        loadWatchlist().catch(() => {});
      } else {
        if ($("loginError")) {
          $("loginError").textContent = d.error || "Invalid password.";
          $("loginError").classList.remove("hidden");
        }
      }
    });
  });

  $("logoutBtn")?.addEventListener("click", handleLogout);

  $("createVideoForm")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    await submitCreateVideo({
      topic: $("cvTopic")?.value,
      niche: $("cvNiche")?.value,
      runner: $("cvRunner")?.value,
      btn: e.target.querySelector('button[type="submit"]'),
      onDone: () => {
        if ($("cvTopic")) $("cvTopic").value = "";
      },
    });
  });

  $("modalCreateForm")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    await submitCreateVideo({
      topic: $("mvTopic")?.value,
      niche: $("mvNiche")?.value,
      runner: $("mvRunner")?.value,
      channelId: $("mvChannel")?.value || null,
      btn: e.target.querySelector('button[type="submit"]'),
      onDone: () => {
        if ($("mvTopic")) $("mvTopic").value = "";
        closeOverlays();
      },
    });
  });

  $("watchlistAddForm")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const handle = ($("wlHandle")?.value || "").trim();
    if (!handle) return;
    const btn = e.target.querySelector('button[type="submit"]');
    await withBusy(btn, "Adding…", async () => {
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
        toast(`Added ${data.creator?.handle || handle} (${data.creator?.status || "active"}).`, "ok");
        await loadWatchlist();
      } else {
        toast(data.error || "Could not add creator.", "err");
      }
    });
  });

  // AI Commander: Enter sends, Shift+Enter inserts newline
  $("chatInput")?.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      $("chatForm")?.requestSubmit();
    }
  });

  $("chatForm")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const inp = $("chatInput");
    const msg = (inp?.value || "").trim();
    if (!msg) return;
    inp.value = "";
    const box = $("chatMessages");
    if (box) {
      box.insertAdjacentHTML("beforeend", `<div class="bubble user">${esc(msg)}<small>web_ui · user</small></div>`);
      box.scrollTop = box.scrollHeight;
    }
    const btn = e.target.querySelector('button[type="submit"]');
    await withBusy(btn, "…", async () => {
      const { data } = await api("/api/chat", { method: "POST", body: { message: msg } });
      if (box) {
        box.insertAdjacentHTML(
          "beforeend",
          `<div class="bubble assistant">${esc(data.reply || data.error || "Error")}<small>${esc(data.provider || "brain")}</small></div>`
        );
        box.scrollTop = box.scrollHeight;
      }
      if (data.tool_used) await loadControl();
    });
  });

  $("syncAnalyticsBtn")?.addEventListener("click", async (e) => {
    await withBusy(e.currentTarget, "Syncing…", async () => {
      const { data } = await api("/api/analytics", { method: "POST" });
      toast(data.message || data.error || "Sync triggered.", data.ok ? "ok" : "err");
    });
  });

  $("cfApplyBtn")?.addEventListener("click", () => loadComments().catch(() => {}));

  $("designNoteForm")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const inp = $("designNoteInput");
    const note = (inp?.value || "").trim();
    if (!note) return;
    const btn = e.target.querySelector('button[type="submit"]');
    await withBusy(btn, "Saving…", async () => {
      const { data } = await api("/api/control", { method: "POST", body: { action: "add_design_note", note } });
      if (data.ok) {
        inp.value = "";
        toast("Design note saved.", "ok");
        await loadControl();
      } else {
        toast(data.error || "Save failed.", "err");
      }
    });
  });

  // ---------------------------------------------------------------------------
  // Boot
  // ---------------------------------------------------------------------------
  (async function boot() {
    applyTheme(document.documentElement.dataset.theme || "editorial-obsidian");
    try {
      applySidebarCollapsed(localStorage.getItem("ne_sidebar_collapsed") === "1");
    } catch {}

    if (location.hash.startsWith("#channels")) {
      const m = location.hash.match(/connected=(youtube|instagram)/i);
      if (m && $("oauthToast")) {
        $("oauthToast").textContent = `${m[1].toUpperCase()} connected successfully!`;
        $("oauthToast").classList.remove("hidden");
      }
      setTab("channels");
    }

    const res = await fetch("/api/auth", { credentials: "same-origin" }).catch(() => null);
    const d = res ? await res.json().catch(() => ({})) : {};
    if (d.authenticated) {
      showApp();
      await loadControl().catch(() => {});
      loadWatchlist().catch(() => {});
    } else {
      showAuthGate();
    }
  })();
})();
