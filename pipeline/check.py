"""Sanity checks before deploy: fail the job instead of publishing a broken site."""
import os
import re
import sys
import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "_site")
SM = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
files = sum(len(f) for _, _, f in os.walk(OUT))
errors = []


def read(rel):
    p = os.path.join(OUT, rel)
    return open(p, encoding="utf-8").read() if os.path.exists(p) else ""


HUBS = ["recently-funded/", "startups-hiring/", "roundups/", "state/ny/", "state/ca/",
        "healthcare-startups/", "fintech-startups/", "ai-startups/"]
NOINDEX = ["search/", "export/", "subscribe/thanks/"]

for p in ["index.html", "about/index.html", "archive/index.html", "launches/index.html",
          "raises/index.html", "advertise/index.html", "privacy/index.html", "ads.txt", "robots.txt",
          "sitemap.xml", "search-index.json", "assets/site.css", "assets/filters.js"] + [h + "index.html" for h in HUBS]:
    if not os.path.exists(os.path.join(OUT, p)):
        errors.append(f"missing {p}")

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
if len(locs) > 50000 and root.tag != SM + "sitemapindex":
    errors.append("sitemap has more than 50,000 URLs but is not a sitemap index")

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
    if f'href="/{hub}"' not in home:
        errors.append(f"homepage does not link to /{hub}")

companies = len(os.listdir(os.path.join(OUT, "company"))) if os.path.isdir(os.path.join(OUT, "company")) else 0
if companies < 20:
    errors.append(f"only {companies} company pages")
if files > 19500:
    errors.append(f"{files} files is too close to the Cloudflare Pages free limit of 20,000")
print(f"{files} files, {companies} company pages, {len(locs)} sitemap URLs")
if errors:
    print("CHECK FAILED:", "; ".join(errors))
    sys.exit(1)
