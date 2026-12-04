"""End-to-end checks for the LaunchedToday USA accounts API. Deletes the test user at the end."""
import json, os, sys, time, uuid, urllib.error, urllib.request

API = os.environ.get("LTU_API", "https://launchedtoday-usa-api.daniel-c52.workers.dev")
ORIGIN = os.environ.get("LTU_ORIGIN", "https://launchedtodayusa.com")
SITE = os.environ.get("LTU_SITE", "https://launchedtodayusa.com")
errors = []
cookie = ""

def req(method, path, data=None, headers=None, raw=False, origin=ORIGIN, base=API):
    global cookie
    h = {"accept": "application/json", "user-agent": "curl/8.14.1"}
    if origin:
        h["origin"] = origin
    if cookie:
        h["cookie"] = cookie
    if data is not None and not raw:
        h["content-type"] = "application/json"
        body = json.dumps(data).encode()
    elif raw:
        body = data
    else:
        body = None
    if headers:
        h.update(headers)
    r = urllib.request.Request(base + path, data=body, method=method, headers=h)
    try:
        with urllib.request.urlopen(r, timeout=30) as res:
            setc = res.headers.get("set-cookie")
            if setc and "ltu_session=" in setc:
                cookie = setc.split(";", 1)[0]
            text = res.read()
            ctype = res.headers.get("content-type", "")
            return res.status, json.loads(text) if "json" in ctype and text else text, dict(res.headers)
    except urllib.error.HTTPError as e:
        text = e.read()
        try:
            payload = json.loads(text)
        except Exception:
            payload = {"error": text.decode("utf-8", "replace")[:300]}
        return e.code, payload, dict(e.headers)

def ok(name, cond, detail=""):
    if cond:
        print("PASS", name)
    else:
        print("FAIL", name, detail)
        errors.append(f"{name}: {detail}")

def main():
    st, d, _ = req("GET", "/api/health", origin=None)
    ok("health", st == 200 and d.get("ok") and d.get("stripe_mode") == "test" and d.get("email_sending") is False, d)
    st, d, _ = req("GET", "/api/plans", origin=None)
    ok("plans", st == 200 and d.get("trial_days") == 14 and d["plans"]["plus"]["monthly"] == 19 and d["plans"]["pro"]["monthly"] == 39, d)

    st, d, _ = req("POST", "/api/auth/register", {"email": "x", "password": "short", "accept_terms": True})
    ok("register validation", st == 400, d)

    email = f"ltu-e2e-{uuid.uuid4().hex[:10]}@example.com"
    password = "test-password-e2e-12"
    st, d, _ = req("POST", "/api/auth/register", {"email": email, "password": password, "accept_terms": True})
    ok("register", st == 201 and d.get("ok") and d.get("email_sending") is False and cookie.startswith("ltu_session="), d)
    trial = d.get("trial_ends_at")

    st, d, _ = req("GET", "/api/me")
    ok("me trial is pro", st == 200 and d.get("access", {}).get("plan") == "pro" and d.get("access", {}).get("trial") is True, d)

    st, d, _ = req("POST", "/api/saved-searches", {"name": "NY filings", "query": "health", "state": "NY", "kind": "raise"})
    ok("save search on trial", st == 201 and d.get("item", {}).get("name") == "NY filings", d)
    sid = d.get("item", {}).get("id")

    st, d, _ = req("GET", "/api/saved-searches")
    ok("list saved searches", st == 200 and any(x.get("id") == sid for x in d.get("items") or []), d)

    st, d, _ = req("POST", "/api/alerts", {"industries": "health care", "states": "NY,CA", "keywords": "ai", "frequency": "daily", "enabled": 1})
    ok("save alert prefs", st == 200 and d.get("ok") and d.get("email_sending") is False, d)

    st, d, _ = req("POST", "/api/api-keys", {})
    ok("create api key on trial", st == 201 and (d.get("key") or "").startswith("ltu_"), "key omitted")
    api_key = d.get("key")

    if api_key:
        st, d, _ = req("GET", "/api/v1/search?q=a&kind=raise", origin=None, headers={"authorization": "Bearer " + api_key})
        ok("v1 search with key", st == 200 and "results" in d, {"status": st, "total": d.get("total") if isinstance(d, dict) else None})

    # Checkout in TEST mode should return a Stripe checkout URL (or a clear error if Stripe rejects the test customer)
    st, d, _ = req("POST", "/api/billing/checkout", {"plan": "plus", "interval": "month"})
    ok("test checkout session", st == 200 and isinstance(d.get("url"), str) and "stripe.com" in d.get("url", ""), d if st != 200 else {"url_host": "stripe.com"})

    # CSRF: missing origin is rejected
    st, d, _ = req("POST", "/api/saved-searches", {"name": "x"}, origin="")
    ok("csrf rejects empty origin", st == 403, d)

    # Delete the test user
    st, d, _ = req("POST", "/api/account", {"password": password})  # wrong method should 404 or similar
    st, d, _ = req("DELETE", "/api/account", {"password": password})
    ok("delete test user", st == 200 and d.get("deleted"), d)

    st, d, _ = req("GET", "/api/me")
    ok("session gone after delete", st == 401, d)

    # Public site checks when the new Pages deploy is live
    if os.environ.get("LTU_CHECK_SITE") == "1":
        for path, needle in [
            ("/", "Form D filings (Just Raised)"),
            ("/raises/", "New Form D filings (Just Raised)"),
            ("/founders/", "Startup Founders Directory"),
            ("/pricing/", "$19"),
            ("/sitemap.xml", "/founders/"),
        ]:
            try:
                r = urllib.request.Request(SITE + path, headers={"user-agent": "curl/8.14.1"})
                with urllib.request.urlopen(r, timeout=30) as res:
                    html = res.read().decode("utf-8", "replace")
                    ok("site " + path, res.status == 200 and needle in html, "missing " + needle)
            except Exception as e:
                ok("site " + path, False, str(e))

    if errors:
        print("FAILED", len(errors))
        for e in errors:
            print(" -", e)
        sys.exit(1)
    print("All e2e checks passed. Test user deleted.")

if __name__ == "__main__":
    main()
