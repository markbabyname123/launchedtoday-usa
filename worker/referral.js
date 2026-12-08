// GENERATED from /workspace/referral-test (referral-core.js + sites.py). Do not edit here; run /workspace/referral-test/sync_sources.py.
// ===== Referral test (Dec 6, 2026) =====
var RF_VERSION = "rf-1206-v4";
// Rewards switch (Dec 8, 2026): hides the "Give $5, get $5" share-reward card, the sign-up reward banner and the card on
// the sign-up success page, and turns off POST /signup/rf/share (post-link claim) and POST /signup/rf/paypal (payout email).
// Default is HIDDEN. To show rewards again on a site: set the Worker variable REWARDS_OFF = "false" for that Worker and redeploy
// (or change it in the Cloudflare dashboard). Code and stored referral/payout data are untouched; admin pages keep working.
function rfRewardsOff(env) { return String((env && env.REWARDS_OFF) ?? "true").trim().toLowerCase() !== "false"; }
function rfRewardsPaused(req) {
  const h = { "cache-control": "no-store", "x-robots-tag": "noindex" };
  if (/json/.test(req.headers.get("accept") || "")) return rfJson({ ok: false, error: "Rewards are paused." }, 410, h);
  return new Response("Rewards are paused.", { status: 410, headers: { "content-type": "text/plain; charset=utf-8", ...h } });
}
// Shared across 7 Workers. Storage: one D1 database "saas-referrals" bound as REFDB. Global ledger enforces the $2,500 budget.
// Money never moves here: every reward is a ledger row that Daniel approves and pays by hand. No emails are sent.
var RF_BUDGET_CENTS = 250000, RF_REFEREE_CENTS = 500, RF_REFERRER_CENTS = 500, RF_PER_REFERRER = 25, RF_SOCIAL_CENTS = 100, RF_SOCIAL_MAX = 5;
var RF_OWNER_DOMAINS = /@(drvstaffing\.com|drv-staffing\.com|drvlegalstaffing\.com|drvheadhunters\.com|drvlegalrecruiters\.com|danielvahab\.com|daniel-vahab\.com)$/i;
var RF_OWNER_EMAILS = new Set(["danvahab@gmail.com", "recruitingforlawfirms@gmail.com", "handymanportsaintlucie@gmail.com", "danielvahab@gmail.com"]);
function rfIsOwner(e) { e = String(e || "").toLowerCase(); return RF_OWNER_DOMAINS.test(e) || RF_OWNER_EMAILS.has(rfNorm(e)); } // Daniel's own links: the new user still gets $5, no referrer reward
var RF_OFFERS = { offer1: 100, offer5: 500 }; // test arms with no referrer: the new user alone earns $1 or $5
var RF_SOCIAL_HOSTS = /^(?:(?:www\.|[a-z]{2}\.|m\.|mobile\.)?linkedin\.com|(?:www\.|mobile\.)?x\.com|(?:www\.|mobile\.)?twitter\.com|(?:www\.|m\.|web\.|mbasic\.)?facebook\.com|(?:www\.|m\.)?fb\.com)$/i;
var RF_DISPOSABLE = new Set("mailinator.com guerrillamail.com guerrillamail.net guerrillamail.org sharklasers.com grr.la guerrillamailblock.com pokemail.net spam4.me 10minutemail.com 10minutemail.net 20minutemail.com tempmail.com temp-mail.org temp-mail.io tempmail.net tempmailo.com tempr.email tempail.com throwawaymail.com yopmail.com yopmail.net yopmail.fr trashmail.com trashmail.de trashmail.net getnada.com nada.email dispostable.com maildrop.cc mailnesia.com mintemail.com mohmal.com fakeinbox.com emailondeck.com mailcatch.com moakt.com burnermail.io spamgourmet.com mytemp.email tmpmail.org tmpmail.net discard.email dropmail.me 33mail.com getairmail.com inboxkitten.com mail.tm mailpoof.com emailfake.com fakemail.net tempinbox.com spambox.us trbvm.com byom.de mvrht.net mailsac.com anonaddy.me 1secmail.com 1secmail.net 1secmail.org esiix.com wwjmp.com xojxe.com yoggm.com linshiyouxiang.net mailto.plus fexpost.com fexbox.org rover.info chitthi.in harakirimail.com mailbox.in.ua tempmailaddress.com".split(" "));
var rfNow = () => new Date().toISOString();
var rfEsc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
var rfJson = (o, s = 200, h = {}) => new Response(JSON.stringify(o, null, 1), { status: s, headers: { "content-type": "application/json; charset=utf-8", "cache-control": "no-store", ...h } });
var RF_EMAIL_RE = /^[^\s@]{1,64}@[^\s@]{1,190}\.[a-z]{2,24}$/i;
var RF_CODE_RE = /^[a-z2-9]{8}$/;
function rfCode() { const A = "abcdefghjkmnpqrstuvwxyz23456789", b = crypto.getRandomValues(new Uint8Array(8)); let s = ""; for (const x of b) s += A[x % A.length]; return s; }
function rfId() { return [...crypto.getRandomValues(new Uint8Array(16))].map((x) => x.toString(16).padStart(2, "0")).join(""); }
async function rfHash(s) { const d = await crypto.subtle.digest("SHA-256", new TextEncoder().encode("rf-salt-1206|" + s)); return [...new Uint8Array(d)].slice(0, 12).map((x) => x.toString(16).padStart(2, "0")).join(""); }
function rfNorm(e) { e = String(e || "").trim().toLowerCase(); const [u, d] = e.split("@"); if (!d) return e; let x = u.split("+")[0]; if (d === "gmail.com" || d === "googlemail.com") return x.replace(/\./g, "") + "@gmail.com"; return x + "@" + d; }
function rfCookie(req, n) { const m = new RegExp("(?:^|;\\s*)" + n + "=([^;]+)").exec(req.headers.get("cookie") || ""); return m ? decodeURIComponent(m[1]) : null; }
function rfSafeEq(a, b) { a = String(a || ""); b = String(b || ""); if (!a || a.length !== b.length) return false; let d = 0; for (let i = 0; i < a.length; i++) d |= a.charCodeAt(i) ^ b.charCodeAt(i); return d === 0; }
function rfAdminOk(req, tok) { const h = req.headers.get("authorization") || ""; const t = h.startsWith("Bearer ") ? h.slice(7) : req.headers.get("x-admin-token") || ""; return !!tok && rfSafeEq(t.trim(), String(tok).trim()); }
function rfMoney(c) { c = Number(c || 0); return "$" + (c % 100 ? (c / 100).toFixed(2) : String(c / 100)); }
var rfReady = null;
function rfEnsure(db) {
  return (rfReady ||= db.batch([
    db.prepare("CREATE TABLE IF NOT EXISTS rf_signups (id INTEGER PRIMARY KEY AUTOINCREMENT, site TEXT NOT NULL, email TEXT NOT NULL, email_norm TEXT, source TEXT NOT NULL, ref_code TEXT, uid TEXT, ip_hash TEXT, device TEXT, created_at TEXT NOT NULL, test INTEGER NOT NULL DEFAULT 0, UNIQUE(site,email))"),
    db.prepare("CREATE TABLE IF NOT EXISTS rf_codes (code TEXT PRIMARY KEY, site TEXT NOT NULL, email TEXT NOT NULL, created_at TEXT NOT NULL, test INTEGER NOT NULL DEFAULT 0, UNIQUE(site,email))"),
    db.prepare("CREATE TABLE IF NOT EXISTS rf_referrals (id INTEGER PRIMARY KEY AUTOINCREMENT, site TEXT NOT NULL, code TEXT NOT NULL, referrer_email TEXT NOT NULL, referrer_norm TEXT, referee_email TEXT NOT NULL, referee_norm TEXT, status TEXT NOT NULL, reason TEXT, ip_hash TEXT, device TEXT, evidence TEXT, created_at TEXT NOT NULL, used_at TEXT, eligible_at TEXT, test INTEGER NOT NULL DEFAULT 0, UNIQUE(site,referee_email))"),
    db.prepare("CREATE TABLE IF NOT EXISTS rf_ledger (id INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT NOT NULL, source TEXT NOT NULL, site TEXT NOT NULL, referral_id INTEGER, payee_email TEXT NOT NULL, payee_norm TEXT, amount_cents INTEGER NOT NULL, status TEXT NOT NULL, detail TEXT, note TEXT, created_at TEXT NOT NULL, updated_at TEXT, test INTEGER NOT NULL DEFAULT 0)"),
    db.prepare("CREATE TABLE IF NOT EXISTS rf_settings (k TEXT PRIMARY KEY, v TEXT)"),
    db.prepare("CREATE TABLE IF NOT EXISTS rf_payees (email_norm TEXT PRIMARY KEY, paypal_email TEXT NOT NULL, updated_at TEXT)"),
    db.prepare("CREATE TABLE IF NOT EXISTS rf_payouts (id INTEGER PRIMARY KEY AUTOINCREMENT, ledger_id INTEGER NOT NULL, attempt INTEGER NOT NULL, sender_batch_id TEXT NOT NULL UNIQUE, batch_id TEXT, item_id TEXT, status TEXT NOT NULL, error TEXT, amount_cents INTEGER NOT NULL, receiver TEXT NOT NULL, env TEXT, day TEXT NOT NULL, test INTEGER NOT NULL DEFAULT 0, created_at TEXT, updated_at TEXT)"),
    db.prepare("CREATE INDEX IF NOT EXISTS rf_pay_ledger ON rf_payouts(ledger_id)"),
    db.prepare("CREATE INDEX IF NOT EXISTS rf_ref_status ON rf_referrals(site,status)"),
    db.prepare("CREATE INDEX IF NOT EXISTS rf_led_status ON rf_ledger(test,status)"),
  ]).then(async () => { try { await db.prepare("ALTER TABLE rf_ledger ADD COLUMN paypal_email TEXT").run(); } catch {} }).catch((e) => { rfReady = null; throw e; }));
}
var RF_COMMITTED = "(SELECT COALESCE(SUM(amount_cents),0) FROM rf_ledger WHERE test=?1 AND status IN ('pending','approved','paid'))";
async function rfState(db, test = 0, budget = RF_BUDGET_CENTS) {
  await rfEnsure(db);
  const r = await db.prepare(`SELECT ${RF_COMMITTED} c, (SELECT COUNT(*) FROM rf_ledger WHERE test=?1 AND kind='social_share' AND status IN ('pending','approved','paid')) s, (SELECT v FROM rf_settings WHERE k='paused') p, (SELECT v FROM rf_settings WHERE k='payout_method') m`).bind(test).first();
  const committed = Number(r.c || 0), paused = r.p === "1";
  return { committed, budget, remaining: budget - committed, social_count: Number(r.s || 0), paused, payout_method: r.m || "",
    referral_open: !paused && committed + RF_REFEREE_CENTS + RF_REFERRER_CENTS <= budget,
    social_open: !paused && Number(r.s || 0) < RF_SOCIAL_MAX && committed + RF_SOCIAL_CENTS <= budget };
}
function rfGa(req, ctx, cfg, name, params) {
  try {
    if (!cfg.gaId || !ctx || !ctx.waitUntil) return;
    const ua = req.headers.get("user-agent") || ""; if (!ua || /bot|crawl|spider|headless|curl|python|wget|grok-bot/i.test(ua)) return;
    const ck = req.headers.get("cookie") || "";
    const c = /(?:^|; )_ga=GA\d\.\d\.(\d+\.\d+)/.exec(ck), s = new RegExp("(?:^|; )_ga_" + cfg.gaId.slice(2) + "=GS\\d\\.\\d\\.s(\\d+)").exec(ck);
    const now = Math.floor(Date.now() / 1000), cid = c ? c[1] : Math.floor(Math.random() * 2147483647) + "." + now;
    const q = ["v=2", "tid=" + cfg.gaId, "cid=" + cid, "sid=" + (s ? s[1] : now), "sct=1", "seg=1", "en=" + name, "_et=100", "ep.site=" + cfg.gaSite, "ep.source_type=server", "dl=" + encodeURIComponent(new URL(req.url).origin + "/signup")];
    for (const k in params || {}) q.push("ep." + k + "=" + encodeURIComponent(String(params[k]).slice(0, 100)));
    ctx.waitUntil(fetch("https://www.google-analytics.com/g/collect?" + q.join("&"), { method: "POST", headers: { "user-agent": ua } }).catch(() => {}));
  } catch {}
}
async function rfCodeFor(db, site, email, test = 0) {
  await rfEnsure(db);
  const ex = await db.prepare("SELECT code FROM rf_codes WHERE site=? AND email=?").bind(site, email).first();
  if (ex) return ex.code;
  for (let i = 0; i < 5; i++) { const code = rfCode(); const r = await db.prepare("INSERT OR IGNORE INTO rf_codes (code,site,email,created_at,test) VALUES (?,?,?,?,?)").bind(code, site, email, rfNow(), test).run(); if (r.meta && r.meta.changes) return code; const again = await db.prepare("SELECT code FROM rf_codes WHERE site=? AND email=?").bind(site, email).first(); if (again) return again.code; }
  return null;
}
async function rfLookupCode(db, site, code) { if (!RF_CODE_RE.test(String(code || ""))) return null; await rfEnsure(db); return (await db.prepare("SELECT * FROM rf_codes WHERE code=? AND site=?").bind(code, site).first()) || null; }
// Record a completed sign-up and, for a referral, run the fraud checks and create the referral (no money is reserved until first use).
async function rfRecordSignup(env, req, ctx, cfg, { email, source, refCode, test, device, uid }) {
  const db = env.REFDB; await rfEnsure(db);
  email = String(email || "").trim().toLowerCase(); if (!email) return null;
  const ip = req.headers.get("cf-connecting-ip") || "0", ipHash = await rfHash(ip), norm = rfNorm(email);
  let refRow = null;
  if (source === "referral" && RF_OFFERS[refCode]) { source = refCode; refRow = { code: refCode, email: "" }; }
  else if (source === "referral") { refRow = await rfLookupCode(db, cfg.site, refCode); if (!refRow) source = "organic"; }
  await db.prepare("INSERT OR IGNORE INTO rf_signups (site,email,email_norm,source,ref_code,uid,ip_hash,device,created_at,test) VALUES (?,?,?,?,?,?,?,?,?,?)").bind(cfg.site, email, norm, source, refRow ? refRow.code : null, uid || null, ipHash, device || null, rfNow(), test ? 1 : 0).run();
  rfGa(req, ctx, cfg, "sign_up", { method: "email", signup_source: source });
  if (source !== "referral" && !RF_OFFERS[source]) return { source };
  const isOffer = !!RF_OFFERS[source];
  const st = await rfState(db, test ? 1 : 0, test && test.budget ? test.budget : RF_BUDGET_CENTS);
  let status = "awaiting_use", reason = null;
  const dom = norm.split("@")[1] || "";
  const refSignup = isOffer ? null : await db.prepare("SELECT ip_hash, device FROM rf_signups WHERE site=? AND email=?").bind(cfg.site, refRow.email).first();
  if (!st.referral_open) { status = "closed"; reason = "budget reached or program paused"; }
  else if (!isOffer && norm === rfNorm(refRow.email)) { status = "rejected"; reason = "self-referral (same email)"; }
  else if (RF_DISPOSABLE.has(dom)) { status = "rejected"; reason = "disposable email domain"; }
  else if (!test && refSignup && (refSignup.ip_hash === ipHash || (device && refSignup.device === device))) { status = "rejected"; reason = "self-referral (same network or device as referrer)"; }
  else if (await db.prepare("SELECT 1 FROM rf_referrals WHERE referee_norm=? AND test=? LIMIT 1").bind(norm, test ? 1 : 0).first()) { status = "rejected"; reason = "duplicate email (already referred)"; }
  else if (!test && await db.prepare("SELECT 1 FROM rf_referrals WHERE ip_hash=? AND test=0 LIMIT 1").bind(ipHash).first()) { status = "rejected"; reason = "duplicate network (IP already used for a referral)"; }
  else if (!test && device && await db.prepare("SELECT 1 FROM rf_referrals WHERE device=? AND test=0 LIMIT 1").bind(device).first()) { status = "rejected"; reason = "duplicate device"; }
  else if (!isOffer && !rfIsOwner(refRow.email) && (await db.prepare("SELECT COUNT(*) n FROM rf_referrals WHERE referrer_norm=? AND test=? AND status IN ('eligible')").bind(rfNorm(refRow.email), test ? 1 : 0).first()).n >= (test && test.perRef ? test.perRef : RF_PER_REFERRER)) { status = "closed"; reason = "referrer reached 25 paid referrals"; }
  await db.prepare("INSERT OR IGNORE INTO rf_referrals (site,code,referrer_email,referrer_norm,referee_email,referee_norm,status,reason,ip_hash,device,created_at,test) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)").bind(cfg.site, refRow.code, refRow.email, isOffer ? "" : rfNorm(refRow.email), email, norm, status, reason, ipHash, device || null, rfNow(), test ? 1 : 0).run();
  if (status === "awaiting_use") rfGa(req, ctx, cfg, "referral_signup", { signup_source: source });
  return { source, status, reason };
}
// First real use by a referred user: reserve $15 atomically against the $2,500 budget and the referrer's 25 cap, in one transaction.
async function rfMarkUsed(env, req, ctx, cfg, email, evidence, test) {
  // Rewards paused: no new reward rows (first use of a referred or offer sign-up) while REWARDS_OFF is on (Dec 8, 2026). The referral stays "awaiting_use", so it can be credited later if rewards return.
  if (rfRewardsOff(env)) return null;
  const db = env.REFDB; await rfEnsure(db); email = String(email || "").toLowerCase();
  const r = await db.prepare("SELECT * FROM rf_referrals WHERE site=? AND referee_email=? AND status='awaiting_use'").bind(cfg.site, email).first();
  if (!r) return null;
  const budget = r.test && test && test.budget ? test.budget : RF_BUDGET_CENTS, perRef = r.test && test && test.perRef ? test.perRef : RF_PER_REFERRER, now = rfNow();
  const owner = !RF_OFFERS[r.code] && rfIsOwner(r.referrer_email);
  const offerAmt = RF_OFFERS[r.code] || (owner ? RF_REFEREE_CENTS : 0);
  const ins = offerAmt ? db.prepare(`INSERT INTO rf_ledger (kind,source,site,referral_id,payee_email,payee_norm,amount_cents,status,created_at,test,paypal_email)
      SELECT CASE WHEN r.code LIKE 'offer%' THEN 'offer_new_user' ELSE 'referral_referee' END,CASE WHEN r.code LIKE 'offer%' THEN r.code ELSE 'referral' END,r.site,r.id,r.referee_email,r.referee_norm,${"?6"},'pending',?2,r.test,(SELECT paypal_email FROM rf_payees WHERE email_norm=r.referee_norm) FROM rf_referrals r
      WHERE r.id=?3 AND r.status='awaiting_use'
        AND (SELECT COALESCE(SUM(amount_cents),0) FROM rf_ledger WHERE test=?1 AND status IN ('pending','approved','paid')) + ?6 <= ?4
        AND ?5 >= 0 AND (SELECT v FROM rf_settings WHERE k='paused') IS NOT '1'`).bind(r.test, now, r.id, budget, perRef, offerAmt) : null;
  await db.batch([
    ins || db.prepare(`INSERT INTO rf_ledger (kind,source,site,referral_id,payee_email,payee_norm,amount_cents,status,created_at,test,paypal_email)
      SELECT k.kind,'referral',r.site,r.id,CASE k.kind WHEN 'referral_referee' THEN r.referee_email ELSE r.referrer_email END,CASE k.kind WHEN 'referral_referee' THEN r.referee_norm ELSE r.referrer_norm END,k.amt,'pending',?2,r.test,(SELECT paypal_email FROM rf_payees WHERE email_norm=CASE k.kind WHEN 'referral_referee' THEN r.referee_norm ELSE r.referrer_norm END)
      FROM rf_referrals r CROSS JOIN (SELECT 'referral_referee' kind, ${RF_REFEREE_CENTS} amt UNION ALL SELECT 'referral_referrer', ${RF_REFERRER_CENTS}) k
      WHERE r.id=?3 AND r.status='awaiting_use'
        AND (SELECT COALESCE(SUM(amount_cents),0) FROM rf_ledger WHERE test=?1 AND status IN ('pending','approved','paid')) + ${RF_REFEREE_CENTS + RF_REFERRER_CENTS} <= ?4
        AND (SELECT COUNT(*) FROM rf_referrals x WHERE x.referrer_norm=r.referrer_norm AND x.code NOT LIKE 'offer%' AND x.test=r.test AND x.status='eligible') < ?5
        AND (SELECT v FROM rf_settings WHERE k='paused') IS NOT '1'`).bind(r.test, now, r.id, budget, perRef),
    db.prepare("UPDATE rf_referrals SET used_at=?1, evidence=?2, status=CASE WHEN EXISTS(SELECT 1 FROM rf_ledger WHERE referral_id=?3) THEN 'eligible' ELSE 'closed' END, reason=CASE WHEN EXISTS(SELECT 1 FROM rf_ledger WHERE referral_id=?3) THEN NULL ELSE 'budget or per-referrer cap reached before first use' END, eligible_at=CASE WHEN EXISTS(SELECT 1 FROM rf_ledger WHERE referral_id=?3) THEN ?1 ELSE NULL END WHERE id=?3 AND status='awaiting_use'").bind(now, String(evidence || "").slice(0, 120), r.id),
  ]);
  const after = await db.prepare("SELECT status FROM rf_referrals WHERE id=?").bind(r.id).first();
  if (after && after.status === "eligible" && req) rfGa(req, ctx, cfg, "referral_eligible", { signup_source: RF_OFFERS[r.code] ? r.code : "referral" });
  return after && after.status;
}
async function rfSubmitShare(env, req, ctx, cfg, email, postUrl, test) {
  // Rewards paused: no new reward rows (post-link share reward) while REWARDS_OFF is on (Dec 8, 2026).
  if (rfRewardsOff(env)) return { ok: false, error: "Rewards are paused." };
  const db = env.REFDB; await rfEnsure(db);
  let u; try { u = new URL(String(postUrl || "").trim()); } catch { return { ok: false, error: "Paste the full link to your post (starting with https://)." }; }
  if (u.protocol !== "https:" || !RF_SOCIAL_HOSTS.test(u.hostname) || u.pathname.length < 2) return { ok: false, error: "Only public posts on LinkedIn, X (Twitter) or Facebook count. Paste the link to the post itself." };
  const norm = rfNorm(email), budget = test && test.budget ? test.budget : RF_BUDGET_CENTS, max = test && test.socialMax ? test.socialMax : RF_SOCIAL_MAX, t = test ? 1 : 0;
  if (await db.prepare("SELECT 1 FROM rf_ledger WHERE kind='social_share' AND payee_norm=? AND test=? AND status!='rejected'").bind(norm, t).first()) return { ok: false, error: "You already sent a post link. One share reward per person." };
  const r = await db.prepare(`INSERT INTO rf_ledger (kind,source,site,payee_email,payee_norm,amount_cents,status,detail,created_at,test,paypal_email)
    SELECT 'social_share','social_share',?2,?3,?4,${RF_SOCIAL_CENTS},'pending',?5,?6,?1,(SELECT paypal_email FROM rf_payees WHERE email_norm=?4)
    WHERE (SELECT COUNT(*) FROM rf_ledger WHERE test=?1 AND kind='social_share' AND status IN ('pending','approved','paid')) < ?7
      AND (SELECT COALESCE(SUM(amount_cents),0) FROM rf_ledger WHERE test=?1 AND status IN ('pending','approved','paid')) + ${RF_SOCIAL_CENTS} <= ?8
      AND NOT EXISTS (SELECT 1 FROM rf_ledger WHERE kind='social_share' AND payee_norm=?4 AND test=?1 AND status!='rejected')
      AND (SELECT v FROM rf_settings WHERE k='paused') IS NOT '1'`).bind(t, cfg.site, email, norm, u.toString().slice(0, 500), rfNow(), max, budget).run();
  if (!(r.meta && r.meta.changes)) return { ok: false, error: "Sorry, the share reward is full (it was limited to the first 5 people)." };
  rfGa(req, ctx, cfg, "social_share_submitted", { network: /linkedin/.test(u.hostname) ? "linkedin" : /facebook|fb\.com/.test(u.hostname) ? "facebook" : "x" });
  return { ok: true };
}


async function rfSavePaypal(db, accountEmail, paypal) {
  paypal = String(paypal || "").trim().toLowerCase();
  if (!RF_EMAIL_RE.test(paypal)) return { ok: false, error: rfW("Enter a valid PayPal email address.", "Enter a valid email address.") };
  const norm = rfNorm(accountEmail), now = rfNow();
  await rfEnsure(db);
  await db.batch([
    db.prepare("INSERT INTO rf_payees (email_norm,paypal_email,updated_at) VALUES (?,?,?) ON CONFLICT(email_norm) DO UPDATE SET paypal_email=excluded.paypal_email, updated_at=excluded.updated_at").bind(norm, paypal, now),
    db.prepare("UPDATE rf_ledger SET paypal_email=? WHERE payee_norm=?").bind(paypal, norm),
  ]);
  return { ok: true };
}
async function rfCardData(env, cfg, email, origin) {
  const db = env.REFDB, st = await rfState(db), code = await rfCodeFor(db, cfg.site, email);
  const refs = (await db.prepare("SELECT status FROM rf_referrals WHERE code=? AND test=0").bind(code).all()).results || [];
  const led = (await db.prepare("SELECT kind,amount_cents,status FROM rf_ledger WHERE payee_norm=? AND test=0 AND status!='rejected'").bind(rfNorm(email)).all()).results || [];
  const owed = led.filter((x) => x.status !== "paid").reduce((a, x) => a + x.amount_cents, 0), paid = led.filter((x) => x.status === "paid").reduce((a, x) => a + x.amount_cents, 0);
  const waiting = refs.filter((x) => x.status === "awaiting_use").length, eligible = refs.filter((x) => x.status === "eligible").length;
  const shared = led.some((x) => x.kind === "social_share");
  const pay = await db.prepare("SELECT paypal_email FROM rf_payees WHERE email_norm=?").bind(rfNorm(email)).first();
  return { owner: rfIsOwner(email), code, link: origin + "/signup?ref=" + code, owed_cents: owed, paid_cents: paid, waiting, eligible, at_max: eligible >= RF_PER_REFERRER, shared, paypal_email: (pay && pay.paypal_email) || "", state: st };
}
function rfShareLine(cfg) { return cfg.shareLine || ("I use " + cfg.brand + ". Free to sign up, no card needed:"); }
function rfSharePost(cfg, link) { return rfShareLine(cfg) + " " + link; }
function rfAllowSelfScript(h) {
  const csp = h.get("content-security-policy"); if (!csp) return;
  if (/script-src/.test(csp)) { if (!/script-src[^;]*'self'/.test(csp)) h.set("content-security-policy", csp.replace(/script-src/, "script-src 'self'")); }
  else h.set("content-security-policy", csp.replace("default-src 'none';", "default-src 'none'; script-src 'self';"));
}
function rfCardScript() { return '<script src="/signup/rf/card-ui.js" defer></script>'; }
var RF_CARD_UI_JS = `(function(){var KEY='rf-card-dismissed';
function card(){return document.getElementById('rf-card')}
function apply(){var c=card(); if(!c) return; var on=true; try{on=localStorage.getItem(KEY)!=='1'}catch(e){} c.setAttribute('data-open', on?'1':'0');}
function copy(text,btn,ok){var old=btn&&btn.textContent; function done(){if(!btn)return; btn.textContent=ok||'Copied!'; setTimeout(function(){btn.textContent=old},2000)} function fb(){var inp=document.getElementById('rf-link'); var t=inp; var made=false; if(!t){t=document.createElement('textarea'); t.value=text; t.setAttribute('readonly',''); t.style.cssText='position:fixed;left:0;top:0;width:1px;height:1px;opacity:0.01'; document.body.appendChild(t); made=true;} else {t.removeAttribute('readonly'); t.value=text} t.focus(); t.select(); try{t.setSelectionRange(0,(t.value||text).length)}catch(e){} try{document.execCommand('copy'); done()}catch(e){} if(made) document.body.removeChild(t); else t.setAttribute('readonly','')}
if(navigator.clipboard&&navigator.clipboard.writeText) navigator.clipboard.writeText(text).then(done,fb); else fb()}
document.addEventListener('click',function(e){var t=e.target&&e.target.closest&&e.target.closest('[data-rf]'); if(!t)return; var c=card(); if(!c)return; var act=t.getAttribute('data-rf'), link=c.getAttribute('data-link')||'', post=c.getAttribute('data-post')||'';
if(act==='copy-link'){e.preventDefault(); var inp=document.getElementById('rf-link'); if(inp){inp.removeAttribute('readonly'); inp.focus(); inp.select(); try{inp.setSelectionRange(0,inp.value.length)}catch(x){}} copy(link,t,'Copied!'); if(inp) inp.setAttribute('readonly','')}
else if(act==='copy-post'){e.preventDefault(); copy(post,t,'Copied!')}
else if(act==='share-li'){e.preventDefault(); copy(post,t,'Post text copied, paste it in'); setTimeout(function(){window.open('https://www.linkedin.com/sharing/share-offsite/?url='+encodeURIComponent(link),'_blank','noopener,noreferrer')},200)}
else if(act==='close'){e.preventDefault(); try{localStorage.setItem(KEY,'1')}catch(x){} apply()}
else if(act==='open'){e.preventDefault(); try{localStorage.removeItem(KEY)}catch(x){} apply()}
},true);
function boot(){apply()}
if(document.readyState==='loading') document.addEventListener('DOMContentLoaded',boot); else boot();
if(window.MutationObserver){var mo=new MutationObserver(function(){if(card()&&!card().hasAttribute('data-open')) apply()}); mo.observe(document.documentElement,{childList:true,subtree:true})}
})();`;
function rfOgTags(cfg, url) {
  const title = cfg.ogTitle || (cfg.brand + " | Sign up free");
  const desc = cfg.ogDesc || ("Create a free " + cfg.brand + " account. No card needed.");
  const canon = url.origin + "/signup" + (url.search || "");
  const img = cfg.ogImage || (url.origin + "/signup/rf/og.jpg");
  return `<meta property="og:type" content="website"><meta property="og:site_name" content="${rfEsc(cfg.brand)}"><meta property="og:title" content="${rfEsc(title)}"><meta property="og:description" content="${rfEsc(desc)}"><meta property="og:url" content="${rfEsc(canon)}"><meta property="og:image" content="${rfEsc(img)}"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630"><meta name="twitter:card" content="summary_large_image"><meta name="twitter:title" content="${rfEsc(title)}"><meta name="twitter:description" content="${rfEsc(desc)}"><meta name="twitter:image" content="${rfEsc(img)}">`;
}
function rfCardHtml(cfg, d, msg) {
  const a = cfg.accent || "#2563eb", st = d.state;
  if (!st.referral_open && !d.owed_cents && !d.paid_cents) return "";
  const post = rfSharePost(cfg, d.link);
  const xUrl = "https://twitter.com/intent/tweet?text=" + encodeURIComponent(rfShareLine(cfg)) + "&url=" + encodeURIComponent(d.link);
  const liUrl = "https://www.linkedin.com/sharing/share-offsite/?url=" + encodeURIComponent(d.link);
  const fbUrl = "https://www.facebook.com/sharer/sharer.php?u=" + encodeURIComponent(d.link);
  const btn = `display:inline-flex;align-items:center;justify-content:center;gap:6px;border:0;border-radius:8px;padding:8px 12px;font:600 13px system-ui;cursor:pointer;text-decoration:none;white-space:nowrap`;
  const shareBtns = st.referral_open && !d.at_max ? `<div class="rf-share" style="display:flex;flex-wrap:wrap;gap:6px;margin:10px 0 0">
<a href="${rfEsc(xUrl)}" target="_blank" rel="noopener noreferrer" style="${btn};background:#111;color:#fff">Share on X</a>
<a href="${rfEsc(liUrl)}" target="_blank" rel="noopener noreferrer" data-rf="share-li" style="${btn};background:#0a66c2;color:#fff">Share on LinkedIn</a>
<a href="${rfEsc(fbUrl)}" target="_blank" rel="noopener noreferrer" style="${btn};background:#1877f2;color:#fff">Share on Facebook</a>
<button type="button" data-rf="copy-post" style="${btn};background:#f1f5f9;color:#111827;border:1px solid #cbd5e1">Copy post</button>
</div>
<p class="rf-post" style="margin:8px 0 0;font-size:12px;color:#4b5563">${rfEsc(post)}</p>` : "";
  const proof = st.social_open && !d.shared ? `<form method="post" action="/signup/rf/share" style="margin:10px 0 0"><label for="rf-share-url" style="display:block;font-weight:600;font-size:13px;margin:0 0 4px">Posted it? Paste the post link to get $1</label><div style="display:flex;gap:6px"><input id="rf-share-url" name="url" type="url" required placeholder="https://www.linkedin.com/posts/..." style="flex:1;min-width:0;padding:8px 10px;border:1px solid #cbd5e1;border-radius:8px;font:inherit;font-size:13px"><button type="submit" style="${btn};background:${a};color:#fff">Send</button></div><p style="font-size:12px;color:#6b7280;margin:4px 0 0">First 5 people, one per person, on LinkedIn, X or Facebook. ${rfW("Paid by PayPal after DRV Staffing approves the post.", "Sent by email as a gift card or prepaid card you choose, after DRV Staffing approves the post.")}</p></form>` : d.shared ? `<p style="font-size:12px;color:#6b7280;margin:8px 0 0">Thanks, your post link is in for review.</p>` : "";
  const offer = st.referral_open && d.owner ? `<p style="margin:0 0 8px;font-size:14px">Owner link: each person who signs up free with it and uses ${rfEsc(cfg.brand)} once gets <b>$5</b>. No referrer reward is created for your own accounts.</p>` : st.referral_open ? (d.at_max ? `<p style="margin:0 0 8px;font-size:14px">You reached the maximum of 25 paid referrals. Thank you!</p>` : "") : `<p style="margin:0 0 8px;font-size:14px">The referral test has ended. Rewards you already earned will still be reviewed.</p>`;
  const pending = (d.owed_cents || d.waiting || d.paid_cents) ? `<p style="margin:8px 0 0;font-size:13px">${d.owed_cents ? `Pending earnings: <b>${rfMoney(d.owed_cents)}</b>` : ""}${d.waiting ? `${d.owed_cents ? " · " : ""}${d.waiting} signed up, waiting for first use` : ""}${d.paid_cents ? `${d.owed_cents || d.waiting ? " · " : ""}${rfMoney(d.paid_cents)} paid` : ""}</p>` : "";
  const paypal = `<form method="post" action="/signup/rf/paypal" style="margin:10px 0 0"><label for="rf-paypal" style="display:block;font-weight:600;font-size:13px;margin:0 0 4px">${rfW("PayPal email (for payouts)", "Email for your reward")}</label><div style="display:flex;gap:6px"><input id="rf-paypal" name="paypal_email" type="email" autocomplete="email" placeholder="you@example.com" value="${rfEsc(d.paypal_email || "")}" style="flex:1;min-width:0;padding:8px 10px;border:1px solid #cbd5e1;border-radius:8px;font:inherit;font-size:13px"><button type="submit" style="${btn};background:#f1f5f9;color:#111827;border:1px solid #cbd5e1">Save</button></div><p style="font-size:12px;color:#6b7280;margin:4px 0 0">${rfW("Optional. We use this only to send a reward by PayPal after it is approved. No money is sent automatically.", "Optional. Your reward is emailed to your account email unless you enter a different one. It is sent as a gift card or prepaid card you choose, only after it is approved. Nothing is sent automatically.")}</p></form>`;
  const rules = `<details class="rf-rules" style="margin:8px 0 0"><summary style="cursor:pointer;font-size:12px;color:#6b7280">Rules</summary><p style="font-size:11px;color:#6b7280;margin:6px 0 0">Limited-time test. Give $5, get $5, up to 25 paid referrals per person. The test ends when the $2,500 total is used up. A referral counts after the new person signs up free and uses the tool once. Self-referrals, duplicate people or devices, and disposable emails do not count. ${rfW("Every reward is paid by PayPal after DRV Staffing approves it. Add your PayPal email below so we know where to send it.", "Every reward is sent by email, as a gift card or prepaid card you choose, after DRV Staffing approves it. Add a different email below if you do not want it sent to your account email.")}</p></details>`;
  const linkRow = st.referral_open && !d.at_max ? `<label for="rf-link" style="display:block;font-weight:600;font-size:13px;margin:0 0 4px">Your link</label><div style="display:flex;gap:6px;align-items:stretch"><input id="rf-link" readonly value="${rfEsc(d.link)}" style="flex:1;min-width:0;padding:8px 10px;border:1px solid #cbd5e1;border-radius:8px;font:12px ui-monospace,Menlo,monospace;background:#f8fafc"><button type="button" data-rf="copy-link" style="${btn};background:${a};color:#fff;min-width:76px">Copy</button></div>` : "";
  return `<div id="rf-card" data-link="${rfEsc(d.link)}" data-post="${rfEsc(post)}" data-open="1" style="font:14px/1.45 system-ui,-apple-system,Segoe UI,Roboto,sans-serif;color:#111827;position:relative;z-index:40;width:100%;box-sizing:border-box;background:#fff;border-bottom:1px solid #e5e7eb">
<button type="button" class="rf-chip" data-rf="open" style="display:none;width:100%;text-align:left;background:#fff;border:0;padding:10px 14px;font:600 14px system-ui;color:${a};cursor:pointer">Refer and earn</button>
<div class="rf-panel" style="padding:12px 14px 14px;max-width:640px">
<div style="display:flex;align-items:flex-start;justify-content:space-between;gap:10px">
<h2 style="font-size:16px;line-height:1.3;margin:0;font-weight:700;color:#111827">Give $5, get $5. Share your link.</h2>
<button type="button" data-rf="close" aria-label="Close" style="flex:0 0 auto;width:32px;height:32px;border:0;background:transparent;font:700 20px/1 system-ui;color:#6b7280;cursor:pointer">×</button>
</div>
${msg ? `<p style="background:#f1f5f9;border-radius:7px;padding:7px 9px;margin:8px 0 0;font-size:13px">${rfEsc(msg)}</p>` : ""}
${offer}${linkRow}${shareBtns}${proof}${pending}${paypal}${rules}
</div>
<style>#rf-card[data-open="0"] .rf-panel{display:none}#rf-card[data-open="0"] .rf-chip{display:block}#rf-card[data-open="1"] .rf-chip{display:none}#rf-card *{box-sizing:border-box}</style>
${rfCardScript()}
</div>`;
}
function rfBannerHtml(cfg, arm) {
  const a = cfg.accent || "#2563eb", amt = arm === "offer1" ? "$1" : "$5";
  return `<div id="rf-banner" style="background:${a}14;border:1px solid ${a}55;color:#111827;border-radius:10px;padding:10px 12px;margin:0 0 14px;font-size:14px">${arm === "referral" ? "<b>You were referred.</b> " : "<b>Sign-up bonus.</b> "}Sign up free, use ${rfEsc(cfg.brand)} once, and you get <b>${amt}</b> as a thank-you. Limited-time test, one per person, ${rfW("paid by PayPal after approval.", "sent by email as a gift card or prepaid card you choose, after approval.")}</div>`;
}
// Admin: global JSON list + per-source sign-up counts + committed vs budget.
async function rfAdmin(req, env, url, cfg) {
  const db = env.REFDB; await rfEnsure(db);
  if (!rfAdminOk(req, cfg.adminToken(env))) return rfJson({ error: "not authorized" }, 401);
  const p = url.pathname;
  if (req.method === "GET") {
    const test = url.searchParams.get("test") === "1" ? 1 : 0;
    const st = await rfState(db, test);
    const ppc = rfPayConf(env); let ppRefresh = null;
    if (ppc) { try { ppRefresh = await rfPpRefreshAll(env); } catch (e) { ppRefresh = { error: String(e && e.message || e).slice(0, 120) }; } }
    const ledger = (await db.prepare("SELECT l.id,l.kind,l.source,l.site,l.payee_email,l.amount_cents,l.status,l.detail,l.note,l.created_at,l.updated_at,l.referral_id,r.referee_email,r.referrer_email,COALESCE(l.paypal_email,p.paypal_email) AS paypal_email FROM rf_ledger l LEFT JOIN rf_referrals r ON r.id=l.referral_id LEFT JOIN rf_payees p ON p.email_norm=l.payee_norm WHERE l.test=? ORDER BY l.id DESC LIMIT 1000").bind(test).all()).results || [];
    const refs = (await db.prepare("SELECT id,site,code,referrer_email,referee_email,status,reason,evidence,created_at,used_at,eligible_at FROM rf_referrals WHERE test=? ORDER BY id DESC LIMIT 1000").bind(test).all()).results || [];
    const src = (await db.prepare("SELECT site,source,COUNT(*) n FROM rf_signups WHERE test=? AND email NOT LIKE '%@example.com' GROUP BY site,source").bind(test).all()).results || [];
    const z = () => ({ organic: 0, invite: 0, offer1: 0, offer5: 0, referral: 0 }); const by = {}; const tot = z();
    for (const r of src) { (by[r.site] ||= z())[r.source] = r.n; tot[r.source] = (tot[r.source] || 0) + r.n; }
    const armRows = (await db.prepare("SELECT CASE WHEN code LIKE 'offer%' THEN code ELSE 'referral' END arm, status, COUNT(*) n FROM rf_referrals WHERE test=? AND referee_email NOT LIKE '%@example.com' GROUP BY 1,2").bind(test).all()).results || [];
    const arms = {}; for (const r of armRows) (arms[r.arm] ||= {})[r.status] = r.n;
    const sum = (f) => ledger.filter(f).reduce((a, x) => a + x.amount_cents, 0);
    const lastPay = {}; for (const x of ((await db.prepare("SELECT ledger_id,status,error,batch_id,updated_at FROM rf_payouts WHERE id IN (SELECT MAX(id) FROM rf_payouts GROUP BY ledger_id)").all()).results || [])) lastPay[x.ledger_id] = x;
    const paidToday = await rfPpToday(db, test);
    return rfJson({
      program: { budget: rfMoney(st.budget), committed: rfMoney(st.committed), remaining: rfMoney(st.remaining), committed_cents: st.committed, budget_cents: st.budget, referral_offer_showing: st.referral_open, social_offer_showing: st.social_open, social_shares_used: `${st.social_count} of ${RF_SOCIAL_MAX}`, paused: st.paused, payout_method: st.payout_method || "(not set)", paypal: { provider: RF_PROV, connected: !!ppc, env: ppc ? ppc.env : null, daily_cap: rfMoney(RF_PAYOUT_DAILY_CENTS), paid_today: rfMoney(paidToday), note: ppc ? (rfIsTm(ppc) ? (!ppc.campaign && !ppc.products.length ? "Tremendous connected, but no campaign yet: set TREMENDOUS_CAMPAIGN_ID. " : "") + (ppc.env === "live" ? "LIVE: Approve and pay sends real rewards funded from the Tremendous account." : "Sandbox: test rewards only, no real money.") : (ppc.env === "live" ? "LIVE: Approve and pay sends real money from the PayPal business account." : "Sandbox: test money only.")) : "PayPal not connected yet. Add Worker secrets PAYPAL_CLIENT_ID, PAYPAL_CLIENT_SECRET and PAYPAL_ENV (sandbox or live)." }, rules: "Arms: plain /signup and invite links pay nothing; ?offer=1 pays the new user $1; ?offer=5 pays the new user $5; ?ref=CODE pays the new user $5 and the referrer $5 (max 25 per referrer = $125); $1 per social share, 5 total, one per person; everything stops at $2,500 committed (pending + approved + paid). " + rfW("Payouts are paid by PayPal after DRV Staffing approves them.", "Rewards are emailed as a gift card or prepaid card after DRV Staffing approves them.") },
      totals: { pending_cents: sum((x) => x.status === "pending"), approved_cents: sum((x) => x.status === "approved"), paid_cents: sum((x) => x.status === "paid") },
      arm_funnel: { note: "Rewarded arms only. awaiting_use = signed up, not used yet; eligible = used once, reward reserved; closed = budget/cap reached; rejected = fraud checks.", arms },
      signups_by_source: { since: "Dec 6, 2026 (when source tagging started); @example.com tests excluded", total: tot, by_site: by },
      pending_payouts: ledger.filter((x) => x.status === "pending" || x.status === "approved").map((x) => ({ id: x.id, who: x.payee_email, site: x.site, amount: rfMoney(x.amount_cents), source: x.source, role: x.kind === "referral_referee" ? "referred new user ($5)" : x.kind === "referral_referrer" ? "referrer ($5)" : x.kind === "offer_new_user" ? (x.source === "offer1" ? "sign-up offer ($1)" : "sign-up offer ($5)") : x.kind === "owner_test" ? "owner test ($1, payout check)" : "social share ($1)", status: x.status, payout_status: (lastPay[x.id] || {}).status || undefined, payout_error: (lastPay[x.id] || {}).error || undefined, payout_batch_id: (lastPay[x.id] || {}).batch_id || undefined, paypal_email: x.paypal_email || undefined, post_url: x.detail || undefined, referred_user: x.kind === "referral_referrer" ? x.referee_email : undefined, referred_by: x.kind === "referral_referee" ? x.referrer_email : undefined, created_at: x.created_at })),
      recently_paid: ledger.filter((x) => x.status === "paid").slice(0, 20).map((x) => ({ id: x.id, who: x.payee_email, paypal_email: x.paypal_email || undefined, site: x.site, amount: rfMoney(x.amount_cents), source: x.source, payout_batch_id: (lastPay[x.id] || {}).batch_id || undefined, updated_at: x.updated_at })),
      ledger, referrals: refs,
      how_to_review: "POST /api/admin/invites/referrals/pay with {\"ids\":[ledger id]} approves and pays by " + rfW("PayPal", "Tremendous") + " (only when " + rfW("PayPal", "Tremendous") + " is connected; one payout per reward; $100 per day max). POST .../payouts/refresh re-checks PENDING or UNCLAIMED payouts. Or POST /api/admin/invites/referrals/status with JSON {\"ids\":[ledger ids],\"status\":\"approved\"|\"paid\"|\"rejected\",\"note\":\"...\"}. Rejecting frees that amount from the budget.",
    });
  }
  let b = {}; try { b = await req.json(); } catch {}
  if (p.endsWith("/pay") && req.method === "POST") { // only the admin token gets here; one click = one batch of at most 10 rewards
    const ids = [...new Set((Array.isArray(b.ids) ? b.ids : [b.id]).map(Number).filter((x) => x > 0))].slice(0, 10);
    if (!ids.length) return rfJson({ error: "need ids" }, 400);
    const pcf = rfPayConf(env), pname = rfW("PayPal", "Tremendous");
    if (!pcf) return rfJson({ ok: false, error: pname + " not connected yet", results: ids.map((id) => ({ id, ok: false, code: "not_connected", error: pname + " not connected yet" })) }, 503);
    const t = rfTestOpts(req, cfg, env), tt = t && pcf.env === "mock" ? { budget: t.budget, perRef: t.perRef, dailyCap: Number(req.headers.get("x-referral-test-daily-cap")) || 0 } : null;
    const results = []; for (const id of ids) { try { results.push(await rfPayOne(env, id, tt || {})); } catch (e) { console.error("rf pay", e && e.message); results.push({ id, ok: false, code: "error", error: String(e && e.message || e).slice(0, 160) }); } }
    return rfJson({ ok: results.every((x) => x.ok), results });
  }
  if (p.endsWith("/payouts/refresh") && req.method === "POST") return rfJson(await rfPpRefreshAll(env));
  if (p.endsWith("/status") && req.method === "POST") {
    const ids = (Array.isArray(b.ids) ? b.ids : [b.id]).map(Number).filter((x) => x > 0), s = String(b.status || "");
    if (["paid", "rejected", "pending"].includes(s)) { const busy = []; for (const id of ids) { const o = await db.prepare("SELECT 1 FROM rf_payouts WHERE ledger_id=? AND status IN ('CLAIMED','UNKNOWN','PENDING','UNCLAIMED','ONHOLD','SUCCESS') LIMIT 1").bind(id).first(); if (o) busy.push(id); } if (busy.length) return rfJson({ error: "A " + rfW("PayPal payout", "Tremendous payout") + " is in progress or complete for reward(s) " + busy.join(", ") + ". Use Refresh " + rfW("PayPal", "Tremendous") + " status instead.", blocked: busy }, 409); }
    if (!["approved", "paid", "rejected", "pending"].includes(s) || !ids.length) return rfJson({ error: "need ids and status approved|paid|rejected|pending" }, 400);
    let n = 0;
    for (const id of ids) {
      if (s === "pending") { // re-open only if the budget still has room
        const r = await db.prepare(`UPDATE rf_ledger SET status='pending', updated_at=?2 WHERE id=?1 AND status='rejected' AND (SELECT COALESCE(SUM(amount_cents),0) FROM rf_ledger WHERE test=rf_ledger.test AND status IN ('pending','approved','paid')) + amount_cents <= ${RF_BUDGET_CENTS}`).bind(id, rfNow()).run(); n += r.meta.changes || 0; continue;
      }
      const r = await db.prepare("UPDATE rf_ledger SET status=?, note=COALESCE(?,note), updated_at=? WHERE id=?").bind(s, b.note ? String(b.note).slice(0, 300) : null, rfNow(), id).run(); n += r.meta.changes || 0;
    }
    return rfJson({ ok: true, updated: n });
  }
  if (p.endsWith("/settings") && req.method === "POST") {
    if (b.payout_method != null) await db.prepare("INSERT INTO rf_settings (k,v) VALUES ('payout_method',?) ON CONFLICT(k) DO UPDATE SET v=excluded.v").bind(String(b.payout_method).slice(0, 120)).run();
    if (b.paused != null) await db.prepare("INSERT INTO rf_settings (k,v) VALUES ('paused',?) ON CONFLICT(k) DO UPDATE SET v=excluded.v").bind(b.paused ? "1" : "0").run();
    return rfJson({ ok: true, state: await rfState(db) });
  }
  if (p.endsWith("/purge-test") && req.method === "POST") { // removes ONLY rows flagged test=1 or @example.com rows
    const out = [];
    for (const t of ["rf_ledger", "rf_referrals", "rf_signups", "rf_codes"]) { const col = t === "rf_ledger" ? "payee_email" : t === "rf_referrals" ? "referee_email" : "email"; const r = await db.prepare(`DELETE FROM ${t} WHERE test=1 OR ${col} LIKE '%@example.com'${t === "rf_referrals" ? " OR referrer_email LIKE '%@example.com'" : ""}`).run(); out.push([t, r.meta.changes]); } const pq = await db.prepare("DELETE FROM rf_payouts WHERE test=1 OR receiver LIKE '%@example.com'").run(); out.push(["rf_payouts", pq.meta.changes]); const pe = await db.prepare("DELETE FROM rf_payees WHERE email_norm LIKE '%@example.com' OR paypal_email LIKE '%@example.com'").run(); out.push(["rf_payees", pe.meta.changes]);
    return rfJson({ ok: true, deleted: out });
  }
  if (p.endsWith("/recheck") && req.method === "POST" && cfg.recheck) return rfJson(await cfg.recheck(env, req));
  return rfJson({ error: "not found" }, 404);
}

// ===== PayPal Payouts (Dec 6, 2026) =====
// Runs only when the admin token clicks "Approve and pay". Never on a schedule. Credentials come from Worker secrets
// PAYPAL_CLIENT_ID, PAYPAL_CLIENT_SECRET and PAYPAL_ENV (sandbox|live; anything else or missing means sandbox, so no real money by accident).
// One payout per reward: sender_batch_id = "rf-<reward id>" (a retry after a definite failure adds "-a<attempt>"), also sent as PayPal-Request-Id.
var RF_PAYOUT_DAILY_CENTS = 10000;
var RF_PP_LIVE = ["CLAIMED", "UNKNOWN", "PENDING", "UNCLAIMED", "ONHOLD", "SUCCESS"]; // block a new attempt and count toward the daily cap
var RF_PP_OPEN = ["PENDING", "UNCLAIMED", "ONHOLD"]; // waiting on PayPal or the recipient: refreshed on demand
var RF_PP_BAD = new Set(["FAILED", "RETURNED", "BLOCKED", "REFUNDED", "REVERSED", "DENIED", "CANCELED"]);
var rfEtDay = () => new Date().toLocaleDateString("en-CA", { timeZone: "America/New_York" });

// ===== Payout provider switch (Dec 6, 2026) =====
// PAYOUT_PROVIDER = "tremendous" switches payouts (and the wording below) to Tremendous, but only when TREMENDOUS_API_KEY is also set.
// Missing, "paypal" or anything else keeps today's PayPal behaviour and wording exactly. Worker secrets for Tremendous:
//   TREMENDOUS_API_KEY (required), TREMENDOUS_ENV (sandbox|production, default sandbox), TREMENDOUS_FUNDING_SOURCE_ID (default BALANCE),
//   TREMENDOUS_CAMPAIGN_ID (the campaign that defines which gift cards / prepaid cards the recipient can pick; or TREMENDOUS_PRODUCT_IDS, comma separated).
var RF_PROV = "paypal";
function rfProvider(env) { return String(env.PAYOUT_PROVIDER || "").trim().toLowerCase() === "tremendous" && String(env.TREMENDOUS_API_KEY || "").trim() ? "tremendous" : "paypal"; }
function rfSetProv(env) { RF_PROV = rfProvider(env); }
var rfW = (pp, tm) => (RF_PROV === "tremendous" ? tm : pp); // wording switch: first text = PayPal (live today), second = Tremendous
function rfTmConf(env) {
  const key = String(env.TREMENDOUS_API_KEY || "").trim(); if (!key) return null;
  const e = String(env.TREMENDOUS_ENV || "sandbox").toLowerCase();
  const extra = { provider: "tremendous", key, funding: String(env.TREMENDOUS_FUNDING_SOURCE_ID || "BALANCE").trim(), campaign: String(env.TREMENDOUS_CAMPAIGN_ID || "").trim(), products: String(env.TREMENDOUS_PRODUCT_IDS || "").split(",").map((x) => x.trim()).filter(Boolean) };
  if (e === "mock" && env.TREMENDOUS_MOCK_BASE) return Object.assign({ env: "mock", base: String(env.TREMENDOUS_MOCK_BASE).replace(/\/+$/, "") }, extra); // local tests only
  const live = e === "production" || e === "live"; // anything else means sandbox, so no real money by accident
  return Object.assign({ env: live ? "live" : "sandbox", base: live ? "https://api.tremendous.com/api/v2" : "https://testflight.tremendous.com/api/v2" }, extra);
}
function rfPayConf(env) { return rfProvider(env) === "tremendous" ? rfTmConf(env) : rfPpConf(env); }
var rfIsTm = (pp) => !!pp && pp.provider === "tremendous";
async function rfTmCall(tm, method, path, body) {
  const h = { authorization: "Bearer " + tm.key, accept: "application/json" }; if (body) h["content-type"] = "application/json";
  const r = await fetch(tm.base + path, { method, headers: h, body: body ? JSON.stringify(body) : undefined, signal: AbortSignal.timeout(20000) });
  const j = await r.json().catch(() => ({}));
  return { status: r.status, ok: r.ok, j };
}
function rfTmErr(j) { try { const e = j && j.errors; if (!e) return "Tremendous error"; const pl = e.payload && typeof e.payload === "object" ? JSON.stringify(e.payload) : (e.payload || ""); return String([e.message, pl].filter(Boolean).join(": ")).slice(0, 240); } catch { return "Tremendous error"; } }
// Tremendous order -> our payout status vocabulary. Order statuses: OPEN, PENDING APPROVAL, PENDING INTERNAL PAYMENT APPROVAL, PENDING SETTLEMENT, EXECUTED, FAILED, CANCELED.
// Reward delivery statuses: PENDING, SCHEDULED, SUCCEEDED, FAILED. "paid" = order EXECUTED and the email delivered.
function rfTmMap(o) {
  const os = String(o && o.status || "").toUpperCase(), rw = (o && o.rewards && o.rewards[0]) || {}, ds = String(rw.delivery && rw.delivery.status || "").toUpperCase();
  if (os === "CANCELED") return { st: "CANCELED", err: "Tremendous canceled the order" };
  if (os === "FAILED") return { st: "FAILED", err: "Tremendous order failed (for example not enough funds)" };
  if (os === "EXECUTED") {
    if (ds === "FAILED") return { st: "ONHOLD", err: "Order paid but the email could not be delivered. Do not resend: check the reward in the Tremendous dashboard." }; // funds are spent, so block a second order
    if (!ds || ds === "SUCCEEDED") return { st: "SUCCESS" };
    return { st: "PENDING" }; // PENDING / SCHEDULED: paid, email going out
  }
  return { st: "PENDING" }; // OPEN, PENDING APPROVAL, PENDING INTERNAL PAYMENT APPROVAL, PENDING SETTLEMENT
}
async function rfTmSync(env, tm, p) { // ask Tremendous for one order's current status (by order id, else by our external_id)
  const ref = p.batch_id || p.sender_batch_id; if (!ref) return p.status;
  const r = await rfTmCall(tm, "GET", "/orders/" + encodeURIComponent(ref));
  if (!r.ok) return p.status;
  const o = r.j && r.j.order; if (!o) return p.status;
  const m = rfTmMap(o), rw = (o.rewards && o.rewards[0]) || {};
  if (m.st !== p.status || (m.err && m.err !== p.error)) await rfPpApply(env.REFDB, Object.assign({}, p, { batch_id: p.batch_id || o.id }), m.st, m.err || "", rw.id || null);
  return m.st;
}
async function rfTmSend(env, tm, claimed, sid, id, receiver, amount) { // create (or idempotently re-create) the order; external_id = our payout id, so a repeat never sends twice
  const db = env.REFDB;
  const reward = { value: { denomination: amount / 100, currency_code: "USD" }, delivery: { method: "EMAIL" }, recipient: { email: receiver },
    meta: { sender_name: "DRV Staffing", subject_line: "Your reward from DRV Staffing", message: "Thank you for trying our tools. Pick your reward below." } };
  if (tm.campaign) reward.campaign_id = tm.campaign; else reward.products = tm.products;
  const body = { external_id: sid, payment: { funding_source_id: tm.funding }, reward };
  let r;
  try { r = await rfTmCall(tm, "POST", "/orders", body); }
  catch (e) { await db.prepare("UPDATE rf_payouts SET status='UNKNOWN', error=?, updated_at=? WHERE id=?").bind(String(e && e.message || e).slice(0, 240), rfNow(), claimed.id).run(); return { id, ok: false, code: "unknown", error: "Could not confirm with Tremendous (" + String(e && e.message || e).slice(0, 120) + "). Click again to retry safely; the same order id means it will not send twice." }; }
  if (!r.ok) {
    const err = rfTmErr(r.j);
    if (r.status >= 500 || r.status === 429) { await db.prepare("UPDATE rf_payouts SET status='UNKNOWN', error=?, updated_at=? WHERE id=?").bind(err, rfNow(), claimed.id).run(); return { id, ok: false, code: "unknown", error: "Tremendous is busy (" + (err || "HTTP " + r.status) + "). Click again to retry safely." }; }
    if (r.status === 409) { await db.prepare("UPDATE rf_payouts SET status='UNKNOWN', error=?, updated_at=? WHERE id=?").bind("Conflict: an order with this id already exists with different details. " + err, rfNow(), claimed.id).run(); return { id, ok: false, code: "unknown", error: "Tremendous already has an order for this reward id with different details. Check the Tremendous dashboard before paying again." }; }
    await rfPpApply(db, claimed, "FAILED", (r.status === 401 ? "Tremendous sign-in failed (check the API key): " : "") + (err || "Tremendous rejected the order (HTTP " + r.status + ")"), null);
    return { id, ok: false, code: "failed", error: err || "Tremendous rejected the order", paypal_status: "FAILED", provider: "tremendous" };
  }
  const o = (r.j && r.j.order) || {}, rw = (o.rewards && o.rewards[0]) || {}, m = rfTmMap(o);
  await db.prepare("UPDATE rf_payouts SET batch_id=?, status='PENDING', updated_at=? WHERE id=?").bind(o.id || null, rfNow(), claimed.id).run();
  claimed.batch_id = o.id || null; claimed.status = "PENDING";
  if (m.st !== "PENDING" || rw.id) await rfPpApply(db, claimed, m.st, m.err || "", rw.id || null);
  const fin = await db.prepare("SELECT status, error FROM rf_payouts WHERE id=?").bind(claimed.id).first();
  return { id, ok: !RF_PP_BAD.has(fin.status), paid: fin.status === "SUCCESS", paypal_status: fin.status, provider: "tremendous", payout_batch_id: o.id || undefined, error: fin.error || undefined, env: tm.env };
}
function rfPpConf(env) {
  const id = env.PAYPAL_CLIENT_ID, sec = env.PAYPAL_CLIENT_SECRET; if (!id || !sec) return null;
  let e = String(env.PAYPAL_ENV || "sandbox").toLowerCase();
  if (e === "mock" && env.PAYPAL_MOCK_BASE) return { id, sec, env: "mock", base: String(env.PAYPAL_MOCK_BASE).replace(/\/+$/, "") }; // local tests only: the live Workers have no PAYPAL_MOCK_BASE
  if (e !== "live" && e !== "sandbox") e = "sandbox";
  return { id, sec, env: e, base: e === "live" ? "https://api-m.paypal.com" : "https://api-m.sandbox.paypal.com" };
}
var rfPpTok = {};
async function rfPpToken(pp, force) {
  const k = pp.base + "|" + pp.id, c = rfPpTok[k];
  if (!force && c && c.exp > Date.now() + 60000) return c.t;
  const r = await fetch(pp.base + "/v1/oauth2/token", { method: "POST", headers: { authorization: "Basic " + btoa(pp.id + ":" + pp.sec), "content-type": "application/x-www-form-urlencoded", accept: "application/json" }, body: "grant_type=client_credentials" });
  const j = await r.json().catch(() => ({}));
  if (!r.ok || !j.access_token) throw new Error("PayPal sign-in failed (HTTP " + r.status + (j.error_description ? ": " + String(j.error_description).slice(0, 80) : "") + "). Check the Client ID, Secret and sandbox/live setting.");
  rfPpTok[k] = { t: j.access_token, exp: Date.now() + (Number(j.expires_in) || 3000) * 1000 };
  return j.access_token;
}
async function rfPpCall(pp, method, path, body, reqId) {
  for (let i = 0; i < 2; i++) {
    const tok = await rfPpToken(pp, i === 1);
    const h = { authorization: "Bearer " + tok, accept: "application/json" }; if (body) h["content-type"] = "application/json"; if (reqId) h["paypal-request-id"] = reqId;
    const r = await fetch(pp.base + path, { method, headers: h, body: body ? JSON.stringify(body) : undefined });
    if (r.status === 401 && i === 0) continue;
    const j = await r.json().catch(() => ({}));
    return { status: r.status, ok: r.ok, j };
  }
}
function rfPpErr(j) { try { const d = (j.details && j.details[0] && (j.details[0].issue || j.details[0].description)) || ""; return String([j.name, j.message, d].filter(Boolean).join(": ")).slice(0, 240); } catch { return "PayPal error"; } }
async function rfPpApply(db, p, status, err, itemId) { // record PayPal's item status on the payout row and move the reward accordingly
  const now = rfNow();
  await db.prepare("UPDATE rf_payouts SET status=?, error=?, item_id=COALESCE(?,item_id), updated_at=? WHERE id=?").bind(status, err || null, itemId || null, now, p.id).run();
  if (status === "SUCCESS") await db.prepare("UPDATE rf_ledger SET status='paid', note=?, updated_at=? WHERE id=? AND status IN ('pending','approved')").bind((String(p.env || "").startsWith("tm-") ? "Tremendous order " + (p.batch_id || "") + " paid" : "PayPal payout " + (p.batch_id || "") + " SUCCESS").slice(0, 300), now, p.ledger_id).run();
  else if (RF_PP_BAD.has(status)) await db.prepare("UPDATE rf_ledger SET status='approved', note=?, updated_at=? WHERE id=? AND status IN ('pending','approved','paid')").bind(((String(p.env || "").startsWith("tm-") ? "Tremendous order " : "PayPal payout ") + status + (err ? ": " + err : "")).slice(0, 300), now, p.ledger_id).run();
}
async function rfPpSync(env, pp, p) { // ask PayPal (or Tremendous) for one payout's current item status
  if (rfIsTm(pp) !== String(p.env || "").startsWith("tm-")) return p.status; // a row from the other provider: leave it alone
  if (rfIsTm(pp)) return rfTmSync(env, pp, p);
  if (!p.batch_id) return p.status;
  const r = await rfPpCall(pp, "GET", "/v1/payments/payouts/" + encodeURIComponent(p.batch_id));
  if (!r.ok) return p.status;
  const it = (r.j.items || [])[0]; if (!it) return p.status;
  const st = String(it.transaction_status || "").toUpperCase(); if (!st) return p.status;
  const err = it.errors ? rfPpErr(it.errors) : (RF_PP_BAD.has(st) ? "PayPal reported " + st : "");
  if (st !== p.status || (err && err !== p.error)) await rfPpApply(env.REFDB, p, st, err, it.payout_item_id);
  return st;
}
async function rfPpRefreshAll(env) {
  const pp = rfPayConf(env); if (!pp) return { connected: false, checked: 0 };
  const rows = (await env.REFDB.prepare(rfIsTm(pp) ? "SELECT * FROM rf_payouts WHERE status IN ('PENDING','UNCLAIMED','ONHOLD') AND env LIKE 'tm-%' ORDER BY id LIMIT 25" : "SELECT * FROM rf_payouts WHERE status IN ('PENDING','UNCLAIMED','ONHOLD') AND batch_id IS NOT NULL AND (env IS NULL OR env NOT LIKE 'tm-%') ORDER BY id LIMIT 25").all()).results || [];
  const out = []; for (const p of rows) { try { out.push([p.ledger_id, await rfPpSync(env, pp, p)]); } catch (e) { out.push([p.ledger_id, "error: " + String(e && e.message || e).slice(0, 80)]); } }
  return { connected: true, provider: rfIsTm(pp) ? "tremendous" : "paypal", env: pp.env, checked: rows.length, results: out };
}
async function rfPpToday(db, test) { const r = await db.prepare(`SELECT COALESCE(SUM(amount_cents),0) c FROM rf_payouts WHERE day=?1 AND test=?2 AND status IN ('CLAIMED','UNKNOWN','PENDING','UNCLAIMED','ONHOLD','SUCCESS')`).bind(rfEtDay(), test).first(); return Number(r.c || 0); }
async function rfPayOne(env, id, opts) {
  opts = opts || {}; const db = env.REFDB; await rfEnsure(db);
  const pp = rfPayConf(env); if (!pp) return { id, ok: false, code: "not_connected", error: rfW("PayPal", "Tremendous") + " not connected yet" };
  const row = await db.prepare("SELECT l.*, p.paypal_email AS pe FROM rf_ledger l LEFT JOIN rf_payees p ON p.email_norm=l.payee_norm WHERE l.id=?").bind(id).first();
  if (!row) return { id, ok: false, code: "not_found", error: "No such reward" };
  if (row.status === "paid") return { id, ok: false, code: "already_paid", error: "Already marked paid" };
  if (row.status === "rejected") return { id, ok: false, code: "rejected", error: "This reward was rejected" };
  if (row.test && pp.env === "live") return { id, ok: false, code: "test_row", error: "Test rewards can only be paid in sandbox mode" };
  const receiver = String(row.paypal_email || row.pe || row.payee_email || "").trim().toLowerCase();
  if (!RF_EMAIL_RE.test(receiver)) return { id, ok: false, code: "bad_email", error: rfW("No valid PayPal or account email for this reward", "No valid email for this reward") };
  const amount = Number(row.amount_cents);
  if (!(amount > 0) || amount > 500) return { id, ok: false, code: "bad_amount", error: "Unexpected reward amount" };
  if (rfIsTm(pp) && !pp.campaign && !pp.products.length) return { id, ok: false, code: "not_configured", error: "Tremendous needs a campaign: set TREMENDOUS_CAMPAIGN_ID (or TREMENDOUS_PRODUCT_IDS) on the Worker" };
  const ex = await db.prepare("SELECT * FROM rf_payouts WHERE ledger_id=? ORDER BY id DESC LIMIT 1").bind(id).first();
  if (ex && ["PENDING", "UNCLAIMED", "ONHOLD", "SUCCESS"].includes(ex.status)) { try { await rfPpSync(env, pp, ex); } catch {} return { id, ok: false, code: "already_sent", error: "Already sent to " + (rfIsTm(pp) ? "Tremendous" : "PayPal") + " (status " + ex.status + ")" }; }
  // guards re-checked at pay time
  const budget = row.test && opts.budget ? opts.budget : RF_BUDGET_CENTS, perRef = row.test && opts.perRef ? opts.perRef : RF_PER_REFERRER;
  const com = await db.prepare(`SELECT ${RF_COMMITTED} c`).bind(row.test).first();
  if (Number(com.c || 0) > budget) return { id, ok: false, code: "over_budget", error: "Program is over its $2,500 budget; payout blocked" };
  if (row.referral_id) {
    const rf = await db.prepare("SELECT status, referrer_norm, code FROM rf_referrals WHERE id=?").bind(row.referral_id).first();
    if (!rf || rf.status !== "eligible") return { id, ok: false, code: "referral_invalid", error: "The referral is no longer eligible" };
    if (row.kind === "referral_referrer") {
      const n = await db.prepare("SELECT COUNT(*) n FROM rf_ledger WHERE kind='referral_referrer' AND payee_norm=? AND test=? AND status IN ('pending','approved','paid')").bind(row.payee_norm, row.test).first();
      if (Number(n.n) > perRef) return { id, ok: false, code: "referrer_cap", error: "This referrer is over the 25-referral limit; payout blocked" };
    }
  }
  const dailyCap = opts.dailyCap || RF_PAYOUT_DAILY_CENTS, day = rfEtDay();
  let sid, attempt;
  if (ex && ex.status === "CLAIMED" && Date.now() - Date.parse(ex.updated_at || ex.created_at) < 30000) return { id, ok: false, code: "busy", error: "A payout for this reward is already being sent. Wait a moment, then Refresh " + (rfIsTm(pp) ? "Tremendous" : "PayPal") + " status." };
  if (ex && ["CLAIMED", "UNKNOWN"].includes(ex.status)) { sid = ex.sender_batch_id; attempt = ex.attempt; } // resend with the same ids: PayPal treats it as the same request
  else {
    attempt = ex ? Number(ex.attempt) + 1 : 1; sid = attempt === 1 ? "rf-" + id : "rf-" + id + "-a" + attempt;
    let ins; try {
      ins = await db.prepare(`INSERT INTO rf_payouts (ledger_id,attempt,sender_batch_id,status,amount_cents,receiver,env,day,test,created_at,updated_at)
        SELECT l.id,?2,?3,'CLAIMED',l.amount_cents,?4,?5,?6,l.test,?7,?7 FROM rf_ledger l
        WHERE l.id=?1 AND l.status IN ('pending','approved')
          AND NOT EXISTS (SELECT 1 FROM rf_payouts x WHERE x.ledger_id=l.id AND x.status IN ('CLAIMED','UNKNOWN','PENDING','UNCLAIMED','ONHOLD','SUCCESS'))
          AND (SELECT COALESCE(SUM(amount_cents),0) FROM rf_payouts y WHERE y.day=?6 AND y.test=l.test AND y.status IN ('CLAIMED','UNKNOWN','PENDING','UNCLAIMED','ONHOLD','SUCCESS')) + l.amount_cents <= ?8`).bind(id, attempt, sid, receiver, (rfIsTm(pp) ? "tm-" : "") + pp.env, day, rfNow(), dailyCap).run();
    } catch (e) { return { id, ok: false, code: "busy", error: "A payout for this reward is already being processed" }; }
    if (!(ins.meta && ins.meta.changes)) {
      const t = await rfPpToday(db, row.test);
      if (t + amount > dailyCap) return { id, ok: false, code: "daily_cap", error: "Daily payout limit of " + rfMoney(dailyCap) + " reached (" + rfMoney(t) + " sent today). Try again tomorrow." };
      return { id, ok: false, code: "busy", error: "A payout for this reward is already being processed" };
    }
  }
  const claimed = await db.prepare("SELECT * FROM rf_payouts WHERE sender_batch_id=?").bind(sid).first();
  await db.prepare("UPDATE rf_ledger SET status='approved', updated_at=? WHERE id=? AND status='pending'").bind(rfNow(), id).run();
  if (rfIsTm(pp)) return rfTmSend(env, pp, claimed, sid, id, receiver, amount);
  const body = { sender_batch_header: { sender_batch_id: sid, email_subject: "Your reward from DRV Staffing", email_message: "Thank you for trying our tools. Your reward is on its way.", recipient_type: "EMAIL" },
    items: [{ recipient_type: "EMAIL", receiver, amount: { currency: "USD", value: (amount / 100).toFixed(2) }, note: "Reward from DRV Staffing. Thank you!", sender_item_id: "rf-" + id }] };
  let r;
  try { r = await rfPpCall(pp, "POST", "/v1/payments/payouts", body, sid); }
  catch (e) { await db.prepare("UPDATE rf_payouts SET status='UNKNOWN', error=?, updated_at=? WHERE id=?").bind(String(e && e.message || e).slice(0, 240), rfNow(), claimed.id).run(); return { id, ok: false, code: "unknown", error: "Could not confirm with PayPal (" + String(e && e.message || e).slice(0, 120) + "). Click again to retry safely; PayPal will not send twice." }; }
  if (!r.ok) {
    const err = rfPpErr(r.j);
    if (r.status >= 500 || r.status === 429) { await db.prepare("UPDATE rf_payouts SET status='UNKNOWN', error=?, updated_at=? WHERE id=?").bind(err, rfNow(), claimed.id).run(); return { id, ok: false, code: "unknown", error: "PayPal is busy (" + (err || "HTTP " + r.status) + "). Click again to retry safely." }; }
    await rfPpApply(db, claimed, "FAILED", err || "PayPal rejected the payout (HTTP " + r.status + ")", null);
    return { id, ok: false, code: "failed", error: err || "PayPal rejected the payout", paypal_status: "FAILED" };
  }
  const batchId = r.j.batch_header && r.j.batch_header.payout_batch_id;
  await db.prepare("UPDATE rf_payouts SET batch_id=?, status='PENDING', updated_at=? WHERE id=?").bind(batchId || null, rfNow(), claimed.id).run();
  claimed.batch_id = batchId; claimed.status = "PENDING";
  let st = "PENDING"; try { st = await rfPpSync(env, pp, claimed); } catch {}
  const fin = await db.prepare("SELECT status, error FROM rf_payouts WHERE id=?").bind(claimed.id).first();
  return { id, ok: !RF_PP_BAD.has(fin.status), paid: fin.status === "SUCCESS", paypal_status: fin.status, payout_batch_id: batchId, error: fin.error || undefined, env: pp.env };
}
var RF_ADMIN_PAGE = `<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex,nofollow"><title>Referral payouts</title><script src="/signup/rf/admin.js" defer></script><style>body{font:14px/1.45 system-ui,sans-serif;margin:16px;color:#111827}table{border-collapse:collapse;width:100%;margin:8px 0 18px}td,th{border:1px solid #e5e7eb;padding:5px 7px;text-align:left;font-size:13px;vertical-align:top}th{background:#f8fafc}button{padding:4px 8px;margin:1px;cursor:pointer}.k{font-size:22px;font-weight:700}input{padding:7px;width:320px;max-width:100%}</style></head><body><h1>Referral test: pending payouts</h1><form id="t"><input id="tok" type="password" placeholder="Admin token" autocomplete="off"> <button>Open</button></form><div id="out"></div></body></html>`;
var RF_ADMIN_JS = `(function(){var tok=sessionStorage.getItem('rf_tok')||'';var o=document.getElementById('out');function e(s){return String(s==null?'':s).replace(/[&<>"']/g,function(c){return{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]})}
function load(){if(!tok)return;fetch('/api/admin/invites/referrals',{headers:{authorization:'Bearer '+tok}}).then(function(r){if(r.status==401){o.textContent='Wrong token.';return null}return r.json()}).then(function(d){if(!d)return;var p=d.program,h='<p class="k">'+e(p.committed)+' committed of '+e(p.budget)+'</p><p>Remaining '+e(p.remaining)+'. Referral offer showing: '+(p.referral_offer_showing?'yes':'no')+'. Social shares: '+e(p.social_shares_used)+'. Payout method: '+e(p.payout_method)+'.</p><p><b>PayPal:</b> '+(p.paypal.connected?'connected ('+e(p.paypal.env)+'). Sent today '+e(p.paypal.paid_today)+' of '+e(p.paypal.daily_cap)+'. '+e(p.paypal.note):e(p.paypal.note))+' <button data-refresh="1">Refresh PayPal status</button></p><h2>Sign-ups by source</h2><table><tr><th>Site</th><th>Organic</th><th>Invite</th><th>$1 offer</th><th>$5 offer</th><th>Referral</th></tr>';var s=d.signups_by_source.by_site;for(var k in s)h+='<tr><td>'+e(k)+'</td><td>'+s[k].organic+'</td><td>'+s[k].invite+'</td><td>'+s[k].offer1+'</td><td>'+s[k].offer5+'</td><td>'+s[k].referral+'</td></tr>';var t=d.signups_by_source.total;h+='<tr><th>Total</th><th>'+t.organic+'</th><th>'+t.invite+'</th><th>'+t.offer1+'</th><th>'+t.offer5+'</th><th>'+t.referral+'</th></tr></table><h2>Rewarded arms</h2><pre>'+e(JSON.stringify(d.arm_funnel.arms,null,1))+'</pre><h2>Pending payouts</h2><table><tr><th>ID</th><th>Who</th><th>PayPal email</th><th>Site</th><th>Amount</th><th>For</th><th>Status</th><th>Detail</th><th></th></tr>';d.pending_payouts.forEach(function(x){h+='<tr><td>'+x.id+'</td><td>'+e(x.who)+'</td><td>'+e(x.paypal_email||'')+'</td><td>'+e(x.site)+'</td><td>'+e(x.amount)+'</td><td>'+e(x.role)+'</td><td>'+e(x.status)+(x.payout_status?'<br>PayPal: '+e(x.payout_status)+(x.payout_error?' ('+e(x.payout_error)+')':''):'')+'</td><td>'+(x.post_url?'<a target="_blank" rel="noopener noreferrer" href="'+e(x.post_url)+'">'+e(x.post_url)+'</a>':e(x.referred_user?'referred '+x.referred_user:x.referred_by?'referred by '+x.referred_by:''))+'</td><td><button data-pay="'+x.id+'" data-amt="'+e(x.amount)+'" data-who="'+e(x.paypal_email||x.who)+'"'+(p.paypal.connected?'':' disabled')+'>'+(p.paypal.connected?'Approve and pay':'PayPal not connected yet')+'</button><button data-id="'+x.id+'" data-s="approved">Approve</button><button data-id="'+x.id+'" data-s="paid">Mark paid</button><button data-id="'+x.id+'" data-s="rejected">Reject</button></td></tr>'});h+='</table><h2>Referrals</h2><table><tr><th>Site</th><th>Referrer</th><th>New user</th><th>Status</th><th>Reason</th><th>Signed up</th></tr>';d.referrals.forEach(function(r){h+='<tr><td>'+e(r.site)+'</td><td>'+e(r.referrer_email)+'</td><td>'+e(r.referee_email)+'</td><td>'+e(r.status)+'</td><td>'+e(r.reason)+'</td><td>'+e(r.created_at)+'</td></tr>'});o.innerHTML=h+'</table>'})}
document.getElementById('t').addEventListener('submit',function(ev){ev.preventDefault();tok=document.getElementById('tok').value.trim();sessionStorage.setItem('rf_tok',tok);load()});
o.addEventListener('click',function(ev){var rb=ev.target.closest('button[data-refresh]');if(rb){fetch('/api/admin/invites/referrals/payouts/refresh',{method:'POST',headers:{authorization:'Bearer '+tok,'content-type':'application/json'},body:'{}'}).then(function(){load()});return}var pb=ev.target.closest('button[data-pay]');if(pb){if(pb.disabled)return;if(!confirm('Approve and pay '+pb.dataset.amt+' to '+pb.dataset.who+' by PayPal now? This cannot be undone.'))return;pb.disabled=true;fetch('/api/admin/invites/referrals/pay',{method:'POST',headers:{authorization:'Bearer '+tok,'content-type':'application/json'},body:JSON.stringify({ids:[Number(pb.dataset.pay)]})}).then(function(r){return r.json()}).then(function(j){var x=(j.results||[])[0]||j;alert(x.ok?('PayPal accepted it. Status: '+(x.paypal_status||'')+(x.paid?' (paid)':' (waiting for PayPal or the recipient)')):('Not paid: '+(x.error||'unknown error')));load()});return}var b=ev.target.closest('button[data-id]');if(!b)return;if(!confirm(b.dataset.s+' payout '+b.dataset.id+'? (No money moves here.)'))return;fetch('/api/admin/invites/referrals/status',{method:'POST',headers:{authorization:'Bearer '+tok,'content-type':'application/json'},body:JSON.stringify({ids:[Number(b.dataset.id)],status:b.dataset.s})}).then(load)});load()})();`;
// Client beacon for browser-only tools (Pipeline Desk, Deal Desk): one real interaction with the tool after sign-up.
var RF_USED_JS = `(function(){if(!/(?:^|; )rf_uid=/.test(document.cookie))return;var sent=false;function go(ev){if(sent)return;var t=ev.target;if(!t||!t.closest||t.closest('#rf-card'))return;if(ev.type==='click'&&!t.closest('button,[role=button],input[type=submit]'))return;sent=true;try{navigator.sendBeacon('/signup/rf/used',new Blob(['{"e":"'+ev.type+'"}'],{type:'application/json'}))}catch(e){}}setTimeout(function(){document.addEventListener('change',go,true);document.addEventListener('click',go,true)},1500)})();`;
var RF_CARD_JS = `(function(){function go(){if(document.getElementById('rf-card'))return;fetch('/signup/rf/card',{credentials:'same-origin'}).then(function(r){return r.status===200?r.text():''}).then(function(h){if(!h||document.getElementById('rf-card'))return;var d=document.createElement('div');d.innerHTML=h;var c=d.querySelector('#rf-card');if(!c)return;document.body.insertBefore(c,document.body.firstChild);if(!document.querySelector('script[src="/signup/rf/card-ui.js"]')){var s=document.createElement('script');s.src='/signup/rf/card-ui.js';s.defer=true;document.head.appendChild(s)}}).catch(function(){})}if(document.readyState==='complete')setTimeout(go,800);else window.addEventListener('load',function(){setTimeout(go,800)})})();`;
async function rfReadForm(req) { try { const ct = req.headers.get("content-type") || ""; if (/json/.test(ct)) { const j = await req.json(); return j && typeof j === "object" ? j : {}; } const f = await req.formData(); const o = {}; for (const [k, v] of f.entries()) if (typeof v === "string") o[k] = v; return o; } catch { return {}; } }
function rfWithCookies(res, cookies) {
  if (!cookies.length) return res;
  const h = new Headers(res.headers); for (const c of cookies) h.append("set-cookie", c);
  return new Response(res.body, { status: res.status, statusText: res.statusText, headers: h });
}
function rfCk(name, val, days) { return `${name}=${encodeURIComponent(val)}; Path=/; Max-Age=${days * 86400}; Secure; SameSite=Lax${name === "rf_uid" ? "" : "; HttpOnly"}`; }
function rfTestOpts(req, cfg, env) {
  if (!rfAdminOk(req, cfg.adminToken(env)) || req.headers.get("x-referral-test") !== "1") return null;
  return { budget: Number(req.headers.get("x-referral-test-budget")) || RF_BUDGET_CENTS, perRef: Number(req.headers.get("x-referral-test-per-referrer")) || RF_PER_REFERRER, socialMax: Number(req.headers.get("x-referral-test-social-max")) || RF_SOCIAL_MAX };
}
// Find the signed-in user's email: site-specific (D1 apps: the site's own /api/me; Supabase: the auth cookie; browser-only tools: the rf_uid cookie set at sign-up).
async function rfWhoami(inner, req, env, ctx, cfg) {
  try {
    if (cfg.whoami) return await cfg.whoami(req, env);
    if (cfg.mePath) {
      if (!req.headers.get("cookie")) return null;
      const u = new URL(req.url);
      const r = await inner.fetch.call(inner, new Request(u.origin + cfg.mePath, { method: "GET", headers: { cookie: req.headers.get("cookie"), "user-agent": req.headers.get("user-agent") || "", "cf-connecting-ip": req.headers.get("cf-connecting-ip") || "0", accept: "application/json" } }), env, ctx);
      if (!r.ok) return null;
      const j = await r.json().catch(() => null); if (!j) return null;
      const em = (j.user && j.user.email) || j.email || (j.account && j.account.email) || (j.me && j.me.email);
      return em ? String(em).toLowerCase() : null;
    }
    const uid = rfCookie(req, "rf_uid"); if (!uid || !/^[a-f0-9]{32}$/.test(uid)) return null;
    await rfEnsure(env.REFDB);
    const row = await env.REFDB.prepare("SELECT email FROM rf_signups WHERE site=? AND uid=?").bind(cfg.site, uid).first();
    return row ? row.email : null;
  } catch (e) { console.error("rf whoami", e && e.message); return null; }
}
async function rfInjectCard(res, inner, req, env, ctx, cfg, msg) {
  const ct = res.headers.get("content-type") || ""; if (!/text\/html/.test(ct) || res.status !== 200) return res;
  const email = await rfWhoami(inner, req, env, ctx, cfg); if (!email) return res;
  if (cfg.onCardView) { try { await cfg.onCardView(env, req, ctx, email); } catch (e) { console.error("rf onCardView", e && e.message); } }
  const d = await rfCardData(env, cfg, email, new URL(req.url).origin);
  const html = rfCardHtml(cfg, d, msg); if (!html) return res;
  let rw = new HTMLRewriter().on("body", { element(e) { e.prepend(html, { html: true }); if (cfg.usedBeacon) e.append('<script src="/signup/rf/used.js" defer></script>', { html: true }); } });
  const h = new Headers(res.headers); h.delete("content-length"); h.set("cache-control", "no-store");
  rfAllowSelfScript(h);
  return rw.transform(new Response(res.body, { status: res.status, statusText: res.statusText, headers: h }));
}
function wrapReferral(inner, cfg) {
  const out = Object.assign({}, inner);
  out.fetch = async function (req, env, ctx) {
    const pass = () => inner.fetch.call(inner, req, env, ctx);
    if (!env.REFDB) return pass();
    rfSetProv(env);
    const rewardsOff = rfRewardsOff(env);
    const url = new URL(req.url), p = url.pathname, m = req.method;
    let served = null;
    try {
      if (p === "/signup/rf/used.js") return new Response(RF_USED_JS, { headers: { "content-type": "text/javascript; charset=utf-8", "cache-control": "public, max-age=300" } });
      if (p === "/signup/rf/card-ui.js") return new Response(RF_CARD_UI_JS, { headers: { "content-type": "text/javascript; charset=utf-8", "cache-control": "public, max-age=300" } });
      if (p === "/signup/rf/og.jpg" && cfg.ogJpeg) return new Response(Uint8Array.from(atob(cfg.ogJpeg), (c) => c.charCodeAt(0)), { headers: { "content-type": "image/jpeg", "cache-control": "public, max-age=86400", "x-content-type-options": "nosniff" } });
      if (p === "/signup/rf/admin.js") return new Response(RF_PROV === "tremendous" ? RF_ADMIN_JS.replace(/PayPal email/g, "Reward email").replace(/PayPal/g, "Tremendous") : RF_ADMIN_JS, { headers: { "content-type": "text/javascript; charset=utf-8", "cache-control": "no-store" } });
      if (p === "/signup/rf/admin") return new Response(RF_ADMIN_PAGE, { headers: { "content-type": "text/html; charset=utf-8", "cache-control": "no-store", "x-robots-tag": "noindex", "referrer-policy": "no-referrer", "x-frame-options": "DENY", "content-security-policy": "default-src 'none'; script-src 'self'; style-src 'unsafe-inline'; connect-src 'self'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'" } });
      if (p.startsWith("/api/admin/invites/referrals")) return rfAdmin(req, env, url, cfg);
      if (p === "/signup/rf/used" && m === "POST") {
        const email = await rfWhoami(inner, req, env, ctx, cfg);
        if (email && cfg.usedBeacon) await rfMarkUsed(env, req, ctx, cfg, email, "browser: first interaction with the tool", rfTestOpts(req, cfg, env));
        return new Response(null, { status: 204 });
      }
      if (p === "/signup/rf/paypal" && m === "POST") {
        if (rewardsOff) return rfRewardsPaused(req);
        const email = await rfWhoami(inner, req, env, ctx, cfg);
        const f = await rfReadForm(req);
        const back = cfg.cardPath || "/app/";
        if (!email) return new Response(null, { status: 303, headers: { location: "/signup", "cache-control": "no-store" } });
        const r = await rfSavePaypal(env.REFDB, email, f.paypal_email);
        if (/json/.test(req.headers.get("accept") || "")) return rfJson(r, r.ok ? 200 : 400);
        return new Response(null, { status: 303, headers: { location: back + (back.includes("?") ? "&" : "?") + "rf=" + (r.ok ? "paypal" : "paypal_error"), "set-cookie": rfCk("rf_msg", r.ok ? rfW("Saved. Rewards will be paid by PayPal after DRV Staffing approves them.", "Saved. Rewards will be emailed to you after DRV Staffing approves them.") : r.error, 1).replace(/Max-Age=\d+/, "Max-Age=120"), "cache-control": "no-store" } });
      }
      if (p === "/signup/rf/share" && m === "POST") {
        if (rewardsOff) return rfRewardsPaused(req);
        const email = await rfWhoami(inner, req, env, ctx, cfg);
        const f = await rfReadForm(req);
        const back = cfg.cardPath || "/app/";
        if (!email) return new Response(null, { status: 303, headers: { location: "/signup", "cache-control": "no-store" } });
        const r = await rfSubmitShare(env, req, ctx, cfg, email, f.url, rfTestOpts(req, cfg, env));
        if (/json/.test(req.headers.get("accept") || "")) return rfJson(r, r.ok ? 200 : 400);
        return new Response(null, { status: 303, headers: { location: back + (back.includes("?") ? "&" : "?") + "rf=" + (r.ok ? "shared" : "share_error"), "set-cookie": rfCk("rf_msg", r.ok ? "Thanks! Your post link is in for review." : r.error, 1).replace(/Max-Age=\d+/, "Max-Age=120"), "cache-control": "no-store" } });
      }
      if (p === "/signup/rf/card.js") return new Response(rewardsOff ? "/* rewards hidden (REWARDS_OFF) */" : RF_CARD_JS, { headers: { "content-type": "text/javascript; charset=utf-8", "cache-control": "public, max-age=300" } });
      if (p === "/signup/rf/card" && m === "GET") { // card markup for apps that render client-side (added after the page has loaded)
        if (rewardsOff) return new Response("", { status: 204, headers: { "cache-control": "no-store" } });
        const email = await rfWhoami(inner, req, env, ctx, cfg); if (!email) return new Response("", { status: 204 });
        if (cfg.onCardView) { try { await cfg.onCardView(env, req, ctx, email); } catch (e) { console.error("rf onCardView", e && e.message); } }
        const msg = rfCookie(req, "rf_msg") || "";
        const html = rfCardHtml(cfg, await rfCardData(env, cfg, email, url.origin), msg);
        const h = { "content-type": "text/html; charset=utf-8", "cache-control": "no-store" }; const r = new Response(html, { status: html ? 200 : 204, headers: h });
        return msg ? rfWithCookies(r, ["rf_msg=; Path=/; Max-Age=0; Secure; SameSite=Lax; HttpOnly"]) : r;
      }
      if (p === "/signup/rf/me" && m === "GET") {
        const email = await rfWhoami(inner, req, env, ctx, cfg); if (!email) return rfJson({ signed_in: false }, 401);
        const d = await rfCardData(env, cfg, email, url.origin); return rfJson({ link: d.link, pending: rfMoney(d.owed_cents), waiting: d.waiting, offer: d.state.referral_open, share_offer: d.state.social_open && !d.shared });
      }
      // Sign-up page: only a valid ?ref= or ?offer= link shows money. Plain /signup and ?invite= stay as they are. All /signup pages get Open Graph tags for sharing.
      if ((p === "/signup" || p === "/signup/") && (m === "GET" || m === "HEAD")) {
        const ref = url.searchParams.get("ref"), inv = url.searchParams.get("invite"), off = url.searchParams.get("offer");
        const res = served = await pass();
        if (res.status !== 200 || !/text\/html/.test(res.headers.get("content-type") || "")) return res;
        const h = new Headers(res.headers); h.delete("content-length");
        let rw = new HTMLRewriter().on("head", { element(e) { e.append(rfOgTags(cfg, url), { html: true }); } });
        if (!inv && (ref || off === "1" || off === "5")) {
          const row = ref ? await rfLookupCode(env.REFDB, cfg.site, ref) : { code: "offer" + off };
          const arm = ref ? "referral" : "offer" + off;
          const st = row ? await rfState(env.REFDB) : null;
          if (row && st && st.referral_open) {
            rfGa(req, ctx, cfg, "referral_link_view", { signup_source: arm });
            if (arm === "referral") h.append("set-cookie", rfCk("rf_ref", row.code, 30));
            rw = rw.on('form[action="/signup/join"]', { element(e) { if (!rewardsOff) e.before(rfBannerHtml(cfg, arm), { html: true }); e.prepend(`<input type="hidden" name="ref" value="${rfEsc(row.code)}">`, { html: true }); } });
          }
        }
        return rw.transform(new Response(res.body, { status: res.status, statusText: res.statusText, headers: h }));
      }
      const isSignupPost = m === "POST" && (p === "/signup/join" || (cfg.jsonSignup || []).includes(p));
      if (isSignupPost) {
        const f = await rfReadForm(req.clone());
        const res = served = await pass();
        const ok = p === "/signup/join" ? (cfg.formSuccess ? cfg.formSuccess(res) : res.status === 303 || res.status === 302) : res.status >= 200 && res.status < 300;
        if (!ok) return res;
        const cookies = [];
        let device = rfCookie(req, "rf_dev"); if (!device || !/^[a-f0-9]{32}$/.test(device)) { device = rfId(); cookies.push(rfCk("rf_dev", device, 730)); }
        const uid = rfId(); if (cfg.usedBeacon || cfg.setUid) cookies.push(rfCk("rf_uid", uid, 365));
        const invite = String(f.invite || "");
        const refCode = String(f.ref || rfCookie(req, "rf_ref") || "");
        let source = "organic";
        if (invite && cfg.inviteValid && await cfg.inviteValid(env, invite).catch(() => false)) source = "invite";
        else if (refCode && !invite && (RF_CODE_RE.test(refCode) || RF_OFFERS[refCode])) source = "referral"; // offer1/offer5 are resolved inside rfRecordSignup
        const test = rfTestOpts(req, cfg, env);
        const rec = await rfRecordSignup(env, req, ctx, cfg, { email: f.email, source, refCode, test, device, uid });
        if (refCode) cookies.push("rf_ref=; Path=/; Max-Age=0; Secure; SameSite=Lax; HttpOnly");
        let out = rfWithCookies(res, cookies);
        if (test) { const h = new Headers(out.headers); h.set("x-referral-result", JSON.stringify(rec || {})); out = new Response(out.body, { status: out.status, headers: h }); }
        if (!rewardsOff && cfg.cardOnSuccessPage && res.status === 200) {
          const d = await rfCardData(env, cfg, String(f.email || "").trim().toLowerCase(), url.origin);
          const html = rfCardHtml(cfg, d, ""); if (html) { const h = new Headers(out.headers); h.delete("content-length"); out = new HTMLRewriter().on("main", { element(e) { e.after(html, { html: true }); } }).transform(new Response(out.body, { status: out.status, headers: h })); }
        }
        return out;
      }
      // First real use by a signed-in user (D1 apps): a successful tool request.
      if (cfg.actionRe && cfg.actionRe.test(m + " " + p)) {
        const res = served = await pass();
        if (res.status < 400 && req.headers.get("cookie")) {
          const work = (async () => {
            await rfEnsure(env.REFDB);
            if (!(await env.REFDB.prepare("SELECT 1 FROM rf_referrals WHERE site=? AND status='awaiting_use' LIMIT 1").bind(cfg.site).first())) return;
            const email = await rfWhoami(inner, req, env, ctx, cfg); if (email) await rfMarkUsed(env, req, ctx, cfg, email, m + " " + p, rfTestOpts(req, cfg, env));
          })().catch((e) => console.error("rf used", e && e.message));
          if (rfTestOpts(req, cfg, env)) await work; else if (ctx && ctx.waitUntil) ctx.waitUntil(work); else await work;
        }
        return res;
      }
      if (cfg.cardPassthrough && cfg.cardRe && cfg.cardRe.test(p) && m !== "GET") return fetch(req); // routed only for the card: everything else goes to the app untouched
      // Logged-in pages: add the Refer and earn card.
      if (m === "GET" && cfg.cardRe && cfg.cardRe.test(p)) {
        if (rewardsOff) return cfg.cardPassthrough ? await fetch(req) : await pass(); // rewards hidden: page served untouched
        const res = served = cfg.cardPassthrough ? await fetch(req) : await pass();
        if (cfg.cardViaScript) {
          if (res.status !== 200 || !/text\/html/.test(res.headers.get("content-type") || "") || !req.headers.get("cookie")) return res;
          const h = new Headers(res.headers); h.delete("content-length");
          return new HTMLRewriter().on("head", { element(e) { e.append('<script src="/signup/rf/card.js" defer></script>', { html: true }); } }).transform(new Response(res.body, { status: res.status, statusText: res.statusText, headers: h }));
        }
        const msg = rfCookie(req, "rf_msg");
        let out = await rfInjectCard(res, inner, req, env, ctx, cfg, msg || "");
        if (msg) out = rfWithCookies(out, ["rf_msg=; Path=/; Max-Age=0; Secure; SameSite=Lax; HttpOnly"]);
        return out;
      }
    } catch (e) { console.error("referral layer", e && e.stack || e); if (served) return served; }
    return pass();
  };
  return out;
}


var RF_SITE_CFG = { site: "launchedtoday-usa", brand: "LaunchedToday USA", accent: "#1d4ed8", gaId: "G-YFFJQ7Y29Z", gaSite: "launchedtoday_usa",
  shareLine: 'I use LaunchedToday USA to track new US startups. Free to sign up, no card needed:', ogTitle: 'LaunchedToday USA | Sign up free', ogDesc: 'Save searches and track new US startups. Free to sign up, no card needed.', ogJpeg: "/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDAAUDBAQEAwUEBAQFBQUGBwwIBwcHBw8LCwkMEQ8SEhEPERETFhwXExQaFRERGCEYGh0dHx8fExciJCIeJBweHx7/2wBDAQUFBQcGBw4ICA4eFBEUHh4eHh4eHh4eHh4eHh4eHh4eHh4eHh4eHh4eHh4eHh4eHh4eHh4eHh4eHh4eHh4eHh7/wAARCAJ2BLADASIAAhEBAxEB/8QAHQABAAIDAQEBAQAAAAAAAAAAAAQHBQYICQMCAf/EAGQQAAEDAwEDBQsFCQwHBAYLAAABAgMEBREGBxIhCBMVMUEUIjVRVWFxdJOy0RYyN4GRCRdScnN1obGzIzM0NjhCYoKSlbTSGCRXdqLBwlNWg9MlQ0SElKUmJ0VIZIajw8Th8P/EABsBAQADAQEBAQAAAAAAAAAAAAABAgMGBwQF/8QAMREBAAEDAAkEAgICAQUAAAAAAAECAxEEExQhMVFScZESMjOxIkEFYUKBQwYjocHw/9oADAMBAAIRAxEAPwCsQAe9uFAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAV1d7jcGXWsYyuqmtbO9GtSZyIiby8Osi9J3LyhV+2d8RevDFb6xJ7ykQ8i0nSb0Xq/znjP7nm6u3bo9EbkvpO5eUKv2zviOk7l5Qq/bO+JEBjtN7rnzK2ro5Ql9J3LyhV+2d8R0ncvKFX7Z3xIgG03uufMmro5Ql9J3LyhV+2d8R0ncvKFX7Z3xIgG03uufMmro5Ql9J3LyhV+2d8R0ncvKFX7Z3xIgG03uufMmro5Ql9J3LyhV+2d8R0ncvKFX7Z3xIgG03uufMmro5Ql9J3LyhV+2d8R0ncvKFX7Z3xIgG03uufMmro5Ql9J3LyhV+2d8R0ncvKFX7Z3xIgG03uufMmro5Ql9J3LyhV+2d8R0ncvKFX7Z3xIgG03uufMmro5Ql9J3LyhV+2d8R0ncvKFX7Z3xIgG03uufMmro5Ql9J3LyhV+2d8R0ncvKFX7Z3xIgG03uufMmro5Ql9J3LyhV+2d8R0ncvKFX7Z3xIgG03uufMmro5Ql9J3LyhV+2d8R0ncvKFX7Z3xIgG03uufMmro5Ql9J3LyhV+2d8R0ncvKFX7Z3xIgG03uufMmro5Ql9J3LyhV+2d8R0ncvKFX7Z3xIgG03uufMmro5Ql9J3LyhV+2d8R0ncvKFX7Z3xIgG03uufMmro5Ql9J3LyhV+2d8R0ncvKFX7Z3xIgG03uufMmro5Ql9J3LyhV+2d8R0ncvKFX7Z3xIgG03uufMmro5Ql9J3LyhV+2d8R0ncvKFX7Z3xIgG03uufMmro5Ql9J3LyhV+2d8R0ncvKFX7Z3xIgG03uufMmro5Ql9J3LyhV+2d8R0ncvKFX7Z3xIgG03uufMmro5Ql9J3LyhV+2d8R0ncvKFX7Z3xIgG03uufMmro5Ql9J3LyhV+2d8R0ncvKFX7Z3xIgG03uufMmro5Ql9J3LyhV+2d8R0ncvKFX7Z3xIgG03uufMmro5Ql9J3LyhV+2d8R0ncvKFX7Z3xIgG03uufMmro5Ql9J3LyhV+2d8R0ncvKFX7Z3xIgG03uufMmro5Ql9J3LyhV+2d8R0ncvKFX7Z3xIgG03uufMmro5Ql9J3LyhV+2d8R0ncvKFX7Z3xIgG03uufMmro5Ql9J3LyhV+2d8R0ncvKFX7Z3xIgG03uufMmro5Ql9J3LyhV+2d8R0ncvKFX7Z3xIgG03uufMmro5Ql9J3LyhV+2d8R0ncvKFX7Z3xIgG03uufMmro5Ql9J3LyhV+2d8R0ncvKFX7Z3xIgG03uufMmro5Ql9J3LyhV+2d8R0ncvKFX7Z3xIgG03uufMmro5Ql9J3LyhV+2d8R0ncvKFX7Z3xIgG03uufMmro5Ql9J3LyhV+2d8R0ncvKFX7Z3xIgG03uufMmro5Ql9J3LyhV+2d8R0ncvKFX7Z3xIgG03uufMmro5Ql9J3LyhV+2d8R0ncvKFX7Z3xIgG03uufMmro5Ql9J3LyhV+2d8R0ncvKFX7Z3xIgG03uufMmro5Ql9J3LyhV+2d8R0ncvKFX7Z3xIgG03uufMmro5Ql9J3LyhV+2d8R0ncvKFX7Z3xIgG03uufMmro5Ql9J3LyhV+2d8R0ncvKFX7Z3xIgG03uufMmro5Ql9J3LyhV+2d8R0ncvKFX7Z3xIgG03uufMmro5Ql9J3LyhV+2d8R0ncvKFX7Z3xIgG03uufMmro5Ql9J3LyhV+2d8R0ncvKFX7Z3xIgG03uufMmro5Ql9J3LyhV+2d8R0ncvKFX7Z3xIgG03uufMmro5Ql9J3LyhV+2d8R0ncvKFX7Z3xIgG03uufMmro5Ql9J3LyhV+2d8R0ncvKFX7Z3xIgG03uufMmro5Ql9J3LyhV+2d8R0ncvKFX7Z3xIgG03uufMmro5Ql9J3LyhV+2d8R0ncvKFX7Z3xIgG03uufMmro5Ql9J3LyhV+2d8R0ncvKFX7Z3xIgG03uufMmro5Ql9J3LyhV+2d8R0ncvKFX7Z3xIgG03uufMmro5Ql9J3LyhV+2d8R0ncvKFX7Z3xIgG03uufMmro5Ql9J3LyhV+2d8R0ncvKFX7Z3xIgG03uufMmro5Ql9J3LyhV+2d8R0ncvKFX7Z3xIgG03uufMmro5Ql9J3LyhV+2d8R0ncvKFX7Z3xIgG03uufMmro5Ql9J3LyhV+2d8R0ncvKFX7Z3xIgG03uufMmro5Ql9J3LyhV+2d8R0ncvKFX7Z3xIgG03uufMmro5Ql9J3LyhV+2d8R0ncvKFX7Z3xIgG03uufMmro5Ql9J3LyhV+2d8R0ncvKFX7Z3xIgG03uufMmro5Ql9J3LyhV+2d8R0ncvKFX7Z3xIgG03uufMmro5Ql9J3LyhV+2d8R0ncvKFX7Z3xIgG03uufMmro5Ql9J3LyhV+2d8R0ncvKFX7Z3xIgG03uufMmro5Ql9J3LyhV+2d8R0ncvKFX7Z3xIgG03uufMmro5Ql9J3LyhV+2d8R0ncvKFX7Z3xIgG03uufMmro5Ql9J3LyhV+2d8R0ncvKFX7Z3xIgG03uufMmro5Ql9J3LyhV+2d8R0ncvKFX7Z3xIgG03uufMmro5Ql9J3LyhV+2d8R0ncvKFX7Z3xIgG03uufMmro5Ql9J3LyhV+2d8R0ncvKFX7Z3xIgG03uufMmro5Ql9J3LyhV+2d8R0ncvKFX7Z3xIgG03uufMmro5Ql9J3LyhV+2d8R0ncvKFX7Z3xIgG03uufMmro5Ql9J3LyhV+2d8R0ncvKFX7Z3xIgG03uufMmro5Ql9J3LyhV+2d8R0ncvKFX7Z3xIgG03uufMmro5Ql9J3LyhV+2d8R0ncvKFX7Z3xIgG03uufMmro5Ql9J3LyhV+2d8R0ncvKFX7Z3xIgG03uufMmro5QtoAHsbklYXrwxW+sSe8pEJd68MVvrEnvKRDxzSfmr7z9utt+yOwADFcAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAABbQAPaXHqwvXhit9Yk95SIS714YrfWJPeUiHjmk/NX3n7dbb9kdgAGK4AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAC2gAe0uPVhevDFb6xJ7ykQl3rwxW+sSe8pEPHNJ+avvP26237I7AAMVwAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAFtAA9pcerC9eGK31iT3lIhLvXhit9Yk95SIeOaT81feft1tv2R2AAYrgAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAALaAB7S49WF68MVvrEnvKRCXevDFb6xJ7ykQ8c0n5q+8/brbfsjsAAxXAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAW0AD2lx6sL14YrfWJPeUiEu9eGK31iT3lIh45pPzV95+3W2/ZHYABiuAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAtoAHtLj1YXrwxW+sSe8pEJd68MVvrEnvKRDxzSfmr7z9utt+yOwADFcAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAABbQAPaXHqwvXhit9Yk95SIS714YrfWJPeUiHjmk/NX3n7dbb9kdgAGK4AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAC2gAe0uPVhevDFb6xJ7ykQl3rwxW+sSe8pEPHNJ+avvP26237I7AAMVwAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAFtAA9pcerC9eGK31iT3lIhLvXhit9Yk95SIeOaT81feft1tv2R2AAYrgAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAANhsehta323tuNk0fqG50b3K1tRR22aaNVRcKiOa1Uyin8vmh9a2K3uuF80hqC10bXI11RWW2aGNFXqRXOaiZUjMJw18AEoAAAAAAAAAAAAAAGc09o/V2oqWSr0/pa+Xenjfzb5aG3yzsa/CLuqrGqiLhUXHnQk3TZ9r21W+a4XPRGpaGjgbvTVFRap44408bnOaiInpIzCcNaABKAAAAAAAAAAAAAAAAAG2s2YbSntRzdnmrXNVMoqWaoVFT+wYbUWnNQ6cnig1DYrpZ5pm78UddSSQOe3OMoj0RVTPahGYThiwASgAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAFtAA9pcerC9eGK31iT3lIhLvXhit9Yk95SIeOaT81feft1tv2R2AAYrgAAFrcku1Wu97eLFbbzbaO5UMsdUslNVwNmifinkVMtciouFRF9KFUlx8jH+UVp38nV/4aUpX7ZWp4u4vvX7M/wDZ3pH+5af/ACHBHKmtlts23rU1ttFvpLdQwvp+apqWFsUUeaaJV3WtRETKqq8O1VPSU85eV9/KL1X+PTf4WE+exMzU0ucFTAA+tiAyuj7FV6n1Va9O0MsEVVcqqOlhfMqoxrnuRqK5URVxx7EU6Ot3I01LIidI60tNOvbzFNJL+tWFKq6aeK0UzPBy4DrdvIuk3e+2jtR3iSy5T9ua9qfke60oqd81g1FaLw5qZ5mVjqaR/mbnebn0uRPORF2if2n0VOaQZTVOnr3pa9z2XUNsqLbcIF7+GZuFx2Ki9TkXsVMovYYsuqAvrS/JV2hai0za9QUV50tHS3OjhrIWTVM6PayRiPajkSFURcOTOFVM9qmn7Z9jGqNlNNbKjUVfZqptxfIyFKCaR6tViNVd7fjbj5ydWSsV0zOMp9Mq1AL60vyVdoWotM2vUFFedLR0tzo4ayFk1TOj2skYj2o5EhVEXDkzhVTPapM1RTxRETPBQoLJ20bGdUbKILXNqKvs9U25OlbClBNI9WrGjVXe3424+emMZ7TQbNQTXW8UVrp3RtmrKiOnjdIqo1HPcjUVcIq4yviJiYmMwYwiA6L/AND3aZ5c0j/8XUf+QV9f9iWurZtMZs9paWmvF5dTsqFWge50Mcbv5z3va3dRO1VRE4onFVKxXTP7T6ZVqDqix8jS+T0TZLzregoalUysVNQuqGovi3nPZ+o0ja3yaNb6FtE97o6im1DaqdqvnkpWOZNCxOt7o1z3qdqtV2OKrhEyRFymZxk9MqOABoqAt7ZlydtpOuaOK4xUEFmtkqI6Oqub1j5xvjYxEV6pjqVURF8ZalLyL6x0KLVbQ4IpccWx2lXt+1ZW/qM5uUxxlaKZlyaDpfUvI81pRwulsOpLPdlamebmY+me7zJ85ufS5DnC50VTbblU26sj5uppZnwzM3kXde1Va5MpwXii9RamqKuCJiY4u/eRF9AFt9cqv2in45cP0BV3r1N75++RF9AFt9cqv2in55b6K7YJWtaiqq19KiInb358n/J/tt/i8/AX/s15Kuu9UW6K53yqptMUszUdHHUxukqVRepViTG76HORfMbJqPkbaipaF8th1jb7nUNTKQ1NI6m3/Mjkc9M+nCedD6ZuUxOMsvRLlwGS1PYrvpm+1VjvtBNQXGkfuTQSpxavYqKnBUVOKKmUVFyhjS6AGe0Po7U2try20aXtFRcqtUy5I0RGxt/Ce5cNYnnVUOgNOcjjVVVTtkv2rLVbHuTKx00D6lW+ZVVWJn0KqecrVXTTxlMUzPBzCDqy68jG7R07nWrXtFVTY4Mqbc6Bqr+M171/QUTtR2Wa12b1jItT2l0VPK7dgrYHc5Tyr4kenUv9FyIvmFNymrhJNMw0kAlWm3112uVPbbZST1lbUyJHDBCxXPkcvUiInWWVRQdM6N5H2rblQR1OpdR0FhkkRF7nigWrkZ5nYc1qL6HOTzkfXPJE1nZ7fJWabvdDqLm2q5adYlpp3J/QRXOaq+ZXJ5slNbRnGVvRKzvufH0W3389u/YRFmcp76AtX+of9bSueQLS1NFs41HR1lPLT1MF+fHLFKxWvjckMSK1yLxRUXsLG5T30Bav9Q/62nzVfI1j2uauQhprTmpL3qqPUVgtV4ZBTU7oW19HHOkaq5+Vaj0XGcJ1eI6v+9fsz/2d6R/uWn/yHnLs72i6x2e1FZUaQvHRslaxrKh3c0U2+jVVWp+6NdjrXqwbl/pK7a/++n/yuj/8o1rt1VVZiVKaoiN7uj71+zP/AGd6R/uWn/yD71+zP/Z3pH+5af8AyFU8jDaPrPaFQ6nl1heek30MtM2mXuaGHcR6Sb372xuc7qdeeov+se6OkmkYuHNjcqL4lRDCr1UziZaxiYy1b71+zP8A2d6R/uWn/wAhg9oGzXZ1S6C1DU02gdKwzxWupfHJHZ6drmOSJyo5FRmUVF45OM/9JXbX/wB9P/ldH/5RHuXKI2xXK3VNurdYc7S1UL4ZmdG0jd5jkVrkykSKmUVeKGsWa+anrpVUC5tmnJs2ka0o4rlJSU9ht0qI6Oa5Ocx8jV7Wxoiu9Cu3UXsUs6HkX1Kwos20SFkmOLWWdXN+1Zk/UbTcpjjLOKZlyWDonWnJI1/aKWSqsNxtmoGMTPMsVYJ3ehr+9X+1k5/ulvrrVcZ7dc6OejrKd6smgnjVj43J2K1eKKWpqirgiYmOKMAbrso2X6v2mXR9Hpmga6GFU7prZ3blPBnq3nYXK/0Woq+bBMzEb5MZaUDrCm5GFwdRo6o2gUsdTjjHHa3PZn8ZZUX/AISotsewnXGzOBbjcIYLlZt5G9IUSq5karwRJGqiKzPjXhlcZyVi5TM4iUzTMPRi1+DKX8iz3UONPuhn8edMfmyT9qp2Xa/BlL+RZ7qHGn3Qz+POmPzZJ+1U+Wz72tftcvgyuj7FV6n1Va9O0MsEVVcqqOlhfMqoxrnuRqK5URVxx7EU6Ot3I01LIidI60tNOvbzFNJL+tWH1VV008WUUzPBy4DrdvIuk3e+2jtR3iSy5T9ua9qfke60oqd81g1FaLw5qZ5mVjqaR/mbnebn0uRPORF2if2n0VOaQZTVOnr3pa9z2XUNsqLbcIF7+GZuFx2Ki9TkXsVMovYb5sb2Jam2qWmuuGnLxp+n7hnSGeCtnlZK3eblrsMicm6vfIi562rwLTVERmVcSq8F5a35L20PSekrlqSsuGnqymt0CzzRUdRM6VWJ85UR0TU4Jly5VOCKUaIqirgTExxAZTSdir9T6ntunrW1jq241LKaHfVUajnLjLlRFVGp1quFwiKXv/oe7TPLmkf/AIuo/wDIE1RTxIiZ4OdAbHtI0hXaE1jW6Wuddb62totxJ5KF73xI5zUdu5c1q5RFTPDr4GuExOQPrRojquFrkRUWRqKi9vE+R9qL+GwflG/rJHp/96/Zn/s70j/ctP8A5Dlnl6aY01puo0cmndPWizJUMrefSgoo4Od3Vg3d7cRM4yuM9WVO1DkH7ot/CdD/AIld+unPitTPrhtXG5yUdQcgvS+mtSS6yTUWnbReUp20XMd30Uc/Nb3P727vouM7qZx14TxHL51v9zo/ftc/i0H66g+i77JZ0cXR33r9mf8As70j/ctP/kPL6pREqJUREREeuET0nreeSFV/Cpfx1/WZ2JmcrXP0sLYDsruW1bWDrXTzLR2ykYktwrN3e5pirhGtTte7C4TzKvZg7v0Fsc2caLo44bRpehlqGIm9WVkST1D1Tt33Iu7nxNwnmK15Atsp6XY/X3FjW90Vt2k5x/busYxGt+rLl/rKWHyj9ZXnQeyO66isELX3CJ0UUUj2b7YN96NWRU6lxnhnhlUzlOBW5VNVXphNMREZWC2ngbHzbYIkZ+CjEx9hg71ojRt6Y5t30pY69Hda1FBE9fTlW5RTzluG2DanXVTqibaDqRj3LlUguEkLPqaxUan2GW09t+2u2SVroNaV1WxOuOuaypRyeJVeir9ioTqKo4SayFmctjZporQ9Dp+5aUsjLXNX1EzKlsUr1Y5GtaqYa5VRvWvVg5kLS2z7a77tU0/Z7ff7XQU9TbJpJO6KRXNbLvtamFY5Vwve9aL29SFWm9uJinEs6piZ3B0tyGdnFq1Rd75qXUdnorpbaKJtHTwVtO2aJ871RznbrkVFVrUT2hzSelfJq0d8idjVitUsXN1tRF3bWoqYXnpe+VF87W7rP6pS9VilNEZlmvvX7M/9nekf7lp/8hR3LO2U6bpdlsepdK6atNpqLRVNdVdH0UcHOwSYYu8jETe3XbipnqTe850FdNV2m3azs2k6mbduN4gqJqVuetIUarkX0o5VT8VSZqizUeotN3Kw3Bu9SXClkppk7d17Vaqp50zlD5qappmJazETDydBkdTWes0/qK42K4M3Ku31UlNMnZvMcrVx5uBjj7nzgAJAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAFtAA9pcerC9eGK31iT3lIhLvXhit9Yk95SIeOaT81feft1tv2R2AAYrgAAFx8jH+UVp38nV/4aUpwuPkY/wAorTv5Or/w0pSv2ytTxh6IHnLyvv5Req/x6b/Cwno0ecvK+/lF6r/Hpv8ACwnz2Pc0ucFTAA+ti2fZNeKDT207TV9ukjoqGgucFRUPaxXK1jHoqqiJxXgh0rrDlksZUPh0jo/nIkVUbU3KfdV3/hs6v7ZzFs/0hfddaqpNN6dpe6K2pVVy5d1kTE+c97uxqJ2/UmVVEOvtFckHRtDSRyarvVyvFZhFeymclPAi9qImFevp3kz4kMbnoz+TSn1fpWkHLF2gJUI6fTmmHw54sZFO1yp+Msqp+g6c2B7VrZtY0pNdaWifb66jlSGtpHP3+bcqZa5rsJlqpnGURcoqdmVwkPJn2LMYjXaQfKv4TrnVZ/RKhuezrZvovZ5HWx6Ps3Rja5WLUp3VNNvqze3f3x7sY3ndWOswrqomN0L0xVE71bctTQlFqbZPVaijp29LWBEqIpUTvnQKqJLGq/g4Xf8AS3zqcBHqTtiiZNsk1jE9MtdYq1F9g88tjaxP44UuRveouxT6GtEf7vUH+HjOfvuia/8AofRif/iKv3YjoHYp9DWiP93qD/DxnPv3RTwXov8AL1nuwmNv5F6va48PUXYp9DWiP93qD/Dxnl0eouxVFbsb0SiphU09QIqf+7xmukcIVt8XPn3RTwZov8tWe7CctbO/pA07+daX9q06l+6KeDNF/lqz3YTlrZ39IGnfzrS/tWlrXsVr9z1WNR15qbRezigrNW6hmp6B1WrIpJWx709U5qLuRtROLsJnCdSZVVxxU244Z5fl7qqzatbbI6R3clutjHsjzw5yV7le762tYn9U+a3T6qsNapxDonZnyidnevdSx6etslzt9wmylMy4QNjbOqJnda5r3JnCLwXGeziW45rXNVrmo5qphUVMoqHlnsonfS7UdKVETla+O9UbkVPNMw9TS12iKJ3Ioqy8zOUTpOn0Vtk1DYaGJIqFtQk9KxEw1kUrUkRqeZu8rf6pavIl2T0GqrrVa41FSMqrba5khoqeRuWTVOEcrnIvWjEVvDqVXJ4sLr/Lma1u3moVEwrrbTKvnXCp/wAjqLkeUMNFyedNrG1EdUd0TyKn85yzyJ+pGp9RrXVMW4Upj8lszyxU8Ek88jIoY2q973uRrWtRMqqqvUiIc2a45X2k7RdZaLTenqzUEcTlatU6oSlieqdrMtc5U86ohuXLMvFXaNgd4SjkdG+ulho3vavFI3vRXp9bWq1fM5TzwKWrcVRmVq6pjdDuXQ/K50ReK2Ok1HaLhp1ZFwk6vSpgb+M5qI5P7Kocaa8qIKvXN/qqaVk0E1zqZIpGLlr2rK5UVF7UVFMKD6KbcUzuZzVM8XoLyIvoAtvrlV+0UuK7UFuroYludPBPFSzNqWc8iK2N7OLX8eGW9aL2Lx7CneRF9AFt9cqv2imT5Xt7qrHsC1BJRSOimq+ao99q4VGSSNR6fWzeT6z5KozXhtE4pYe98qjZTbL661sqLtcGMfuPraSka6nRc4VUVzkc5PO1q57MlzWK626+WekvFpq46ygrImzU88a969iplF83oXinaeTJ6Hci6d83J5sTXuV3MzVUbc9ic+9cfpL3bUUxmFaKpmVd/dBNI0sunbHraCFraynqej6l7U4vie1z2K5f6LmuRPyhyHp+1Vt9vtBZbdFztZX1EdNAzxve5Gp9WVO8+XG1rtglYqplW3CmVPTvKn/M5b5HdFDW8obTaTtRzYO6J0RfwmwSK37Fwv1GlqrFvPJWuPydzbItn1k2b6NpdP2eFiyI1HVlVu4fVTY757l/UnYmEKw5RnKLp9m97+S9gtcF1vjI2yVLqh6pBS7yZa1Ubxc5UVFxlMIqcVzhL/K01NsG2U6lv9Zfb3pZay41snO1Ey3Gqbvu6s4bKiJ1JwREQ+emYzmppMTjcp3Yzyr6y/6vorBrey26iiuEzYIK2g32NikcuGo9j3O71VVE3kVMeLHV01qmwWjU9grLFfaKKtt9ZGsc0T0607FRexUXiipxRURUK5g5OGxiCeOeHRqskjcj2OS6VnBUXKL++lsiuaZnNJTE/t5c7YNF1Oz7aLd9K1D3SspJc08zk4ywuRHRu9O6qZ86Kh1RyEtnFJQaVk2i3Gna+43F74Le56Z5mnaqtc5vic9yOTP4LUx85Su/uglJFFtVstYxqI+ezNa/HarZpcL9i4+o6w2GUcVDsZ0bTwtRG9CUj1x2ufE1zl+tXKptcrmaI/tSmn8mb1nqSz6Q0xXajv1UlNb6KPflfjKrxwjWp2uVVRETxqhzfFyzLEt5SGTRFxZbN/HdKVrFm3fHzW7jPm3/AKzI/dBbjPBs1sVtjcrYqu678uP5yMidhF82XZ+pDiIi1apqpzJXXMTiHqxoys07erQ3VGm+Ykpb0jap1RE3dWdd1GI5yfhIjUaueKbuF6jUuU99AWr/AFD/AK2mg8ga4z1exmto5nucyhvM0UOeprHRxPwn9Zzl+s37lPfQFq/1D/raZ4xXhfOaXmoAD7nzuwvudfgzWn5aj92Y6quH8AqPyTv1Kcq/c6/BmtPy1H7sx1VcP4BUfknfqU+G775fRR7XkmdNch/ZVQ6kulVry/0rKmhtc6QW+CRuWSVKIjnPVF60Yitx53Z/mnMp6L8j2iio+TzppY2ojqjuieRU/nOWok/5IifUfTeqxTuZURmVp3Svo7Xbam5XGojpqOlidNPNIuGxsamXOXzIiHMl65ZNgp7y+ntWjK+vt7X7qVUta2B7kz85I9x3DxZci+PBvXLWuNRQbAbpHTvczuypp6aRU69xZEcqfXuY+s89jK1biqMyvXVMTiHqVsu15YNo2k4dR6emkdTucscsMqI2WCRMKrHoiqmcKi8FVFRUUqvlkbK6HVuhKvV9upWM1BZIFmdIxuFqaZvF7HeNWplzfQqdpW/3O+41Dbzq2077lp5KenqUb2Ne1zm5T0o79CHYFZTw1dJNSVDEfDNG6ORq9rXJhU+xTOr/ALde5aPypeUGnLTWX/UFvsdvYj6u4VMdNAi9W+9yNTPmyp6g7NtHWjQejaDTNliaynpY0R8m7h08i/Pkd43OXj5uCJwRDgzkmW6KblI6bpZsPbTzVL/S6OCVWr/aRFPRY0v1b4hW3H7VVt3246b2UJTUdXSz3W8VUfOxUMD0Zux5VN971zuoqoqJwVVwvDgajsr5R+j9qF2XRmoNOutE1zY6CKKonbU09VvJhYldutwrk4IitwvVnOEXmHlX3Ge5coDVL53KqQVDKeNF6mtZGxqIn2Kv1qVra62ottzpbjSSLHUUszJonp1te1yORftRC1Nmmaf7VmucvWmJjYo2xsTDGIjWp4kQ4u+6Gfx50x+bJP2qnaEEiSwRyoioj2o7C9mUOL/uhn8edMfmyT9qplZ969ftUNsmvFBp7adpq+3SR0VDQXOCoqHtYrlaxj0VVRE4rwQ6V1hyyWMqHw6R0fzkSKqNqblPuq7/AMNnV/bOYtn+kL7rrVVJpvTtL3RW1KquXLusiYnznvd2NRO36kyqoh19orkg6NoaSOTVd6uV4rMIr2Uzkp4EXtREwr19O8mfEhvc9GfyUp9X6VpByxdoCVCOn05ph8OeLGRTtcqfjLKqfoOnNge1a2bWNKTXWlon2+uo5UhraRz9/m3KmWua7CZaqZxlEXKKnZlcJDyZ9izGI12kHyr+E651Wf0Sobns62b6L2eR1sej7N0Y2uVi1Kd1TTb6s3t398e7GN53VjrMK6qJjdC9MVRO9W3LU0JRam2T1Woo6dvS1gRKiKVE750CqiSxqv4OF3/S3zqc1cjrXHyP2w0dHVTbltvqJb6jK962Ry/uL/qfhuexHuO4dsUTJtkmsYnplrrFWovsHnlxG98cjZI3uY9io5rmrhUVOpUU0s/lRMSrXunL1srKaCspJqSqibNBPG6OWNyZR7XJhUXzKinlztW0nPofaJe9LTo5UoapzYXO63wr30bvrYrV+s9EthGtWa/2WWXUbntdWPh5muRP5tRH3r+HZlU3kTxOQ56+6B6L3J7Jr6kh4SJ0dXKidqZfE5fq5xFXzNQrZn01emU1xmMtV5Bek+mNqFZqeeLep7FSLzaqnDn5ssb/AMCS/oO1NW3yj01pe56guDsUtupZKmXjhVRjVXCedcYTzqVRyL9JfJrYnRV00W5WXyV1wkynHm172JPRuNR39dTWeXtrLojZ5QaQppd2pvlRvzoi8Up4VRyoviy9WendcRV+dzCY/GlxZqO71l/1BcL5cH79XX1MlTM7xve5XLjzcSAAfWwD7UX8Ng/KN/WfE+tGqNq4XLwRJGqv2kpetxyD90W/hOh/xK79dOdfHIX3Rdq8/od2OCtr0/TTnxWffDev2uSTrf7nR+/a5/FoP11ByQdcfc6GrzmuXY4YoE/xB9F72Syo9zrs8kKr+FS/jr+s9bzyQqFR1RI5OKK9VT7TPR/2tc/TrfkB69t8FJdNntfUMhqpaha+3I9cc9liNkYnnTca5E7UVy9h1lW0tLXUktHW00NTTTMVksMzEex7V60c1eCoviU8lqWonpamKppZpIJ4no+OWNytcxyLlFRU4oqL2l/7PuVfr/T9NFR6gpaPU1NGiIkk6rDU4TsWRqKi+lWqvnFy1MzmCmuIjEui9UcmbZHfHvljsdRZ5n8Vfbqp0aJ6GO3mJ9TSqNZ8jd7YpJtHav33p8ymukOM/wDix/5DctK8rvZ7cXMivtsvFjkd86RY21ELfrYu/wD8Be2ltQ2PVNmhvOnrpTXKgmyjJoH7yZTrRe1FTtRcKhn6rlHFbFNTzC1/onU+hL46z6ptU1BU43o1dh0czfwmPTg5PQvDqXCmunpDypNF0Ostjl7bNAx1daqaS4UMuO+Y+Jquc1F8TmorVTzovYh5vH026/XDOqnErB5O+jvlxtfsNkli5yibP3VWoqZTmIu/ci+Z2EZ/WQ9MjlX7n5o7uax3zXNTFiSskS30blTjzbMOkVPMrlYnpjU6U1nc6uzaSu11oKCouFZS0kktPS08LpZJpEau4xrWoqrl2E4Hz3qvVVhpRGIcR7fNqM8PKrh1FQyukpdK1cVHG1q/PbG5efb/AFnOlb6MHdtHUwVlHDV0srZYJ42yRPb1Oa5MoqelFPMSr2bbUquqmqqnZ/rCWeZ7pJHustRlzlXKqvedqqd4clyrv82xiz0Gp7Pc7XcrWjqB0VfSvge+Nn725GvRFVu4rW56stUtdpiKYwiiZzLmTl36O6E2o02p6aLdpb/Tb0ionDuiJEY/7WrGvnVXHO56IcsPR3ys2KXKaCLfrrK5LlBhOO6xFSVPRzauXHjah53mtmrNKlcYkABqoAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAtoAHtLj1YXrwxW+sSe8pEJd68MVvrEnvKRDxzSfmr7z9utt+yOwADFcAAAuPkY/yitO/k6v/DSlOFx8jH+UVp38nV/4aUpX7ZWp4w9EDgjlTaC11edvWprlaNF6juNDM+n5qppbXNLFJimiRd1zWqi4VFTh2op3uD46K/ROW1VOXl196/aZ/s71d/ctR/kPlW7ONodDRz1tboPVNNS08bpZpprROxkbGplznOVmERERVVV6j1KNS20fQ7rX/d+v/wAO81i/MzwV1cOb/udlupHT6xuzmtdVxtpadjscWRuWVzk+tWN/snVGsbnPZdI3m80tN3VPQUE9VFBx/dXRxucjeHjVMfWcCclDalSbM9ezdMue2xXeNtPWSNRVWBzVVY5cJxVG5cionHDlVM4wvoNa7hb7tbobhbKynrqOdu9FPBIj43tXtRU4KVvRMVZTRO55rag207VL1cJK2o13faZz3KvN0NY+mjaniRsaomDq7kPTa1umirzqLVt6vNzp66qZHbluNXJOu7Gjt9zN9Vw1XOxlOtWL4jdLzsQ2LxVs+o7ppC003Nqs00sk8kVMztVXR76RonpTBM2Q7SdO66vOobRpKniSy6ebTU8E8TNyOZXpJlI28MRtSNqJ1Z49mCa64qp/GEU0zE75Z7a39FWrvzHW/sHnlmepm1v6KtXfmOt/YPPLMvo/CUXHp5sDq46zYlouaJyOa2yUsSqnjZE1ip9rVKs5d2j7xqLQFpu9noZ651nq3uqYoWK57YpGoivwnFURWtzjqRc9SKqaxyJdr1ogsDdnGo6+KiqIJXPtM070ayVj3K50O8vBHI5VVE7d7CcU49YmM5oryvH5UvLrZhs71NtB1NTWax26ocx8iNqKtYl5mlZnvnvd1JhM8OtV4JxPTqzW+ntNnorVSNVtNR08dPCi9jGNRrf0Ihq+1faZpTZtYpLlqGvYk6sVaahjci1FS7sRrfFnrcvBO1TM6DvMmo9D2HUM0DIJLpbaetfExctYssTXq1FXrRN7BNyua9+NyKaYhzR90U8GaL/LVnuwnLWzv6QNO/nWl/atOpfuingzRf5as92E5a2d/SBp3860v7Vpva9jOv3PVY4D5dP07y/mym/6jvw4D5dP07y/mym/6jGx7mlzgqjZr9I2mfzvS/tmnqmeVmzX6RtM/nel/bNPVMtpHGEW+DgPl0/TvL+bKb/qOhuQ7qKnu+w+mtLZEWpstXNTSsz32696ysd6F31RPxV8Rzzy6fp3l/NlN/1GlbB9qN12V6xS70ka1dvqWpFcaLewk0ecoqL2PbxVF86p1KpeaPVbiFc4qd7bfdFS7QNlN501SKxtdLG2ajVy4Tno3I9qKvYjsK3PZvHmnebZcbNdKi13ainoa2merJoJ2Kx7HJ2Kinpxs42l6L2g25lVpm909RKrd6Sje5GVMPjR0a8frTKL2Kpmb/pjTWoFYt+09aLsrEw1a2ijn3U82+i4MqLk290wvVT6t7yvslpud7uUNss9vqrhWzLuxwU8SyPcvmRD43CkqKCvqKGsiWKpppXQzMVUXde1VRycOHBUU9VbfatNaWoZZLfbbRY6Rqb0roII6eNE8blRET7Ty+1/NDUa71BUU8rJoZbnUvjkY5HNe1ZXKioqcFRU7Te3c9cs6qfS7q5EX0AW31yq/aKfjlw/QFXevU3vn75EX0AW31yq/aKfjlw/QFXevU3vnz/8n+2n+Lz9PQjkTfyfbT61VftnHnuehHIm/k+2n1qq/bONr/tUt8Xx5cP0BV3r1N75yFyatQwaY246XutXIkdMtWtNK9y4a1szHRby+ZFei/Ude8uH6Aq716m988/RZjNEwV7qnrmcJ8qy67UND7Xbk2m1nqujs1yd3XbeZutQyFGqib8bUR2E3XZTdTqTdXtQs7k2cpKz3Gz0mltoVwZb7rTsbDBc6h2IapqcE5x6/MfjrV3BevKKuDoTUNh0zrOxto71brfe7bLiSNJWNlZ5nMd2L50XJjGbdW+F5/KNzzU++htM/wBomrv76qP85Kte0Da3da6Kgtmt9b11XKuI4Ke61Ukj18SNa5VU7ng5O2xmGfnmaIp1dnOH1lQ9v9l0ip+g3eyaf0joygkW0Wiz2GlRP3R8EMcDV87nIiZ9KqaTep/UK+iebzM2hVGs3ahkoNdXC71d2oWpE5lyq3zyQoqI5G5c5cfOzjxr4z0I5Ml9h1BsK0pUxPRzqahZQypni10H7lhfqai+hUOGeUtXUVy26aqrbdWU9ZSy1bVjmgkSRj8RsRcOTKLxRUNz5JO2eDZzeZ9P6ikemm7nIj3Soiu7jnwic5hOtqoiI7HHg1U6lRbXKZqo3IpnFTovlp6LuGrdkXdNppn1NbZqttbzUbd574d1zZEanaqI5Hehqnn6iKqoiIqqvBEPWm2V9DdKCG4W2sp6yknbvxTwSI9j2+NHJwVDX7vYtntgkm1ZdLJpm2ywLzstzmo4Y3tX8JZFTOfryZW7vpjGF6qM72j8kDRlw0XsZpILtTvpq+51MlxmgkTD4kejWsa5OxdxjVVOzODM8p76AtX+of8AW0m7HtpNt2mU18uVlhe22W+4rRU00iKjqhEjY5ZN1fmoquXCLxwiKuFXCQuU99AWr/UP+tpXf696f8dzzUAB9z53YX3OvwZrT8tR+7MdVXD+AVH5J36lOVfudfgzWn5aj92Y6quH8AqPyTv1KfDd98voo9ryTO/+Q9qCC77DaW1NkRaiy1c1NK3PHde9ZWr6MSKifir4jgAsbYBtUuWyrWPScMTqu11bUiuNGjsLKxFyjm9iPblVTPjVOGcn1XafVThlROJdz8pPR1ZrnY3fLHbY+duKMZU0kadb5InI/cTzuRHNTzqh5qzwy088kE8T4pY3Kx7HtVrmuRcKiovUqHqPs92g6Q17bGV2mL3TVuWo6Sn3kbPD5nxr3zfT1L2KpNuejdIXO5Jc7lpWxVtcioqVNRb4pJcp1d+5qr+k+e3c9G6YaVU+re585AuirjaNNXnWFyppKdl3WKGhSRuFfDHvK6RP6LnORE/EXswdC67v9NpbRl41FVva2K3UclRx/nK1qq1vpVcInnUlXu8WfT1rfcLzcaO2UMKd9LUStiY1PFlf1HEvKu29wa9Z8kNJPlTTsUqPqapzVY6ue1ctRGrxSNF48eKrhcJhCIiblWSZimFdcm+/xae266Vu1XIjYlru55XuXgiTNdErl8yc5k9LzyMRVRUVFVFTqVDvrkwbdbTriwUendR3CKk1XSsSFUmejUuCImEkYq9b1T5zevOVTh1aX6JnfCtuf0585bOi7hYNr1XqPuaRbVfWsmhnRveJK1iNkjVfwst3seJ3mUrPZLoy46919a9OW+nklbPO1aqRqLiGBFTnJHL2IiZ9K4TrVD0+ulut91on0N0oaWupZPnwVMLZI3elrkVFKz2ma52c7ENNVElFbbPRXKdmaW026COGSof/ADVc1iJusTtcvnxlcIsU3Zx6YjemaIzlayIiIiImETqQ4s+6Gfx50x+bJP2qnZ1HK6akhmciI6SNrlROrKpk4x+6Gfx50x+bJP2qlLPvTX7WW+52W6kdPrG7Oa11XG2lp2OxxZG5ZXOT61Y3+ydUaxuc9l0jebzS03dU9BQT1UUHH91dHG5yN4eNUx9ZwJyUNqVJsz17N0y57bFd4209ZI1FVYHNVVjlwnFUblyKiccOVUzjC+g1ruFvu1uhuFsrKeuo5270U8EiPje1e1FTgpN6JirJRO55rag207VL1cJK2o13faZz3KvN0NY+mjaniRsaomDq7kPTa1umirzqLVt6vNzp66qZHbluNXJOu7Gjt9zN9Vw1XOxlOtWL4jdLzsQ2LxVs+o7ppC003Nqs00sk8kVMztVXR76RonpTBM2Q7SdO66vOobRpKniSy6ebTU8E8TNyOZXpJlI28MRtSNqJ1Z49mCa64qp/GEU0zE75Z7a39FWrvzHW/sHnlmepm1v6KtXfmOt/YPPLMvo/CUXHT3IF1x0bq25aErJsU92YtVRIq8EqI29+ied0aZ/8NDq3aro2i19oG66Urn80ytiRI5kblYpGqjmPT0ORPSmU7TzI0nfK7TOprbqC2v3Ku3VLKiJexVa5FwvmXqVPEqnqXpK+UOptMWzUNtfvUlxpmVEXHiiORFwvnTqXzopS9T6avVCaJzGEy2UVNbbbS26jiSKmpYWQwsTqaxqI1qfUiIedPKs1l8s9tN4qIJecoba7o6kwuU3YlVHKnjRZFeqL4lQ7m28axTQmyi+6iZIjKuOnWGi8azyd5GqePCrvL5mqeYrlVzlc5VVVXKqvaWsU8akXJ/T+AA+lkAAD1S2aagh1Vs/sOoYJEelfQRSvwvU9WpvtXzo5HIvnQqrln7OrvrrZ9RV2n6OStudlqHTJTRpmSWF7USRGJ2uRWsXHaiLjK4Qovkn7eafQLXaR1a+VdPTyrJTVTWq9aKR3zstTisarx4cUXK4XKnbVgvdnv9uZcbHdKO5Ucid7NSzNkYvmyi8F8x8VVM26st4mKoeVHRVz6Q6P6NrO7N7d7n5h3OZ8W7jOTvLkY7OrtoXZ7WVmoKSSiul6qGzOppEw+KFjcRo9Oxyq5647EVEXC5QvUx9/vdn0/bn3G+XSjttHGnfTVUzY2+jKrxXzE13ZrjGCmjG9jNp+oIdLbO7/AKhnkRiUNBLKzK9cm6qMb6VcrUTzqeV50PysNvFPr9G6S0m6VNOwSpJUVLmqxa2RvzcNXikbetM8VXC4TCHPBtZommN7OurMrs2NbA6valsvrtS2W9xUl2pLpLRpS1TF5iZjYonou+3KtdmR3YqLw6us03WeyHaTpKZ7bzpC5tiYv8Jp4lnhVPHvx5RPQuFL/wCRHtM0NpjQtw0xqLUNLablUXiSqiSqzHG6N0MLEXnFTcRcsdwVUOsrfXUVxpW1VvrKesp3/NlglSRi+hUXBSq7VTVK0URMPJuKjq5alKaKlnfOq4SNsaq5V8WOs7n5DmjNUaU0Ld6rUdHU25l0qo5aSkqGqyRrWtVFkVi8W72UTjhcMRerB0KR7jXUVto5K241lPR0sSb0k08iRsYnjVyqiIUrvTVGMLU0YnLXtrtfBa9leqq+ociRw2eqXj2qsTkRPrVUT6zy5pYJqqqipaeN0s0z0jjY1Mq5yrhETzqp0/yu9vNr1Ta3aD0XVd1W50jXXKvZlGT7q5bFH427yIqu6lVExlM50Pkb6O+VW2qgqp4t+hsbFuM2U4K9qokSenfVrvQxTW1HopmZUqn1TiHc2yvS0Oitndj0vCjc0FI1krm9T5V76R31vVy/WbMDzk5WOsfljtru8sMvOUNrVLbS4XKbsSqj1Tx5kV658SoYUUTXLSqr0w9GweRhmtC6hqtJ6ytGpaLKz22rjqEai430avfMXzOTKL5lNdn/ALU1j1WqIYqinkp542yRStVj2OTKOaqYVF82Dy42taUl0RtIvul5EduUNW5sCu63Qu76J31sc1T1AtFfS3W1Ul0oZUlpKyBlRBInU5j2o5q/WiocifdBNHcxdbFrqmiwypYturHInDfbl8Sr51bvp6GIUsVYqwtcjMZcogA+xgAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAtoAHtLj1YXrwxW+sSe8pEJd68MVvrEnvKRDxzSfmr7z9utt+yOwADFcAAAAAAAAAAAyth1JqKwK5bFf7ralcuXdxVkkOfTuKhigQll79qjU1/a1t91Fd7qjVyiVtbJNhf66qYgAAACUBsVu13ri3UiUdv1lqKjpmpupDBc5o2Ini3Udg10EYS+9dV1ddVPqq6qnqqiRcvlmkV73L51Xip8ACUAAAAAAAAAAA/UUkkUrZYnujkauWuauFRfGimy0u0TaBSQpDS661PBEiYRkd2na37EcawCMZSyN6v18vb0febzcbk5FyjquqfKqL/WVTHAAAASgAAAAADKWTUeobHnoW/XS2ZXK9x1ckPH+qqGLBCW1TbSdok7NybX2qpGrww+8VCp+l5r9yuVxuUvO3GvqqyT8OomdIv2qqkUDEQAAJQy1g1PqXT+90DqG7WnfXLu4q2SDK+fcVD8X3UWoL/I2S+3y53V7Pmurat8yp6N9VMYCMJAASgAAAAAAAB9KaeemnZPTTSQysXLHxuVrmr40VOo2WHaPtDhh5mHXuqY4kTG4y7zo37EeasCMRKUy7Xa6Xeo7ou1yrbhN/2lTO6V32uVVIYAQBFVFyi4UAkbLTbQNe01GlHTa21LDTImEhjus7WIni3Udg16qqJ6qofUVM0k80i7z5JHK5zl8aqvFT5gjCQAEoDK2HUmorArlsV/utqVy5d3FWSQ59O4qGKBCWXv2qNTX9rW33UV3uqNXKJW1sk2F/rqpiAAAAJQ3K2bKdplxkhZSaA1M5JsLHI+2yxxqi9S77mo1E86rg9CNg2j6vQeyexaYuE3O1tNE59Th+81kkj3SOY1fE1XY4deM9ppun+UbsZpLBb6WfWO5NDSxRyN6Mq1w5GIiplIsdaGsbSOVroy3WuaLRNNV3u5vaqQyzQOgpo1/CdvYe7H4KImfGh8tc117sNqfTTvy0nl/wCuGVd3tGgaKdHNoU7uuCNXgkrkxE1fOjFc70SNOVCdf7tcb9eqy83aqkq6+tmdNPM9eL3OXK+hPN1InAgm9FPpjDOqczkABdUAAAl2u53G11HdNsuFXQzf9pTzOjd9rVRSICBtf3yto3Nc18v9V83jG70xUY+zfNeudyuN0qO6LnX1VdN/2lRM6R32uVVIoGIhIACUBKttyuNtm563V9VRy/h08zo3fa1UIoIG1R7SdosbNyPX2qmM/BbeKhE98wt4vd5vMiSXi73C4vTqdVVL5VT63KpjwMQnIACUAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAtoAHtLj1YXrwxW+sSe8pEJd68MVvrEnvKRDxzSfmr7z9utt+yOwADFcAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAABbQAPaXHqwvXhit9Yk95SIS714YrfWJPeUiHjmk/NX3n7dbb9kdgAGK4AAABsrdn+vHNRzdE6lVFTKKlqn4/wDCQNaBs33vte/9yNTf3VP/AJSJdtI6rtFE6uu2mL3b6Vqojp6qglijRVXCIrnNROIGEABIAAAAAAMtpPTl51Veo7NYKPuyvla5zIudZHlGpleL1ROpPGSdbaO1JouvgodS27uConi52NnPxybzMqmcscqJxRSBgAASAAAAAAAAAAAAAAAZiy6W1Pe6R1XZtOXi5U7XrG6WkopJmI5ERVaqtRUzhUXHnQDDg+lVTz0lVLS1UEsFRC9Y5YpGK17HIuFa5F4oqKmFRTMJo7Vy2vpVNK3xbfzPdHdXR8vNc1u73Ob+7jdxxznGOJAwYBnqPRmsKymbU0elL9UQOTKSRW6V7VTx5RuAMCCXcrZcrZLzVyt9XRSL/NqIXRr9jkQiEgAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAlWu3XC610dBa6GqrquTPNwU0TpJHYRVXDWoqrhEVfQhnPvfa9/7kam/uqf8AykDWQZ256N1fbKGSuuWlL7RUkSIsk9Rb5Y42ZXCZc5qInFUT6zBAAASAAAAAAAAAAAAAAAAAAAA2nRGz7V+tYaqbTNo7vjpXNbMvdMUW6rkVU+e5uepeowV7tldZbvVWm5wcxW0krop499rtx6LhUy1VRfqUgQwASAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAbrd9lWvbTph+prhYeZtLImTOqO64HYY9URq7qPV3HeTs7SBpQAJAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAW0AD2lx6sL14YrfWJPeUiEu9eGK31iT3lIh45pPzV95+3W2/ZHYABiuAAAXjS8pjXjeahS06b3Uw3Pc8+cdX/bFHH0p/4RH+On6yMJd8bZ9U3DRezi56ktcNLNV0qwpGypa50a78rGLlGqi9Tl7espHS2qdV8oGkumi7tU2SyUsULKt09Lb5ZJHK2RuGpvT4Tr85aPKk+g6/fjU3+IjKd5FH8eL5+bU/atKxwQ/tPyY75NqOso11DBFa6fcSOukpFR87lajl3YkevBFXGVd19XbjUbXsduF22r3nQduvVKrrVHzslXPE5iPZ3icGIruOZE4Z7F4mc5XmobpVbS1sa1czKC300SxwNeqMV7031eqdq8UTPiQxWwnZ/qHaHdLlWM1FWWuihYyGsqmSOdLOi9UScUymGJnK4TDeCk78Del5K1TzGU1vFzuPm9Gru59PO/8in9qezrUGzy6w0d5SGaCpRXU1VAqrHKiYynFEVHJlMovj7S5bdpPY1pHXlLSptG1IzUVLWMjSOByuRZd5E5tysgVOK8FRXeNFNl5aMEb9mVtqFanOR3eNrXdqI6GXKfoT7CMjn3ZXsu1NtDnldaWQ01BA7dmrahVSNruvdTCKrnY44Tq4ZVMoWrNyWK5Kbeh1pTvnx8x9vc1mfxkkVf0Fn7GmpZ+Tvb6qzQtfUttk1UxEbnnJ+/dx8a73D6sHGsuob7Le3Xt94r1uav5xatJ3JLveNHIuUJ3yLQ5NdvmtHKEZaah7HzUXdlPI5iruq5jXNVUzxxlDZOV9bK+87T9OWu10slXWVNvSOGGNMucqyv/wD9nqROJq3Jeq6iv270tdVyrLU1EdVLLIvW97mOVy/WqqddOt1mfqlbpzVPJeoqJsLXOdmSOBXuVMJ2Irs5Xtx5iJnEjlPWewu3aL0e2+6o13FSTqxESjgt3Oukmxnm41WVu96cImOK4KTN/wBvlw1nWbQ6yLWjFhqoFVtNAxVWBkKr3qxeNq/hdar18UwmgFoG17J9HfLzWtNpvpHo7n45H8/zHO7u41XY3d5vXjxlpV3JlvzdTQ26hv0M9uWnSWe4TUqxIxyuVObaxHuV7sJnrREz6M6zyT/pptvq9R+zU3blq3q4svNjsMdTJHQrSuqnxNcqJI9Xq1FcnbhG8PFlSN+RrG1LYBe9G6cmv9FeIbzSUyI6qalOsMkbereRu85HInbxynXjGcVponSt71lf4rLYaRaiqeiucqrusiYnW97uxqZ/UiZVUQ6+0ZUz3XkxNmuEr6iSTT9Sx75F3lciMkamVXr4IhpHIjpKVLNqSuRrVq3VEMTl7UYjVVPqVVX7PMM7hiaTksXF1IjqvWVLFU44xxULpGZ/GV7V/wCEqXals41Fs8ucVNeY4paaoytNVwKqxS4604plHJlMov6U4l57R9F2e97RqrUFZt0tFor6efFPSudEj6Hc4IxM1CYVMceCZXOUMvyj9QaL1Bsfr6Wn1VYLlcqZ8E1MynronyOkSRrXK1jXKvzHP6uwiJFU2bYYl42T/Lu36p513cEtWlD0f1vj3t6Pf5zry1Uzu/UYXYfsnm2mJdJOmeiYKDm2853Lz3OOfvcETfbjCN8/Whc/I2vDLls+u2nqhUk7gq1duL1c1M3q/tNk+0/ujWfea2M3S41LcVDtQOYiPTi+NtQ2H7Fjje5PTknMihZdnFazbImzju3Mq1iQd18z/wCrVqP5zc3vwO+xvfX2mQ237LoNmbrXF8o+lp69JHLH3HzPNtZu8VXfdnKu83Up0q7RqSco6HWLY0Wm6DVySJxRaje5rr/JOOeuVje+ltr1VSMfvRWunipG4XhvY33fXl6p/VETkVKdfcjD6K6/88y/sYTkE685F0jXbL7jGipvNvMqqnphhwKuCXM+1P6TtVfnqs/bvOvof5Lzf9y//wCEch7WI3xbUdVse1Wr0zVrhfEszlRfsU68k/1XkwK2dNxzNG7rkXhhe48Y9OeBE/pCjOR/pq13rXFfcrnTx1LrXTNkpopERWpI52EfhetWoi48Sqi9aIb9ts226v0Rraey2/TlC2iiaxY6mtjld3RlqOVWK1zUwiqqdvUvoOetmet7xoHUrb3aObkVWLFPBLncmjVUVWrjinFEVFTqVPSi9GWPlJ6JusLabUVlr7fzmEkzG2pgT04w5f7JMxvFWbV9tS7QtAR2KusaUNfFWx1HOwy78T2ta9FTC8Wr3ydqlPHW23zZnoy67OKzWOnqCkoKunpm1sU1GxI46iJcKu81MIuWrlFxnODkkQMppOwXPVGoqOw2eFJq2rfuxtVcImEVVcq9iIiKq+ZC+aTksV7qVHVes6aKoxxjioHSMz+Mr2r+gqDY9q2LRG0G3aiqad9RTQq9k7I8b+49qtVW54ZTOcduMcC9tdu2P7V7rS3Z+0WptNayFsLIpXc1Gziqp3sjURFyvFUdhRORUW0DZDf9FX200N0q6OakutU2np6unVVwquRF3mLhUVN5Fx1ec652ZaM+RegINKdJd381z3+s8xzeecc53zd5ere8fYc07e9nesdIaboJK7VU+otPRVG5Bz2UkpnubwTCq7DVRvYuMp1JkujkzfQDQ/8Avf7V5E8BS21vYT8gdGTai+VXSPNzRxcx0fzWd5cZ3ucd1eg/Gy/YDdNa6Wo9Rv1DR2+jrEesTEgdLIiNe5i5TLUTi1epVKZOi9LbFIGbPKa/7Q9a3G22yOmSdtJDJhlLG9coiq7eTeVXfNa3rXHFSZ3D437ku3qmony2bVFHcJ2oqpDPSrT7/mRyOemfThPOhTWmdL1V019RaQrnvttVPXJRzK+LfdA/e3Vy3KZwvZlDq7k802zuhnutJoHVt7vTEZG6op61HJFDxVEc1FiYiKvFOCrnHmKs1fBHByzKZsTUa110onqieN0Maqv1qqr9YiR9b3yY71TXG30tp1FDXx1CvWpnmo1gZTNbu4Xg9yuV2cIiY6vEZbTfJ2dZ9e2tztXpMtHzdwVEtuEfzcre8/feGfH+g2Hlk6guVq0darXQVUtNHcql6VLo3K1XsY1O8VU7FVyKvoQ5r2f1NRLrvS8Es8skUV2pubY56q1mZWZwnZnCfYIzMDs7bXs7++Tp6jtPTHRfc1WlTznc3Pb3eObu43m4+dnOew5tdsTxtibs9+U3XQ91929w+bO7zfOfp3vqLV5av0fWf86p+ykKp5I30x0/qU/6kIjgNc21bPfvb6kpLP0v0p3RRpU873NzO7l727uN52fmZzntNutGwju/ZT8u/lVzf/oyWv7j6Pz8xrnbm/znbu9e729RM5aiL98i0rjgtnYie2lLg0xFJDyVdyRqtcul6h2F8ToXqi/YqKTnclzRsT2cffJvldbOmeiu5abn+c7m57e75G4xvtx19eTf6fkyX2bUlZRdPwRWqnRiMr5KVUfO5Wo5UbEj14JnGVcnHq7cORR/Hi+fm1P2rTGcru73aTaqlBJUzspKOkhdSxo9UaiuTLnonjzlM/0U8Q35QxW13Yjf9A2zpiOtiu9qa5GSzxRLG+FVXCK9iquGquEyirx68cCBsg2RX/aNHUVlJU09vtlPJzT6qZFdvPwiq1jU61RFRVyqJxQ6Z07PPqHk1tm1A900lTYJufkl4uciRuRHqq9uER2fHxKf5Nm1nTWldNVeldTyz0MUlQ6aCsjjc5qI9rUVrt3LkVFblFRF6+zHFmcCVdeS1dYqRX2vV1HV1CJwjqKN0LV/rI5/6ihdQ2mtsN8rLNco2x1lHM6GZrXI5Eci8cKnWdD2HZTpC+3Gar2b7W66O5sRZv31HzImet26rH4yqJnHaUjtUs+oLHry50OqKhtVdOcSSaoauWz7yIqPTgnWip2deREjVwAWFnclv6crB+LU/wCGlOgOUdtQv+zh1iSx0dsqOkEqOd7sje/d5vm8bu69uPnrnOew5/5Lf05WD8Wp/wANKdJ7cdq33snWhOgelukkm/8AbOY5vm9z+g7Od/zYwUniOddcbedX6v0tW6cuVtsUVJWNa2R9PBK2RN16OTCukVOtqdimX0dsAm1Ls3p9W02pXNnqKWSeOgbb99XOarkRiP5xOtW9eO0+W1vbt8vtGTad+SvR3OTRy8/0hzuN1c43ebb1+kvXY1XPtnJzttyiajn0lrqJ2ovUqsdI5P1Cdwo+9cni7WLQFw1NeNQ00NVRUjql1DDTrInBM7iybyYXzoip6TXdlGxfU+vqPpSKSC2WneVraqoRVWVU4LzbE4uwvDKqiefKKaHX3u719wqrhWXOrmqqveSoldKu9IjutF83Hq6jud9FS0uxint9Df6fTdN0TDDHc5N1GU7XMam/lXNTK54LvJxXPWTMzAoy+8l29U1vfNZ9UUlxqWtykE1KtOjvMjt5yZ9OE86FCXOgrbbcp7bX00lPWU8ixSwvTDmORcKinVGxuy6T2d36rr/v16futLVwqyakdUQxtc/KKkmefd3yYVOr+cpre0BNK33lS6Tq7XcbbcqSs7nkqn0s7JmOmY96NRytVUzhkaYXsESMHofk3aovdsiuF7udPYWzNRzIHQrNOiL1bzctRvoznxohG2j8nnUul7PPd7XcYL7S07FfOyOFYpmNTrcjMuRyJ24XPmL72/Waj1Dp6jtFw2gUOkKWWZz5O6VYnde6iYZ30jMomcqnHrTxIQNkNbo/Qml32Gs2s6dvkKTLJTufWwxcyxUTMaJzruGUVevtUjMjisz2z7Tvys1nbNOd2dx93Tc3z/Nc5ucFXO7lM9XjQ+evILfTa3vkFplgmtzLhOlK+F6OjdFzi7m6qcFTGOKGFLD0A+Rn/wBU3yD6S/8Asro7uzmP6G5v7m99eN76zlXbZsdXZtabfXpqHpZayoWFI+4uZ3cNznO+7PoL8/8Aum//AJU//YOXtiNLS1u1rTNPWNa6FbhG5Wu6nK3vmovpVEKwLB0RybdT3u2RV97ulPYmzNRzIHQrNMiL1bzctRq+bOfHga45Nup7JbJbhZLpT35sLVc+BsKwzKide63LkcvmznxZN/5aN0udHpGy0FJPLDSVlVJ3VuOVN/dam612OtOLlx/RTxDkX3S51mkLzQVc8s1JR1Ufcu+5V3N5qq5rc9ScEXH9JfGMzjI5OVFRVRUwqBEVVwiZVTcdtlLS0W1nU1PRta2FLhI5Gt6mq5d5yJ6FVTUqaV8FRHOzG/G9HtynDKLksL50pyZL/cbZDV3y/wBNZ5ZWI/udlMs7489ju+aiL5kVTBbTtgeodGWOpvsF1orrbqVqOncjVhlYiqiZ3FyipxTqdnzFm6i2gbLNrWkKW16g1LX6bqGvbNJDxYiPRqoqK7dVj2cVxnC9XUa7qPZLfbds7uNy0HtDlvlgmpnyT0KuzHNExcu3FRysVybq9iLwVM54FcyMdyWbJq+7Wy+v0zrf5NxxzQpMzoqKr55Va7C5eqbuOPV15Kw2gWu8TbU7xZ5al95u0lzfAszIEjdUyq7GUY3g3K9iF78iHwLqf1in915g9ntNTVHLDvDqhGudDWVssSL+GiKn6EVV+onO8fm18l29z2ls9w1RR0de5ue5mUyysaviWTeT68NX6z86Z5Md3rqOd161Iy1VUVQ6JIo6Hn2SMTG7I1/ONyi58SKmOPElcta63Nl6sVobPLHblpX1Csa5UbJLv4yvjVERMeLeXxlpcl+6XK67H7dNc5pZ5IZZYIpZFVXOja7veK9eOLf6pGZxkco7MNE/LXX0elek+4N9JV7o5jncbiKvzd5vXjxlm13JlvzdTQ26hv0M9uWnSWe4TUqxIxyuVObaxHuV7sJnrREz6M4HkxfT3T/iVfuONu5at6uLLzY7DHUyR0K0rqp8TXKiSPV6tRXJ24RvDxZUnM5GsbUtgF70bpya/wBFeIbzSUyI6qalOsMkbereRu85HInbxynXjGcUyds6MqZ7ryYmzXCV9RJJp+pY98i7yuRGSNTKr18EQ4mESJNppO77pSUPOc33ROyLfxnd3nImcdvWWvtm2Jfe60pDfflN0nztYym5nuDmcbzXu3t7nHfgdWO0rLSn8abT67D76HV3LMRV2U0aonBLxCq+ylEzvFJ7Etj/AN8q13Gu+UXRXcc7YtzuLnt/Lc5zvtx+k1en0Zzu1ldB9JbuLq63d2cx+C9Wb+5vebON76y/+RNFImkL/MrVSN9exrXdiqkaKqf8SfaVdb/5WTv965f27hneNkvvJkvdNcbdS2jUMNwjqFetTPNSLAyma3dwvB7lcq5wiJjq8WcfHWHJo1BabJLX2W+QXqeFivfS9zLC9yJ1ozvnI5fMuM+ngb1yz7pc6LRlnoaOeWGkrKt6VW45U391uWsXHWnFVx/RTxH95GN0uVboq70VZPLNS0dY1KVXuVdzeZlzEz1ImEXH9JfGRmcZHJaoqKqKioqdaKDbdslNTUe1XU9PSI1sLbnMrWt6mqrlVUT0KqoakWA37Yns4++TfK62dM9Fdy03P853Nz293yNxjfbjr68mgl+8ij+PF8/NqftWieA/kHJlv02pqyh6egitNOjEZXyUqo+dytRVRkSPXgmcKquTj1duNW2xbFb1s9tsd3S4w3a1ukSKSZkSxPicvVvMyvBerKKvHguMpnL8ra/3WXav0albPHTW2nhWnjZIrUY9zd9Xpj+dlUTPXwQu3bJK+4cmmuqapedlmtdJM9zutXq6J2ftIzI5T2a6A1Dr+7voLFBGjIUR1RUzOVsUKL1byoirlcLhERVXC9iKpcf+ivW9y73y0p+6MfM6PXcz+Nzmf0G9cj6lpYdkq1ELW89UXCZ07k68putRF+pE+3znNjdUam++4l97uq+l+lMfPXP75jmsfg473d6scBmZkRdpWgNQ6Au7LffYI1ZMiup6mFyuinROvdVURcplMoqIqZTsVFNUOx+WFS0s2yZtRM1vPU9whdA5evKo5qon1Kv2eY44JicjNaL0te9YX6Ky2GjWpqpEVy5XDI2J1vc7samf1ImVVELyoeSxcX0iOrtY0kFRjjHDQukYi/jK9q/oMtyI6SkSzakrka1at1RDE5e1I0aqp6EVVX7E8RUnKJvt7uO1m909xqqhIqGqWGkgV6oyKNuN1Wp2ZTDs9uSN+Rh9qmhK7QGrGafra6nrHyQMnjlhRyIrXOc1MovUuWr4/SW3beSzdJIUW5awo6aTtbT0Tpm/a5zP1FJ0Pyh1vqS02l9bNX18qx0VK+okVVY3eVURXLx3W7yr24T0IX1qnZFobTNBT3HadtIvb6qpcqJIx2VkciIq7rVbI9cZTj506siRp20jk96k0pY6i9W+5U16o6ViyVDWRLFMxicVcjVVUVETiuFz5jVtiezj75N8rrZ0z0V3LTc/znc3Pb3fI3GN9uOvrydd7I4tNzbO6el05erjfbLmWKOouG9zjm5VHM75jF3U4onAoTkWN3deX5vit2P/ANVpGQp+THfJtR1lGuoYIrXT7iR10lIqPncrUcu7Ej14Iq4yruvq7caE/ZVeqravXaAsk7K+ajenO1kkfNRsj3Wqr3Jl26nfImMqqrg2vleahulVtLWxrVzMoLfTRLHA16oxXvTfV6p2rxRM+JDeuRW1tTbtTXKolfPXPngifJI5XP3GsdupleOOK/YniJzOMjW73yX75S2h9Ra9S0lwrWN3u5X0ywo9fE1+8vHxZRE9Bau2aGWm5NVdTzxujlitlIx7HJhWuR8SKi/Wc4bddQX5dtV6q3XCqgqLfWrHRq2RWrAxmNzc8WU48OtVVe06W26zz1PJ5u1TVN3KiWhpnytxjDlkjVU+0jkOIQAXAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAW0AD2lx6sL14YrfWJPeUiEu9eGK31iT3lIh45pPzV95+3W2/ZHYABiuAAAfuFUbMxyrhEciqfgAdT7e9rOz/U+yq7WSx3/uu4VDoFii7jnZvbszHL3zmIicEVeKla8l7WWm9F6qutdqW5dwU89CkUT+Ykk3nb7VxhjVVOCL1lRAjAsDlB6is2qtqFderDWd2UEsMLWS80+PKtjRF4PRF608RsnJs2q2zQM9wtd+im6Nr3tlSeFm86GREwuW9atVMdXFMdS54U2BgdPah2ibC7dqVuqrHZ2XTUE9S2R1StPOyOFyu76ZzX4TeTi7vWqqr2p1kDlNbTdEax0BSWvTd77urI7nHO6PuWaPDEjkRVy9iJ1uThnPE5wBGBeGwHbdFoq1pprUdNUVFpa9z6aeBEdJT7y5c1WqqbzFVVXguUVV688NwrNScmV1xdfXW6Geuc7nFhbRVKNV3X+9qiRf8AI5fAwLU2Taw07aNu9Tqu5VLrfZ5p6yRjnQucrGyb+4itYjlzxROGUQ2bbNtco12oWPVegLx3WlFQ8xPvQyRskRZHK6N7XtaqtVFTq6uCouUKFBOB07tJ11sf2n6Jp23e8ust9ji36dz6GeR9LJ2sc5jFR7FVOxfEvBeBzJK1GSOY17ZEaqoj25w7zplEX7UPyBEYFg8nvUdm0rtPorzf6zuOgihma+XmnyYVzFRODEVetfEZzlQ6x03rTVlrrtNXHu+ngoeakfzEke6/nHLjD2oq8FQqIDG/I6f0RtV0FbtgsemK2/c1d22qop1p+5J1/dHI/dbvIzd47ycc4Kf2I7SqvZxqKWq7ndWW2sa2OtpkduuVEVd17V6t5uV6+Coqpw600ADA6lver+Thq+qW9agpFZcJERZN+lqY5HKiY75Ye9cvZlVXqK92wa52bVukPktoDTXcbVqWTS1vMNi30ai4TK5e/r/nYwU4BgWtyZddWrRGtaya/wBYtJa62jWKSRInybsjXI5i4Yir+EnV/ONq5UW0/TGsNPWizaWui18bap1TVKlPLFuK1u6xO/a3Od9/Vnq9Bz+Bjfkdi7P9umz6DQ9lp77qFae6QUUUVVGtFO9d9rUaq5axUXOM8F7TkvVF1lvmpLneps85XVctQ5F7N9yux9WcGOAiMAWbsE2qSbOLtVR1lLJWWeu3e6Io1TnI3Nzh7M8FXCqiouM8OPArIAdVXjWHJw1Jdk1Fe4GPubt1z+do6pFeqdW+1ibj14InHJqm3fbpb9Tacl0rpGmqI6KfdbVVczEjV7EVFRjGpxRFVEyq44JjHEoAEYFj7CtY6V0ndLmzV9nddLdcIGxLGlOyZGqjs5Vr1RFT0cS02XPkt1EyVstEyCXO9zS09ajc+Ldbln/I5lBOB0Ntw242K9aPl0foulmbSzsbFNUvi5pjYmqmGRs6+OETiiYThjjw55AERgbNsu1Fb9K64ob3dbYlzoYUlZPSqjV5xr43MXg7guN7OF68F5U175MFfK25VNpShqM7/MSU1UiIviVkSrH9XUczgTAvnlFbZbJrLT8OmNM09Q6kSds09VNHzaO3UXdaxvXjK5VVx1YwZDk5bY9M6X0g7S+qpJqRkM75KepbC6WNzHrlWuRqK5FR2exUVF83HnYDAuLbY/YlJpmKTZ0jUvLq5qzI1tW1OZ3H72El7xO+3Orj4uGSyNI7bNneoNnsWndftfTSJTMp6qJ9PJLFUbqJhzVjRVRVwi8cYXqXhk5VBGB1Zs92tbHNMXOutNipOgbOkbX91vp5pJKuXOMcEe/danVveNcInbWeqdZ6areU1T6xprlzliZWUkrqrmJEw1kTGuXcVu/wVq9hT4JwL55U+0DSOtbdYYdMXfu99JNM6dO5pYt1HIxE+e1uepeopC01stsutJcqfHPUk7J489W81yOT9KEUCIwOurvtZ2Ka901BRaykliYj2zLSVFPUb0UiIqZR8KL41TKKmUXqKUTVultEbc26j0HCs+nKdWNZEiyoskboUbKic73+d5XKme1E7CsAMDq7XO03YPquhpbnf6We7VtG1XQUy0szJkzx3FcmGKmexXKhIue2/QN42UXKgluMdvutXaaiCO3R0k6tie6NzWRo9Gbva1M5RPQckgj0i/eRR/Hi+fm1P2rTe9quqNlU20mosG0qw70tvjidR3BjZFRWPYj1Y9I1Ry4cq4TCpx7O2leTxtBs2zvUdxuV6prhUQ1VHzDEo42Ocjt9rsrvObwwhh9turbbrfaFWahtUFXDSzxRMaypY1siK1iNXKNc5OtPGMbxbW23bhp2s0ZLpDQbZHw1MKU0tSkCwxRQYwscbVRF4p3vFERE6s9mm7G9a7OLdpWfS+0DTa10T6x9TDWJCkix7zGNVvBUe35mctVc56ioQTgdW6Z15yetDSz3TSzJG1ssSxuSGmqnyq3KKrUWbgmVROpU6kKU1ZryHVm2ik1hVwrQ0EddTK1i5c6OCJzeK461wiqqJnrwmSvQMDorlP7StFaz0Rb7bpq9d3VUNybPJH3LNHhiRSNVcvYidbk4dfE51AERgb1sEv8AadMbVbRe75V9yW+nSfnZebc/d3oXtTvWoqrxcicEN25VWvNKa2fpxdMXXu/uNKnuj/V5Ytzf5rd+e1uc7rurPUUeBjfkDp7Q+1TQVt2CR6Yrb9zV3S1VNOtP3JO790fzm6m8jFbx3k45xxOYQJjIHQuyDbnZKTR8ejdf0ElTQxQ9zRVLYkmY+HGEjlYvHCJwRUzlMcOGV56AmMjpeW9cmC2vW4UtqSunTvuYbTVT0VfFuSqkf/IpzaLrOmve0VNUaZoHWWGmWHuKJqNasSxIm67De9TimcJk0sCIHUlHtq2Y6603DbNpNpWnnZh0iOgfLDv4xvxuj79mePDHDOMqQflryd9Ir3ZpvTS3atbxi/1aV+67sXeqV730oiqc0gjA+1dP3TWz1KM3Odkc/dznGVzg+IBYdO7I9s2hE2Z02kNbPkpVp6V1FLvU75YqiFUVE/e0VUXdXC8OzKL4q32v12zC21+n7lsklWGspZ5JqmRvdWWOasaxKnP+JUf836+wqoEYHU9Htr2Za60tHaNpFtfSyJuulYsMkkKyImN+N0eXtXiviVMqmVFZtr2ZaF0rJaNm9tfVSLvOhYkMkcKSKmN+R0mHuXgnjVcImUOWAR6RIudbVXK41NxrZXTVVVK6aaR3W97lVXL9aqp8GO3XtdjOFyfwFh0o3WvJ51g7u7U+mltFe/jN+4StRzu1d6nXvvSqIpN1dtr2eae2f1Gl9ntLLPv08kFOjYHxQwb+d56rJhzl75V6lyvWpy8CuBfXJZ2g6Q0VbL7Dqa79wSVU0LoU7mll3ka1yL8xrsdadZod31k+h25Vus9Ly91p0rJPS945vPscqorVaqI5Ec1VTGM8TQT7UNQ+jroKuNGufBI2RqO6lVq5TP2E4HVmpNqOxTW9kgbraiqW1VKqqlFPTTJNC/qc1skeOCqna5M4TKIWRsgvNBdtA09xttmSx2Vr5G2+ncm6qU7Fwj3diKqo5e30r1rTNPt52bXdrK3Vuzpst0RE3pY6OnqcqnajpN1yejjgwe1PlC1OoLBPp/StpfaaOojWGaoleiyrGqYVjWt4MynDOV4Lwx1lcDTthGp7Jpra3Bfr5Wdx29rahHS809+Fe1yN4MRV618RluVDrHTetNWWuu01ce76eCh5qR/MSR7r+ccuMPairwVCogWwOn9EbVdBW7YLHpitv3NXdtqqKdafuSdf3RyP3W7yM3eO8nHODmAARGB+4ZZIZmTROVkkbkc1ydaKi5RTrCPbTsr1rolLdryN8Ej2NWpo300r2ukb/OjfGiqnHqXLV44OTAJjI632cbatlVpo6u0UrPk3aaWVG0MbqaaR9Qipl8jtxrsccJ3yqvDj4kpjS9xo7vynKa6W+bnqOs1K6eCTdVu+x0yq1cKiKmUVOCpkq8z+zq9UunNdWW+1sc0lNQ1jJ5WwoivVrVyqNRVRM+lUIwOvtv8AqTSlmpLPbNb2TpSx3OWRJVbnnIHsRqte3Cov85yLhUXC8PEuozbaNlehtHPt2z6mdUy4c6CmZTyxsSRU+fK+REV3UnUqquETh1pWvKL2qae2jUNmgslHdKd1DLK+VayKNqKjkaiY3Xu/BXrwU0IgWfyepK+9bfLRcJ3OnqZaioqqmRe1Vjkc5y+lV/Sbry17tQ1WorBaIJ0fV0ME0lSxP/VpKse4i+dUYq48Sp4ypNmeuLpoC/y3u0UdvqaqSndT/wCuRve1rXOaqqiNc3j3qJnPUqmEv92r77eqy8XOdZ6ysldLM9e1VXs8SJ1InYiIhON4glu8l7WWm9F6qutdqW5dwU89CkUT+Ykk3nb7VxhjVVOCL1lRASLA5QeorNqrahXXqw1ndlBLDC1kvNPjyrY0ReD0RetPEW/r7aroK6bB5tM0N+567OtlNAlP3JO3v2c3vJvKxG8N1eOccDmADAtnYBtdds7mqbbc6WasslXIkr2wqnOQSYRFe1FwioqIiKmU6kVF4YW1PlvydflH8seZZ03znP57iqd7nOve3Mc3v5473XnjnPE5SAwLY2/7XHbRJ6a22ylmo7JRyLKxsypzk8mFTfciKqJhFVETK9aqq8cJU4AG/bEtpNZs41FLVtp1rLbWNbHW0yO3VciKu69q/hNyvXwVFVOGcpdmoddcnjWs0d31NTu7vRiIvO0lQyVUTqRyw8HY86qcqgYFp6213pmj2s2PUugrakNrs0MUbKdYUhbIrXvV+E4r3yPxvLxzlVLg1TtS2Ga4sdK/VcdRUSU+ZIqSWmnbNG5UTKI+PveOE/nYXCZOTAMDsLQO3PZfTadZSSTs05DBI+OloG0cz1ZCi965VjYrd53FVwq9fb1rTvJj1nprRur7vX6kuXcNNUUfNRP5iSTedzjVxhjVVOCL1lPgjAsDlB6is2qtqFderDWd2UEsMLWS80+PKtjRF4PRF608R9tg20p+znU009TBJU2muY2OsijxvpuqqtkbngqpleC9aKvmK5BOB1HrjaHsDuNYmq5rSt9v0bWrHElNNEr3NTvUk3sRuRMImV3uCduMH12t7YdC6n2PXK00d7a+81lLD/qraSdqJIj2Oe1HOZu8MLxz2HK4IwAALAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAALaAB7S49WF68MVvrEnvKRCXevDFb6xJ7ykQ8c0n5q+8/brbfsjsAAxXAAAAAAAAAAAAAAAAADp/aNsq0FadhNRqa32Hmbsy300zajuud2HvdGjl3VereO8vZ2kTI5gABIAAACxOTvpuy6r2mU1mv9F3ZQvp5nui518eVa3KLliov6TL8qDR+nNGawtlBpq3dw009vSaRnPySbz+cemcvcq9SIRnfgVIACQAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAFtAA9pcerC9eGK31iT3lIhLvXhit9Yk95SIeOaT81feft1tv2R2AAYrgAAHZHI9+iJ35ym91hxudkcj36InfnKb3WFauAxez7aZoW17RG7PdO6W5illqn0y3Tfar6iZFXLnpu5VFcioi73anBE4JpHLE0habJebPfrTRw0i3JJY6qOJiNY57N1UfhOGVRy59CL1qpX+yf6dbH+eU99S5OW94I0v6xUe6wjhIzuy7Q+ktmuy1utNRW+GruXcSVtTNLEkj4t5EVsUaLwavFG57VXrxjH22c7TNJ7Yq6u0teNJQwq2BZYo6hzZ2yRoqIuF3UVjk3kXh9S8DbtC6kqtU7IqK6aRnt77s2iZEkdWjnRR1DGojo5EaqOROC4XxKi8UNUpb1yjZqzmJNI6Opo845+SVys9OGzq79BAp25bHGRcoGDQsU8rbRUp3ayVV79tLhyq3P4WWuYi+hS5tomtNG7EKK3Wiy6VgmqaliubBA5IlSNOG/JIrXOcqrwTOVXC5VDTK3WNzsPKdtK65qLRHJFbm0E1RQxPjhYkqK9qrzjnLhHuRFdwTHHCFu7TKzadROpp9AWywXSBWKk8Narmyo7PBWu5xjVbjsXjw7c8JkabqfTGldtOytNU2e1R0N4fC99NK1iNlSViqixSKnz2qqKiKvjRU8RVfJP0BbNVX6vvl8po6uitW42KnkblkkzsrlydqNRvUvWrk8Rb9Hetu7bZW3K92jRdpp6Smkne17ZZpHbjVdhEZMqccdrkNF5FmoaNtTf8ATs8jIqqpcysp2dXOIiKj0T0d6uPFnxD9DObV9sOiLfqWo0JdtHtu9rp3JBWTbzWpCuEzzbN3Kq3PWjmrlFx4zb9vEVNBye7xBRPV9LHQ07IXKud5iSRo1c+jBUu1fYVrS9bUbhcrNDSzWu51PdC1UlQ1nc+9xcj2qu8uFz81F4YLa28U8NJyfLxS08qSww0VPHG9FzvNSSNEX60Qbtwqrko7MbLfLdUax1FRxV7GVCwUVNM3ejy1EV0jmrwdxXCIvBMKuOrG3023fSNVrtmimabRbRLVdxMrFVnNucrtxF5ndxuKvbnOOOOw/HI31JQVehqnTKzMZcKCpfMkSrxfC/Co5PHh28i+Lh4zL3q78oSku81Nb9L6RuFGkipFVMe5iObngqtdOjkXHWmF+sTxFU8q3ZratLVNFqbT9Kyjoa+VYKimjTEcc2Fc1WJ2I5Edw6k3eHXwtPZTpbTWy/ZK3V11oo5bgtCldWVCxo6VN5qObCzPzetG9mV4r5q85TVx2hN0LZ6LWrNNRpV1yzMitkU2/G6Nip3z3vVFyki8ETs6y2KNkG1Dk9sobZVRNmrbYyBVVeEVRGjcsdjiib7fsXI/Q1zZFtE0htH2iJU/JVLLqCjgkfTVLZWvWoiVN17XqjW8Uyioi56lwvXmvOWt9IFm/NSftZDZeTjsk1TpHXT79qmCnoGRwSQUsSVLJHzvd1qm6q8Eajl48fN1mtctb6QLN+ak/ayCOIoYF1Q7B+c2Trrz5VYxaXXHuPo/xRq/c3+c82M7v1FKlsgACQAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAABbQAPaXHqwvXhit9Yk95SIS714YrfWJPeUiHjmk/NX3n7dbb9kdgAGK4AABuWjtqGutIWhbTp2+dxUSyul5vuSGTvlxlcvYq9idppoIE+03m5Wq+wXygqeZuFPNz8U24126/Oc7qoqLx7FTBmdcbQNXa1hpYdT3fu9lI5zoE7mii3VdhF+Y1uepOs1cAZjS2qNQ6Xq3VWn7xV26V+EfzMmGvROreb1O+tFNpr9tW1Ctplp5tXVTWKmMwwxQu/tMYjv0lfAYH2rKqpraqSqrKiapqJF3pJZXq97l8aqvFTbdM7VNoOnKJlFaNUVkVNGm7HFK1k7WJ4mpIjsJ5kNMAG16o2j651PTupr3qavqad3B8LXJFG70sYiNX60Nbt9bV26thrqCqmpaqFyPimherHscnaipxQ+AA3i9bW9o14tL7VcNVVklI9u49jGRxue3tRzmNRyovbleJ+LvtV17dtMP0zcL9z1pfEyF1P3JA3LGKitTeRiO4bqdvYaUBgSbZX11sroq621lRR1US5jmgkVj2L5lTihvce27akym7nTVs6sxjLqaFXf2lZvfpK7AGS1Bfr1qCs7svl1rLjP1I+omc9Wp4kz1J5kJ+jdbaq0fLJJpu9VNv53jIxuHxvXsVWORWqvnwa8AN1ftW2gyaig1BJqapkuFOx0cL3xRuZGjkw7djVu4mU7d3JiNa6w1HrO4Q1+pbj3dUwRczG/mI491mVXGGNROtVMCAN1ZtV16zSfyVbfsWfuRaPubuSD95Vu6rd7c3urhnOfOaUAAABIAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAtoAHtLj1YXrwxW+sSe8pEJd68MVvrEnvKRDxzSfmr7z9utt+yOwADFcAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAABbQAPaXHqwvXhit9Yk95SIS714YrfWJPeUiHjmk/NX3n7dbb9kdgAGK4AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAC2gAe0uPVhevDFb6xJ7ykQl3rwxW+sSe8pEPHNJ+avvP26237I7AAMVwAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAFtAA9pcerC9eGK31iT3lIhLvXhit9Yk95SIeOaT81feft1tv2R2AAYrgAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAALaAB7S49WF68MVvrEnvKRCXevDFb6xJ7ykQ8c0n5q+8/brbfsjsAAxXAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAW0AD2lx6sL14YrfWJPeUiEu9eGK31iT3lIh45pPzV95+3W2/ZHYABiuAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAtoAHtLj1YXrwxW+sSe8pEJd68MVvrEnvKRDxzSfmr7z9utt+yOwADFcAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAABbQAPaXHqwvXhit9Yk95SIS714YrfWJPeUiHjmk/NX3n7dbb9kdgAGK4AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAC2gAe0uPVhevDFb6xJ7ykQl3rwxW+sSe8pEPHNJ+avvP26237I7AAMVwAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAFtAA9pcerC9eGK31iT3lIhLvXhit9Yk95SIeOaT81feft1tv2R2AAYrgAAAEiioquterKWB8qp14TgnpXsLUUVV1emmMz/SJmKYzKODKSafvEbd51C9U/oua79SkOjo5qquZRtwyVzlb3+UwqeM2r0S/RVFNdExM8MxMZ8qxdomJmJicI4J14tk9rnZDUPic57d5NxVVMZx2ohBM7tquzXNFcYmFqaorj1U8AAGaQAAAAAAAAAAACXa7fVXGdYaViKqJlyquEannL27dd2qKKIzM/pFVUUxmeCIDL3XT9bbaTumeSBzN5G4Y5VXj6UMQX0jRruj1+i7TiVaLlNyM0zmAAGK4AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAC2gAe0uPVhevDFb6xJ7ykQl3rwxW+sSe8pEPHNJ+avvP26237I7AAMVwAADedIr/9GnJR833Sivyi9W/2Z+rBoxnbRaLq6ijuFtqEa5+UVqP3V4KqehT9n+CvXLOkzVRRNW6c44xG7fH9vk02imu3EVTjemvuGqqJ6yVNOssadac2ipj0tMPa07u1AxVfJBz0rnb0TsObnK8FNv08l9SR6XXc5tG95lW72f6vZ19ZgkSFuvUSBGoznezqzu8f05P1tL0WuYsXKq65pmuI9Nfuh8tq7H50xEZiOMcEfV9GtJXQxpU1NSro85nfvqnFeCExunKKkt6VN2rXwudjgzGGqvZ1Kqr6D+61e2K+UUjky1jGuX0I5SfrOlnrrdTyUbHTta7eVGJlVRU4Knj/AP7Jr0KzF7Srno9U0YxTv/f75yRer9FqnOInjKHQaZoZ6J9QtXLK3KrG+NURHNx2oqZRc5MZpa1U91lnZUPlakbUVObVE6/SimzaZppqTT7o52q2Rd5ysXrblOpfF4/rMTs9/hNX+I39al9g0fX6JE28euJzH+ldfc9F2YqzjGH5isNqbcX0VTcHtmc5UiibjOOzK4xlU7DF6itS2qsbEkiyRvbvMcqYX0KSXqq62yq/+2In/ETtoX79R/iv/Wh8OkaPo9zQr1yi3FM0VYiYzwzje2t13Kb1FM1ZiqGqmxW6xUlRp19xfJOkrY5HYRybuW5x2eY103jTjVqNHyQRYc9WSsx51zj9aHyfwWj29Iv10XKc/jOO+5rptyq3RE0zjfDXtL2ynulXLFUPla1jN5NxURc586Kfajs1LNqSe2ukmSGNFVHIqb3DHmx2+IyWiLfVUtTUTVML4cs3WtemFXjxXHi6vtFs/j1V/iu/5H6Ojfx9uNH0ebtH5VV4nP7jewuX6tZcimrdEI1VY7RR3BYqy4vhjdjmm8FcvjVVxhEzkiaksS2trJ4ZFlp3ru5XravnJerbZXVF6WWngkmY9rURWJlGqidS+Lx8fGZHVzm0+m4qaRyLK7cYnnVOtf0fpL39BsVUaTE2vRFG+md+/wDrlOf0rReribcxVn1cYaQbvoeOhbSSPppnvncjefa5ODF44xw9PjNINt2d9Vd/4f8A1H53/Tdfp/kKIxE5z/rdPB9H8hGbEzn/AOyhXyntEldinrJ5KqSq3ZmOTg1FVc473sXzqZCs0pRROje2skigTKyvlc3h1YxwQwE38ZX+uL75sG0F7kpaSNFXdc9yqnjVETH61PutbNds6TpF21E+mYxEZj9954/tjVrKa7dumqd7Fz2OOa8sorbPzkSxJI6VzkciJnC9RMfY7FFUtoprnKlUuEwmETK9XZw+0+egZ4mV88L1RHyMTcz2460/T+gylzmfBXvxphlSu9lszWou95/mrhTXRNF0OvRdqmiM1Vb4xVMRHKPT9yrduXabmrzO6P6jPlrF9tM1rqmxudzkcnGN6JjPmx4zKR6dpKSibU3mtdBvY7xidS+LqXK+hD+6huVRK+hdW2x1I1k3OIrpN5XImMpjCY7DYL1Ii0kU8VsjubFXKJwXCKnWnBcjR/47Qpu366IzFOMRMVbs8490/wBf15Rc0i9FNET+85xj74NZuWn4Uty3C11S1ECJvKjk44TrX6vFg143RLpWR0MzI9Nup4EY5Xd9uIiY4rjdQ0s/I/mLOjW6qKrEYzG+MVRGf69X6fXoldyqJiv9dv8A0AA/GfWAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAtoAHtLj1YXrwxW+sSe8pEJd68MVvrEnvKRDxzSfmr7z9utt+yOwADFcAAAl0Vyr6NN2mqpI2/gouU+xeBEBe3crt1eqiZif63IqpiqMTDJzX+7ysVj616Iv4LUav2ohBpqiamqG1EL92Vi5a7CLx+s+QNLmlX7lUVV1zMxwmZncrTbopjERCTcK+rr5WyVcvOPa3dRd1E4fUhsVoorz0fEtuvEHNPYjlY5cqxV606lx+g1QH0aLp02rs3bmapn9xVMT5Z3LPqpimnER2y3ioqoLJZZYJatKisk3lXjlVcvb5kT/kajb7hWW9z3Uk3Nq9ER3eouftQig00z+UuaRXRVR+EURiMTOY/3xyi1o1NETFW/PF91q6ju3u3nP3ff5zfwnzs5zjqP3cbjWXBzFrJucViKje9RMZ9CEUHw6+76Zo9U4nfMZ4923opzE44BKoLjW0CuWkqHRb3WnBUX6l4EUFbdyu3V6qJxPOE1UxVGJjLIMvV0ZVOqUq3c65u6qq1F4eJEVMIZLR88tTqR887t+R8blcuETPV4jXQfXo/8hetXaLldU1RTOcTM8f/AD5ZXLFFVM0xGMxjg2PUlxraDUNQtJUOi3msynBUXvU7F4GDrauprJedqpnSv6kVez0J2HwBXS9Ou6TXVMzMUzMzjO6MptWabcRu3xGMhLt1yrbfzncc3Nc5je71FzjOOtPOpEB81u7XaqiuiZiY/cbpaVUxVGKozD6LPKtStSrv3VX7+9hPnZzn7SRcbnXXBrErJ+cRiqre8amM+hCGCYv3IpmmKpxPGM8e/NHopzE44P6xzmORzHK1yLlFRcKhk2agvDGbiVz1Tztaq/aqZMWC1rSb1n465p7TMFVuiv3RlIra2rrXo6qnfKrereXgnoQ+tFdbjRM3Kaqexn4PBUT6lIQEaRepr1kVz6ueZz5Jt0TT6ZjcyFVerpUxujmrJFY5MORERqKni4GPAK3b1y9OblUzP9zkpopojFMYAAZrAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAALaAB7S49WF68MVvrEnvKRCXevDFb6xJ7ykQ8c0n5q+8/brbfsjsAAxXAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAW0AD2lx6sL14YrfWJPeUiEu9eGK31iT3lIh45pPzV95+3W2/ZHYABiuAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAtoAHtLj1YXrwxW+sSe8pEJd68MVvrEnvKRDxzSfmr7z9utt+yOwADFcAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAABbQAPaXHqwvXhit9Yk95SIS714YrfWJPeUiHjmk/NX3n7dbb9kdgAGK4AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAC2gAe0uPVhevDFb6xJ7ykQA8c0n5q+8/brbfsjsAAxXAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAf/2Q==", adminToken: (env) => env.INVITE_ADMIN_TOKEN,
  mePath: "/api/me", jsonSignup: ["/api/auth/register"], cardRe: /^\/app(\/.*)?$/, cardPassthrough: true, cardPath: "/app/", inviteValid: async (env, c) => { if (!/^[a-z2-9]{24}$/.test(c)) return false; const r = await env.DB.prepare("SELECT active FROM invite_codes WHERE code=?").bind(c).first(); return !!(r && Number(r.active) === 1); },
  actionRe: /^GET \/api\/(v1\/)?search$|^POST \/api\/(saved-searches|alerts|export|investors\/export)$|^GET \/api\/(investors\/db|founders\/contacts)$/ };
export function withReferral(inner) { return wrapReferral(inner, RF_SITE_CFG); }
