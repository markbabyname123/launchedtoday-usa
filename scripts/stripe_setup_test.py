"""Create Stripe TEST products and a webhook for LaunchedToday USA. Never prints secret keys."""
import json, os, sys, urllib.parse, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KEY_PATH = "/workspace/.secrets/stripe_test_sk.txt"
WH_PATH = "/workspace/.secrets/launchedtoday_usa_test_webhook_secret.txt"
OUT = os.path.join(ROOT, "stripe_test_ids.json")
APP = "https://launchedtodayusa.com"

def key():
    k = open(KEY_PATH).read().strip()
    if not k.startswith("sk_test_"):
        sys.exit("Expected a Stripe test secret key in the secrets file.")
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
        with urllib.request.urlopen(req) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        err = e.read().decode()
        sys.exit(f"Stripe {e.code} on {method} {path}: {err[:400]}")

def main():
    ids = {}
    for plan, name, monthly, annual, desc in [
        ("plus", "LaunchedToday USA Plus", 1900, 19000,
         "Saved searches, CSV export, and daily digest preferences (email delivery stays off until enabled)."),
        ("pro", "LaunchedToday USA Pro", 3900, 39000,
         "Everything in Plus, plus full Form D details and history, public founder contact fields, and API access."),
    ]:
        prod = call("POST", "products", {
            "name": name,
            "description": desc,
            "metadata[app]": "launchedtoday-usa",
            "metadata[plan]": plan,
        }, f"ltu-prod-{plan}-v1")
        ids[f"product_{plan}"] = prod["id"]
        for interval, amount, suffix in (("month", monthly, "MONTHLY"), ("year", annual, "ANNUAL")):
            pr = call("POST", "prices", {
                "product": prod["id"],
                "currency": "usd",
                "unit_amount": amount,
                "recurring[interval]": interval,
                "metadata[app]": "launchedtoday-usa",
                "metadata[plan]": plan,
            }, f"ltu-price-{plan}-{interval}-v1")
            ids[f"STRIPE_PRICE_{plan.upper()}_{suffix}"] = pr["id"]
    wh = call("POST", "webhook_endpoints", {
        "url": APP + "/api/stripe/webhook",
        "description": "launchedtoday-usa TEST",
        "enabled_events[]": [
            "checkout.session.completed",
            "customer.subscription.created",
            "customer.subscription.updated",
            "customer.subscription.deleted",
            "invoice.payment_failed",
        ],
        "metadata[app]": "launchedtoday-usa",
    }, "ltu-wh-v1")
    ids["webhook_endpoint"] = wh["id"]
    ids["livemode"] = wh["livemode"]
    if wh.get("livemode"):
        sys.exit("Refusing to continue: webhook was created in live mode.")
    fd = os.open(WH_PATH, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    os.write(fd, wh["secret"].encode())
    os.close(fd)
    json.dump(ids, open(OUT, "w"), indent=1)
    # Print only non-secret ids
    safe = {k: v for k, v in ids.items()}
    print(json.dumps(safe, indent=1))

if __name__ == "__main__":
    main()
