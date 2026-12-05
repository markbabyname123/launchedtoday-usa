"""Create Stripe TEST products/prices for the Investor Database tiers. Never prints secret keys.
Prices are PLACEHOLDERS for testing; Daniel approves final pricing before any live mode."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from stripe_setup_test import call, OUT

TIERS = [
    ("inv_search", "LaunchedToday USA Investor Database: Search (TEST placeholder)", 1900,
     "Full investor database with advanced search and filters. Emails stay hidden."),
    ("inv_contacts", "LaunchedToday USA Investor Database: Contacts (TEST placeholder)", 4900,
     "Everything in Search, plus published investor emails, phones, and CSV export."),
]

def main():
    ids = json.load(open(OUT))
    for plan, name, amount, desc in TIERS:
        prod = call("POST", "products", {"name": name, "description": desc, "metadata[app]": "launchedtoday-usa", "metadata[plan]": plan}, f"ltu-prod-{plan}-v1")
        if prod.get("livemode"):
            sys.exit("Refusing: live mode object.")
        pr = call("POST", "prices", {"product": prod["id"], "currency": "usd", "unit_amount": amount, "recurring[interval]": "month",
                                      "metadata[app]": "launchedtoday-usa", "metadata[plan]": plan}, f"ltu-price-{plan}-month-v1")
        ids[f"product_{plan}"] = prod["id"]
        ids[f"STRIPE_PRICE_{plan.upper()}_MONTHLY"] = pr["id"]
    json.dump(ids, open(OUT, "w"), indent=1)
    print(json.dumps({k: v for k, v in ids.items() if k.startswith(("product_inv", "STRIPE_PRICE_INV"))}, indent=1))

if __name__ == "__main__":
    main()
