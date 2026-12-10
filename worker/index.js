// LaunchedToday USA Pages worker.
// 1) Redirect every *.pages.dev hostname to the canonical domain.
// 2) Forward /alerts* to the shared alerts hub when it is on.
// 3) /api/* — accounts, Stripe billing (Form D plans: TEST; Investor Database plans: LIVE via STRIPE_LIVE_* secrets), saved searches, export, alert prefs, API keys.
// 4) Everything else is the static site, so SEO pages stay as built.
import { d1Store, handleSignupRoute, inviteAdmin, usable, originOk } from "./invite-core.js";
import { withReferral } from "./referral.js";
// Free-plan usage caps are OFF for now (Dec 6 2026, owner request: "want users"). Set to false to bring the cap back in one change:
// 3 saved searches on the Free plan. Paid-only features (CSV export, digests, full Form D details, API, Investor Database) stay paid either way.
const FREE_LIMITS_OFF = true;
const FREE_SAVED_SEARCHES = FREE_LIMITS_OFF ? 1000 : 3; // 1000 is a safety ceiling, not an advertised limit
const COPY_PAGES = new Set(["/", "/register/", "/pricing/", "/terms/", "/assets/app.js"]);
const FREE_COPY = [
  ["An account starts a 14-day trial of Pro with no card. After the trial, the account stays on the Free plan unless you upgrade.", "A free account is free forever: no card, no trial and no expiry. Upgrade any time for more."],
  ["New accounts get a 14-day Pro trial with no card. After the trial, the account stays free unless you upgrade. ", "A free account is free forever, with no card, no trial and no expiry. "],
  ["Start a 14-day trial", "Sign up free"],
  ["New accounts include a 14-day Pro trial, no card.", "Free forever, no card."],
  ["A new account includes a 14-day trial of the Pro tools with no card. After the trial the account stays on the Free plan unless you buy Plus or Pro.", "A new account is free forever on the Free plan, with no card, no trial and no expiry, unless you buy Plus or Pro."],
  ["One saved search if you create an account", FREE_LIMITS_OFF ? "Unlimited saved searches with a free account" : "Three saved searches if you create a free account"],
  ["Three saved searches if you create a free account", FREE_LIMITS_OFF ? "Unlimited saved searches with a free account" : "Three saved searches if you create a free account"],
  ...(FREE_LIMITS_OFF ? [["<li>Everything in Free</li><li>25 saved searches</li>", "<li>Everything in Free</li>"], ["Paid plans add saved searches, CSV export,", "Paid plans add CSV export,"]] : []),
  ["need Pro (or the trial).", "need Pro."],
  [" 14-day trial, no card.", " Free account, no card."],
  ["It is not included in the 14-day trial or in Plus or Pro.", "It is not included in the free plan, Plus or Pro."],
];
const HUB = "https://site-alerts-hub.daniel-c52.workers.dev";
const SITE_KEY = "launchedtoday-usa";
const COOKIE = "ltu_session", SESSION_DAYS = 30, TRIAL_DAYS = 14;
const EMAIL_RE = /^[^\s@]{1,64}@[^\s@]{1,190}\.[a-z]{2,24}$/i;
const enc = new TextEncoder();

export const PLANS = {
  free: { name: "Free", monthly: 0,  annual: 0,   saved_searches: FREE_SAVED_SEARCHES,   export_rows: 0,    alerts: false, contacts: false, history: false, api: false, api_daily: 0 },
  plus: { name: "Plus", monthly: 19, annual: 190, saved_searches: 25,  export_rows: 500,  alerts: true,  contacts: false, history: false, api: false, api_daily: 0 },
  pro:  { name: "Pro",  monthly: 39, annual: 390, saved_searches: 100, export_rows: 5000, alerts: true,  contacts: true,  history: true,  api: true,  api_daily: 1000 },
};
const PAID = ["plus", "pro"];
// Investor Database add-on tiers. Billed in Stripe LIVE mode with the STRIPE_LIVE_* secrets and prices; Form D plans stay in TEST.
export const INV_PLANS = {
  inv_search:   { name: "Investor Search",   monthly: 19, level: 1, emails: false, export: false },
  inv_contacts: { name: "Investor Contacts", monthly: 49, level: 2, emails: true,  export: true },
  inv_crm:      { name: "Investor CRM (coming soon)", monthly: 99, level: 2, emails: true, export: true, coming_soon: true },
};
const INV_SELLABLE = ["inv_search", "inv_contacts"];
const ACTIVE = ["active", "trialing", "past_due"];
const priceId = (env, plan, interval) => env[`STRIPE_PRICE_${plan.toUpperCase()}_${interval === "year" ? "ANNUAL" : "MONTHLY"}`];
const livePriceId = (env, plan, interval) => env[`STRIPE_LIVE_PRICE_${plan.toUpperCase()}_${interval === "year" ? "ANNUAL" : "MONTHLY"}`];
// Form D plans (Plus, Pro) are billed in Stripe LIVE mode once STRIPE_FD_MODE is "live" and the live key, live webhook secret and live prices are set.
const fdLive = (env) => (env.STRIPE_FD_MODE || "test") === "live" && /^(sk|rk)_live_/.test(env.STRIPE_LIVE_SECRET_KEY || "") && !!env.STRIPE_LIVE_WEBHOOK_SECRET;
const invLive = (env) => (env.STRIPE_INV_MODE || "test") === "live" && /^(sk|rk)_live_/.test(env.STRIPE_LIVE_SECRET_KEY || "") && !!env.STRIPE_LIVE_WEBHOOK_SECRET;
function livePlanForPrice(env, id) {
  for (const p of INV_SELLABLE) if (id && livePriceId(env, p) === id) return { plan: p, interval: "month" };
  for (const p of PAID) for (const iv of ["month", "year"]) if (id && livePriceId(env, p, iv) === id) return { plan: p, interval: iv };
  return null;
}
function planForPrice(env, id) {
  for (const p of PAID) for (const iv of ["month", "year"]) if (priceId(env, p, iv) === id) return { plan: p, interval: iv };
  for (const p of INV_SELLABLE) if (priceId(env, p, "month") === id) return { plan: p, interval: "month" };
  return null;
}

const SEC_HEADERS = { "x-content-type-options": "nosniff", "referrer-policy": "strict-origin-when-cross-origin", "x-frame-options": "DENY" };
// The sign-up page has a locked-down CSP; allow only our own funnel script and the analytics beacon (no third-party scripts).
function withFunnelCsp(r) {
  const csp = r.headers.get("content-security-policy"); if (!csp) return r;
  const h = new Headers(r.headers);
  h.set("content-security-policy", csp.replace("default-src 'none';", "default-src 'none'; script-src 'self'; connect-src https://www.google-analytics.com https://api2.amplitude.com;"));
  return new Response(r.body, { status: r.status, headers: h });
}
function withSec(res) { const h = new Headers(res.headers); for (const [k, v] of Object.entries(SEC_HEADERS)) h.set(k, v); return new Response(res.body, { status: res.status, headers: h }); }
const nowIso = () => new Date().toISOString();
const clip = (v, n) => String(v ?? "").trim().slice(0, n);
const ipOf = (req) => req.headers.get("cf-connecting-ip") || "0";
function json(data, status = 200, headers = {}) {
  return new Response(JSON.stringify(data), { status, headers: { "content-type": "application/json; charset=utf-8", ...headers } });
}
const err = (status, message) => json({ error: message }, status);
function b64url(buf) { return btoa(String.fromCharCode(...new Uint8Array(buf))).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/g, ""); }
function randomToken(n = 32) { const a = new Uint8Array(n); crypto.getRandomValues(a); return b64url(a); }
async function sha256(s) { return b64url(await crypto.subtle.digest("SHA-256", enc.encode(s))); }
async function hashPassword(password, salt) {
  const key = await crypto.subtle.importKey("raw", enc.encode(password), "PBKDF2", false, ["deriveBits"]);
  const bits = await crypto.subtle.deriveBits({ name: "PBKDF2", hash: "SHA-256", salt: enc.encode(salt), iterations: 100000 }, key, 256);
  return b64url(bits);
}
function safeEqual(a, b) {
  const x = String(a || ""), y = String(b || "");
  if (x.length !== y.length) return false;
  let d = 0; for (let i = 0; i < x.length; i++) d |= x.charCodeAt(i) ^ y.charCodeAt(i);
  return d === 0;
}
function getCookie(req, name) {
  const m = (req.headers.get("cookie") || "").match(new RegExp("(?:^|; )" + name.replace(/[.*+?^${}()|[\]\\]/g, "\\$&") + "=([^;]*)"));
  return m ? decodeURIComponent(m[1]) : "";
}
function cookieStr(tok, maxAge) {
  return `${COOKIE}=${tok}; Path=/; HttpOnly; Secure; SameSite=Lax; Max-Age=${maxAge}`;
}
const clearCookie = `${COOKIE}=; Path=/; HttpOnly; Secure; SameSite=Lax; Max-Age=0`;
async function hmacHex(secret, payload) {
  const key = await crypto.subtle.importKey("raw", enc.encode(secret), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  const sig = await crypto.subtle.sign("HMAC", key, enc.encode(payload));
  return [...new Uint8Array(sig)].map((b) => b.toString(16).padStart(2, "0")).join("");
}
async function verifyStripeSignature(payload, header, secret, toleranceSec = 300) {
  if (!header || !secret) return false;
  const parts = Object.fromEntries(header.split(",").map((x) => x.split("=").map((s) => s.trim())));
  const t = parts.t, v1 = (header.split(",").filter((x) => x.trim().startsWith("v1=")).map((x) => x.trim().slice(3)));
  if (!t || !v1.length) return false;
  if (Math.abs(Date.now() / 1000 - Number(t)) > toleranceSec) return false;
  const expected = await hmacHex(secret, `${t}.${payload}`);
  return v1.some((s) => safeEqual(s, expected));
}
function csvCell(v) {
  let s = v == null ? "" : String(v);
  if (/^[=+\-@\t\r]/.test(s)) s = "'" + s;
  return '"' + s.replace(/"/g, '""') + '"';
}
function formEncode(obj, prefix, out = []) {
  for (const [k, v] of Object.entries(obj)) {
    if (v === undefined || v === null) continue;
    const key = prefix ? `${prefix}[${k}]` : k;
    if (typeof v === "object") formEncode(v, key, out);
    else out.push(`${encodeURIComponent(key)}=${encodeURIComponent(v)}`);
  }
  return out.join("&");
}
async function stripe(env, method, path, params) {
  const key = env.STRIPE_SECRET_KEY || "";
  if ((env.STRIPE_MODE || "test") === "test" && !/^(sk|rk)_test_/.test(key)) throw new Error("Stripe test mode requires a test key");
  const body = params ? formEncode(params) : undefined;
  const res = await fetch(`https://api.stripe.com/v1/${path}`, {
    method, headers: { authorization: `Bearer ${key}`, "content-type": "application/x-www-form-urlencoded", "stripe-version": "2024-06-20" },
    body: method === "GET" ? undefined : body,
  });
  const data = await res.json();
  if (!res.ok) throw new Error(`Stripe ${res.status}: ${data.error && data.error.message}`);
  return data;
}
async function stripeLive(env, method, path, params) {
  const key = env.STRIPE_LIVE_SECRET_KEY || "";
  if (!/^(sk|rk)_live_/.test(key)) throw new Error("Live Stripe key is not configured");
  const res = await fetch(`https://api.stripe.com/v1/${path}`, {
    method, headers: { authorization: `Bearer ${key}`, "content-type": "application/x-www-form-urlencoded", "stripe-version": "2024-06-20" },
    body: method === "GET" ? undefined : (params ? formEncode(params) : undefined),
  });
  const data = await res.json();
  if (!res.ok) throw new Error(`Stripe live ${res.status}: ${data.error && data.error.message}`);
  return data;
}
const emailOn = (env) => env.EMAIL_SENDING_ENABLED === "true" && !!env.RESEND_API_KEY;
async function sendMail(env, to, subject, text) {
  if (!emailOn(env)) {
    await env.DB.prepare("INSERT INTO outbox (to_email,subject,body,status) VALUES (?,?,?,?)").bind(to, subject, text, "not_sent_email_off").run();
    await env.DB.prepare("DELETE FROM outbox WHERE created_at < datetime('now','-2 days')").run();
    return { sent: false };
  }
  const res = await fetch("https://api.resend.com/emails", {
    method: "POST", headers: { authorization: `Bearer ${env.RESEND_API_KEY}`, "content-type": "application/json" },
    body: JSON.stringify({ from: env.EMAIL_FROM, to: [to], subject, text }),
  });
  await env.DB.prepare("INSERT INTO outbox (to_email,subject,body,status) VALUES (?,?,?,?)").bind(to, subject, "[sent via Resend, body not stored]", res.ok ? "sent" : "failed").run();
  return { sent: res.ok };
}
async function readJson(req) { try { const t = await req.text(); if (t.length > 100000) return null; return t ? JSON.parse(t) : {}; } catch { return null; } }

async function rateLimit(env, key, max, windowSec) {
  const now = Math.floor(Date.now() / 1000);
  const row = await env.DB.prepare("SELECT n, window_start FROM rate_limits WHERE k=?").bind(key).first();
  if (!row || now - row.window_start > windowSec) { await env.DB.prepare("INSERT INTO rate_limits (k,n,window_start) VALUES (?,1,?) ON CONFLICT(k) DO UPDATE SET n=1, window_start=excluded.window_start").bind(key, now).run(); return true; }
  if (row.n >= max) return false;
  await env.DB.prepare("UPDATE rate_limits SET n=n+1 WHERE k=?").bind(key).run(); return true;
}
const limited = () => err(429, "Too many attempts. Please wait a few minutes and try again.");

async function currentUser(env, req) {
  const tok = getCookie(req, COOKIE); if (!tok) return null;
  return await env.DB.prepare("SELECT u.* FROM sessions s JOIN users u ON u.id=s.user_id WHERE s.token_hash=? AND s.expires_at>?").bind(await sha256(tok), nowIso()).first();
}
async function newSessionCookie(env, userId) {
  const tok = randomToken(); const exp = new Date(Date.now() + SESSION_DAYS * 86400000).toISOString();
  await env.DB.prepare("INSERT INTO sessions (token_hash,user_id,expires_at) VALUES (?,?,?)").bind(await sha256(tok), userId, exp).run();
  return cookieStr(tok, SESSION_DAYS * 86400);
}
async function access(env, u) {
  const sub = await env.DB.prepare("SELECT plan,interval,status,current_period_end,cancel_at_period_end FROM subscriptions WHERE user_id=? AND plan NOT LIKE 'inv_%' ORDER BY CASE WHEN status IN ('active','trialing','past_due') THEN 0 ELSE 1 END, updated_at DESC LIMIT 1").bind(u.id).first();
  const subActive = !!(sub && ACTIVE.includes(sub.status) && PLANS[sub.plan]);
  // Free forever: no trial. Accounts without an active paid or invite (comp) subscription stay on the Free plan with usage limits.
  const plan = subActive ? sub.plan : "free";
  return { plan, plan_name: PLANS[plan].name, trial: false, trial_ends_at: null, subscription: sub || null, subscribed: subActive, limits: PLANS[plan] };
}
async function invAccess(env, u) {
  if (!u) return { level: 0, plan: null };
  const rows = (await env.DB.prepare("SELECT plan,status,current_period_end FROM subscriptions WHERE user_id=? AND plan LIKE 'inv_%'").bind(u.id).all()).results || [];
  let best = { level: 0, plan: null };
  for (const r of rows) if (ACTIVE.includes(r.status) && INV_PLANS[r.plan] && INV_PLANS[r.plan].level > best.level) best = { level: INV_PLANS[r.plan].level, plan: r.plan, current_period_end: r.current_period_end };
  return best;
}
let INV = null, INV_AT = 0;
async function loadInvestors(env) {
  if (INV && Date.now() - INV_AT < 600000) return INV;
  const rows = (await env.DB.prepare("SELECT data FROM inv_data ORDER BY k").all()).results || [];
  if (!rows.length) return { updated: null, items: [] };
  INV = JSON.parse(rows.map((r) => r.data).join("")); INV_AT = Date.now();
  return INV;
}
const INV_CONTACT_KEYS = ["em", "emsrc", "ph", "pem"];
function invRow(r, level) {
  if (level >= 2) return r;
  const o = { ...r };
  o.has_em = !!(r.em && r.em.length); o.has_ph = !!r.ph;
  for (const k of INV_CONTACT_KEYS) delete o[k];
  return o;
}
async function investorsApi(req, env, url, u) {
  const p = url.pathname, m = req.method;
  const ia = await invAccess(env, u);
  if (p === "/api/investors/access" && m === "GET") return json({ signed_in: !!u, email: u ? u.email : null, level: ia.level, plan: ia.plan, plans: INV_PLANS, stripe_mode: invLive(env) ? "live" : (env.STRIPE_MODE || "test") });
  if (!u) return err(401, "Please sign in.");
  if (p === "/api/investors/db" && m === "GET") {
    if (ia.level < 1) return json({ error: "The full investor database is a paid feature.", upgrade: true, level: 0 }, 402);
    const d = await loadInvestors(env);
    return new Response(JSON.stringify({ updated: d.updated, level: ia.level, plan: ia.plan, items: d.items.map((r) => invRow(r, ia.level)) }), { status: 200, headers: { "content-type": "application/json; charset=utf-8", "cache-control": "private, no-store" } });
  }
  if (p === "/api/investors/export" && m === "POST") {
    if (ia.level < 2) return json({ error: "CSV export with emails is on the Investor Contacts plan.", upgrade: true, level: ia.level }, 402);
    if (!(await rateLimit(env, "invexp:" + u.id, 30, 3600))) return limited();
    const b = await readJson(req) || {};
    const d = await loadInvestors(env);
    const want = Array.isArray(b.ids) ? new Set(b.ids.slice(0, 20000).map(String)) : null;
    const rows = d.items.filter((r) => !want || want.has(String(r.id)));
    const cols = [["Name", (r) => r.n], ["Entity", (r) => r.e], ["Type", (r) => (r.ty || []).join("; ")], ["Title", (r) => r.title || ""], ["Firm", (r) => r.firm || ""],
      ["Email", (r) => (r.em || []).join("; ")], ["Email source", (r) => r.emsrc || ""], ["Phone", (r) => r.ph || ""], ["Website", (r) => r.w || ""],
      ["Contact or pitch links", (r) => (r.cf || []).map((l) => l.u).join(" ")], ["X", (r) => (r.x ? "https://x.com/" + r.x : "")],
      ["City", (r) => r.ci || ""], ["State", (r) => r.st || ""], ["Region", (r) => r.rg || ""], ["Sectors", (r) => (r.sec || []).join("; ")],
      ["Stages", (r) => (r.stg || []).join("; ")], ["Invests pre-revenue", (r) => r.pr || ""], ["Check size", (r) => r.cs || ""],
      ["Background", (r) => (r.bg || []).join("; ")], ["Bootstrapper-friendly", (r) => (r.bf ? "Yes" : "")], ["Solo-founder-friendly", (r) => (r.sf ? "Yes" : "")], ["Last checked", (r) => r.ver || ""]];
    const out = [cols.map((c) => csvCell(c[0])).join(",")].concat(rows.map((r) => cols.map((c) => csvCell(c[1](r))).join(",")));
    return new Response(out.join("\r\n") + "\r\n", { status: 200, headers: { "content-type": "text/csv; charset=utf-8", "content-disposition": 'attachment; filename="launchedtoday-investor-database.csv"', "cache-control": "private, no-store", ...SEC_HEADERS } });
  }
  return err(404, "Not found.");
}
function upgrade(feature, acc, msg) { return json({ error: msg, upgrade: true, feature, plan: acc.plan }, 402); }

let DATA = null;
async function loadData(env, req) {
  if (DATA && DATA.companies) return DATA;
  const base = env.APP_URL || "https://launchedtodayusa.com";
  const res = await fetch(base + "/app-data.json", { headers: { "user-agent": "LaunchedTodayUSA-api daniel@drvstaffing.com" } });
  if (!res.ok) return { companies: [], founders: [], generated: null };
  DATA = await res.json();
  return DATA;
}
function publicCompany(c, acc) {
  const row = {
    id: c.id, slug: c.slug, name: c.name, type: c.type, date: c.date, state: c.state, city: c.city,
    industry: c.industry, source: c.source, cik: c.cik, year: c.year, entity_type: c.entity_type,
    jurisdiction: c.jurisdiction, website: c.website, url: c.url, filing_index: c.filing_index,
    officers: (c.officers || []).map((o) => ({ name: o.name, roles: o.roles, slug: o.slug })),
  };
  if (acc && acc.limits.history) {
    row.amount = c.amount; row.sold = c.sold; row.exemptions = c.exemptions; row.securities = c.securities;
    row.revenue = c.revenue; row.first_sale = c.first_sale;
  } else if (c.type === "raise") {
    row.has_offering_amount = !!(c.amount && String(c.amount).trim());
    row.has_sold_amount = c.sold != null && c.sold !== "";
  }
  if (acc && acc.limits.contacts) {
    row.phone = c.phone || ""; row.email = c.email || "";
    if (c.phone) row.phone_source = "Issuer phone as listed on the SEC Form D";
    if (c.email) row.email_source = "Email as listed in the public record";
  } else {
    row.has_phone = !!c.phone; row.has_email = !!c.email;
  }
  return row;
}
function matchCompany(c, q, industry, state, kind) {
  if (industry && (c.industry || "") !== industry) return false;
  if (state && (c.state || "") !== state) return false;
  if (kind === "launch" && c.type !== "launch") return false;
  if (kind === "raise" && c.type !== "raise") return false;
  if (q) {
    const hay = [c.name, c.city, c.state, c.industry, c.cik, ...(c.officers || []).map((o) => o.name)].join(" ").toLowerCase();
    if (!hay.includes(q.toLowerCase())) return false;
  }
  return true;
}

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

// Referral test layer (Dec 6, 2026): wraps the default export; see /workspace/referral-test/README.md
const __siteDefault = {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (url.pathname.startsWith("/api/admin/invites")) { const r = await inviteAdmin(request, url, d1Store(env.DB), env.INVITE_ADMIN_TOKEN); if (r) return r; }
    if (url.pathname === "/signup/password" || url.pathname === "/signup/password/") {
      const r = await handleSetPasswordPage(request, env, url);
      if (r) return withSec(withFunnelCsp(r));
    }
    if (url.pathname === "/unsubscribe" || url.pathname === "/unsubscribe/") {
      const r = await handleUnsubscribePage(request, env, url);
      if (r) return withSec(r);
    }
    if (url.pathname === "/signup" || url.pathname === "/signup/" || url.pathname === "/signup/join") {
      const r = await handleSignupRoute(request, url, {
        extraHead: '<script src="/assets/funnel.js" defer></script><script src="/assets/amplitude.js" defer></script>',
        store: d1Store(env.DB), brand: "LaunchedToday USA", accent: "#1d4ed8", fallback: "/register/", afterSignup: "/app/",
        blurb: "You were invited to use LaunchedToday USA with the Pro plan and the Investor Database, free. No card is needed.",
        freeBlurb: "Create a free account to save searches and track new US startups. Your free account includes the daily list of new US startups by email. Email and password only, no card.",
        fields: [{ name: "email", label: "Email", type: "email", required: true, autocomplete: "email" }, { name: "password", label: "Password (10+ characters)", type: "password", required: true, minlength: 10, autocomplete: "new-password" }],
        terms: 'I agree to the <a href="/terms/">Terms</a> and <a href="/privacy/">Privacy Policy</a>.',
        create: (rq, f, code) => api(new Request(new URL("/api/auth/register", url.origin), { method: "POST", headers: { "content-type": "application/json", origin: url.origin, "cf-connecting-ip": ipOf(rq) }, body: JSON.stringify({ email: f.email, password: f.password, accept_terms: true, invite: code }) }), env, new URL("/api/auth/register", url.origin)),
      });
      if (r) return withSec(withFunnelCsp(r));
    }
    if ((request.method === "GET" || request.method === "HEAD") && COPY_PAGES.has(url.pathname) && !url.hostname.endsWith("workers.dev")) { // free forever: no trial wording; primary call to action is the free sign-up page
      const page = await fetch(request);
      if (request.method === "HEAD") return page; // HEAD has no body to rewrite: return the origin's status and headers (it used to fall through to the 404 below)
      const ct = page.headers.get("content-type") || "";
      if (!page.ok || !/html|javascript/.test(ct)) return page;
      let txt = await page.text();
      for (const [a, b] of FREE_COPY) txt = txt.split(a).join(b);
      const h = new Headers(page.headers); h.delete("content-length"); h.delete("etag");
      let out = new Response(txt, { status: page.status, headers: h });
      if (url.pathname === "/") out = new HTMLRewriter().on('a[href="/register/"]', { element(e) { e.setAttribute("href", "/signup"); e.setInnerContent("Sign up free"); } }).transform(out);
      return out;
    }
    if (url.pathname === "/api/health" || url.pathname.startsWith("/api/")) {
      try { return withSec(await api(request, env, url)); }
      catch (e) { console.log("error", url.pathname, e && e.message); return withSec(err(500, "Something went wrong. Please try again.")); }
    }
    return new Response("LaunchedToday USA API. Use https://launchedtodayusa.com/api/.", { status: 404, headers: { "content-type": "text/plain; charset=utf-8" } });
  },
};


async function newsletterSubscribe(req, env) {
  const ct = req.headers.get("content-type") || "";
  let email = "", source = "form", honey = "", next = "";
  if (ct.includes("application/json")) {
    const b = await readJson(req); if (!b) return err(400, "Invalid request.");
    email = String(b.email || ""); source = String(b.source || "api");
  } else {
    const raw = await req.text();
    const p = new URLSearchParams(raw);
    email = p.get("email") || ""; source = p.get("source") || "form"; honey = p.get("_honey") || ""; next = p.get("_next") || "";
  }
  const thanks = "https://launchedtodayusa.com/subscribe/thanks/";
  const allowedNext = (u) => { try { const x = new URL(u, "https://launchedtodayusa.com"); return x.origin === "https://launchedtodayusa.com" && x.pathname.startsWith("/subscribe/thanks"); } catch { return false; } };
  const dest = allowedNext(next) ? next : thanks;
  const doneForm = () => Response.redirect(dest, 303);
  const doneJson = () => json({ ok: true });
  const okRes = () => ct.includes("application/json") ? doneJson() : doneForm();
  if (honey && honey.trim()) return okRes();
  email = String(email).trim().toLowerCase();
  if (!EMAIL_RE.test(email)) return err(400, "Please enter a valid email address.");
  if (!(await rateLimit(env, "news:" + ipOf(req), 20, 3600))) return limited();
  if (!(await rateLimit(env, "newse:" + email, 8, 3600))) return limited();
  try {
    await env.DB.prepare("INSERT INTO newsletter_signups (email, source, created_at) VALUES (?, ?, datetime('now')) ON CONFLICT(email) DO NOTHING").bind(email, String(source).slice(0, 80)).run();
  } catch (e) {
    console.log("newsletter insert", e && e.message);
    return err(500, "Could not save that address. Please try again.");
  }
  return okRes();
}

let schemaReady = false;
async function ensureUserExtras(env) {
  if (schemaReady) return;
  try { await env.DB.prepare("ALTER TABLE users ADD COLUMN password_pending INTEGER NOT NULL DEFAULT 0").run(); } catch { /* already present */ }
  try { await env.DB.prepare("ALTER TABLE newsletter_signups ADD COLUMN unsub_token TEXT").run(); } catch { /* already present */ }
  try { await env.DB.prepare("ALTER TABLE newsletter_signups ADD COLUMN unsub_at TEXT").run(); } catch { /* already present */ }
  try { await env.DB.prepare("CREATE UNIQUE INDEX IF NOT EXISTS idx_newsletter_unsub_token ON newsletter_signups(unsub_token)").run(); } catch { /* already present */ }
  schemaReady = true;
}

async function addToDailyList(env, email, source) {
  await ensureUserExtras(env);
  const tok = randomToken(18);
  try {
    await env.DB.prepare("INSERT INTO newsletter_signups (email, source, created_at, unsub_token) VALUES (?, ?, datetime('now'), ?) ON CONFLICT(email) DO NOTHING").bind(email, String(source || "account-signup").slice(0, 80), tok).run();
    await env.DB.prepare("UPDATE newsletter_signups SET unsub_token=? WHERE email=? AND (unsub_token IS NULL OR unsub_token='')").bind(tok, email).run();
  } catch (e) {
    console.log("addToDailyList", e && e.message);
  }
}

async function sendSetPasswordMail(env, u) {
  const tok = randomToken(24);
  await env.DB.prepare("INSERT INTO tokens (token_hash,user_id,purpose,expires_at) VALUES (?,?,?,?)").bind(await sha256(tok), u.id, "setpw", new Date(Date.now() + 24 * 3600000).toISOString()).run();
  await sendMail(env, u.email, "Finish your LaunchedToday USA account", `Finish your LaunchedToday USA account and set a password:\n${env.APP_URL}/signup/password?t=${tok}\n\nYour free account includes the daily list of new US startups by email. This link expires in 24 hours. If you did not ask for this, you can ignore the email.`);
}

async function registerEmailOnly(req, env, b, wantsJson) {
  await ensureUserExtras(env);
  const ip = ipOf(req);
  const email = clip(b && b.email, 254).toLowerCase();
  if (!EMAIL_RE.test(email)) return err(400, "Enter a valid email.");
  if (b && b.accept_terms === false) return err(400, "Please accept the Terms and Privacy Policy.");
  if (!(await rateLimit(env, "reg:" + ip, 20, 3600))) return limited();
  if (!(await rateLimit(env, "rege:" + email, 8, 3600))) return limited();
  const existing = await env.DB.prepare("SELECT * FROM users WHERE email=?").bind(email).first();
  if (existing) {
    await addToDailyList(env, email, "account-signup");
    if (existing.password_pending) {
      const headers = { "set-cookie": await newSessionCookie(env, existing.id) };
      if (emailOn(env)) await sendSetPasswordMail(env, { id: existing.id, email: existing.email });
      return wantsJson
        ? json({ ok: true, next: "/signup/password", pending: true, email_sending: emailOn(env) }, 200, headers)
        : new Response(null, { status: 303, headers: { location: "/signup/password", ...headers } });
    }
    return err(409, "That email already has an account. Sign in or reset your password.");
  }
  const salt = randomToken(16);
  const pw = randomToken(24);
  const admins = String(env.ADMIN_EMAILS || "").toLowerCase().split(",").map((x) => x.trim()).filter(Boolean);
  const verified = !emailOn(env) ? 1 : 0;
  const r = await env.DB.prepare("INSERT INTO users (email,pw,salt,trial_ends_at,is_admin,email_verified,password_pending) VALUES (?,?,?,?,?,?,1)").bind(email, await hashPassword(pw, salt), salt, null, admins.includes(email) ? 1 : 0, verified).run();
  const u = { id: r.meta.last_row_id, email };
  await addToDailyList(env, email, "account-signup");
  await sendSetPasswordMail(env, u);
  const headers = { "set-cookie": await newSessionCookie(env, u.id) };
  return wantsJson
    ? json({ ok: true, next: "/signup/password", pending: true, email_sending: emailOn(env) }, 201, headers)
    : new Response(null, { status: 303, headers: { location: "/signup/password", ...headers } });
}

async function setPasswordApi(req, env, b) {
  const u = await currentUser(env, req);
  if (!u) return err(401, "Please sign in to set your password.");
  const pw = String(b && b.password || "");
  if (pw.length < 10 || pw.length > 200) return err(400, "Password must be 10 to 200 characters.");
  await ensureUserExtras(env);
  const salt = randomToken(16);
  await env.DB.prepare("UPDATE users SET pw=?, salt=?, password_pending=0, email_verified=1 WHERE id=?").bind(await hashPassword(pw, salt), salt, u.id).run();
  return json({ ok: true, next: "/app/" });
}

function accountShellPage({ title, body, extraHead = "" }) {
  return `<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex,nofollow"><meta name="referrer" content="same-origin"><title>${escHtml(title)} | LaunchedToday USA</title>
<style>*{box-sizing:border-box}body{margin:0;font:16px/1.5 system-ui,-apple-system,Segoe UI,Roboto,sans-serif;background:#f4f6fa;color:#111827;display:flex;min-height:100vh;align-items:center;justify-content:center;padding:20px}.card{background:#fff;border:1px solid #e5e7eb;border-radius:14px;max-width:440px;width:100%;padding:28px;box-shadow:0 8px 30px rgba(0,0,0,.06)}h1{font-size:22px;margin:0 0 6px}p{margin:0 0 14px;color:#4b5563}label{display:block;font-weight:600;font-size:14px;margin:12px 0 4px}input[type=password]{width:100%;padding:10px 12px;border:1px solid #cbd5e1;border-radius:8px;font:inherit}button{margin-top:18px;width:100%;background:#2563eb;color:#fff;border:0;border-radius:8px;padding:12px;font:600 16px system-ui;cursor:pointer}.err{background:#fef2f2;color:#b91c1c;border:1px solid #fecaca;border-radius:8px;padding:10px 12px;margin:0 0 12px;font-size:14px}.small{font-size:12px;color:#6b7280;margin-top:14px}a{color:#2563eb}</style>${extraHead}</head><body><main class="card">${body}</main></body></html>`;
}

function escHtml(s) {
  return String(s ?? "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
}

function htmlPage(body, status = 200, extraHeaders = {}) {
  return new Response(body, { status, headers: { "content-type": "text/html; charset=utf-8", "cache-control": "no-store", ...extraHeaders } });
}

async function lookupSetPwToken(env, tok) {
  if (!tok) return null;
  const row = await env.DB.prepare("SELECT * FROM tokens WHERE token_hash=? AND purpose='setpw' AND used=0 AND expires_at>?").bind(await sha256(tok), nowIso()).first();
  if (!row) return null;
  const u = await env.DB.prepare("SELECT * FROM users WHERE id=?").bind(row.user_id).first();
  return u ? { u, row } : null;
}

function setPasswordHtml({ error, email, token, signedOut }) {
  const err = error ? `<div class="err" role="alert">${escHtml(error)}</div>` : "";
  if (signedOut) {
    return accountShellPage({ title: "Set your password", body: `<h1>Set your password</h1>${err}<p>Sign in if you already finished your account, or enter your email on the <a href="/">homepage</a> to get a new link.</p><p class="small"><a href="/login/">Sign in</a></p>` });
  }
  return accountShellPage({
    title: "Set your password",
    extraHead: '<script src="/assets/funnel.js" defer></script><script src="/assets/amplitude.js" defer></script>',
    body: `<h1>Set your password</h1><p>Your free account is ready${email ? " for " + escHtml(email) : ""}. Choose a password (at least 10 characters) to finish signing up. The daily list is already included.</p>${err}<form id="f" method="post" action="/signup/password">${token ? `<input type="hidden" name="t" value="${escHtml(token)}">` : ""}<label for="password">Password</label><input id="password" name="password" type="password" autocomplete="new-password" minlength="10" required><button type="submit">Save password and continue</button></form><p class="small"><a href="/app/">Skip for now</a> — you can set a password later.</p>`
  });
}

async function handleSetPasswordPage(req, env, url) {
  await ensureUserExtras(env);
  let u = await currentUser(env, req);
  const t = String(url.searchParams.get("t") || "");
  let setCookie = null;
  if (!u && t) {
    const found = await lookupSetPwToken(env, t);
    if (found) { u = found.u; setCookie = await newSessionCookie(env, u.id); }
  }
  const headers = setCookie ? { "set-cookie": setCookie } : {};
  if (req.method === "GET" || req.method === "HEAD") {
    if (!u) return htmlPage(setPasswordHtml({ signedOut: true, error: t ? "That link is invalid or has expired. Enter your email on the homepage to get a new one." : "" }), t ? 400 : 200, headers);
    return htmlPage(setPasswordHtml({ email: u.email, token: t }), 200, headers);
  }
  if (req.method !== "POST") return new Response("Method not allowed", { status: 405 });
  if (!originOk(req, url, [env.APP_URL, "https://launchedtodayusa.com"].filter(Boolean))) {
    return htmlPage(setPasswordHtml({ error: "Your browser blocked this request. Reload and try again.", email: u && u.email, token: t, signedOut: !u }), 403, headers);
  }
  const form = await req.formData().catch(() => null);
  if (!u && form) {
    const found = await lookupSetPwToken(env, String(form.get("t") || t || ""));
    if (found) { u = found.u; setCookie = await newSessionCookie(env, u.id); }
  }
  if (!u) return htmlPage(setPasswordHtml({ signedOut: true, error: "Sign in, or enter your email on the homepage to finish your account." }), 401);
  const pw = String((form && form.get("password")) || "");
  if (pw.length < 10 || pw.length > 200) return htmlPage(setPasswordHtml({ error: "Password must be 10 to 200 characters.", email: u.email, token: t }), 400, headers);
  const salt = randomToken(16);
  await env.DB.prepare("UPDATE users SET pw=?, salt=?, password_pending=0, email_verified=1 WHERE id=?").bind(await hashPassword(pw, salt), salt, u.id).run();
  if (t) {
    try { await env.DB.prepare("UPDATE tokens SET used=1 WHERE token_hash=? AND purpose='setpw'").bind(await sha256(t)).run(); } catch { /* optional */ }
  }
  const h = new Headers({ location: "/app/", "cache-control": "no-store" });
  if (setCookie) h.set("set-cookie", setCookie);
  return new Response(null, { status: 303, headers: h });
}

async function newsletterUnsubscribe(req, env, url) {
  await ensureUserExtras(env);
  let tok = url.searchParams.get("t") || "";
  if (req.method === "POST") {
    const ct = req.headers.get("content-type") || "";
    if (ct.includes("application/json")) {
      const b = await readJson(req); if (b && b.t) tok = String(b.t);
    } else {
      const raw = await req.text();
      tok = new URLSearchParams(raw).get("t") || tok;
    }
  }
  tok = String(tok || "").trim();
  if (!tok) return err(400, "Missing unsubscribe token.");
  const row = await env.DB.prepare("SELECT * FROM newsletter_signups WHERE unsub_token=?").bind(tok).first();
  if (!row) return err(404, "That unsubscribe link is invalid or has already been used.");
  await env.DB.prepare("UPDATE newsletter_signups SET unsub_at=datetime('now') WHERE unsub_token=? AND unsub_at IS NULL").bind(tok).run();
  return json({ ok: true, unsubscribed: true });
}

async function handleUnsubscribePage(req, env, url) {
  await ensureUserExtras(env);
  const tok = String(url.searchParams.get("t") || "").trim();
  const page = (title, msg, status = 200) => htmlPage(accountShellPage({ title, body: `<h1>${escHtml(title)}</h1><p>${msg}</p><p class="small"><a href="/">Back to LaunchedToday USA</a></p>` }), status);
  if (!tok) return page("Unsubscribe", "That unsubscribe link is missing. If you have a daily-list email, use the link in the footer.", 400);
  const row = await env.DB.prepare("SELECT * FROM newsletter_signups WHERE unsub_token=?").bind(tok).first();
  if (!row) return page("Unsubscribe", "That unsubscribe link is invalid or has already been used.", 404);
  if (req.method === "POST" || req.method === "GET") {
    await env.DB.prepare("UPDATE newsletter_signups SET unsub_at=datetime('now') WHERE unsub_token=? AND unsub_at IS NULL").bind(tok).run();
    return page("Unsubscribed", "You're unsubscribed from the LaunchedToday USA daily list. You can subscribe again any time from the homepage.");
  }
  return new Response("Method not allowed", { status: 405 });
}

async function api(req, env, url) {
  const p = url.pathname, m = req.method;
  if (p === "/api/health" && m === "GET") return json({ ok: true, stripe_mode: fdLive(env) ? "live" : (env.STRIPE_MODE || "test"), email_sending: emailOn(env) });
  if (p === "/api/plans" && m === "GET") return json({ plans: PLANS, trial_days: 0, stripe_mode: fdLive(env) ? "live" : (env.STRIPE_MODE || "test"), email_sending: emailOn(env), annual_note: "Annual = 10 months' price (2 months free)" });
  if (p === "/api/stripe/webhook" && m === "POST") return webhook(req, env);
  if (p === "/api/billing/webhook" && m === "POST") return liveWebhook(req, env);

  if (p.startsWith("/api/v1/")) return apiV1(req, env, url);

  if (m !== "GET" && m !== "HEAD") {
    if (!originOk(req, url, [env.APP_URL, "https://launchedtodayusa.com"].filter(Boolean))) return err(403, "Your browser blocked this request. Reload the page and try again.");
  }
  if (p.startsWith("/api/auth/")) return auth(req, env, url);
  if (p === "/api/newsletter/subscribe" && m === "POST") return newsletterSubscribe(req, env);
  if (p === "/api/newsletter/unsubscribe" && (m === "GET" || m === "POST")) return newsletterUnsubscribe(req, env, url);
  if (p.startsWith("/api/investors/")) return investorsApi(req, env, url, await currentUser(env, req));

  const u = await currentUser(env, req);
  if (!u) return err(401, "Please sign in.");
  const acc = await access(env, u);
  const lim = acc.limits;

  if (p === "/api/me" && m === "GET") return json({ user: { email: u.email, email_verified: !!u.email_verified, is_admin: !!u.is_admin, created_at: u.created_at, has_customer: !!u.stripe_customer_id }, access: acc, email_sending: emailOn(env), stripe_mode: fdLive(env) ? "live" : (env.STRIPE_MODE || "test") });
  if (p === "/api/account" && m === "DELETE") {
    const b = await readJson(req); if (!b) return err(400, "Bad request");
    if (!(await rateLimit(env, "del:" + u.id, 5, 900))) return limited();
    if (!safeEqual(await hashPassword(String(b.password || ""), u.salt), u.pw)) return err(400, "Password is incorrect.");
    if (u.stripe_live_customer_id && invLive(env)) {
      // Never leave a live subscription billing after the account is gone.
      try {
        const subs = await stripeLive(env, "GET", `subscriptions?customer=${encodeURIComponent(u.stripe_live_customer_id)}&status=all&limit=20`);
        for (const sb of subs.data || []) if (["active", "trialing", "past_due", "unpaid", "incomplete"].includes(sb.status)) await stripeLive(env, "DELETE", `subscriptions/${sb.id}`);
      } catch (e) { console.log("live cancel failed", e && e.message); return err(502, "Could not cancel your Investor Database subscription. Nothing was deleted. Please try again or contact us."); }
    }
    await env.DB.batch([
      env.DB.prepare("DELETE FROM sessions WHERE user_id=?").bind(u.id),
      env.DB.prepare("DELETE FROM tokens WHERE user_id=?").bind(u.id),
      env.DB.prepare("DELETE FROM saved_searches WHERE user_id=?").bind(u.id),
      env.DB.prepare("DELETE FROM alert_prefs WHERE user_id=?").bind(u.id),
      env.DB.prepare("DELETE FROM api_keys WHERE user_id=?").bind(u.id),
      env.DB.prepare("DELETE FROM api_usage WHERE user_id=?").bind(u.id),
      env.DB.prepare("DELETE FROM subscriptions WHERE user_id=?").bind(u.id),
      env.DB.prepare("DELETE FROM users WHERE id=?").bind(u.id),
    ]);
    return json({ ok: true, deleted: true }, 200, { "set-cookie": clearCookie });
  }

  if (p === "/api/search" && m === "GET") return searchApi(req, env, url, acc);
  if (p === "/api/filings/history" && m === "GET") {
    if (!lim.history) return upgrade("history", acc, "Full Form D details and filing history are on the Pro plan.");
    const cik = clip(url.searchParams.get("cik"), 20);
    if (!cik) return err(400, "Enter a CIK.");
    const data = await loadData(env, req);
    const rows = data.companies.filter((c) => c.cik && String(c.cik) === cik).sort((a, b) => (b.date || "").localeCompare(a.date || ""));
    return json({ cik, filings: rows.map((c) => publicCompany(c, acc)) });
  }
  if (p === "/api/founders/contacts" && m === "GET") {
    if (!lim.contacts) return upgrade("contacts", acc, "Public founder and issuer contact fields are on the Pro plan.");
    const slug = clip(url.searchParams.get("slug"), 200);
    const data = await loadData(env, req);
    const f = (data.founders || []).find((x) => x.slug === slug);
    if (!f) return err(404, "Founder not found.");
    const companies = (f.companies || []).map((fc) => {
      const c = data.companies.find((x) => x.slug === fc.slug) || {};
      return { slug: fc.slug, name: fc.name, date: fc.date, roles: fc.roles, state: fc.state, phone: c.phone || "", email: c.email || "", phone_source: c.phone ? "Issuer phone as listed on the SEC Form D" : "", email_source: c.email ? "Email as listed in the public record" : "" };
    });
    return json({ slug: f.slug, name: f.name, companies });
  }

  if (p === "/api/saved-searches" && m === "GET") {
    const rows = (await env.DB.prepare("SELECT * FROM saved_searches WHERE user_id=? ORDER BY id DESC").bind(u.id).all()).results;
    return json({ items: rows, limit: lim.saved_searches, plan: acc.plan });
  }
  if (p === "/api/saved-searches" && m === "POST") {
    const b = await readJson(req); if (!b) return err(400, "Bad request");
    const n = (await env.DB.prepare("SELECT COUNT(*) n FROM saved_searches WHERE user_id=?").bind(u.id).first()).n;
    if (n >= lim.saved_searches) return upgrade("saved_searches", acc, acc.plan === "free" ? `You have used all ${lim.saved_searches} saved searches on the free plan. Upgrade to Plus ($19 a month) for 25 saved searches, CSV export and digest preferences: https://launchedtodayusa.com/pricing/` : `Your ${acc.plan_name} plan includes ${lim.saved_searches} saved ${lim.saved_searches === 1 ? "search" : "searches"}. Upgrade to save more.`);
    const name = clip(b.name, 120) || "Untitled search";
    const r = await env.DB.prepare("INSERT INTO saved_searches (user_id,name,query,industry,state,kind) VALUES (?,?,?,?,?,?)")
      .bind(u.id, name, clip(b.query, 200), clip(b.industry, 80), clip(b.state, 2).toUpperCase(), clip(b.kind, 20)).run();
    return json({ item: await env.DB.prepare("SELECT * FROM saved_searches WHERE id=?").bind(r.meta.last_row_id).first() }, 201);
  }
  let sm = p.match(/^\/api\/saved-searches\/(\d+)$/);
  if (sm && m === "DELETE") {
    const r = await env.DB.prepare("DELETE FROM saved_searches WHERE id=? AND user_id=?").bind(Number(sm[1]), u.id).run();
    if (!r.meta.changes) return err(404, "Saved search not found.");
    return json({ ok: true });
  }

  if (p === "/api/export" && m === "POST") {
    if (!lim.export_rows) return upgrade("export", acc, "CSV export is on the Plus and Pro plans. Your free account is free forever; upgrade any time at https://launchedtodayusa.com/pricing/");
    const b = await readJson(req) || {};
    const data = await loadData(env, req);
    const q = clip(b.query, 200), industry = clip(b.industry, 80), state = clip(b.state, 2).toUpperCase(), kind = clip(b.kind, 20);
    let rows = data.companies.filter((c) => matchCompany(c, q, industry, state, kind));
    if (rows.length > lim.export_rows) rows = rows.slice(0, lim.export_rows);
    const cols = ["name", "type", "date", "city", "state", "industry", "cik", "slug"];
    if (lim.history) cols.push("amount", "sold", "exemptions", "securities");
    if (lim.contacts) cols.push("phone", "email");
    const header = cols.map(csvCell).join(",");
    const body = rows.map((c) => cols.map((k) => {
      let v = c[k];
      if (Array.isArray(v)) v = v.join("; ");
      return csvCell(v);
    }).join(",")).join("\r\n");
    return new Response(header + "\r\n" + body + "\r\n", { status: 200, headers: { "content-type": "text/csv; charset=utf-8", "content-disposition": 'attachment; filename="launchedtoday-usa.csv"', ...SEC_HEADERS } });
  }

  if (p === "/api/alerts" && m === "GET") {
    const row = await env.DB.prepare("SELECT * FROM alert_prefs WHERE user_id=?").bind(u.id).first();
    return json({ prefs: row || { industries: "", states: "", keywords: "", frequency: "daily", enabled: 1 }, email_sending: emailOn(env), allowed: !!lim.alerts });
  }
  if (p === "/api/alerts" && m === "POST") {
    if (!lim.alerts) return upgrade("alerts", acc, "Digest preferences are on the Plus and Pro plans.");
    const b = await readJson(req); if (!b) return err(400, "Bad request");
    await env.DB.prepare("INSERT INTO alert_prefs (user_id,industries,states,keywords,frequency,enabled,updated_at) VALUES (?,?,?,?,?,?,?) ON CONFLICT(user_id) DO UPDATE SET industries=excluded.industries, states=excluded.states, keywords=excluded.keywords, frequency=excluded.frequency, enabled=excluded.enabled, updated_at=excluded.updated_at")
      .bind(u.id, clip(b.industries, 400), clip(b.states, 200), clip(b.keywords, 400), b.frequency === "weekly" ? "weekly" : "daily", b.enabled === 0 ? 0 : 1, nowIso()).run();
    return json({ ok: true, email_sending: emailOn(env), note: emailOn(env) ? null : "Preferences are saved. Email delivery is off, so no digest will be sent yet." });
  }

  if (p === "/api/api-keys" && m === "GET") {
    if (!lim.api) return upgrade("api", acc, "API access is on the Pro plan.");
    const rows = (await env.DB.prepare("SELECT id,prefix,created_at,last_used_at FROM api_keys WHERE user_id=? ORDER BY id DESC").bind(u.id).all()).results;
    return json({ items: rows, daily_limit: lim.api_daily });
  }
  if (p === "/api/api-keys" && m === "POST") {
    if (!lim.api) return upgrade("api", acc, "API access is on the Pro plan.");
    const n = (await env.DB.prepare("SELECT COUNT(*) n FROM api_keys WHERE user_id=?").bind(u.id).first()).n;
    if (n >= 3) return err(400, "You can have up to 3 API keys. Delete one first.");
    const raw = "ltu_" + randomToken(24);
    const prefix = raw.slice(0, 10);
    await env.DB.prepare("INSERT INTO api_keys (user_id,token_hash,prefix) VALUES (?,?,?)").bind(u.id, await sha256(raw), prefix).run();
    return json({ key: raw, prefix, note: "Copy this key now. It will not be shown again." }, 201);
  }
  let km = p.match(/^\/api\/api-keys\/(\d+)$/);
  if (km && m === "DELETE") {
    if (!lim.api) return upgrade("api", acc, "API access is on the Pro plan.");
    const r = await env.DB.prepare("DELETE FROM api_keys WHERE id=? AND user_id=?").bind(Number(km[1]), u.id).run();
    if (!r.meta.changes) return err(404, "API key not found.");
    return json({ ok: true });
  }

  if (p === "/api/billing/checkout" && m === "POST") {
    const b = await readJson(req); if (!b) return err(400, "Bad request");
    const inv = INV_SELLABLE.includes(b.plan);
    const plan = b.plan === "plus" || b.plan === "pro" || inv ? b.plan : "";
    const interval = inv ? "month" : b.interval === "year" ? "year" : "month";
    const fdl = !inv && fdLive(env);
    const price = plan && (fdl ? livePriceId(env, plan, interval) : priceId(env, plan, interval));
    if (!price) return err(400, "Choose a plan.");
    if (inv) {
      // Investor Database plans are billed in LIVE mode. Form D plans below stay in TEST.
      if (!invLive(env)) return err(503, "Investor Database checkout is not available right now.");
      const lp = livePriceId(env, plan);
      if (!lp) return err(400, "Choose a plan.");
      const have = await invAccess(env, u);
      if (have.level >= INV_PLANS[plan].level) return err(409, "Your account already has this plan or a higher one. Use Manage billing to change or cancel it.");
      if (!(await rateLimit(env, "invco:" + u.id, 10, 3600))) return limited();
      let lcust = u.stripe_live_customer_id;
      if (!lcust) {
        const c = await stripeLive(env, "POST", "customers", { email: u.email, metadata: { app: "launchedtoday-usa", user_id: String(u.id), product: "investor-database" } });
        lcust = c.id;
        await env.DB.prepare("UPDATE users SET stripe_live_customer_id=? WHERE id=?").bind(lcust, u.id).run();
      }
      const lbase = env.APP_URL || url.origin;
      const ls = await stripeLive(env, "POST", "checkout/sessions", {
        mode: "subscription", customer: lcust, client_reference_id: String(u.id),
        "line_items[0][price]": lp, "line_items[0][quantity]": 1, allow_promotion_codes: "true",
        "metadata[app]": "launchedtoday-usa", "metadata[plan]": plan,
        "subscription_data[metadata][app]": "launchedtoday-usa", "subscription_data[metadata][plan]": plan,
        success_url: `${lbase}/investor-database/?checkout=success`, cancel_url: `${lbase}/investor-database/?checkout=cancel`,
      });
      return json({ url: ls.url });
    }
    if (fdl) {
      // Form D plans in LIVE mode: live customer, live price, live Checkout.
      if (!(await rateLimit(env, "fdco:" + u.id, 10, 3600))) return limited();
      let fcust = u.stripe_live_customer_id;
      if (!fcust) {
        const c = await stripeLive(env, "POST", "customers", { email: u.email, metadata: { app: "launchedtoday-usa", user_id: String(u.id) } });
        fcust = c.id;
        await env.DB.prepare("UPDATE users SET stripe_live_customer_id=? WHERE id=?").bind(fcust, u.id).run();
      }
      const fbase = env.APP_URL || url.origin;
      const fs = await stripeLive(env, "POST", "checkout/sessions", {
        mode: "subscription", customer: fcust, client_reference_id: String(u.id),
        "line_items[0][price]": price, "line_items[0][quantity]": 1, allow_promotion_codes: "true",
        "metadata[app]": "launchedtoday-usa", "metadata[plan]": plan,
        "subscription_data[metadata][app]": "launchedtoday-usa", "subscription_data[metadata][plan]": plan,
        success_url: `${fbase}/app/?checkout=success`, cancel_url: `${fbase}/pricing/?checkout=cancel`,
      });
      return json({ url: fs.url });
    }
    if (!(env.STRIPE_SECRET_KEY || "").startsWith("sk_test_")) return err(503, "Checkout is in test mode and is not ready yet.");
    let cust = u.stripe_customer_id;
    if (!cust) {
      const c = await stripe(env, "POST", "customers", { email: u.email, metadata: { app: "launchedtoday-usa", user_id: String(u.id) } });
      cust = c.id;
      await env.DB.prepare("UPDATE users SET stripe_customer_id=? WHERE id=?").bind(cust, u.id).run();
    }
    const base = env.APP_URL || url.origin;
    const s = await stripe(env, "POST", "checkout/sessions", {
      mode: "subscription", customer: cust, client_reference_id: String(u.id),
      "line_items[0][price]": price, "line_items[0][quantity]": 1, allow_promotion_codes: "true",
      success_url: `${base}/app/?checkout=success`, cancel_url: `${base}/pricing/?checkout=cancel`,
    });
    return json({ url: s.url });
  }
  if (p === "/api/billing/portal" && m === "POST") {
    const pb = await readJson(req);
    if (pb && pb.scope === "investors") {
      if (!invLive(env) || !u.stripe_live_customer_id) return err(400, "No investor billing account yet. Choose an Investor Database plan first.");
      const ps = await stripeLive(env, "POST", "billing_portal/sessions", { customer: u.stripe_live_customer_id, return_url: `${env.APP_URL || url.origin}/investor-database/` });
      return json({ url: ps.url });
    }
    if (fdLive(env)) {
      if (!u.stripe_live_customer_id) return err(400, "No billing account yet. Choose a paid plan first.");
      const fps = await stripeLive(env, "POST", "billing_portal/sessions", { customer: u.stripe_live_customer_id, return_url: `${env.APP_URL || url.origin}/app/` });
      return json({ url: fps.url });
    }
    if (!u.stripe_customer_id) return err(400, "No billing account yet. Choose a paid plan first.");
    const base = env.APP_URL || url.origin;
    const s = await stripe(env, "POST", "billingPortal/sessions", { customer: u.stripe_customer_id, return_url: `${base}/app/` });
    return json({ url: s.url });
  }

  return err(404, "Not found.");
}

async function searchApi(req, env, url, acc) {
  const data = await loadData(env, req);
  const q = clip(url.searchParams.get("q"), 200);
  const industry = clip(url.searchParams.get("industry"), 80);
  const state = clip(url.searchParams.get("state"), 2).toUpperCase();
  const kind = clip(url.searchParams.get("kind"), 20);
  const page = Math.max(0, Math.min(50, Number(url.searchParams.get("page")) || 0));
  const per = 25;
  const rows = data.companies.filter((c) => matchCompany(c, q, industry, state, kind));
  const slice = rows.slice(page * per, page * per + per).map((c) => publicCompany(c, acc));
  return json({ results: slice, total: rows.length, page, per_page: per, plan: acc.plan });
}

async function apiV1(req, env, url) {
  const raw = (req.headers.get("authorization") || "").replace(/^Bearer\s+/i, "") || req.headers.get("x-api-key") || "";
  if (!raw) return err(401, "Missing API key.");
  const keyRow = await env.DB.prepare("SELECT k.*, u.email FROM api_keys k JOIN users u ON u.id=k.user_id WHERE k.token_hash=?").bind(await sha256(raw)).first();
  if (!keyRow) return err(401, "Invalid API key.");
  const u = await env.DB.prepare("SELECT * FROM users WHERE id=?").bind(keyRow.user_id).first();
  const acc = await access(env, u);
  if (!acc.limits.api) return upgrade("api", acc, "API access is on the Pro plan.");
  const day = nowIso().slice(0, 10);
  const used = await env.DB.prepare("SELECT n FROM api_usage WHERE user_id=? AND day=?").bind(u.id, day).first();
  if ((used && used.n >= acc.limits.api_daily)) return err(429, `Daily API limit of ${acc.limits.api_daily} requests reached.`);
  await env.DB.prepare("INSERT INTO api_usage (user_id,day,n) VALUES (?,?,1) ON CONFLICT(user_id,day) DO UPDATE SET n=n+1").bind(u.id, day).run();
  await env.DB.prepare("UPDATE api_keys SET last_used_at=? WHERE id=?").bind(nowIso(), keyRow.id).run();
  const p = url.pathname, m = req.method;
  if (p === "/api/v1/search" && m === "GET") return searchApi(req, env, url, acc);
  if (p === "/api/v1/filings/history" && m === "GET") {
    const cik = clip(url.searchParams.get("cik"), 20);
    if (!cik) return err(400, "Enter a CIK.");
    const data = await loadData(env, req);
    const rows = data.companies.filter((c) => c.cik && String(c.cik) === cik).sort((a, b) => (b.date || "").localeCompare(a.date || ""));
    return json({ cik, filings: rows.map((c) => publicCompany(c, acc)) });
  }
  return err(404, "Not found.");
}

async function sendVerify(env, u) {
  const tok = randomToken(24);
  await env.DB.prepare("INSERT INTO tokens (token_hash,user_id,purpose,expires_at) VALUES (?,?,?,?)").bind(await sha256(tok), u.id, "verify", new Date(Date.now() + 3 * 86400000).toISOString()).run();
  await sendMail(env, u.email, "Confirm your LaunchedToday USA email", `Confirm your email for LaunchedToday USA:\n${env.APP_URL}/verify/?t=${tok}\n\nThis link expires in 3 days. If you did not sign up, ignore this email.`);
}

async function auth(req, env, url) {
  const p = url.pathname, m = req.method;
  if (m !== "POST") return err(405, "Method not allowed");
  const b = await readJson(req); if (!b) return err(400, "Bad request");
  const ip = ipOf(req);
  if (p === "/api/auth/register") {
    if (!(await rateLimit(env, "reg:" + ip, 20, 3600))) return limited();
    const email = clip(b.email, 254).toLowerCase(), pw = String(b.password || "");
    if (!EMAIL_RE.test(email)) return err(400, "Enter a valid email.");
    if (pw.length < 10 || pw.length > 200) return err(400, "Password must be 10 to 200 characters.");
    if (!b.accept_terms) return err(400, "Please accept the Terms and Privacy Policy.");
    if (await env.DB.prepare("SELECT id FROM users WHERE email=?").bind(email).first()) return err(409, "That email already has an account. Sign in or reset your password.");
    const salt = randomToken(16); const trial = null; // free forever, no trial
    const admins = String(env.ADMIN_EMAILS || "").toLowerCase().split(",").map((x) => x.trim()).filter(Boolean);
    const inviteStore = d1Store(env.DB);
    const invCode = typeof b.invite === "string" ? b.invite : "";
    const invOk = invCode ? usable(await inviteStore.get(invCode)) : false;
    const verified = invOk || !emailOn(env) ? 1 : 0;
    const r = await env.DB.prepare("INSERT INTO users (email,pw,salt,trial_ends_at,is_admin,email_verified) VALUES (?,?,?,?,?,?)").bind(email, await hashPassword(pw, salt), salt, trial, admins.includes(email) ? 1 : 0, verified).run();
    const u = { id: r.meta.last_row_id, email };
    await addToDailyList(env, email, "account-signup");
    if (invOk) {
      // Invite link: complimentary Pro plan plus the Investor Contacts tier, no Stripe, no expiry (rows are marked comp_ in the id).
      await env.DB.batch([
        env.DB.prepare("INSERT INTO subscriptions (id,user_id,plan,interval,status,current_period_end) VALUES (?,?,?,?,?,?)").bind(`comp_${u.id}_pro`, u.id, "pro", "month", "active", "2099-12-31T00:00:00.000Z"),
        env.DB.prepare("INSERT INTO subscriptions (id,user_id,plan,interval,status,current_period_end) VALUES (?,?,?,?,?,?)").bind(`comp_${u.id}_inv`, u.id, "inv_contacts", "month", "active", "2099-12-31T00:00:00.000Z"),
      ]);
      await inviteStore.redeem(invCode, email, u.id);
      return json({ ok: true, invited: true, email_sending: emailOn(env) }, 201, { "set-cookie": await newSessionCookie(env, u.id) });
    }
    await sendVerify(env, u);
    return json({ ok: true, trial_ends_at: null, email_sending: emailOn(env) }, 201, { "set-cookie": await newSessionCookie(env, u.id) });
  }
  if (p === "/api/auth/register-email") {
    return registerEmailOnly(req, env, b, true);
  }
  if (p === "/api/auth/set-password") {
    return setPasswordApi(req, env, b);
  }
  if (p === "/api/auth/login") {
    const email = clip(b.email, 254).toLowerCase();
    if (!(await rateLimit(env, "login:" + ip, 30, 900)) || !(await rateLimit(env, "loginu:" + email, 10, 900))) return limited();
    const u = await env.DB.prepare("SELECT * FROM users WHERE email=?").bind(email).first();
    const h = await hashPassword(String(b.password || ""), u ? u.salt : "x-no-user");
    if (!u || !safeEqual(h, u.pw)) return err(401, "Email or password is incorrect.");
    return json({ ok: true }, 200, { "set-cookie": await newSessionCookie(env, u.id) });
  }
  if (p === "/api/auth/logout") {
    const tok = getCookie(req, COOKIE); if (tok) await env.DB.prepare("DELETE FROM sessions WHERE token_hash=?").bind(await sha256(tok)).run();
    return json({ ok: true }, 200, { "set-cookie": clearCookie });
  }
  if (p === "/api/auth/forgot") {
    if (!(await rateLimit(env, "fg:" + ip, 6, 3600))) return limited();
    const email = clip(b.email, 254).toLowerCase();
    const u = EMAIL_RE.test(email) ? await env.DB.prepare("SELECT id,email FROM users WHERE email=?").bind(email).first() : null;
    if (u) {
      const tok = randomToken(24);
      await env.DB.prepare("INSERT INTO tokens (token_hash,user_id,purpose,expires_at) VALUES (?,?,?,?)").bind(await sha256(tok), u.id, "reset", new Date(Date.now() + 2 * 3600000).toISOString()).run();
      await sendMail(env, u.email, "Reset your LaunchedToday USA password", `Reset your password:\n${env.APP_URL}/reset/?t=${tok}\n\nThis link expires in 2 hours. If you did not ask for it, ignore this email.`);
    }
    return json({ ok: true, email_sending: emailOn(env) });
  }
  if (p === "/api/auth/reset") {
    const row = await env.DB.prepare("SELECT * FROM tokens WHERE token_hash=? AND purpose='reset' AND used=0 AND expires_at>?").bind(await sha256(String(b.token || "")), nowIso()).first();
    if (!row) return err(400, "This link is invalid or has expired.");
    const np = String(b.password || ""); if (np.length < 10 || np.length > 200) return err(400, "Password must be 10 to 200 characters.");
    const salt = randomToken(16);
    await env.DB.batch([
      env.DB.prepare("UPDATE tokens SET used=1 WHERE token_hash=?").bind(row.token_hash),
      env.DB.prepare("UPDATE users SET pw=?, salt=? WHERE id=?").bind(await hashPassword(np, salt), salt, row.user_id),
      env.DB.prepare("DELETE FROM sessions WHERE user_id=?").bind(row.user_id),
    ]);
    return json({ ok: true });
  }
  if (p === "/api/auth/verify") {
    const row = await env.DB.prepare("SELECT * FROM tokens WHERE token_hash=? AND purpose='verify' AND used=0 AND expires_at>?").bind(await sha256(String(b.token || "")), nowIso()).first();
    if (!row) return err(400, "This link is invalid or has expired.");
    await env.DB.batch([env.DB.prepare("UPDATE tokens SET used=1 WHERE token_hash=?").bind(row.token_hash), env.DB.prepare("UPDATE users SET email_verified=1 WHERE id=?").bind(row.user_id)]);
    return json({ ok: true });
  }
  return err(404, "Not found.");
}

async function webhook(req, env) {
  const payload = await req.text();
  const ok = await verifyStripeSignature(payload, req.headers.get("stripe-signature"), env.STRIPE_WEBHOOK_SECRET || "");
  if (!ok) return err(400, "Invalid signature.");
  const ev = JSON.parse(payload);
  if (ev.livemode) return err(400, "Live events are not accepted while Stripe is in test mode.");
  const seen = await env.DB.prepare("SELECT id FROM stripe_events WHERE id=?").bind(ev.id).first();
  if (seen) return json({ ok: true, duplicate: true });
  const o = ev.data && ev.data.object;
  if (ev.type === "checkout.session.completed" && o && o.mode === "subscription" && o.subscription) await syncSub(env, o.subscription, o.client_reference_id);
  if (ev.type === "customer.subscription.created" || ev.type === "customer.subscription.updated" || ev.type === "customer.subscription.deleted") await syncSub(env, o.id || o, null);
  return json({ ok: true });
}

async function syncSub(env, subId, userIdHint) {
  const sub = typeof subId === "string" ? await stripe(env, "GET", `subscriptions/${subId}`) : subId;
  const price = sub.items && sub.items.data && sub.items.data[0] && sub.items.data[0].price && sub.items.data[0].price.id;
  const mapped = planForPrice(env, price);
  if (!mapped) return; // shared Stripe account: never default an unknown price to a paid plan
  let userId = userIdHint ? Number(userIdHint) : null;
  if (!userId) {
    const u = await env.DB.prepare("SELECT id FROM users WHERE stripe_customer_id=?").bind(sub.customer).first();
    userId = u && u.id;
  }
  if (!userId) return;
  const end = sub.current_period_end ? new Date(sub.current_period_end * 1000).toISOString() : null;
  await env.DB.prepare("INSERT INTO subscriptions (id,user_id,customer_id,plan,interval,status,current_period_end,cancel_at_period_end,updated_at) VALUES (?,?,?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET user_id=excluded.user_id, customer_id=excluded.customer_id, plan=excluded.plan, interval=excluded.interval, status=excluded.status, current_period_end=excluded.current_period_end, cancel_at_period_end=excluded.cancel_at_period_end, updated_at=excluded.updated_at")
    .bind(sub.id, userId, sub.customer, mapped.plan, mapped.interval, sub.status, end, sub.cancel_at_period_end ? 1 : 0, nowIso()).run();
}

async function liveWebhook(req, env) {
  const payload = await req.text();
  if (!invLive(env)) return err(503, "Live billing is not configured.");
  const ok = await verifyStripeSignature(payload, req.headers.get("stripe-signature"), env.STRIPE_LIVE_WEBHOOK_SECRET || "");
  if (!ok) return err(400, "Invalid signature.");
  const ev = JSON.parse(payload);
  if (!ev.livemode) return err(400, "Test events are not accepted on the live endpoint.");
  const seen = await env.DB.prepare("SELECT id FROM stripe_events WHERE id=?").bind(ev.id).first();
  if (seen) return json({ ok: true, duplicate: true });
  await env.DB.prepare("INSERT INTO stripe_events (id,type) VALUES (?,?)").bind(ev.id, ev.type).run();
  const o = ev.data && ev.data.object;
  if (ev.type === "checkout.session.completed" && o && o.mode === "subscription" && o.subscription) await syncSubLive(env, o.subscription, o.client_reference_id);
  if (ev.type === "customer.subscription.created" || ev.type === "customer.subscription.updated" || ev.type === "customer.subscription.deleted") {
    // Prefer a fresh copy from Stripe (events can arrive out of order); fall back to the event's own object only if Stripe says the subscription does not exist.
    let fresh = null;
    try { fresh = await stripeLive(env, "GET", `subscriptions/${o.id}`); } catch (e) { if (!/No such subscription/i.test(String(e && e.message))) throw e; }
    await syncSubLive(env, fresh || o, null);
  }
  // Recorded only after successful processing, so a failed attempt is retried by Stripe instead of being skipped as a duplicate.
  await env.DB.prepare("INSERT OR IGNORE INTO stripe_events (id,type) VALUES (?,?)").bind(ev.id, ev.type).run();
  return json({ ok: true });
}

// Live subscriptions only ever map to Investor Database plans. Unknown live prices are ignored (never default to a paid plan).
async function syncSubLive(env, subId, userIdHint) {
  const sub = typeof subId === "string" ? await stripeLive(env, "GET", `subscriptions/${subId}`) : subId;
  const price = sub.items && sub.items.data && sub.items.data[0] && sub.items.data[0].price && sub.items.data[0].price.id;
  const mapped = livePlanForPrice(env, price);
  if (!mapped) return;
  const byCust = await env.DB.prepare("SELECT id FROM users WHERE stripe_live_customer_id=?").bind(sub.customer).first();
  const userId = byCust && byCust.id;
  if (!userId) return;
  if (userIdHint && Number(userIdHint) !== userId) return;
  const end = sub.current_period_end ? new Date(sub.current_period_end * 1000).toISOString() : null;
  await env.DB.prepare("INSERT INTO subscriptions (id,user_id,customer_id,plan,interval,status,current_period_end,cancel_at_period_end,updated_at) VALUES (?,?,?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET user_id=excluded.user_id, customer_id=excluded.customer_id, plan=excluded.plan, interval=excluded.interval, status=excluded.status, current_period_end=excluded.current_period_end, cancel_at_period_end=excluded.cancel_at_period_end, updated_at=excluded.updated_at")
    .bind(sub.id, userId, sub.customer, mapped.plan, mapped.interval, sub.status, end, sub.cancel_at_period_end ? 1 : 0, nowIso()).run();
  // Upgrade: when a higher investor tier becomes active, cancel the user's lower live investor subscription so they are not billed twice.
  if (["active", "trialing"].includes(sub.status)) {
    const others = (await env.DB.prepare("SELECT id,plan,status FROM subscriptions WHERE user_id=? AND plan LIKE 'inv_%' AND id<>?").bind(userId, sub.id).all()).results || [];
    for (const r of others) {
      if (ACTIVE.includes(r.status) && INV_PLANS[r.plan] && INV_PLANS[r.plan].level < INV_PLANS[mapped.plan].level && String(r.id).startsWith("sub_")) {
        try { await stripeLive(env, "DELETE", `subscriptions/${r.id}`); } catch (e) { console.log("upgrade cancel failed", e && e.message); }
      }
    }
  }
}
export default withReferral(__siteDefault);
