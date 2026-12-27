// 1) Redirect every *.pages.dev hostname (production and preview) to the canonical domain.
// 2) Email alerts: /alerts* and /api/alerts* are forwarded to the shared site-alerts hub Worker.
// 3) /api/* (except /api/alerts*) is forwarded to the LaunchedToday USA accounts Worker.
//    While that Worker is unreachable the static files are served, so public SEO pages stay up.
const HUB = "https://site-alerts-hub.daniel-c52.workers.dev";
const SITE_KEY = "launchedtoday-usa";
const API = "https://launchedtoday-usa-api.daniel-c52.workers.dev";

// 4) A New Companies detail page that has aged out of the build (the site publishes the newest filings only, to stay
//    under the Pages 20,000-file limit) is sent with a 301 to its state hub instead of a hard 404.
const COMPANY_STATE_HUBS = { fl: "florida", ny: "new-york", co: "colorado", ct: "connecticut", pa: "pennsylvania", or: "oregon" };
function agedOutCompanyRedirect(url) {
  const m = /^\/new-companies\/company\/([^/]+)\/?$/.exec(url.pathname);
  if (!m) return null;
  const parts = m[1].split("-"); // slug = <name>-<state>-<registry id>
  const hub = COMPANY_STATE_HUBS[parts.length >= 3 ? parts[parts.length - 2] : ""];
  return "https://launchedtodayusa.com/new-companies/" + (hub ? hub + "/" : "");
}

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
    // 5) Listings removed at the company's request answer 410 Gone with noindex, instead of the aged-out 301.
    //    Keep this list in sync with data/listing-suppressions.json.
    const REMOVED_COMPANY_SLUGS = new Set(["lawschool-plus-l-l-c-fl-l26000620093"]);
    const removed = /^\/new-companies\/company\/([^/]+)\/?$/.exec(url.pathname);
    if (removed && REMOVED_COMPANY_SLUGS.has(removed[1].toLowerCase()) && (request.method === "GET" || request.method === "HEAD")) {
      const body = '<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta name="robots" content="noindex, nofollow"><title>Listing removed · LaunchedToday USA</title></head><body><main><h1>Listing removed</h1><p>This listing was removed from LaunchedToday USA.</p><p><a href="/new-companies/">New companies</a></p></main></body></html>';
      return new Response(request.method === "HEAD" ? null : body, { status: 410, headers: { "content-type": "text/html; charset=utf-8", "x-robots-tag": "noindex, nofollow", "cache-control": "public, max-age=300" } });
    }
    // 6) Moved directories (Dec 27, 2026): the old Global VC Connect directory and the NYC startups page now live in
    //    Established Startups on the homepage and in the Full directory on /investors/. Old URLs 301 there.
    if (request.method === "GET" || request.method === "HEAD") {
      const p = url.pathname.replace(/\/+$/, "") || "/";
      let moved = null;
      if (p === "/nyc-startups") moved = "/established-startups/";
      else if (p === "/global-vc-connect/investors" || p.startsWith("/global-vc-connect/investors/")) moved = "/investors/#directory";
      else if (p === "/global-vc-connect" || p.startsWith("/global-vc-connect/")) moved = "/established-startups/";
      if (moved) return new Response(null, { status: 301, headers: { location: "https://launchedtodayusa.com" + moved, "cache-control": "public, max-age=3600" } });
    }
    const page = await env.ASSETS.fetch(request);
    if (page.status === 404 && (request.method === "GET" || request.method === "HEAD")) {
      const dest = agedOutCompanyRedirect(url);
      if (dest) return new Response(null, { status: 301, headers: { location: dest, "cache-control": "public, max-age=3600" } });
    }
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
