"""Fetch newly registered US companies from free official sources.

Florida uses the same official Sunbiz daily HTTPS files as New Business Lead
Alerts (public data-download login, stored only as environment / GitHub secrets).
Other states are included only when the registry publishes a free bulk or open
data feed whose terms allow reuse. Washington is skipped: the Secretary of
State withdrew the corporations data extract and no longer offers programmatic
bulk access.

This module never writes street addresses, ZIP codes, owner names, registered
agent names, emails, or phone numbers.
"""
from __future__ import annotations

import base64
import json
import os
import re
import sys
from datetime import date, timedelta
from urllib.parse import quote, urlencode

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import DATA, STATES, USER_AGENT, drop_suppressed_listings, http_get, now_et, save_json, slugify  # noqa: E402

LOOKBACK_DAYS = int(os.environ.get("REGISTRY_LOOKBACK_DAYS", "14"))
OUT_PATH = os.path.join(DATA, "new-companies", "latest.json")
ALERTS_CTA = "https://newbusinessleadalerts.com"

# Official Sunbiz daily corporate files (yyyyymmddc.txt). Credentials are the
# publicly posted data-download login, supplied via env (never hardcoded here).
FL_HTTPS = "https://sftp.floridados.gov/Public/doc/cor/"
FL_DOWNLOAD_PAGE = "https://dos.fl.gov/sunbiz/other-services/data-downloads/"
FL_SEARCH = "https://search.sunbiz.org/Inquiry/CorporationSearch/SearchResultDetail"

KEEP_TYPES = {"LLC", "Corporation", "Limited partnership", "Nonprofit"}

SKIPPED = [
    {
        "state": "WA",
        "reason": "The Washington Secretary of State withdrew the Corporations Data Extract and no longer offers a free programmatic bulk feed (data.wa.gov dataset f9jk-mm39, updated August 2024).",
    },
    {
        "state": "other states",
        "reason": "Most secretaries of state do not publish a free bulk or open-data feed that allows reuse. Those states are omitted rather than scraped.",
    },
]


def _fl_creds():
    user = os.environ.get("FL_SFTP_USER") or os.environ.get("SUNBIZ_USER")
    password = os.environ.get("FL_SFTP_PASSWORD") or os.environ.get("SUNBIZ_PASS")
    return user, password


def entity_kind(raw: str) -> str | None:
    r = str(raw or "").upper()
    if re.search(r"NOT-FOR-PROFIT|NONPROFIT|NON-STOCK|NON STOCK|DOMNP|FORNP|NPREG|\bDNC\b|\bFNC\b", r):
        return "Nonprofit"
    if re.search(r"FICTITIOUS|ASSUMED BUSINESS NAME|\bDBA\b|TRADE NAME", r):
        return None
    if re.search(r"FLAL|FORL|\bPLLC\b|\bLLC\b|LIMITED LIABILITY COMPANY|^DLLC|^FLLC", r):
        return "LLC"
    if re.search(r"DOMLP|FORLP|\bLLLP\b|\bLLP\b|LIMITED LIABILITY PARTNERSHIP|LIMITED PARTNERSHIP|\bLP\b|\bDLP\b|\bFLP\b", r):
        return "Limited partnership"
    if re.search(r"DOMP|FORP|CORP|STOCK|\bDPC\b|\bFPC\b|BENEFIT|BUSINESS CORPORATION|INCORPORATED", r):
        return "Corporation"
    return None


def _day(s) -> str | None:
    if not s:
        return None
    t = str(s).strip()
    if "T" in t:
        t = t.split("T", 1)[0]
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", t):
        return t
    return None


def _title(s: str) -> str:
    s = re.sub(r"\s+", " ", str(s or "")).strip()
    if not s:
        return ""
    if s.isupper() or s.islower():
        return s.title()
    return s


def _clean_name(s: str) -> str:
    return re.sub(r"\s+", " ", str(s or "")).strip()


def record(*, state, entity_number, name, entity_type, entity_type_raw, filing_date,
           status, city, county, source, source_page, registry_url):
    name = _clean_name(name)
    if not name or not entity_number or not filing_date or not entity_type:
        return None
    if entity_type not in KEEP_TYPES:
        return None
    city = _title(city) if city else ""
    county = _title(county) if county else ""
    status = _title(status) if status else ""
    st = state.upper()
    slug_id = re.sub(r"[^a-z0-9]+", "-", str(entity_number).lower()).strip("-")
    slug = f"{slugify(name)}-{st.lower()}-{slug_id}"[:120]
    return {
        "id": f"{st}-{entity_number}",
        "name": name,
        "entity_type": entity_type,
        "entity_type_raw": str(entity_type_raw or "").strip(),
        "state": st,
        "state_name": STATES.get(st, st),
        "filing_date": filing_date,
        "status": status,
        "city": city,
        "county": county,
        "source": source,
        "source_page": source_page,
        "registry_url": registry_url,
        "slug": slug,
    }


def _socrata(url, params):
    qs = urlencode(params, safe="()',")
    full = f"{url}?{qs}"
    status, body = http_get(full, timeout=90, headers={"Accept": "application/json"})
    if status != 200:
        print(f"  Socrata HTTP {status} for {url}")
        return None
    try:
        data = json.loads(body.decode("utf-8"))
    except json.JSONDecodeError:
        print(f"  Socrata non-JSON for {url}")
        return None
    if isinstance(data, dict) and data.get("error"):
        print("  Socrata error:", str(data.get("message") or data["error"])[:200])
        return None
    if not isinstance(data, list):
        print("  Socrata unexpected payload")
        return None
    return data


def fetch_socrata_state(cfg, since: str):
    date_field = cfg["date"]
    params = {
        "$select": cfg["select"],
        "$where": f"{date_field} >= '{since}T00:00:00'",
        "$order": f"{date_field} DESC",
        "$limit": "50000",
    }
    # Some portals accept a date without a time.
    rows = _socrata(cfg["url"], params)
    if rows is None:
        params["$where"] = f"{date_field} >= '{since}'"
        rows = _socrata(cfg["url"], params)
    if rows is None:
        return [], f"HTTP or parse error from {cfg['label']}"
    out = []
    seen = set()
    for r in rows:
        rec = cfg["map"](r)
        if not rec:
            continue
        if rec["id"] in seen:
            continue
        seen.add(rec["id"])
        out.append(rec)
    return out, None


def _map_co(r):
    return record(
        state="CO", entity_number=r.get("entityid"), name=r.get("entityname"),
        entity_type=entity_kind(r.get("entitytype")), entity_type_raw=r.get("entitytype"),
        filing_date=_day(r.get("entityformdate")), status=r.get("entitystatus") or "",
        city=r.get("principalcity"), county="",
        source="Colorado Secretary of State (data.colorado.gov)",
        source_page="https://data.colorado.gov/Business/Business-Entities-in-Colorado/4ykn-tg5h",
        registry_url="https://www.coloradosos.gov/biz/BusinessEntityDetail.do?quitButtonDestination=BusinessEntityResults&masterFileId=" + quote(str(r.get("entityid") or "")),
    )


def _map_ny(r):
    return record(
        state="NY", entity_number=r.get("dos_id"), name=r.get("current_entity_name"),
        entity_type=entity_kind(r.get("entity_type")), entity_type_raw=r.get("entity_type"),
        filing_date=_day(r.get("initial_dos_filing_date")), status="Active",
        city=r.get("dos_process_city"), county=r.get("county"),
        source="New York Department of State (data.ny.gov)",
        source_page="https://data.ny.gov/Economic-Development/Active-Corporations-Beginning-1800/n9v6-gdp6",
        registry_url="https://apps.dos.ny.gov/publicInquiry/",
    )


def _map_ct(r):
    return record(
        state="CT", entity_number=r.get("accountnumber"), name=r.get("name"),
        entity_type=entity_kind(r.get("business_type")), entity_type_raw=r.get("business_type"),
        filing_date=_day(r.get("date_registration")), status=r.get("status") or "",
        city=r.get("billingcity"), county="",
        source="Connecticut Secretary of the State (data.ct.gov)",
        source_page="https://data.ct.gov/Business/Connecticut-Business-Registry-Business-Master/n7gp-d28j",
        registry_url="https://service.ct.gov/business/s/onlinebusinesssearch",
    )


def _map_or(r):
    # Oregon's feed is one row per associated name. Prefer a principal-office city when present.
    kind = r.get("associated_name_type") or ""
    city = r.get("city") if kind == "PRINCIPAL PLACE OF BUSINESS" else ""
    rec = record(
        state="OR", entity_number=r.get("registry_number"), name=r.get("business_name"),
        entity_type=entity_kind(r.get("entity_type")), entity_type_raw=r.get("entity_type"),
        filing_date=_day(r.get("registry_date")), status="Active",
        city=city, county="",
        source="Oregon Secretary of State (data.oregon.gov)",
        source_page="https://data.oregon.gov/Business/Active-Businesses-ALL/tckn-sxa6",
        registry_url=(r.get("business_details") or {}).get("url") if isinstance(r.get("business_details"), dict) else "",
    )
    if rec and not rec["registry_url"]:
        rec["registry_url"] = "https://sos.oregon.gov/business/Pages/find-business-information.aspx"
    return rec


def _map_pa(r):
    return record(
        state="PA", entity_number=r.get("filing_number"),
        name=r.get("business_name_source_") or r.get("business_name"),
        entity_type=entity_kind(r.get("typeofbusinessregistration")),
        entity_type_raw=r.get("typeofbusinessregistration"),
        filing_date=_day(r.get("creationdate")), status="Active",
        city=r.get("city"), county=r.get("shortcountyname"),
        source="Pennsylvania Department of State (data.pa.gov)",
        source_page="https://data.pa.gov/Government-That-Works/Registered-Businesses-in-PA-Current-Monthly-County/xvd7-5r2c",
        registry_url="https://file.dos.pa.gov/search/business",
    )


SOCRATA_STATES = [
    {
        "state": "CO", "url": "https://data.colorado.gov/resource/4ykn-tg5h.json",
        "date": "entityformdate",
        "select": "entityid,entityname,entitytype,entitystatus,entityformdate,principalcity",
        "label": "Colorado Secretary of State", "map": _map_co,
        "terms": "Public domain (data.colorado.gov).",
    },
    {
        "state": "NY", "url": "https://data.ny.gov/resource/n9v6-gdp6.json",
        "date": "initial_dos_filing_date",
        "select": "dos_id,current_entity_name,entity_type,initial_dos_filing_date,dos_process_city,county",
        "label": "New York Department of State", "map": _map_ny,
        "terms": "New York State open data terms; statewide business entities dataset.",
    },
    {
        "state": "CT", "url": "https://data.ct.gov/resource/n7gp-d28j.json",
        "date": "date_registration",
        "select": "accountnumber,name,business_type,status,date_registration,billingcity",
        "label": "Connecticut Secretary of the State", "map": _map_ct,
        "terms": "Connecticut open data portal; business registry master file.",
    },
    {
        "state": "OR", "url": "https://data.oregon.gov/resource/tckn-sxa6.json",
        "date": "registry_date",
        "select": "registry_number,business_name,entity_type,registry_date,associated_name_type,city,business_details",
        "label": "Oregon Secretary of State", "map": _map_or,
        "terms": "Oregon open data portal terms; Active Businesses dataset.",
    },
    {
        "state": "PA", "url": "https://data.pa.gov/resource/xvd7-5r2c.json",
        "date": "creationdate",
        "select": "filing_number,business_name,business_name_source_,typeofbusinessregistration,creationdate,city,shortcountyname",
        "label": "Pennsylvania Department of State", "map": _map_pa,
        "terms": "Public domain (data.pa.gov).",
    },
]


def _mdy(s: str) -> str | None:
    t = re.sub(r"\D", "", str(s or ""))
    if len(t) != 8:
        return None
    mm, dd, yyyy = t[:2], t[2:4], t[4:8]
    try:
        date(int(yyyy), int(mm), int(dd))
    except ValueError:
        return None
    return f"{yyyy}-{mm}-{dd}"


def _fl_slice(line: str, start1: int, length: int) -> str:
    a = start1 - 1
    return line[a:a + length].strip()


def _fl_resolved(file_date, txn_date, listed_date, today: str) -> str | None:
    # Sunbiz "File Date" is often a delayed effective date (commonly January 1).
    # Prefer last transaction date when the file date is in the future or looks
    # like a placeholder; otherwise use the official daily file date.
    if file_date and file_date <= today and not (file_date[5:] == "01-01" and listed_date and file_date[:4] != listed_date[:4]):
        if file_date <= listed_date or not listed_date:
            return file_date
    if txn_date and txn_date <= today:
        return txn_date
    if listed_date and listed_date <= today:
        return listed_date
    if file_date and file_date <= today:
        return file_date
    return None


def _sunbiz_url(entity_number: str) -> str:
    doc = quote(str(entity_number).strip())
    return (
        f"{FL_SEARCH}?inquirytype=DocumentNumber&directionType=Initial"
        f"&searchNameOrder={doc}&searchTerm={doc}"
    )


def fetch_florida(since: str, today: str):
    user, password = _fl_creds()
    if not user or not password:
        return [], "Florida skipped: official Sunbiz download credentials are not set (FL_SFTP_USER and FL_SFTP_PASSWORD, or SUNBIZ_USER and SUNBIZ_PASS)."
    auth = base64.b64encode(f"{user}:{password}".encode("utf-8")).decode("ascii")
    headers = {"Authorization": f"Basic {auth}", "Accept": "text/plain,*/*"}
    start = date.fromisoformat(since)
    end = date.fromisoformat(today)
    out = []
    d = start
    files_ok = 0
    while d <= end:
        stamp = d.strftime("%Y%m%d")
        listed = d.isoformat()
        url = f"{FL_HTTPS}{stamp}c.txt"
        status, body = http_get(url, timeout=180, headers=headers, min_interval=0.4)
        if status == 404:
            d += timedelta(days=1)
            continue
        if status != 200 or not body or len(body) < 100:
            print(f"  Florida {stamp}c.txt HTTP {status} or empty")
            d += timedelta(days=1)
            continue
        if b"<!DOCTYPE" in body[:80] or b"<html" in body[:80].lower():
            print(f"  Florida {stamp}c.txt returned HTML instead of the data file")
            d += timedelta(days=1)
            continue
        text = body.decode("latin-1", errors="replace")
        files_ok += 1
        for line in text.splitlines():
            if len(line) < 480:
                continue
            raw_type = _fl_slice(line, 206, 15)
            kind = entity_kind(raw_type)
            if not kind:
                continue
            status_code = _fl_slice(line, 205, 1)
            status_label = {"A": "Active", "I": "Inactive"}.get(status_code, status_code)
            file_date = _mdy(_fl_slice(line, 473, 8))
            txn_date = _mdy(_fl_slice(line, 496, 8)) if len(line) >= 504 else None
            filed = _fl_resolved(file_date, txn_date, listed, today)
            if not filed or filed < since:
                continue
            rec = record(
                state="FL", entity_number=_fl_slice(line, 1, 12),
                name=_fl_slice(line, 13, 192),
                entity_type=kind, entity_type_raw=raw_type,
                filing_date=filed, status=status_label,
                city=_fl_slice(line, 305, 28), county="",
                source="Florida Division of Corporations Sunbiz daily files (dos.fl.gov)",
                source_page=FL_DOWNLOAD_PAGE,
                registry_url=_sunbiz_url(_fl_slice(line, 1, 12)),
            )
            if rec:
                out.append(rec)
        d += timedelta(days=1)
    if not files_ok:
        return [], "Florida: no Sunbiz daily files were downloaded for this window."
    print(f"  Florida: {len(out)} companies from {files_ok} daily files")
    return out, None


def fetch_new_companies(lookback: int = LOOKBACK_DAYS):
    today = now_et().date().isoformat()
    since = (now_et().date() - timedelta(days=lookback)).isoformat()
    records = []
    errors = []
    sources = []
    skipped = list(SKIPPED)

    print(f"New companies {since} .. {today}")
    fl_rows, fl_err = fetch_florida(since, today)
    if fl_err:
        print(" ", fl_err)
        errors.append(fl_err)
        skipped.append({"state": "FL", "reason": fl_err})
    else:
        records.extend(fl_rows)
        sources.append({
            "state": "FL", "count": len(fl_rows),
            "label": "Florida Division of Corporations Sunbiz daily files",
            "page": FL_DOWNLOAD_PAGE,
            "terms": "Official public daily files from the Division of Corporations data downloads page.",
        })

    for cfg in SOCRATA_STATES:
        print(f"  {cfg['state']} ({cfg['label']})...")
        rows, err = fetch_socrata_state(cfg, since)
        if err:
            print("   ", err)
            errors.append(f"{cfg['state']}: {err}")
            skipped.append({"state": cfg["state"], "reason": err})
            continue
        records.extend(rows)
        sources.append({
            "state": cfg["state"], "count": len(rows),
            "label": cfg["label"], "page": cfg["url"].replace(".json", "").replace("resource/", "d/"),
            "terms": cfg["terms"],
        })
        print(f"    {len(rows)} companies")

    # Stable order: newest first, then name.
    records.sort(key=lambda r: (r["filing_date"], r["name"].lower(), r["id"]), reverse=True)
    # Dedup by id in case a state feed overlaps days.
    seen = set()
    uniq = []
    for r in records:
        if r["id"] in seen:
            continue
        seen.add(r["id"])
        uniq.append(r)

    before = len(uniq)
    uniq = drop_suppressed_listings(uniq)  # removal requests: never store a suppressed listing
    if len(uniq) != before:
        print(f"Listing suppressions removed {before - len(uniq)} new-company record(s)")

    payload = {
        "generated_at": now_et().isoformat(),
        "lookback_days": lookback,
        "since": since,
        "until": today,
        "alerts_cta": ALERTS_CTA,
        "sources": sources,
        "skipped": skipped,
        "errors": errors,
        "count": len(uniq),
        "records": uniq,
    }
    save_json(OUT_PATH, payload)
    print(f"Wrote {len(uniq)} new companies to {OUT_PATH}")
    return payload


def load_new_companies():
    path = OUT_PATH
    if not os.path.isfile(path):
        return {"records": [], "sources": [], "skipped": SKIPPED, "count": 0}
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    # Removal requests: drop suppressed listings even if a saved data file still has them.
    if isinstance(data, dict) and isinstance(data.get("records"), list):
        kept = drop_suppressed_listings(data["records"])
        if len(kept) != len(data["records"]):
            data["records"] = kept
            data["count"] = len(kept)
    return data


def main():
    fetch_new_companies()


if __name__ == "__main__":
    main()
