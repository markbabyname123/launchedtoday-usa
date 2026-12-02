// 1) Redirect every *.pages.dev hostname (production and preview) to the canonical domain.
// 2) Email alerts: /alerts* and /api/alerts* are forwarded to the shared site-alerts hub Worker. While the hub reports
//    alerts as off (or is unreachable) the normal static files are served, so the site is unchanged.
const HUB = "https://site-alerts-hub.daniel-c52.workers.dev";
const SITE_KEY = "launchedtoday-usa";

async function forwardAlerts(request, env, url) {
  const headers = new Headers();
  for (const h of ["content-type", "origin", "referer", "sec-fetch-site", "accept", "accept-language"]) { const v = request.headers.get(h); if (v) headers.set(h, v); }
  headers.set("x-real-ip", request.headers.get("cf-connecting-ip") || "");
  const body = request.method === "GET" || request.method === "HEAD" ? undefined : await request.arrayBuffer();
  try {
    const res = await fetch(`${HUB}/h/${SITE_KEY}${url.pathname}${url.search}`, { method: request.method, headers, body, redirect: "manual" });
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
    return env.ASSETS.fetch(request);
  },
};
