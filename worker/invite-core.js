// Invite-link access: free "comp" accounts for people Daniel chooses.
// Codes are random (about 120 bits), stored server-side only (D1 table or KV), and can be revoked by flipping a flag.
// A valid code is only a capability to open the invited sign-up page and have that account created with full access.
// Invalid, unknown or revoked codes fall back to the site's normal sign-up. No card, no Stripe.
const ALPHABET = "abcdefghjkmnpqrstuvwxyz23456789"; // 31 chars, no look-alikes
export const CODE_RE = /^[a-z2-9]{24}$/;
export function newCode() {
  const b = new Uint8Array(24); crypto.getRandomValues(b);
  let s = ""; for (const x of b) s += ALPHABET[x % ALPHABET.length];
  return s;
}
const nowIso = () => new Date().toISOString();
export const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const json = (o, s = 200) => new Response(JSON.stringify(o, null, 1), { status: s, headers: { "content-type": "application/json; charset=utf-8", "cache-control": "no-store" } });
function safeEq(a, b) { a = String(a || ""); b = String(b || ""); if (a.length !== b.length) return false; let d = 0; for (let i = 0; i < a.length; i++) d |= a.charCodeAt(i) ^ b.charCodeAt(i); return d === 0; }
export const usable = (row) => !!(row && Number(row.active) === 1 && (!row.max_uses || Number(row.uses || 0) < Number(row.max_uses)));

// ---------- D1 store ----------
export function d1Store(db) {
  let ready = null;
  const ensure = () => (ready ||= db.batch([
    db.prepare("CREATE TABLE IF NOT EXISTS invite_codes (code TEXT PRIMARY KEY, label TEXT, active INTEGER NOT NULL DEFAULT 1, max_uses INTEGER, uses INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL, revoked_at TEXT)"),
    db.prepare("CREATE TABLE IF NOT EXISTS invite_redemptions (id INTEGER PRIMARY KEY AUTOINCREMENT, code TEXT NOT NULL, email TEXT, ref TEXT, created_at TEXT NOT NULL)"),
    db.prepare("CREATE INDEX IF NOT EXISTS idx_invite_red_code ON invite_redemptions(code)"),
  ]).catch((e) => { ready = null; throw e; }));
  return {
    async get(code) { if (!CODE_RE.test(String(code || ""))) return null; await ensure(); return (await db.prepare("SELECT * FROM invite_codes WHERE code=?").bind(code).first()) || null; },
    async create(label, maxUses) { await ensure(); const code = newCode(); await db.prepare("INSERT INTO invite_codes (code,label,active,max_uses,uses,created_at) VALUES (?,?,1,?,0,?)").bind(code, String(label || "").slice(0, 120), maxUses || null, nowIso()).run(); return code; },
    async setActive(code, on) { await ensure(); const r = await db.prepare("UPDATE invite_codes SET active=?, revoked_at=? WHERE code=?").bind(on ? 1 : 0, on ? null : nowIso(), code).run(); return !!(r.meta && r.meta.changes); },
    async redeem(code, email, ref) { await ensure(); await db.batch([db.prepare("UPDATE invite_codes SET uses=uses+1 WHERE code=?").bind(code), db.prepare("INSERT INTO invite_redemptions (code,email,ref,created_at) VALUES (?,?,?,?)").bind(code, email || null, ref == null ? null : String(ref), nowIso())]); },
    async list() {
      await ensure();
      const codes = (await db.prepare("SELECT * FROM invite_codes ORDER BY created_at DESC").all()).results || [];
      const reds = (await db.prepare("SELECT code,email,ref,created_at FROM invite_redemptions ORDER BY id DESC LIMIT 2000").all()).results || [];
      return codes.map((c) => ({ ...c, redemptions: reds.filter((r) => r.code === c.code).map((r) => ({ email: r.email, ref: r.ref, at: r.created_at })) }));
    },
    async forgetRedemptionsFor(email) { await ensure(); const rows = (await db.prepare("SELECT code FROM invite_redemptions WHERE email=?").bind(email).all()).results || []; await db.batch(rows.map((r) => db.prepare("UPDATE invite_codes SET uses=MAX(uses-1,0) WHERE code=?").bind(r.code)).concat([db.prepare("DELETE FROM invite_redemptions WHERE email=?").bind(email)])); return rows.length; },
  };
}

// ---------- KV store ----------
export function kvStore(kv) {
  const K = (c) => "invite:" + c;
  return {
    async get(code) { if (!CODE_RE.test(String(code || ""))) return null; const v = await kv.get(K(code), "json"); return v ? { code, ...v } : null; },
    async create(label, maxUses) { const code = newCode(); await kv.put(K(code), JSON.stringify({ label: String(label || "").slice(0, 120), active: 1, max_uses: maxUses || null, uses: 0, created_at: nowIso(), revoked_at: null })); return code; },
    async setActive(code, on) { const v = await kv.get(K(code), "json"); if (!v) return false; v.active = on ? 1 : 0; v.revoked_at = on ? null : nowIso(); await kv.put(K(code), JSON.stringify(v)); return true; },
    async redeem(code, email, ref) {
      const v = await kv.get(K(code), "json"); if (!v) return;
      v.uses = Number(v.uses || 0) + 1; await kv.put(K(code), JSON.stringify(v));
      await kv.put(`inviteuse:${code}:${Date.now()}:${newCode().slice(0, 6)}`, JSON.stringify({ email: email || null, ref: ref == null ? null : String(ref), at: nowIso() }));
    },
    async list() {
      const out = []; let cursor;
      do { const r = await kv.list({ prefix: "invite:", cursor }); for (const k of r.keys) { const code = k.name.slice(7); const v = await kv.get(k.name, "json"); if (v) out.push({ code, ...v, redemptions: [] }); } cursor = r.list_complete ? null : r.cursor; } while (cursor);
      for (const c of out) { const r = await kv.list({ prefix: `inviteuse:${c.code}:` }); for (const k of r.keys) { const v = await kv.get(k.name, "json"); if (v) c.redemptions.push({ email: v.email, ref: v.ref, at: v.at }); } c.redemptions.sort((a, b) => String(b.at).localeCompare(String(a.at))); }
      return out.sort((a, b) => String(b.created_at).localeCompare(String(a.created_at)));
    },
    async forgetRedemptionsFor(email) {
      let n = 0; const codes = []; let cursor;
      do { const r = await kv.list({ prefix: "inviteuse:", cursor }); for (const k of r.keys) { const v = await kv.get(k.name, "json"); if (v && v.email === email) { await kv.delete(k.name); codes.push(k.name.split(":")[1]); n++; } } cursor = r.list_complete ? null : r.cursor; } while (cursor);
      for (const c of codes) { const v = await kv.get(K(c), "json"); if (v) { v.uses = Math.max(0, Number(v.uses || 0) - 1); await kv.put(K(c), JSON.stringify(v)); } }
      return n;
    },
  };
}

// ---------- admin API (Bearer token or x-admin-token) ----------
export function adminTokenOk(req, token) {
  if (!token) return false;
  const a = req.headers.get("authorization") || "";
  const t = a.startsWith("Bearer ") ? a.slice(7) : req.headers.get("x-admin-token") || "";
  return safeEq(t, token);
}
// Returns a Response for /api/admin/invites*, or null when the path is not ours.
export async function inviteAdmin(req, url, store, token) {
  const m = url.pathname.match(/^\/api\/admin\/invites(?:\/([a-z2-9]{24})(?:\/(revoke|restore|forget))?)?\/?$/);
  if (!m) return null;
  if (!adminTokenOk(req, token)) return json({ error: "not authorized" }, 401);
  const link = (c) => `${url.origin}/signup?invite=${c}`;
  if (!m[1] && req.method === "GET") {
    const rows = await store.list();
    return json({ invites: rows.map((r) => ({ code: r.code, link: link(r.code), label: r.label, active: Number(r.active) === 1, uses: Number(r.uses || 0), max_uses: r.max_uses || null, created_at: r.created_at, revoked_at: r.revoked_at || null, redemptions: r.redemptions })) });
  }
  if (!m[1] && req.method === "POST") {
    let b = {}; try { b = await req.json(); } catch {}
    const code = await store.create(b.label || "invite", Number(b.max_uses) > 0 ? Number(b.max_uses) : null);
    return json({ ok: true, code, link: link(code) }, 201);
  }
  if (m[1] && req.method === "POST" && (m[2] === "revoke" || m[2] === "restore")) {
    const ok = await store.setActive(m[1], m[2] === "restore");
    return json({ ok, code: m[1], active: m[2] === "restore" }, ok ? 200 : 404);
  }
  if (m[1] && req.method === "POST" && m[2] === "forget") { // owner housekeeping: drop one email's redemption record (used to clean up test sign-ups)
    let b = {}; try { b = await req.json(); } catch {}
    const n = await store.forgetRedemptionsFor(String(b.email || "").toLowerCase());
    return json({ ok: true, removed: n });
  }
  return json({ error: "method not allowed" }, 405);
}

// ---------- invited sign-up page (no JavaScript needed) ----------
export function pageHtml({ freeBlurb, brand, accent = "#2563eb", code, fields, error, blurb, button = "Create my account", terms, extraHead = "", extraBody = "" }) {
  const inputs = fields.map((f) => `<label for="${esc(f.name)}">${esc(f.label)}</label><input id="${esc(f.name)}" name="${esc(f.name)}" type="${esc(f.type || "text")}" ${f.required ? "required" : ""} ${f.minlength ? `minlength="${f.minlength}"` : ""} autocomplete="${esc(f.autocomplete || "off")}" value="${esc(f.value || "")}">`).join("");
  return `<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex,nofollow"><meta name="referrer" content="same-origin"><title>${code ? "You're invited" : "Free sign up"} | ${esc(brand)}</title>
<style>*{box-sizing:border-box}body{margin:0;font:16px/1.5 system-ui,-apple-system,Segoe UI,Roboto,sans-serif;background:#f4f6fa;color:#111827;display:flex;min-height:100vh;align-items:center;justify-content:center;padding:20px}.card{background:#fff;border:1px solid #e5e7eb;border-radius:14px;max-width:440px;width:100%;padding:28px;box-shadow:0 8px 30px rgba(0,0,0,.06)}h1{font-size:22px;margin:0 0 6px}p{margin:0 0 14px;color:#4b5563}.badge{display:inline-block;background:${accent}1a;color:${accent};font-weight:600;font-size:13px;border-radius:99px;padding:3px 10px;margin-bottom:12px}label{display:block;font-weight:600;font-size:14px;margin:12px 0 4px}input[type=text],input[type=email],input[type=password]{width:100%;padding:10px 12px;border:1px solid #cbd5e1;border-radius:8px;font:inherit}.chk{display:flex;gap:8px;align-items:flex-start;font-weight:400;font-size:13px;color:#4b5563;margin-top:14px}.chk input{margin-top:4px}button{margin-top:18px;width:100%;background:${accent};color:#fff;border:0;border-radius:8px;padding:12px;font:600 16px system-ui;cursor:pointer}.err{background:#fef2f2;color:#b91c1c;border:1px solid #fecaca;border-radius:8px;padding:10px 12px;margin:0 0 12px;font-size:14px}.small{font-size:12px;color:#6b7280;margin-top:14px}a{color:${accent}}</style>${extraHead}</head><body><main class="card"><span class="badge">${code ? "Invited: full access, free" : "Free account, no card"}</span><h1>Create your free ${esc(brand)} account</h1><p>${code ? (blurb || "You were invited to use every feature free. No card is needed.") : (freeBlurb || "Sign up free in under a minute. No card needed.")}</p>${error ? `<div class="err" role="alert">${esc(error)}</div>` : ""}<form method="post" action="/signup/join" id="f"><input type="hidden" name="invite" value="${esc(code)}">${inputs}${terms ? `<label class="chk"><input type="checkbox" name="accept_terms" value="1" required> <span>${terms}</span></label>` : ""}<button type="submit">${esc(button)}</button></form><p class="small">Already have an account? <a href="/login/">Log in</a>.</p>${extraBody}</main></body></html>`;
}
export const PAGE_HEADERS = { "content-type": "text/html; charset=utf-8", "cache-control": "no-store", "referrer-policy": "same-origin", "x-robots-tag": "noindex, nofollow", "x-frame-options": "DENY", "content-security-policy": "default-src 'none'; style-src 'unsafe-inline'; img-src data:; form-action 'self'; frame-ancestors 'none'; base-uri 'none'" };
export const htmlResponse = (html, status = 200, extra = {}) => new Response(html, { status, headers: { ...PAGE_HEADERS, ...extra } });
// CSRF check for the sign-up POST only (a plain GET is never checked). Accepts this host and its apex/www twin.
// Origin present and not "null": must match. Origin missing or "null" (privacy settings, no-referrer pages, some in-app browsers):
// accept when Sec-Fetch-Site says same-origin, or the Referer is one of our hosts; reject when Sec-Fetch-Site says cross-site.
// Nothing at all (old or non-browser clients): allow. The form is public, rate limited and carries no session, so there is nothing to forge.
export function originOk(req, url, extra = [], lenientNull = false) {
  const bare = url.host.replace(/^www\./, "");
  const hosts = new Set([url.host, bare, "www." + bare]);
  const ours = (u) => { try { const x = new URL(u); return x.protocol === "https:" && hosts.has(x.host) || x.origin === url.origin || extra.includes(x.origin); } catch { return false; } };
  const o = req.headers.get("origin");
  if (o && o !== "null") return ours(o);
  const sfs = (req.headers.get("sec-fetch-site") || "").toLowerCase();
  if (sfs === "same-origin") return true;
  if (sfs === "cross-site") return false;
  const ref = req.headers.get("referer");
  if (ref) return ours(ref);
  return !o || lenientNull; // nothing sent at all: allow. Origin "null" with no other evidence: reject, except on the public no-session sign-up form (lenientNull)
}
const redirect = (loc, extra = {}) => new Response(null, { status: 302, headers: { location: loc, "cache-control": "no-store", "referrer-policy": "no-referrer", ...extra } });

// handleSignupRoute: GET /signup?invite=CODE and POST /signup/join. Returns null when the path is not ours.
// cfg: { store, brand, accent, fields, terms, fallback, afterSignup, create(req, form, code) -> Promise<Response> }
//   create() must run the site's own sign-up with the invite attached (the site handler applies the comp and records the redemption).
export async function handleSignupRoute(req, url, cfg) {
  const p = url.pathname.replace(/\/+$/, "") || "/";
  if (p === "/signup" && (req.method === "GET" || req.method === "HEAD")) {
    let code = url.searchParams.get("invite") || "";
    if (!usable(await cfg.store.get(code))) code = ""; // invalid, unknown or revoked: normal free sign-up
    const pre = String(url.searchParams.get("email") || "").trim();
    const fields = (cfg.fields || []).map((f) => f.name === "email" && pre ? { ...f, value: pre } : f);
    return htmlResponse(pageHtml({ ...cfg, code, fields }));
  }
  if (p === "/signup/join" && req.method === "POST") {
    if (!originOk(req, url, [], true)) return new Response("Your browser blocked this request. Reload the sign-up page and try again.", { status: 403, headers: { "content-type": "text/plain; charset=utf-8", "cache-control": "no-store" } });
    const form = await req.formData().catch(() => null);
    if (!form) return new Response("bad request", { status: 400 });
    let code = String(form.get("invite") || "");
    if (!usable(await cfg.store.get(code))) code = "";
    const f = {}; for (const [k, v] of form.entries()) if (typeof v === "string") f[k] = v;
    const keep = { ...cfg, code, fields: cfg.fields.map((x) => ({ ...x, value: x.type === "password" ? "" : f[x.name] || "" })) };
    if (!f.accept_terms && cfg.terms) return htmlResponse(pageHtml({ ...keep, error: "Please accept the terms to continue." }), 400);
    let res;
    try { res = await cfg.create(req, f, code); } catch (e) { console.error("invite create", e && e.stack || e); return htmlResponse(pageHtml({ ...keep, error: "Something went wrong. Please try again." }), 500); }
    if (res.ok) {
      const h = new Headers({ location: cfg.afterSignup, "cache-control": "no-store", "referrer-policy": "no-referrer" });
      const cookies = typeof res.headers.getSetCookie === "function" ? res.headers.getSetCookie() : [res.headers.get("set-cookie")].filter(Boolean);
      for (const c of cookies) h.append("set-cookie", c);
      return new Response(null, { status: 303, headers: h });
    }
    let msg = "Sign-up failed. Please check the form and try again.";
    try { const j = await res.clone().json(); if (j && j.error) msg = j.error; } catch {}
    return htmlResponse(pageHtml({ ...keep, error: msg }), res.status >= 400 && res.status < 600 ? res.status : 400);
  }
  return null;
}
