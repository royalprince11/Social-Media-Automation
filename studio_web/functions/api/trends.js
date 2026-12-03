const QUERIES = {
  facttechz: "NASA OR ISRO OR James Webb OR space discovery OR deep ocean science",
  ai_hacks: "OpenAI OR Anthropic OR Google Gemini OR NVIDIA AI OR open source LLM",
  news: "India economy OR RBI OR UPI OR ISRO OR semiconductor policy",
};

function decodeXml(str) {
  return str
    .replace(/<!\[CDATA\[([\s\S]*?)\]\]>/g, "$1")
    .replace(/&amp;/g, "&")
    .replace(/&quot;/g, '"')
    .replace(/&#39;/g, "'")
    .replace(/&lt;/g, "<")
    .replace(/&gt;/g, ">")
    .replace(/<[^>]+>/g, "")
    .trim();
}

export async function onRequestGet({ request }) {
  try {
    const url = new URL(request.url);
    const mode = QUERIES[url.searchParams.get("mode")] ? url.searchParams.get("mode") : "facttechz";
    const items = [];

    // 1. HackerNews top AI stories for ai_hacks
    if (mode === "ai_hacks") {
      try {
        const idsRes = await fetch("https://hacker-news.firebaseio.com/v0/topstories.json");
        const ids = (await idsRes.json()).slice(0, 18);
        const stories = await Promise.all(
          ids.map((id) =>
            fetch(`https://hacker-news.firebaseio.com/v0/item/${id}.json`)
              .then((r) => r.json())
              .catch(() => null)
          )
        );
        const aiRe = /\b(ai|llm|gpt|claude|gemini|nvidia|agent|model|open[- ]source|robot|chip|gpu|openai|anthropic)\b/i;
        for (const s of stories) {
          if (s && s.title && (s.score || 0) >= 60 && aiRe.test(s.title)) {
            items.push({
              title: s.title.trim(),
              source: `HackerNews (${s.score} pts)`,
              url: s.url || `https://news.ycombinator.com/item?id=${s.id}`,
            });
          }
          if (items.length >= 6) break;
        }
      } catch {}
    }

    // 2. Google News India RSS
    const q = encodeURIComponent(QUERIES[mode]);
    const rssRes = await fetch(`https://news.google.com/rss/search?q=${q}&hl=en-IN&gl=IN&ceid=IN:en`, {
      headers: { "User-Agent": "Mozilla/5.0" },
    });
    if (rssRes.ok) {
      const xml = await rssRes.text();
      const matches = [...xml.matchAll(/<item>([\s\S]*?)<\/item>/g)].slice(0, 10);
      for (const m of matches) {
        const block = m[1];
        const t = decodeXml((block.match(/<title>([\s\S]*?)<\/title>/) || [])[1] || "");
        const src = decodeXml((block.match(/<source[^>]*>([\s\S]*?)<\/source>/) || [])[1] || "Google News");
        const link = decodeXml((block.match(/<link>([\s\S]*?)<\/link>/) || [])[1] || "");
        const cleanTitle = t.replace(/\s+-\s+[^-]+$/, "").trim();
        if (cleanTitle.length >= 20) {
          items.push({ title: cleanTitle, source: src, url: link });
        }
      }
    }

    return new Response(JSON.stringify({ ok: true, mode, items: items.slice(0, 12) }), {
      headers: { "Content-Type": "application/json", "Cache-Control": "max-age=180" },
    });
  } catch (err) {
    return new Response(JSON.stringify({ ok: false, error: String(err), items: [] }), {
      status: 500,
      headers: { "Content-Type": "application/json" },
    });
  }
}
