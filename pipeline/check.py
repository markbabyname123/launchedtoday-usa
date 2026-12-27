"""Sanity checks before deploy: fail the job instead of publishing a broken site."""
import os
import re
import sys
import xml.etree.ElementTree as ET
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import CONTACT_EMAIL

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "_site")
SM = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
files = sum(len(f) for _, _, f in os.walk(OUT))
errors = []


def read(rel):
    p = os.path.join(OUT, rel)
    return open(p, encoding="utf-8").read() if os.path.exists(p) else ""


HUBS = ["recently-funded/", "startups-hiring/", "roundups/", "state/ny/", "state/ca/",
        "healthcare-startups/", "fintech-startups/", "ai-startups/", "founders/", "pricing/", "investors/", "funders/",
        "new-companies/", "just-merged/", "just-acquired/", "sba-loans/", "crowdfunding/", "going-public/", "federal-contracts/", "sbir/", "credits/"]
NOINDEX = ["search/", "export/", "subscribe/thanks/", "app/", "login/", "register/", "reset/", "verify/"]

for p in ["index.html", "about/index.html", "archive/index.html", "launches/index.html",
          "raises/index.html", "advertise/index.html", "privacy/index.html", "ads.txt", "robots.txt",
          "sitemap.xml", "search-index.json", "assets/site.css", "assets/filters.js", "assets/datafilter.js"] + [h + "index.html" for h in HUBS]:
    if not os.path.exists(os.path.join(OUT, p)):
        errors.append(f"missing {p}")

for _p in ("sba-loans/new-businesses/index.html", "sba-loans/california/index.html"):
    if not read(_p):
        errors.append(f"missing {_p}")
for _p in ("crowdfunding/index.html", "going-public/index.html"):
    _x = read(_p)
    if _x and ("data-filter-table" not in _x or "hero-signup" not in _x or ("EDGAR" not in _x and "USAspending" not in _x)):
        errors.append(f"{_p} is missing the filter, the sign-up box, or the source note")
_sba = read("sba-loans/index.html")
if _sba and ("data-filter-table" not in _sba or "hero-signup" not in _sba or "SBA approved" not in _sba):
    errors.append("SBA hub is missing the filter, the sign-up box, or the data summary")
if "BorrStreet" in _sba or "BorrZip" in _sba:
    errors.append("SBA hub leaked address fields")
inv = read("investors/index.html")
if "Compiled from public sources; verify before contacting" not in inv or "Last updated" not in inv:
    errors.append("investors page is missing the disclaimer or Last updated date")
try:
    import json as _j
    _d = _j.loads(read("investors/data.json"))
    import re as _re
    _raw = read("investors/data.json")
    if _re.search(r'"(em|es|ph)":', _raw):
        errors.append("public investors/data.json contains contact fields")
    if not (500 <= len(_d["items"]) <= 20000):
        errors.append(f"investors data count out of range: {len(_d['items'])}")
except Exception as _e:
    errors.append(f"investors/data.json invalid: {_e}")
if "/investor-database/" not in read("investor-database/index.html") and not read("investor-database/index.html"):
    errors.append("missing investor-database page")
if "/investors/" not in read("index.html"):
    errors.append("home page nav is missing the Investors link")

if "Venture investors on X" not in inv:
    errors.append("investors page is missing the Venture investors on X section")
if 'id="x-investors"' not in inv:
    errors.append("investors page is missing id=x-investors")
# Hub structure: three tabs right under the H1, panels in the same page, only the emails panel open by default.
h1_pos = inv.find('id="investors-top"')
tabs_pos = inv.find('id="hub-tabs"')
x_pos = inv.find('id="x-investors"')
app_pos = inv.find('id="inv-app"')
em_pos = inv.find('id="emails"')
dir_pos = inv.find('id="directory"')
if min(h1_pos, tabs_pos, x_pos, app_pos, em_pos, dir_pos) == -1:
    errors.append("investors hub is missing the tabs, a panel, or the main table")
elif not (h1_pos < tabs_pos < em_pos < dir_pos < app_pos < x_pos):
    errors.append("investors hub tabs must sit right under the H1, before the panels")
elif inv[inv.find("</h1>", h1_pos):inv.find('<div class="hub-tabs"')].strip() != "</h1>":
    errors.append("investors hub has content between the H1 and the tabs")
try:
    _fj0 = _j.loads(read("funders/data.json"))
    _nf = len(_fj0["items"]); _nfe = sum(1 for _i in _fj0["items"] if _i.get("em"))
    _nd = len(_d["items"])
    _xn = len(_j.loads(read("investors/x-investors.json"))["items"])
    for _k, _lab in (("emails", f"With emails ({_nfe:,})"), ("directory", f"Full directory ({_nd:,})"), ("x-investors", f"On X ({_xn:,})")):
        if f'id="tab-{_k}" href="#{_k}"' not in inv or f">{_lab}</a>" not in inv:
            errors.append(f"investors hub tab missing or its count does not match the data: {_lab}")
except Exception as _he:
    errors.append(f"investors hub tab counts could not be checked: {_he}")
if 'id="emails" class="hub-panel" role="tabpanel" aria-labelledby="tab-emails">' not in inv:
    errors.append("investors hub: the emails panel must be visible by default")
for _pid in ("directory", "x-investors"):
    if f'id="{_pid}" class="hub-panel" role="tabpanel" aria-labelledby="tab-{_pid}" hidden>' not in inv:
        errors.append(f"investors hub: the {_pid} panel must be hidden by default")
if 'id="fd-q"' not in inv or "/assets/funders.js" not in inv or "/assets/investors-hub.js" not in inv:
    errors.append("investors hub is missing the funders search or the hub script")
if "/investor-database/" not in inv:
    errors.append("investors hub is missing the Investor Database link")
try:
    _n_db = sum(1 for _i in _d["items"] if _i.get("has_em")) + sum(_i.get("team_em", 0) for _i in _d["items"])
    _db_line = f'{_n_db:,} investors with a published email in the <a href="/investor-database/">Investor Database</a>.'
    if _n_db < 1:
        errors.append("investors.json has no has_em/team_em flags; Investor Database count cannot be checked")
    elif f'<p class="hub-db" id="hub-db">{_db_line}</p>' not in inv:
        errors.append("investors hub is missing the Investor Database count line, or the number does not match the data")
    else:
        _after_tabs = inv[inv.find("</div>", inv.find('id="hub-tabs"')):inv.find('id="emails"')]
        if f'<p class="hub-db" id="hub-db">{_db_line}</p>' not in _after_tabs:
            errors.append("Investor Database count line is not right under the hub tabs")
except Exception as _dbe:
    errors.append(f"investors hub Investor Database count could not be checked: {_dbe}")
if 'href="/investors/">Investors</a><a href="/advertise/"' not in inv:
    errors.append("header nav is missing the Investors link to the hub")
if 'href="/investors/#x-investors">Investors on X</a><a href="/advertise/"' in inv:
    errors.append("header nav still says Investors on X")
if 'href="#investors-top">Back to the top of this page</a>' not in inv:
    errors.append("X section is missing the back-to-top link")
_inv_emails = {a.lower() for a in re.findall(r"[A-Z0-9._%+\-]+@[A-Z0-9.\-]+\.[A-Z]{2,}", inv, re.I)}
if _inv_emails - {CONTACT_EMAIL.lower()}:
    errors.append("investors hub HTML contains an email address; only the correction address may appear")
try:
    import json as _jx
    _x = _jx.loads(read("investors/x-investors.json"))
    if len(_x["items"]) < 100:
        errors.append(f"venture investors on X count too low: {len(_x['items'])}")
    missing_url = [i.get("name") for i in _x["items"] if not str(i.get("url") or "").startswith("https://x.com/")]
    if missing_url:
        errors.append(f"venture investors on X missing profile URLs: {missing_url[:5]}")
    x_start = inv.find('id="x-investors"')
    x_end = inv.find('</section>', x_start)
    x_block = inv[x_start:x_end] if x_start != -1 and x_end > x_start else ""
    n_cards = x_block.count('<li class="inv-card"')
    if n_cards != len(_x["items"]):
        errors.append(f"Venture investors on X cards in HTML ({n_cards}) do not match JSON ({len(_x['items'])})")
    if "https://x.com/406Ventures" not in x_block:
        errors.append("investors page HTML is missing inlined X profile URLs")
except Exception as _xe:
    errors.append(f"investors/x-investors.json invalid: {_xe}")
if "Loading the X directory" in inv:
    errors.append("Venture investors on X section is still a client-only loading shell")
if "stored in the project as" in inv or "data/venture-investors-x.csv" in inv:
    errors.append("investors page should not mention the internal data file path")
if "Want a correction or removal? Email" not in inv:
    errors.append("investors page is missing the correction or removal email line")

try:
    import shutil as _sh, subprocess as _sp
    for _jn in ("venture-investors-x.js", "investors-hub.js", "funders.js"):
        _js = os.path.join(OUT, "assets", _jn)
        if _sh.which("node") and os.path.exists(_js):
            _r = _sp.run(["node", "--check", _js], capture_output=True, text=True)
            if _r.returncode != 0:
                errors.append(_jn + " syntax error: " + (_r.stderr or _r.stdout).strip())
except Exception as _je:
    errors.append(f"could not syntax-check venture-investors-x.js: {_je}")

funders = read("funders/index.html")
if "And a directory of venture backed funders, with emails." not in read("index.html"):
    errors.append("homepage header is missing the funders tagline line")
if '<p class="tagline"><a href="/investors/#emails">And a directory of venture backed funders, with emails.</a></p>' not in read("index.html"):
    errors.append("funders tagline is not a link to /funders/")
home_header = read("index.html")
tag_pos = home_header.find("Young US startups that just launched, and young US companies that just filed a Form D offering notice.")
fun_pos = home_header.find("And a directory of venture backed funders, with emails.")
if tag_pos == -1 or fun_pos == -1 or fun_pos < tag_pos:
    errors.append("funders tagline is missing or not below the main tagline")
x_tag = '<p class="tagline"><a href="/investors/#x-investors">Venture investors on X ('
x_pos = home_header.find(x_tag)
if x_pos == -1 or "verified handles)</a></p>" not in home_header:
    errors.append("homepage header is missing the Venture investors on X tagline under the funders directory link")
elif x_pos < fun_pos:
    errors.append("Venture investors on X tagline is not under the funders directory link")
else:
    fun_html = '<p class="tagline"><a href="/investors/#emails">And a directory of venture backed funders, with emails.</a></p>'
    fun_end = home_header.find(fun_html)
    if fun_end != -1:
        between = home_header[fun_end + len(fun_html):x_pos].strip()
        if between:
            errors.append("Venture investors on X tagline is not directly under the funders directory link")
if "Compiled from public sources; verify before contacting" not in funders or "Last updated" not in funders:
    errors.append("funders page is missing the disclaimer or Last updated date")
if "published on the firm" not in funders:
    errors.append("funders page is missing the email source note")
try:
    import json as _fj
    _fd = _fj.loads(read("funders/data.json"))
    _items = _fd["items"]
    if not (500 <= len(_items) <= 5000):
        errors.append(f"funders data count out of range: {len(_items)}")
    _seen = set()
    _with = 0
    for _it in _items:
        if not _it.get("n") or not _it.get("w") or not _it.get("es"):
            errors.append("funders item missing name, website, or source link")
            break
        _ems = _it.get("em") or []
        if _ems:
            _with += 1
        for _em in _ems:
            if "@" not in (_em.get("a") or "") or not (_em.get("u") or "").startswith("http"):
                errors.append("funders item has a missing or invalid email or source URL")
                break
            if _em["a"].lower() in _seen:
                errors.append("funders data has a duplicate email")
            _seen.add(_em["a"].lower())
    if _with != 100 or len(_seen) != 100:
        errors.append(f"funders data must have emails for exactly 100 listings, found {_with} listings and {len(_seen)} emails")
    _rawfd = read("funders/data.json")
    for _a in re.findall(r"[A-Z0-9._%+\-]+@[A-Z0-9.\-]+\.[A-Z]{2,}", _rawfd, re.I):
        if _a.lower() not in _seen:
            errors.append("funders/data.json contains an email beyond the 100 public addresses")
            break
    _page_emails = [a.lower() for a in re.findall(r"[A-Z0-9._%+\-]+@[A-Z0-9.\-]+\.[A-Z]{2,}", funders, re.I)]
    if any(a != "daniel@drvstaffing.com" for a in _page_emails):
        errors.append("funders HTML contains an email address; emails must load only from data.json for 100 listings")
    if 'id="fd-q"' not in funders or 'id="fd-ty"' not in funders or "/assets/funders.js" not in funders:
        errors.append("funders page is missing search or filter controls")
    if "/investor-database/" not in funders:
        errors.append("funders page is missing the Investor Database link")
    try:
        _inv_items = _j.loads(read("investors/data.json"))["items"]
        _n_db_f = sum(1 for _i in _inv_items if _i.get("has_em")) + sum(_i.get("team_em", 0) for _i in _inv_items)
        _db_line_f = f'{_n_db_f:,} investors with a published email in the <a href="/investor-database/">Investor Database</a>.'
        if f'<p class="hub-db" id="hub-db">{_db_line_f}</p>' not in funders:
            errors.append("funders page is missing the Investor Database count line, or the number does not match the data")
    except Exception as _dbe2:
        errors.append(f"funders Investor Database count could not be checked: {_dbe2}")
except Exception as _e:
    errors.append(f"funders/data.json invalid: {_e}")

home = read("index.html")
if "Just launched" not in home or "New Form D filings" not in home:
    errors.append("homepage is missing Just launched or New Form D filings")
if re.search(r"\braised \$\d", home + read("raises/index.html") + read("recently-funded/index.html")):
    errors.append('found "raised $X" wording; a Form D offering amount is not money raised')
launches = read("launches/index.html")
if "/company/" not in launches:
    errors.append("launches page has no company listings")
if not read("roundups/index.html").count("/roundups/week/"):
    errors.append("roundups page has no weekly roundups")

# robots.txt must point at the sitemap
robots = read("robots.txt")
m = re.search(r"(?im)^sitemap:\s*(\S+)", robots)
if not m or not m.group(1).endswith("/sitemap.xml"):
    errors.append("robots.txt does not reference /sitemap.xml")
base = m.group(1)[:-len("/sitemap.xml")] if m else ""

# sitemap (urlset, or an index of urlsets) must parse and include every hub
locs = []
try:
    root = ET.fromstring(read("sitemap.xml"))
    if root.tag == SM + "sitemapindex":
        for loc in root.iter(SM + "loc"):
            part = loc.text.rsplit("/", 1)[-1]
            locs += [x.text for x in ET.fromstring(read(part)).iter(SM + "loc")]
    else:
        locs = [x.text for x in root.iter(SM + "loc")]
except ET.ParseError as e:
    errors.append(f"sitemap.xml does not parse: {e}")
paths = {x[len(base):] if base and x.startswith(base) else x for x in locs}
for need in ["/", "/launches/", "/raises/"] + ["/" + h for h in HUBS]:
    if need not in paths:
        errors.append(f"sitemap is missing {need}")
for bad in NOINDEX:
    if "/" + bad in paths:
        errors.append(f"noindex page /{bad} is in the sitemap")
if len(locs) > 45000 and root.tag != SM + "sitemapindex":
    errors.append("sitemap has more than 45,000 URLs but is not a sitemap index")

# hubs must be indexable, canonical, and carry breadcrumb schema
for hub in HUBS:
    html = read(hub + "index.html")
    if not html:
        continue
    if f'<link rel="canonical" href="{base}/{hub}">' not in html:
        errors.append(f"/{hub} has no canonical tag")
    if "noindex" in html:
        errors.append(f"/{hub} is noindex")
    if "BreadcrumbList" not in html:
        errors.append(f"/{hub} has no breadcrumb schema")
    if hub == "startups-hiring/":
        if "startupjobsusa.com" not in home:
            errors.append("homepage does not link to the Startup Jobs USA board")
    elif f'href="/{hub}"' not in home and f'href="/{hub}#' not in home:
        errors.append(f"homepage does not link to /{hub}")

companies = len(os.listdir(os.path.join(OUT, "company"))) if os.path.isdir(os.path.join(OUT, "company")) else 0
if companies < 20:
    errors.append(f"only {companies} company pages")
if files > 19500:
    errors.append(f"{files} files is too close to the Cloudflare Pages free limit of 20,000")
founders_dir = os.path.join(OUT, "founders")
founder_pages = len([n for n in os.listdir(founders_dir) if n != "index.html"]) if os.path.isdir(founders_dir) else 0
if founder_pages < 10:
    errors.append(f"only {founder_pages} founder pages")
founders_html = read("founders/index.html")
if "named as related persons" not in founders_html and "related person" not in founders_html:
    errors.append("founders directory is missing its public-records explainer")
hiring_html = read("startups-hiring/index.html")
if "Browse startup jobs" not in hiring_html or "startupjobsusa.com" not in hiring_html:
    errors.append("hiring page is missing the Browse startup jobs CTA to Startup Jobs USA")
if '<ul class="list">' in hiring_html:
    errors.append("hiring page still shows an in-house listings list")
home_nav = read("index.html")
if "nav-actions" not in home_nav:
    errors.append("header is missing the account button group")
for label, href in (("Pricing", "/pricing/#plans"), ("Email alerts", "/alerts/"), ("Sign in", "/login/#account"), ("Sign up free", "/signup")):
    if f'class="btn" href="{href}">{label}</a>' not in home_nav:
        errors.append(f"header is missing a solid {label} button")
if 'href="/login/#account">Sign in</a>' not in home_nav or home_nav.split('href="/login/#account">Sign in</a>', 1)[-1].lstrip()[: len('class="btn" href="/signup">Sign up free</a>') + 3].find('href="/signup">Sign up free</a>') < 0:
    errors.append("Sign up is not placed next to Sign in")
if "nav-chip" in home_nav:
    errors.append("header still uses outlined chips instead of solid buttons")
if 'class="nav-destinations"' not in home_nav:
    errors.append("header is missing the Just launched and Form D primary button pair")
if 'class="btn dest dest-launch" href="/launches/#listings">Just launched</a>' not in home_nav:
    errors.append("header is missing the Just launched destination button")
if 'class="btn dest dest-raise" href="/raises/#listings">Form D filings (Just Raised)</a>' not in home_nav:
    errors.append("header is missing the Form D filings destination button")
if 'class="btn dest dest-invest" href="/investors/#listings">Investors</a>' not in home_nav:
    errors.append("header is missing the Investors destination button")
if 'class="btn dest dest-companies" href="/new-companies/#listings">New companies</a>' not in home_nav:
    errors.append("header is missing the New companies destination button")
if 'class="btn dest dest-merged" href="/just-merged/#listings">Just merged</a>' not in home_nav:
    errors.append("header is missing the Just merged destination button")
if 'class="btn dest dest-acquired" href="/just-acquired/#listings">Just acquired</a>' not in home_nav:
    errors.append("header is missing the Just acquired destination button")
if 'class="btn dest dest-hiring" href="/startups-hiring/#listings">Just Announced Hiring</a>' not in home_nav:
    errors.append("header is missing the Just Announced Hiring destination button")
# New section buttons sit directly beside Just launched in the same destination group.
dest = home_nav.split('aria-label="Main destinations">', 1)[-1].split("</div>", 1)[0]
order = ["/launches/#listings", "/new-companies/#listings", "/just-merged/#listings", "/just-acquired/#listings", "/startups-hiring/#listings", "/raises/#listings", "/investors/#listings"]
pos = [dest.find(f'href="{u}"') for u in order]
if any(p < 0 for p in pos) or pos != sorted(pos):
    errors.append("destination buttons are not in the Just launched group, with New companies, Just merged, and Just acquired directly beside it")
if '<nav aria-label="Primary"><a href="/">Today</a><a href="/launches/">' in home_nav:
    errors.append("Just launched is still a text nav link instead of a primary button")
if '<nav aria-label="Primary">' in home_nav and 'href="/raises/">Form D filings (Just Raised)</a>' in home_nav.split('<nav aria-label="Primary">',1)[1].split('</nav>',1)[0]:
    errors.append("Form D filings is still a text nav link instead of a primary button")
prim = home_nav.split('<nav aria-label="Primary">',1)[1].split('</nav>',1)[0] if '<nav aria-label="Primary">' in home_nav else ""
for label, href in (("New companies", "/new-companies/"), ("Just merged", "/just-merged/"), ("Just acquired", "/just-acquired/"), ("Hiring", "/startups-hiring/")):
    if f'href="{href}"' in prim:
        errors.append(f"{label} is still a text nav link instead of a primary button")
# The old text "Hiring" nav should no longer point at the jobs board from the primary nav.
if "startupjobsusa.com" in prim:
    errors.append("Hiring is still a text nav link to the jobs board instead of a primary button")
if "site.css?v=" not in home_nav:
    errors.append("stylesheet is missing a cache-busting query string")
css = read("assets/site.css")
if ".navrow>nav" not in css or "white-space:nowrap" not in css:
    errors.append("header CSS is missing wrapping nav links with nowrap items")
if "overflow-x:hidden" not in css:
    errors.append("pages are missing overflow-x protection")
if ".nav-destinations" not in css or "dest-invest" not in css:
    errors.append("header CSS is missing the destination buttons")
if "dest-raise{background:var(--accent)" in css or "dest-invest{background:var(--primary)" in css:
    errors.append("Form D or Investors destination buttons do not match the dark Just launched style")
if "margin-left:1.5rem" not in css or "margin-top:1.25rem" not in css:
    errors.append("destination buttons are missing an explicit spacing margin")

for rel, cls, label in (
    ("new-companies/index.html", "dest-companies", "New companies"),
    ("just-merged/index.html", "dest-merged", "Just merged"),
    ("just-acquired/index.html", "dest-acquired", "Just acquired"),
    ("startups-hiring/index.html", "dest-hiring", "Just Announced Hiring"),
    ("launches/index.html", "dest-launch", "Just launched"),
):
    html = read(rel)
    needle = f'class="btn dest {cls}" href="'
    if needle not in html or 'aria-current="page"' not in html.split(needle, 1)[-1].split(">", 1)[0]:
        errors.append(f"{rel} is missing active-state highlighting on the {label} destination button")

if "Just Raised" not in read("index.html") or "Just Raised" not in read("raises/index.html"):
    errors.append("homepage or raises page is missing the (Just Raised) label")
pricing = read("pricing/index.html")
if "$19" not in pricing or "$39" not in pricing:
    errors.append("pricing page is missing the Plus or Pro price")
if "noindex" in pricing:
    errors.append("/pricing/ is noindex")
# Recommendation set A: titles, newest-profile links, investors CTA, sitemap coverage, GA, filter
home = read("index.html")
if "<h1>New websites launched today and new companies launched today in the USA</h1>" not in home:
    errors.append("homepage H1 is missing the launched-today USA phrasing")
if "<title>New Websites Launched Today and New Companies Launched Today USA | LaunchedToday USA</title>" not in home:
    errors.append("homepage title is not aimed at new websites / companies launched today")
if "new websites launched today and new companies launched today in the usa" not in home.lower():
    errors.append("homepage is missing the launched-today USA phrasing in visible copy or meta")
if 'href="/investors/">Browse the US investor directory</a>' not in home and 'href="/investors/">Browse investors</a>' not in home:
    errors.append("homepage is missing a prominent investors CTA")
if 'id="newest-profiles"' not in home or 'href="/company/' not in home:
    errors.append("homepage is missing static links to newest company profiles")
if "G-YFFJQ7Y29Z" not in home:
    errors.append("homepage is missing the GA measurement ID")
title_bit = home.split("</title>", 1)[0]
meta_bits = home[:4000]
if "—" in title_bit or "–" in title_bit:
    errors.append("homepage title contains an em or en dash")

browse = read("browse/index.html")
if "<title>Browse New Websites and Companies Launched Today USA | LaunchedToday USA</title>" not in browse:
    errors.append("browse title is not aimed at new websites / companies launched today")
if "Browse new websites and companies launched today in the USA" not in browse:
    errors.append("browse H1 is missing the launched-today USA phrasing")
if 'id="newest-profiles"' not in browse:
    errors.append("browse is missing static newest company profile links")
if "addEventListener('input',run)" not in browse:
    errors.append("browse filter no longer recalculates on input")
if "G-YFFJQ7Y29Z" not in browse:
    errors.append("browse is missing the GA measurement ID")

dune = os.path.join(OUT, "company/dune-research/index.html")
if os.path.isfile(dune):
    dune_html = read("company/dune-research/index.html")
    if "Dune Research, Inc." not in dune_html:
        errors.append("Dune Research profile is missing the official company name")
    if "<title>Dune Research, Inc.: Form D filed" not in dune_html:
        errors.append("Dune Research title does not lead with the company name and Form D filed date")
    if "—" in dune_html.split("</title>", 1)[0] or "–" in dune_html.split("</title>", 1)[0]:
        errors.append("Dune Research title contains an em or en dash")
    if 'href="/company/life-impact-partners' not in dune_html and "Related company profiles" not in dune_html and "Other " not in dune_html:
        # Dune should at least have related CA / industry links
        if "Related company profiles" not in dune_html:
            errors.append("Dune Research profile is missing related company links")

# Sitemap must list company profiles (flat urlset or sitemap index parts)
def _sitemap_blob():
    parts = [read("sitemap.xml")]
    for name in os.listdir(OUT):
        if name.startswith("sitemap-") and name.endswith(".xml"):
            parts.append(read(name))
    return "\n".join(parts)

sm = _sitemap_blob()
company_in_sm = sm.count("/company/")
if company_in_sm < companies:
    errors.append(f"sitemap lists {company_in_sm} company URLs but the build wrote {companies} company pages")
if os.path.isdir(os.path.join(OUT, "company/dune-research")) and "/company/dune-research/" not in sm:
    errors.append("sitemap is missing /company/dune-research/")
lip = [n for n in os.listdir(os.path.join(OUT, "company")) if n.startswith("life-impact-partners-")]
missing_lip = [n for n in lip if f"/company/{n}/" not in sm]
if missing_lip:
    errors.append(f"sitemap is missing Life Impact Partners profiles: {', '.join(missing_lip[:5])}")


# New companies / deals sections
nc = read("new-companies/index.html")
if "Get daily alerts" not in nc or "newbusinessleadalerts.com" not in nc:
    errors.append("new companies hub is missing the New Business Lead Alerts CTA")
if "Street addresses and individual owner names are not published" not in nc:
    errors.append("new companies hub is missing the privacy wording")
if "—" in nc.split("</title>", 1)[0] or "–" in nc.split("</title>", 1)[0]:
    errors.append("new companies title contains an em or en dash")
# Paid lead fields must never appear as published fields on new-companies pages.
# (A company name may legally contain words such as "registered agent".)
field_leaks = (
    "<th>registered agent", ">registered agent</th>",
    "<th>owner</th>", "<th>owner name",
    "<th>address line", "principaladdress",
    "owner_name", "address_line", "registered_agent",
    "home address",
)
for root_dir, _, fnames in os.walk(os.path.join(OUT, "new-companies")):
    for name in fnames:
        if not name.endswith(".html"):
            continue
        rel = os.path.relpath(os.path.join(root_dir, name), OUT)
        html = read(rel)
        low = html.lower()
        for needle in field_leaks:
            if needle in low:
                errors.append(f"{rel} contains forbidden field {needle}")
                break
        if "sk_live" in html or "BEGIN PRIVATE" in html:
            errors.append(f"{rel} looks like it leaked a secret")
jm = read("just-merged/index.html")
ja = read("just-acquired/index.html")
if "SEC EDGAR" not in jm or "SEC EDGAR" not in ja:
    errors.append("deal hubs are missing the SEC EDGAR source")
if "—" in jm.split("</title>", 1)[0] or "–" in jm.split("</title>", 1)[0]:
    errors.append("just merged title contains an em or en dash")
if "—" in ja.split("</title>", 1)[0] or "–" in ja.split("</title>", 1)[0]:
    errors.append("just acquired title contains an em or en dash")

# New-companies detail pages and date-hub lastmod belong in the sitemap
nc_company_dir = os.path.join(OUT, "new-companies", "company")
nc_companies = len(os.listdir(nc_company_dir)) if os.path.isdir(nc_company_dir) else 0
if sm.count("/new-companies/company/") < nc_companies:
    errors.append(f"sitemap lists {sm.count('/new-companies/company/')} new-company URLs but the build wrote {nc_companies} pages")
fl_date = "https://launchedtodayusa.com/new-companies/florida/2026-12-05/"
if fl_date in (locs or []):
    # lastmod on a date hub should be the filing date, not only the build date
    sm_xml = read("sitemap.xml")
    if "<lastmod>2026-12-05</lastmod>" not in sm_xml and "florida/2026-12-05" in sm_xml:
        # If the sitemap was split, check parts; for a single urlset, require the date next to that loc
        import re as _re
        blob = _sitemap_blob()
        m = _re.search(r"<loc>https://launchedtodayusa.com/new-companies/florida/2026-12-05/</loc><lastmod>([^<]+)</lastmod>", blob)
        if not m or m.group(1) != "2026-12-05":
            errors.append("florida 2026-12-05 date hub has the wrong sitemap lastmod")
fl_llc = read("new-companies/florida/llc/index.html")
if "ItemList" not in fl_llc:
    errors.append("Florida LLC hub is missing ItemList schema")
if "New LLCs" not in fl_llc:
    errors.append("Florida LLC hub is not using the plural LLCs label")
# Company meta descriptions should use "an LLC", not "a newly registered llc"
sample_co = read("new-companies/company/mcm-rise-llc-ny-8147308/index.html")
if sample_co and "newly registered llc" in sample_co.lower():
    errors.append("company meta description still lowercases llc")
# Duplicate-name filings must not share an identical title
park_a = read("new-companies/company/parkview-manor-and-garden-sbv-llc-fl-l26000596860/index.html")
park_b = read("new-companies/company/parkview-manor-and-garden-sbv-llc-fl-l26000596891/index.html")
if park_a and park_b:
    ta = park_a.split("<title>", 1)[-1].split("</title>", 1)[0]
    tb = park_b.split("<title>", 1)[-1].split("</title>", 1)[0]
    if ta == tb:
        errors.append("two Parkview Manor filings share an identical title")
# IndexNow key file must be published at the site root (the key itself is public by design)
key_path = os.path.join(ROOT, "data", "indexnow.key")
if os.path.isfile(key_path):
    _key = open(key_path, encoding="utf-8").read().strip()
    if _key and not os.path.isfile(os.path.join(OUT, f"{_key}.txt")):
        errors.append("IndexNow key file is missing from the site root")
if "Just Announced Hiring" not in read("startups-hiring/index.html"):
    errors.append("hiring page is missing the Just Announced Hiring heading")
if "/register/" in (paths or []) or "/app/" in (paths or []):
    errors.append("noindex account pages are listed in the sitemap")

print(f"{files} files, {companies} company pages, {founder_pages} founder pages, {len(locs)} sitemap URLs")
if errors:
    print("CHECK FAILED:", "; ".join(errors))
    sys.exit(1)
