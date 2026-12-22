import { getGhConfig, getSbConfig, jsonResp, requirePin, sbStorageGetJson } from "../../_lib/backend.js";

const AGENT_ROSTER = [
  { id: "agent_1_archival", name: "Archival & Deep History Lead", primary: "gemini:gemini-3-flash-preview", backup: "freemodel:gpt-6-luna" },
  { id: "agent_2_breaking", name: "Breaking News & Live Media Scout", primary: "groq:openai/gpt-oss-120b", backup: "freemodel:claude-haiku-5.5" },
  { id: "agent_3_narrative", name: "Documentary Story & Script Director", primary: "freemodel:claude-haiku-5.5", backup: "groq:qwen/qwen3.8-27b" },
  { id: "agent_4_data_geo", name: "Data, Metrics & Geopolitics Analyst", primary: "groq:qwen/qwen3.8-27b", backup: "freemodel:deepseek-v4.1-flash-1017" },
  { id: "agent_5_verifier", name: "Fact-Checker & Counter-Angle Investigator", primary: "freemodel:glm-5.3-flash", backup: "openrouter:z-ai/glm-5.3:free" },
  { id: "agent_6_supervisor", name: "Chief Editorial Supervisor (Voting + Audit)", primary: "gemini:gemini-3-flash-preview", backup: "groq:openai/gpt-oss-120b" },
];

const SCRAPERS = [
  "Tavily Advanced", "Google News RSS", "GDELT 2.0", "Wikipedia REST",
  "Reddit Public", "HackerNews Algolia", "DuckDuckGo Instant", "Wikimedia Photos",
  "Wikimedia Video Clips", "Internet Archive MP4/Img", "Openverse CC", "Library of Congress", "NASA Archive",
];

const PARKED_3D_MODULES = [
  { id: "blender_3d", label: "Blender 3D Cutaway & Diorama Engine", path: "engines/blender_3d", role: "3D Cutaways & PBR Dioramas" },
  { id: "blender_studio", label: "Blender Studio Pipeline", path: "engines/blender_studio", role: "Scene Assembly & Camera Rigs" },
  { id: "manim_studio", label: "Manim Math & Diagram Engine", path: "engines/manim_studio", role: "Scientific 2D/3D Diagrams" },
  { id: "v3_studio_3d", label: "V3 3D Explainer Studio", path: "v3_studio", role: "Professor-of-How Style Orchestrator" },
  { id: "r3f_stage", label: "Remotion R3F 3D Stage", path: "engines/remotion_studio/src/v3/R3F3DStage.tsx", role: "WebGL 3D Compositor" },
  { id: "kaggle_wan3d", label: "Kaggle GPU Wan2.2 / LTX Worker", path: "kaggle_wan3d_worker", role: "Cloud GPU 3D Motion" },
  { id: "modal_wan3d", label: "Modal Cloud 3D Worker", path: "modal_wan3d_worker", role: "Serverless 3D Render Worker" },
];

export async function dispatchEditorialWorkflow(env, { topic, niche = "editorial_real_media", renderVideo = false }) {
  const gh = getGhConfig(env);
  const ghTok = gh.token || String(env.GITHUB_TOKEN || "").trim();
  const ghRepo = gh.repo;
  if (!ghRepo || !ghTok) {
    return { ok: false, status: 400, error: "GITHUB_PAT ya GITHUB_REPO missing hai Cloudflare Pages env me." };
  }
  const ref = String(env.GITHUB_BRANCH || "main").trim();
  const r = await fetch(`https://api.github.com/repos/${ghRepo}/actions/workflows/editorial_boardroom.yml/dispatches`, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${ghTok}`,
      Accept: "application/vnd.github+json",
      "Content-Type": "application/json",
      "User-Agent": "ShortsEmpireStudio",
    },
    body: JSON.stringify({
      ref,
      inputs: {
        topic: String(topic || "").trim(),
        niche: String(niche || "editorial_real_media").trim(),
        render_video: renderVideo ? "true" : "false",
      },
    }),
  });
  if (!r.ok) {
    const txt = await r.text().catch(() => "");
    return { ok: false, status: 502, error: `GitHub dispatch failed (HTTP ${r.status}): ${txt.slice(0, 200)}` };
  }
  return { ok: true, status: 200, workflow: "editorial_boardroom.yml", repo: ghRepo };
}

export async function onRequestGet({ request, env }) {
  const pinErr = requirePin(request, env);
  if (pinErr) return pinErr;

  const reqUrl = new URL(request.url);
  const jobId = String(reqUrl.searchParams.get("job_id") || "").trim();
  if (jobId) {
    if (!/^[a-zA-Z0-9_-]{4,96}$/.test(jobId)) {
      return jsonResp({ ok: false, error: "Invalid job_id" }, 400);
    }
    const res = await sbStorageGetJson(env, `boardroom/${jobId}/audit_bundle.json`);
    if (!res.ok || !res.data) {
      return jsonResp({ ok: false, error: res.error || "Audit bundle not found" }, 404);
    }
    return jsonResp({ ok: true, bundle: res.data });
  }

  const gh = getGhConfig(env);
  const ghTok = gh.token || String(env.GITHUB_TOKEN || "").trim();
  const sb = getSbConfig(env);

  let recentWorkflowRuns = [];
  if (gh.repo && ghTok) {
    try {
      const r = await fetch(`https://api.github.com/repos/${gh.repo}/actions/workflows/editorial_boardroom.yml/runs?per_page=8`, {
        headers: {
          Authorization: `Bearer ${ghTok}`,
          Accept: "application/vnd.github+json",
          "User-Agent": "ShortsEmpireStudio",
        },
      });
      if (r.ok) {
        const d = await r.json();
        recentWorkflowRuns = (d.workflow_runs || []).map((x) => ({
          id: x.id,
          name: x.display_title || x.name,
          status: x.status,
          conclusion: x.conclusion || "running",
          created_at: x.created_at,
          html_url: x.html_url,
        }));
      }
    } catch (_) {}
  }

  let audits = [];
  if (sb.configured) {
    const idxRes = await sbStorageGetJson(env, "boardroom/index.json");
    if (idxRes.ok && Array.isArray(idxRes.data)) {
      audits = idxRes.data.slice(0, 30);
    }
  }

  return jsonResp({
    ok: true,
    editorial: {
      status: "ACTIVE",
      template_total: 250,
      layouts_count: 25,
      treatments_count: 10,
      scrapers: SCRAPERS,
      agents: AGENT_ROSTER,
    },
    explainer_3d: {
      status: "ISOLATED_AND_PARKED",
      niche_style: "Professor of How (3D Visual Explainer)",
      mixed_with_editorial: false,
      modules: PARKED_3D_MODULES,
    },
    github_dispatch_ready: Boolean(gh.repo && ghTok),
    github_repo: gh.repo,
    supabase_ready: Boolean(sb.configured),
    recent_runs: recentWorkflowRuns,
    audits,
  });
}

export async function onRequestPost({ request, env }) {
  const pinErr = requirePin(request, env);
  if (pinErr) return pinErr;
  const body = await request.json().catch(() => ({}));
  const section = String(body.section || "editorial_real_media").trim();
  const topic = String(body.topic || "").trim();
  const niche = String(body.niche || "editorial_real_media").trim();
  const renderVideo = Boolean(body.render_video);

  if (section === "3d_explainer") {
    return jsonResp({
      ok: false,
      error: "3D Explainer section abhi strictly parked hai. Editorial Real-Media section se launch karo.",
    }, 400);
  }
  if (!topic) return jsonResp({ ok: false, error: "Topic required hai." }, 400);

  const out = await dispatchEditorialWorkflow(env, { topic, niche, renderVideo });
  if (!out.ok) return jsonResp({ ok: false, error: out.error }, out.status || 502);

  return jsonResp({
    ok: true,
    dispatched: true,
    workflow: out.workflow,
    section: "editorial_real_media",
    topic,
    render_video: renderVideo,
  });
}