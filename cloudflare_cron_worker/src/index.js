const GH_REPO = "royalprince11/Social-Media-Automation";
const GH_WORKFLOW = "social_sync_and_publish.yml";

export async function hasDueEpisode(env, nowIso) {
  const baseUrl = String(env.SUPABASE_URL || "").trim().replace(/\/+$/, "");
  const key = String(env.SUPABASE_SERVICE_ROLE_KEY || "").trim();
  if (!baseUrl || !key) return { ok: false, due: false, reason: "missing_supabase_secrets" };

  const filter = encodeURIComponent(`(status.eq.approved,and(status.eq.scheduled,scheduled_for.lte.${nowIso}))`);
  const endpoint = `${baseUrl}/rest/v1/episode_queue?select=id,status,scheduled_for&or=${filter}&limit=1`;
  const resp = await fetch(endpoint, {
    headers: { apikey: key, Authorization: `Bearer ${key}` },
  });
  if (!resp.ok) return { ok: false, due: false, reason: `supabase_http_${resp.status}` };
  const rows = await resp.json();
  return { ok: true, due: Array.isArray(rows) && rows.length > 0, count: Array.isArray(rows) ? rows.length : 0 };
}

export async function dispatchPublishWorkflow(env) {
  const ghPat = String(env.GH_PAT || "").trim();
  if (!ghPat) return { ok: false, reason: "missing_gh_pat" };

  const resp = await fetch(
    `https://api.github.com/repos/${GH_REPO}/actions/workflows/${GH_WORKFLOW}/dispatches`,
    {
      method: "POST",
      headers: {
        Authorization: `Bearer ${ghPat}`,
        Accept: "application/vnd.github+json",
        "Content-Type": "application/json",
        "User-Agent": "newspaper-exact-publish-cron/1.0",
        "X-GitHub-Api-Version": "2022-11-28",
      },
      body: JSON.stringify({ ref: "main", inputs: { mode: "publish_due" } }),
    }
  );
  return { ok: resp.status === 204 || resp.ok, status: resp.status };
}

export default {
  async scheduled(_controller, env, _ctx) {
    const nowIso = new Date().toISOString();
    const check = await hasDueEpisode(env, nowIso);
    if (!check.ok) {
      console.log("[cron-worker] check failed:", check.reason);
      return;
    }
    if (!check.due) {
      console.log("[cron-worker] no due rows at", nowIso);
      return;
    }
    const disp = await dispatchPublishWorkflow(env);
    console.log("[cron-worker] dispatched publish_due:", disp);
  },

  async fetch() {
    return new Response("newspaper-exact-publish-cron OK", { status: 200 });
  },
};
