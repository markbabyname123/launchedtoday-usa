"""Free public-data SEO sections (SBA loans, SEC offerings, federal awards, SBIR).

Each section module returns page specs. This module decides which specs are indexable
(quality threshold + gradual weekly unlock in unlock.py) and writes them through the
normal Site.page() so they share the layout, breadcrumbs, sitemap and IndexNow flow.
"""
from __future__ import annotations

import json
import statistics

import unlock
from common import SITE_URL, STATES as _STATES

STATES = dict(_STATES)
STATES.update({"PR": "Puerto Rico", "GU": "Guam", "VI": "U.S. Virgin Islands",
               "AS": "American Samoa", "MP": "Northern Mariana Islands"})


def h(s):
    return (str(s if s is not None else "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            .replace('"', "&quot;").replace("'", "&#39;"))


def usd(n):
    n = float(n or 0)
    if n >= 1e9:
        return f"${n / 1e9:,.2f} billion"
    if n >= 1e6:
        return f"${n / 1e6:,.1f} million"
    return f"${n:,.0f}"


def usd_exact(n):
    return f"${float(n or 0):,.0f}"


def median(vals):
    vals = [v for v in vals if v]
    return statistics.median(vals) if vals else 0


def pct(a, b):
    return round(100 * a / b) if b else 0


def plural(n, one, many=None):
    return f"{n:,} {one if n == 1 else (many or one + 's')}"


def top(counter, k=3):
    return [x for x in counter.most_common(k) if x[0]]


def join_and(items):
    items = [i for i in items if i]
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " and " + items[-1]


def cta(source, line):
    """Free sign-up box (same flow as the homepage hero: free account + daily list)."""
    return (
        f'<form class="hero-cta" id="hero-signup" data-source="{h(source)}" method="post" action="/api/auth/register-email">'
        f'<p style="margin:0 0 .4rem;font-weight:600">{h(line)}</p>'
        '<label class="sr" for="hero-email">Email</label>'
        '<input id="hero-email" name="email" type="email" required autocomplete="email" placeholder="you@company.com" inputmode="email">'
        '<button type="submit" class="btn hero-signup">Get the daily list free</button>'
        '<p class="hero-note">Free account included. No card needed.</p>'
        '<p class="hero-terms">By continuing you agree to the <a href="/terms/">Terms</a> and <a href="/privacy/">Privacy Policy</a>.</p>'
        '<p class="hero-err" role="alert"></p>'
        '<a class="hero-secondary" href="/signup">Or create your full account</a>'
        '</form>'
    )


def filter_box(table_id, noun_one, noun_many, selects=(), search_ph="Search", amount=True, amount_label="Minimum amount ($)"):
    """Instant filter bar. Rows need data-t (lowercase text), data-a (amount) and data-<key>."""
    sel = ""
    for key, label, options in selects:
        opts = '<option value="">All</option>' + "".join(f'<option value="{h(v)}">{h(t)}</option>' for v, t in options)
        sel += f'<label>{h(label)} <select data-key="{h(key)}">{opts}</select></label>'
    return (
        f'<div class="dfilter" data-filter-table="{h(table_id)}" data-one="{h(noun_one)}" data-many="{h(noun_many)}">'
        f'<label>Search <input name="q" type="search" placeholder="{h(search_ph)}" autocomplete="off"></label>'
        + sel
        + ((f'<label>{h(amount_label)} <input name="min" type="number" min="0" step="1000" inputmode="numeric" placeholder="0"></label>'
            '<p class="dsum" aria-live="polite">Showing <strong data-out="n">0</strong> · total <strong data-out="sum">$0</strong>'
            ' · median <strong data-out="med">$0</strong> · average <strong data-out="avg">$0</strong></p>') if amount else
           '<p class="dsum" aria-live="polite">Showing <strong data-out="n">0</strong></p>')
        + '</div>'
    )


FILTER_JS = '<script src="/assets/datafilter.js?v=1" defer></script>'


PUBLIC_DOMAIN_LICENSE_URL = "https://creativecommons.org/publicdomain/mark/1.0/"


def dataset_ld(path, name, desc, source_name, source_url, license_text, date_modified=None):
    d = {"@type": "Dataset", "name": name, "description": desc, "url": SITE_URL + path,
         "isAccessibleForFree": True, "license": PUBLIC_DOMAIN_LICENSE_URL,  # URL per Google Dataset spec
         "creator": {"@type": "Organization", "name": source_name, "url": source_url},
         "isBasedOn": source_url}
    if date_modified:
        d["dateModified"] = date_modified
    return d


# Sections that are deployed and live-tested. The nav, homepage row and company-page links only show these.
LIVE = ["sba", "crowdfunding", "going-public", "federal-contracts", "sbir", "credits"]
# Sections whose pages are built. Add a section here when its data is complete, and to LIVE once it is deployed and tested.
BUILD = ["sba", "crowdfunding", "going-public", "federal-contracts", "sbir", "credits"]
SECTIONS = [  # key, menu label, href, short blurb for the homepage buttons
    ("sba", "SBA Loans", "/sba-loans/", "SBA 7(a) and 504 loans by state and city"),
    ("crowdfunding", "Crowdfunding", "/crowdfunding/", "Reg CF and Reg A raises filed with the SEC"),
    ("going-public", "Going Public", "/going-public/", "S-1 and F-1 filings: IPO candidates"),
    ("federal-contracts", "Federal Contracts", "/federal-contracts/", "New federal contracts won by small businesses"),
    ("sbir", "SBIR Grants", "/sbir/", "SBIR and STTR research awards"),
    ("credits", "Startup Credits", "/credits/", "Free credits from cloud, AI and data vendors"),
]


def footer_funding_links():
    return "".join(f'<li><a href="{href}#content">{h(blurb)}</a></li>' for _, _, href, blurb in live_sections())


def live_sections():
    return [x for x in SECTIONS if x[0] in LIVE]


def funding_menu():
    """Top-nav dropdown (native <details>, no JavaScript needed, works on mobile)."""
    ls = live_sections()
    if not ls:
        return ""
    items = "".join(f'<a href="{href}#content">{h(label)}</a>' for _, label, href, _ in ls)
    return f'<details class="fmenu"><summary>Other Funding Sources</summary><div class="fmenu-list">{items}</div></details>'


def funding_row(counts=None, anchor="funding-data"):
    """Homepage 'Browse startups by funding' button row."""
    ls = live_sections()
    if not ls:
        return ""
    counts = counts or {}
    btns = "".join(
        f'<a class="fbtn" href="{href}#content"><strong>{h(label)}</strong>'
        f'<span>{h(counts.get(key) + " · " if counts.get(key) else "")}{h(blurb)}</span></a>'
        for key, label, href, blurb in ls)
    return (f'<section class="block fund-row" id="{anchor}"><h2>Browse startups by funding</h2>'
            '<p class="small">Free public records, updated daily: who got money, from where, and how much.</p>'
            f'<div class="fund-btns">{btns}</div></section>')


def section_counts():
    import os
    from common import DATA, load_json
    out = {}
    m = load_json(os.path.join(DATA, "sba", "meta.json"), {})
    if m.get("count"):
        out["sba"] = f"{m['count']:,} loans"
    st = load_json(os.path.join(DATA, "sec", "offerings.json"), {})
    recs = (st.get("records") or {}).values()
    cf = sum(1 for r in recs if r.get("kind") in ("cf", "rega"))
    gp = sum(1 for r in recs if r.get("kind") == "ipo")
    if cf:
        out["crowdfunding"] = f"{cf:,} offerings"
    if gp:
        out["going-public"] = f"{gp:,} filings"
    m = load_json(os.path.join(DATA, "usaspending", "meta.json"), {})
    if m.get("count"):
        out["federal-contracts"] = f"{m['count']:,} awards"
    m = load_json(os.path.join(DATA, "sbir", "meta.json"), {})
    if m.get("count"):
        out["sbir"] = f"{m['count']:,} awards"
    cr = load_json(os.path.join(DATA, "credits", "programs.json"), {}).get("programs", [])
    if cr:
        out["credits"] = f"{len(cr)} programs"
    return out


def _company_index(site, norm, built):
    """(normalized name, state) -> list of (label, href) for companies that appear in a live data section."""
    from collections import defaultdict
    idx = defaultdict(list)

    def put(name, st, label, href):
        k = (norm(name), st)
        if k[0] and not any(h2 == href and l2[:12] == label[:12] for l2, h2 in idx[k]):
            idx[k].append((label, href))

    def st_href(base, st, fallback):
        from common import slugify
        p = f"{base}{slugify(STATES.get(st, st))}/"
        return p if p in built else fallback

    if "sba" in LIVE:
        try:
            from sba import load_sba
            _, rows = load_sba()
            agg = {}
            for r in rows:
                if r["name"] and r["state"]:
                    a = agg.setdefault((norm(r["name"]), r["state"]), [0, 0, "", r["state"]])
                    a[0] += 1
                    a[1] += r["amount"]
                    a[2] = max(a[2], r["date"])
            for (n, st), (cnt, tot, dt, _) in agg.items():
                label = (f"Got an SBA loan ({usd(tot)}, approved {dt})" if cnt == 1
                         else f"Got {cnt} SBA loans ({usd(tot)} total, latest {dt})")
                idx[(n, st)].append((label, st_href("/sba-loans/", st, "/sba-loans/")))
        except Exception as e:
            print("company links: SBA skipped:", e)
    if "crowdfunding" in LIVE or "going-public" in LIVE:
        try:
            from secoffer import load_sec_offerings
            import secoffer_pages as sp
            recs, _ = load_sec_offerings()
            latest = {}
            for r in recs:
                if r["kind"] in ("cf", "rega") and r["cik"] not in latest:
                    latest[r["cik"]] = r
                if r["kind"] == "ipo" and "going-public" in LIVE and r.get("state"):
                    href = st_href("/going-public/", r["state"], "/going-public/")
                    put(r["name"], r["state"], f"Filed an {r['form']} to go public ({r['date']})", href)
            if "crowdfunding" in LIVE:
                for r in latest.values():
                    path = sp.cf_slug(r)
                    href = path if path in built else st_href("/crowdfunding/", r["state"], "/crowdfunding/")
                    kind = "Form C crowdfunding offering" if r["form"] == "C" else "Reg A offering (Form 1-A)"
                    put(r["name"], r["state"], f"Filed a {kind} ({r['date']})", href)
        except Exception as e:
            print("company links: SEC skipped:", e)
    if "federal-contracts" in LIVE:
        try:
            from usaspend import load_usaspending
            _, rows = load_usaspending()
            agg = {}
            for r in rows:
                if r["state"]:
                    a = agg.setdefault((norm(r["name"]), r["state"]), [0, 0])
                    a[0] += 1
                    a[1] += r["amount"]
            for (n, st), (cnt, tot) in agg.items():
                idx[(n, st)].append((f"Won {cnt} federal contract{'s' if cnt != 1 else ''} ({usd(tot)})",
                                     st_href("/federal-contracts/", st, "/federal-contracts/")))
        except Exception as e:
            print("company links: USAspending skipped:", e)
    if "sbir" in LIVE:
        try:
            from sbir import load_sbir
            import sbir_pages as bp
            _, rows, comps = load_sbir()
            seen = set()
            for r in rows:
                if r["state"] and r["key"] not in seen:
                    seen.add(r["key"])
                    path = bp.comp_path(r["company"], r["key"])
                    c = comps.get(r["key"], {})
                    href = path if path in built else st_href("/sbir/", r["state"], "/sbir/")
                    put(r["company"], r["state"], f"Won SBIR/STTR research awards ({c.get('n', 1)} on record)", href)
        except Exception as e:
            print("company links: SBIR skipped:", e)
    return idx


def company_links_html(site, c, norm):
    idx = getattr(site, "fd_company", None)
    if not idx or not c.get("state"):
        return ""
    items = idx.get((norm(c.get("name")), c["state"]))
    if not items:
        return ""
    lis = "".join(f'<li><a href="{href}">{h(label)}</a></li>' for label, href in items[:4])
    return ('<div class="card fd-links" style="margin-top:1rem"><strong>In the public funding data</strong>'
            f'<ul class="list">{lis}</ul><p class="small">Matched to public records by company name and state; confirm the match before relying on it.</p></div>')


def prepare_freedata(site, norm):
    """Phase 1: build page specs, decide which are indexable, and index companies for cross-links."""
    import sba_pages
    import secoffer_pages
    import usaspend_pages
    import sbir_pages
    import credits_pages
    sections = [("sba", "SBA loans", sba_pages.page_specs), ("crowdfunding", "SEC offerings", secoffer_pages.page_specs),
                ("federal-contracts", "Federal contracts", usaspend_pages.page_specs), ("sbir", "SBIR/STTR", sbir_pages.page_specs),
                ("credits", "Startup credits", credits_pages.page_specs)]
    specs = []
    for key, label, fn in sections:
        if key not in BUILD:
            continue
        try:
            got = fn(site)
        except Exception as e:  # one broken source must not take the site down; check.py catches missing hubs
            import traceback
            traceback.print_exc()
            print(f"Free-data section {label} skipped: {e}")
            got = []
        specs.extend(got)
        print(f"Free-data {label}: {len(got)} pages ({sum(1 for s in got if s['ok'])} pass the quality threshold)")
    cands = [{"path": s["path"], "prio": s["prio"], "n": s["n"], "ok": s["ok"]} for s in specs]
    st, indexable, newly, pending = unlock.plan(cands)
    unlock.save(st)
    site.freedata_indexable = indexable
    site.fd_specs = specs
    site.fd_stats = (st, indexable, newly, pending)
    site.fd_company = _company_index(site, norm, {s["path"] for s in specs})
    print(f"Free-data company cross-links: {len(site.fd_company)} companies matched")


def add_freedata_pages(site):
    """Phase 2: write the pages."""
    specs, (st, indexable, newly, pending) = site.fd_specs, site.fd_stats
    for s in specs:
        site.page(s["path"], s["title"], s["body"], desc=s.get("desc"), ld=s.get("ld"),
                  crumbs_ld=s.get("crumbs"), noindex=s["path"] not in indexable, lastmod=s.get("lastmod"))
    print(f"Free-data unlock: {len(indexable)} indexable of {len(specs)} built; {len(newly)} newly unlocked this run; "
          f"{pending} eligible pages waiting (cap {st['cap_this_week']}/week, {st['week_count']} used in {st['week']})")
