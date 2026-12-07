"""SBA 7(a) and 504 loan approvals from the official SBA FOIA files (U.S. Government Works).

Source: https://data.sba.gov/dataset/7a-504-foia (updated quarterly, about a month after
quarter end). The daily job checks the file headers and only re-downloads when SBA posts
a new file, so most days this costs one small request.

Privacy: street addresses, ZIP codes, lender street addresses, and charge-off details are
never stored. Loans where SBA lists the business type as INDIVIDUAL (sole proprietors) are
kept for counts and totals, but the borrower name is not stored or published.
"""
from __future__ import annotations

import csv
import gzip
import io
import json
import os
import re
import sys
import urllib.request
from datetime import date, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import DATA, USER_AGENT, http_get, load_json, save_json  # noqa: E402

DATASET_URL = "https://data.sba.gov/dataset/7a-504-foia"
SBA_DIR = os.path.join(DATA, "sba")
ROWS_PATH = os.path.join(SBA_DIR, "loans.json.gz")
META_PATH = os.path.join(SBA_DIR, "meta.json")
WINDOW_DAYS = 365

# Row layout in loans.json.gz (lists keep the file small).
FIELDS = ["prog", "name", "city", "state", "amount", "date", "lender", "naics", "industry",
          "btype", "age", "jobs", "franchise", "county"]

PATTERNS = {
    "7a": r"FOIA_7a_FY2020_Present_asof_\d+\.csv",
    "504": r"FOIA_504_FY2010_Present_asof_\d+\.csv",
}
FALLBACK = {
    "7a": "https://data.sba.gov/sites/default/files/uploaded_resources/FOIA_7a_FY2020_Present_asof_260930.csv",
    "504": "https://data.sba.gov/sites/default/files/uploaded_resources/FOIA_504_FY2010_Present_asof_260930.csv",
}


def discover_urls():
    status, body = http_get(DATASET_URL, timeout=40, min_interval=0.5)
    out = {}
    if status == 200:
        html = body.decode("utf-8", "replace")
        for k, pat in PATTERNS.items():
            m = re.findall(r"https://data\.sba\.gov/sites/default/files/uploaded_resources/" + pat, html)
            if m:
                out[k] = sorted(set(m))[-1]
    for k, u in FALLBACK.items():
        out.setdefault(k, u)
    return out


def head(url):
    req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=60) as r:
        return {"last_modified": r.headers.get("Last-Modified") or "", "length": r.headers.get("Content-Length") or ""}


def _title(s):
    s = re.sub(r"\s+", " ", (s or "").strip())
    if not s:
        return ""
    if s.isupper() or s.islower():
        s = s.title()
    return s


def _amount(v):
    try:
        return int(round(float(v or 0)))
    except ValueError:
        return 0


def _jobs(v):
    try:
        return int(round(float(v or 0)))
    except ValueError:
        return 0


def stream_rows(url, kind, since):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=600) as r:
        text = io.TextIOWrapper(r, encoding="utf-8-sig", errors="replace", newline="")
        for row in csv.DictReader(text):
            d = (row.get("ApprovalDate") or "")[:10]
            if not d or d < since:
                continue
            st = (row.get("BorrState") or "").strip().upper()
            if len(st) != 2:
                continue
            btype = (row.get("BusinessType") or "").strip().upper()
            name = "" if btype == "INDIVIDUAL" else re.sub(r"\s+", " ", (row.get("BorrName") or "").strip())
            lender = row.get("BankName") if kind == "7a" else row.get("CDC_Name")
            yield [
                "7(a)" if kind == "7a" else "504",
                name,
                _title(row.get("BorrCity")),
                st,
                _amount(row.get("GrossApproval")),
                d,
                re.sub(r"\s+", " ", (lender or "").strip()),
                (row.get("NaicsCode") or "").strip()[:6],
                re.sub(r"\s+", " ", (row.get("NaicsDescription") or "").strip()),
                btype.title(),
                re.sub(r"\s+", " ", (row.get("BusinessAge") or "").strip()),
                _jobs(row.get("JobsSupported")),
                re.sub(r"\s+", " ", (row.get("FranchiseName") or "").strip()),
                _title(row.get("ProjectCounty")),
            ]


def fetch_sba(force=False):
    """Refresh data/sba when SBA posts a new FOIA file. Returns a short status string."""
    meta = load_json(META_PATH, {})
    urls = discover_urls()
    heads = {}
    for k, u in urls.items():
        try:
            heads[k] = head(u)
        except Exception as e:  # keep yesterday's data if SBA is down
            print(f"  SBA HEAD failed for {k}: {e}")
            return "kept (SBA unreachable)"
    same = (not force and os.path.exists(ROWS_PATH)
            and meta.get("urls") == urls
            and all(meta.get("heads", {}).get(k, {}).get("last_modified") == heads[k]["last_modified"] for k in urls))
    if same:
        return f"unchanged (as of {meta.get('as_of')})"
    m = re.search(r"asof_(\d{2})(\d{2})(\d{2})", urls["7a"])
    as_of = f"20{m.group(1)}-{m.group(2)}-{m.group(3)}" if m else date.today().isoformat()
    since = (date.fromisoformat(as_of) - timedelta(days=WINDOW_DAYS - 1)).isoformat()
    rows = []
    for k in ("7a", "504"):
        n0 = len(rows)
        rows.extend(stream_rows(urls[k], k, since))
        print(f"  SBA {k}: {len(rows) - n0} approvals since {since}")
    rows.sort(key=lambda r: (r[5], r[4]), reverse=True)
    os.makedirs(SBA_DIR, exist_ok=True)
    raw = json.dumps({"fields": FIELDS, "rows": rows}, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    with open(ROWS_PATH + ".tmp", "wb") as f:
        with gzip.GzipFile(fileobj=f, mode="wb", mtime=0) as g:
            g.write(raw)
    os.replace(ROWS_PATH + ".tmp", ROWS_PATH)
    save_json(META_PATH, {"urls": urls, "heads": heads, "as_of": as_of, "since": since,
                          "count": len(rows), "dataset": DATASET_URL})
    return f"updated: {len(rows)} approvals {since} to {as_of}"


def load_sba():
    meta = load_json(META_PATH, {})
    if not os.path.exists(ROWS_PATH):
        return meta, []
    with gzip.open(ROWS_PATH, "rt", encoding="utf-8") as f:
        d = json.load(f)
    fields = d["fields"]
    return meta, [dict(zip(fields, r)) for r in d["rows"]]


if __name__ == "__main__":
    print(fetch_sba(force="--force" in sys.argv))
