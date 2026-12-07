// 1) Redirect every *.pages.dev hostname (production and preview) to the canonical domain.
// 2) Email alerts: /alerts* and /api/alerts* are forwarded to the shared site-alerts hub Worker.
// 3) /api/* (except /api/alerts*) is forwarded to the LaunchedToday USA accounts Worker.
//    While that Worker is unreachable the static files are served, so public SEO pages stay up.
const HUB = "https://site-alerts-hub.daniel-c52.workers.dev";
const SITE_KEY = "launchedtoday-usa";
const API = "https://launchedtoday-usa-api.daniel-c52.workers.dev";

async function forward(request, url, destBase) {
  const headers = new Headers();
  for (const h of ["content-type", "origin", "referer", "sec-fetch-site", "accept", "accept-language", "cookie", "authorization", "x-api-key", "stripe-signature"]) {
    const v = request.headers.get(h); if (v) headers.set(h, v);
  }
  headers.set("x-real-ip", request.headers.get("cf-connecting-ip") || "");
  const body = request.method === "GET" || request.method === "HEAD" ? undefined : await request.arrayBuffer();
  return fetch(destBase + url.pathname + url.search, { method: request.method, headers, body, redirect: "manual" });
}

async function forwardAlerts(request, env, url) {
  try {
    const res = await forward(request, url, `${HUB}/h/${SITE_KEY}`);
    if (res.headers.get("x-alerts-off") !== "1" && res.status < 502) return res;
  } catch { /* fall through to static */ }
  return env.ASSETS.fetch(request);
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (url.hostname.endsWith(".pages.dev")) {
      return Response.redirect("https://launchedtodayusa.com" + url.pathname + url.search, 301);
    }
    if (url.pathname === "/alerts" || url.pathname.startsWith("/alerts/") || url.pathname.startsWith("/api/alerts/")) {
      return forwardAlerts(request, env, url);
    }
    if (url.pathname === "/unsubscribe" || url.pathname.startsWith("/unsubscribe/") || url.pathname === "/signup/password" || url.pathname.startsWith("/signup/password/") || url.pathname === "/signup/start") {
      try {
        const res = await forward(request, url, API);
        if (res.status < 502) return res;
      } catch { /* fall through to static */ }
    }
    if (url.pathname.startsWith("/api/")) {
      try {
        const res = await forward(request, url, API);
        if (res.status < 502) return res;
      } catch { /* fall through */ }
      if (url.pathname === "/api/health") return new Response(JSON.stringify({ ok: false, api: "unreachable" }), { status: 503, headers: { "content-type": "application/json; charset=utf-8" } });
      return new Response(JSON.stringify({ error: "The accounts service is temporarily unavailable." }), { status: 503, headers: { "content-type": "application/json; charset=utf-8" } });
    }
    const page = await env.ASSETS.fetch(request);
    const ct = page.headers.get("content-type") || "";
    if (request.method === "GET" && /text\/html/i.test(ct)) {
      return new HTMLRewriter()
        .on('form[action*="formsubmit.co"]', { element(e) { e.setAttribute("action", "/api/newsletter/subscribe"); } })
        .on('a.btn[href="/subscribe/"]', { text(node) { if (node.text.includes("Sign up free")) node.replace("Get the daily list"); } })
        .transform(page);
    }
    return page;
  },
};
