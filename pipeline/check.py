"""Sanity checks before deploy: fail the job instead of publishing a broken site."""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "_site")
files = sum(len(f) for _, _, f in os.walk(OUT))
errors = []
for p in ["index.html", "about/index.html", "archive/index.html", "launches/index.html",
          "raises/index.html", "advertise/index.html", "privacy/index.html", "ads.txt",
          "sitemap.xml", "search-index.json", "assets/site.css"]:
    if not os.path.exists(os.path.join(OUT, p)):
        errors.append(f"missing {p}")
home = open(os.path.join(OUT, "index.html"), encoding="utf-8").read() if os.path.exists(os.path.join(OUT, "index.html")) else ""
if "Just launched" not in home or "Just raised" not in home:
    errors.append("homepage is missing Just launched or Just raised")
launches = open(os.path.join(OUT, "launches/index.html"), encoding="utf-8").read() if os.path.exists(os.path.join(OUT, "launches/index.html")) else ""
if "/company/" not in launches:
    errors.append("launches page has no company listings")
sitemap = open(os.path.join(OUT, "sitemap.xml"), encoding="utf-8").read() if os.path.exists(os.path.join(OUT, "sitemap.xml")) else ""
if "/launches/" not in sitemap or "/raises/" not in sitemap:
    errors.append("sitemap is missing /launches/ or /raises/")
companies = len(os.listdir(os.path.join(OUT, "company"))) if os.path.isdir(os.path.join(OUT, "company")) else 0
if companies < 20:
    errors.append(f"only {companies} company pages")
if files > 19500:
    errors.append(f"{files} files is too close to the Cloudflare Pages free limit of 20,000")
print(f"{files} files, {companies} company pages")
if errors:
    print("CHECK FAILED:", "; ".join(errors))
    sys.exit(1)
