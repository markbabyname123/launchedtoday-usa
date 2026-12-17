"""Fetch new public records into data/days/YYYY-MM-DD.json.

Sources:
  * SEC EDGAR daily form index + each new Form D primary_doc.xml (public domain)
  * Hacker News Show HN / Launch HN via the public Algolia API
  * Lobsters "show" tag via the official public JSON feed
  * FoundrList official public product JSON feed + public product API
  * YStartUps official public product JSON feed

Form D filings are fundraising notices, never labeled as launches.
Amounts are stored only as the filing states them.

Usage: python pipeline/fetch.py [--since YYYY-MM-DD] [--lookback N] [--refetch]
"""
import argparse
import json
import os
import re
import sys
import xml.etree.ElementTree as ET_XML
from datetime import date, datetime, timedelta
from urllib.parse import urlparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import (DAYS, ET, STATES, apply_street_suppressions, http_get, load_json, now_et, save_json)  # noqa: E402
from registries import fetch_new_companies  # noqa: E402
from deals import fetch_deals  # noqa: E402
from sba import fetch_sba  # noqa: E402
from secoffer import fetch_sec_offerings  # noqa: E402
from usaspend import fetch_usaspending  # noqa: E402
from sbir import fetch_sbir  # noqa: E402

EXCLUDE_NAME = re.compile(
    r"\b(,\|funds|spv|feeder|master fund|reit|dst|tic|tenant[s]? in common|mineral|"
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

LAUNCH_SOURCES = ("hn", "lobsters", "foundrlist", "ystartups")
HN_MIN_POINTS = 10
LOBSTERS_MIN_SCORE = 3
EXCLUDE_LAUNCH_TITLE = re.compile(
    r"\b(resume|homework|my blog|blog post|cheat ?sheet|flash ?cards?|advent of code|"
    r"course notes|anki deck|dotfiles|wallpaper|my setup)\b", re.I)
BAD_PRODUCT_HOST = {
    "youtube.com", "youtu.be", "wikipedia.org", "twitter.com", "x.com",
    "news.ycombinator.com", "lobste.rs",
}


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
        "type": "raise",
        "id": f"formd-{accession}",
        "name": name,
        "city": city,
        "state": st,
        "usa": True,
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
FOREIGN = [
    "London", "United Kingdom", "Berlin", "Germany", "Paris", "France", "India", "Bangalore",
    "Bengaluru", "Toronto", "Canada", "Vancouver", "Australia", "Sydney", "Melbourne", "Singapore",
    "Israel", "Tel Aviv", "Amsterdam", "Netherlands", "Spain", "Madrid", "Barcelona", "Italy",
    "Brazil", "Mexico", "China", "Japan", "Tokyo", "Korea", "Seoul", "Poland", "Sweden", "Stockholm",
    "Ukraine", "Nigeria", "Lagos", "Kenya", "Pakistan", "Dubai", "Switzerland", "Zurich", "Ireland",
    "Dublin", "Portugal", "Lisbon", "Argentina", "Estonia", "Finland", "Denmark", "Norway", "Europe",
    "Turkey", "Istanbul", "New Zealand", "Auckland", "Belgium", "Austria", "Vienna", "Chile",
    "Colombia", "Romania", "Hungary", "Vietnam", "Thailand", "Indonesia", "Philippines",
    "South Africa", "Ghana", "Egypt", "Saudi Arabia", "Hong Kong", "Taiwan", "Malaysia",
    "Bangladesh", "UAE", "United Arab Emirates", "Czech Republic", "Prague", "Greece", "Athens",
]
# "UK" is a short token; match as a whole word only, and not as part of longer codes.
FOREIGN_SHORT = ["UK", "EU"]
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
US_COUNTRY = re.compile(
    r"\b(United States|USA|U\.S\.A\.|U\.S\.|US-based|U\.S\.-based|based in the US|"
    r"in the United States|in the USA)\b", re.I)


def word_in(word, text):
    return re.search(r"(?<![A-Za-z])" + re.escape(word) + r"(?![A-Za-z])", text) is not None


def strip_html(text):
    text = re.sub(r"<[^>]+>", " ", text or "")
    return re.sub(r"\s+", " ", text).strip()


def clip_text(text, n=400):
    text = strip_html(text)
    if len(text) <= n:
        return text
    cut = text[:n]
    if " " in cut:
        cut = cut.rsplit(" ", 1)[0]
    return cut.rstrip(",;:") + "…"


def host_of(url):
    try:
        return urlparse(url).netloc.lower().lstrip("www.")
    except Exception:
        return ""


def has_foreign(blob):
    if any(word_in(f, blob) for f in FOREIGN):
        return True
    return any(word_in(f, blob) for f in FOREIGN_SHORT)


def find_us_place(blob):
    """Return (city, state, usa) from text. usa is True only when the source text supports it."""
    place = next((p for p in US_PLACES if word_in(p, blob)), None)
    if place:
        st = STATE_ABBR.get(place) or CITY_STATE.get(place)
        city = place if place not in STATES.values() else ""
        return city, st or "", True
    if US_COUNTRY.search(blob):
        return "", "", True
    return "", "", False


def parse_named_title(title, prefix_re):
    title = title or ""
    m = re.match(prefix_re, title)
    rest = (m.group(1) if m else title).strip()
    m2 = re.match(r"(.+?)(?:\s+[\u2013\u2014\-:|]\s+(.*))$", rest)
    if m2:
        return m2.group(1).strip(), (m2.group(2) or "").strip()
    if ": " in rest:
        a, b = rest.split(": ", 1)
        if 1 <= len(a) <= 80:
            return a.strip(), b.strip()
    return rest, ""


def launch_record(*, source, id_, name, date_str, url, website="", tagline="", description="",
                  kind="", city="", state="", usa=False, email="", points=None, industry="Product launch"):
    rec = {
        "source": source,
        "type": "launch",
        "id": id_,
        "name": name,
        "tagline": tagline,
        "description": description,
        "city": city,
        "state": state,
        "usa": bool(usa or state),
        "industry": industry,
        "website": website or "",
        "email": email or "",
        "date": date_str,
        "url": url,
        "kind": kind,
    }
    if points is not None:
        rec["points"] = points
    return rec


def merge_day_maps(*maps):
    out = {}
    for mp in maps:
        for d, items in (mp or {}).items():
            out.setdefault(d, []).extend(items)
    return out


def dedupe_launches(by_day):
    """Prefer Launch HN, then Show HN, then FoundrList, then YStartUps, then Lobsters."""
    rank = {"hn": 1, "foundrlist": 2, "ystartups": 3, "lobsters": 4}

    def key(rec):
        web = rec.get("website") or ""
        host = host_of(web)
        if host in ("github.com", "gitlab.com", "bitbucket.org"):
            path = urlparse(web).path.rstrip("/").lower()
            return "repo:" + host + path
        if host and host not in ("ystartups.com", "foundrlist.com", "news.ycombinator.com", "lobste.rs"):
            return "host:" + host
        return "name:" + (rec.get("name") or "").strip().lower()

    def sort_key(rec):
        r = rank.get(rec.get("source"), 9)
        if rec.get("kind") == "Launch HN":
            r = 0
        return (r, -(rec.get("points") or 0))

    seen = {}
    # later days first so an earlier duplicate is dropped after we know the newest
    for d in sorted(by_day, reverse=True):
        kept = []
        for rec in sorted(by_day[d], key=sort_key):
            k = key(rec)
            if k in seen:
                continue
            seen[k] = rec["id"]
            kept.append(rec)
        by_day[d] = kept
    return by_day


def fetch_hn(start, end):
    """Show HN / Launch HN posts between ET dates start..end inclusive, grouped by ET date.

    Launch HN posts (YC company launches) are included regardless of score.
    Show HN posts are included when they link to a product and have reached
    HN_MIN_POINTS, a public attention signal. Posts that name a foreign place
    are left out. A USA tag is added only when the post text supports it.
    """
    hits, seen_ids = [], set()
    d = start
    while d <= end:
        s = int(datetime(d.year, d.month, d.day, tzinfo=ET).timestamp())
        e = s + 86400
        for query, tags in (("", "show_hn"), ("Launch HN", "story")):
            page = 0
            while page < 8:
                url = ("https://hn.algolia.com/api/v1/search_by_date?hitsPerPage=200&page=%d&tags=%s"
                       "&numericFilters=created_at_i>=%d,created_at_i<%d" % (page, tags, s, e))
                if query:
                    url += "&query=" + query.replace(" ", "%20") + "&restrictSearchableAttributes=title"
                st, body = http_get(url, min_interval=0.2)
                if st != 200:
                    break
                data = json.loads(body)
                for h in data.get("hits", []):
                    oid = h.get("objectID")
                    if oid and oid not in seen_ids:
                        seen_ids.add(oid)
                        hits.append(h)
                page += 1
                if page >= data.get("nbPages", 0):
                    break
        d += timedelta(days=1)

    by_day, reasons = {}, {}
    for h in hits:
        title = h.get("title") or ""
        if not re.match(r"^(Show|Launch) HN:", title):
            reasons["not show/launch"] = reasons.get("not show/launch", 0) + 1
            continue
        is_launch_hn = title.startswith("Launch HN")
        if EXCLUDE_LAUNCH_TITLE.search(title):
            reasons["excluded title"] = reasons.get("excluded title", 0) + 1
            continue
        website = h.get("url") or ""
        host = host_of(website)
        if host in BAD_PRODUCT_HOST:
            reasons["non-product host"] = reasons.get("non-product host", 0) + 1
            continue
        if not is_launch_hn:
            if not website:
                reasons["no product link"] = reasons.get("no product link", 0) + 1
                continue
            if (h.get("points") or 0) < HN_MIN_POINTS:
                reasons["below point floor"] = reasons.get("below point floor", 0) + 1
                continue
        text = strip_html(h.get("story_text") or "")
        blob = title + " " + text
        if has_foreign(blob):
            reasons["foreign place"] = reasons.get("foreign place", 0) + 1
            continue
        product, tagline = parse_named_title(title, r"^(?:Show|Launch) HN:\s*(.*)$")
        if not product or len(product) > 80:
            reasons["bad name"] = reasons.get("bad name", 0) + 1
            continue
        city, st, usa = find_us_place(blob)
        em = GENERIC_EMAIL.search(text)
        day = datetime.fromtimestamp(h["created_at_i"], ET).date().isoformat()
        by_day.setdefault(day, []).append(launch_record(
            source="hn",
            id_=f"hn-{h['objectID']}",
            name=product,
            tagline=tagline,
            description=clip_text(text),
            city=city,
            state=st,
            usa=usa,
            website=website,
            email=em.group(0) if em else "",
            points=h.get("points") or 0,
            date_str=day,
            url=f"https://news.ycombinator.com/item?id={h['objectID']}",
            kind="Launch HN" if is_launch_hn else "Show HN",
        ))
        reasons["ok"] = reasons.get("ok", 0) + 1
    print(f"  Hacker News: kept {reasons.get('ok', 0)}; {reasons}")
    return by_day


def fetch_lobsters(start, end):
    """Official public JSON for the Lobsters 'show' tag (Show Lobsters / Projects)."""
    by_day, reasons, seen = {}, {}, set()
    page = 1
    cutoff = datetime(start.year, start.month, start.day, tzinfo=ET)
    end_dt = datetime(end.year, end.month, end.day, tzinfo=ET) + timedelta(days=1)
    while page <= 15:
        url = "https://lobste.rs/t/show.json" + (f"?page={page}" if page > 1 else "")
        st, body = http_get(url, min_interval=0.3)
        if st != 200:
            reasons["http %s" % st] = reasons.get("http %s" % st, 0) + 1
            break
        items = json.loads(body)
        if not items:
            break
        oldest_on_page = None
        for it in items:
            sid = it.get("short_id")
            if not sid or sid in seen:
                continue
            seen.add(sid)
            created = it.get("created_at") or ""
            try:
                created_dt = datetime.fromisoformat(created.replace("Z", "+00:00")).astimezone(ET)
            except ValueError:
                reasons["bad date"] = reasons.get("bad date", 0) + 1
                continue
            if oldest_on_page is None or created_dt < oldest_on_page:
                oldest_on_page = created_dt
            if created_dt < cutoff or created_dt >= end_dt:
                continue
            title = it.get("title") or ""
            if EXCLUDE_LAUNCH_TITLE.search(title):
                reasons["excluded title"] = reasons.get("excluded title", 0) + 1
                continue
            website = it.get("url") or ""
            host = host_of(website)
            if not website or host in BAD_PRODUCT_HOST or host == "lobste.rs":
                reasons["no product link"] = reasons.get("no product link", 0) + 1
                continue
            if (it.get("score") or 0) < LOBSTERS_MIN_SCORE:
                reasons["below score floor"] = reasons.get("below score floor", 0) + 1
                continue
            text = strip_html(it.get("description") or "")
            blob = title + " " + text
            if has_foreign(blob):
                reasons["foreign place"] = reasons.get("foreign place", 0) + 1
                continue
            product, tagline = parse_named_title(title, r"^(.*)$")
            if not product or len(product) > 80:
                reasons["bad name"] = reasons.get("bad name", 0) + 1
                continue
            city, stcode, usa = find_us_place(blob)
            day = created_dt.date().isoformat()
            comments = it.get("short_id_url") or f"https://lobste.rs/s/{sid}"
            by_day.setdefault(day, []).append(launch_record(
                source="lobsters",
                id_=f"lobsters-{sid}",
                name=product,
                tagline=tagline,
                description=clip_text(text),
                city=city,
                state=stcode,
                usa=usa,
                website=website,
                points=it.get("score") or 0,
                date_str=day,
                url=comments,
                kind="Lobsters Show",
            ))
            reasons["ok"] = reasons.get("ok", 0) + 1
        if oldest_on_page is not None and oldest_on_page < cutoff:
            break
        page += 1
    print(f"  Lobsters: kept {reasons.get('ok', 0)}; {reasons}")
    return by_day


def fetch_foundrlist(start, end):
    """Official public JSON feed; website and longer text from the documented public API."""
    st, body = http_get("https://foundrlist.com/feeds/products.json", min_interval=0.3)
    if st != 200:
        print(f"  FoundrList: feed HTTP {st}")
        return {}
    data = json.loads(body)
    by_day, reasons = {}, {}
    for it in data.get("items", []):
        published = it.get("date_published") or it.get("date_modified") or ""
        try:
            dt = datetime.fromisoformat(published.replace("Z", "+00:00")).astimezone(ET)
        except ValueError:
            reasons["bad date"] = reasons.get("bad date", 0) + 1
            continue
        day = dt.date()
        if day < start or day > end:
            reasons["out of range"] = reasons.get("out of range", 0) + 1
            continue
        name = (it.get("title") or "").strip()
        if not name or len(name) > 80:
            reasons["bad name"] = reasons.get("bad name", 0) + 1
            continue
        listing = it.get("url") or it.get("id") or ""
        summary = it.get("summary") or it.get("content_text") or ""
        website, description, extra = "", summary, ""
        slug = ""
        m = re.search(r"/product/([^/?#]+)", listing)
        if m:
            slug = m.group(1)
        if slug:
            st2, body2 = http_get(f"https://foundrlist.com/api/public/products/{slug}", min_interval=0.2)
            if st2 == 200:
                try:
                    payload = json.loads(body2)
                    rec = payload.get("data") or {}
                    website = rec.get("websiteUrl") or website
                    description = rec.get("description") or rec.get("tagline") or description
                    founder = rec.get("founder") or {}
                    if isinstance(founder, dict):
                        extra = " ".join(str(founder.get(k) or "") for k in ("country", "location", "city", "name"))
                    elif isinstance(founder, str):
                        extra = founder
                except json.JSONDecodeError:
                    pass
        blob = " ".join(x for x in [name, summary, description, extra] if x)
        if has_foreign(blob):
            reasons["foreign place"] = reasons.get("foreign place", 0) + 1
            continue
        city, stcode, usa = find_us_place(blob)
        tags = it.get("tags") or []
        industry = tags[0] if tags and isinstance(tags[0], str) else "Product launch"
        if isinstance(industry, str) and "," in industry:
            industry = industry.split(",")[0].strip() or "Product launch"
        by_day.setdefault(day.isoformat(), []).append(launch_record(
            source="foundrlist",
            id_=f"foundrlist-{slug or re.sub(r'[^a-z0-9]+', '-', name.lower()).strip('-')}",
            name=name,
            tagline=clip_text(summary, 160),
            description=clip_text(description),
            city=city,
            state=stcode,
            usa=usa,
            website=website,
            date_str=day.isoformat(),
            url=listing,
            kind="FoundrList",
            industry=industry or "Product launch",
        ))
        reasons["ok"] = reasons.get("ok", 0) + 1
    print(f"  FoundrList: kept {reasons.get('ok', 0)}; {reasons}")
    return by_day


def fetch_ystartups(start, end):
    """Official public JSON feed of new product listings. Permission is stated on /feeds."""
    st, body = http_get("https://ystartups.com/feeds/products.json", min_interval=0.3)
    if st != 200:
        print(f"  YStartUps: feed HTTP {st}")
        return {}
    data = json.loads(body)
    by_day, reasons = {}, {}
    for it in data.get("items", []):
        published = it.get("date_published") or ""
        try:
            dt = datetime.fromisoformat(published.replace("Z", "+00:00")).astimezone(ET)
        except ValueError:
            reasons["bad date"] = reasons.get("bad date", 0) + 1
            continue
        day = dt.date()
        if day < start or day > end:
            reasons["out of range"] = reasons.get("out of range", 0) + 1
            continue
        raw_title = (it.get("title") or "").strip()
        raw_title = re.sub(r"^#\d+\s+", "", raw_title)
        product, tagline = parse_named_title(raw_title, r"^(.*)$")
        if not product or len(product) > 80:
            reasons["bad name"] = reasons.get("bad name", 0) + 1
            continue
        listing = it.get("url") or it.get("id") or ""
        text = it.get("content_text") or it.get("summary") or tagline
        blob = product + " " + (text or "")
        if has_foreign(blob):
            reasons["foreign place"] = reasons.get("foreign place", 0) + 1
            continue
        city, stcode, usa = find_us_place(blob)
        tags = it.get("tags") or []
        industry = tags[0] if tags and isinstance(tags[0], str) else "Product launch"
        slug = ""
        m = re.search(r"/products/([^/?#]+)", listing)
        if m:
            slug = m.group(1)
        # The feed does not include a first-party company website. Link the official listing
        # as the source; do not invent a product URL.
        by_day.setdefault(day.isoformat(), []).append(launch_record(
            source="ystartups",
            id_=f"ystartups-{slug or re.sub(r'[^a-z0-9]+', '-', product.lower()).strip('-')}",
            name=product,
            tagline=tagline or clip_text(it.get("summary") or "", 160),
            description=clip_text(text),
            city=city,
            state=stcode,
            usa=usa,
            website="",
            date_str=day.isoformat(),
            url=listing,
            kind="YStartUps",
            industry=industry or "Product launch",
        ))
        reasons["ok"] = reasons.get("ok", 0) + 1
    print(f"  YStartUps: kept {reasons.get('ok', 0)}; {reasons}")
    return by_day


def fetch_all_launches(start, end):
    """Return (by_day, sources_ok). sources_ok is the number of feeds that returned."""
    maps = []
    sources_ok = 0
    for name, fn in (
        ("Hacker News", fetch_hn),
        ("Lobsters", fetch_lobsters),
        ("FoundrList", fetch_foundrlist),
        ("YStartUps", fetch_ystartups),
    ):
        try:
            maps.append(fn(start, end))
            sources_ok += 1
        except Exception as ex:
            print(f"  {name} fetch failed:", ex)
    return dedupe_launches(merge_day_maps(*maps)), sources_ok


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--since", help="first date to check (YYYY-MM-DD)")
    ap.add_argument("--lookback", type=int, default=7, help="days back to check when --since is absent")
    ap.add_argument("--refetch", action="store_true", help="refetch Form D days that already have data")
    a = ap.parse_args()
    today = now_et().date()
    start = date.fromisoformat(a.since) if a.since else today - timedelta(days=a.lookback)
    print(f"Checking {start} .. {today}")
    launches = {}
    launch_sources_ok = 0
    try:
        launches, launch_sources_ok = fetch_all_launches(start, today)
    except Exception as ex:
        print("  Launch fetch failed:", ex)
        launch_sources_ok = 0
    print(f"  Launch sources that returned: {launch_sources_ok}")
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
        if launch_sources_ok:
            day_launches = launches.get(d.isoformat(), [])
        elif existing:
            day_launches = [x for x in existing.get("entries", []) if x.get("source") in LAUNCH_SOURCES]
        else:
            day_launches = []
        if entries is None and not day_launches and existing is None:
            d += timedelta(days=1)
            continue
        merged = (entries or []) + day_launches
        apply_street_suppressions(merged)  # removal requests: never store a suppressed street address
        if existing is None or existing.get("entries") != merged:
            save_json(path, {"date": d.isoformat(), "entries": merged,
                             "formd_published": entries is not None})
            changed += 1
        d += timedelta(days=1)
    print(f"Days written: {changed}")
    # Removal requests also cover saved days outside the fetch window: strip suppressed streets from every day file.
    scrubbed = 0
    for name in sorted(os.listdir(DAYS)) if os.path.isdir(DAYS) else []:
        if not name.endswith(".json"):
            continue
        path = os.path.join(DAYS, name)
        day = load_json(path, None)
        if day and apply_street_suppressions(day.get("entries", [])):
            save_json(path, day)
            scrubbed += 1
    if scrubbed:
        print(f"Street-address suppressions applied to {scrubbed} saved day file(s)")
    try:
        fetch_new_companies()
    except Exception as ex:
        print("  New companies fetch failed:", ex)
    try:
        fetch_deals()
    except Exception as ex:
        print("  Deals fetch failed:", ex)
    try:
        print("SBA loans:", fetch_sba())
    except Exception as ex:
        print("  SBA fetch failed:", ex)
    try:
        print("SEC offerings:", fetch_sec_offerings())
    except Exception as ex:
        print("  SEC offerings fetch failed:", ex)
    try:
        print("USAspending:", fetch_usaspending())
    except Exception as ex:
        print("  USAspending fetch failed:", ex)
    try:
        print("SBIR:", fetch_sbir())
    except Exception as ex:
        print("  SBIR fetch failed:", ex)


if __name__ == "__main__":
    main()
