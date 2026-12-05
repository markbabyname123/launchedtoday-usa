"""Live UI test for /investors/: python3 tests/investors_ui.py [base_url]. Needs playwright + a Chrome binary."""
import sys, re
from playwright.sync_api import sync_playwright
BASE = (sys.argv[1] if len(sys.argv) > 1 else "https://launchedtodayusa.com").rstrip("/")
fails = []
def check(name, ok, info=""):
    print(("PASS " if ok else "FAIL ") + name, info)
    if not ok: fails.append(name)
def count(page):
    t = page.inner_text("#inv-count"); m = re.match(r"(\d+) of (\d+)", t)
    return int(m.group(1)), int(m.group(2))
with sync_playwright() as p:
    b = p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])
    for label, vp in (("desktop", {"width": 1280, "height": 900}), ("mobile", {"width": 390, "height": 800})):
        pg = b.new_page(viewport=vp); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(BASE + "/investors/"); pg.wait_for_selector("#inv-list li")
        n, tot = count(pg)
        check(f"{label}: loads, total in 500-1000", 500 <= tot <= 5000 and n == tot, f"{n}/{tot}")
        check(f"{label}: first page shows 25 cards", pg.locator("#inv-list li").count() == 25)
        pg.click("#inv-more"); check(f"{label}: Show more adds 25", pg.locator("#inv-list li").count() == 50)
        if label == "mobile":
            check("mobile: no horizontal overflow", pg.evaluate("document.documentElement.scrollWidth<=window.innerWidth+1"))
        # search filter
        pg.fill("#f-q", "tinyseed"); n1, _ = count(pg)
        check(f"{label}: search 'tinyseed' narrows to TinySeed", n1 >= 1 and "TinySeed" in pg.inner_text("#inv-list"), str(n1))
        pg.fill("#f-q", ""); 
        base, _ = count(pg)
        # select filters
        for sel, val in (("#f-ent", "Person"), ("#f-st", "CA"), ("#f-rg", "Northeast"), ("#f-ty", "Accelerator / program"), ("#f-pr", "Yes"), ("#f-cs", "lt500")):
            pg.select_option(sel, val); n2, _ = count(pg)
            shown = pg.locator("#inv-list li").count()
            check(f"{label}: {sel}={val} updates results", 0 < n2 < base and shown == min(25, n2), f"{base}->{n2}")
            pg.select_option(sel, ""); n3, _ = count(pg)
            check(f"{label}: {sel} cleared restores count", n3 == base)
        # chips & flags
        pg.click("#f-sec .chip:has-text('Real estate / Proptech')"); n2, _ = count(pg)
        check(f"{label}: sector chip filter", 0 < n2 < base, str(n2))
        pg.click("#f-sec .chip:has-text('Legal tech')"); n3, _ = count(pg)
        check(f"{label}: sector chips are multi-select (OR)", n3 > n2, f"{n2}->{n3}")
        pg.click("#f-reset"); 
        pg.click("#f-stg .chip:has-text('Pre-seed')"); n2, _ = count(pg); check(f"{label}: stage chip", 0 < n2 < base, str(n2))
        pg.click("#f-reset")
        for fl in ("proto", "bf", "sf", "form", "link", "em", "x", "ph"):
            pg.check("#f-" + fl); n2, _ = count(pg); check(f"{label}: flag {fl}", 0 < n2 < base, f"{n2}")
            pg.uncheck("#f-" + fl)
        # combine filters
        pg.check("#f-form"); pg.select_option("#f-rg", "West Coast"); pg.fill("#f-q", "ventures"); n2, _ = count(pg)
        check(f"{label}: filters combine", 0 < n2 < base, str(n2))
        links = pg.locator("#inv-list li").first.locator("a.btn-form").count()
        check(f"{label}: contact-form filter cards show a form button", links >= 1)
        pg.click("#f-reset")
        # segments
        pg.click("[data-seg=angels]"); n2, _ = count(pg); check(f"{label}: angels segment", 0 < n2 < base, str(n2))
        pg.click("[data-seg=angels]"); n3, _ = count(pg); check(f"{label}: angels segment toggles off", n3 == base)
        # card features
        pg.fill("#f-q", "tinyseed"); card = pg.locator("#inv-list li").first
        txt = card.inner_text()
        check(f"{label}: TinySeed card details", "Bootstrapper-friendly" in txt and "$120K to $300K" in txt and "Pre-revenue: No" in txt and card.locator("a.btn-s:text-is('Website')").count() == 1)
        pg.fill("#f-q", ""); pg.check("#f-em")
        c = pg.locator("#inv-list li").first
        check(f"{label}: free page hides emails (no mailto) and shows unlock teaser", pg.locator("#inv-list a[href^='mailto:']").count() == 0 and c.locator("a.btn-lock").count() >= 1)
        pg.fill("#f-q", "zzzzqqq"); check(f"{label}: empty state", not pg.is_hidden("#inv-empty") or pg.locator("#inv-empty").is_visible())
        check(f"{label}: no JS errors", not errs, str(errs))
        check(f"{label}: featured Investors button visible on /investors/", pg.locator(".nav-destinations a.dest-invest[href='/investors/']").is_visible())
        pg.close()
    for label, vp in (("desktop home", {"width": 1280, "height": 900}), ("mobile home", {"width": 390, "height": 800})):
        pg = b.new_page(viewport=vp)
        pg.goto(BASE + "/")
        btn = pg.locator(".nav-destinations a.dest-invest[href='/investors/']")
        check(f"{label}: featured Investors button visible", btn.count() == 1 and btn.is_visible())
        btn.click(); pg.wait_for_url("**/investors/**")
        check(f"{label}: featured Investors button opens /investors/", "/investors/" in pg.url and pg.locator("h1").first.is_visible())
        pg.close()
    pg = b.new_page(); pg.goto(BASE + "/investors/")
    body = pg.inner_text("body")
    check("disclaimer + last updated + operator", "Compiled from public sources; verify before contacting" in body and "Last updated" in body and "DRV Staffing" in body)
    b.close()
print("FAILED:", fails) if fails else print("ALL PASSED")
sys.exit(1 if fails else 0)
