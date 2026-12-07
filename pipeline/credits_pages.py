"""Startup credits: a hub plus one page per program, from our own dataset (data/credits/programs.json).

Every fact comes from the vendor's own program page, read on the verified_on date. Third-party lists were used
only to discover which programs exist. Programs missing any key fact stay noindex (verified=false)."""
from __future__ import annotations

import json
import os

from common import DATA, load_json
from freedata import FILTER_JS, cta, filter_box, h, plural, usd_exact

BASE = "/credits/"
CAT = {"cloud": "Cloud and hosting", "ai": "AI and voice", "data": "Databases and data", "analytics": "Analytics",
       "devtools": "Developer tools"}
INV_LABEL = {"no": "No investor needed", "partly": "Direct apply; bigger tiers need a partner", "yes": "Investor or accelerator required",
             "": "Not confirmed"}
INV_SHORT = {"no": "No", "partly": "Partly", "yes": "Yes", "": "Not confirmed"}
NOTE = "Not confirmed on the official page when we checked."


def money(n):
    return usd_exact(n) if n else "Not stated"


def headline(p):
    return f"Up to {usd_exact(p['max_usd'])} in credits" if p["max_usd"] else "Credits"


def load():
    d = load_json(os.path.join(DATA, "credits", "programs.json"), {})
    return d.get("verified_on", ""), d.get("programs", [])


def path_of(p):
    return f"{BASE}{p['slug']}/"


def faq_items(p, vdate):
    inv = {"no": f"No. {p['investor_note']}", "yes": f"Yes. {p['investor_note']}", "partly": f"Sometimes. {p['investor_note']}",
           "": "We could not confirm this on the official page, so check the program's own terms before applying."}[p["investor"]]
    qs = [(f"How much does {p['name']} give?", f"{p['amount']}. This is the maximum the program page states, and your award depends on your stage and what the vendor approves."),
          (f"Do I need an investor to get {p['name']} credits?", inv),
          (f"Who is eligible for {p['name']}?", ("; ".join(p["eligibility"]) + ".") if p["eligibility"] else "The official page did not list clear eligibility rules when we checked, so read the program terms."),
          (f"How long do {p['vendor']} startup credits last?", p["expiry"] or "We could not find a stated expiry on the official program page, so confirm it in the program terms.")]
    if p["apply_steps"] and p["apply_url"]:
        qs.append((f"How do I apply for {p['name']}?", " ".join(f"{i + 1}. {s}." if not s.endswith(".") else f"{i + 1}. {s}" for i, s in enumerate(p["apply_steps"])) + " Apply only on the vendor's own site."))
    return qs


def page_specs(site):
    vdate, progs = load()
    if not progs:
        print("credits data missing")
        return []
    by = {p["slug"]: p for p in progs}
    specs = []
    n_ver = sum(1 for p in progs if p["verified"])
    no_inv = sum(1 for p in progs if p["investor"] == "no")
    total = sum(p["max_usd"] for p in progs if p["verified"])

    rows = []
    for p in sorted(progs, key=lambda x: (not x["verified"], -x["max_usd"])):
        txt = " ".join([p["name"], p["vendor"], CAT.get(p["category"], ""), p["amount"]]).lower()
        rows.append(
            f'<tr data-t="{h(txt)}" data-a="{p["max_usd"]}" data-inv="{h(p["investor"] or "unknown")}" data-cat="{h(p["category"])}">'
            f'<td><a href="{path_of(p)}">{h(p["name"])}</a>' + ("" if p["verified"] else '<br><span class="small">Details still being verified</span>') + '</td>'
            f'<td>{h(CAT.get(p["category"], p["category"]))}</td><td class=num>{money(p["max_usd"])}</td>'
            f'<td>{h(INV_SHORT[p["investor"]])}</td><td>{h(p["expiry"].split(".")[0] if p["expiry"] else "Not confirmed")}</td></tr>')
    cats = sorted({p["category"] for p in progs})
    flt = filter_box("credits-table", "program", "programs",
                     selects=[("inv", "Investor needed", [("no", "No investor needed"), ("partly", "Direct apply, bigger tiers need a partner"),
                                                          ("yes", "Investor or accelerator required")]),
                              ("cat", "Category", [(c, CAT.get(c, c)) for c in cats])],
                     search_ph="Vendor or program", amount_label="Minimum credit ($)")
    table = (flt + '<div class="dtable-wrap"><table class="dtable" id="credits-table"><thead><tr><th>Program</th><th>Category</th>'
             '<th class=num>Maximum credit</th><th>Investor needed</th><th>How long credits last</th></tr></thead><tbody>'
             + "".join(rows) + "</tbody></table></div>")
    hub_body = (
        '<p class="kicker">Startup credits · checked against each vendor\'s own page</p><h1>Startup credit programs: who gives free credits and what they ask for</h1>'
        f'<p class="lead">This directory lists {len(progs)} startup credit programs. For {n_ver} of them we read the vendor\'s own program page on {vdate} and confirmed '
        f'the credit amount, who qualifies, whether an investor is needed, how long credits last and where to apply; together those {n_ver} offer up to {usd_exact(total)} in headline credits. '
        f'{no_inv} {"program needs" if no_inv == 1 else "programs need"} no investor at all.</p>'
        '<p>Each program page has our own summary, the official application link, and the exact limits the vendor states, such as which products credits cannot pay for. '
        'We show the maximum the vendor advertises; what a specific startup receives depends on its stage and the vendor\'s review. Programs where we could not confirm every fact are still listed, '
        'marked as being verified, and are kept out of search results until they are complete.</p>'
        + cta("credits-hub", "Get new US companies and funding filings in a free daily list.")
        + "<h2>All programs</h2><p>Pick \u201cNo investor needed\u201d or a category; the list updates instantly.</p>" + table
        + '<p class="small">We are not affiliated with any vendor listed and are not paid for placement. Amounts and rules change; always confirm on the vendor\'s page, linked from each program. '
          'Facts last checked on ' + h(vdate) + '.</p>' + FILTER_JS)
    specs.append({"path": BASE.rstrip("/") + "/", "prio": 0, "n": len(progs), "ok": True,
                  "title": f"Startup Credits: {len(progs)} Programs, Which Need No Investor and How to Apply",
                  "desc": f"Startup credit programs from cloud, AI and data vendors, checked against each vendor's own page: credit amounts, eligibility, whether an investor is needed, expiry and official apply links.",
                  "body": hub_body, "lastmod": vdate, "crumbs": [("Today", "/"), ("Startup credits", BASE)]})

    for p in progs:
        path = path_of(p)
        cat = CAT.get(p["category"], p["category"])
        faqs = faq_items(p, vdate)
        elig = ("<ul>" + "".join(f"<li>{h(e)}</li>" for e in p["eligibility"]) + "</ul>") if p["eligibility"] else f"<p>{NOTE}</p>"
        steps = ("<ol>" + "".join(f"<li>{h(s)}</li>" for s in p["apply_steps"]) + "</ol>") if p["apply_steps"] else f"<p>{NOTE}</p>"
        apply_link = (f'<p><a class="btn" href="{h(p["apply_url"])}" rel="nofollow noopener" target="_blank">Apply on {h(p["vendor"])}\'s site</a></p>'
                      if p["apply_url"] else '<p>We could not confirm an official application link, so start from the source page below.</p>')
        inv_line = {"no": f"No investor is needed. {h(p['investor_note'])}", "partly": f"Partly. {h(p['investor_note'])}",
                    "yes": f"Yes. {h(p['investor_note'])}", "": h(NOTE)}[p["investor"]]
        summary = (f"{h(p['name'])} is a {h(cat.lower())} credit program run by {h(p['vendor'])} for startups. {h(p['amount'])}. "
                   + (f"{h(p['covers'])} " if p["covers"] else "")
                   + ("It can be claimed without an investor. " if p["investor"] == "no" else
                      "It is built around investors or accelerators. " if p["investor"] == "yes" else
                      "Some tiers are open directly while others route through investors or accelerators. " if p["investor"] == "partly" else ""))
        rel = [by[s] for s in p["related"] if s in by]
        rel_html = ("<h2>Related programs</h2><ul>" + "".join(
            f'<li><a href="{path_of(r)}">{h(r["name"])}</a>: {h(headline(r))}</li>' for r in rel) + "</ul>") if rel else ""
        faq_html = "<h2>Frequently asked questions</h2>" + "".join(f"<h3>{h(q)}</h3><p>{h(a)}</p>" for q, a in faqs)
        facts = [("Credit", p["amount"]), ("Investor needed", INV_LABEL[p["investor"]]), ("How long credits last", p["expiry"] or "Not confirmed"),
                 ("Last verified", vdate)]
        dl = "".join(f"<dt>{h(k)}</dt><dd>{h(v)}</dd>" for k, v in facts)
        pending = ("" if p["verified"] else '<p class="small"><strong>Still being verified.</strong> We could not confirm: '
                   + h("; ".join(p.get("unverified", []))) + ". This page stays out of search results until it is complete.</p>")
        body = (
            f'<p class="kicker">Startup credits · {h(cat)}</p><h1>{h(p["name"])}: credit amount, eligibility and how to apply</h1>'
            f'<p class="lead">{summary}</p>{pending}<dl class="facts">{dl}</dl>'
            f"<h2>Who is eligible</h2>{elig}<h2>Is an investor or referral needed?</h2><p>{inv_line}</p>"
            + (f"<h2>Limits and exclusions</h2><p>{h(p['restrictions'])}</p>" if p["restrictions"] else "")
            + f"<h2>How to apply</h2>{steps}{apply_link}"
            + cta("credits-program", "Get new US companies and funding filings in a free daily list.")
            + rel_html + faq_html
            + f'<p class="small">Source: <a href="{h(p["source_url"])}" rel="nofollow noopener">{h(p["vendor"])}\'s own program page</a>, last verified {h(vdate)}. '
              f'Terms change, so confirm there before applying. LaunchedToday USA is not affiliated with {h(p["vendor"])}. '
              f'<a href="{BASE}">All startup credit programs</a>.</p>')
        ld = []
        if p["verified"]:
            ld.append({"@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q,
                                                          "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faqs]})
        specs.append({"path": path, "prio": 1, "n": p["max_usd"], "ok": bool(p["verified"]),
                      "title": f"{p['name']}: {money(p['max_usd'])} in Credits, Eligibility and How to Apply",
                      "desc": f"{p['name']} ({p['vendor']}): {headline(p)}. Investor needed: {INV_SHORT[p['investor']].lower() if p['investor'] else 'not confirmed'}. Eligibility, expiry and the official application link, verified {vdate}.",
                      "body": body, "lastmod": vdate, "ld": ld,
                      "crumbs": [("Today", "/"), ("Startup credits", BASE), (p["name"], path)]})
    return specs
