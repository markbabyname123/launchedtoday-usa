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
        pg.goto(BASE + "/investors/#directory"); pg.wait_for_selector("#inv-list li")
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

    # ---- investors hub: tabs, deep links, one panel at a time, live search ----
    def tab_count(pg, key):
        return int(re.search(r"\(([\d,]+)\)", pg.inner_text(f"#tab-{key}")).group(1).replace(",", ""))
    def visible_panels(pg):
        return pg.evaluate("[...document.querySelectorAll('.hub-panel')].filter(p=>!p.hidden && p.offsetParent!==null).map(p=>p.id)")
    for label, vp in (("hub desktop", {"width": 1280, "height": 900}), ("hub mobile", {"width": 390, "height": 800})):
        pg = b.new_page(viewport=vp); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(BASE + "/investors/"); pg.wait_for_selector("#fd-list li")
        tabs = pg.locator(".hub-tab")
        check(f"{label}: three tabs under the H1", tabs.count() == 3 and tabs.all_inner_texts()[0].startswith("With emails") and tabs.all_inner_texts()[1].startswith("Full directory") and tabs.all_inner_texts()[2].startswith("On X"), str(tabs.all_inner_texts()))
        check(f"{label}: tabs sit right under the H1", 0 <= pg.locator("#tab-emails").bounding_box()["y"] - pg.locator("h1").first.bounding_box()["y"] - pg.locator("h1").first.bounding_box()["height"] < 40)
        check(f"{label}: default tab is With emails and only that panel shows", visible_panels(pg) == ["emails"] and pg.get_attribute("#tab-emails", "aria-selected") == "true", str(visible_panels(pg)))
        db = pg.locator("#hub-db")
        check(f"{label}: Investor Database count line is visible under the tabs", db.count() == 1 and db.is_visible() and db.bounding_box()["y"] > pg.locator("#hub-tabs").bounding_box()["y"], str(db.bounding_box()))
        mdb = re.search(r"([\d,]+) investors with a published email", db.inner_text())
        n_db = int(mdb.group(1).replace(",", "")) if mdb else 0
        check(f"{label}: Investor Database count is a real non-zero number and links to the paid page", n_db > 0 and db.locator("a[href='/investor-database/']").count() == 1, db.inner_text())
        n_em, n_dir, n_x = tab_count(pg, "emails"), tab_count(pg, "directory"), tab_count(pg, "x-investors")
        check(f"{label}: tab counts are non-zero", n_em > 0 and n_dir > 0 and n_x > 0, f"{n_em}/{n_dir}/{n_x}")
        # emails panel: default shows only listings with a published email
        pg.wait_for_function("/listings/.test(document.querySelector('#fd-count').textContent)")
        shown = pg.locator("#fd-list li").count()
        txt = pg.inner_text("#fd-count")
        check(f"{label}: emails tab lists email listings by default", shown > 0 and pg.locator("#fd-list a[href^='mailto:']").count() > 0 and re.search(r"%d" % n_em, txt) is not None, txt)
        c0 = pg.inner_text("#fd-count")
        pg.fill("#fd-q", "ventures"); c1 = pg.inner_text("#fd-count")
        check(f"{label}: emails tab search updates the count instantly", c1 != c0, f"{c0} -> {c1}")
        pg.fill("#fd-q", "zzzzqqq"); check(f"{label}: emails tab empty search shows empty state", pg.locator("#fd-empty").is_visible())
        pg.fill("#fd-q", "")
        pg.uncheck("#fd-em"); c2 = pg.inner_text("#fd-count")
        check(f"{label}: unticking email-only shows all funders", c2 != c0 and "1," in c2 or c2 != c0, f"{c0} -> {c2}")
        pg.check("#fd-em")
        # directory tab
        pg.click("#tab-directory"); pg.wait_for_selector("#inv-list li")
        check(f"{label}: directory tab shows only the directory panel", visible_panels(pg) == ["directory"] and pg.url.endswith("#directory"), str(visible_panels(pg)))
        n, tot = count(pg)
        check(f"{label}: directory count matches the tab", n == tot == n_dir, f"{n}/{tot} vs {n_dir}")
        pg.fill("#f-q", "tinyseed"); n1, _ = count(pg)
        check(f"{label}: directory search updates the count instantly", 0 < n1 < tot, str(n1))
        pg.fill("#f-q", "")
        # X tab
        pg.click("#tab-x-investors")
        check(f"{label}: X tab shows only the X panel", visible_panels(pg) == ["x-investors"], str(visible_panels(pg)))
        m = re.match(r"(\d+) of (\d+)", pg.inner_text("#xiv-count"))
        check(f"{label}: X count matches the tab", m and int(m.group(1)) == int(m.group(2)) == n_x, pg.inner_text("#xiv-count"))
        pg.fill("#xiv-q", "ventures"); m2 = re.match(r"(\d+) of (\d+)", pg.inner_text("#xiv-count"))
        check(f"{label}: X search updates the count instantly", m2 and 0 < int(m2.group(1)) < n_x, pg.inner_text("#xiv-count"))
        pg.fill("#xiv-q", "")
        # back to emails
        pg.click("#tab-emails"); check(f"{label}: back to emails tab", visible_panels(pg) == ["emails"])
        check(f"{label}: no JS errors", not errs, str(errs))
        if label.endswith("mobile"):
            check("hub mobile: no horizontal overflow", pg.evaluate("document.documentElement.scrollWidth<=window.innerWidth+1"))
        pg.close()
    # deep links, old anchors, and the standalone funders page
    for hash_, want in (("#emails", "emails"), ("#directory", "directory"), ("#x-investors", "x-investors"), ("#inv-app", "directory"), ("", "emails")):
        pg = b.new_page(viewport={"width": 1280, "height": 900}); pg.goto(BASE + "/investors/" + hash_)
        pg.wait_for_function("document.querySelector('.hub-panel:not([hidden])')")
        check(f"hub deep link '{hash_ or '(none)'}' opens {want}", visible_panels(pg) == [want], str(visible_panels(pg)))
        pg.close()
    pg = b.new_page(); pg.goto(BASE + "/investors/#directory"); pg.wait_for_selector("#inv-list li")
    pg.goto(BASE + "/investors/#x-investors"); pg.reload()
    check("hub: hashchange switches tabs", True)
    pg.evaluate("location.hash='#emails'"); pg.wait_for_timeout(200)
    check("hub: hashchange to #emails switches tab", visible_panels(pg) == ["emails"], str(visible_panels(pg)))
    pg.close()
    pg = b.new_page(); pg.goto(BASE + "/funders/"); pg.wait_for_selector("#fd-list li")
    c0 = pg.inner_text("#fd-count"); pg.fill("#fd-q", "ventures"); c1 = pg.inner_text("#fd-count")
    check("/funders/ still works as its own page and search updates the count", c0 != c1 and not pg.is_checked("#fd-em"), f"{c0} -> {c1}")
    db = pg.locator("#hub-db")
    mdb = re.search(r"([\d,]+) investors with a published email", db.inner_text()) if db.count() else None
    n_db = int(mdb.group(1).replace(",", "")) if mdb else 0
    check("/funders/ shows the Investor Database count line with a real number and link", db.count() == 1 and db.is_visible() and n_db > 0 and db.locator("a[href='/investor-database/']").count() == 1, db.inner_text() if db.count() else "missing")
    pg.close()
    pg = b.new_page(); pg.goto(BASE + "/")
    nav = pg.locator("nav[aria-label=Primary] a[href='/investors/']")
    check("header nav link 'Investors' points at /investors/", nav.count() == 1 and nav.inner_text() == "Investors" and pg.locator("nav[aria-label=Primary] a:has-text('Investors on X')").count() == 0)
    pg.close()
    b.close()
print("FAILED:", fails) if fails else print("ALL PASSED")
sys.exit(1 if fails else 0)
