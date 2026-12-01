// Redirect every *.pages.dev hostname (production and preview) to the canonical domain.
export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (url.hostname.endsWith(".pages.dev")) {
      return Response.redirect("https://launchedtodayusa.com" + url.pathname + url.search, 301);
    }
    return env.ASSETS.fetch(request);
  },
};
