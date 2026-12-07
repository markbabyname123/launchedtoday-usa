"""New federal contract awards to small businesses, from the USAspending.gov API (no key; data is public domain).

Kept: contracts (award types A-D) flagged by the contracting officer as going to a small business,
first awarded in the last 365 days, with a total award value of at least $100,000. Stored per award:
recipient name, city, state, county, award value, dates, agency, NAICS and PSC descriptions, a short
description and the USAspending link. Street addresses and ZIP codes are not stored.

The first run backfills month by month; later runs re-read only the last 14 days.
"""
from __future__ import annotations

import gzip
import re
import json
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import date, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import DATA, USER_AGENT, load_json, save_json  # noqa: E402

API = "https://api.usaspending.gov/api/v2/search/spending_by_award/"
DIR = os.path.join(DATA, "usaspending")
ROWS = os.path.join(DIR, "awards.json.gz")
META = os.path.join(DIR, "meta.json")
WINDOW_DAYS = 365
MIN_AMOUNT = 100000
REFRESH_DAYS = 14
FIELDS = ["Award ID", "Recipient Name", "Start Date", "End Date", "Award Amount", "Description", "Awarding Agency",
          "Awarding Sub Agency", "Contract Award Type", "NAICS", "PSC", "Recipient Location", "generated_internal_id",
          "Base Obligation Date"]


def _post(body, retries=4):
    data = json.dumps(body).encode()
    for attempt in range(retries):
        req = urllib.request.Request(API, data=data, headers={"Content-Type": "application/json", "User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                return json.load(r)
        except (urllib.error.URLError, TimeoutError, ConnectionError) as ex:
            if attempt == retries - 1:
                raise
            time.sleep(8 * (attempt + 1))
            print("  USAspending retry:", ex)


def _title(s):
    s = (s or "").strip()
    if not s.isupper():
        return s
    keep = {"LLC", "LLP", "LP", "PC", "PLLC", "USA", "US", "JV", "II", "III", "IV", "DBA", "AI", "IT"}
    return " ".join(w if w.strip(",.") in keep else w.capitalize() for w in s.split())


def _row(r):
    loc = r.get("Recipient Location") or {}
    if (loc.get("location_country_code") or "USA") != "USA":
        return None
    naics = r.get("NAICS") or {}
    psc = r.get("PSC") or {}
    desc = (r.get("Description") or "").strip()
    return {
        "id": r.get("Award ID"), "name": _title(r.get("Recipient Name")), "city": _title(loc.get("city_name")),
        "state": loc.get("state_code") or "", "county": _title(loc.get("county_name")),
        "amount": round(float(r.get("Award Amount") or 0)), "date": r.get("Base Obligation Date") or r.get("Start Date"),
        "end": r.get("End Date") or "", "agency": r.get("Awarding Agency") or "", "sub": r.get("Awarding Sub Agency") or "",
        "type": (r.get("Contract Award Type") or "").title(), "naics": naics.get("code") or "",
        "industry": (naics.get("description") or "").capitalize(), "psc": (psc.get("description") or "").capitalize()[:90],
        "desc": (desc[:220] + "…") if len(desc) > 220 else desc, "gid": r.get("generated_internal_id") or "",
    }


def fetch_range(start, end):
    out = []
    page, last = 1, None
    while True:
        body = {"filters": {"time_period": [{"start_date": start.isoformat(), "end_date": end.isoformat(),
                                             "date_type": "new_awards_only"}],
                            "award_type_codes": ["A", "B", "C", "D"], "recipient_type_names": ["small_business"],
                            "award_amounts": [{"lower_bound": MIN_AMOUNT}]},
                "fields": FIELDS, "limit": 100, "page": page, "sort": "Award Amount", "order": "desc"}
        if last:
            body["last_record_unique_id"], body["last_record_sort_value"] = last
        d = _post(body)
        for r in d.get("results", []):
            x = _row(r)
            if x and x["id"]:
                out.append(x)
        meta = d.get("page_metadata") or {}
        if not meta.get("hasNext"):
            break
        page += 1
        if meta.get("last_record_unique_id") is not None:
            last = (meta["last_record_unique_id"], meta["last_record_sort_value"])
        time.sleep(0.5)
    return out


def fetch_chunk(start, end):
    try:
        return fetch_range(start, end)
    except (urllib.error.URLError, TimeoutError, ConnectionError):
        if (end - start).days < 1:
            raise
        mid = start + (end - start) // 2
        print(f"  splitting {start}..{end}")
        return fetch_chunk(start, mid) + fetch_chunk(mid + timedelta(days=1), end)


def _load_rows():
    if not os.path.exists(ROWS):
        return {}
    with gzip.open(ROWS, "rt", encoding="utf-8") as f:
        return {r["gid"] or r["id"]: r for r in json.load(f)}


def _save_rows(rows):
    os.makedirs(DIR, exist_ok=True)
    data = sorted(rows.values(), key=lambda r: (r["date"] or "", r["gid"]), reverse=True)
    raw = json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode()
    tmp = ROWS + ".tmp"
    with open(tmp, "wb") as fh:
        with gzip.GzipFile(fileobj=fh, mode="wb", mtime=0) as gz:
            gz.write(raw)
    os.replace(tmp, ROWS)


def fetch_usaspending(today=None):
    today = today or date.today()
    end = today - timedelta(days=1)
    since = today - timedelta(days=WINDOW_DAYS)
    meta = load_json(META, {})
    rows = _load_rows()
    if not rows or not meta.get("through"):
        # Resumable backfill: continue after the newest award already stored; split a chunk on timeouts.
        have = max((r["date"] or "" for r in rows.values()), default="")
        start = max(since, date.fromisoformat(have) - timedelta(days=3)) if have else since
        while start <= end:
            chunk_end = min(start + timedelta(days=14), end)
            got = fetch_chunk(start, chunk_end)
            for r in got:
                rows[r["gid"] or r["id"]] = r
            print(f"  USAspending {start}..{chunk_end}: {len(got)} awards")
            _save_rows(rows)
            start = chunk_end + timedelta(days=1)
    else:
        got = fetch_range(max(since, end - timedelta(days=REFRESH_DAYS)), end)
        for r in got:
            rows[r["gid"] or r["id"]] = r
    rows = {k: v for k, v in rows.items() if (v["date"] or "") >= since.isoformat()}
    _save_rows(rows)
    save_json(META, {"since": since.isoformat(), "through": end.isoformat(), "count": len(rows),
                     "min_amount": MIN_AMOUNT, "source": "https://www.usaspending.gov/"})
    return f"{len(rows)} small-business contract awards, {since} to {end}"


def load_usaspending():
    meta = load_json(META, {})
    rows = list(_load_rows().values())
    for r in rows:
        r["name"] = re.sub(r"\b(INC|CORP|CO|LTD)\b", lambda m: m.group(1).capitalize(), r["name"])
    rows.sort(key=lambda r: (r["date"] or "", r["amount"]), reverse=True)
    return meta, rows


if __name__ == "__main__":
    print(fetch_usaspending())
