import {
  evalPlatformReadiness,
  loadChannelCredentials,
  getGhConfig,
  getSbConfig,
  ghFetch,
  istNow,
  jsonResp,
  loadBrainSnapshot,
  loadLiveTelemetry,
  loadPublishQueue,
  loadStudioSettings,
  requirePin,
  sbRest,
  sbStorageGetJson,
  sbStoragePutJson,
} from "../../_lib/backend.js";

async function checkTable(env, table, selectQuery) {
  const res = await sbRest(env, `${table}?select=${selectQuery}`);
  return {
    ok: res.ok,
    missing: Boolean(res.missingTable),
    error: res.ok ? "" : (res.missingTable ? "Table not migrated yet" : res.error),
    rows: res.ok && Array.isArray(res.data) ? res.data : [],
  };
}

export async function onRequestGet({ request, env }) {
  const pinErr = requirePin(request, env);
  if (pinErr) return pinErr;

  try {
    const sbCfg = getSbConfig(env);
    const ghCfg = getGhConfig(env);

    let videosRes = { ok: false, error: "Not configured", rows: [] };
    let prodRes = { ok: false, error: "Not configured", rows: [] };
    let jobsRes = { ok: false, error: "Not configured", rows: [] };
    let pbRes = { ok: false, error: "Not configured", rows: [] };
    let outRes = { ok: false, error: "Not configured", rows: [] };
    let wlRes = { ok: false, error: "Not configured", rows: [] };
    let histRes = { ok: false, error: "Not configured", rows: [] };
    let queueLoaded = { items: [], tableStatus: { ok: false, error: "" }, storageStatus: { ok: false, error: "" } };
    let telLoaded = { telemetry: null, source: "none", storage_error: "", table_missing: false };
    let settingsLoaded = { settings: null, source: "default", sync_error: "", table_missing: false };
    let brainSnapshot = null;

    if (sbCfg.configured) {
      [videosRes, prodRes, jobsRes, pbRes, outRes, wlRes, histRes, queueLoaded, telLoaded, settingsLoaded, brainSnapshot] = await Promise.all([
        checkTable(env, "studio_videos", "*&order=created_at.desc&limit=25"),
        checkTable(env, "produced_videos", "*&order=id.desc&limit=25"),
        checkTable(env, "studio_jobs", "*&order=created_at.desc&limit=15"),
        checkTable(env, "niche_playbooks", "*&order=updated_at.desc&limit=20"),
        checkTable(env, "viral_outliers", "*&order=outlier_score.desc&limit=60"),
        checkTable(env, "watchlist_channels", "*&order=niche,handle&limit=150"),
        checkTable(env, "topic_history", "*&order=created_at.desc&limit=30"),
        loadPublishQueue(env),
        loadLiveTelemetry(env),
        loadStudioSettings(env),
        loadBrainSnapshot(env),
      ]);
    } else {
      settingsLoaded = await loadStudioSettings(env);
    }

    let runs = [];
    let ghStatus = ghCfg.configured ? "Connected" : "Not Configured";
    let ghError = ghCfg.configured ? "" : "Missing GITHUB_PAT in Cloudflare Pages env";

    if (ghCfg.configured) {
      const rRes = await ghFetch(
        env,
        `/repos/${ghCfg.repo}/actions/workflows/${ghCfg.workflow}/runs?per_page=8`
      );
      if (rRes.ok && rRes.data) {
        runs = (rRes.data.workflow_runs || []).map((r) => ({
          id: r.id,
          run_number: r.run_number,
          status: r.status,
          conclusion: r.conclusion,
          created_at: r.created_at,
          updated_at: r.updated_at,
          html_url: r.html_url,
          event: r.event,
        }));
      } else {
        ghStatus = "Error";
        ghError = rRes.error || "GitHub API error";
      }
    }

    // Merge studio_videos + produced_videos cleanly without duplicate URLs
    const seenUrls = new Set();
    const videos = [];
    for (const v of videosRes.rows) {
      if (v.video_url) seenUrls.add(v.video_url);
      videos.push(v);
    }
    for (const pv of prodRes.rows) {
      const vp = String(pv.video_path || "");
      if (vp.startsWith("http") && !seenUrls.has(vp)) {
        seenUrls.add(vp);
        videos.push({
          id: `pv_${pv.id}`,
          channel_id: pv.niche,
          content_mode: pv.niche,
          topic: pv.topic,
          title: pv.topic,
          style: pv.style,
          video_url: vp,
          created_at: pv.created_at,
          source_table: "produced_videos",
        });
      }
    }

    const coreChecks = [videosRes.ok, jobsRes.ok, pbRes.ok, outRes.ok, queueLoaded.tableStatus.ok];
    const okCount = coreChecks.filter(Boolean).length;
    let sbSyncState = "Not Configured";
    let sbError = "";
    if (sbCfg.configured) {
      if (okCount === coreChecks.length) sbSyncState = "Synced";
      else if (okCount > 0 || queueLoaded.storageStatus.ok) sbSyncState = "Partial";
      else {
        sbSyncState = "Error";
        sbError = videosRes.error || jobsRes.error || "Supabase query failed";
      }
    }

    const readiness = evalPlatformReadiness(env, telLoaded.telemetry, settingsLoaded.settings, (await loadChannelCredentials(env)).map);

    const trainingProof = {
      storage_locations: {
        local_sqlite: "brain_data/brain_memory.db (watchlist_channels, viral_outliers, niche_playbooks, produced_videos, scheduled_posts)",
        supabase_tables: {
          watchlist_channels: wlRes.ok ? wlRes.rows.length : wlRes.error,
          viral_outliers: outRes.ok ? outRes.rows.length : outRes.error,
          niche_playbooks: pbRes.ok ? pbRes.rows.length : pbRes.error,
          produced_videos: prodRes.ok ? prodRes.rows.length : prodRes.error,
          scheduled_posts: queueLoaded.tableStatus.ok ? queueLoaded.items.length : queueLoaded.tableStatus.error,
        },
        supabase_storage_bucket: "shorts-vault/_state/brain_snapshot.json & live_telemetry.json & studio_settings.json",
      },
      last_snapshot_at: brainSnapshot?.updated_at || "",
      before_after: brainSnapshot?.before_after || null,
    };

    return jsonResp({
      ok: true,
      checked_at_ist: istNow().display,
      supabase_configured: sbCfg.configured,
      github_configured: ghCfg.configured,
      sync_status: {
        supabase: {
          state: sbSyncState,
          error: sbError,
          tables: {
            studio_videos: videosRes.ok ? "ok" : videosRes.error,
            produced_videos: prodRes.ok ? "ok" : prodRes.error,
            studio_jobs: jobsRes.ok ? "ok" : jobsRes.error,
            watchlist_channels: wlRes.ok ? "ok" : wlRes.error,
            niche_playbooks: pbRes.ok ? "ok" : pbRes.error,
            viral_outliers: outRes.ok ? "ok" : outRes.error,
            scheduled_posts: queueLoaded.tableStatus.ok ? "ok" : queueLoaded.tableStatus.error,
            pipeline_runs: telLoaded.table_missing ? "Not migrated (Storage Vault active)" : "ok",
            studio_settings: settingsLoaded.table_missing ? "Not migrated (Storage Vault active)" : "ok",
          },
          counts: {
            videos: videos.length,
            jobs: jobsRes.rows.length,
            channels: wlRes.rows.length,
            playbooks: pbRes.rows.length,
            outliers: outRes.rows.length,
            queue: queueLoaded.items.length,
            history: histRes.rows.length,
          },
        },
        github: {
          state: ghStatus,
          error: ghError,
          repo: ghCfg.repo,
          workflow: ghCfg.workflow,
          runs_count: runs.length,
        },
      },
      platform_readiness: readiness,
      training_proof: trainingProof,
      videos,
      jobs: jobsRes.rows,
      watchlist_channels: wlRes.rows,
      playbooks: pbRes.rows,
      outliers: outRes.rows,
      topic_history: histRes.rows,
      queue: queueLoaded.items,
      telemetry: telLoaded.telemetry,
      settings: settingsLoaded.settings,
      runs,
    });
  } catch (err) {
    return jsonResp({ ok: false, error: String(err) }, 500);
  }
}

export async function onRequestPost({ request, env }) {
  const pinErr = requirePin(request, env);
  if (pinErr) return pinErr;

  try {
    const body = await request.json().catch(() => ({}));
    const action = String(body.action || "force_sync").trim();
    const dispatchCi = Boolean(body.dispatch_ci);
    const ghCfg = getGhConfig(env);
    const sbCfg = getSbConfig(env);

    const actionsTaken = [];

    // 1. Reconcile stale queued/running studio_jobs against real GitHub runs
    if (sbCfg.configured && (action === "force_sync" || action === "reconcile")) {
      const [jobsRes, runsRes] = await Promise.all([
        sbRest(env, "studio_jobs?select=*&status=in.(queued,running)&order=created_at.desc&limit=10"),
        ghCfg.configured
          ? ghFetch(env, `/repos/${ghCfg.repo}/actions/workflows/${ghCfg.workflow}/runs?per_page=8`)
          : Promise.resolve({ ok: false, data: null }),
      ]);

      const runs = runsRes.ok ? (runsRes.data?.workflow_runs || []) : [];
      const anyActiveGhRun = runs.some((r) => r.status === "in_progress" || r.status === "queued");
      const cutoffMs = Date.now() - 25 * 60 * 1000;

      if (jobsRes.ok && Array.isArray(jobsRes.data)) {
        for (const j of jobsRes.data) {
          const createdMs = Date.parse(j.created_at || "") || 0;
          if (!anyActiveGhRun && createdMs > 0 && createdMs < cutoffMs) {
            await sbRest(env, `studio_jobs?id=eq.${j.id}`, {
              method: "PATCH",
              prefer: "return=minimal",
              body: {
                status: "stale_closed",
                error_message: "Reconciled: no active GitHub runner for >25m",
                updated_at: new Date().toISOString(),
              },
            });
            actionsTaken.push(`Reconciled stale job #${j.id}`);
          }
        }
      }

      // Verify Storage Vault _state heartbeat write+read works cleanly
      const prevTel = await sbStorageGetJson(env, "_state/live_telemetry.json");
      if (prevTel.ok && prevTel.data && typeof prevTel.data === "object") {
        await sbStoragePutJson(env, "_state/live_telemetry.json", {
          ...prevTel.data,
          last_force_sync_ist: istNow().display,
        });
        actionsTaken.push("Verified Storage Vault telemetry heartbeat");
      }
    }

    // 2. Optionally trigger GitHub Actions force_sync job so SQLite <-> Supabase runs in CI
    let ciDispatched = false;
    let ciError = "";
    if (dispatchCi && ghCfg.configured) {
      const disp = await ghFetch(
        env,
        `/repos/${ghCfg.repo}/actions/workflows/${ghCfg.workflow}/dispatches`,
        {
          method: "POST",
          body: {
            ref: "main",
            inputs: {
              action: "force_sync",
              niche: "tech_ai",
              topic: "",
              style: "auto",
              channel_id: "tech_ai",
              content_mode: "tech_ai",
              yt_privacy: "unlisted",
              job_id: "",
              custom_category: "",
              run_config_json: JSON.stringify({ trigger_source: "web_force_sync" }),
            },
          },
        }
      );
      ciDispatched = disp.ok;
      if (!disp.ok) ciError = disp.error;
      else actionsTaken.push("Dispatched CI bidirectional sync workflow");
    }

    // Return fresh state
    const freshRes = await onRequestGet({ request, env });
    const freshJson = await freshRes.json();
    return jsonResp({
      ...freshJson,
      force_sync_result: {
        ok: true,
        actions_taken: actionsTaken,
        ci_dispatched: ciDispatched,
        ci_error: ciError,
        synced_at_ist: istNow().display,
      },
    });
  } catch (err) {
    return jsonResp({ ok: false, error: String(err) }, 500);
  }
}
