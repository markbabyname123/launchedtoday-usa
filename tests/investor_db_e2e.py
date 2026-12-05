"""Live test of the paid Investor Database: gating, filters, emails, CSV export, and Stripe.
Investor plans are billed in Stripe LIVE mode, so this test never completes a live payment:
  - LIVE: it only creates Checkout Sessions (to verify price/mode), expires them, checks the webhook endpoint, and deletes the empty live customer.
  - TEST: entitlement levels are exercised with a Stripe TEST subscription delivered through the TEST webhook (the user is linked to the test customer in D1).
Keys come from /workspace/.secrets and are never printed. Deletes the test user at the end."""
import json, os, re, subprocess, sys, time, uuid, hmac, hashlib, urllib.request, urllib.error, urllib.parse
SITE = os.environ.get("LTU_SITE", "https://launchedtodayusa.com")
FULL = "/workspace/vc-directory/db2/investor_db_full.json"
IDS = json.load(open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "stripe_test_ids.json")))
fails = []; cookie = ""
def ok(name, cond, info=""):
    print(("PASS " if cond else "FAIL ") + name, ("" if cond else str(info)[:300]))
    if not cond: fails.append(name)
def req(method, path, data=None, raw=False):
    global cookie
    h = {"accept": "application/json", "origin": SITE, "user-agent": "ltu-e2e"}
    if cookie: h["cookie"] = cookie
    body = None
    if data is not None: h["content-type"] = "application/json"; body = json.dumps(data).encode()
    r = urllib.request.Request(SITE + path, data=body, method=method, headers=h)
    try:
        with urllib.request.urlopen(r, timeout=60) as res:
            sc = res.headers.get("set-cookie")
            if sc and "ltu_session=" in sc: cookie = sc.split(";", 1)[0]
            t = res.read(); ct = res.headers.get("content-type", "")
            return res.status, (json.loads(t) if "json" in ct else t.decode("utf-8", "replace")), dict(res.headers)
    except urllib.error.HTTPError as e:
        t = e.read()
        try: return e.code, json.loads(t), dict(e.headers)
        except Exception: return e.code, t.decode("utf-8", "replace"), dict(e.headers)
def stripe(method, path, params=None):
    key = open("/workspace/.secrets/stripe_test_sk.txt").read().strip()
    assert key.startswith("sk_test_"), "test key required"
    body = urllib.parse.urlencode(params or {}, doseq=True).encode() if method != "GET" else None
    url = "https://api.stripe.com/v1/" + path + ("?" + urllib.parse.urlencode(params) if method == "GET" and params else "")
    r = urllib.request.Request(url, data=body, method=method, headers={"authorization": "Bearer " + key, "stripe-version": "2024-06-20"})
    with urllib.request.urlopen(r, timeout=60) as res: return json.loads(res.read())
def stripe_live(method, path, params=None):
    key = open("/workspace/.secrets/stripe_live_sk.txt").read().strip()
    assert key.startswith(("sk_live_", "rk_live_")), "live key required"
    body = urllib.parse.urlencode(params or {}, doseq=True).encode() if method not in ("GET", "DELETE") else None
    url = "https://api.stripe.com/v1/" + path + ("?" + urllib.parse.urlencode(params, doseq=True) if method == "GET" and params else "")
    r = urllib.request.Request(url, data=body, method=method, headers={"authorization": "Bearer " + key, "stripe-version": "2024-06-20"})
    with urllib.request.urlopen(r, timeout=60) as res: return json.loads(res.read())
def d1(sql):
    cmd = f"source /workspace/seo-1201/_env.sh >/dev/null 2>&1; cd /workspace/launchedtoday-repo/worker && npx -y wrangler@4 d1 execute launchedtoday-usa --remote --command {json.dumps(sql)} -y"
    r = subprocess.run(["bash", "-c", cmd], capture_output=True, text=True, timeout=120)
    return r.returncode == 0
LIVE_IDS = json.load(open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "stripe_live_ids.json")))
def wait_level(want, secs=90):
    for _ in range(secs // 3):
        st, a, _ = req("GET", "/api/investors/access")
        if a.get("level") == want: return a
        time.sleep(3)
    return a

full = json.load(open(FULL))["items"]
all_emails = [e for r in full for e in r["em"]]
sample = all_emails[::max(1, len(all_emails) // 200)]
# 1) public pages carry no emails
for path in ["/investors/data.json", "/investors/", "/investor-database/", "/assets/investors.js", "/assets/investor-db.js"]:
    st, body, _ = req("GET", path)
    body = body if isinstance(body, str) else json.dumps(body)
    leaked = [e for e in sample if e in body]
    ok(f"public {path} has no gated emails", st == 200 and not leaked, leaked[:3])
# 2) logged out
cookie = ""
st, d, _ = req("GET", "/api/investors/db"); ok("logged-out db -> 401", st == 401, st)
st, d, _ = req("POST", "/api/investors/export", {"ids": []}); ok("logged-out export -> 401", st == 401, st)
# 3) free account
email = f"ltu-invdb-{uuid.uuid4().hex[:10]}@example.com"; pw = "test-password-e2e-12"
st, d, _ = req("POST", "/api/auth/register", {"email": email, "password": pw, "accept_terms": True}); ok("register", st == 201, d)
st, a, _ = req("GET", "/api/investors/access"); ok("free user level 0 (14-day site trial does not unlock it)", a.get("signed_in") and a.get("level") == 0, a)
st, d, _ = req("GET", "/api/investors/db"); ok("free user db -> 402", st == 402 and "items" not in (d if isinstance(d, dict) else {}), st)
st, d, _ = req("POST", "/api/investors/export", {"ids": []}); ok("free user export -> 402", st == 402, st)
# 4a) Stripe LIVE: checkout sessions are created in live mode with the right price, then expired (no payment is ever made)
live_cust = None
for plan, cents, pid in (("inv_search", 1900, LIVE_IDS["STRIPE_PRICE_INV_SEARCH_MONTHLY_LIVE"]), ("inv_contacts", 4900, LIVE_IDS["STRIPE_PRICE_INV_CONTACTS_MONTHLY_LIVE"])):
    st, d, _ = req("POST", "/api/billing/checkout", {"plan": plan, "interval": "month"})
    url = d.get("url", "") if isinstance(d, dict) else ""
    ok(f"LIVE checkout session for {plan} loads on checkout.stripe.com", st == 200 and url.startswith("https://checkout.stripe.com/") and "/pay/cs_live_" in url, (st, url[:60]))
    m = re.search(r"(cs_live_[A-Za-z0-9]+)", url)
    if not m: continue
    sid = m.group(1)
    cs = stripe_live("GET", f"checkout/sessions/{sid}", {"expand[]": "line_items"})
    li = cs["line_items"]["data"][0]
    ok(f"LIVE session {plan}: livemode, subscription, ${cents/100:.0f}/month, correct live price", cs["livemode"] is True and cs["mode"] == "subscription" and cs["amount_total"] == cents and cs["currency"] == "usd" and li["price"]["id"] == pid and li["price"]["recurring"]["interval"] == "month", (cs["livemode"], cs["amount_total"], li["price"]["id"]))
    try:
        hp = urllib.request.urlopen(urllib.request.Request(url, headers={"user-agent": "Mozilla/5.0 ltu-e2e"}), timeout=60)
        ok(f"LIVE hosted checkout page for {plan} returns HTTP 200", hp.status == 200)
    except Exception as e:
        ok(f"LIVE hosted checkout page for {plan} returns HTTP 200", False, repr(e))
    live_cust = cs["customer"]
    ex = stripe_live("POST", f"checkout/sessions/{sid}/expire")
    ok(f"LIVE session {plan} expired without payment", ex["status"] == "expired" and not ex.get("payment_intent"), ex["status"])
st, d, _ = req("POST", "/api/billing/portal", {"scope": "investors"})
ok("LIVE billing portal session opens (Manage billing)", st == 200 and d.get("url", "").startswith("https://billing.stripe.com/"), (st, str(d)[:120]))
st, d, _ = req("POST", "/api/billing/checkout", {"plan": "inv_nonexistent"}); ok("unknown plan rejected", st == 400, st)
# 4b) live webhook endpoint
wh = stripe_live("GET", f"webhook_endpoints/{LIVE_IDS['webhook_endpoint_live']}")
ok("LIVE webhook endpoint enabled with the right URL and events", wh["status"] == "enabled" and wh["livemode"] and wh["url"] == SITE + "/api/billing/webhook" and set(wh["enabled_events"]) == {"checkout.session.completed", "customer.subscription.created", "customer.subscription.updated", "customer.subscription.deleted"}, (wh["status"], wh["url"]))
st, d, _ = req("POST", "/api/billing/webhook", {}); ok("live webhook rejects unsigned requests", st == 400, st)
whs = open("/workspace/.secrets/launchedtoday_usa_live_webhook_secret.txt").read().strip()
def signed(ev):
    payload = json.dumps(ev); t = str(int(time.time()))
    sig = hmac.new(whs.encode(), f"{t}.{payload}".encode(), hashlib.sha256).hexdigest()
    r = urllib.request.Request(SITE + "/api/billing/webhook", data=payload.encode(), method="POST", headers={"content-type": "application/json", "stripe-signature": f"t={t},v1={sig}", "user-agent": "ltu-e2e"})
    try:
        with urllib.request.urlopen(r, timeout=60) as res: return res.status
    except urllib.error.HTTPError as e: return e.code
ev = {"id": "evt_ltu_e2e_" + uuid.uuid4().hex[:12], "type": "customer.subscription.updated", "livemode": True,
      "data": {"object": {"id": "sub_ltu_e2e_none", "customer": "cus_ltu_e2e_none", "status": "active", "items": {"data": [{"price": {"id": LIVE_IDS["STRIPE_PRICE_INV_CONTACTS_MONTHLY_LIVE"]}}]}}}}
ok("live webhook accepts a correctly signed live event (unknown customer is ignored, no access granted)", signed(ev) == 200)
ev2 = dict(ev, id="evt_ltu_e2e_" + uuid.uuid4().hex[:12], livemode=False)
ok("live webhook rejects a signed TEST-mode event", signed(ev2) == 400)
st, a, _ = req("GET", "/api/investors/access"); ok("signed live event for a stranger did not unlock this account", a.get("level") == 0, a)
# 4c) entitlement levels via a Stripe TEST subscription (TEST webhook). The user is linked to a TEST customer in D1.
tcust = stripe("POST", "customers", {"email": email, "metadata[app]": "launchedtoday-usa-e2e"})
ok("stripe customer is test mode", tcust["livemode"] is False)
ok("linked test customer in D1", d1(f"UPDATE users SET stripe_customer_id='{tcust['id']}' WHERE email='{email}'"))
cust = tcust
pm = stripe("POST", "payment_methods/pm_card_visa/attach", {"customer": cust["id"]})
sub = stripe("POST", "subscriptions", {"customer": cust["id"], "items[0][price]": IDS["STRIPE_PRICE_INV_CONTACTS_MONTHLY"], "default_payment_method": pm["id"]})
ok("test subscription active", sub["status"] == "active" and sub["livemode"] is False, sub["status"])
a = wait_level(2); ok("webhook unlocks Contacts (level 2)", a.get("level") == 2, a)
st, d, h = req("GET", "/api/investors/db")
items = d.get("items", []) if isinstance(d, dict) else []
n_em = sum(1 for r in items if r.get("em"))
ok("paid db returns rows with emails", st == 200 and len(items) == len(full) and n_em == sum(1 for r in full if r["em"]), (st, len(items), n_em))
ok("db response is private/no-store", "no-store" in h.get("Cache-Control", h.get("cache-control", "")))
pick = [r["id"] for r in items if r.get("em")][:25]
st, csv, h = req("POST", "/api/investors/export", {"ids": pick})
lines = csv.strip().split("\n") if isinstance(csv, str) else []
ok("CSV export works (header + 25 rows, emails present)", st == 200 and len(lines) == 26 and "Email" in lines[0] and "@" in lines[1], (st, len(lines)))
# 5) browser test on the paid page
try:
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])
        ctx = b.new_context(accept_downloads=True)
        k, v = cookie.split("=", 1)
        ctx.add_cookies([{"name": k, "value": v, "domain": "launchedtodayusa.com", "path": "/", "secure": True, "httpOnly": True}])
        pg = ctx.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(SITE + "/investor-database/"); pg.wait_for_selector("#inv-list li", timeout=30000)
        def cnt(): return int(re.match(r"(\d+)", pg.inner_text("#inv-count")).group(1))
        base = cnt(); ok("paid page renders all rows", base == len(full), base)
        first = pg.locator("#inv-list li").first.inner_text()
        ok("default order puts angels / pre-seed first", "Angel" in first or "Pre-seed" in first, first[:120])
        pg.click("[data-seg=angels]"); n1 = cnt(); ok("Individual angels segment filters", 0 < n1 < base, n1); pg.click("[data-seg=angels]")
        pg.click("[data-seg=preseed]"); n2 = cnt(); ok("Pre-seed segment filters", 0 < n2 < base, n2); pg.click("#f-reset")
        pg.select_option("#f-st", "NY"); n3 = cnt(); ok("state filter updates results instantly", 0 < n3 < base, n3)
        pg.check("#f-em"); n4 = cnt(); ok("Has email + state combine", 0 < n4 <= n3, n4)
        ok("mailto links visible for paid user", pg.locator("#inv-list a[href^='mailto:']").count() > 0)
        with pg.expect_download() as dl: pg.click("#inv-export")
        path = dl.value.path(); rows = open(path, encoding="utf-8").read().strip().split("\n")
        ok("CSV download from page matches filtered count", len(rows) - 1 == n4, (len(rows) - 1, n4))
        ok("no JS errors on paid page", not errs, errs)
        pg2 = b.new_page(); pg2.goto(SITE + "/investor-database/"); pg2.wait_for_selector("#inv-gate-msg:has-text('Sign in')", timeout=20000)
        ok("logged-out browser sees sign-in gate, no list", pg2.locator("#inv-list li").count() == 0 and not pg2.is_visible("#inv-app"))
        b.close()
except Exception as e:
    ok("browser test ran", False, repr(e))
# 6) downgrade to Search: emails hidden, export blocked
si = sub["items"]["data"][0]["id"]
stripe("POST", f"subscriptions/{sub['id']}", {"items[0][id]": si, "items[0][price]": IDS["STRIPE_PRICE_INV_SEARCH_MONTHLY"], "proration_behavior": "none"})
a = wait_level(1); ok("Search plan = level 1", a.get("level") == 1, a)
st, d, _ = req("GET", "/api/investors/db")
items = d.get("items", []) if isinstance(d, dict) else []
ok("Search plan: no emails/phones in payload, has_em flags present", st == 200 and items and not any("em" in r or "ph" in r for r in items) and any(r.get("has_em") for r in items), st)
st, d, _ = req("POST", "/api/investors/export", {"ids": []}); ok("Search plan export -> 402", st == 402, st)
# cleanup
stripe("DELETE", f"subscriptions/{sub['id']}")
a = wait_level(0); ok("cancel removes access", a.get("level") == 0, a)
st, d, _ = req("DELETE", "/api/account", {"password": pw}); ok("test account deleted", st == 200, d)
if live_cust:
    dl = stripe_live("DELETE", f"customers/{live_cust}"); ok("empty LIVE customer removed", dl.get("deleted") is True, dl)
try: stripe("DELETE", f"customers/{cust['id']}")
except Exception: pass
print("FAILED:", fails) if fails else print("ALL PASSED")
sys.exit(1 if fails else 0)
