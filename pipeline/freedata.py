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


def dataset_ld(path, name, desc, source_name, source_url, license_text, date_modified=None):
    d = {"@type": "Dataset", "name": name, "description": desc, "url": SITE_URL + path,
         "isAccessibleForFree": True, "license": license_text,
         "creator": {"@type": "Organization", "name": source_name, "url": source_url},
         "isBasedOn": source_url}
    if date_modified:
        d["dateModified"] = date_modified
    return d


def add_freedata_pages(site):
    import sba_pages
    import secoffer_pages
    sections = [("SBA loans", sba_pages.page_specs), ("SEC offerings", secoffer_pages.page_specs)]
    specs = []
    for label, fn in sections:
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
    for s in specs:
        site.page(s["path"], s["title"], s["body"], desc=s.get("desc"), ld=s.get("ld"),
                  crumbs_ld=s.get("crumbs"), noindex=s["path"] not in indexable, lastmod=s.get("lastmod"))
    print(f"Free-data unlock: {len(indexable)} indexable of {len(specs)} built; {len(newly)} newly unlocked this run; "
          f"{pending} eligible pages waiting (cap {st['cap_this_week']}/week, {st['week_count']} used in {st['week']})")
