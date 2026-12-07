"""SBIR and STTR award hubs: national, state, agency and company pages (SBIR.gov bulk award file)."""
from __future__ import annotations

from collections import Counter, defaultdict

from common import slugify
from freedata import (FILTER_JS, STATES, cta, dataset_ld, filter_box, h, join_and, median, pct, plural, top, usd,
                      usd_exact)
from sbir import SOURCE_PAGE, load_sbir

BASE = "/sbir/"
TABLE_MAX = 400
STATE_BUILD, STATE_INDEX = 5, 15
AGENCY_MIN = 20
COMPANY_BUILD, COMPANY_INDEX = 3, 5
SRC = (
    '<p class="small">Source: <a href="' + SOURCE_PAGE + '">SBIR.gov award data</a> (U.S. Small Business Administration, '
    "official SBIR/STTR program records), awards dated {since} or later in the file SBIR.gov published {lm}. SBIR.gov "
    "posts awards after agencies report them, so recent months fill in over time. Lifetime totals count every award in the "
    "file for the same company name. Contact names, emails, phone numbers and street addresses in the source file are never "
    "published here. LaunchedToday USA is not affiliated with SBA, SBIR.gov or any funding agency.</p>"
)
SHORT = {"Department of Defense": "DoD", "Department of Health and Human Services": "HHS (NIH and others)",
         "National Science Foundation": "NSF", "National Aeronautics and Space Administration": "NASA",
         "Department of Energy": "DOE", "Department of Agriculture": "USDA"}


def st_slug(st):
    return slugify(STATES.get(st, st))


def comp_path(name, key):
    return f"{BASE}company/{slugify(name)[:70]}/"


def stats(rows):
    amts = [r["amount"] for r in rows]
    return {"n": len(rows), "total": sum(amts), "median": median(amts),
            "p1": sum(1 for r in rows if r["phase"] == "Phase I"), "p2": sum(1 for r in rows if r["phase"] == "Phase II"),
            "sttr": sum(1 for r in rows if r["program"] == "STTR"), "woman": sum(1 for r in rows if r["woman"]),
            "sdb": sum(1 for r in rows if r["sdb"]), "hub": sum(1 for r in rows if r["hubzone"]),
            "agency": Counter(r["agency"] for r in rows), "branch": Counter(r["branch"] for r in rows if r["branch"]),
            "states": Counter(r["state"] for r in rows if r["state"]), "firms": Counter(r["company"] for r in rows),
            "cities": Counter(r["city"] for r in rows if r["city"]),
            "biggest": max(rows, key=lambda r: r["amount"]) if rows else None}


def narrative(s, place, since, parent=None):
    out = [f"{plural(s['n'], 'SBIR or STTR award')} went to small businesses in {h(place)} from {since} through the latest file, "
           f"worth {usd(s['total'])}: {s['p1']:,} Phase I (feasibility) and {s['p2']:,} Phase II (development) awards. "
           f"The median award was {usd_exact(s['median'])}, and {s['sttr']:,} ({pct(s['sttr'], s['n'])}%) were STTR awards made "
           f"with a research institution partner."]
    b = s["biggest"]
    if b:
        out.append(f"The largest was {usd_exact(b['amount'])} to {h(b['company'])} from {h(b['branch'] or b['agency'])}"
                   + (f" for \u201c{h(b['title'])}\u201d" if b["title"] else "") + ".")
    ag = top(s["agency"])
    if ag:
        out.append("Leading agencies: " + join_and([f"{h(SHORT.get(k, k))} ({v:,})" for k, v in ag]) + ".")
    out.append(f"{pct(s['woman'], s['n'])}% of awards went to woman-owned firms, {pct(s['sdb'], s['n'])}% to socially and "
               f"economically disadvantaged firms and {pct(s['hub'], s['n'])}% to HUBZone firms.")
    firms = [x for x in s["firms"].most_common(3) if x[1] > 1]
    if firms:
        out.append("Most awards: " + join_and([f"{h(k)} ({v:,})" for k, v in firms]) + ".")
    if parent:
        out.append(f"That is {pct(s['n'], parent[1])}% of all awards in {h(parent[0])} over the same period.")
    return '<p class="lead">' + " ".join(out) + "</p>"


def award_table(tid, rows, agencies, links, show_loc=True):
    head = ("<th>Company</th>" + ("<th>Location</th>" if show_loc else "")
            + "<th>Award title</th><th>Agency</th><th>Phase</th><th>Program</th><th>Date</th><th class=num>Amount</th>")
    body = []
    for r in rows[:TABLE_MAX]:
        loc = ", ".join(x for x in (r["city"], r["state"]) if x)
        txt = " ".join([r["company"], r["city"], r["title"], r["agency"], r["branch"], r["topic"]]).lower()
        akey = slugify(r["agency"]) if r["agency"] in agencies else "other"
        nm = f'<a href="{links[r["key"]]}">{h(r["company"])}</a>' if r["key"] in links else h(r["company"])
        body.append(
            f'<tr data-t="{h(txt)}" data-a="{r["amount"]}" data-ag="{akey}" data-ph="{"1" if r["phase"] == "Phase I" else "2"}" '
            f'data-prog="{h(r["program"].lower())}"><td>{nm}</td>' + (f"<td>{h(loc)}</td>" if show_loc else "")
            + f'<td class="small">{h(r["title"])}</td><td>{h(r["branch"] or r["agency"])}</td><td>{h(r["phase"])}</td>'
            f'<td>{h(r["program"])}</td><td>{h(r["date"] or r["year"])}</td><td class=num>{usd_exact(r["amount"])}</td></tr>')
    note = (f'<p class="small">Showing the {TABLE_MAX} most recent of {len(rows):,} awards. The figures above count all of them.</p>'
            if len(rows) > TABLE_MAX else "")
    flt = filter_box(tid, "award", "awards",
                     selects=[("ag", "Agency", [(slugify(a), SHORT.get(a, a)) for a in agencies] + [("other", "Other agencies")]),
                              ("ph", "Phase", [("1", "Phase I"), ("2", "Phase II")]),
                              ("prog", "Program", [("sbir", "SBIR"), ("sttr", "STTR")])],
                     search_ph="Company, topic, agency", amount_label="Minimum award ($)")
    return (flt + f'<div class="dtable-wrap"><table class="dtable" id="{tid}"><thead><tr>{head}</tr></thead><tbody>'
            + "".join(body) + "</tbody></table></div>" + note)


def page_specs(site):
    meta, rows, companies = load_sbir()
    if not rows:
        print("SBIR data missing; run pipeline/sbir.py")
        return []
    since = meta.get("since", "")
    lm = (meta.get("last_modified") or "")[5:16] or meta.get("fetched", "")
    newest = meta.get("newest", "")
    lastmod = meta.get("fetched") or newest
    yr_counts = Counter(r["year"] for r in rows)
    specs = []
    nat = stats(rows)
    by_state, by_ag, by_key = defaultdict(list), defaultdict(list), defaultdict(list)
    for r in rows:
        if r["state"]:
            by_state[r["state"]].append(r)
        by_ag[r["agency"]].append(r)
        by_key[r["key"]].append(r)
    state_ok = {k for k, v in by_state.items() if len(v) >= STATE_BUILD}
    ag_path = {k: f"{BASE}agency/{slugify(k)}/" for k, v in by_ag.items() if k and len(v) >= AGENCY_MIN}
    links = {}
    for k, rs in by_key.items():
        c = companies.get(k)
        if c and c["n"] >= COMPANY_BUILD:
            links[k] = comp_path(rs[0]["company"], k)
    # slug collisions: keep the company with more awards
    seen = {}
    for k in sorted(links, key=lambda k: -companies[k]["n"]):
        if links[k] in seen:
            del links[k]
        else:
            seen[links[k]] = k
    top_ag = [k for k, _ in nat["agency"].most_common(6) if k]

    def state_table():
        trs = []
        for st, rs in sorted(by_state.items(), key=lambda kv: -len(kv[1])):
            s = stats(rs)
            nm = STATES.get(st, st)
            cell = f'<a href="{BASE}{st_slug(st)}/">{h(nm)}</a>' if st in state_ok else h(nm)
            trs.append(f'<tr data-t="{h(nm.lower() + " " + st.lower())}" data-a="{s["total"]}"><td>{cell}</td><td class=num>{s["n"]:,}</td>'
                       f'<td class=num>{usd_exact(s["total"])}</td><td class=num>{s["p2"]:,}</td></tr>')
        return (filter_box("sbir-states", "state", "states", search_ph="State name", amount_label="Minimum total ($)")
                + '<div class="dtable-wrap"><table class="dtable" id="sbir-states"><thead><tr><th>State</th><th class=num>Awards</th>'
                  '<th class=num>Total</th><th class=num>Phase II</th></tr></thead><tbody>' + "".join(trs) + "</tbody></table></div>")

    yr_line = join_and([f"{v:,} dated {k}" for k, v in sorted(yr_counts.items()) if k])
    ag_html = join_and([(f'<a href="{ag_path[k]}">{h(k)}</a> ({v:,})' if k in ag_path else f"{h(k)} ({v:,})")
                        for k, v in nat["agency"].most_common() if k])
    body = (
        '<p class="kicker">Public records · SBIR.gov</p><h1>SBIR and STTR awards to US small businesses</h1>'
        + narrative(nat, "the United States", since)
        + f"<p>By award year the current file holds {yr_line}. The newest award date in the file is {newest}; agencies report "
          "awards to SBIR.gov with a delay, so the latest months are incomplete.</p>"
        + "<p>SBIR (Small Business Innovation Research) and STTR (Small Business Technology Transfer) are the federal programs "
          "that fund research and development at small US companies, usually up to about $300,000 for a Phase I and up to about "
          "$2 million for a Phase II. Winning one is a strong signal that a startup has technology a federal agency wants.</p>"
        + cta("sbir-hub", "Get new US companies, funding filings and grant winners in a free daily list.")
        + "<h2>By state</h2>" + state_table()
        + f"<h2>By agency</h2><p>{ag_html}.</p>"
        + "<h2>Most recent awards</h2>" + award_table("sbir-us", rows, top_ag, links)
        + '<p><a href="/federal-contracts/">Federal contracts won by small businesses</a> · <a href="/sba-loans/">SBA loans</a></p>'
        + SRC.format(since=since, lm=lm) + FILTER_JS)
    specs.append({"path": BASE, "prio": 0, "n": nat["n"], "ok": True,
                  "title": f"SBIR and STTR Awards: {nat['n']:,} Small Business R&D Awards by State, Agency and Company",
                  "desc": f"{nat['n']:,} SBIR and STTR awards worth {usd(nat['total'])} to US small businesses since {since}, by state, agency and company. Official SBIR.gov data.",
                  "body": body, "lastmod": lastmod, "crumbs": [("Today", "/"), ("SBIR awards", BASE)],
                  "ld": [dataset_ld(BASE, "SBIR and STTR awards to US small businesses", "Recent SBIR/STTR awards from the official SBIR.gov award file.",
                                    "SBIR.gov (U.S. Small Business Administration)", SOURCE_PAGE, "U.S. government program data", lastmod)]})

    for st in state_ok:
        rs = by_state[st]
        nm = STATES.get(st, st)
        s = stats(rs)
        cities = join_and([f"{h(k)} ({v:,})" for k, v in top(s["cities"], 8)])
        comps = join_and([f'<a href="{links[k]}">{h(by_key[k][0]["company"])}</a>' for k, _ in
                          Counter(r["key"] for r in rs).most_common(15) if k in links])
        body = (
            f'<p class="kicker">Public records · SBIR.gov</p><h1>SBIR and STTR awards in {h(nm)}</h1>'
            + narrative(s, nm, since, parent=("the United States", nat["n"]))
            + (f"<p>Most active cities: {cities}.</p>" if cities else "")
            + (f"<h2>Companies with repeat awards</h2><p>{comps}.</p>" if comps else "")
            + cta("sbir-state", f"Get new {nm} companies, funding filings and grant winners in a free daily list.")
            + "<h2>Awards, newest first</h2>" + award_table("sbir-st", rs, [k for k, _ in s["agency"].most_common(6) if k], links)
            + f'<p><a href="{BASE}">All states</a> · <a href="/federal-contracts/">Federal contracts</a></p>'
            + SRC.format(since=since, lm=lm) + FILTER_JS)
        specs.append({"path": f"{BASE}{st_slug(st)}/", "prio": 1, "n": s["n"], "ok": s["n"] >= STATE_INDEX,
                      "title": f"{nm} SBIR and STTR Awards: {s['n']:,} Small Business R&D Awards, {usd(s['total'])}",
                      "desc": f"{s['n']:,} SBIR and STTR awards to {nm} small businesses since {since}: companies, agencies, phases and amounts.",
                      "body": body, "lastmod": lastmod,
                      "crumbs": [("Today", "/"), ("SBIR awards", BASE), (nm, f"{BASE}{st_slug(st)}/")]})

    for ag, path in ag_path.items():
        rs = by_ag[ag]
        s = stats(rs)
        branches = join_and([f"{h(k)} ({v:,})" for k, v in top(s["branch"], 10)])
        sts = join_and([(f'<a href="{BASE}{st_slug(k)}/">{h(STATES.get(k, k))}</a> ({v:,})' if k in state_ok else f"{h(k)} ({v:,})")
                        for k, v in top(s["states"], 10)])
        body = (
            f'<p class="kicker">Public records · SBIR.gov</p><h1>{h(ag)} SBIR and STTR awards</h1>'
            + narrative(s, "the United States", since, parent=("the United States", nat["n"])).replace(
                "went to small businesses in the United States", f"from the {h(ag)} went to small businesses", 1)
            + (f"<p>Awarding components: {branches}. Leading states: {sts}.</p>")
            + cta("sbir-agency", "Get new US companies, funding filings and grant winners in a free daily list.")
            + "<h2>Awards, newest first</h2>" + award_table("sbir-ag", rs, [], links)
            + f'<p><a href="{BASE}">All agencies</a></p>' + SRC.format(since=since, lm=lm) + FILTER_JS)
        specs.append({"path": path, "prio": 2, "n": s["n"], "ok": True,
                      "title": f"{ag} SBIR and STTR Awards: {s['n']:,} Small Business Awards",
                      "desc": f"{s['n']:,} SBIR and STTR awards from the {ag} since {since}: components, states, companies, amounts.",
                      "body": body, "lastmod": lastmod, "crumbs": [("Today", "/"), ("SBIR awards", BASE), (ag, path)]})

    for k, path in links.items():
        rs = by_key[k]
        c = companies[k]
        r0 = rs[0]
        nm = r0["company"]
        loc = ", ".join(x for x in (r0["city"], STATES.get(r0["state"], r0["state"])) if x)
        ags = join_and([f"{h(SHORT.get(a, a))} ({v:,})" for a, v in sorted(c["agencies"].items(), key=lambda x: -x[1])[:5] if a])
        flags = [t for t, f in (("woman-owned", r0["woman"]), ("socially and economically disadvantaged", r0["sdb"]),
                                ("HUBZone", r0["hubzone"])) if f]
        lines = [f"{h(nm)}{(' of ' + h(loc)) if loc else ''} has won {plural(c['n'], 'SBIR or STTR award')} worth "
                 f"{usd(c['total'])} since {h(c['first'])}, most recently in {h(c['last'])}: {c['p1']:,} Phase I and "
                 f"{c['p2']:,} Phase II" + (f", including {c['sttr']:,} STTR" if c["sttr"] else "") + "."]
        lines.append(f"Funding agencies over that time: {ags}.")
        s = stats(rs)
        lines.append(f"Since {since} it received {plural(s['n'], 'award')} totaling {usd_exact(s['total'])}.")
        if r0["employees"]:
            lines.append(f"It reported {h(r0['employees'])} employees on its latest award.")
        if flags:
            lines.append("SBIR.gov lists it as " + join_and(flags) + ".")
        items = "".join(f"<li>{h(r['date'] or r['year'])} · {h(r['branch'] or r['agency'])} · {h(r['phase'])} {h(r['program'])} · "
                        f"{usd_exact(r['amount'])}<br><span class=\"small\">{h(r['title'])}</span></li>" for r in rs[:25])
        peers = [links[x] for x in (r["key"] for r in by_state.get(r0["state"], [])) if x in links and x != k]
        peer_html = ""
        if peers:
            uniq = list(dict.fromkeys(peers))[:8]
            peer_html = (f"<h2>Other {h(STATES.get(r0['state'], r0['state']))} SBIR companies</h2><ul>"
                         + "".join(f'<li><a href="{p}">{h(by_key[seen[p]][0]["company"])}</a></li>' for p in uniq) + "</ul>")
        site_line = f"<p>Website (as reported): {h(r0['website'])}</p>" if r0["website"] else ""
        body = (f'<p class="kicker">Public records · SBIR.gov</p><h1>{h(nm)}: SBIR and STTR awards</h1>'
                f'<p class="lead">{" ".join(lines)}</p>{site_line}<h2>Recent awards</h2><ul>{items}</ul>'
                + (f'<p><a href="{BASE}{st_slug(r0["state"])}/">All SBIR awards in {h(STATES.get(r0["state"], r0["state"]))}</a></p>'
                   if r0["state"] in state_ok else f'<p><a href="{BASE}">All SBIR awards</a></p>')
                + cta("sbir-company", "Get new US companies, funding filings and grant winners in a free daily list.")
                + peer_html + SRC.format(since=since, lm=lm))
        specs.append({"path": path, "prio": 3, "n": c["n"], "ok": c["n"] >= COMPANY_INDEX,
                      "title": f"{nm} SBIR and STTR Awards: {c['n']:,} Awards, {usd(c['total'])} Since {c['first']}",
                      "desc": f"{nm}{' (' + loc + ')' if loc else ''} SBIR/STTR history: {c['n']:,} awards worth {usd(c['total'])}, agencies, phases and recent award titles.",
                      "body": body, "lastmod": lastmod,
                      "crumbs": [("Today", "/"), ("SBIR awards", BASE), (nm, path)]})
    return specs
