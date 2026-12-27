"""Shared helpers for the LaunchedToday USA pipeline. Standard library only."""
import json
import os
import re
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
DAYS = os.path.join(DATA, "days")
SITE_URL = os.environ.get("SITE_URL", "https://launchedtodayusa.com").rstrip("/")
CONTACT_EMAIL = "daniel@drvstaffing.com"
# FormSubmit random-string alias from the activation email. Use this in form actions so the inbox is not in page source.
FORMSUBMIT_ID = "cf348e39fbcfd35f41f0150665ae667e"
USER_AGENT = f"LaunchedTodayUSA {CONTACT_EMAIL}"

try:
    from zoneinfo import ZoneInfo
    ET = ZoneInfo("America/New_York")
except Exception:  # pragma: no cover
    ET = timezone(timedelta(hours=-5))

STATES = {
    "AL": "Alabama", "AK": "Alaska", "AZ": "Arizona", "AR": "Arkansas", "CA": "California",
    "CO": "Colorado", "CT": "Connecticut", "DE": "Delaware", "DC": "District of Columbia",
    "FL": "Florida", "GA": "Georgia", "HI": "Hawaii", "ID": "Idaho", "IL": "Illinois",
    "IN": "Indiana", "IA": "Iowa", "KS": "Kansas", "KY": "Kentucky", "LA": "Louisiana",
    "ME": "Maine", "MD": "Maryland", "MA": "Massachusetts", "MI": "Michigan", "MN": "Minnesota",
    "MS": "Mississippi", "MO": "Missouri", "MT": "Montana", "NE": "Nebraska", "NV": "Nevada",
    "NH": "New Hampshire", "NJ": "New Jersey", "NM": "New Mexico", "NY": "New York",
    "NC": "North Carolina", "ND": "North Dakota", "OH": "Ohio", "OK": "Oklahoma", "OR": "Oregon",
    "PA": "Pennsylvania", "RI": "Rhode Island", "SC": "South Carolina", "SD": "South Dakota",
    "TN": "Tennessee", "TX": "Texas", "UT": "Utah", "VT": "Vermont", "VA": "Virginia",
    "WA": "Washington", "WV": "West Virginia", "WI": "Wisconsin", "WY": "Wyoming",
}


def now_et():
    return datetime.now(ET)


def slugify(text):
    s = text.lower().replace("&", " and ")
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s or "company"


_last_request = [0.0]


def http_get(url, *, min_interval=0.25, retries=4, timeout=40, headers=None):
    """GET with a polite rate limit (default 4 requests/second) and retries.

    Returns (status, bytes). 403/404 are returned, not raised, because EDGAR
    answers 403 for an index that is not published yet.
    """
    for attempt in range(retries):
        wait = _last_request[0] + min_interval - time.monotonic()
        if wait > 0:
            time.sleep(wait)
        _last_request[0] = time.monotonic()
        hdrs = {
            "User-Agent": USER_AGENT,
            "Accept-Encoding": "identity",
        }
        if headers:
            hdrs.update(headers)
        req = urllib.request.Request(url, headers=hdrs)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.status, r.read()
        except urllib.error.HTTPError as e:
            if e.code in (403, 404):
                return e.code, b""
            if e.code in (429, 500, 502, 503, 504) and attempt < retries - 1:
                time.sleep(5 * (attempt + 1))
                continue
            raise
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            if attempt < retries - 1:
                time.sleep(5 * (attempt + 1))
                continue
            raise
    return 0, b""


def load_json(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return default


def save_json(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1, sort_keys=True)
        f.write("\n")
    os.replace(tmp, path)


def load_all_days():
    """Return {date_str: [entries]} for every saved day."""
    out = {}
    if not os.path.isdir(DAYS):
        return out
    for name in sorted(os.listdir(DAYS)):
        if name.endswith(".json"):
            out[name[:-5]] = load_json(os.path.join(DAYS, name), {}).get("entries", [])
    return out


# ---------- street-address suppression (removal requests) ----------
ADDRESS_SUPPRESSIONS = os.path.join(DATA, "address-suppressions.json")


def load_street_suppressions():
    """Entries from data/address-suppressions.json whose street address must never be published."""
    return load_json(ADDRESS_SUPPRESSIONS, {}).get("suppress_street", []) or []


def _norm_name(s):
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


def street_suppressed(rec, rules=None):
    """True if rec matches a suppression rule by slug, CIK, record id, or exact legal name."""
    rules = load_street_suppressions() if rules is None else rules
    for r in rules:
        if r.get("slug") and rec.get("slug") and r["slug"] == rec["slug"]:
            return True
        if r.get("cik") and rec.get("cik") and str(r["cik"]).lstrip("0") == str(rec["cik"]).lstrip("0"):
            return True
        if r.get("id") and rec.get("id") and r["id"] == rec["id"]:
            return True
        if r.get("name") and rec.get("name") and _norm_name(r["name"]) == _norm_name(rec["name"]):
            return True
    return False


def apply_street_suppressions(records, rules=None):
    """Drop the street and ZIP from suppressed records, in place. Returns how many records were changed."""
    rules = load_street_suppressions() if rules is None else rules
    n = 0
    if not rules:
        return 0
    for rec in records:
        if isinstance(rec, dict) and street_suppressed(rec, rules):
            rec["street_suppressed"] = True
            if rec.get("street") or rec.get("zip"):
                n += 1
            rec["street"] = ""
            rec["zip"] = ""
    return n


# ---------- listing suppression (removal requests) ----------
LISTING_SUPPRESSIONS = os.path.join(DATA, "listing-suppressions.json")


def load_listing_suppressions():
    """Entries from data/listing-suppressions.json whose listing must never be published."""
    return load_json(LISTING_SUPPRESSIONS, {}).get("suppress_listings", []) or []


def listing_suppressed(rec, rules=None):
    """True if rec matches a listing suppression by slug, record id, or exact legal name."""
    rules = load_listing_suppressions() if rules is None else rules
    if not isinstance(rec, dict):
        return False
    for r in rules:
        if r.get("slug") and rec.get("slug") and r["slug"] == rec["slug"]:
            return True
        if r.get("id") and rec.get("id") and str(r["id"]).upper() == str(rec["id"]).upper():
            return True
        if r.get("name") and rec.get("name") and _norm_name(r["name"]) == _norm_name(rec["name"]):
            return True
    return False


def drop_suppressed_listings(records, rules=None):
    """Return records without the suppressed listings."""
    rules = load_listing_suppressions() if rules is None else rules
    if not rules:
        return list(records)
    return [rec for rec in records if not listing_suppressed(rec, rules)]
