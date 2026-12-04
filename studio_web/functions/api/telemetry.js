import {
  PIPELINE_PHASES,
  evalPlatformReadiness,
  loadChannelCredentials,
  getGhConfig,
  getSbConfig,
  ghFetch,
  istNow,
  jsonResp,
  loadLiveTelemetry,
  loadStudioSettings,
  requirePin,
  sbRest,
} from "../../_lib/backend.js";

export async function onRequestGet({ request, env }) {
  const pinErr = requirePin(request, env);
  if (pinErr) return pinErr;

  try {
    const sbCfg = getSbConfig(env);
    const ghCfg = getGhConfig(env);

    const [telLoaded, settingsLoaded, jobsRes, runsRes] = await Promise.all([
      loadLiveTelemetry(env),
      loadStudioSettings(env),
      sbCfg.configured
        ? sbRest(env, "studio_jobs?select=*&order=created_at.desc&limit=8")
        : Promise.resolve({ ok: false, data: [] }),
      ghCfg.configured
        ? ghFetch(env, `/repos/${ghCfg.repo}/actions/workflows/${ghCfg.workflow}/runs?per_page=5`)
        : Promise.resolve({ ok: false, data: null }),
    ]);

    const runs = runsRes.ok ? (runsRes.data?.workflow_runs || []) : [];
    let latestRunSteps = [];
    const targetRunId =
      (telLoaded.telemetry?.github_run_id && String(telLoaded.telemetry.github_run_id)) ||
      (runs[0]?.id ? String(runs[0].id) : "");

    if (ghCfg.configured && targetRunId) {
      const stepRes = await ghFetch(env, `/repos/${ghCfg.repo}/actions/runs/${targetRunId}/jobs`);
      if (stepRes.ok && Array.isArray(stepRes.data?.jobs) && stepRes.data.jobs[0]) {
        const ghJob = stepRes.data.jobs[0];
        latestRunSteps = (ghJob.steps || []).map((st) => ({
          name: st.name,
          status: st.status,
          conclusion: st.conclusion,
          started_at: st.started_at,
          completed_at: st.completed_at,
        }));
      }
    }

    const telemetry = telLoaded.telemetry || {
      run_id: "",
      status: runs[0]?.status === "in_progress" ? "running" : "idle",
      current_phase: "",
      current_step: runs[0]?.status === "in_progress"
        ? `GitHub Actions run #${runs[0].run_number} is executing...`
        : "No active run right now. Dispatch a render or radar scan to stream live phase telemetry.",
      phases: Object.fromEntries(
        PIPELINE_PHASES.map((p) => [
          p.key,
          { label: p.label, status: "pending", detail: "", at_ist: "" },
        ])
      ),
      fallbacks_used: [],
      logs: [],
      outputs: {},
      error_message: "",
    };

    return jsonResp({
      ok: true,
      polled_at_ist: istNow().display,
      source: telLoaded.source,
      table_missing: telLoaded.table_missing,
      storage_error: telLoaded.storage_error,
      telemetry,
      recent_jobs: jobsRes.ok && Array.isArray(jobsRes.data) ? jobsRes.data : [],
      recent_runs: runs.map((r) => ({
        id: r.id,
        run_number: r.run_number,
        status: r.status,
        conclusion: r.conclusion,
        created_at: r.created_at,
        updated_at: r.updated_at,
        html_url: r.html_url,
        event: r.event,
      })),
      github_steps: latestRunSteps,
      runs_history: telLoaded.runs_history || [],
      platform_readiness: evalPlatformReadiness(env, telLoaded.telemetry, settingsLoaded.settings, (await loadChannelCredentials(env)).map),
    });
  } catch (err) {
    return jsonResp({ ok: false, error: String(err) }, 500);
  }
}
