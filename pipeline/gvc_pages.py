"""Established Startups and the merged investor Full directory.

Built on every site build from data/global-vc-connect.json and data/nyc-startups.json,
so daily refreshes keep the merged lists.
- Startups (plus the NYC startups list) are listed in the homepage section "Established Startups".
- Investors are merged into the existing Full directory on /investors/.
Public listing details only. Does not unlock paid investor emails. Does not name the
directory source on public pages.
"""
import json
import os
import re
from html import escape as h
from urllib.parse import urlparse

DATA_NAME = "global-vc-connect.json"
NYC_NAME = "nyc-startups.json"
GENERIC_HOSTS = {
    "apps.apple.com", "github.com", "linkedin.com", "www.linkedin.com", "play.google.com",
    "facebook.com", "x.com", "twitter.com", "instagram.com", "google.com", "crunchbase.com",
    "medium.com", "youtube.com",
}
SUPPORT_EMAIL_MARK = "globalvcconnect"
SUPPORT_PHONE_DIGITS = "919109185469"

STATE_CODES = {
    "Alabama": "AL", "Alaska": "AK", "Arizona": "AZ", "Arkansas": "AR", "California": "CA",
    "Colorado": "CO", "Connecticut": "CT", "Delaware": "DE", "District of Columbia": "DC",
    "Florida": "FL", "Georgia": "GA", "Hawaii": "HI", "Idaho": "ID", "Illinois": "IL",
    "Indiana": "IN", "Iowa": "IA", "Kansas": "KS", "Kentucky": "KY", "Louisiana": "LA",
    "Maine": "ME", "Maryland": "MD", "Massachusetts": "MA", "Michigan": "MI", "Minnesota": "MN",
    "Mississippi": "MS", "Missouri": "MO", "Montana": "MT", "Nebraska": "NE", "Nevada": "NV",
    "New Hampshire": "NH", "New Jersey": "NJ", "New Mexico": "NM", "New York": "NY",
    "North Carolina": "NC", "North Dakota": "ND", "Ohio": "OH", "Oklahoma": "OK", "Oregon": "OR",
    "Pennsylvania": "PA", "Puerto Rico": "PR", "Rhode Island": "RI", "South Carolina": "SC",
    "South Dakota": "SD", "Tennessee": "TN", "Texas": "TX", "Utah": "UT", "Vermont": "VT",
    "Virginia": "VA", "Washington": "WA", "West Virginia": "WV", "Wisconsin": "WI", "Wyoming": "WY",
}
STATE_REGION = {
    "CA": "West Coast", "WA": "West Coast", "OR": "West Coast",
    "HI": "Pacific / Other", "AK": "Pacific / Other", "PR": "Pacific / Other",
    "NY": "Northeast", "PA": "Northeast", "MA": "Northeast", "NH": "Northeast", "NJ": "Northeast",
    "CT": "Northeast", "ME": "Northeast", "RI": "Northeast", "VT": "Northeast",
    "TX": "Southwest", "AZ": "Southwest", "OK": "Southwest", "NM": "Southwest",
    "KY": "Southeast", "GA": "Southeast", "FL": "Southeast", "TN": "Southeast", "NC": "Southeast",
    "AL": "Southeast", "SC": "Southeast", "LA": "Southeast", "MS": "Southeast", "AR": "Southeast", "WV": "Southeast",
    "DC": "Mid-Atlantic", "VA": "Mid-Atlantic", "MD": "Mid-Atlantic", "DE": "Mid-Atlantic",
    "CO": "Mountain West", "UT": "Mountain West", "NV": "Mountain West", "WY": "Mountain West",
    "ID": "Mountain West", "MT": "Mountain West",
    "NE": "Midwest", "IN": "Midwest", "MI": "Midwest", "MO": "Midwest", "IL": "Midwest",
    "IA": "Midwest", "WI": "Midwest", "KS": "Midwest", "OH": "Midwest", "MN": "Midwest",
    "ND": "Midwest", "SD": "Midwest",
}
COUNTRY_NAMES = {
    "IN": "India", "KY": "Cayman Islands", "GB": "United Kingdom", "IL": "Israel", "SG": "Singapore",
    "LU": "Luxembourg", "DE": "Germany", "ES": "Spain", "BR": "Brazil", "FR": "France", "CN": "China",
    "SE": "Sweden", "HK": "Hong Kong", "AE": "United Arab Emirates", "ID": "Indonesia", "CA": "Canada",
    "JP": "Japan", "AU": "Australia", "CL": "Chile", "FI": "Finland", "MX": "Mexico", "CH": "Switzerland",
    "KR": "South Korea", "RU": "Russia", "IE": "Ireland", "TW": "Taiwan", "NL": "Netherlands",
    "IT": "Italy", "BE": "Belgium", "PT": "Portugal", "NZ": "New Zealand", "ZA": "South Africa",
    "NO": "Norway", "DK": "Denmark", "US": "United States",
}
TYPE_MAP = {
    "Venture Capital Fund": "VC fund",
    "Private Equity": "Private equity",
    "Government / DFI": "Government / DFI",
    "Accelerator / Incubator": "Accelerator / program",
    "Family Office": "Family office",
    "Angel Investor": "Angel (individual)",
    "Angel Network / Syndicate": "Angel network",
}


def norm_name(name):
    n = str(name or "").lower().replace("&", " and ")
    n = re.sub(r"[^a-z0-9 ]+", " ", n)
    n = re.sub(r"\b(inc|llc|ltd|corp|corporation|lp|llp|pllc|pbc|limited)\b", " ", n)
    return re.sub(r"\s+", " ", n).strip()


def host(url):
    if not url:
        return ""
    u = url if "://" in url else "http://" + url
    try:
        hh = urlparse(u).netloc.lower().split(":")[0]
    except ValueError:
        return ""
    if hh.startswith("www."):
        hh = hh[4:]
    return "" if hh in GENERIC_HOSTS else hh


def _display_url(url):
    return re.sub(r"^https?://(www\.)?", "", url or "").rstrip("/")


def _place(item):
    if item.get("location"):
        return item["location"]
    bits = [item.get("city"), item.get("region"), item.get("country")]
    return ", ".join(x for x in bits if x)


def _clean_emails(values):
    out = []
    for e in values or []:
        e = (e or "").strip()
        if e and SUPPORT_EMAIL_MARK not in e.lower() and e.lower() not in [x.lower() for x in out]:
            out.append(e)
    return out


def _load(name):
    from common import DATA
    src = os.path.join(DATA, name)
    if not os.path.exists(src):
        return None
    return json.loads(open(src, encoding="utf-8").read())


# ---------------- startups ----------------

def established_startups():
    """Return the combined startup list: directory startups plus NYC startups, merged on website."""
    data = _load(DATA_NAME) or {}
    rows = []
    for item in data.get("items") or []:
        if item.get("kind") == "investor" or not item.get("name"):
            continue
        rows.append({
            "name": item["name"],
            "website": item.get("website") or "",
            "linkedin": item.get("linkedin") or "",
            "founders": item.get("founders") or "",
            "people": item.get("people") or "",
            "emails": _clean_emails(item.get("emails")),
            "location": _place(item),
            "sector": item.get("sector") or "",
            "stage": item.get("stage") or "",
            "founded": item.get("founded") or "",
            "industry": "",
            "backed_by": "",
            "vc": "",
            "existing": "",
        })
    by_host = {}
    for r in rows:
        hh = host(r["website"])
        if hh:
            by_host.setdefault(hh, r)
    nyc = (_load(NYC_NAME) or {}).get("items") or []
    merged = added = 0
    for item in nyc:
        if not item.get("name"):
            continue
        hh = host(item.get("website"))
        target = by_host.get(hh) if hh else None
        if target is None and not hh:
            same = [r for r in rows if norm_name(r["name"]) == norm_name(item["name"]) and not r["website"]]
            target = same[0] if same else None
        if target is not None:
            merged += 1
        else:
            target = {"name": item["name"], "website": item.get("website") or "", "linkedin": "", "founders": "",
                      "people": "", "emails": [], "location": "", "sector": "", "stage": "", "founded": "",
                      "industry": "", "backed_by": "", "vc": "", "existing": ""}
            rows.append(target)
            if hh:
                by_host[hh] = target
            added += 1
        if not target["website"] and item.get("website"):
            target["website"] = item["website"]
        for key in ("founders", "stage", "industry", "backed_by", "vc", "existing"):
            if not target.get(key) and item.get(key):
                target[key] = item[key]
        if not target["location"]:
            target["location"] = "New York City"
        for e in _clean_emails([item.get("email")]):
            if e.lower() not in [x.lower() for x in target["emails"]]:
                target["emails"].append(e)
    rows.sort(key=lambda r: (re.sub(r"^[^0-9a-z]+", "", r["name"].lower()), r["name"].lower()))
    return rows, {"directory_startups": len(rows) - added, "nyc_total": len([i for i in nyc if i.get("name")]),
                  "nyc_merged": merged, "nyc_added": added, "listed": len(rows)}


def _startup_li(r):
    name = h(r["name"])
    web = r.get("website") or ""
    title = f'<a href="{h(web)}" rel="nofollow noopener" target="_blank">{name}</a>' if web else name
    meta = []
    for key in ("sector", "industry"):
        v = r.get(key)
        if v and v not in meta:
            meta.append(v)
    for key in ("stage", "location"):
        if r.get(key):
            meta.append(r[key])
    if r.get("founded"):
        meta.append("Founded " + r["founded"])
    if r.get("vc") == "Yes":
        meta.append("VC backed")
    elif r.get("vc") == "No":
        meta.append("Not VC backed")
    bits = []
    if r.get("founders"):
        bits.append(f'<strong>Founders:</strong> {h(r["founders"])}')
    if r.get("people"):
        bits.append(f'<strong>People named in filings:</strong> {h(r["people"])}')
    if web:
        bits.append(f'<strong>Website:</strong> <a href="{h(web)}" rel="nofollow noopener" target="_blank">{h(_display_url(web))}</a>')
    if r.get("linkedin"):
        bits.append(f'<strong>LinkedIn:</strong> <a href="{h(r["linkedin"])}" rel="nofollow noopener" target="_blank">LinkedIn</a>')
    for email in r.get("emails") or []:
        bits.append(f'<strong>Email:</strong> <a href="mailto:{h(email)}">{h(email)}</a>')
    if r.get("backed_by"):
        bits.append(f'<strong>Backed by:</strong> {h(r["backed_by"])}')
    extra = ""
    if r.get("existing"):
        extra = f'<p class="small">Also on LaunchedToday USA: <a href="{h(r["existing"])}">company page for {name}</a></p>'
    search = " ".join([
        r.get("name") or "", r.get("founders") or "", r.get("people") or "", web, r.get("linkedin") or "",
        " ".join(r.get("emails") or []), r.get("sector") or "", r.get("industry") or "", r.get("location") or "",
        r.get("backed_by") or "", r.get("stage") or "",
    ]).lower()
    return (
        f'<li data-t="{h(search)}"><h3>{title}</h3>'
        + (f'<p class="meta">{h(" · ".join(meta))}</p>' if meta else "")
        + (f'<p class="small">{" · ".join(bits)}</p>' if bits else "")
        + extra
        + "</li>"
    )


def established_section_html(rows, stats):
    n = len(rows)
    n_web = sum(1 for r in rows if r.get("website"))
    n_li = sum(1 for r in rows if r.get("linkedin"))
    n_f = sum(1 for r in rows if r.get("founders"))
    n_em = sum(1 for r in rows if r.get("emails"))
    n_nyc = sum(1 for r in rows if "new york city" in (r.get("location") or "").lower())
    lis = "".join(_startup_li(r) for r in rows)
    script = """<script>(function(){var box=document.querySelector('[data-established-filter]');if(!box)return;var items=[].slice.call(box.querySelectorAll('ul.list>li'));
var q=document.getElementById('established-q'),count=box.querySelector('.fcount');
function run(){var words=(q.value||'').toLowerCase().split(/\\s+/).filter(Boolean),n=0;items.forEach(function(li){var ok=true,t=li.dataset.t||'';
for(var i=0;ok&&i<words.length;i++)if(t.indexOf(words[i])<0)ok=false;li.hidden=!ok;if(ok)n++});
count.textContent=n.toLocaleString()+' of '+items.length.toLocaleString()+' startups shown';}
q.addEventListener('input',run);})();</script>"""
    return (
        '<section class="block" id="established-startups"><h2>Established Startups</h2>'
        f'<p class="lead">{n:,} established startups, including {n_nyc:,} based in New York City. '
        f'{n_web:,} list a website, {n_li:,} list LinkedIn, {n_f:,} name founders, and {n_em:,} show an email. '
        'These are directory profiles, not launch announcements or Form D filings.</p>'
        '<div data-established-filter>'
        '<label class="sr" for="established-q">Search established startups</label>'
        '<input type="search" id="established-q" placeholder="Search name, founder, website, investor, or location" autocomplete="off">'
        f'<p class="small fcount" aria-live="polite">{n:,} startups</p>'
        f'<ul class="list" id="established-list">{lis}</ul></div>'
        + script +
        '</section>'
    )


# ---------------- investors ----------------

def _investor_record(item, used_ids):
    name = item["name"]
    base = "d-" + (re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "investor")
    rid, k = base, 2
    while rid in used_ids:
        rid = f"{base}-{k}"
        k += 1
    used_ids.add(rid)
    itype = item.get("investor_type") or ""
    ty = TYPE_MAP.get(itype, itype or "Investor")
    country = item.get("country") or ""
    st = ""
    ci = item.get("city") or ""
    if country == "US":
        st = STATE_CODES.get(item.get("region") or "", "")
        rg = STATE_REGION.get(st, "Unknown")
    else:
        rg = COUNTRY_NAMES.get(country, "") or ("Unknown" if not country else country)
    rec = {
        "id": rid, "n": name, "e": "Person" if ty == "Angel (individual)" else "Firm", "ty": [ty],
        "bf": 0, "sf": 0, "w": item.get("website") or "", "cf": [], "x": "",
        "ci": ci, "st": st, "rg": rg, "geo": [], "sec": [], "stg": [], "pr": "Unknown", "cs": "",
        "ev": {}, "src": [], "ver": "2026-12-27", "bg": [], "title": "", "firm": "", "pri": 0,
        "has_em": False, "has_ph": False,
    }
    if item.get("sector"):
        rec["sec"] = [s.strip() for s in item["sector"].split(",") if s.strip()]
    if item.get("linkedin"):
        rec["li"] = item["linkedin"]
    if item.get("founders"):
        rec["founders"] = item["founders"]
    if item.get("people"):
        rec["people"] = item["people"]
    if item.get("founded"):
        rec["founded"] = item["founded"]
    if item.get("ticket"):
        rec["ticket"] = item["ticket"]
    if item.get("form_d"):
        rec["form_d"] = item["form_d"]
    if item.get("offering") and item["offering"].lower() != "not stated in the filing":
        rec["offering"] = item["offering"]
    loc = _place(item)
    if loc:
        rec["loc"] = loc
    return rec


def merge_investors(existing):
    """Merge directory investors into the Full directory list. Returns (items, stats)."""
    data = _load(DATA_NAME) or {}
    incoming = [i for i in data.get("items") or [] if i.get("kind") == "investor" and i.get("name")]
    items = [dict(i) for i in existing]
    by_name = {}
    by_host = {}
    for r in items:
        by_name.setdefault(norm_name(r["n"]), []).append(r)
        hh = host(r.get("w"))
        if hh:
            by_host.setdefault(hh, []).append(r)
    used_ids = {r["id"] for r in items}
    matched = added = enriched = 0
    for item in incoming:
        hh = host(item.get("website"))
        target = None
        for cand in by_host.get(hh, []) if hh else []:
            target = cand
            break
        if target is None:
            for cand in by_name.get(norm_name(item["name"]), []):
                cand_host = host(cand.get("w"))
                if hh and cand_host and cand_host != hh:
                    continue  # same name, different website: treat as different investors
                target = cand
                break
        if target is not None:
            matched += 1
            changed = False
            if not target.get("w") and item.get("website"):
                target["w"] = item["website"]
                changed = True
            if not target.get("ci") and item.get("city"):
                target["ci"] = item["city"]
                changed = True
            if not target.get("st") and (item.get("country") == "US") and STATE_CODES.get(item.get("region") or ""):
                target["st"] = STATE_CODES[item["region"]]
                if target.get("rg") in ("", "Unknown", None):
                    target["rg"] = STATE_REGION.get(target["st"], "Unknown")
                changed = True
            for src_key, dst_key in (("linkedin", "li"), ("founders", "founders"), ("people", "people"),
                                     ("founded", "founded"), ("ticket", "ticket"), ("form_d", "form_d")):
                if item.get(src_key) and not target.get(dst_key):
                    target[dst_key] = item[src_key]
                    changed = True
            if item.get("offering") and item["offering"].lower() != "not stated in the filing" and not target.get("offering"):
                target["offering"] = item["offering"]
                changed = True
            if changed:
                enriched += 1
            continue
        rec = _investor_record(item, used_ids)
        items.append(rec)
        added += 1
        by_name.setdefault(norm_name(rec["n"]), []).append(rec)
        if hh:
            by_host.setdefault(hh, []).append(rec)
    return items, {"before": len(existing), "incoming": len(incoming), "matched": matched,
                   "enriched": enriched, "added": added, "after": len(items)}


def _site_path(path):
    from build import OUT
    return os.path.join(OUT, path.strip("/"), "index.html") if path != "/" else os.path.join(OUT, "index.html")


def _read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def _write(path, text):
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


ESTABLISHED_PATH = "/established-startups/"


def add_established_startups(site):
    """Write Established Startups as its own page and keep the homepage free of the list.

    Old /#established-startups links still reach the list: the homepage sends that hash to the new page.
    """
    rows, stats = established_startups()
    site.established_stats = stats
    section = established_section_html(rows, stats).replace(
        '<section class="block" id="established-startups"><h2>Established Startups</h2>',
        '<section class="block" id="established-startups"><h1>Established Startups</h1>', 1)
    if "<h1>Established Startups</h1>" not in section:
        raise SystemExit("Established Startups section heading not found")
    n = len(rows)
    site.page(ESTABLISHED_PATH, "Established Startups",
              '<nav class="crumbs" aria-label="Breadcrumb"><a href="/">Today</a> › Established Startups</nav>' + section,
              desc=f"{n:,} established startups, including startups based in New York City, with websites, LinkedIn, founders, and emails where the listing shows them. Search by name, founder, website, investor, or location.",
              crumbs_ld=[("Home", "/"), ("Established Startups", ESTABLISHED_PATH)])
    path = _site_path("/")
    html = _read(path)
    # Remove the list if an earlier build step put it on the homepage.
    start = html.find('<div class="wrap"><section class="block" id="established-startups">')
    if start != -1:
        end = html.find("</section></div>", start)
        html = html[:start] + html[end + len("</section></div>"):]
    html = html.replace('<a href="#established-startups">Established Startups</a>',
                        f'<a href="{ESTABLISHED_PATH}">Established Startups</a>')
    if 'id="established-startups"' in html:
        raise SystemExit("homepage still contains the Established Startups list")
    if "established-hash-redirect" not in html:
        redirect = ('<script id="established-hash-redirect">(function(){function go(){if(location.hash==="#established-startups")'
                    'location.replace("/established-startups/")}'
                    'window.addEventListener("hashchange",go);go();})();</script>'
                    '<noscript><p class="small"><a href="/established-startups/">Established Startups</a></p></noscript>')
        idx = html.rfind("</body>")
        html = html[:idx] + redirect + html[idx:] if idx != -1 else html + redirect
    _write(path, html)
    # The NYC list now lives in Established Startups. Drop the old page so /nyc-startups/ can redirect there.
    from build import OUT
    import shutil
    nyc_dir = os.path.join(OUT, "nyc-startups")
    if os.path.isdir(nyc_dir):
        shutil.rmtree(nyc_dir)
        site.files = max(0, site.files - 1)
    site.urls = [u for u in site.urls if u != "/nyc-startups/"]
    print(f"Established Startups: {stats['listed']} listed ({stats['directory_startups']} directory startups, "
          f"{stats['nyc_total']} NYC startups, {stats['nyc_merged']} of them merged by website, {stats['nyc_added']} added) at {ESTABLISHED_PATH}")
    return stats


def _is_linkedin(url):
    try:
        host_ = (urlparse(url or "").hostname or "").lower()
    except ValueError:
        return False
    return (url or "").startswith("https://") and (host_ == "linkedin.com" or host_.endswith(".linkedin.com"))


def _linkedin_card(r):
    """One On LinkedIn card, in the same card style as the investor directory and On X."""
    typ = (r.get("ty") or ["Investor"])[0] or "Investor"
    parts = [f'<li class="inv-card" data-ty="{h(typ)}"><div class="inv-h"><h3>{h(r.get("n") or "")}</h3>'
             f'<span class="tag t-type">{h(typ)}</span></div>']
    if r.get("title") or r.get("firm"):
        role = " at ".join(x for x in (r.get("title"), r.get("firm")) if x)
        parts.append(f'<p class="inv-role">{h(role)}</p>')
    loc = ", ".join(x for x in (r.get("ci"), r.get("st")) if x) or (r.get("loc") or "")
    rg = r.get("rg") or ""
    meta = (loc or "Location unknown") + (f" · {rg}" if rg and rg not in ("Unknown", loc) else "")
    parts.append(f'<p class="inv-meta small">{h(meta)}</p>')
    sec = [x for x in (r.get("sec") or []) if x]
    stg = [x for x in (r.get("stg") or []) if x]
    tags = "".join(f'<span class="tag t-sec">{h(x)}</span>' for x in sec[:6])
    if len(sec) > 6:
        tags += f'<span class="tag">+{len(sec) - 6}</span>'
    tags += "".join(f'<span class="tag t-stg">{h(x)}</span>' for x in stg)
    if tags:
        parts.append(f'<div class="inv-tags">{tags}</div>')
    facts = []
    if r.get("cs"):
        facts.append("Check size: " + r["cs"])
    if r.get("ticket"):
        facts.append("Ticket size: " + r["ticket"])
    if facts:
        parts.append(f'<p class="inv-facts small">{h(" · ".join(facts))}</p>')
    btns = []
    if r.get("w"):
        btns.append(f'<a class="btn-s" href="{h(r["w"])}" target="_blank" rel="noopener noreferrer nofollow">Website</a>')
    li = r["li"]
    btns.append(f'<a class="btn-s xiv-url" href="{h(li)}" target="_blank" rel="noopener noreferrer nofollow">{h(li)}</a>')
    if r.get("x"):
        xu = "https://x.com/" + r["x"]
        btns.append(f'<a class="btn-s" href="{h(xu)}" target="_blank" rel="noopener noreferrer nofollow">X @{h(r["x"])}</a>')
    parts.append('<div class="inv-btns">' + "".join(btns) + "</div>")
    extra = []
    if r.get("founders"):
        extra.append("Founders: " + r["founders"])
    if r.get("people"):
        extra.append("People named in filings: " + r["people"])
    if r.get("founded"):
        extra.append("Founded " + str(r["founded"]))
    if extra:
        parts.append(f'<p class="inv-extra small">{h(" · ".join(extra))}</p>')
    parts.append("</li>")
    return "".join(parts)


def add_linkedin_investors_tab(items):
    """Add an On LinkedIn tab right after On X, listing Full directory investors that have a LinkedIn URL."""
    from build import OUT, CONTACT_EMAIL
    page_path = os.path.join(OUT, "investors", "index.html")
    html = _read(page_path)
    if 'id="linkedin-investors"' in html:
        return None
    rows = sorted((r for r in items if _is_linkedin(r.get("li"))), key=lambda r: (r.get("n") or "").lower())
    n = len(rows)
    if not n:
        return 0
    x_tab_end = None
    m = re.search(r'<a class="hub-tab" role="tab" id="tab-x-investors"[^>]*>[^<]*</a>', html)
    if not m:
        raise SystemExit("investors hub has no On X tab; cannot place On LinkedIn after it")
    tab = (f'<a class="hub-tab" role="tab" id="tab-linkedin-investors" href="#linkedin-investors" '
           f'aria-controls="linkedin-investors" aria-selected="false">On LinkedIn ({n:,})</a>')
    html = html[:m.end()] + tab + html[m.end():]
    types = {}
    for r in rows:
        t = (r.get("ty") or ["Investor"])[0] or "Investor"
        types[t] = types.get(t, 0) + 1
    type_opts = '<option value="">All types</option>' + "".join(
        f'<option value="{h(t)}">{h(t)} ({c})</option>' for t, c in sorted(types.items(), key=lambda kv: (-kv[1], kv[0])))
    cards = "\n".join(_linkedin_card(r) for r in rows)
    script = ("<script>(function(){var root=document.getElementById('linkedin-investors');if(!root)return;"
              "var list=document.getElementById('li-inv-list'),items=[].slice.call(list.children),q=document.getElementById('li-inv-q'),"
              "ty=document.getElementById('li-inv-ty'),count=document.getElementById('li-inv-count');"
              "items.forEach(function(li){li._t=(li.textContent||'').toLowerCase()});"
              "function run(){var words=(q.value||'').toLowerCase().split(/\\s+/).filter(Boolean),t=ty.value,k=0;"
              "items.forEach(function(li){var ok=!t||li.dataset.ty===t;for(var i=0;ok&&i<words.length;i++)if(li._t.indexOf(words[i])<0)ok=false;li.hidden=!ok;if(ok)k++});"
              "count.textContent=k+' of '+items.length+' investors match';document.getElementById('li-inv-empty').hidden=k>0}"
              "q.addEventListener('input',run);ty.addEventListener('change',run);"
              "document.getElementById('li-inv-reset').onclick=function(){q.value='';ty.value='';run()};})();</script>")
    section = (
        f'<section id="linkedin-investors" class="hub-panel" role="tabpanel" aria-labelledby="tab-linkedin-investors" hidden>\n'
        f'<h2 id="li-inv-heading">Investors on LinkedIn</h2>\n'
        f'<p class="lead">{n:,} investors in the Full directory have a LinkedIn page. Each card shows the investor name, its LinkedIn link, and the other public details listed for it in the directory.</p>\n'
        f'<p class="inv-disc"><strong>Compiled from public sources; verify before contacting.</strong> Only LinkedIn links already listed for an investor in the Full directory are shown. Nothing here is guessed. Not investment advice and not an offer of securities.</p>\n'
        f'<div class="inv-controls">\n'
        f'<label class="inv-f inv-q"><span>Search</span><input type="search" id="li-inv-q" placeholder="Name, location, sector, or LinkedIn URL" autocomplete="off"></label>\n'
        f'<label class="inv-f"><span>Type</span><select id="li-inv-ty">{type_opts}</select></label>\n'
        f'</div>\n'
        f'<p class="inv-bar"><strong id="li-inv-count" aria-live="polite">{n:,} of {n:,} investors match</strong> <button type="button" id="li-inv-reset" class="btn-s">Reset filters</button></p>\n'
        f'<ul id="li-inv-list" class="inv-list">\n{cards}\n</ul>\n'
        f'<p id="li-inv-empty" class="small" hidden>No investors match these filters. Try removing one.</p>\n'
        + script + '\n'
        f'<p class="small">Want a correction or removal? Email <a href="mailto:{CONTACT_EMAIL}">{CONTACT_EMAIL}</a>.</p>\n'
        f'<p class="xiv-jump xiv-back"><a class="btn-s" href="#investors-top">Back to the top of this page</a> <a class="btn-s" href="#directory">US investor directory</a></p>\n'
        f'</section>\n'
    )
    x_start = html.find('<section id="x-investors"')
    x_end = html.find("</section>", x_start)
    if x_start == -1 or x_end == -1:
        raise SystemExit("investors hub has no On X section")
    x_end += len("</section>")
    html = html[:x_end] + "\n" + section + html[x_end:]
    html = html.replace("Three free lists of US investors", "Four free lists of US investors", 1)
    html = re.sub(r'(<strong>On X</strong> lists [\d,]+ venture investors with verified X profile URLs\.)',
                  lambda mm: mm.group(1) + f' <strong>On LinkedIn</strong> lists the {n:,} investors in the Full directory that have a LinkedIn page.',
                  html, count=1)
    _write(page_path, html)
    print(f"Investors On LinkedIn: {n} investors with a LinkedIn URL")
    return n


def merge_investor_directory(site):
    from build import OUT
    data_path = os.path.join(OUT, "investors", "data.json")
    page_path = os.path.join(OUT, "investors", "index.html")
    if not os.path.exists(data_path) or not os.path.exists(page_path):
        return None
    d = json.loads(_read(data_path))
    before = len(d["items"])
    items, stats = merge_investors(d["items"])
    d["items"] = items
    _write(data_path, json.dumps(d, separators=(",", ":"), ensure_ascii=False))
    after = len(items)
    html = _read(page_path)
    html = html.replace(f"Full directory ({before:,})", f"Full directory ({after:,})")
    html = html.replace(f"<strong>Full directory</strong> has {before:,} ", f"<strong>Full directory</strong> has {after:,} ")
    html = html.replace(f"searchable directory of {before} ", f"searchable directory of {after} ")
    html = html.replace(f"searchable directory of {before:,} ", f"searchable directory of {after:,} ")
    start = html.find("Listed investors: ")
    if start != -1:
        end = html.find(".</p></noscript>", start)
        if end != -1:
            listing = "; ".join(
                (f'<a href="{h(i["w"])}" rel="nofollow noopener">{h(i["n"])}</a>' if i.get("w") else h(i["n"]))
                for i in items)
            html = html[:start] + "Listed investors: " + listing + html[end:]
    _write(page_path, html)
    add_linkedin_investors_tab(items)
    site.investor_merge_stats = stats
    print(f"Investor Full directory: {stats['before']} before, {stats['incoming']} incoming, "
          f"{stats['matched']} matched existing ({stats['enriched']} gained details), {stats['added']} added, {stats['after']} after")
    return stats


def retarget_links(site):
    """Point internal links at the merged sections and drop the old directory link."""
    from build import OUT
    changed = 0
    for root, _dirs, files in os.walk(OUT):
        for name in files:
            if not name.endswith(".html"):
                continue
            fp = os.path.join(root, name)
            html = _read(fp)
            new = html
            new = new.replace('<li><a href="/global-vc-connect/">Global VC Connect directory</a></li>', "")
            new = new.replace('href="/nyc-startups/"', 'href="/established-startups/"')
            new = re.sub(r'href="/global-vc-connect/investors[^"]*"', 'href="/investors/#directory"', new)
            new = re.sub(r'href="/global-vc-connect[^"]*"', 'href="/established-startups/"', new)
            new = new.replace('href="/#established-startups"', 'href="/established-startups/"')
            if new != html:
                _write(fp, new)
                changed += 1
    print(f"Retargeted links on {changed} pages")


def add_gvc_pages(site):
    """Kept as the build hook name. No separate directory pages are written."""
    merge_investor_directory(site)
    add_established_startups(site)
    retarget_links(site)
