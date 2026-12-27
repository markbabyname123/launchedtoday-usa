"""Render New Companies, Just Merged, and Just Acquired pages."""
from __future__ import annotations

import json
import os
import re
from collections import defaultdict

from common import DATA, SITE_URL, slugify
from registries import ALERTS_CTA, load_new_companies
from deals import load_deals

# Keep individual indexable pages bounded so the Pages file cap stays healthy.
# Cloudflare Pages allows at most 20,000 files per deployment. The cap below is only an upper bound: the
# page count is also limited by SITE_FILE_CEILING (see _detail_budget), so the deploy can never go over.
MAX_COMPANY_DETAIL = int(os.environ.get("MAX_NEW_COMPANY_PAGES", "9300"))
MAX_DEAL_DETAIL = int(os.environ.get("MAX_DEAL_PAGES", "800"))
# Total files we allow in _site/ (Pages limit 20,000; pipeline/check.py fails the run above 19,500).
SITE_FILE_CEILING = int(os.environ.get("SITE_FILE_CEILING", "18500"))
# Room kept for files written after the company detail pages: registry hubs (about 120 today), deal pages
# (about 12 today, bounded by MAX_DEAL_DETAIL), the sitemap and root files.
OTHER_FILES_RESERVE = int(os.environ.get("SITE_FILE_RESERVE", "600"))

TYPE_SLUGS = {
    "LLC": "llc",
    "Corporation": "corporation",
    "Limited partnership": "lp",
    "Nonprofit": "nonprofit",
}
TYPE_LABELS = {v: k for k, v in TYPE_SLUGS.items()}
TYPE_PLURAL = {
    "LLC": "LLCs",
    "Corporation": "corporations",
    "Limited partnership": "limited partnerships",
    "Nonprofit": "nonprofits",
}
TYPE_TITLES = {
    "LLC": "LLCs",
    "Corporation": "Corporations",
    "Limited partnership": "Limited Partnerships",
    "Nonprofit": "Nonprofits",
}


def h(s):
    return (str(s or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            .replace('"', "&quot;").replace("'", "&#39;"))


def _max_date(rows, key="filing_date"):
    dates = [r.get(key) for r in rows if r.get(key)]
    return max(dates) if dates else None


def _type_label(typ, plural=False):
    if plural:
        return TYPE_PLURAL.get(typ, typ)
    return {"LLC": "LLC", "Corporation": "corporation", "Limited partnership": "limited partnership",
            "Nonprofit": "nonprofit"}.get(typ, typ)


def _title_extras(detail):
    """Disambiguate titles when two filings share a name and state."""
    from collections import Counter
    ns = Counter((r["name"].lower(), r["state"]) for r in detail)
    nscd = Counter((r["name"].lower(), r["state"], r.get("city") or "", r.get("filing_date") or "") for r in detail)
    extras = {}
    for r in detail:
        key = (r["name"].lower(), r["state"])
        if ns[key] == 1:
            extras[r["id"]] = ""
            continue
        bits = []
        if r.get("city"):
            bits.append(r["city"])
        if r.get("filing_date"):
            bits.append(r["filing_date"])
        k2 = (r["name"].lower(), r["state"], r.get("city") or "", r.get("filing_date") or "")
        if nscd[k2] > 1 and r.get("id"):
            bits.append(str(r["id"]))
        extras[r["id"]] = (" · " + " · ".join(bits)) if bits else ""
    return extras


def _display_party(s):
    """Shorter party names for titles: drop leading junk and extra share-class tickers."""
    s = (s or "").strip()
    s = re.sub(r"^\s*by\s+", "", s, flags=re.I)
    s = re.sub(r"^(all of the shares of|the shares of|the outstanding shares of)\s+", "", s, flags=re.I)

    def tickers(m):
        parts = [p.strip() for p in m.group(1).split(",")]
        if parts and all(re.fullmatch(r"[A-Z][A-Z0-9.-]{1,7}", p) for p in parts):
            return f" ({parts[0]})"
        return m.group(0)

    s = re.sub(r"\s*\(([^)]+)\)", tickers, s)
    return re.sub(r"\s+", " ", s).strip()


def _norm_name(s: str) -> str:
    s = s.lower()
    s = re.sub(r"[.,'\"()]", " ", s)
    s = re.sub(r"\b(incorporated|inc|llc|l l c|l\.l\.c|corp|corporation|ltd|limited|co|lp|l p|l\.p)\b", " ", s)
    return re.sub(r"[^a-z0-9]+", "", s)


def _cta():
    return (
        '<p class="cta">Want daily email alerts with more filing detail? '
        f'<a href="{ALERTS_CTA}">Get daily alerts</a> from New Business Lead Alerts.</p>'
    )


def _place(r):
    bits = [x for x in (r.get("city"), r.get("county"), r.get("state_name") or r.get("state")) if x]
    return ", ".join(bits)


def is_indexable_company(r):
    # Name-only rows stay on hub pages so we do not publish thousands of thin URLs.
    return bool(r.get("name") and r.get("entity_type") and r.get("state") and r.get("filing_date")
                and (r.get("city") or r.get("county")))


def _company_matches(site, name: str):
    key = _norm_name(name)
    if not key or len(key) < 5:
        return []
    out = []
    for c in site.companies:
        if _norm_name(c["name"]) == key:
            out.append(c)
    return out[:5]


def _itemlist(path, name, items):
    els = []
    for i, (n, u) in enumerate(items[:30], 1):
        els.append({"@type": "ListItem", "position": i, "name": n, "url": SITE_URL + u})
    if not els:
        return None
    return {"@type": "ItemList", "name": name, "url": SITE_URL + path, "itemListElement": els}


def _org(r):
    org = {
        "@type": "Organization",
        "name": r["name"],
        "url": SITE_URL + f"/new-companies/company/{r['slug']}/",
    }
    addr = {}
    if r.get("city"):
        addr["addressLocality"] = r["city"]
    if r.get("county"):
        addr["addressRegion"] = r["county"]
    if r.get("state"):
        addr.setdefault("addressRegion", r["state"])
        addr["addressCountry"] = "US"
    if addr:
        addr["@type"] = "PostalAddress"
        org["address"] = addr
    if r.get("registry_url"):
        org["sameAs"] = [r["registry_url"]]
    return org


PINNED_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "new-companies", "pinned.txt")


def _load_pinned():
    """Slugs that already earn Google traffic. They are published ahead of the newest-first cut, as long as the
    filing is still in data/new-companies/latest.json. One slug per line; # starts a comment."""
    try:
        with open(PINNED_PATH, encoding="utf-8") as f:
            return [ln.split("#")[0].strip() for ln in f if ln.split("#")[0].strip()]
    except OSError:
        return []


def _detail_budget(site):
    """How many company detail pages fit under SITE_FILE_CEILING, newest filings first.

    files already written + free-data pages still to be written + a reserve for the registry hubs, deal pages and
    sitemap. If other sections grow, the oldest company pages are trimmed first so the deploy never fails
    on the Pages file limit."""
    pending_freedata = len(getattr(site, "fd_specs", None) or [])
    room = SITE_FILE_CEILING - site.files - pending_freedata - OTHER_FILES_RESERVE
    return max(0, min(MAX_COMPANY_DETAIL, room)), room


def add_registry_pages(site):
    data = load_new_companies()
    deals = load_deals()
    records = data.get("records") or []
    deal_rows = deals.get("records") or []
    site.new_companies = records
    site.deals = deal_rows
    site.registry_meta = data
    site.deals_meta = deals

    matches = {r["id"]: _company_matches(site, r["name"]) for r in records}

    indexable = [r for r in records if is_indexable_company(r)]
    indexable.sort(key=lambda r: (r["filing_date"], r["name"]), reverse=True)
    budget, room = _detail_budget(site)
    pinned = set(_load_pinned())
    pins = [r for r in indexable if r["slug"] in pinned][:budget]
    detail = pins + [r for r in indexable if r["slug"] not in pinned][:max(0, budget - len(pins))]
    detail.sort(key=lambda r: (r["filing_date"], r["name"]), reverse=True)
    detail_ids = {r["id"] for r in detail}
    print(f"Registry company pages: {len(indexable)} indexable, cap {MAX_COMPANY_DETAIL}, file room {room} "
          f"(ceiling {SITE_FILE_CEILING}, {site.files} files written so far, {len(getattr(site, 'fd_specs', None) or [])} free-data pages pending) "
          f"-> publishing {len(detail)}")
    if len(detail) < min(MAX_COMPANY_DETAIL, len(indexable)):
        print(f"NOTE: file ceiling trimmed company pages to {len(detail)} (cap {MAX_COMPANY_DETAIL}); oldest filings dropped first")

    _write_new_companies_hubs(site, data, records, detail_ids, matches)
    extras = _title_extras(detail)
    for r in detail:
        _write_company_page(site, r, matches.get(r["id"]) or [], extras.get(r["id"]) or "")

    merged = [d for d in deal_rows if d.get("kind") == "merged"]
    acquired = [d for d in deal_rows if d.get("kind") == "acquired"]
    _write_deal_hub(site, "merged", merged)
    _write_deal_hub(site, "acquired", acquired)
    for d in merged + acquired:
        if d.get("has_parties"):
            _write_deal_page(site, d, matches_for_deal(site, d))
    print(f"Registry pages: {len(records)} new companies ({len(detail)} indexable detail pages); "
          f"{len(merged)} just merged, {len(acquired)} just acquired")


def matches_for_deal(site, d):
    found = []
    seen = set()
    for name in (d.get("acquirer"), d.get("target"), d.get("filer")):
        for c in _company_matches(site, name or ""):
            if c["slug"] not in seen:
                seen.add(c["slug"])
                found.append(c)
    return found[:6]


def _write_new_companies_hubs(site, data, records, detail_ids, matches):
    by_state = defaultdict(list)
    by_type = defaultdict(list)
    by_state_date = defaultdict(list)
    for r in records:
        by_state[r["state"]].append(r)
        by_type[r["entity_type"]].append(r)
        by_state_date[(r["state"], r["filing_date"])].append(r)

    def rec_li(r, include_page=True):
        path = f"/new-companies/company/{r['slug']}/" if r["id"] in detail_ids else ""
        name_html = f'<a href="{path}">{h(r["name"])}</a>' if path else h(r["name"])
        bits = [h(r["entity_type"]), h(r.get("state_name") or r["state"]), h(r["filing_date"])]
        place = _place(r)
        if place:
            bits.append(h(place))
        if r.get("status"):
            bits.append(h(r["status"]))
        return f'<li><strong>{name_html}</strong> <span class="small">{" · ".join(bits)}</span></li>'

    # Main hub
    type_links = "".join(
        f'<li><a href="/new-companies/{TYPE_SLUGS[t]}/">{h(t)}</a> ({len(by_type[t])})</li>'
        for t in TYPE_SLUGS if by_type.get(t)
    )
    state_links = "".join(
        f'<li><a href="/new-companies/{slugify(STATES_NAME(st))}/">{h(STATES_NAME(st))}</a> ({len(rows)})</li>'
        for st, rows in sorted(by_state.items(), key=lambda kv: -len(kv[1]))
    )
    recent = records[:40]
    item_ld = _itemlist("/new-companies/", "Newly registered US companies",
                        [(r["name"], f"/new-companies/company/{r['slug']}/") for r in recent if r["id"] in detail_ids])
    since = data.get("since") or ""
    until = data.get("until") or ""
    body = (
        '<section id="listings">'
        f'<h1>New companies registered in the USA</h1>'
        f'<p class="lead">{len(records)} newly registered LLCs, corporations, limited partnerships, and nonprofits '
        f'from free official state filings{(" between " + since + " and " + until) if since else ""}. '
        "These are state registration records, not product launches and not SEC Form D fundraising notices. "
        "Street addresses and individual owner names are not published here.</p>"
        + _cta()
        + '<h2>By entity type</h2><ul class="list">' + (type_links or "<li>None in this window.</li>") + "</ul>"
        + '<h2>By state</h2><ul class="list">' + (state_links or "<li>None in this window.</li>") + "</ul>"
        + '<h2>Newest filings</h2><ul class="list">' + "".join(rec_li(r) for r in recent) + "</ul>"
        + _sources_note(data)
        + "</section>"
    )
    site.page("/new-companies/", "New Companies Registered in the USA | LaunchedToday USA", body,
              desc="Newly registered LLCs, corporations, limited partnerships, and nonprofits from free official US state filings. Updated daily.",
              ld=[item_ld] if item_ld else None,
              crumbs_ld=[("Today", "/"), ("New companies", "/new-companies/")],
              lastmod=_max_date(records))

    for typ, typ_slug in TYPE_SLUGS.items():
        rows = by_type.get(typ) or []
        path = f"/new-companies/{typ_slug}/"
        plural = TYPE_PLURAL[typ]
        state_bits = "".join(
            f'<li><a href="/new-companies/{slugify(STATES_NAME(st))}/{typ_slug}/">{h(STATES_NAME(st))}</a> ({sum(1 for r in rows if r["state"]==st)})</li>'
            for st in sorted({r["state"] for r in rows}, key=lambda s: STATES_NAME(s))
        )
        ld = _itemlist(path, f"New {plural}",
                       [(r["name"], f"/new-companies/company/{r['slug']}/") for r in rows[:30] if r["id"] in detail_ids])
        body = (
            f'<h1>New {h(plural)} registered in the USA</h1>'
            f'<p class="lead">{len(rows)} newly registered {h(plural)} in the current official-records window. '
            f'See also the full <a href="/new-companies/">new companies</a> directory.</p>'
            + _cta()
            + ('<h2>By state</h2><ul class="list">' + state_bits + "</ul>" if state_bits else "")
            + '<h2>Listings</h2><ul class="list">' + "".join(rec_li(r) for r in rows[:400]) + "</ul>"
            + (f'<p class="small">Showing the 400 most recent of {len(rows)}. Use a state hub for the rest.</p>' if len(rows) > 400 else "")
        )
        site.page(path, f"New {TYPE_TITLES[typ]} Registered in the USA | LaunchedToday USA", body,
                  desc=f"Newly registered {plural} from free official US state filings. Updated daily.",
                  ld=[ld] if ld else None,
                  crumbs_ld=[("Today", "/"), ("New companies", "/new-companies/"), (typ, path)],
                  lastmod=_max_date(rows))

    for st, rows in by_state.items():
        st_slug = slugify(STATES_NAME(st))
        st_name = STATES_NAME(st)
        path = f"/new-companies/{st_slug}/"
        dates = sorted({r["filing_date"] for r in rows}, reverse=True)
        date_links = "".join(
            f'<li><a href="/new-companies/{st_slug}/{d}/">{h(d)}</a> ({sum(1 for r in rows if r["filing_date"]==d)})</li>'
            for d in dates
        )
        type_bits = "".join(
            f'<li><a href="/new-companies/{st_slug}/{TYPE_SLUGS[t]}/">{h(t)}</a> ({sum(1 for r in rows if r["entity_type"]==t)})</li>'
            for t in TYPE_SLUGS if any(r["entity_type"] == t for r in rows)
        )
        ld = _itemlist(path, f"New companies in {st_name}",
                       [(r["name"], f"/new-companies/company/{r['slug']}/") for r in rows[:30] if r["id"] in detail_ids])
        body = (
            f'<h1>New companies registered in {h(st_name)}</h1>'
            f'<p class="lead">{len(rows)} newly registered LLCs, corporations, limited partnerships, and nonprofits '
            f'in {h(st_name)} from official state filings in the current window.</p>'
            + ('<p class="small"><strong>NYC startups:</strong> <a href="/#established-startups">Established Startups</a>, a list of New York City startups with industry, founders, stage, investors, and website.</p>'
               if st == "NY" and os.path.exists(os.path.join(DATA, "nyc-startups.json")) else "")
            + _cta()
            + ('<h2>By entity type</h2><ul class="list">' + type_bits + "</ul>" if type_bits else "")
            + '<h2>By filing date</h2><ul class="list">' + date_links + "</ul>"
            + '<h2>Newest in this state</h2><ul class="list">' + "".join(rec_li(r) for r in rows[:200]) + "</ul>"
        )
        site.page(path, f"New Companies Registered in {st_name} | LaunchedToday USA", body,
                  desc=f"Newly registered companies in {st_name} from official state filings. Updated daily.",
                  ld=[ld] if ld else None,
                  crumbs_ld=[("Today", "/"), ("New companies", "/new-companies/"), (st_name, path)],
                  lastmod=_max_date(rows))

        for typ, typ_slug in TYPE_SLUGS.items():
            trows = [r for r in rows if r["entity_type"] == typ]
            if not trows:
                continue
            tpath = f"/new-companies/{st_slug}/{typ_slug}/"
            plural = TYPE_PLURAL[typ]
            titled = TYPE_TITLES[typ]
            tld = _itemlist(tpath, f"New {plural} in {st_name}",
                            [(r["name"], f"/new-companies/company/{r['slug']}/") for r in trows[:30] if r["id"] in detail_ids])
            body = (
                f'<h1>New {h(plural)} in {h(st_name)}</h1>'
                f'<p class="lead">{len(trows)} official {h(st_name)} filings for newly registered {h(plural)} in the current window.</p>'
                + _cta()
                + '<ul class="list">' + "".join(rec_li(r) for r in trows[:500]) + "</ul>"
            )
            site.page(tpath, f"New {titled} Registered in {st_name} | LaunchedToday USA", body,
                      desc=f"Newly registered {plural} in {st_name} from official filings. Updated daily.",
                      ld=[tld] if tld else None,
                      crumbs_ld=[("Today", "/"), ("New companies", "/new-companies/"), (st_name, path), (titled, tpath)],
                      lastmod=_max_date(trows))

        for d in dates:
            drows = by_state_date[(st, d)]
            dpath = f"/new-companies/{st_slug}/{d}/"
            dld = _itemlist(dpath, f"New companies in {st_name} filed {d}",
                            [(r["name"], f"/new-companies/company/{r['slug']}/") for r in drows if r["id"] in detail_ids])
            body = (
                f'<h1>New companies in {h(st_name)} filed {h(d)}</h1>'
                f'<p class="lead">{len(drows)} official {h(st_name)} registrations dated {h(d)}.</p>'
                + _cta()
                + '<ul class="list">' + "".join(rec_li(r) for r in drows) + "</ul>"
            )
            site.page(dpath, f"New Companies in {st_name} filed {d} | LaunchedToday USA", body,
                      desc=f"Official {st_name} company registrations dated {d}.",
                      ld=[dld] if dld else None,
                      crumbs_ld=[("Today", "/"), ("New companies", "/new-companies/"), (st_name, path), (d, dpath)],
                      lastmod=d)


def STATES_NAME(st):
    from common import STATES
    return STATES.get(st, st)


def _sources_note(data):
    bits = []
    for s in data.get("sources") or []:
        page = s.get("page") or ""
        label = s.get("label") or s.get("state")
        bits.append(f'<li>{h(label)}' + (f' (<a href="{h(page)}">source</a>)' if page else "") + "</li>")
    skipped = "".join(
        f'<li>{h(s.get("state"))}: {h(s.get("reason"))}</li>' for s in (data.get("skipped") or [])
    )
    return (
        '<h2>Sources</h2><p class="small">Only free official bulk or open-data feeds that allow reuse are included. '
        "This directory is rebuilt automatically each morning on GitHub Actions and Cloudflare Pages. "
        "It does not depend on a local computer.</p>"
        + ("<ul class=\"list\">" + "".join(bits) + "</ul>" if bits else "")
        + ('<h3>States not included</h3><ul class="list">' + skipped + "</ul>" if skipped else "")
    )


def _write_company_page(site, r, related, title_extra=""):
    path = f"/new-companies/company/{r['slug']}/"
    place = _place(r)
    related_html = ""
    if related:
        related_html = (
            '<h2>Also in the launch and Form D directory</h2><ul class="list">'
            + "".join(
                f'<li><a href="/company/{h(c["slug"])}/">{h(c["name"])}</a> '
                f'<span class="small">{h(c["date"])}</span></li>'
                for c in related
            )
            + "</ul>"
        )
    rows = [
        ("Entity type", r.get("entity_type")),
        ("State", r.get("state_name") or r.get("state")),
        ("Filing date", r.get("filing_date")),
        ("Status", r.get("status")),
        ("City", r.get("city")),
        ("County", r.get("county")),
    ]
    table = "".join(
        f"<tr><th>{h(k)}</th><td>{h(v)}</td></tr>" for k, v in rows if v
    )
    official = f'<p><a href="{h(r["registry_url"])}">Official registry record</a></p>' if r.get("registry_url") else ""
    body = (
        f'<h1>{h(r["name"])}</h1>'
        f'<p class="lead">{h(r["name"])} is {"an" if r["entity_type"] in ("LLC", "Limited partnership") else "a"} {h(r["entity_type"])} registered in {h(r.get("state_name") or r["state"])}'
        f'{(" on " + h(r["filing_date"])) if r.get("filing_date") else ""}'
        f'{(" in " + h(place)) if place else ""}. '
        "This page uses only free official registration fields. It is not a product launch and not an SEC Form D filing.</p>"
        f'<table class="card" style="width:100%">{table}</table>'
        + official
        + _cta()
        + related_html
        + f'<p class="small">Source: {h(r.get("source") or "Official state filing")}. '
        f'See all <a href="/new-companies/">new companies</a>'
        f'{(" and <a href=\"/new-companies/" + slugify(r.get("state_name") or "") + "/\">" + h(r.get("state_name") or "") + " filings</a>") if r.get("state_name") else ""}.</p>'
    )
    typ = r["entity_type"]
    typ_label = _type_label(typ)
    art = "an" if typ == "LLC" else "a"
    state = r.get("state_name") or r["state"]
    title = f'{r["name"]} | New {typ} in {state}{title_extra} | LaunchedToday USA'
    desc = (
        f'{r["name"]} is {art} {typ_label} registered in {state}'
        f'{(" on " + r["filing_date"]) if r.get("filing_date") else ""}. Official state filing.'
    )
    site.page(path, title, body, desc=desc, ld=[_org(r)], lastmod=r.get("filing_date"),
              crumbs_ld=[("Today", "/"), ("New companies", "/new-companies/"),
                         (r.get("state_name") or r["state"], f"/new-companies/{slugify(r.get('state_name') or r['state'])}/"),
                         (r["name"], path)])


def _write_deal_hub(site, kind, rows):
    path = "/just-merged/" if kind == "merged" else "/just-acquired/"
    title_plain = "Just merged" if kind == "merged" else "Just acquired"
    h1 = "Just merged" if kind == "merged" else "Just acquired"
    lead = (
        "Recent SEC filings that report a merger agreement, merger proxy, Form 425, or Form S-4."
        if kind == "merged"
        else "Recent SEC filings that report a completed acquisition (8-K Item 2.01) or a tender offer (SC TO-T)."
    )
    def li(d):
        href = f"{path}{d['slug']}/" if d.get("has_parties") else d.get("filing_url")
        label = _display_party(d.get("acquirer") or d.get("filer") or "SEC filer")
        target = _display_party(d.get("target") or "")
        if target:
            label += f" and {target}"
        ext = ' rel="noopener"' if href.startswith("http") else ""
        return (
            f'<li><a href="{h(href)}"{ext}>{h(label)}</a> '
            f'<span class="small">{h(d.get("form"))} · {h(d.get("filed"))}</span></li>'
        )
    dated = defaultdict(list)
    for d in rows:
        dated[d.get("filed") or ""].append(d)
    sections = []
    for day in sorted(dated, reverse=True):
        sections.append(f'<h2>{h(day)}</h2><ul class="list">' + "".join(li(d) for d in dated[day]) + "</ul>")
    ld = _itemlist(path, title_plain,
                   [(f'{_display_party(d.get("acquirer") or d.get("filer"))} and {_display_party(d.get("target") or "")}'.strip(" and"),
                     f"{path}{d['slug']}/")
                    for d in rows if d.get("has_parties")][:30])
    body = (
        '<section id="listings">'
        f"<h1>{h1}</h1>"
        f'<p class="lead">{len(rows)} {lead} Names and short summaries come only from the filing. '
        "Amounts are shown only when the filing itself states them, and nothing is invented.</p>"
        + ("".join(sections) if sections else "<p>No filings in the current window. The daily job checks EDGAR every morning.</p>")
        + '<p class="small">Source: <a href="https://www.sec.gov/search-filings">SEC EDGAR</a>. '
        "This section is rebuilt automatically each morning on GitHub Actions and Cloudflare Pages.</p>"
        + "</section>"
    )
    site.page(path, f"{title_plain} | SEC filings | LaunchedToday USA", body,
              desc=f"{title_plain} companies from recent SEC EDGAR filings. Updated daily from official records.",
              ld=[ld] if ld else None,
              crumbs_ld=[("Today", "/"), (title_plain, path)],
              lastmod=_max_date(rows, "filed"))


def _write_deal_page(site, d, related):
    kind = d["kind"]
    base = "/just-merged/" if kind == "merged" else "/just-acquired/"
    path = f"{base}{d['slug']}/"
    title_plain = "Just merged" if kind == "merged" else "Just acquired"
    acquirer = _display_party(d.get("acquirer") or d.get("filer") or "")
    target = _display_party(d.get("target") or "")
    parties = acquirer
    if target:
        parties = f"{acquirer} and {target}" if acquirer else target
    orgs = []
    seen = set()
    for name in (acquirer, target):
        if name and name.lower() not in seen:
            seen.add(name.lower())
            orgs.append({"@type": "Organization", "name": name})
    related_html = ""
    if related:
        related_html = (
            '<h2>Related company profiles on this site</h2><ul class="list">'
            + "".join(f'<li><a href="/company/{h(c["slug"])}/">{h(c["name"])}</a></li>' for c in related)
            + "</ul>"
        )
    body = (
        f"<h1>{h(parties)}</h1>"
        f'<p class="lead">SEC {h(d.get("form"))} filed {h(d.get("filed"))}'
        f'{(" by " + h(d.get("filer"))) if d.get("filer") else ""}.</p>'
        + (f'<p>{h(d["summary"])}</p>' if d.get("summary") else "")
        + f'<p><a href="{h(d["filing_url"])}">Read the official SEC filing</a></p>'
        + related_html
        + f'<p class="small">The summary above is taken from the filing text. Figures are included only if the filing states them. '
        f'See all <a href="{base}">{title_plain.lower()}</a> filings.</p>'
    )
    title = f"{parties} | {title_plain} | {d.get('filed')} | LaunchedToday USA"
    desc = f"{parties}: SEC {d.get('form')} filed {d.get('filed')}. Official EDGAR filing."
    site.page(path, title, body, desc=desc, ld=orgs or None, lastmod=d.get("filed"),
              crumbs_ld=[("Today", "/"), (title_plain, base), (parties, path)])
