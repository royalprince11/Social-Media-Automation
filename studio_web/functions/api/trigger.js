function jsonResp(data, status = 200) {
  return new Response(JSON.stringify(data), {
    status,
    headers: { "Content-Type": "application/json", "Cache-Control": "no-store" },
  });
}

export async function onRequestPost({ request, env }) {
  try {
    if (env.STUDIO_PIN) {
      const pin = (request.headers.get("x-studio-pin") || "").trim();
      if (pin !== env.STUDIO_PIN.trim()) {
        return jsonResp({ ok: false, error: "Invalid Studio PIN" }, 401);
      }
    }

    const body = await request.json().catch(() => ({}));
    const topic = String(body.topic || "").trim();
    const content_mode = ["facttechz", "ai_hacks", "news"].includes(body.content_mode)
      ? body.content_mode
      : "facttechz";
    const channel_id = String(body.channel_id || "channel_04").trim();
    const yt_privacy = ["unlisted", "private", "public"].includes(body.yt_privacy)
      ? body.yt_privacy
      : "unlisted";

    const ghToken = (env.GITHUB_PAT || "").trim();
    const ghRepo = (env.GITHUB_REPO || "royalprince11/Social-Media-Automation").trim();
    const ghWorkflow = (env.GITHUB_WORKFLOW || "daily_shorts_autopilot.yml").trim();

    if (!ghToken) {
      return jsonResp({ ok: false, error: "Missing GITHUB_PAT in Cloudflare Pages Environment Variables" }, 500);
    }

    // 1. Insert queued job row in Supabase (if configured)
    let jobId = null;
    const sbUrl = (() => { try { const u = new URL((env.SUPABASE_URL || "").trim()); return u.origin; } catch { return (env.SUPABASE_URL || "").trim().replace(/\/+$/, ""); } })();
    const sbKey = (env.SUPABASE_SERVICE_ROLE_KEY || "").trim();
    if (sbUrl && sbKey) {
      const ins = await fetch(`${sbUrl}/rest/v1/studio_jobs`, {
        method: "POST",
        headers: {
          apikey: sbKey,
          Authorization: `Bearer ${sbKey}`,
          "Content-Type": "application/json",
          Prefer: "return=representation",
        },
        body: JSON.stringify({
          topic: topic || "(Auto-Trend Radar)",
          content_mode,
          channel_id,
          yt_privacy,
          status: "queued",
        }),
      });
      if (ins.ok) {
        const rows = await ins.json().catch(() => []);
        if (Array.isArray(rows) && rows[0]?.id) jobId = rows[0].id;
      }
    }

    // 2. Dispatch GitHub Actions workflow
    const ghRes = await fetch(
      `https://api.github.com/repos/${ghRepo}/actions/workflows/${ghWorkflow}/dispatches`,
      {
        method: "POST",
        headers: {
          Authorization: `Bearer ${ghToken}`,
          Accept: "application/vnd.github+json",
          "User-Agent": "Shorts-Empire-Studio",
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          ref: "main",
          inputs: {
            topic,
            channel_id,
            content_mode,
            yt_privacy,
            job_id: jobId || "",
          },
        }),
      }
    );

    if (!ghRes.ok) {
      const errTxt = await ghRes.text();
      return jsonResp({ ok: false, error: `GitHub dispatch failed (${ghRes.status}): ${errTxt.slice(0, 240)}` }, 502);
    }

    return jsonResp({
      ok: true,
      job_id: jobId,
      message: "Cloud render triggered! 6-8 min mein video Vault mein aa jayega.",
    });
  } catch (err) {
    return jsonResp({ ok: false, error: String(err) }, 500);
  }
}
