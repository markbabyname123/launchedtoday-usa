"""Fetch new public records into data/days/YYYY-MM-DD.json.

Sources:
  * SEC EDGAR daily form index + each new Form D primary_doc.xml (public domain)
  * Hacker News "Show HN" / "Launch HN" posts via the public Algolia API

Usage: python pipeline/fetch.py [--since YYYY-MM-DD] [--lookback N] [--refetch]
"""
import argparse
import os
import re
import sys
import xml.etree.ElementTree as ET_XML
from datetime import date, datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import (DAYS, ET, STATES, http_get, load_json, now_et, save_json)  # noqa: E402

EXCLUDE_NAME = re.compile(
    r"\b(fund|funds|spv|feeder|master fund|reit|dst|tic|tenant[s]? in common|mineral|"
    r"royalty program|drilling program|acquisition corp|blank check|series [a-z0-9]+ of)\b",
    re.I)
EXCLUDE_INDUSTRY = {"Pooled Investment Fund", "REITS and Finance"}
EXEMPTIONS = {"04": "Rule 504", "06b": "Rule 506(b)", "06c": "Rule 506(c)",
              "3C": "Investment Company Act 3(c)", "4a5": "Section 4(a)(5)"}
SECURITY_FLAGS = [("isEquityType", "Equity"), ("isDebtType", "Debt"),
                  ("isOptionToAcquireType", "Option or warrant"),
                  ("isSecurityToBeAcquiredType", "Security to be acquired"),
                  ("isPooledInvestmentFundType", "Pooled fund interest"),
                  ("isTenantInCommonType", "Tenant in common"),
                  ("isMineralPropertyType", "Mineral property"),
                  ("isOtherType", "Other")]


def t(el, path):
    if el is None:
        return ""
    x = el.find(path)
    return (x.text or "").strip() if x is not None and x.text else ""


def title_case(s):
    if not s:
        return s
    if s.isupper() or s.islower():
        small = {"of", "and", "the", "in", "on", "at", "for"}
        words = []
        for i, w in enumerate(s.lower().split()):
            if w in ("llc", "lp", "llp", "lllp", "l.p.", "l.l.c.", "ii", "iii", "iv", "vi", "vii", "usa", "us"):
                words.append(w.upper())
            elif i and w in small:
                words.append(w)
            else:
                words.append(w[:1].upper() + w[1:])
        return " ".join(words)
    return s


def parse_form_d(xml_bytes, cik, accession, filed):
    root = ET_XML.fromstring(xml_bytes)
    if t(root, "submissionType") != "D":
        return None, "not new D"
    iss = root.find("primaryIssuer")
    off = root.find("offeringData")
    name = t(iss, "entityName")
    st = t(iss, "issuerAddress/stateOrCountry").upper()
    if st not in STATES:
        return None, "non-US"
    if t(off, "typeOfFiling/newOrAmendment/isAmendment") == "true":
        return None, "amendment"
    industry = t(off, "industryGroup/industryGroupType")
    if industry in EXCLUDE_INDUSTRY:
        return None, "fund/REIT"
    if t(off, "businessCombinationTransaction/isBusinessCombinationTransaction") == "true":
        return None, "business combination"
    if EXCLUDE_NAME.search(name):
        return None, "name looks like fund/SPV"
    if t(off, "typesOfSecuritiesOffered/isTenantInCommonType") == "true" or \
            t(off, "typesOfSecuritiesOffered/isMineralPropertyType") == "true":
        return None, "TIC/mineral"
    within5 = t(iss, "yearOfInc/withinFiveYears") == "true"
    year = t(iss, "yearOfInc/value")
    not_formed = iss.find("yearOfInc/yetToBeFormed") is not None
    over5 = iss.find("yearOfInc/overFiveYears") is not None
    if over5 or not (within5 or not_formed):
        return None, "older than five years"
    addr = iss.find("issuerAddress")
    street = ", ".join(x for x in [t(addr, "street1"), t(addr, "street2")] if x)
    city = title_case(t(addr, "city"))
    zipc = t(addr, "zipCode")
    officers = []
    for p in root.findall("relatedPersonsList/relatedPersonInfo"):
        nm = " ".join(x for x in [t(p, "relatedPersonName/firstName"), t(p, "relatedPersonName/middleName"),
                                   t(p, "relatedPersonName/lastName")] if x)
        roles = [r.text.strip() for r in p.findall("relatedPersonRelationshipList/relationship") if r.text]
        if nm:
            officers.append({"name": title_case(nm), "roles": roles})
    amount = t(off, "offeringSalesAmounts/totalOfferingAmount")
    sold = t(off, "offeringSalesAmounts/totalAmountSold")
    secs = [label for tag, label in SECURITY_FLAGS if t(off, f"typesOfSecuritiesOffered/{tag}") == "true"]
    exem = [EXEMPTIONS.get(i.text.strip(), i.text.strip()) for i in off.findall("federalExemptionsExclusions/item")
            if i.text and not i.text.strip().startswith("3C.")]
    first_sale = t(off, "typeOfFiling/dateOfFirstSale/value")
    acc_nodash = accession.replace("-", "")
    rec = {
        "source": "formd",
        "id": f"formd-{accession}",
        "name": name,
        "city": city,
        "state": st,
        "street": title_case(street),
        "zip": zipc,
        "phone": t(iss, "issuerPhoneNumber"),
        "jurisdiction": title_case(t(iss, "jurisdictionOfInc")),
        "entity_type": t(iss, "entityType"),
        "year": year if year else ("Not yet formed" if not_formed else ""),
        "industry": industry or "Other",
        "amount": amount,
        "sold": sold,
        "securities": secs,
        "exemptions": exem,
        "revenue": t(off, "issuerSize/revenueRange"),
        "first_sale": first_sale,
        "officers": officers[:12],
        "cik": str(int(cik)),
        "date": filed,
        "url": f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{acc_nodash}/primary_doc.xml",
        "filing_index": f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{acc_nodash}/{accession}-index.htm",
    }
    return rec, "ok"


def fetch_formd_day(d):
    q = (d.month - 1) // 3 + 1
    url = f"https://www.sec.gov/Archives/edgar/daily-index/{d.year}/QTR{q}/form.{d:%Y%m%d}.idx"
    status, body = http_get(url)
    if status != 200:
        return None  # not published (weekend, holiday, or not yet)
    entries, reasons = [], {}
    lines = body.decode("latin-1").splitlines()
    for line in lines:
        if not line.startswith("D "):
            continue
        parts = line.split()
        path = parts[-1]
        m = re.match(r"edgar/data/(\d+)/(\d{10}-\d{2}-\d{6})\.txt", path)
        if not m:
            continue
        cik, acc = m.groups()
        doc = f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{acc.replace('-', '')}/primary_doc.xml"
        st, xml = http_get(doc)
        if st != 200:
            reasons["no primary_doc"] = reasons.get("no primary_doc", 0) + 1
            continue
        try:
            rec, why = parse_form_d(xml, cik, acc, d.isoformat())
        except ET_XML.ParseError:
            rec, why = None, "bad xml"
        reasons[why] = reasons.get(why, 0) + 1
        if rec:
            entries.append(rec)
    print(f"  {d}: Form D kept {len(entries)}; {reasons}")
    return entries


US_PLACES = list(STATES.values()) + [
    "San Francisco", "Bay Area", "Silicon Valley", "Los Angeles", "San Diego", "San Jose", "Palo Alto",
    "Mountain View", "Oakland", "Berkeley", "Seattle", "Portland", "Austin", "Dallas", "Houston",
    "Boston", "Cambridge, MA", "New York City", "NYC", "Brooklyn", "Manhattan", "Chicago", "Denver",
    "Boulder", "Atlanta", "Miami", "Philadelphia", "Pittsburgh", "Phoenix", "Salt Lake City",
    "Minneapolis", "Detroit", "Nashville", "Raleigh", "Durham", "Washington, DC", "Washington DC",
]
FOREIGN = ["London", "UK", "United Kingdom", "Berlin", "Germany", "Paris", "France", "India", "Bangalore",
           "Toronto", "Canada", "Vancouver", "Australia", "Sydney", "Singapore", "Israel", "Tel Aviv",
           "Amsterdam", "Netherlands", "Spain", "Madrid", "Barcelona", "Italy", "Brazil", "Mexico",
           "China", "Japan", "Tokyo", "Korea", "Seoul", "Poland", "Sweden", "Stockholm", "Ukraine",
           "Nigeria", "Lagos", "Kenya", "Pakistan", "Dubai", "Switzerland", "Zurich", "Ireland", "Dublin",
           "Portugal", "Lisbon", "Argentina", "Estonia", "Finland", "Denmark", "Norway", "Europe", "EU"]
GENERIC_EMAIL = re.compile(r"\b(hello|hi|info|contact|team|founders|support|sales|hey)@[a-z0-9.-]+\.[a-z]{2,}\b", re.I)
STATE_ABBR = {v: k for k, v in STATES.items()}
CITY_STATE = {"San Francisco": "CA", "Bay Area": "CA", "Silicon Valley": "CA", "Los Angeles": "CA",
              "San Diego": "CA", "San Jose": "CA", "Palo Alto": "CA", "Mountain View": "CA", "Oakland": "CA",
              "Berkeley": "CA", "Seattle": "WA", "Portland": "OR", "Austin": "TX", "Dallas": "TX",
              "Houston": "TX", "Boston": "MA", "Cambridge, MA": "MA", "New York City": "NY", "NYC": "NY",
              "Brooklyn": "NY", "Manhattan": "NY", "Chicago": "IL", "Denver": "CO", "Boulder": "CO",
              "Atlanta": "GA", "Miami": "FL", "Philadelphia": "PA", "Pittsburgh": "PA", "Phoenix": "AZ",
              "Salt Lake City": "UT", "Minneapolis": "MN", "Detroit": "MI", "Nashville": "TN",
              "Raleigh": "NC", "Durham": "NC", "Washington, DC": "DC", "Washington DC": "DC"}


def word_in(word, text):
    return re.search(r"(?<![A-Za-z])" + re.escape(word) + r"(?![A-Za-z])", text) is not None


def fetch_hn(start, end):
    """Show HN / Launch HN posts between ET dates start..end inclusive, grouped by ET date."""
    s = int(datetime(start.year, start.month, start.day, tzinfo=ET).timestamp())
    e = int(datetime(end.year, end.month, end.day, tzinfo=ET).timestamp()) + 86400
    hits = []
    for query, tags in (("", "show_hn"), ("Launch HN", "story")):
        page = 0
        while page < 20:
            url = ("https://hn.algolia.com/api/v1/search_by_date?hitsPerPage=200&page=%d&tags=%s"
                   "&numericFilters=created_at_i>=%d,created_at_i<%d" % (page, tags, s, e))
            if query:
                url += "&query=" + query.replace(" ", "%20") + "&restrictSearchableAttributes=title"
            st, body = http_get(url, min_interval=0.2)
            if st != 200:
                break
            import json
            data = json.loads(body)
            hits += data.get("hits", [])
            page += 1
            if page >= data.get("nbPages", 0):
                break
    by_day, seen = {}, set()
    for h in hits:
        title = h.get("title") or ""
        if not re.match(r"^(Show|Launch) HN:", title) or h["objectID"] in seen:
            continue
        seen.add(h["objectID"])
        text = re.sub(r"<[^>]+>", " ", h.get("story_text") or "")
        blob = title + " " + text
        if any(word_in(f, blob) for f in FOREIGN):
            continue
        place = next((p for p in US_PLACES if word_in(p, blob)), None)
        if not place:
            continue
        st = STATE_ABBR.get(place) or CITY_STATE.get(place)
        if not st:
            continue
        m = re.match(r"^(?:Show|Launch) HN:\s*(.+?)(?:\s+[\u2013\u2014\-:|]\s+(.*))?$", title)
        product = (m.group(1) if m else title).strip()
        tagline = (m.group(2) or "").strip() if m else ""
        if len(product) > 60:
            continue
        em = GENERIC_EMAIL.search(text)
        d = datetime.fromtimestamp(h["created_at_i"], ET).date().isoformat()
        by_day.setdefault(d, []).append({
            "source": "hn",
            "id": f"hn-{h['objectID']}",
            "name": product,
            "tagline": tagline,
            "city": place if place not in STATES.values() else "",
            "state": st,
            "industry": "Launch announcement",
            "website": h.get("url") or "",
            "email": em.group(0) if em else "",
            "points": h.get("points") or 0,
            "date": d,
            "url": f"https://news.ycombinator.com/item?id={h['objectID']}",
            "kind": "Launch HN" if title.startswith("Launch HN") else "Show HN",
        })
    return by_day


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--since", help="first date to check (YYYY-MM-DD)")
    ap.add_argument("--lookback", type=int, default=7, help="days back to check when --since is absent")
    ap.add_argument("--refetch", action="store_true", help="refetch days that already have data")
    a = ap.parse_args()
    today = now_et().date()
    start = date.fromisoformat(a.since) if a.since else today - timedelta(days=a.lookback)
    print(f"Checking {start} .. {today}")
    hn = {}
    try:
        hn = fetch_hn(start, today - timedelta(days=1))
    except Exception as ex:  # HN is optional; never block the Form D refresh
        print("  HN fetch failed:", ex)
    changed = 0
    d = start
    while d <= today:
        path = os.path.join(DAYS, f"{d.isoformat()}.json")
        existing = load_json(path, None)
        entries = None
        if existing is None or a.refetch or not existing.get("formd_published"):
            entries = fetch_formd_day(d)
            if entries is None and existing and existing.get("formd_published"):
                entries = [x for x in existing.get("entries", []) if x.get("source") == "formd"]
        else:
            entries = [x for x in existing.get("entries", []) if x.get("source") == "formd"]
        day_hn = hn.get(d.isoformat(), [])
        if entries is None and not day_hn and existing is None:
            d += timedelta(days=1)
            continue
        if not day_hn and existing:
            day_hn = [x for x in existing.get("entries", []) if x.get("source") == "hn"]
        merged = (entries or []) + day_hn
        if existing is None or existing.get("entries") != merged:
            save_json(path, {"date": d.isoformat(), "entries": merged,
                             "formd_published": entries is not None})
            changed += 1
        d += timedelta(days=1)
    print(f"Days written: {changed}")


if __name__ == "__main__":
    main()
