"""Crowdfunding (Form C, Reg CF), Regulation A (Form 1-A) and IPO registrations (S-1, F-1)
from SEC EDGAR. EDGAR filings are public records; requests follow SEC fair-access rules
(declared User-Agent, at most 4 requests per second, see common.http_get).

What is stored per offering: issuer name, city, state, form facts (amounts, price,
security type, funding portal, employees, revenue, net income, assets) and links to the
filing on sec.gov. Street addresses, ZIP codes, phone numbers and contact names are
never stored.

Daily runs read only the EDGAR daily form index for days not yet processed, so a normal
day costs a handful of requests. The first run backfills from the quarterly indexes.
"""
from __future__ import annotations

import json
import os
import re
import sys
import xml.etree.ElementTree as ET_XML
from datetime import date, datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import DATA, http_get, load_json, save_json  # noqa: E402

SEC_DIR = os.path.join(DATA, "sec")
STATE_PATH = os.path.join(SEC_DIR, "offerings.json")
WINDOW_DAYS = 370
MAIN_FORMS = {"C": "cf", "1-A": "rega", "S-1": "ipo", "F-1": "ipo"}
EVENT_FORMS = {"C-W": "withdrawn", "1-A-W": "withdrawn", "RW": "withdrawn", "QUALIF": "qualified",
               "424B4": "priced", "C-U": "progress"}
US = {"AL", "AK", "AZ", "AR", "CA", "CO", "CT", "DE", "DC", "FL", "GA", "HI", "ID", "IL", "IN", "IA",
      "KS", "KY", "LA", "ME", "MD", "MA", "MI", "MN", "MS", "MO", "MT", "NE", "NV", "NH", "NJ", "NM",
      "NY", "NC", "ND", "OH", "OK", "OR", "PA", "RI", "SC", "SD", "TN", "TX", "UT", "VT", "VA", "WA",
      "WV", "WI", "WY", "PR", "GU", "VI", "AS", "MP"}
LINE = re.compile(r"^(\S.*?)\s{2,}(.+?)\s{2,}(\d+)\s+(\d{4}-?\d{2}-?\d{2})\s+(edgar/\S+)\s*$")
FUND_NAME = re.compile(r"\b(trust|etf|fund|bitcoin|ether|crypto|xrp|solana)\b", re.I)


def _strip_ns(root):
    for el in root.iter():
        if isinstance(el.tag, str) and "}" in el.tag:
            el.tag = el.tag.split("}", 1)[1]
    return root


def _t(el, path):
    if el is None:
        return ""
    x = el.find(path)
    return (x.text or "").strip() if x is not None and x.text else ""


def _num(s):
    try:
        return float(str(s).replace(",", "").replace("$", ""))
    except (TypeError, ValueError):
        return None


def _title(s):
    s = (s or "").strip()
    if s.isupper() or s.islower():
        keep = {"LLC", "LP", "INC", "INC.", "CORP", "CORP.", "PBC", "LTD", "LTD.", "II", "III", "IV", "USA", "US", "AI"}
        return " ".join(w if w.upper() in keep and w.isupper() else w.capitalize() for w in s.split())
    return s


def _mdy(s):
    for fmt in ("%m-%d-%Y", "%Y-%m-%d", "%m/%d/%Y"):
        try:
            return datetime.strptime(s, fmt).date().isoformat()
        except (ValueError, TypeError):
            pass
    return ""


def doc_urls(cik, acc):
    nodash = acc.replace("-", "")
    base = f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{nodash}"
    return f"{base}/primary_doc.xml", f"{base}/{acc}-index.htm"


def parse_form_c(xml):
    r = _strip_ns(ET_XML.fromstring(xml))
    if _t(r, "headerData/submissionType") != "C":
        return None
    fd = r.find("formData")
    ii = fd.find("issuerInformation")
    info = ii.find("issuerInfo")
    addr = info.find("issuerAddress")
    st = _t(addr, "stateOrCountry").upper()
    off = fd.find("offeringInformation")
    an = fd.find("annualReportDisclosureRequirements")
    sec = _t(off, "securityOfferedType")
    if sec == "Other" and _t(off, "securityOfferedOtherDesc"):
        sec = _t(off, "securityOfferedOtherDesc")[:60]
    debt = sum(x for x in (_num(_t(an, "shortTermDebtMostRecentFiscalYear")),
                           _num(_t(an, "longTermDebtMostRecentFiscalYear"))) if x)
    return {
        "name": _title(_t(info, "nameOfIssuer")), "city": _title(_t(addr, "city")), "state": st,
        "website": _t(info, "issuerWebsite")[:120],
        "legal": _t(info, "legalStatus/legalStatusForm"),
        "juris": _t(info, "legalStatus/jurisdictionOrganization"),
        "inc": _mdy(_t(info, "legalStatus/dateIncorporation")),
        "portal": _title(_t(ii, "companyName"))[:90],
        "sec": sec, "price": _num(_t(off, "price")),
        "target": _num(_t(off, "offeringAmount")), "max": _num(_t(off, "maximumOfferingAmount")),
        "deadline": _mdy(_t(off, "deadlineDate")),
        "employees": _num(_t(an, "currentEmployees")),
        "revenue": _num(_t(an, "revenueMostRecentFiscalYear")),
        "revenue_prior": _num(_t(an, "revenuePriorFiscalYear")),
        "net_income": _num(_t(an, "netIncomeMostRecentFiscalYear")),
        "assets": _num(_t(an, "totalAssetMostRecentFiscalYear")),
        "cash": _num(_t(an, "cashEquiMostRecentFiscalYear")),
        "debt": debt,
    }


def parse_form_1a(xml):
    r = _strip_ns(ET_XML.fromstring(xml))
    if _t(r, "headerData/submissionType") != "1-A":
        return None
    fd = r.find("formData")
    emp = fd.find("employeesInfo")
    info = fd.find("issuerInfo")
    summ = fd.find("summaryInfo")
    ft, pt = _num(_t(emp, "fullTimeEmployees")) or 0, _num(_t(emp, "partTimeEmployees")) or 0
    return {
        "name": _title(_t(emp, "issuerName")), "city": _title(_t(info, "city")),
        "state": _t(info, "stateOrCountry").upper(), "juris": _t(emp, "jurisdictionOrganization"),
        "inc": _t(emp, "yearIncorporation"), "sic": _t(emp, "sicCode"),
        "industry": _t(info, "industryGroup"), "employees": ft + pt,
        "tier": _t(summ, "indicateTier1Tier2Offering").replace("Tier", "Tier "),
        "sec": _t(summ, "securitiesOfferedTypes")[:80],
        "price": _num(_t(summ, "pricePerSecurity")),
        "max": _num(_t(summ, "totalAggregateOffering")) or _num(_t(summ, "issuerAggregateOffering")),
        "revenue": _num(_t(info, "totalRevenues")), "net_income": _num(_t(info, "netIncome")),
        "assets": _num(_t(info, "totalAssets")), "cash": _num(_t(info, "cashEquivalents")),
        "debt": _num(_t(info, "longTermDebt")), "auditor": _t(info, "nameAuditor")[:80],
        "audited": _t(summ, "financialStatementAuditStatus"),
    }


def parse_submissions(js, filed):
    d = json.loads(js)
    b = (d.get("addresses") or {}).get("business") or {}
    rec = d["filings"]["recent"]
    prior = 0
    for f, dt in zip(rec.get("form", []), rec.get("filingDate", [])):
        if f in ("10-K", "10-Q", "20-F", "40-F", "1-K") and dt < filed:
            prior += 1
    sic = d.get("sic") or ""
    name = d.get("name") or ""
    kind = "spac" if sic == "6770" else ("fund" if sic in ("6221", "6798") and FUND_NAME.search(name)
                                         or FUND_NAME.search(name) and sic in ("", "6221") else "company")
    st = (b.get("stateOrCountry") or "").upper()
    return {
        "name": _title(name), "city": _title(b.get("city") or ""), "state": st if st in US else "",
        "country": "" if st in US else (b.get("stateOrCountryDescription") or b.get("country") or "Outside the US"),
        "sic": sic, "industry": d.get("sicDescription") or "", "juris": d.get("stateOfIncorporation") or "",
        "tickers": (d.get("tickers") or [])[:3], "exchanges": [x for x in (d.get("exchanges") or []) if x][:3],
        "reporting": prior > 0, "ptype": kind, "website": (d.get("website") or "")[:120],
    }


def _index_lines(text):
    for line in text.splitlines():
        m = LINE.match(line)
        if not m:
            continue
        form, name, cik, dt, path = m.groups()
        dt = dt if "-" in dt else f"{dt[:4]}-{dt[4:6]}-{dt[6:]}"
        am = re.search(r"(\d{10}-\d{2}-\d{6})\.txt$", path)
        if am:
            yield form.strip(), name.strip(), str(int(cik)), dt, am.group(1)


def _handle(state, form, name, cik, dt, acc, cutoff):
    if dt < cutoff:
        return
    if form in EVENT_FORMS:
        ev = state["events"].setdefault(cik, [])
        item = [EVENT_FORMS[form], dt]
        if item not in ev:
            ev.append(item)
        return
    kind = MAIN_FORMS.get(form)
    if not kind or acc in state["records"] or acc in state["skipped"]:
        return
    xml_url, idx_url = doc_urls(cik, acc)
    try:
        if kind in ("cf", "rega"):
            st, body = http_get(xml_url)
            if st != 200:
                state["skipped"][acc] = "no primary_doc"
                return
            rec = parse_form_c(body) if kind == "cf" else parse_form_1a(body)
            if not rec:
                state["skipped"][acc] = "not original"
                return
            if rec["state"] not in US:
                state["skipped"][acc] = "non-US"
                return
        else:
            st, body = http_get(f"https://data.sec.gov/submissions/CIK{int(cik):010d}.json")
            if st != 200:
                state["skipped"][acc] = "no submissions"
                return
            rec = parse_submissions(body, dt)
    except (ET_XML.ParseError, ValueError, KeyError, AttributeError) as ex:
        state["skipped"][acc] = f"parse {type(ex).__name__}"
        return
    rec.update({"kind": kind, "form": form, "cik": cik,
                "acc": acc, "date": dt, "url": idx_url})
    if not rec.get("name"):
        rec["name"] = _title(name)
    state["records"][acc] = rec


def fetch_sec_offerings(today=None, lookback_days=10):
    today = today or date.today()
    cutoff = (today - timedelta(days=WINDOW_DAYS)).isoformat()
    state = load_json(STATE_PATH, None) or {"last_day": "", "records": {}, "events": {}, "skipped": {}}
    before = len(state["records"])
    if not state["last_day"]:
        start = today - timedelta(days=WINDOW_DAYS)
        qs = sorted({(d.year, (d.month - 1) // 3 + 1) for d in
                     (start + timedelta(days=i) for i in range(0, WINDOW_DAYS + 1, 20))} |
                    {(today.year, (today.month - 1) // 3 + 1)})
        for y, q in qs:
            st, body = http_get(f"https://www.sec.gov/Archives/edgar/full-index/{y}/QTR{q}/form.idx", timeout=120)
            if st != 200:
                raise RuntimeError(f"full index {y}Q{q} HTTP {st}")
            rows = [x for x in _index_lines(body.decode("latin-1"))
                    if x[0] in MAIN_FORMS or x[0] in EVENT_FORMS]
            print(f"  SEC {y}Q{q}: {len(rows)} relevant index rows")
            for row in rows:
                _handle(state, *row, cutoff)
            save_json(STATE_PATH, state)
        last = today - timedelta(days=1)
    else:
        d = max(date.fromisoformat(state["last_day"]) - timedelta(days=3), today - timedelta(days=lookback_days))
        last = None
        while d <= today:
            q = (d.month - 1) // 3 + 1
            st, body = http_get(f"https://www.sec.gov/Archives/edgar/daily-index/{d.year}/QTR{q}/form.{d:%Y%m%d}.idx")
            if st == 200:
                for row in _index_lines(body.decode("latin-1")):
                    if row[0] in MAIN_FORMS or row[0] in EVENT_FORMS:
                        _handle(state, *row, cutoff)
                last = d
            d += timedelta(days=1)
        last = last or date.fromisoformat(state["last_day"])
    state["records"] = {k: v for k, v in state["records"].items() if v["date"] >= cutoff}
    state["skipped"] = {k: v for k, v in state["skipped"].items() if k[11:13] >= str(today.year - 1)[2:]}
    for cik in list(state["events"]):
        state["events"][cik] = [e for e in state["events"][cik] if e[1] >= cutoff]
        if not state["events"][cik]:
            del state["events"][cik]
    state["last_day"] = max(state["last_day"], last.isoformat())
    state["updated"] = today.isoformat()
    save_json(STATE_PATH, state)
    return f"{len(state['records'])} offerings ({len(state['records']) - before:+d}), indexes through {state['last_day']}"


def load_sec_offerings():
    """Return a list of offerings with a status derived from later EDGAR events."""
    state = load_json(STATE_PATH, None)
    if not state:
        return [], {}
    out = []
    for rec in state["records"].values():
        r = dict(rec)
        evs = sorted(e for e in state["events"].get(r["cik"], []) if e[1] >= r["date"])
        r["status"] = ""
        r["progress_updates"] = sum(1 for e in evs if e[0] == "progress")
        for kind, dt in evs:
            if kind == "withdrawn":
                r["status"], r["status_date"] = "withdrawn", dt
                break
            if kind == "priced" and r["kind"] != "cf":
                r["status"], r["status_date"] = "priced", dt
            if kind == "qualified" and r["form"] == "1-A" and not r["status"]:
                r["status"], r["status_date"] = "qualified", dt
        out.append(r)
    out.sort(key=lambda x: (x["date"], x["acc"]), reverse=True)
    return out, {"updated": state.get("updated"), "through": state.get("last_day")}


if __name__ == "__main__":
    print(fetch_sec_offerings())
