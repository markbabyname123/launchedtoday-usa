"""Federal contracts won by small businesses: national, state, city, agency and industry hubs (USAspending.gov)."""
from __future__ import annotations

from collections import Counter, defaultdict

from common import slugify
from freedata import (FILTER_JS, STATES, cta, dataset_ld, filter_box, h, join_and, median, pct, plural, top, usd,
                      usd_exact)
from usaspend import MIN_AMOUNT, load_usaspending

BASE = "/federal-contracts/"
SITE = "https://www.usaspending.gov/"
TABLE_MAX = 400
STATE_BUILD, STATE_INDEX = 5, 20
CITY_BUILD, CITY_INDEX = 10, 20
AGENCY_MIN = 40
IND_MIN = 80
SRC = (
    '<p class="small">Source: <a href="' + SITE + '">USAspending.gov</a> (U.S. Department of the Treasury), public domain. '
    "New contract awards (definitive contracts, purchase orders, delivery and task orders, BPA calls) of at least "
    f"${MIN_AMOUNT:,} where the contracting officer marked the recipient as a small business, first awarded {{since}} to {{through}}. "
    "Award value is the current total value reported for the award and can change with later modifications. Refreshed daily. "
    "Street addresses are not published here. LaunchedToday USA is not affiliated with USAspending.gov or any agency.</p>"
)


def st_slug(st):
    return slugify(STATES.get(st, st))


def link_of(r):
    return f"{SITE}award/{r['gid']}" if r.get("gid") else SITE


def stats(rows):
    amts = [r["amount"] for r in rows]
    return {"n": len(rows), "total": sum(amts), "median": median(amts),
            "biggest": max(rows, key=lambda r: r["amount"]) if rows else None,
            "agency": Counter(r["agency"] for r in rows), "sub": Counter(r["sub"] for r in rows),
            "ind": Counter(r["industry"] for r in rows if r["industry"]),
            "firms": Counter(r["name"] for r in rows), "states": Counter(r["state"] for r in rows),
            "cities": Counter(r["city"] for r in rows if r["city"]),
            "m1": sum(1 for a in amts if a >= 1_000_000)}


def narrative(s, place, since, through, nat=None, parent=None):
    out = [f"Federal agencies made {plural(s['n'], 'new contract award')} of ${MIN_AMOUNT:,} or more to small businesses in "
           f"{h(place)} between {since} and {through}, worth {usd(s['total'])} in total award value. "
           f"The median award was {usd_exact(s['median'])}, and {s['m1']:,} ({pct(s['m1'], s['n'])}%) were worth $1 million or more."]
    b = s["biggest"]
    if b:
        out.append(f"The largest was {usd_exact(b['amount'])} to {h(b['name'])} from {h(b['sub'] or b['agency'])}"
                   + (f" for {h(b['industry'].lower())}" if b["industry"] else "") + f", awarded {b['date']}.")
    ag = top(s["agency"])
    if ag:
        out.append("The busiest buyers were " + join_and([f"{h(k)} ({v:,})" for k, v in ag]) + ".")
    ind = top(s["ind"])
    if ind:
        out.append("The most common industries were " + join_and([f"{h(k.lower())} ({v:,})" for k, v in ind]) + ".")
    firms = [x for x in s["firms"].most_common(3) if x[1] > 1]
    if firms:
        out.append("Small businesses with the most new awards: " + join_and([f"{h(k)} ({v:,})" for k, v in firms]) + ".")
    if parent:
        out.append(f"That is {pct(s['n'], parent[1])}% of all such awards in {h(parent[0])}.")
    return '<p class="lead">' + " ".join(out) + "</p>"


def award_table(tid, rows, agencies, show_city=True, show_state=True):
    head = ("<th>Small business</th>" + ("<th>Location</th>" if (show_city or show_state) else "")
            + "<th>Agency</th><th>Awarded</th><th class=num>Award value</th><th>Type</th><th>Industry (NAICS)</th><th>What it buys</th>")
    body = []
    for r in rows[:TABLE_MAX]:
        loc = ", ".join(x for x in ((r["city"] if show_city else ""), (r["state"] if show_state else "")) if x)
        txt = " ".join([r["name"], r["city"], r["agency"], r["sub"], r["industry"], r["psc"], r["desc"], r["naics"]]).lower()
        akey = slugify(r["agency"]) if r["agency"] in agencies else "other"
        body.append(
            f'<tr data-t="{h(txt)}" data-a="{r["amount"]}" data-ag="{akey}" data-big="{"yes" if r["amount"] >= 1_000_000 else "no"}">'
            f'<td><a href="{h(link_of(r))}" rel="nofollow">{h(r["name"])}</a></td>'
            + (f"<td>{h(loc)}</td>" if (show_city or show_state) else "")
            + f'<td>{h(r["sub"] or r["agency"])}</td><td>{h(r["date"])}</td><td class=num>{usd_exact(r["amount"])}</td>'
            f'<td>{h(r["type"])}</td><td>{h(r["industry"] or "—")}</td><td class="small">{h(r["desc"] or r["psc"])}</td></tr>')
    note = (f'<p class="small">Showing the {TABLE_MAX} most recent of {len(rows):,} awards. The figures above count all of them.</p>'
            if len(rows) > TABLE_MAX else "")
    flt = filter_box(tid, "award", "awards",
                     selects=[("ag", "Agency", [(slugify(a), a) for a in agencies] + [("other", "Other agencies")]),
                              ("big", "Size", [("yes", "$1 million or more"), ("no", "Under $1 million")])],
                     search_ph="Company, agency, product or service", amount_label="Minimum award ($)")
    return (flt + f'<div class="dtable-wrap"><table class="dtable" id="{tid}"><thead><tr>{head}</tr></thead><tbody>'
            + "".join(body) + "</tbody></table></div>" + note)


def page_specs(site):
    meta, rows = load_usaspending()
    if not rows:
        print("USAspending data missing; run pipeline/usaspend.py")
        return []
    since, through = meta.get("since", ""), meta.get("through", "")
    lic = "Public domain (U.S. government data)"
    specs = []
    nat = stats(rows)
    by_state, by_city, by_ag, by_ind = defaultdict(list), defaultdict(list), defaultdict(list), defaultdict(list)
    for r in rows:
        by_state[r["state"]].append(r)
        if r["city"]:
            by_city[(r["state"], r["city"].upper())].append(r)
        by_ag[r["agency"]].append(r)
        if r["industry"]:
            by_ind[(r["naics"], r["industry"])].append(r)
    state_ok = {k for k, v in by_state.items() if len(v) >= STATE_BUILD and k in STATES}
    city_path = {}
    for (st, cu), rs in by_city.items():
        if len(rs) >= CITY_BUILD and st in state_ok:
            name = Counter(r["city"] for r in rs).most_common(1)[0][0]
            city_path[(st, cu)] = (f"{BASE}{st_slug(st)}/{slugify(name)}/", name)
    ag_path = {k: f"{BASE}agency/{slugify(k)}/" for k, v in by_ag.items() if k and len(v) >= AGENCY_MIN}
    ind_path = {k: f"{BASE}industry/{slugify(k[1])[:70]}-{k[0]}/" for k, v in by_ind.items() if len(v) >= IND_MIN}
    top_ag = [k for k, _ in nat["agency"].most_common(8) if k]

    def ag_links(counter, k=12):
        return join_and([(f'<a href="{ag_path[a]}">{h(a)}</a> ({v:,})' if a in ag_path else f"{h(a)} ({v:,})")
                         for a, v in counter.most_common(k) if a])

    def ind_links(rs, k=12):
        c = Counter((r["naics"], r["industry"]) for r in rs if r["industry"])
        return join_and([(f'<a href="{ind_path[key]}">{h(key[1])}</a> ({v:,})' if key in ind_path else f"{h(key[1])} ({v:,})")
                         for key, v in c.most_common(k)])

    def state_table():
        trs = []
        for st, rs in sorted(by_state.items(), key=lambda kv: -len(kv[1])):
            if st not in STATES:
                continue
            s = stats(rs)
            nm = STATES[st]
            cell = f'<a href="{BASE}{st_slug(st)}/">{h(nm)}</a>' if st in state_ok else h(nm)
            trs.append(f'<tr data-t="{h(nm.lower() + " " + st.lower())}" data-a="{s["total"]}"><td>{cell}</td><td class=num>{s["n"]:,}</td>'
                       f'<td class=num>{usd_exact(s["total"])}</td><td class=num>{usd_exact(s["median"])}</td></tr>')
        return (filter_box("fc-states", "state", "states", search_ph="State name", amount_label="Minimum total ($)")
                + '<div class="dtable-wrap"><table class="dtable" id="fc-states"><thead><tr><th>State</th><th class=num>Awards</th>'
                  '<th class=num>Total value</th><th class=num>Median award</th></tr></thead><tbody>' + "".join(trs) + "</tbody></table></div>")

    body = (
        '<p class="kicker">Public records · USAspending.gov</p><h1>Federal contracts won by small businesses</h1>'
        + narrative(nat, "the United States", since, through)
        + "<p>Every award below was reported to the Federal Procurement Data System by the buying agency and published on "
          "USAspending.gov. Use it to see which agencies buy what you sell, who is winning in your state, and how big typical "
          "first awards are.</p>"
        + cta("fc-hub", "Get new US companies, funding filings and public-records data in a free daily list.")
        + "<h2>By state</h2><p>Type a state or set a minimum total; the counts update as you type.</p>" + state_table()
        + "<h2>By agency</h2><p>" + ag_links(nat["agency"], 25) + ".</p>"
        + "<h2>By industry</h2><p>" + ind_links(rows, 25) + ".</p>"
        + "<h2>Most recent awards</h2>" + award_table("fc-us", rows, top_ag)
        + '<p><a href="/sba-loans/">SBA loans by state</a> · <a href="/crowdfunding/">Crowdfunding offerings</a></p>'
        + SRC.format(since=since, through=through) + FILTER_JS)
    specs.append({"path": BASE, "prio": 0, "n": nat["n"], "ok": True,
                  "title": f"Federal Contracts Won by Small Businesses: {nat['n']:,} New Awards in the Last 12 Months",
                  "desc": f"{nat['n']:,} new federal contracts of $100k+ to small businesses worth {usd(nat['total'])}, by state, city, agency and industry. Official USAspending data, updated daily.",
                  "body": body, "lastmod": through, "crumbs": [("Today", "/"), ("Federal contracts", BASE)],
                  "ld": [dataset_ld(BASE, "New federal contract awards to US small businesses",
                                    "Contract awards of $100,000 or more marked as small business, from USAspending.gov.",
                                    "USAspending.gov", SITE, lic, through)]})

    for st in state_ok:
        rs = by_state[st]
        nm = STATES[st]
        s = stats(rs)
        cities = [(city_path[(st, cu)], len(by_city[(st, cu)])) for (s2, cu) in by_city if s2 == st and (s2, cu) in city_path]
        cities.sort(key=lambda x: -x[1])
        city_html = join_and([f'<a href="{p}">{h(n)}</a> ({c:,})' for (p, n), c in cities[:30]])
        body = (
            f'<p class="kicker">Public records · USAspending.gov</p><h1>Federal contracts won by small businesses in {h(nm)}</h1>'
            + narrative(s, nm, since, through, parent=("the United States", nat["n"]))
            + (f"<h2>Cities</h2><p>{city_html}.</p>" if city_html else "")
            + "<h2>Agencies buying from " + h(nm) + " small businesses</h2><p>" + ag_links(s["agency"]) + ".</p>"
            + "<h2>Industries</h2><p>" + ind_links(rs) + ".</p>"
            + cta("fc-state", f"Get new {nm} companies and funding filings in a free daily list.")
            + "<h2>Most recent awards</h2>" + award_table("fc-st", rs, [k for k, _ in s["agency"].most_common(8) if k], show_state=False)
            + f'<p><a href="{BASE}">All states</a> · <a href="/sba-loans/{st_slug(st)}/">SBA loans in {h(nm)}</a></p>'
            + SRC.format(since=since, through=through) + FILTER_JS)
        specs.append({"path": f"{BASE}{st_slug(st)}/", "prio": 1, "n": s["n"], "ok": s["n"] >= STATE_INDEX,
                      "title": f"{nm} Small Business Federal Contracts: {s['n']:,} New Awards, {usd(s['total'])} (Last 12 Months)",
                      "desc": f"{s['n']:,} new federal contracts of $100k+ won by {nm} small businesses: agencies, industries, cities and the latest awards.",
                      "body": body, "lastmod": through,
                      "crumbs": [("Today", "/"), ("Federal contracts", BASE), (nm, f"{BASE}{st_slug(st)}/")]})

    for (st, cu), (path, cname) in city_path.items():
        rs = by_city[(st, cu)]
        nm = STATES[st]
        s = stats(rs)
        body = (
            f'<p class="kicker">Public records · USAspending.gov</p><h1>Federal contracts won by small businesses in {h(cname)}, {h(st)}</h1>'
            + narrative(s, f"{cname}, {nm}", since, through, parent=(nm, len(by_state[st])))
            + "<h2>Industries</h2><p>" + ind_links(rs, 8) + ".</p>"
            + cta("fc-city", f"Get new {cname} companies and funding filings in a free daily list.")
            + "<h2>Awards</h2>" + award_table("fc-city", rs, [k for k, _ in s["agency"].most_common(6) if k], show_city=False, show_state=False)
            + f'<p><a href="{BASE}{st_slug(st)}/">All of {h(nm)}</a> · <a href="{BASE}">All states</a></p>'
            + SRC.format(since=since, through=through) + FILTER_JS)
        specs.append({"path": path, "prio": 3, "n": s["n"], "ok": s["n"] >= CITY_INDEX,
                      "title": f"{cname}, {st} Small Business Federal Contracts: {s['n']:,} New Awards (Last 12 Months)",
                      "desc": f"{s['n']:,} new federal contracts of $100k+ won by small businesses in {cname}, {nm}, worth {usd(s['total'])}. Agencies, industries, awards.",
                      "body": body, "lastmod": through,
                      "crumbs": [("Today", "/"), ("Federal contracts", BASE), (nm, f"{BASE}{st_slug(st)}/"), (cname, path)]})

    for ag, path in ag_path.items():
        rs = by_ag[ag]
        s = stats(rs)
        sts = join_and([(f'<a href="{BASE}{st_slug(k)}/">{h(STATES.get(k, k))}</a> ({v:,})' if k in state_ok else f"{h(k)} ({v:,})")
                        for k, v in top(s["states"], 10)])
        subs = join_and([f"{h(k)} ({v:,})" for k, v in top(s["sub"], 8)])
        body = (
            f'<p class="kicker">Public records · USAspending.gov</p><h1>{h(ag)}: contracts to small businesses</h1>'
            + narrative(s, "the United States", since, through, parent=("the United States", nat["n"])).replace(
                "Federal agencies made", f"The {h(ag)} made", 1).replace("in the United States between", "between", 1)
              .replace("The busiest buyers were", "The busiest buying offices were", 1)
            + (f"<p>Buying offices: {subs}. Leading recipient states: {sts}.</p>")
            + cta("fc-agency", "Get new US companies, funding filings and contract data in a free daily list.")
            + "<h2>Most recent awards</h2>" + award_table("fc-ag", rs, [])
            + f'<p><a href="{BASE}">All agencies</a></p>' + SRC.format(since=since, through=through) + FILTER_JS)
        specs.append({"path": path, "prio": 2, "n": s["n"], "ok": True,
                      "title": f"{ag} Small Business Contracts: {s['n']:,} New Awards (Last 12 Months)",
                      "desc": f"{s['n']:,} new contracts of $100k+ from the {ag} to small businesses, worth {usd(s['total'])}: offices, states, industries.",
                      "body": body, "lastmod": through, "crumbs": [("Today", "/"), ("Federal contracts", BASE), (ag, path)]})

    for key, path in ind_path.items():
        rs = by_ind[key]
        s = stats(rs)
        sts = join_and([(f'<a href="{BASE}{st_slug(k)}/">{h(STATES.get(k, k))}</a> ({v:,})' if k in state_ok else f"{h(k)} ({v:,})")
                        for k, v in top(s["states"], 10)])
        body = (
            f'<p class="kicker">Public records · USAspending.gov · NAICS {h(key[0])}</p><h1>Federal contracts for {h(key[1].lower())}</h1>'
            + narrative(s, "the United States", since, through, parent=("the United States", nat["n"])).replace(
                "to small businesses in the United States", f"to small businesses for {h(key[1].lower())}", 1)
            + f"<p>Leading states: {sts}. Agencies: {ag_links(s['agency'], 8)}.</p>"
            + cta("fc-industry", "Get new US companies, funding filings and contract data in a free daily list.")
            + "<h2>Most recent awards</h2>" + award_table("fc-ind", rs, [k for k, _ in s["agency"].most_common(6) if k])
            + f'<p><a href="{BASE}">All industries</a></p>' + SRC.format(since=since, through=through) + FILTER_JS)
        specs.append({"path": path, "prio": 2, "n": s["n"], "ok": True,
                      "title": f"Small Business Federal Contracts for {key[1]} (NAICS {key[0]}): {s['n']:,} New Awards",
                      "desc": f"{s['n']:,} new federal contracts of $100k+ to small businesses for {key[1].lower()} (NAICS {key[0]}): agencies, states, award sizes.",
                      "body": body, "lastmod": through,
                      "crumbs": [("Today", "/"), ("Federal contracts", BASE), (key[1], path)]})
    return specs
