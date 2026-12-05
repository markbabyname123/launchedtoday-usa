"""Create LIVE Stripe products, prices, and webhook for LaunchedToday USA investor plans only.
Never prints secret keys or webhook signing secrets. Does not create Form D / Plus / Pro live objects.
Does not charge a card.
"""
import json, os, re, sys, urllib.parse, urllib.request, urllib.error

if os.environ.get("I_UNDERSTAND_THIS_IS_LIVE") != "yes":
    sys.stderr.write("Refusing to run. Set I_UNDERSTAND_THIS_IS_LIVE=yes after live charges are approved.\n")
    sys.exit(2)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KEY_PATH = os.environ.get("STRIPE_LIVE_KEY_FILE", "/workspace/.secrets/stripe_live_sk.txt")
WH_PATH = "/workspace/.secrets/launchedtoday_usa_live_webhook_secret.txt"
OUT = os.path.join(ROOT, "stripe_live_ids.json")
APP = "https://launchedtodayusa.com"
WH_URL = APP + "/api/billing/webhook"

def redact(s):
    return re.sub(r'(sk|rk|pk|whsec)_(live|test)_[A-Za-z0-9]+', r'\1_\2_[redacted]', str(s))

def key():
    k = open(KEY_PATH).read().strip()
    if not k.startswith(("sk_live_", "rk_live_")):
        sys.exit("Expected a Stripe live secret key in the secrets file.")
    return k

def call(method, path, data=None, idem=None):
    body = urllib.parse.urlencode(data, doseq=True).encode() if data is not None else None
    req = urllib.request.Request(f"https://api.stripe.com/v1/{path}", data=body, method=method)
    req.add_header("Authorization", "Bearer " + key())
    req.add_header("Stripe-Version", "2024-06-20")
    if idem:
        req.add_header("Idempotency-Key", idem)
    if body is not None:
        req.add_header("Content-Type", "application/x-www-form-urlencoded")
    try:
        with urllib.request.urlopen(req, timeout=45) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        raw = e.read().decode()
        try:
            msg = json.loads(raw).get("error", {}).get("message", raw)
        except Exception:
            msg = raw[:200]
        sys.exit(f"Stripe {e.code} on {method} {path}: {redact(msg)}")

def main():
    acct = call("GET", "account")
    if acct.get("charges_enabled") is False:
        sys.exit("Stripe reports charges_enabled is false. Stop.")
    # Confirm default payout bank is Chase 7610; do not change bank settings.
    ext = call("GET", f"accounts/{acct['id']}/external_accounts?object=bank_account&limit=10")
    banks = [b for b in (ext.get("data") or []) if b.get("object") == "bank_account"]
    default = [b for b in banks if b.get("default_for_currency") and b.get("currency") == "usd"]
    last4 = default[0]["last4"] if default else ""
    bank = (default[0].get("bank_name") or "") if default else ""
    if last4 != "7610":
        sys.exit(f"Refusing to go live: default USD payout last4 is {last4 or 'unknown'}, expected 7610.")
    print("payout_bank_ok", bank, "ending", last4, "default_usd=true")

    if os.path.exists(OUT):
        ids = json.load(open(OUT))
    else:
        ids = {}

    TIERS = [
        ("inv_search", "LaunchedToday USA Investor Database: Search", 1900,
         "Full US investor database with advanced search and filters. Emails stay hidden."),
        ("inv_contacts", "LaunchedToday USA Investor Database: Contacts", 4900,
         "Everything in Search, plus published investor emails, phones, and CSV export."),
    ]
    for plan, name, amount, desc in TIERS:
        if ids.get(f"product_{plan}_live") and ids.get(f"STRIPE_PRICE_{plan.upper()}_MONTHLY_LIVE"):
            # still verify they are live
            pr = call("GET", "prices/" + ids[f"STRIPE_PRICE_{plan.upper()}_MONTHLY_LIVE"])
            if not pr.get("livemode") or pr.get("unit_amount") != amount:
                sys.exit(f"Existing live price for {plan} is not valid.")
            print("reuse", plan, ids[f"STRIPE_PRICE_{plan.upper()}_MONTHLY_LIVE"], amount)
            continue
        prod = call("POST", "products", {
            "name": name, "description": desc,
            "metadata[app]": "launchedtoday-usa", "metadata[plan]": plan, "metadata[mode]": "live",
        }, f"ltu-live-prod-{plan}-v1")
        if not prod.get("livemode"):
            sys.exit("Refusing: product was not created in live mode.")
        pr = call("POST", "prices", {
            "product": prod["id"], "currency": "usd", "unit_amount": amount,
            "recurring[interval]": "month",
            "metadata[app]": "launchedtoday-usa", "metadata[plan]": plan, "metadata[mode]": "live",
        }, f"ltu-live-price-{plan}-month-v1")
        if not pr.get("livemode"):
            sys.exit("Refusing: price was not created in live mode.")
        ids[f"product_{plan}_live"] = prod["id"]
        ids[f"STRIPE_PRICE_{plan.upper()}_MONTHLY_LIVE"] = pr["id"]
        print("created", plan, pr["id"], amount)

    # Webhook: reuse if the same live URL already exists; secret is only returned on create.
    existing = None
    if ids.get("webhook_endpoint_live"):
        try:
            existing = call("GET", "webhook_endpoints/" + ids["webhook_endpoint_live"])
        except SystemExit:
            existing = None
    if not existing or existing.get("url") != WH_URL or existing.get("status") != "enabled":
        # look up by URL
        listed = call("GET", "webhook_endpoints?limit=100")
        for w in listed.get("data") or []:
            if w.get("url") == WH_URL and w.get("livemode") and w.get("status") == "enabled":
                existing = w
                break
    if existing and existing.get("url") == WH_URL and existing.get("status") == "enabled":
        ids["webhook_endpoint_live"] = existing["id"]
        if not (os.path.exists(WH_PATH) and os.path.getsize(WH_PATH) > 10):
            sys.exit("Live webhook already exists but the signing secret file is missing. Do not recreate automatically; rotate in the Dashboard if needed.")
        print("reuse webhook", existing["id"], "enabled")
    else:
        wh = call("POST", "webhook_endpoints", {
            "url": WH_URL,
            "description": "launchedtoday-usa investor plans LIVE",
            "enabled_events[]": [
                "checkout.session.completed",
                "customer.subscription.created",
                "customer.subscription.updated",
                "customer.subscription.deleted",
            ],
            "metadata[app]": "launchedtoday-usa",
            "metadata[mode]": "live",
        }, "ltu-live-wh-inv-v1")
        if not wh.get("livemode"):
            sys.exit("Refusing: webhook was not created in live mode.")
        if not wh.get("secret") or not str(wh["secret"]).startswith("whsec_"):
            sys.exit("Webhook created but no signing secret was returned.")
        fd = os.open(WH_PATH, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        os.write(fd, wh["secret"].encode())
        os.close(fd)
        ids["webhook_endpoint_live"] = wh["id"]
        print("created webhook", wh["id"], "status", wh.get("status"))

    ids["livemode"] = True
    ids["webhook_url"] = WH_URL
    json.dump(ids, open(OUT, "w"), indent=1)
    safe = {k: v for k, v in ids.items()}
    print(json.dumps(safe, indent=1))

if __name__ == "__main__":
    main()
