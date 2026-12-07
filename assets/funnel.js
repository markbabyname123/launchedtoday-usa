/* GA4 funnel events (Dec 6, 2026). Loaded from its own file so strict CSPs that block inline scripts still allow it.
   Events: sign_up_page_view, begin_sign_up, sign_up_submit, sign_up_success, sign_up_error, checkout_click, lead_form_view, lead_form_submit, lead_form_success, lead_form_error.
   Never sends anything typed into a form (no email, name or password). Skips workers.dev staging hosts. Works with an inline gtag or a gtag set up by ga.js. */
(function () {
  var CFG = {
 "site": "launchedtoday_usa",
 "gaId": "G-YFFJQ7Y29Z",
 "kinds": {
  "signup": {
   "api": "^/api/auth/register(-email)?$",
   "submit": "sign_up_submit",
   "success": "sign_up_success",
   "error": "sign_up_error",
   "params": []
  },
  "checkout": {
   "api": "^/api/billing/checkout$",
   "submit": "checkout_click",
   "params": [
    "plan",
    "interval"
   ]
  }
 },
 "pageViews": [
  "^/register/",
  "^/signup"
 ],
 "forms": [
  {
   "selector": "#f",
   "path": "^/register/"
  },
  {
   "selector": "#f[action=\"/signup/join\"]",
   "kind": "signup"
  },
  {
   "selector": "#hero-signup, .top-signup",
   "kind": "signup",
   "view": "sign_up_page_view"
  }
 ],
 "viewForms": [
  {
   "selector": "#hero-signup",
   "view": "sign_up_page_view"
  }
 ],
 "successPath": {
  "signup": "^/app/"
 },
 "errorSel": ".err",
 "clicks": [
  {
   "selector": "a[href^=\"/register\"], a[href=\"/signup\"]",
   "event": "sign_up_cta_click"
  }
 ]
};
  if (/\.workers\.dev$/.test(location.hostname)) return;
  var once = {};
  function g() { (window.dataLayer = window.dataLayer || []).push(arguments); }
  // Events go straight to Google Analytics with sendBeacon, because gtag() batches events for a few seconds
  // and loses any queued when the page navigates away (a form post, a redirect to checkout). Falls back to gtag().
  function gaId() {
    var s = document.querySelectorAll("script[src*='googletagmanager.com/gtag/js']");
    for (var i = 0; i < s.length; i++) { var m = /[?&]id=(G-[A-Z0-9]+)/.exec(s[i].src); if (m) return m[1]; }
    return CFG.gaId || null;
  }
  function ck(re) { var m = re.exec(document.cookie); return m; }
  function direct(name, p) {
    try {
      var id = gaId(); if (!id || !navigator.sendBeacon) return false;
      var cid = ck(/(?:^|; )_ga=GA\d\.\d\.(\d+\.\d+)/); var ss = ck(new RegExp("(?:^|; )_ga_" + id.slice(2) + "=GS\\d\\.\\d\\.s(\\d+)(?:\\$o(\\d+))?"));
      if (!cid || !ss) {  // page has no gtag (e.g. the locked-down /signup page): create the same first-party cookies gtag uses
        var dom = location.hostname.replace(/^www\./, ""), now = Math.floor(Date.now() / 1000), opt = "; path=/; max-age=63072000; SameSite=Lax; domain=" + dom;
        if (!cid) { var nc = Math.floor(Math.random() * 2147483647) + "." + now; document.cookie = "_ga=GA1.1." + nc + opt; cid = [0, nc]; }
        if (!ss) { document.cookie = "_ga_" + id.slice(2) + "=GS2.1.s" + now + "$o1$g1$t" + now + "$j0$l0$h0" + opt; ss = [0, String(now), "1"]; }
        if (!cid || !ss) return false;
      }
      var q = ["v=2", "tid=" + id, "cid=" + cid[1], "sid=" + ss[1], "sct=" + (ss[2] || 1), "seg=1", "en=" + encodeURIComponent(name), "_et=100",
        "dl=" + encodeURIComponent(location.href), "dt=" + encodeURIComponent(document.title || ""), "dr=" + encodeURIComponent(document.referrer || "")];
      for (var k in p) if (k !== "transport_type") q.push("ep." + encodeURIComponent(k) + "=" + encodeURIComponent(String(p[k]).slice(0, 100)));
      return navigator.sendBeacon("https://www.google-analytics.com/g/collect?" + q.join("&"), "");
    } catch (e) { return false; }
  }
  function ev(name, extra) {
    var p = { site: CFG.site, funnel_page: location.pathname, transport_type: "beacon" };
    for (var q in (CFG.params || {})) p[q] = CFG.params[q];
    for (var k in (extra || {})) p[k] = extra[k];
    if (direct(name, p)) return;
    try { if (typeof window.gtag === "function") window.gtag("event", name, p); else g("event", name, p); } catch (e) {}
  }
  function once_(key, name, extra, ms) {
    var now = Date.now();
    if (ms) { if (once[key] && now - once[key] < ms) return; once[key] = now; }
    else { if (once[key]) return; once[key] = 1; }
    ev(name, extra);
  }
  function pathOf(u) { try { return new URL(u, location.href).pathname; } catch (e) { return String(u || ""); } }
  function parseBody(b) { if (typeof b !== "string") return null; try { return JSON.parse(b); } catch (e) { return null; } }

  var K = CFG.kinds || {};  // kind -> { api: "regex source", submit, success, error, params: [json body keys to copy] }
  function kindOf(u) { var path = pathOf(u); for (var k in K) if (K[k].api && (new RegExp(K[k].api).test(path) || new RegExp(K[k].api).test(String(u)))) return k; return null; }
  function start(kind, body) {
    var c = K[kind], x = c.success && !/checkout/.test(kind) ? { method: "email" } : {};
    if (c.params && body) c.params.forEach(function (n) { if (body[n] != null && typeof body[n] !== "object" && n !== "email" && n !== "password") x[n] = String(body[n]).slice(0, 40); });
    if (c.submit) once_("s:" + kind, c.submit, x, 3000);
    return x;
  }
  var of = window.fetch;
  if (of && Object.keys(K).length) {
    window.fetch = function (input, init) {
      var url = typeof input === "string" ? input : (input && input.url) || "";
      var method = String((init && init.method) || (input && input.method) || "GET").toUpperCase();
      var kind = method === "POST" ? kindOf(url) : null;
      var p = of.apply(this, arguments);
      if (!kind) return p;
      var x = start(kind, parseBody(init && init.body));
      p.then(function (r) {
        if (r.ok) once_("ok:" + kind, K[kind].success, x, 3000);
        else if (K[kind].error) once_("er:" + kind, K[kind].error, { status: r.status }, 3000);
      }, function () { if (K[kind].error) once_("er:" + kind, K[kind].error, { status: 0 }, 3000); });
      return p;
    };
  }

  // Native form posts: remember the kind, report success on the page the form lands on.
  var pend = null; try { pend = sessionStorage.getItem("fn_pending"); } catch (e) {}
  (CFG.forms || []).forEach(function (f) {
    document.addEventListener("submit", function (e) {
      var t = e.target; if (!t || !t.matches || !t.matches(f.selector)) return;
      if (f.kind && K[f.kind]) start(f.kind, null);
      try { sessionStorage.setItem("fn_pending", f.kind + "|" + Date.now()); } catch (x) {}
    }, true);
  });
  if (pend) {
    var kd = pend.split("|")[0], ts = Number(pend.split("|")[1]) || 0;
    try { sessionStorage.removeItem("fn_pending"); } catch (e) {}
    var c0 = K[kd]; var sp = CFG.successPath && CFG.successPath[kd];
    if (c0 && Date.now() - ts < 60000 && CFG.errorSel && c0.error && document.querySelector(CFG.errorSel)) ev(c0.error, {});
    else if (c0 && Date.now() - ts < 60000) {
      if (sp && new RegExp(sp).test(location.pathname + location.search)) ev(c0.success, { method: "email" });
      else if (c0.error && CFG.errorPath && new RegExp(CFG.errorPath).test(location.search)) ev(c0.error, {});
    }
  }

  // First interaction with a sign-up form.
  (CFG.forms || []).concat(CFG.viewForms || []).forEach(function (f) {
    document.addEventListener("focusin", function (e) {
      var t = e.target; if (!t || !t.closest || !t.closest(f.selector)) return;
      if (f.path && !new RegExp(f.path).test(location.pathname)) return;
      if (f.whenVisible) { var w = document.querySelector(f.whenVisible); if (!w || getComputedStyle(w).display === "none") return; }
      once_("b:" + (f.begin || "begin_sign_up"), f.begin || "begin_sign_up", { method: "email" });
    }, true);
  });

  // Page view of a sign-up page (by address) or of an on-page form (when it scrolls into view).
  function pageView() {
    var hit = (CFG.pageViews || []).some(function (r) { return new RegExp(r).test(location.pathname + location.search + location.hash); });
    if (hit) once_("v:" + (CFG.pageViewEvent || "sign_up_page_view"), CFG.pageViewEvent || "sign_up_page_view", {});
  }
  function viewForms() {
    (CFG.viewForms || []).forEach(function (f) {
      var el = document.querySelector(f.selector); if (!el) return;
      if (!("IntersectionObserver" in window)) { once_("v:" + f.view, f.view, {}); return; }
      var io = new IntersectionObserver(function (es) { es.forEach(function (en) { if (en.isIntersecting) { once_("v:" + f.view, f.view, {}); io.disconnect(); } }); }, { threshold: 0.4 });
      io.observe(el);
    });
  }
  // Click on a checkout / payment link.
  (CFG.clicks || []).forEach(function (c) {
    document.addEventListener("click", function (e) {
      var t = e.target && e.target.closest ? e.target.closest(c.selector) : null; if (!t) return;
      var x = { link_text: (t.textContent || "").replace(/\s+/g, " ").trim().slice(0, 40) };
      var h = t.getAttribute("href") || ""; x.link_id = h.split("?")[0].split("/").pop().slice(0, 16); if (c.plan) x.plan = c.plan;
      ev(c.event || "checkout_click", x);
    }, true);
  });

  // Hero email-only form: POST JSON so the fetch hook can record submit/success, then go to set-password.
  document.addEventListener("submit", function (e) {
    var t = e.target; if (!t || !(t.id === "hero-signup" || (t.classList && t.classList.contains("top-signup")))) return;
    e.preventDefault();
    var email = (t.email && t.email.value || "").trim();
    var msg = t.querySelector(".hero-err"); if (msg) msg.textContent = "";
    var btn = t.querySelector("[type=submit]"); if (btn) { btn.disabled = true; }
    fetch("/api/auth/register-email", {
      method: "POST",
      headers: { "content-type": "application/json" },
      credentials: "same-origin",
      body: JSON.stringify({ email: email, accept_terms: true, source: t.getAttribute("data-source") || "hero" })
    }).then(function (r) { return r.json().then(function (d) { return { r: r, d: d }; }).catch(function () { return { r: r, d: {} }; }); })
      .then(function (x) {
        if (x.r.ok) { location.href = x.d.next || "/signup/password"; return; }
        if (msg) msg.textContent = x.d.error || "Could not create the account. Please try again.";
        if (btn) btn.disabled = false;
      })
      .catch(function () {
        if (msg) msg.textContent = "Could not create the account. Please try again.";
        if (btn) btn.disabled = false;
      });
  }, true);
  (function () {
    var f = document.getElementById("hero-signup");
    var a = document.querySelector("a.hero-secondary[href^='/signup']");
    if (!f || !a || !f.email) return;
    function u() { var v = (f.email.value || "").trim(); a.href = v ? ("/signup?email=" + encodeURIComponent(v)) : "/signup"; }
    f.email.addEventListener("input", u); u();
  })();

  function init() { pageView(); viewForms(); }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init); else init();
  window.addEventListener("hashchange", pageView);
  window.addEventListener("popstate", pageView);
})();
