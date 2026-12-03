function jsonResp(data, status = 200) {
  return new Response(JSON.stringify(data), {
    status,
    headers: { "Content-Type": "application/json", "Cache-Control": "no-store" },
  });
}

export async function onRequestGet({ request, env }) {
  try {
    if (env.STUDIO_PIN) {
      const pin = (request.headers.get("x-studio-pin") || "").trim();
      if (pin !== env.STUDIO_PIN.trim()) {
        return jsonResp({ ok: false, pin_required: true, error: "PIN required" }, 401);
      }
    }

    const sbUrl = (() => { try { const u = new URL((env.SUPABASE_URL || "").trim()); return u.origin; } catch { return (env.SUPABASE_URL || "").trim().replace(/\/+$/, ""); } })();
    const sbKey = (env.SUPABASE_SERVICE_ROLE_KEY || "").trim();
    const ghToken = (env.GITHUB_PAT || "").trim();
    const ghRepo = (env.GITHUB_REPO || "royalprince11/Social-Media-Automation").trim();
    const ghWorkflow = (env.GITHUB_WORKFLOW || "daily_shorts_autopilot.yml").trim();

    let videos = [];
    let jobs = [];
    let runs = [];
    let supabaseConfigured = Boolean(sbUrl && sbKey);

    if (supabaseConfigured) {
      const headers = { apikey: sbKey, Authorization: `Bearer ${sbKey}` };
      const [vRes, jRes] = await Promise.all([
        fetch(`${sbUrl}/rest/v1/studio_videos?select=*&order=created_at.desc&limit=20`, { headers }),
        fetch(`${sbUrl}/rest/v1/studio_jobs?select=*&order=created_at.desc&limit=10`, { headers }),
      ]);
      if (vRes.ok) videos = await vRes.json().catch(() => []);
      if (jRes.ok) jobs = await jRes.json().catch(() => []);
    }

    if (ghToken) {
      const rRes = await fetch(
        `https://api.github.com/repos/${ghRepo}/actions/workflows/${ghWorkflow}/runs?per_page=6`,
        {
          headers: {
            Authorization: `Bearer ${ghToken}`,
            Accept: "application/vnd.github+json",
            "User-Agent": "Shorts-Empire-Studio",
          },
        }
      );
      if (rRes.ok) {
        const data = await rRes.json().catch(() => ({}));
        runs = (data.workflow_runs || []).map((r) => ({
          id: r.id,
          run_number: r.run_number,
          status: r.status,
          conclusion: r.conclusion,
          created_at: r.created_at,
          updated_at: r.updated_at,
          html_url: r.html_url,
          event: r.event,
        }));
      }
    }

    return jsonResp({
      ok: true,
      supabase_configured: supabaseConfigured,
      github_configured: Boolean(ghToken),
      videos,
      jobs,
      runs,
    });
  } catch (err) {
    return jsonResp({ ok: false, error: String(err) }, 500);
  }
}
