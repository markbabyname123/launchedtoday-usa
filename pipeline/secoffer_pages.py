"""Crowdfunding (Reg CF Form C, Reg A Form 1-A) and going-public (S-1, F-1) hubs from SEC EDGAR."""
from __future__ import annotations

from collections import Counter, defaultdict

from common import slugify
from freedata import (FILTER_JS, STATES, cta, dataset_ld, filter_box, h, join_and, median, pct, plural, top, usd,
                      usd_exact)
from secoffer import load_sec_offerings

CF = "/crowdfunding/"
GP = "/going-public/"
EDGAR = "https://www.sec.gov/edgar/search/"
CF_STATE_BUILD, CF_STATE_INDEX = 3, 8
PORTAL_BUILD, PORTAL_INDEX = 5, 10
GP_STATE_BUILD, GP_STATE_INDEX = 3, 6
LIC = "Public SEC filings (EDGAR)"
TABLE_MAX = 400
SRC = (
    '<p class="small">Source: U.S. Securities and Exchange Commission, <a href="' + EDGAR + '">EDGAR</a> filings '
    "{what}, filed {since} to {through}. Checked every day from the EDGAR daily index. Figures are what each issuer reported "
    "in its filing and are not verified by the SEC or by us; a filing is not an endorsement or a recommendation to invest. "
    "Street addresses, phone numbers and contact names are not published here. LaunchedToday USA is not affiliated with the SEC "
    "or with any funding portal.</p>"
)
FORM_LABEL = {"C": "Reg CF (Form C)", "1-A": "Reg A (Form 1-A)", "S-1": "S-1", "F-1": "F-1"}
PTYPE = {"company": "Operating company", "spac": "SPAC / blank check", "fund": "Fund or trust"}


PORTAL_BRAND = {
    "Wefunder Portal LLC": "Wefunder", "Honeycomb Portal LLC": "Honeycomb Credit", "Dealmaker Securities LLC": "DealMaker",
    "StartEngine Primary, LLC": "StartEngine", "OpenDeal Portal LLC": "Republic", "PicMii Crowdfunding LLC": "PicMii",
    "Climatize Earth Securities LLC": "Climatize", "NetCapital Funding Portal Inc.": "Netcapital", "Vicinity LLC": "Vicinity",
    "GigaStar Portal LLC": "GigaStar", "Liquidity.io, LLC": "Liquidity.io", "Dalmore Group LLC": "Dalmore Group",
    "FundingHope LLC": "FundingHope", "Silicon Prairie Capital Partners, LLC": "Silicon Prairie Online",
    "Fundify Portal, LLC": "Fundify", "Smbx LLC": "SMBX", "Jumpstart Micro, Inc. d/b/a Issuance Express": "Issuance Express",
    "NSSC Funding Portal, LLC": "NSSC Funding Portal", "Mainvest, Inc.": "Mainvest", "Republic Deal Room Portal LLC": "Republic",
}


def brand(portal):
    return PORTAL_BRAND.get(portal, portal)


def were(n):
    return "was" if n == 1 else "were"


def st_slug(st):
    return slugify(STATES.get(st, st))


def sec_group(sec):
    s = (sec or "").lower()
    if "safe" in s or "future equity" in s:
        return "safe"
    if "debt" in s or "note" in s or "bond" in s or "loan" in s:
        return "debt"
    if any(w in s for w in ("equity", "stock", "share", "unit", "membership", "interest", "preferred", "common")):
        return "equity"
    return "other"


SEC_LABEL = {"safe": "SAFE", "debt": "Debt or notes", "equity": "Equity or units", "other": "Other"}


def raise_amt(r):
    return r.get("max") or r.get("target") or 0


def cf_slug(r):
    return f"{CF}offering/{slugify(r['name'])[:60]}-{r['cik']}/"


def status_text(r):
    if r.get("status") == "withdrawn":
        return f"Withdrawn {r['status_date']}"
    if r.get("status") == "qualified":
        return f"Qualified {r['status_date']}"
    if r.get("status") == "priced":
        return f"Priced {r['status_date']} (424B4)"
    return "Filed"


def cf_table(tid, rows, show_state=True, link=None):
    link = link or {}
    head = ("<th>Company</th><th>Location</th><th>Type</th><th>Filed</th><th class=num>Max raise</th>"
            "<th>Security</th><th class=num>Revenue (last FY)</th><th class=num>Employees</th><th>Portal / tier</th><th>Status</th>")
    body = []
    for r in rows[:TABLE_MAX]:
        loc = ", ".join(x for x in (r.get("city"), r.get("state") if show_state else "") if x)
        grp = sec_group(r.get("sec"))
        rev = r.get("revenue")
        txt = " ".join(str(x or "") for x in (r["name"], r.get("city"), r.get("state"), r.get("portal"), r.get("sec"),
                                              r.get("industry"), STATES.get(r.get("state"), ""))).lower()
        name = f'<a href="{link[r["acc"]]}">{h(r["name"])}</a>' if r["acc"] in link else h(r["name"])
        via = brand(r.get("portal")) if r.get("portal") else (r.get("tier") or "")
        body.append(
            f'<tr data-t="{h(txt)}" data-a="{raise_amt(r):.0f}" data-form="{h(r["form"])}" data-sec="{grp}" '
            f'data-rev="{"yes" if rev and rev > 0 else "no"}"><td>{name}</td><td>{h(loc)}</td><td>{h(FORM_LABEL[r["form"]])}</td>'
            f'<td>{r["date"]}</td><td class=num>{usd_exact(raise_amt(r))}</td><td>{h(r.get("sec") or "Not stated")}</td>'
            f'<td class=num>{usd_exact(rev) if rev is not None else "—"}</td>'
            f'<td class=num>{int(r["employees"]) if r.get("employees") is not None else "—"}</td>'
            f'<td>{h(via)}</td><td>{h(status_text(r))}</td></tr>')
    flt = filter_box(tid, "offering", "offerings",
                     selects=[("form", "Type", [("C", "Reg CF (Form C)"), ("1-A", "Reg A (Form 1-A)")]),
                              ("sec", "Security", [(k, v) for k, v in SEC_LABEL.items()]),
                              ("rev", "Revenue", [("yes", "Has revenue"), ("no", "Pre-revenue or not stated")])],
                     search_ph="Company, city, portal", amount_label="Minimum max raise ($)")
    return (flt + f'<div class="dtable-wrap"><table class="dtable" id="{tid}"><thead><tr>{head}</tr></thead><tbody>'
            + "".join(body) + "</tbody></table></div>" + more_note(rows, "filings"))


def more_note(rows, noun):
    if len(rows) <= TABLE_MAX:
        return ""
    return (f'<p class="small">Showing the {TABLE_MAX} most recent of {len(rows):,} {noun}. The figures above count all of them; '
            f'search SEC EDGAR for older filings.</p>')


def cf_stats(rows):
    cf = [r for r in rows if r["form"] == "C"]
    ra = [r for r in rows if r["form"] == "1-A"]
    revs = [r["revenue"] for r in rows if r.get("revenue") and r["revenue"] > 0]
    return {"n": len(rows), "cf": len(cf), "ra": len(ra), "cf_med_target": median([r.get("target") for r in cf]),
            "cf_med_max": median([r.get("max") for r in cf]), "ra_med_max": median([r.get("max") for r in ra]),
            "total_max": sum(raise_amt(r) for r in rows), "with_rev": len(revs), "med_rev": median(revs),
            "withdrawn": sum(1 for r in rows if r.get("status") == "withdrawn"),
            "qualified": sum(1 for r in ra if r.get("status") == "qualified"),
            "portals": Counter(brand(r.get("portal")) for r in cf if r.get("portal")),
            "sec": Counter(SEC_LABEL[sec_group(r.get("sec"))] for r in rows),
            "states": Counter(r["state"] for r in rows), "cities": Counter(r.get("city") for r in rows if r.get("city")),
            "emp": sum(int(r.get("employees") or 0) for r in rows)}


def cf_narrative(s, place):
    out = [f"{plural(s['n'], 'company', 'companies')} in {h(place)} filed a new public crowdfunding or mini-IPO offering with the SEC "
           f"in the last 12 months: {s['cf']:,} under Regulation Crowdfunding (Form C) and {s['ra']:,} under Regulation A (Form 1-A)."]
    if s["cf"]:
        out.append(f"The median Reg CF campaign set a minimum target of {usd_exact(s['cf_med_target'])} and a maximum of "
                   f"{usd_exact(s['cf_med_max'])}.")
    if s["ra"]:
        out.append(f"The median Reg A offering sought up to {usd_exact(s['ra_med_max'])}"
                   + (f", and {plural(s['qualified'], 'offering')} have since been qualified by the SEC." if s["qualified"] else "."))
    out.append(f"Together they sought up to {usd(s['total_max'])}.")
    if s["n"]:
        out.append(f"{s['with_rev']:,} ({pct(s['with_rev'], s['n'])}%) reported revenue in their last fiscal year"
                   + (f", with a median of {usd_exact(s['med_rev'])}." if s["with_rev"] else "."))
    p = top(s["portals"])
    if p:
        out.append("The busiest funding portals were " + join_and([f"{h(k)} ({v:,})" for k, v in p]) + ".")
    sec = top(s["sec"], 3)
    if sec:
        out.append("Securities offered: " + join_and([f"{h(k) if k == 'SAFE' else h(k).lower()} ({v:,})" for k, v in sec]) + ".")
    if s["withdrawn"]:
        out.append(f"{plural(s['withdrawn'], 'offering')} {were(s['withdrawn'])} later withdrawn.")
    return '<p class="lead">' + " ".join(out) + "</p>"


def gp_table(tid, rows):
    head = "<th>Company</th><th>Location</th><th>Form</th><th>Filed</th><th>Type</th><th>First-time filer</th><th>Industry</th><th>Status</th>"
    body = []
    for r in rows[:TABLE_MAX]:
        loc = ", ".join(x for x in (r.get("city"), r.get("state") or r.get("country")) if x)
        tick = f' <span class="small">({h(", ".join(r["tickers"]))})</span>' if r.get("tickers") else ""
        txt = " ".join(str(x or "") for x in (r["name"], loc, r.get("industry"), " ".join(r.get("tickers") or []),
                                              STATES.get(r.get("state"), ""))).lower()
        body.append(
            f'<tr data-t="{h(txt)}" data-a="0" data-form="{h(r["form"])}" data-ptype="{h(r.get("ptype", "company"))}" '
            f'data-first="{"no" if r.get("reporting") else "yes"}" data-us="{"us" if r.get("state") else "foreign"}">'
            f'<td><a href="{h(r["url"])}" rel="nofollow">{h(r["name"])}</a>{tick}</td><td>{h(loc)}</td><td>{h(r["form"])}</td>'
            f'<td>{r["date"]}</td><td>{h(PTYPE.get(r.get("ptype"), "Operating company"))}</td>'
            f'<td>{"No (already files reports)" if r.get("reporting") else "Yes"}</td><td>{h(r.get("industry") or "—")}</td>'
            f'<td>{h(status_text(r))}</td></tr>')
    flt = filter_box(tid, "filing", "filings",
                     selects=[("form", "Form", [("S-1", "S-1 (US and other issuers)"), ("F-1", "F-1 (foreign private issuers)")]),
                              ("ptype", "Type", [(k, v) for k, v in PTYPE.items()]),
                              ("first", "First-time filer", [("yes", "Yes, likely IPO"), ("no", "Already reporting")]),
                              ("us", "Headquarters", [("us", "United States"), ("foreign", "Outside the US")])],
                     search_ph="Company, city, industry, ticker", amount=False)
    return (flt + f'<div class="dtable-wrap"><table class="dtable" id="{tid}"><thead><tr>{head}</tr></thead><tbody>'
            + "".join(body) + "</tbody></table></div>" + more_note(rows, "filings"))


def gp_narrative(rows, place, since, through):
    n = len(rows)
    s1 = sum(1 for r in rows if r["form"] == "S-1")
    f1 = n - s1
    ops = [r for r in rows if r.get("ptype", "company") == "company"]
    first = [r for r in ops if not r.get("reporting")]
    spac = sum(1 for r in rows if r.get("ptype") == "spac")
    fund = sum(1 for r in rows if r.get("ptype") == "fund")
    priced = sum(1 for r in rows if r.get("status") == "priced")
    wd = sum(1 for r in rows if r.get("status") == "withdrawn")
    out = [f"{plural(n, 'registration statement')} to sell securities to the public were filed by issuers in {h(place)} between "
           f"{since} and {through}" + (f": {s1:,} on Form S-1 and {f1:,} on Form F-1." if f1 else f", all on Form S-1.")]
    out.append(f"{plural(len(ops), 'filing')} came from operating companies, and {len(first):,} of those had never filed an annual "
               f"or quarterly report before, the usual sign of a first-time IPO.")
    if spac or fund:
        out.append(f"The rest were {plural(spac, 'SPAC or blank-check company', 'SPACs or blank-check companies')} and "
                   f"{plural(fund, 'fund or trust', 'funds or trusts')}.")
    if priced:
        out.append(f"{plural(priced, 'issuer')} later filed a final prospectus (Form 424B4), which normally means the deal priced.")
    if wd:
        out.append(f"{plural(wd, 'registration')} {were(wd)} withdrawn.")
    ind = top(Counter(r.get("industry") for r in ops if r.get("industry")))
    if ind:
        out.append("The most common industries were " + join_and([f"{h(k).lower()} ({v:,})" for k, v in ind]) + ".")
    return '<p class="lead">' + " ".join(out) + "</p>"


def detail_body(r, peers, state_built=True):
    form = FORM_LABEL[r["form"]]
    loc = ", ".join(x for x in (r.get("city"), STATES.get(r["state"], r["state"])) if x)
    lines = []
    org = " ".join(x for x in (r.get("legal", "").lower() and f"a {h(r['legal'].lower())}",
                               r.get("juris") and f"organized in {h(STATES.get(r['juris'], r['juris']))}",
                               r.get("inc") and f"in {h(r['inc'][:4])}") if x)
    lines.append(f"{h(r['name'])}{', ' + org if org else ''}, based in {h(loc)}, filed a {form} offering with the SEC on {r['date']}.")
    if r["form"] == "C":
        amt = []
        if r.get("target"):
            amt.append(f"a minimum target of {usd_exact(r['target'])}")
        if r.get("max"):
            amt.append(f"a maximum of {usd_exact(r['max'])}")
        if amt:
            lines.append("The campaign set " + join_and(amt)
                         + (f" through {h(brand(r['portal']))}" + (f" ({h(r['portal'])})" if brand(r['portal']) != r['portal'] else "") if r.get("portal") else "")
                         + (f", with a deadline of {r['deadline']}" if r.get("deadline") else "") + ".")
    else:
        if r.get("max"):
            lines.append(f"It seeks to raise up to {usd_exact(r['max'])} in a {h(r.get('tier') or 'Regulation A')} offering"
                         + (f", with financial statements marked {h(r['audited'].lower())}" if r.get("audited") else "") + ".")
    if r.get("sec"):
        lines.append(f"Security offered: {h(r['sec'])}" + (f" at {usd_exact(r['price']) if r['price'] >= 1 else '$' + format(r['price'], '.4f')} each"
                                                           if r.get("price") else "") + ".")
    fin = []
    if r.get("revenue") is not None:
        t = f"revenue of {usd_exact(r['revenue'])} in its most recent fiscal year"
        if r.get("revenue_prior"):
            ch = (r["revenue"] - r["revenue_prior"]) / r["revenue_prior"] * 100
            t += f" ({'up' if ch >= 0 else 'down'} {abs(ch):.0f}% from {usd_exact(r['revenue_prior'])} the year before)"
        fin.append(t)
    if r.get("net_income") is not None:
        fin.append(f"net {'income' if r['net_income'] >= 0 else 'loss'} of {usd_exact(abs(r['net_income']))}")
    if r.get("assets") is not None:
        fin.append(f"total assets of {usd_exact(r['assets'])}")
    if r.get("cash") is not None:
        fin.append(f"cash of {usd_exact(r['cash'])}")
    if r.get("debt"):
        fin.append(f"debt of {usd_exact(r['debt'])}")
    if fin:
        lines.append("The company reported " + join_and(fin) + ".")
    if r.get("employees") is not None:
        lines.append(f"It reported {plural(int(r['employees']), 'employee')}.")
    if r.get("status") == "withdrawn":
        lines.append(f"The issuer filed a withdrawal on {r['status_date']}.")
    elif r.get("status") == "qualified":
        lines.append(f"The SEC qualified the offering on {r['status_date']}.")
    if r.get("progress_updates"):
        lines.append(f"It has filed {plural(r['progress_updates'], 'progress update')} (Form C-U) since.")
    facts = [("Filing type", form), ("Filed", r["date"]), ("Location", loc), ("Funding portal", r.get("portal")),
             ("Offering tier", r.get("tier")), ("Deadline", r.get("deadline")), ("Auditor", r.get("auditor")),
             ("Website (as filed)", r.get("website")), ("SEC CIK", r["cik"])]
    dl = "".join(f"<dt>{h(k)}</dt><dd>{h(v)}</dd>" for k, v in facts if v)
    peer_html = ""
    if peers:
        peer_html = (f"<h2>Other {h(STATES.get(r['state'], r['state']))} offerings</h2><ul>"
                     + "".join(f'<li><a href="{p}">{h(nm)}</a> · {h(FORM_LABEL[f])} · {d}</li>' for p, nm, f, d in peers) + "</ul>")
    return (f'<p class="kicker">Public records · {h(form)}</p><h1>{h(r["name"])}: {h(form)} offering</h1>'
            f'<p class="lead">{" ".join(lines)}</p><dl class="facts">{dl}</dl>'
            f'<p><a href="{h(r["url"])}" rel="nofollow">Read the filing on SEC EDGAR</a> · '
            + (f'<a href="{CF}{st_slug(r["state"])}/">All crowdfunding offerings in {h(STATES.get(r["state"], r["state"]))}</a>' if state_built
               else f'<a href="{CF}">All US crowdfunding offerings</a>') + '</p>'
            + cta("cf-offering", "Get new US companies, crowdfunding and funding filings in a free daily list.")
            + peer_html
            + '<p class="small">Investing in private offerings is risky and you can lose all of it. This page summarizes the issuer\'s '
              'own filing and is not investment advice.</p>')


def page_specs(site):
    rows, meta = load_sec_offerings()
    if not rows:
        print("SEC offerings data missing; run pipeline/secoffer.py")
        return []
    through = meta.get("through") or ""
    since = min(r["date"] for r in rows)
    specs = []
    cfr = [r for r in rows if r["kind"] in ("cf", "rega")]
    gpr = [r for r in rows if r["kind"] == "ipo"]

    # Detail pages: newest Form C / 1-A per company
    latest = {}
    for r in cfr:
        if r["cik"] not in latest:
            latest[r["cik"]] = r
    link = {r["acc"]: cf_slug(r) for r in latest.values()}
    by_state = defaultdict(list)
    for r in cfr:
        by_state[r["state"]].append(r)
    portals = defaultdict(list)
    for r in cfr:
        if r.get("portal"):
            portals[brand(r["portal"])].append(r)
    portal_path = {k: f"{CF}portal/{slugify(k)[:60]}/" for k, v in portals.items() if len(v) >= PORTAL_BUILD}
    state_ok = {st for st, v in by_state.items() if len(v) >= CF_STATE_BUILD}

    s = cf_stats(cfr)
    st_links = join_and([(f'<a href="{CF}{st_slug(k)}/">{h(STATES.get(k, k))}</a> ({v:,})' if k in state_ok
                          else f"{h(STATES.get(k, k))} ({v:,})") for k, v in s["states"].most_common()])
    p_links = join_and([f'<a href="{portal_path[k]}">{h(k)}</a> ({v:,})' for k, v in s["portals"].most_common() if k in portal_path])
    body = (
        '<p class="kicker">Public records · SEC EDGAR</p><h1>Crowdfunding and Reg A offerings in the USA</h1>'
        + cf_narrative(s, "the United States")
        + "<p>Regulation Crowdfunding lets a company raise up to $5 million a year from anyone through an SEC-registered funding "
          "portal; Regulation A (a \"mini-IPO\") allows up to $75 million. Both start with a public filing, so every campaign "
          "below is listed with the numbers the company gave the SEC.</p>"
        + cta("cf-hub", "Get new US companies, crowdfunding and funding filings in a free daily list.")
        + f"<h2>By state</h2><p>{st_links}.</p>"
        + (f"<h2>By funding portal</h2><p>{p_links}.</p>" if p_links else "")
        + "<h2>All offerings, newest first</h2><p>Filter by type, security or revenue, or type a name; the totals update instantly.</p>"
        + cf_table("cf-us", cfr, link=link)
        + f'<p><a class="btn" href="{GP}">Companies filing to go public (S-1 and F-1)</a></p>'
        + SRC.format(what="on Form C and Form 1-A (original filings, US issuers)", since=since, through=through) + FILTER_JS)
    specs.append({"path": CF, "prio": 0, "n": s["n"], "ok": True,
                  "title": f"Crowdfunding Offerings in the USA: {s['n']:,} Reg CF and Reg A Raises in the Last 12 Months",
                  "desc": f"{s['cf']:,} Reg CF (Form C) and {s['ra']:,} Reg A (Form 1-A) offerings filed with the SEC, with targets, revenue, portals and states. Updated daily.",
                  "body": body, "lastmod": through, "crumbs": [("Today", "/"), ("Crowdfunding", CF)],
                  "ld": [dataset_ld(CF, "US crowdfunding and Regulation A offerings", "Form C and Form 1-A filings from SEC EDGAR, summarized.",
                                    "U.S. Securities and Exchange Commission", EDGAR, LIC, through)]})

    for st, rs in by_state.items():
        if st not in state_ok:
            continue
        nm = STATES.get(st, st)
        ss = cf_stats(rs)
        cities = join_and([f"{h(k)} ({v:,})" for k, v in top(ss["cities"], 6)])
        body = (
            f'<p class="kicker">Public records · SEC EDGAR</p><h1>Crowdfunding offerings in {h(nm)}</h1>'
            + cf_narrative(ss, nm)
            + (f"<p>Most active cities: {cities}. That is {pct(ss['n'], s['n'])}% of all US filings in the period.</p>" if cities else "")
            + cta("cf-state", f"Get new {nm} companies and funding filings in a free daily list.")
            + "<h2>All offerings, newest first</h2>" + cf_table("cf-st", rs, show_state=False, link=link)
            + f'<p><a href="{CF}">All US crowdfunding offerings</a> · <a href="/sba-loans/{st_slug(st)}/">SBA loans in {h(nm)}</a></p>'
            + SRC.format(what="on Form C and Form 1-A", since=since, through=through) + FILTER_JS)
        specs.append({"path": f"{CF}{st_slug(st)}/", "prio": 1, "n": ss["n"], "ok": ss["n"] >= CF_STATE_INDEX,
                      "title": f"{nm} Crowdfunding Offerings: {ss['n']:,} Reg CF and Reg A Raises (Last 12 Months)",
                      "desc": f"{ss['n']:,} {nm} companies filed Reg CF or Reg A offerings with the SEC in the last 12 months. Targets, revenue, portals, status.",
                      "body": body, "lastmod": through,
                      "crumbs": [("Today", "/"), ("Crowdfunding", CF), (nm, f"{CF}{st_slug(st)}/")]})

    for portal, path in portal_path.items():
        rs = portals[portal]
        ss = cf_stats(rs)
        sts = join_and([f"{h(STATES.get(k, k))} ({v:,})" for k, v in top(ss["states"], 6)])
        body = (
            f'<p class="kicker">Public records · SEC EDGAR</p><h1>{h(portal)}: Reg CF offerings filed</h1>'
            + f'<p class="lead">{plural(ss["n"], "Form C offering")} filed with the SEC in the last 12 months named {h(portal)} as the '
              f"intermediary ({pct(ss['n'], s['cf'])}% of all US Reg CF filings)" + (f", filed under the portal's legal name {h(join_and(sorted({r['portal'] for r in rs})))}" if {r['portal'] for r in rs} != {portal} else "") + f". The median campaign set a minimum target of "
              f"{usd_exact(ss['cf_med_target'])} and a maximum of {usd_exact(ss['cf_med_max'])}. {ss['with_rev']:,} issuers "
              f"({pct(ss['with_rev'], ss['n'])}%) reported revenue"
              + (f", median {usd_exact(ss['med_rev'])}" if ss["with_rev"] else "") + f". Leading states: {sts}."
              + (f" {plural(ss['withdrawn'], 'offering')} {were(ss['withdrawn'])} later withdrawn." if ss["withdrawn"] else "") + "</p>"
            + cta("cf-portal", "Get new US companies and funding filings in a free daily list.")
            + "<h2>Offerings, newest first</h2>" + cf_table("cf-p", rs, link=link)
            + f'<p><a href="{CF}">All US crowdfunding offerings</a></p>'
            + SRC.format(what="on Form C", since=since, through=through) + FILTER_JS)
        specs.append({"path": path, "prio": 2, "n": ss["n"], "ok": ss["n"] >= PORTAL_INDEX,
                      "title": f"{portal} Crowdfunding Offerings: {ss['n']:,} Reg CF Raises Filed (Last 12 Months)",
                      "desc": f"{ss['n']:,} Reg CF campaigns filed through {portal} in the last 12 months, with targets, revenue and states from SEC filings.",
                      "body": body, "lastmod": through,
                      "crumbs": [("Today", "/"), ("Crowdfunding", CF), (portal, path)]})

    peers_by_state = defaultdict(list)
    for r in latest.values():
        peers_by_state[r["state"]].append((cf_slug(r), r["name"], r["form"], r["date"]))
    for r in latest.values():
        peers = [p for p in peers_by_state[r["state"]] if p[0] != cf_slug(r)][:8]
        has_fin = any(r.get(k) not in (None, 0) for k in ("revenue", "assets", "net_income"))
        specs.append({"path": cf_slug(r), "prio": 3, "n": int(raise_amt(r) // 1000),
                      "ok": has_fin and r.get("status") != "withdrawn",
                      "title": f"{r['name']} {FORM_LABEL[r['form']]} Offering ({r['date'][:4]}): {usd(raise_amt(r))} Max, {r.get('city') or ''} {r['state']}".replace("  ", " "),
                      "desc": f"{r['name']} ({r.get('city')}, {r['state']}) filed a {FORM_LABEL[r['form']]} offering on {r['date']}: amounts, security, revenue and status from the SEC filing.",
                      "body": detail_body(r, peers, r["state"] in state_ok), "lastmod": r.get("status_date") or r["date"],
                      "crumbs": [("Today", "/"), ("Crowdfunding", CF)]
                      + ([(STATES.get(r["state"], r["state"]), f"{CF}{st_slug(r['state'])}/")] if r["state"] in state_ok else [])
                      + [(r["name"], cf_slug(r))]})

    # Going public
    if gpr:
        gby = defaultdict(list)
        for r in gpr:
            if r.get("state"):
                gby[r["state"]].append(r)
        g_ok = {k for k, v in gby.items() if len(v) >= GP_STATE_BUILD}
        countries = Counter(r.get("country") for r in gpr if not r.get("state"))
        g_links = join_and([(f'<a href="{GP}{st_slug(k)}/">{h(STATES.get(k, k))}</a> ({len(v):,})' if k in g_ok
                             else f"{h(STATES.get(k, k))} ({len(v):,})") for k, v in sorted(gby.items(), key=lambda kv: -len(kv[1]))])
        body = (
            '<p class="kicker">Public records · SEC EDGAR</p><h1>Companies filing to go public</h1>'
            + gp_narrative(gpr, "the US and abroad", since, through)
            + "<p>An S-1 (or F-1 for a foreign private issuer) is the registration statement a company files before an IPO or "
              "another public sale of shares. Companies that already file annual reports also use it for follow-on and resale "
              "offerings, so the first-time-filer column is the quickest way to spot new IPO candidates.</p>"
            + cta("gp-hub", "Get new US companies, IPO filings and funding filings in a free daily list.")
            + f"<h2>US filers by state</h2><p>{g_links}.</p>"
            + (("<h2>Filers outside the US</h2><p>" + join_and([f"{h(k)} ({v:,})" for k, v in countries.most_common(10)]) + ".</p>")
               if countries else "")
            + "<h2>All registration statements, newest first</h2><p>Filter by form, type, first-time filer or headquarters; the count updates instantly.</p>"
            + gp_table("gp-all", gpr)
            + f'<p><a class="btn" href="{CF}">Crowdfunding and Reg A offerings</a></p>'
            + SRC.format(what="on Form S-1 and Form F-1 (original filings, not amendments)", since=since, through=through) + FILTER_JS)
        specs.append({"path": GP, "prio": 0, "n": len(gpr), "ok": True,
                      "title": f"Companies Filing to Go Public: {len(gpr):,} S-1 and F-1 IPO Filings (Last 12 Months)",
                      "desc": f"{len(gpr):,} S-1 and F-1 registration statements filed with the SEC in the last 12 months: first-time IPO filers, SPACs, states and status. Updated daily.",
                      "body": body, "lastmod": through, "crumbs": [("Today", "/"), ("Going public", GP)],
                      "ld": [dataset_ld(GP, "US IPO registration statements (S-1, F-1)", "Form S-1 and F-1 filings from SEC EDGAR, summarized.",
                                        "U.S. Securities and Exchange Commission", EDGAR, LIC, through)]})
        for st, rs in gby.items():
            if st not in g_ok:
                continue
            nm = STATES.get(st, st)
            body = (
                f'<p class="kicker">Public records · SEC EDGAR</p><h1>{h(nm)} companies filing to go public</h1>'
                + gp_narrative(rs, nm, since, through)
                + f"<p>That is {pct(len(rs), sum(len(v) for v in gby.values()))}% of all US-based S-1 and F-1 filers in the period.</p>"
                + cta("gp-state", f"Get new {nm} companies and funding filings in a free daily list.")
                + "<h2>Registration statements, newest first</h2>" + gp_table("gp-st", rs)
                + f'<p><a href="{GP}">All filings</a> · <a href="{CF}{st_slug(st)}/">Crowdfunding in {h(nm)}</a></p>'
                + SRC.format(what="on Form S-1 and Form F-1", since=since, through=through) + FILTER_JS)
            specs.append({"path": f"{GP}{st_slug(st)}/", "prio": 2, "n": len(rs), "ok": len(rs) >= GP_STATE_INDEX,
                          "title": f"{nm} IPO Filings: {len(rs):,} Companies Filing to Go Public (S-1, Last 12 Months)",
                          "desc": f"{len(rs):,} {nm} companies filed S-1 or F-1 registration statements with the SEC in the last 12 months: first-time filers, SPACs, status.",
                          "body": body, "lastmod": through,
                          "crumbs": [("Today", "/"), ("Going public", GP), (nm, f"{GP}{st_slug(st)}/")]})
    return specs
