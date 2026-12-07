"""SBA 7(a) and 504 loan hubs: national, new businesses, state, city and industry pages."""
from __future__ import annotations

from collections import Counter, defaultdict

from common import slugify
from freedata import (FILTER_JS, STATES, cta, dataset_ld, filter_box, h, join_and, median, pct, plural, top, usd,
                      usd_exact)
from sba import DATASET_URL, load_sba

BASE = "/sba-loans/"
CITY_BUILD_MIN = 10   # build a city page from this many approvals
CITY_INDEX_MIN = 20   # index it (subject to the weekly unlock) from this many
STATE_INDEX_MIN = 20
INDUSTRY_MIN = 100
NEWBIZ_STATE_MIN = 10
NEWBIZ_STATE_INDEX = 20
TABLE_MAX = 400
NEW_AGES = {"Startup, Loan Funds will Open Business", "New Business or 2 years or less"}
AGE_SHORT = {
    "Startup, Loan Funds will Open Business": "Startup",
    "New Business or 2 years or less": "New (2 years or less)",
    "Existing or more than 2 years old": "Existing",
    "Change of Ownership": "Change of ownership",
}
SOURCE_NOTE = (
    '<p class="small">Source: U.S. Small Business Administration, <a href="' + DATASET_URL + '">7(a) and 504 FOIA loan data</a> '
    "(U.S. Government Works), approvals from {since} to {as_of}. SBA updates these files quarterly; this page checks for a new "
    "file every day. Amounts are gross approvals, not money disbursed or repaid. Jobs supported are as reported to SBA. "
    "Sole proprietors are counted but their names are not shown, and street addresses are never published. "
    "LaunchedToday USA is not affiliated with or endorsed by the SBA.</p>"
)


def st_slug(st):
    return slugify(STATES.get(st, st))


def is_new(r):
    return r["age"] in NEW_AGES


def display_name(r):
    return r["name"] or "Sole proprietor (name not shown)"


def loan_table(tid, rows, show_city=True, show_state=False):
    head = ("<th>Business</th>" + ("<th>Location</th>" if (show_city or show_state) else "")
            + "<th>Industry</th><th>Approved</th><th class=num>Amount</th><th>Program</th><th>Lender</th><th>Business age</th>")
    body = []
    for r in rows[:TABLE_MAX]:
        loc = ", ".join(x for x in ((r["city"] if show_city else ""), (r["state"] if show_state else "")) if x)
        age = AGE_SHORT.get(r["age"], r["age"] or "Not stated")
        txt = " ".join([display_name(r), r["city"], r["industry"], r["lender"], r["franchise"], r["county"]]).lower()
        fr = f'<br><span class="small">Franchise: {h(r["franchise"])}</span>' if r["franchise"] else ""
        body.append(
            f'<tr data-t="{h(txt)}" data-a="{r["amount"]}" data-prog="{h(r["prog"])}" data-age="{"new" if is_new(r) else "est"}">'
            f'<td>{h(display_name(r))}{fr}</td>'
            + (f"<td>{h(loc)}</td>" if (show_city or show_state) else "")
            + f'<td>{h(r["industry"] or "Not stated")}</td><td>{h(r["date"])}</td><td class=num>{usd_exact(r["amount"])}</td>'
            f'<td>{h(r["prog"])}</td><td>{h(r["lender"])}</td><td>{h(age)}</td></tr>'
        )
    note = (f'<p class="small">Showing the {TABLE_MAX} most recent of {len(rows):,} approvals. The figures above count all of them.</p>'
            if len(rows) > TABLE_MAX else "")
    flt = filter_box(tid, "loan", "loans",
                     selects=[("prog", "Program", [("7(a)", "7(a)"), ("504", "504")]),
                              ("age", "Business age", [("new", "Startup or 2 years or less"), ("est", "Established or change of ownership")])],
                     search_ph="Business, lender, industry")
    return (flt + f'<div class="dtable-wrap"><table class="dtable" id="{tid}"><thead><tr>{head}</tr></thead><tbody>'
            + "".join(body) + "</tbody></table></div>" + note)


def stats(rows):
    amts = [r["amount"] for r in rows]
    new = [r for r in rows if is_new(r)]
    biggest = max(rows, key=lambda r: r["amount"]) if rows else None
    return {
        "n": len(rows), "total": sum(amts), "median": median(amts), "n7a": sum(1 for r in rows if r["prog"] == "7(a)"),
        "n504": sum(1 for r in rows if r["prog"] == "504"), "new": len(new), "startup": sum(1 for r in rows if r["age"].startswith("Startup")),
        "jobs": sum(r["jobs"] for r in rows), "biggest": biggest,
        "ind": Counter(r["industry"] for r in rows), "lenders": Counter(r["lender"] for r in rows),
        "fr": Counter(r["franchise"] for r in rows if r["franchise"]),
    }


def narrative(s, place, since, as_of, nat_new_pct=None, parent=None):
    """Data-driven copy: every sentence comes from this page's own rows."""
    out = []
    out.append(
        f"SBA approved {plural(s['n'], 'loan')} for businesses in {h(place)} between {since} and {as_of}: "
        f"{s['n7a']:,} 7(a) and {s['n504']:,} 504 loans, worth {usd(s['total'])} in gross approvals. "
        f"The median loan was {usd_exact(s['median'])}."
    )
    b = s["biggest"]
    if b:
        who = h(b["name"]) if b["name"] else "a sole proprietor"
        out.append(f"The largest was {usd_exact(b['amount'])} to {who}"
                   + (f" ({h(b['industry'])})" if b["industry"] else "") + f", approved {b['date']} through {h(b['lender'])}.")
    newp = pct(s["new"], s["n"])
    line = (f"{plural(s['new'], 'loan')} ({newp}%) went to startups or businesses two years old or less, "
            f"including {plural(s['startup'], 'loan')} where the money opens a new business")
    if nat_new_pct is not None:
        line += f", compared with {nat_new_pct}% nationally"
    out.append(line + ".")
    inds = top(s["ind"])
    if inds:
        out.append("The most common industries were " + join_and([f"{h(k)} ({v:,})" for k, v in inds]) + ".")
    lends = top(s["lenders"])
    if lends:
        out.append("The most active lenders were " + join_and([f"{h(k)} ({plural(v, 'loan')})" for k, v in lends]) + ".")
    if s["fr"]:
        k, v = s["fr"].most_common(1)[0]
        out.append(f"{plural(sum(s['fr'].values()), 'loan')} went to franchise locations, led by {h(k)} ({v:,}).")
    if s["jobs"]:
        out.append(f"Borrowers reported {s['jobs']:,} jobs supported.")
    if parent:
        pname, ptotal = parent
        out.append(f"That is {pct(s['n'], ptotal)}% of all SBA approvals in {h(pname)} over the same period.")
    return '<p class="lead">' + " ".join(out) + "</p>"


def page_specs(site):
    meta, rows = load_sba()
    if not rows:
        print("SBA data missing; run pipeline/sba.py")
        return []
    since, as_of = meta.get("since", ""), meta.get("as_of", "")
    fy = f"FY{as_of[:4]}" if as_of.endswith("09-30") else f"12 months to {as_of}"
    lic = "U.S. Government Works (public domain in the U.S.)"
    specs = []
    nat = stats(rows)
    nat_new = pct(nat["new"], nat["n"])
    by_state = defaultdict(list)
    for r in rows:
        by_state[r["state"]].append(r)
    by_city = defaultdict(list)
    for r in rows:
        if r["city"]:
            by_city[(r["state"], r["city"].upper())].append(r)
    city_path = {}
    for (st, cu), rs in by_city.items():
        if len(rs) >= CITY_BUILD_MIN:
            name = Counter(r["city"] for r in rs).most_common(1)[0][0]
            city_path[(st, cu)] = (f"{BASE}{st_slug(st)}/{slugify(name)}/", name)
    by_ind = defaultdict(list)
    for r in rows:
        if r["industry"]:
            by_ind[r["industry"]].append(r)
    ind_path = {k: f"{BASE}industry/{slugify(k)}/" for k, v in by_ind.items() if len(v) >= INDUSTRY_MIN}

    def ind_links(counter, k=12):
        return join_and([(f'<a href="{ind_path[name]}">{h(name)}</a> ({v:,})' if name in ind_path else f"{h(name)} ({v:,})")
                         for name, v in counter.most_common(k) if name])

    def state_table():
        trs = []
        for st, rs in sorted(by_state.items(), key=lambda kv: -len(kv[1])):
            s = stats(rs)
            nm = STATES.get(st, st)
            trs.append(f'<tr data-t="{h(nm.lower() + " " + st.lower())}" data-a="{s["total"]}"><td><a href="{BASE}{st_slug(st)}/">{h(nm)}</a></td>'
                       f'<td class=num>{s["n"]:,}</td><td class=num>{usd_exact(s["total"])}</td><td class=num>{usd_exact(s["median"])}</td>'
                       f'<td class=num>{pct(s["new"], s["n"])}%</td></tr>')
        return (filter_box("sba-states", "state", "states", search_ph="State name")
                .replace("Minimum amount ($)", "Minimum total ($)")
                + '<div class="dtable-wrap"><table class="dtable" id="sba-states"><thead><tr><th>State</th><th class=num>Loans</th>'
                '<th class=num>Total approved</th><th class=num>Median loan</th><th class=num>New businesses</th></tr></thead><tbody>'
                + "".join(trs) + "</tbody></table></div>")

    # National hub
    newbiz = [r for r in rows if is_new(r)]
    body = (
        f'<p class="kicker">Public records · SBA {fy}</p><h1>SBA loans approved in the USA</h1>'
        + narrative(nat, "the United States", since, as_of)
        + f'<p><a class="btn" href="{BASE}new-businesses/">SBA loans to startups and new businesses ({len(newbiz):,})</a></p>'
        + cta("sba-hub", "Get new US companies, funding filings and public-records data in a free daily list.")
        + "<h2>SBA loans by state</h2><p>Type a state or set a minimum total; the counts update as you type.</p>" + state_table()
        + "<h2>Top industries</h2><p>" + ind_links(nat["ind"], 20) + ".</p>"
        + "<h2>Most recent approvals</h2>" + loan_table("sba-us", rows, show_city=True, show_state=True)
        + SOURCE_NOTE.format(since=since, as_of=as_of) + FILTER_JS
    )
    specs.append({"path": BASE, "prio": 0, "n": nat["n"], "ok": True,
                  "title": f"SBA Loans Approved in the USA ({fy}): {nat['n']:,} Loans by State, City and Industry",
                  "desc": f"{nat['n']:,} SBA 7(a) and 504 loans worth {usd(nat['total'])} approved {since} to {as_of}, by state, city, industry and lender. Official SBA data.",
                  "body": body, "lastmod": as_of, "crumbs": [("Today", "/"), ("SBA loans", BASE)],
                  "ld": [dataset_ld(BASE, f"SBA 7(a) and 504 loan approvals, {since} to {as_of}",
                                    "Loan-level SBA approvals summarized by state, city, industry and lender.",
                                    "U.S. Small Business Administration", DATASET_URL, lic, as_of)]})

    # New businesses hub
    s_nb = stats(newbiz)
    nb_states = Counter(r["state"] for r in newbiz)
    nb_state_links = join_and([(f'<a href="{BASE}{st_slug(st)}/new-businesses/">{h(STATES.get(st, st))}</a> ({v:,})'
                                if v >= NEWBIZ_STATE_MIN else f"{h(STATES.get(st, st))} ({v:,})")
                               for st, v in nb_states.most_common()])
    body = (
        f'<p class="kicker">Public records · SBA {fy}</p><h1>SBA loans to startups and new businesses</h1>'
        + narrative(s_nb, "the United States", since, as_of).replace("for businesses in", "for startups and businesses two years old or less in", 1)
        + f"<p>SBA asks lenders how old each business is. These {s_nb['n']:,} approvals are the ones marked as a startup "
          f"(the loan opens the business) or a business two years old or less. They are {nat_new}% of all SBA approvals in the period. "
          "It is one of the few public, loan-level records of brand-new US businesses getting bank financing.</p>"
        + cta("sba-newbiz", "Get new US companies and startups in a free daily list.")
        + "<h2>By state</h2><p>" + nb_state_links + ".</p>"
        + "<h2>Top industries for new businesses</h2><p>" + ind_links(s_nb["ind"], 15) + ".</p>"
        + "<h2>Most recent approvals to new businesses</h2>" + loan_table("sba-new", newbiz, show_city=True, show_state=True)
        + SOURCE_NOTE.format(since=since, as_of=as_of) + FILTER_JS
    )
    specs.append({"path": BASE + "new-businesses/", "prio": 0, "n": s_nb["n"], "ok": True,
                  "title": f"SBA Loans to Startups and New Businesses ({fy}): {s_nb['n']:,} Approvals",
                  "desc": f"{s_nb['n']:,} SBA loans approved for startups and businesses two years old or less, {since} to {as_of}, by state and industry.",
                  "body": body, "lastmod": as_of,
                  "crumbs": [("Today", "/"), ("SBA loans", BASE), ("New businesses", BASE + "new-businesses/")]})

    # State hubs, state new-business pages, city pages
    for st, rs in by_state.items():
        nm = STATES.get(st, st)
        path = f"{BASE}{st_slug(st)}/"
        s = stats(rs)
        cities = Counter()
        for r in rs:
            if r["city"]:
                cities[r["city"].upper()] += 1
        city_bits = []
        for cu, v in cities.most_common(60):
            p = city_path.get((st, cu))
            label = p[1] if p else cu.title()
            city_bits.append(f'<a href="{p[0]}">{h(label)}</a> ({v:,})' if p else f"{h(label)} ({v:,})")
        nbs = [r for r in rs if is_new(r)]
        nb_link = (f'<p><a class="btn" href="{path}new-businesses/">SBA loans to new businesses in {h(nm)} ({len(nbs):,})</a></p>'
                   if len(nbs) >= NEWBIZ_STATE_MIN else "")
        rank = sorted(by_state, key=lambda k: -len(by_state[k])).index(st) + 1
        body = (
            f'<p class="kicker">Public records · SBA {fy}</p><h1>SBA loans in {h(nm)}</h1>'
            + narrative(s, nm, since, as_of, nat_new_pct=nat_new)
            + f"<p>{h(nm)} ranks #{rank} of {len(by_state)} states and territories by number of SBA approvals in this period.</p>"
            + nb_link
            + cta(f"sba-{st.lower()}", f"Get new {nm} companies and funding filings in a free daily list.")
            + "<h2>By city</h2><p>" + (join_and(city_bits) or "No city listed.") + ".</p>"
            + "<h2>Top industries</h2><p>" + ind_links(s["ind"], 10) + ".</p>"
            + f"<h2>Most recent SBA approvals in {h(nm)}</h2>" + loan_table("sba-st", rs, show_city=True)
            + f'<p>See <a href="/new-companies/">newly registered companies</a> and <a href="/state/{st.lower()}/">startups in {h(nm)}</a> on LaunchedToday.</p>'
            + SOURCE_NOTE.format(since=since, as_of=as_of) + FILTER_JS
        )
        specs.append({"path": path, "prio": 1, "n": s["n"], "ok": s["n"] >= STATE_INDEX_MIN,
                      "title": f"SBA Loans in {nm} ({fy}): {s['n']:,} Approvals, {usd(s['total'])}",
                      "desc": f"{s['n']:,} SBA 7(a) and 504 loans approved in {nm} from {since} to {as_of}, median {usd_exact(s['median'])}. By city, industry and lender.",
                      "body": body, "lastmod": as_of, "crumbs": [("Today", "/"), ("SBA loans", BASE), (nm, path)]})

        if len(nbs) >= NEWBIZ_STATE_MIN:
            s2 = stats(nbs)
            p2 = path + "new-businesses/"
            body = (
                f'<p class="kicker">Public records · SBA {fy}</p><h1>SBA loans to startups and new businesses in {h(nm)}</h1>'
                + narrative(s2, nm, since, as_of, nat_new_pct=None, parent=(nm, s["n"])).replace("for businesses in", "for startups and businesses two years old or less in", 1)
                + cta(f"sba-new-{st.lower()}", f"Get new {nm} companies in a free daily list.")
                + "<h2>Top industries</h2><p>" + ind_links(s2["ind"], 10) + ".</p>"
                + "<h2>Approvals</h2>" + loan_table("sba-stnew", nbs, show_city=True)
                + f'<p>Back to <a href="{path}">all SBA loans in {h(nm)}</a> or <a href="{BASE}new-businesses/">new-business SBA loans nationwide</a>.</p>'
                + SOURCE_NOTE.format(since=since, as_of=as_of) + FILTER_JS
            )
            specs.append({"path": p2, "prio": 2, "n": s2["n"], "ok": s2["n"] >= NEWBIZ_STATE_INDEX,
                          "title": f"SBA Loans to New Businesses in {nm} ({fy}): {s2['n']:,} Approvals",
                          "desc": f"{s2['n']:,} SBA loans to startups and businesses two years old or less in {nm}, {since} to {as_of}.",
                          "body": body, "lastmod": as_of,
                          "crumbs": [("Today", "/"), ("SBA loans", BASE), (nm, path), ("New businesses", p2)]})

    for (st, cu), (cpath, cname) in city_path.items():
        rs = by_city[(st, cu)]
        nm = STATES.get(st, st)
        s = stats(rs)
        sib = [(city_path[k][0], city_path[k][1], len(by_city[k])) for k in city_path if k[0] == st and k != (st, cu)]
        sib.sort(key=lambda x: -x[2])
        sib_html = join_and([f'<a href="{p}">{h(n)}</a> ({c:,})' for p, n, c in sib[:12]])
        place = f"{cname}, {st}"
        body = (
            f'<p class="kicker">Public records · SBA {fy}</p><h1>SBA loans in {h(cname)}, {h(nm)}</h1>'
            + narrative(s, place, since, as_of, nat_new_pct=nat_new, parent=(nm, len(by_state[st])))
            + cta(f"sba-city-{st.lower()}", f"Get new {nm} companies and funding filings in a free daily list.")
            + f"<h2>Every SBA approval in {h(cname)}</h2><p>Filter by lender, industry, program or business age; the totals update instantly.</p>"
            + loan_table("sba-city", rs, show_city=False)
            + "<h2>Top industries</h2><p>" + ind_links(s["ind"], 8) + ".</p>"
            + (f"<h2>Other {h(nm)} cities</h2><p>{sib_html}.</p>" if sib_html else "")
            + f'<p>Back to <a href="{BASE}{st_slug(st)}/">SBA loans in {h(nm)}</a>.</p>'
            + SOURCE_NOTE.format(since=since, as_of=as_of) + FILTER_JS
        )
        specs.append({"path": cpath, "prio": 3, "n": s["n"], "ok": s["n"] >= CITY_INDEX_MIN,
                      "title": f"SBA Loans in {cname}, {st} ({fy}): {s['n']:,} Approvals, Lenders and Businesses",
                      "desc": f"{s['n']:,} SBA loans approved in {cname}, {nm} from {since} to {as_of}, worth {usd(s['total'])}. Borrowers, lenders and industries.",
                      "body": body, "lastmod": as_of,
                      "crumbs": [("Today", "/"), ("SBA loans", BASE), (nm, f"{BASE}{st_slug(st)}/"), (cname, cpath)]})

    for ind, ipath in ind_path.items():
        rs = by_ind[ind]
        s = stats(rs)
        sts = Counter(r["state"] for r in rs)
        st_html = join_and([f'<a href="{BASE}{st_slug(k)}/">{h(STATES.get(k, k))}</a> ({v:,})' for k, v in sts.most_common(12)])
        body = (
            f'<p class="kicker">Public records · SBA {fy}</p><h1>SBA loans for {h(ind)}</h1>'
            + narrative(s, "the United States", since, as_of, nat_new_pct=nat_new).replace("for businesses in", f"for {h(ind.lower())} businesses in", 1)
            + f"<p>That is {pct(s['n'], nat['n'])}% of all SBA approvals nationally (NAICS {h(rs[0]['naics'])}). Leading states: {st_html}.</p>"
            + cta("sba-industry", "Get new US companies and funding filings in a free daily list.")
            + "<h2>Most recent approvals</h2>" + loan_table("sba-ind", rs, show_city=True, show_state=True)
            + SOURCE_NOTE.format(since=since, as_of=as_of) + FILTER_JS
        )
        specs.append({"path": ipath, "prio": 2, "n": s["n"], "ok": True,
                      "title": f"SBA Loans for {ind} ({fy}): {s['n']:,} Approvals, Median {usd_exact(s['median'])}",
                      "desc": f"{s['n']:,} SBA 7(a) and 504 loans for {ind.lower()} businesses, {since} to {as_of}: lenders, states and loan sizes.",
                      "body": body, "lastmod": as_of,
                      "crumbs": [("Today", "/"), ("SBA loans", BASE), (ind, ipath)]})
    return specs
