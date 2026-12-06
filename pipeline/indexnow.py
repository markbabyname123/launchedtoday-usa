"""Ping IndexNow for recently updated sitemap URLs after a deploy.

The key file is public by design (it is served at the site root). This script
never prints the key. Safe to run from GitHub Actions after wrangler deploy.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from datetime import date, timedelta
from urllib.parse import urlparse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "_site")
DATA = os.path.join(ROOT, "data")
SM = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
ENDPOINT = "https://api.indexnow.org/indexnow"
SECTION_PREFIXES = (
    "/new-companies/",
    "/just-merged/",
    "/just-acquired/",
    "/startups-hiring/",
)
ALWAYS = (
    "/",
    "/new-companies/",
    "/just-merged/",
    "/just-acquired/",
    "/startups-hiring/",
)


def _key():
    path = os.path.join(DATA, "indexnow.key")
    if not os.path.isfile(path):
        return ""
    return open(path, encoding="utf-8").read().strip()


def _iter_sitemap_urls(sitemap_path):
    text = open(sitemap_path, encoding="utf-8").read()
    root = ET.fromstring(text)
    if root.tag == SM + "sitemapindex":
        for loc in root.iter(SM + "loc"):
            part = loc.text.rsplit("/", 1)[-1]
            part_path = os.path.join(os.path.dirname(sitemap_path), part)
            yield from _iter_sitemap_urls(part_path)
        return
    for url in root.findall(SM + "url"):
        loc = url.find(SM + "loc")
        lastmod = url.find(SM + "lastmod")
        if loc is not None and loc.text:
            yield loc.text, (lastmod.text if lastmod is not None else "")


def select_urls(rows, days=3, all_sections=False):
    cutoff = (date.today() - timedelta(days=days)).isoformat()
    chosen = []
    seen = set()

    def add(u):
        if u and u not in seen:
            seen.add(u)
            chosen.append(u)

    host = None

    def in_section(path):
        return any(path == p or path.startswith(p) for p in SECTION_PREFIXES)

    for loc, lastmod in rows:
        parsed = urlparse(loc)
        if not host:
            host = parsed.netloc
        path = parsed.path or "/"
        if all_sections and in_section(path):
            add(loc)
        elif lastmod and lastmod >= cutoff:
            add(loc)
    # Always include the section hubs even if lastmod fell outside the window
    if host:
        origin = f"https://{host}"
        for path in ALWAYS:
            add(origin + path)
    return chosen, host or "launchedtodayusa.com"


def ping(urls, key, host):
    payload = {
        "host": host,
        "key": key,
        "keyLocation": f"https://{host}/{key}.txt",
        "urlList": urls,
    }
    req = urllib.request.Request(
        ENDPOINT,
        data=json.dumps(payload).encode("utf-8"),
        headers={"content-type": "application/json; charset=utf-8"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            return resp.status, resp.read()[:200]
    except urllib.error.HTTPError as e:
        return e.code, e.read()[:200]
    except Exception as e:
        return 0, str(e).encode("utf-8")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Ping IndexNow for updated sitemap URLs")
    parser.add_argument("--days", type=int, default=3, help="Include URLs with lastmod in the last N days")
    parser.add_argument("--all-sections", action="store_true",
                        help="Include every new-companies, just-merged, just-acquired, and hiring URL")
    parser.add_argument("--sitemap", default=os.path.join(OUT, "sitemap.xml"))
    args = parser.parse_args(argv)

    key = _key()
    if not key:
        print("IndexNow: no key file in data/; skipping")
        return 0
    if not os.path.isfile(args.sitemap):
        print("IndexNow: sitemap.xml not found; skipping")
        return 0
    rows = list(_iter_sitemap_urls(args.sitemap))
    urls, host = select_urls(rows, days=args.days, all_sections=args.all_sections)
    # IndexNow cap is 10,000 URLs per request
    urls = urls[:10000]
    print(f"IndexNow: pinging {len(urls)} URLs on {host}")
    status, body = ping(urls, key, host)
    # Do not print the request body (it contains the key). Status only.
    ok = status in (200, 202)
    print(f"IndexNow: HTTP {status} ({'ok' if ok else 'not ok'})")
    if not ok and body:
        text = body.decode("utf-8", "replace") if isinstance(body, (bytes, bytearray)) else str(body)
        # strip the key if it somehow appears
        text = text.replace(key, "[key]")
        print("IndexNow: " + text[:300])
    # Soft-fail: a ping miss should not fail the daily deploy job
    return 0


if __name__ == "__main__":
    sys.exit(main())
