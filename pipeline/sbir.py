"""SBIR and STTR awards from the official SBIR.gov bulk award file (U.S. government program data).

The file is about 90 MB and SBIR.gov refreshes it every few weeks, so the daily job sends a
HEAD request and downloads only when Last-Modified changes.

Never stored or published: contact names, PI and research-institution names, emails, phone
numbers, street addresses and ZIP codes. Stored: awards made in the last 24 months
(company, title, agency, branch, phase, program, amount, dates, city, state, ownership flags,
employees, website) and per-company lifetime totals for companies with a recent award.
"""
from __future__ import annotations

import csv
import gzip
import io
import json
import os
import sys
import urllib.request
from collections import defaultdict
from datetime import date, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import DATA, STATES, USER_AGENT, load_json, save_json  # noqa: E402

URL = "https://data.www.sbir.gov/mod_awarddatapublic_no_abstract/award_data_no_abstract.csv"
SOURCE_PAGE = "https://www.sbir.gov/data-resources"
DIR = os.path.join(DATA, "sbir")
AWARDS = os.path.join(DIR, "awards.json.gz")
COMPANIES = os.path.join(DIR, "companies.json.gz")
META = os.path.join(DIR, "meta.json")
WINDOW_DAYS = 730
NAME_TO_ABBR = {v.upper(): k for k, v in STATES.items()}
NAME_TO_ABBR.update({"PUERTO RICO": "PR", "GUAM": "GU", "VIRGIN ISLANDS": "VI", "U.S. VIRGIN ISLANDS": "VI"})


def _title(s):
    s = (s or "").strip()
    if not s.isupper():
        return s
    keep = {"LLC", "LLC.", "LLP", "LP", "PC", "USA", "US", "AI", "II", "III", "IV", "R&D", "IT", "3D", "RF"}
    return " ".join(w if w.strip(",.") in keep else w.capitalize() for w in s.split())


def _key(name):
    return " ".join("".join(c for c in name.upper() if c.isalnum() or c == " ").split())


def _gz_write(path, obj):
    raw = json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode()
    tmp = path + ".tmp"
    with open(tmp, "wb") as fh:
        with gzip.GzipFile(fileobj=fh, mode="wb", mtime=0) as gz:
            gz.write(raw)
    os.replace(tmp, path)


def _gz_read(path, default):
    if not os.path.exists(path):
        return default
    with gzip.open(path, "rt", encoding="utf-8") as f:
        return json.load(f)


def fetch_sbir(today=None, force=False):
    today = today or date.today()
    meta = load_json(META, {})
    req = urllib.request.Request(URL, method="HEAD", headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=60) as r:
        lm = r.headers.get("Last-Modified", "")
    since = (today - timedelta(days=WINDOW_DAYS)).isoformat()
    if not force and lm and lm == meta.get("last_modified") and os.path.exists(AWARDS) and meta.get("since") == since:
        return f"unchanged ({lm})"
    req = urllib.request.Request(URL, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=600) as r:
        text = io.TextIOWrapper(r, encoding="utf-8-sig", errors="replace", newline="")
        csv.field_size_limit(10 ** 9)
        life = defaultdict(lambda: {"n": 0, "total": 0.0, "first": "9999", "last": "0000", "agencies": defaultdict(int),
                                    "p1": 0, "p2": 0, "sttr": 0})
        recent = []
        for row in csv.DictReader(text):
            name = (row.get("Company") or "").strip()
            if not name:
                continue
            yr = (row.get("Award Year") or "").strip()
            dt = (row.get("Proposal Award Date") or "").strip()
            amt = float(row.get("Award Amount") or 0 or 0)
            k = _key(name)
            L = life[k]
            L["n"] += 1
            L["total"] += amt
            if yr:
                L["first"], L["last"] = min(L["first"], yr), max(L["last"], yr)
            L["agencies"][row.get("Agency") or ""] += 1
            ph = row.get("Phase") or ""
            L["p1" if ph == "Phase I" else "p2"] += 1 if ph in ("Phase I", "Phase II") else 0
            L["sttr"] += 1 if row.get("Program") == "STTR" else 0
            eff = dt or (f"{yr}-12-31" if yr else "")
            if eff < since:
                continue
            st = NAME_TO_ABBR.get((row.get("State") or "").strip().upper(), "")
            recent.append({
                "company": _title(name), "key": k, "title": (row.get("Award Title") or "").strip()[:200],
                "agency": row.get("Agency") or "", "branch": row.get("Branch") or "", "phase": ph,
                "program": row.get("Program") or "", "contract": (row.get("Contract") or "").strip()[:60],
                "date": dt, "year": yr, "end": row.get("Contract End Date") or "", "amount": round(amt),
                "topic": (row.get("Topic Code") or "").strip()[:30], "city": _title(row.get("City")), "state": st,
                "hubzone": row.get("HUBZone Owned") == "Y", "sdb": row.get("Socially and Economically Disadvantaged") == "Y",
                "woman": row.get("Woman Owned") == "Y", "employees": row.get("Number Employees") or "",
                "website": (row.get("Company Website") or "").strip()[:120],
            })
    active = {r["key"] for r in recent}
    companies = {k: {"n": v["n"], "total": round(v["total"]), "first": v["first"], "last": v["last"],
                     "agencies": dict(v["agencies"]), "p1": v["p1"], "p2": v["p2"], "sttr": v["sttr"]}
                 for k, v in life.items() if k in active}
    recent.sort(key=lambda r: (r["date"] or r["year"], r["amount"]), reverse=True)
    os.makedirs(DIR, exist_ok=True)
    _gz_write(AWARDS, recent)
    _gz_write(COMPANIES, companies)
    newest = max((r["date"] for r in recent if r["date"]), default="")
    save_json(META, {"last_modified": lm, "since": since, "newest": newest, "count": len(recent),
                     "companies": len(companies), "fetched": today.isoformat(), "source": SOURCE_PAGE})
    return f"{len(recent)} awards since {since}, {len(companies)} companies (file {lm})"


def load_sbir():
    return load_json(META, {}), _gz_read(AWARDS, []), _gz_read(COMPANIES, {})


if __name__ == "__main__":
    print(fetch_sbir(force="--force" in sys.argv))
