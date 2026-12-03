"""Build the static site into _site/ from data/days/*.json. Standard library only."""
import json
import os
import shutil
import sys
from datetime import date
from html import escape as h

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import (CONTACT_EMAIL, FORMSUBMIT_ID, DATA, ROOT, SITE_URL, STATES, load_all_days, load_json,  # noqa: E402
                    now_et, slugify)

OUT = os.path.join(ROOT, "_site")
RETENTION_DAYS = int(os.environ.get("RETENTION_DAYS", "365"))
LAUNCH_RETENTION_DAYS = int(os.environ.get("LAUNCH_RETENTION_DAYS", "120"))
MAX_COMPANY_PAGES = int(os.environ.get("MAX_COMPANY_PAGES", "15000"))  # Pages free plan: 20,000 files
OWNER = "Daniel Vahab"
BRAND = "DRV Staffing"
GA_MEASUREMENT_ID = "G-YFFJQ7Y29Z"
GA_TAG = (
    f'<script async src="https://www.googletagmanager.com/gtag/js?id={GA_MEASUREMENT_ID}"></script>'
    f"<script>window.dataLayer=window.dataLayer||[];function gtag(){{dataLayer.push(arguments);}}gtag('js',new Date());gtag('config','{GA_MEASUREMENT_ID}');</script>"
)

CSS = """
@font-face{font-family:"Source Sans 3";font-weight:400 700;font-display:swap;src:url(/assets/fonts/source-sans-3-latin.woff2) format("woff2")}
@font-face{font-family:Fraunces;font-weight:500 700;font-display:swap;src:url(/assets/fonts/fraunces-latin.woff2) format("woff2")}
:root{--bg:#f5f2ea;--fg:#251e15;--card:#fdfcf7;--primary:#204938;--pfg:#f7f5ee;--muted:#5c5449;--mutedbg:#eeebe2;--accent:#f9e3d5;--afg:#4c2817;--border:#d6d1c3}
*{box-sizing:border-box}html{-webkit-font-smoothing:antialiased}
body{margin:0;background:var(--bg);color:var(--fg);font-family:"Source Sans 3",system-ui,sans-serif;line-height:1.5;display:flex;flex-direction:column;min-height:100vh}
a{color:inherit}a:hover{color:var(--primary)}
.wrap{max-width:72rem;margin:0 auto;padding:0 1.5rem}
.serif,h1,h2,h3{font-family:Fraunces,Georgia,serif;font-weight:500;letter-spacing:-.01em}
header.site{border-bottom:2px solid var(--fg)}
.top{display:flex;flex-wrap:wrap;justify-content:space-between;align-items:flex-end;gap:.75rem;border-bottom:1px solid var(--fg);padding:1rem 0 .75rem}
.kicker{font-size:.75rem;font-weight:600;letter-spacing:.18em;text-transform:uppercase;color:var(--primary);margin:0}
.logo{font-family:Fraunces,Georgia,serif;font-size:2.25rem;text-decoration:none}.logo span{color:var(--primary)}
.tagline{max-width:20rem;font-size:.875rem;color:var(--muted);margin:0}
.navrow{display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:.75rem;padding:.75rem 0 1rem}
nav a{font-weight:600;font-size:.9rem;text-decoration:none;margin-right:1rem}nav a.ad{color:var(--afg)}
form.search{display:flex;gap:.5rem;width:100%;max-width:24rem}
input[type=search],input[type=email],select{height:2.5rem;border:1px solid var(--border);border-radius:.5rem;padding:0 .6rem;background:var(--card);font:inherit;width:100%}
button,.btn{height:2.5rem;padding:0 1rem;border-radius:.5rem;border:0;background:var(--primary);color:var(--pfg);font:inherit;font-weight:600;cursor:pointer;text-decoration:none;display:inline-flex;align-items:center}
.btn.outline{background:var(--bg);color:var(--fg);border:1px solid var(--border)}
main{flex:1;padding:2rem 0}
h1{font-size:2.6rem;line-height:1.1;margin:.25rem 0}
.lead{font-size:1.1rem;color:var(--muted);max-width:42rem}.small{font-size:.875rem;color:var(--muted)}
.grid{display:grid;gap:2rem;margin-top:2rem}@media(min-width:1024px){.grid{grid-template-columns:minmax(0,1fr) 18rem}}
.card{background:var(--card);border-radius:.75rem;box-shadow:0 0 0 1px rgba(37,30,21,.1);padding:1rem}
h2.ind{color:var(--primary);font-size:1.25rem;margin:1.5rem 0 0}
ul.list{list-style:none;padding:0;margin:0}ul.list>li{padding:1.25rem 0;border-bottom:1px solid var(--border)}
ul.list h3{font-size:1.5rem;margin:0;line-height:1.2}ul.list h3 a{text-decoration:none}
.badge{display:inline-block;border:1px solid var(--border);border-radius:2rem;font-size:.75rem;font-weight:500;padding:.05rem .5rem;margin-left:.5rem;vertical-align:middle;font-family:"Source Sans 3",sans-serif}
.meta{color:var(--muted);font-size:.9rem;margin:.25rem 0}
dl.facts{display:grid;grid-template-columns:10rem 1fr;gap:.4rem 1rem;margin:0}dl.facts dt{font-weight:600}dl.facts dd{margin:0}
.ad-slot{border:1px dashed var(--border);border-radius:.75rem;padding:1rem;font-size:.9rem}
.ad-slot .lbl{font-size:.7rem;font-weight:600;letter-spacing:.16em;text-transform:uppercase;color:var(--muted)}
.crumbs{font-size:.875rem;color:var(--muted)}
.cols{columns:2 14rem}.cols li{break-inside:avoid;padding:.2rem 0}
footer{border-top:2px solid var(--fg);padding:2rem 0;font-size:.9rem;margin-top:2rem}
.fgrid{display:grid;gap:1.5rem}@media(min-width:768px){.fgrid{grid-template-columns:2fr 1fr 1fr}}
footer ul{list-style:none;padding:0;margin:.5rem 0}footer p.h{font-weight:600;margin:0}
.hidden{display:none}

.tabs{display:flex;flex-wrap:wrap;gap:.5rem;margin:1.25rem 0 0}
.tabs a{border:1px solid var(--border);border-radius:2rem;padding:.35rem .9rem;text-decoration:none;font-weight:600;background:var(--card)}
.tabs a:hover{border-color:var(--primary);color:var(--primary)}
.badge.launch{background:var(--accent);border-color:transparent;color:var(--afg)}
.badge.raise{background:var(--mutedbg)}
.badge.usa{background:var(--primary);color:var(--pfg);border-color:transparent;margin-left:.35rem}
section.block{margin-top:2.5rem}
section.block>h2{margin-bottom:.35rem}
.more{margin-top:1rem}
"""


def is_launch(c):
    return c.get("type") == "launch" or c.get("source") in ("hn", "lobsters", "foundrlist", "ystartups")


def is_raise(c):
    return c.get("source") == "formd"


def fmt_date(d, long=True):
    dt = date.fromisoformat(d)
    return dt.strftime("%A, %B %-d, %Y") if long else dt.strftime("%b %-d, %Y")


def fmt_phone(p):
    import re
    d = re.sub(r"\D", "", p or "")
    if len(d) == 11 and d.startswith("1"):
        d = d[1:]
    return f"({d[:3]}) {d[3:6]}-{d[6:]}" if len(d) == 10 else (p or "")


def money(v):
    try:
        return "${:,.0f}".format(float(v))
    except (TypeError, ValueError):
        return ""


def offering_text(c, for_summary=False):
    """Return a phrase or fact value only when the filing itself states an amount."""
    raw = (c.get("amount") or "").strip()
    if not raw:
        return ""
    if raw.lower() == "indefinite":
        return "The filing lists the offering amount as indefinite." if for_summary else "Indefinite, as stated on the filing"
    m = money(raw)
    if not m:
        return ""
    return f"Form D offering of {m}, as stated on the filing." if for_summary else m


ENTITY = {"Corporation": "a corporation", "Limited Liability Company": "a limited liability company",
          "Limited Partnership": "a limited partnership", "General Partnership": "a general partnership",
          "Business Trust": "a business trust"}

SOURCE_LABEL = {
    "hn": "Hacker News",
    "lobsters": "Lobsters",
    "foundrlist": "FoundrList",
    "ystartups": "YStartUps",
    "formd": "SEC Form D",
}


def place(c):
    st = STATES.get(c.get("state") or "", c.get("state") or "")
    if c.get("city") and st:
        return f'{c["city"]}, {st}'
    if c.get("city"):
        return c["city"]
    return st


def source_label(c):
    return c.get("kind") or SOURCE_LABEL.get(c.get("source"), c.get("source") or "")


def summary(c):
    if is_launch(c):
        src = source_label(c)
        loc = place(c)
        s = f'{c["name"]} was listed as a product launch in a {src} post'
        if loc:
            s += f" that names {loc}"
        s += f' on {fmt_date(c["date"], False)}.'
        if c.get("tagline"):
            s += f' {c["tagline"]}.'
        elif c.get("description"):
            s += f' {c["description"]}'
        return s
    ent = ENTITY.get(c.get("entity_type"), "a company")
    s = f'{c["name"]} is {ent}'
    if c.get("industry"):
        s += f' in {c["industry"]}'
    if c.get("city") and c.get("state"):
        s += f' with a business address in {c["city"]}, {c["state"]}'
    s += "."
    if c.get("year", "").isdigit():
        s += f' Formed in {c["year"]}.'
    elif c.get("year"):
        s += " Not yet formed at filing."
    if c.get("jurisdiction"):
        s += f' Incorporated in {c["jurisdiction"]}.'
    off = offering_text(c, for_summary=True)
    if off:
        s += " " + off
    return s + " This is an SEC Form D fundraising notice, not a product launch. Contact details are copied from the public SEC filing."


class Site:
    def __init__(self):
        self.files = 0
        self.urls = []
        self.run = now_et()
        days = load_all_days()
        cutoff = date.fromordinal(self.run.date().toordinal() - RETENTION_DAYS).isoformat()
        launch_cutoff = date.fromordinal(self.run.date().toordinal() - LAUNCH_RETENTION_DAYS).isoformat()
        self.days = {}
        for d, entries in days.items():
            kept = []
            for c in entries:
                if is_raise(c) and d >= cutoff:
                    kept.append(c)
                elif is_launch(c) and d >= launch_cutoff:
                    kept.append(c)
            if kept:
                self.days[d] = kept
        self.companies = []
        used = {}
        for d in sorted(self.days):
            for c in self.days[d]:
                base = slugify(_strip_suffix(c["name"]))
                slug = base
                if slug in used:
                    slug = f'{base}-{c.get("cik") or c["id"].split("-")[-1]}'
                used[slug] = True
                c["slug"] = slug
                self.companies.append(c)
        self.companies.sort(key=lambda c: (c["date"], c["name"].lower()), reverse=True)
        self.companies = self.companies[:MAX_COMPANY_PAGES]
        keep = {id(c) for c in self.companies}
        self.days = {d: [c for c in e if id(c) in keep] for d, e in self.days.items()}
        self.days = {d: e for d, e in self.days.items() if e}
        self.launches = [c for c in self.companies if is_launch(c)]
        self.raises = [c for c in self.companies if is_raise(c)]
        self.by_state = {}
        for c in self.companies:
            if c.get("state"):
                self.by_state.setdefault(c["state"], []).append(c)
            c["phone"] = fmt_phone(c.get("phone", ""))
        self.featured = load_json(os.path.join(DATA, "featured.json"), {})
        self.ads = load_json(os.path.join(DATA, "ads.json"), {})

    # ---------- layout ----------
    def page(self, path, title, body, desc=None, ld=None, crumbs_ld=None):
        desc = desc or ("A daily directory of young US startups that just launched a product or just raised money. "
                        "Product launches come from public launch posts. Fundraising notices come from new SEC Form D filings. "
                        "Form D is not a launch, and amounts appear only when a filing states them.")
        full_title = title if "LaunchedToday" in title else f"{title} · LaunchedToday USA"
        graph = list(ld or [])
        if path == "/":
            graph += [{"@type": "WebSite", "@id": SITE_URL + "/#website", "name": "LaunchedToday USA", "url": SITE_URL + "/",
                       "description": "A daily directory of young US startups that just launched a product or just raised money."},
                      {"@type": "Organization", "name": "LaunchedToday USA", "url": SITE_URL + "/", "logo": SITE_URL + "/icon.svg"}]
        if crumbs_ld:
            graph.append({"@type": "BreadcrumbList", "itemListElement": [
                {"@type": "ListItem", "position": i + 1, "name": n, "item": SITE_URL + u} for i, (n, u) in enumerate(crumbs_ld)]})
        robots_meta = ("<meta name=\"robots\" content=\"noindex, follow\">" if path in ("/subscribe/thanks/", "/export/", "/search/") else "<meta name=\"robots\" content=\"index, follow, max-snippet:-1, max-image-preview:large\">")
        ld_html = ""
        if graph:
            ld_html = '<script type="application/ld+json">' + json.dumps({"@context": "https://schema.org", "@graph": graph}, separators=(",", ":")) + "</script>"
        html = f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{h(full_title)}</title><meta name="description" content="{h(desc)}"><link rel="canonical" href="{SITE_URL}{path}">
<meta property="og:title" content="{h(full_title)}"><meta property="og:description" content="{h(desc)}"><meta property="og:url" content="{SITE_URL}{path}"><meta property="og:site_name" content="LaunchedToday USA"><meta property="og:type" content="website"><meta property="og:locale" content="en_US"><meta name="twitter:card" content="summary"><meta name="twitter:title" content="{h(full_title)}"><meta name="twitter:description" content="{h(desc)}">{robots_meta}
<link rel="icon" href="/icon.svg" type="image/svg+xml"><link rel="stylesheet" href="/assets/site.css">{ld_html}{GA_TAG}</head><body>
<header class="site"><div class="wrap"><div class="top"><div><p class="kicker">US public record</p><a href="/" class="logo">LaunchedToday <span>USA</span></a></div>
<p class="tagline">Young US startups that just launched, and young US companies that just raised money.</p></div>
<div class="navrow"><nav aria-label="Primary"><a href="/">Today</a><a href="/launches/">Just launched</a><a href="/raises/">Just raised</a><a href="/archive/">Archive</a><a href="/browse/">Browse</a><a href="/states/">States</a><a href="/about/">About</a><a href="/alerts/">Email alerts</a><a href="/advertise/" class="ad">Advertise</a></nav>
<form class="search" role="search" action="/search/" method="get"><input type="search" name="q" placeholder="Search companies, products, cities" aria-label="Search companies and products"><button type="submit">Search</button></form></div></div></header>
<main id="content"><div class="wrap">{body}</div></main>
<footer><div class="wrap fgrid"><div><p class="h">LaunchedToday USA</p><p>A side project by {OWNER} of {BRAND}. Public filings and launch posts only. Form D is a fundraising notice, not a product launch. Not an offer of securities and not investment advice.</p></div>
<div><p class="h">Directory</p><ul><li><a href="/launches/">Just launched</a></li><li><a href="/raises/">Just raised</a></li><li><a href="/archive/">Archive by date</a></li><li><a href="/states/">Filter by state</a></li><li><a href="/industries/">Filter by industry</a></li><li><a href="/export/">CSV export</a></li><li><a href="/about/">Sources and method</a></li><li><a href="/privacy/">Privacy</a></li></ul></div>
<div><p class="h">For the owner</p><ul><li><a href="/subscribe/">Daily email list</a></li><li><a href="/advertise/">Advertise or sponsor</a></li><li><a href="mailto:{CONTACT_EMAIL}">{CONTACT_EMAIL}</a></li></ul>
<p class="small">{len(self.launches)} launches · {len(self.raises)} Form D filings in this build · data run {self.run.strftime("%b %-d, %Y")}. SEC requests use the contact above and stay under 10 per second.</p></div></div></footer>
</body></html>"""
        self.write(path, html)

    def write(self, path, content):
        rel = path.strip("/")
        fp = os.path.join(OUT, rel, "index.html") if not rel.endswith((".html", ".xml", ".txt", ".json", ".csv", ".svg")) else os.path.join(OUT, rel)
        os.makedirs(os.path.dirname(fp), exist_ok=True)
        with open(fp, "w", encoding="utf-8") as f:
            f.write(content)
        self.files += 1
        if fp.endswith("index.html") and path not in ("/subscribe/thanks/", "/export/", "/search/"):
            self.urls.append(path)

    # ---------- fragments ----------
    def badges(self, c):
        if is_raise(c):
            src = '<span class="badge raise">Just raised · SEC Form D</span>'
        else:
            src = f'<span class="badge launch">Just launched · {h(source_label(c))}</span>'
        if c.get("usa"):
            src += '<span class="badge usa">USA</span>'
        return src

    def item(self, c, show_date=False):
        bits = []
        if show_date:
            bits.append(("Filed " if is_raise(c) else "Announced ") + fmt_date(c["date"], False))
        if c.get("phone"):
            bits.append(h(c["phone"]))
        loc = place(c)
        industry = c.get("industry") or ""
        yr = f' · Formed in {c["year"]}' if c.get("year", "").isdigit() else ""
        meta = " · ".join(x for x in [loc, industry + yr if industry or yr else ""] if x)
        product = ""
        if is_launch(c) and c.get("website"):
            product = f'<p class="small"><a href="{h(c["website"])}" rel="nofollow noopener">Product link</a></p>'
        return (f'<li><h3><a href="/company/{c["slug"]}/">{h(c["name"])}</a> {self.badges(c)}</h3>'
                + (f'<p class="meta">{h(meta)}</p>' if meta else "")
                + f'<p>{h(summary(c))}</p>'
                + product
                + (f'<p class="small">{" · ".join(bits)}</p>' if bits else "") + "</li>")

    def ad_slot(self, key):
        """Render a labeled slot only when a direct placement or a network ID is set. Otherwise show nothing."""
        ads = self.ads or {}
        ad = ads.get(key) or {}
        if ad.get("enabled") and ad.get("url"):
            img = f'<img src="{h(ad["image"])}" alt="" style="max-width:100%">' if ad.get("image") else ""
            return (f'<aside class="ad-slot"><p class="lbl">Advertisement</p>{img}<p><a href="{h(ad["url"])}" rel="sponsored noopener">'
                    f'<strong>{h(ad.get("title", ""))}</strong></a><br>{h(ad.get("text", ""))}</p></aside>')
        client = (ads.get("adsense_client") or "").strip()
        slot = (ad.get("adsense_slot") or "").strip()
        if client and slot:
            return (
                f'<aside class="ad-slot"><p class="lbl">Advertisement</p>'
                f'<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client={h(client)}" crossorigin="anonymous"></script>'
                f'<ins class="adsbygoogle" style="display:block" data-ad-client="{h(client)}" data-ad-slot="{h(slot)}" data-ad-format="auto" data-full-width-responsive="true"></ins>'
                f'<script>(adsbygoogle=window.adsbygoogle||[]).push({{}});</script></aside>'
            )
        pub = (ads.get("ethicalads_publisher") or "").strip()
        if pub:
            return (
                f'<aside class="ad-slot"><p class="lbl">Advertisement</p>'
                f'<div data-ea-publisher="{h(pub)}" data-ea-type="image"></div>'
                f'<script async src="https://media.ethicalads.io/media/client/ethicalads.min.js"></script></aside>'
            )
        serve = (ads.get("carbon_serve") or "").strip()
        place_id = (ads.get("carbon_placement") or "").strip()
        if serve and place_id:
            src = h(f"https://cdn.carbonads.com/carbon.js?serve={serve}&placement={place_id}")
            return (
                f'<aside class="ad-slot"><p class="lbl">Advertisement</p>'
                f'<script async src="{src}" id="_carbonads_js"></script></aside>'
            )
        return ""

    def featured_block(self):
        f = self.featured or {}
        if f.get("active") and f.get("url"):
            inner = (f'<h3 class="serif" style="margin:0"><a href="{h(f["url"])}" rel="sponsored noopener">{h(f.get("name", ""))}</a></h3>'
                     f'<p class="small">{h(f.get("line", ""))}</p>')
        else:
            inner = ('<strong>Put a company here</strong><p class="small">A paid spot at the top of the daily list. It is labeled as a placement, '
                     'sold by email, and there is no checkout on the site.</p><a class="btn outline" href="/advertise/">See how featuring works</a>')
        return (f'<section style="margin-top:2rem"><div style="display:flex;justify-content:space-between;align-items:baseline">'
                f'<h2 style="margin:0">Featured</h2><span class="ad-slot lbl" style="border:0;padding:0"><span class="lbl">Paid placement</span></span></div>'
                f'<div class="card">{inner}</div></section>')

    def grouped(self, entries):
        groups = {}
        for c in entries:
            groups.setdefault(c.get("industry") or "Other", []).append(c)
        out = []
        for ind in sorted(groups, key=lambda k: (-len(groups[k]), k)):
            out.append(f'<section><h2 class="ind">{h(ind)}</h2><ul class="list">'
                       + "".join(self.item(c) for c in sorted(groups[ind], key=lambda c: c["name"].lower())) + "</ul></section>")
        return "".join(out)

    def dated_list(self, entries):
        by = {}
        for c in entries:
            by.setdefault(c["date"], []).append(c)
        out = []
        for d in sorted(by, reverse=True):
            items = sorted(by[d], key=lambda c: c["name"].lower())
            out.append(f'<section><h2 class="ind">{fmt_date(d)}</h2><ul class="list">'
                       + "".join(self.item(c) for c in items) + "</ul></section>")
        return "".join(out)

    # ---------- pages ----------
    def build(self):
        if os.path.isdir(OUT):
            shutil.rmtree(OUT)
        os.makedirs(OUT)
        shutil.copytree(os.path.join(ROOT, "assets"), os.path.join(OUT, "assets"))
        with open(os.path.join(OUT, "assets", "site.css"), "w") as f:
            f.write(CSS)
        shutil.copy(os.path.join(ROOT, "assets", "icon.svg"), os.path.join(OUT, "icon.svg"))
        self.home()
        self.launches_page()
        self.raises_page()
        self.archive()
        for c in self.companies:
            self.company(c)
        self.states()
        self.industries()
        self.static_pages()
        self.search_and_browse()
        self.sitemap()
        self.copy_root_static()
        print(f"Built {len(self.launches)} launches and {len(self.raises)} Form D filings across {len(self.days)} days; {self.files} files written to _site/")

    def home(self):
        n_l, n_r = len(self.launches), len(self.raises)
        recent_launch_cutoff = date.fromordinal(self.run.date().toordinal() - 14).isoformat()
        recent_launches = [c for c in self.launches if c["date"] >= recent_launch_cutoff][:40]
        formd_days = [d for d, e in self.days.items() if any(is_raise(c) for c in e)]
        latest_raise = max(formd_days) if formd_days else None
        latest_raises = [c for c in self.days.get(latest_raise, []) if is_raise(c)] if latest_raise else []
        mixed = self.companies[:30]
        today = self.run.date().isoformat()
        note = ""
        if latest_raise and latest_raise != today:
            note = (f'<p class="small">The SEC has not published a Form D index for today yet. Just raised shows {fmt_date(latest_raise)}, '
                    "the newest filing day already in the public record. The daily job checks again the next morning.</p>")
        launch_body = (
            f'<p class="lead">{len(recent_launches)} public product {"launch" if len(recent_launches) == 1 else "launches"} from the last 14 days. '
            "These are launch announcements, not Form D filings.</p>"
            + (f'<ul class="list">{"".join(self.item(c, True) for c in recent_launches)}</ul>' if recent_launches
               else "<p>No product launches in the latest records. The daily job checks the public launch feeds every morning.</p>")
            + '<p class="more"><a class="btn outline" href="/launches/">All launches</a></p>'
        )
        raise_lead = ""
        if latest_raise:
            raise_lead = (f'<p class="lead">{len(latest_raises)} young US {"company" if len(latest_raises) == 1 else "companies"} filed a new Form D on {fmt_date(latest_raise)}. '
                          "A Form D is a fundraising notice, not a product launch. Amounts appear only when the filing states them.</p>")
        else:
            raise_lead = "<p class=\"lead\">No Form D filings are in this build yet.</p>"
        raise_body = (
            raise_lead + note
            + (f'<ul class="list">{"".join(self.item(c) for c in sorted(latest_raises, key=lambda c: c["name"].lower()))}</ul>' if latest_raises else "")
            + '<p class="more"><a class="btn outline" href="/raises/">All Form D filings</a></p>'
        )
        recent_body = (
            f'<p class="lead">The newest launches and fundraising notices together. Each item is labeled so the two are not mixed up.</p>'
            f'<ul class="list">{"".join(self.item(c, True) for c in mixed)}</ul>'
        )
        body = (
            f'<p class="kicker">Funding and launches · updated {fmt_date(today, False)}</p>'
            f'<h1>Just launched and just raised</h1>'
            f'<p class="lead">{n_l} product {"launch" if n_l == 1 else "launches"} and {n_r} Form D {"filing" if n_r == 1 else "filings"} in the current directory. '
            "Form D filings are not product launches.</p>"
            f'<nav class="tabs" aria-label="On this page">'
            f'<a href="#just-launched">Just launched ({len(recent_launches)})</a>'
            f'<a href="#just-raised">Just raised ({len(latest_raises)})</a>'
            f'<a href="#recent">Recent</a></nav>'
            f'<div class="grid"><div>'
            f'<section class="block" id="just-launched"><h2>Just launched</h2>{launch_body}</section>'
            f'<section class="block" id="just-raised"><h2>Just raised</h2>{raise_body}</section>'
            f'<section class="block" id="recent"><h2>Recent</h2>{recent_body}</section>'
            f'</div><div>{self.ad_slot("home")}{self.featured_block()}'
            f'<div class="card" style="margin-top:1rem"><strong>Get the daily list</strong>'
            f'<p class="small">A short weekday email of products that just launched and companies that just filed a Form D.</p>'
            f'<a class="btn" href="/subscribe/">Sign up free</a></div></div></div>'
        )
        self.page("/", "New US Startup Launches and Funding Filings Today · LaunchedToday USA", body,
                  desc="Daily directory of new US startups: products that just launched and companies that just filed an SEC Form D to raise money. Free, updated every day from public records.")

    def launches_page(self):
        n = len(self.launches)
        body = (
            f'<h1>Just launched</h1>'
            f'<p class="lead">{n} public product {"launch" if n == 1 else "launches"} from Hacker News Show HN and Launch HN, '
            "Lobsters Show, FoundrList, and YStartUps. Form D fundraising notices are listed separately under Just raised and are not launches. "
            "A USA tag appears only when the source text names a US place.</p>"
            + (self.dated_list(self.launches) if self.launches else "<p>No launches in the current directory.</p>")
        )
        self.page("/launches/", "New Startup Product Launches Today", body,
                  desc=f"{n} recent US startup product launches from Hacker News Show HN, Lobsters, FoundrList and YStartUps. Updated daily. Form D filings are not included here.",
                  crumbs_ld=[("Today", "/"), ("Just launched", "/launches/")])

    def raises_page(self):
        n = len(self.raises)
        body = (
            f'<h1>Just raised</h1>'
            f'<p class="lead">{n} young US {"company" if n == 1 else "companies"} with a new SEC Form D filing. '
            "A Form D is a notice that a company is raising money, not a product launch, and not a statement that a raise closed. "
            "Amounts appear only when the filing states them.</p>"
            + (self.dated_list(self.raises) if self.raises else "<p>No Form D filings in the current directory.</p>")
        )
        self.page("/raises/", "Startups Raising Money: New SEC Form D Filings", body,
                  desc=f"{n} young US companies with a new SEC Form D fundraising notice, updated daily. A Form D is not a product launch and does not mean a raise closed.",
                  crumbs_ld=[("Today", "/"), ("Just raised", "/raises/")])

    def archive(self):
        rows = "".join(f'<li><a href="/archive/{d}/">{fmt_date(d)}</a> <span class="small">{len(self.days[d])} listings</span></li>'
                       for d in sorted(self.days, reverse=True))
        self.page("/archive/", "Archive", f'<h1>Archive</h1><p class="lead">{len(self.companies)} listings across {len(self.days)} days, mixing product launches and Form D filings. '
                  f'Each date is the filing day or the day of the public launch announcement.</p><ul class="list">{rows}</ul>',
                  desc=f"Archive of {len(self.companies)} US startup launches and SEC Form D filings across {len(self.days)} days, listed by date.",
                  crumbs_ld=[("Today", "/"), ("Archive", "/archive/")])
        for d, e in self.days.items():
            nl = sum(1 for c in e if is_launch(c))
            nr = sum(1 for c in e if is_raise(c))
            self.page(f"/archive/{d}/", f"Launches and filings, {fmt_date(d, False)}",
                      f'<p class="crumbs"><a href="/archive/">Archive</a></p><h1>{fmt_date(d)}</h1>'
                      f'<p class="lead">{nl} {"launch" if nl == 1 else "launches"} and {nr} Form D {"filing" if nr == 1 else "filings"}.</p>'
                      f'<ul class="list">{"".join(self.item(c) for c in e)}</ul>',
                      desc=f"US startup launches and SEC Form D filings for {fmt_date(d)}: {nl} {'launch' if nl == 1 else 'launches'} and {nr} Form D {'filing' if nr == 1 else 'filings'}.",
                      crumbs_ld=[("Today", "/"), ("Archive", "/archive/"), (fmt_date(d, False), f"/archive/{d}/")])

    def company(self, c):
        st = STATES.get(c.get("state") or "", c.get("state") or "")
        crumbs = ['<a href="/">Today</a>']
        if is_launch(c):
            crumbs.append('<a href="/launches/">Just launched</a>')
        else:
            crumbs.append('<a href="/raises/">Just raised</a>')
        if c.get("state"):
            crumbs.append(f'<a href="/state/{c["state"].lower()}/">{h(st)}</a>')
        crumbs.append(f'<a href="/archive/{c["date"]}/">{fmt_date(c["date"], False)}</a>')
        loc = place(c)
        meta_bits = [x for x in [loc, c.get("industry") or ""] if x]
        if is_launch(c):
            body = self._launch_company(c, crumbs, meta_bits)
        else:
            body = self._raise_company(c, crumbs, meta_bits, st)
        loc_title = loc or ("USA" if c.get("usa") else "public record")
        kind = "startup launch" if is_launch(c) else "SEC Form D filing"
        self.page(f'/company/{c["slug"]}/', f'{c["name"]}: {kind}, {fmt_date(c["date"], False)} · {loc_title}', body, desc=summary(c)[:300],
                  crumbs_ld=[("Today", "/"), ("Just launched" if is_launch(c) else "Just raised", "/launches/" if is_launch(c) else "/raises/"),
                             (c["name"], f'/company/{c["slug"]}/')])

    def _launch_company(self, c, crumbs, meta_bits):
        facts = [("Name", c["name"]), ("Announced", fmt_date(c["date"])), ("Source", source_label(c))]
        if place(c):
            facts.append(("Place named in the source", place(c)))
        if c.get("usa"):
            facts.append(("USA tag", "Yes, the source text names a US place or the United States."))
        else:
            facts.append(("USA tag", "Not applied. The source text did not name a US place."))
        if c.get("tagline"):
            facts.append(("From the source title", c["tagline"]))
        dl = "".join(f"<dt>{h(k)}</dt><dd>{h(v)}</dd>" for k, v in facts if v)
        desc = ""
        if c.get("description"):
            desc = (f'<section class="card"><h2 style="margin-top:0">What it is</h2>'
                    f'<p class="small">Copied from the source named below. Nothing here is guessed.</p>'
                    f'<p>{h(c["description"])}</p></section>')
        links = []
        if c.get("website"):
            links.append(f'<a class="btn" href="{h(c["website"])}" rel="nofollow noopener">View the product</a>')
        links.append(f'<a class="btn outline" href="{h(c["url"])}" rel="nofollow noopener">View the source on {h(SOURCE_LABEL.get(c["source"], source_label(c)))}</a>')
        if c.get("email"):
            contact = f'<p class="small">A generic company email published in the source: {h(c["email"])}</p>'
        else:
            contact = '<p class="small">No generic company email was published in the source.</p>'
        related = [x for x in self.launches if x is not c][:4]
        rel = "".join(f'<li><a href="/company/{x["slug"]}/">{h(x["name"])}</a> <span class="small">{h(source_label(x))} · {fmt_date(x["date"], False)}</span></li>' for x in related)
        return (
            f'<p class="crumbs">{" / ".join(crumbs)}</p>'
            f'<h1>{h(c["name"])}</h1><p class="meta">{" · ".join(h(x) for x in meta_bits)} {self.badges(c)}</p>'
            f'<p class="lead">{h(summary(c))}</p>'
            f'<div class="grid"><div>{desc}<section style="margin-top:2rem"><h2>From the public record</h2>'
            f'<dl class="facts">{dl}</dl>{contact}<p style="margin-top:1rem">{" ".join(links)}</p></section></div>'
            f'<div>{"<h2>Other recent launches</h2><ul class=list>" + rel + "</ul>" if rel else ""}{self.ad_slot("company")}</div></div>'
        )

    def _raise_company(self, c, crumbs, meta_bits, st):
        src = "from SEC Form D"
        contact = []
        contact.append(f'<dt>Phone</dt><dd>{h(c["phone"])} <span class="small">{src}</span></dd>' if c.get("phone")
                       else '<dt>Phone</dt><dd class="small">No phone was in the public record.</dd>')
        if c.get("street"):
            contact.append(f'<dt>Address</dt><dd>{h(c["street"])}, {h(c["city"])}, {h(c["state"])} {h(c.get("zip", ""))} <span class="small">{src}</span></dd>')
        contact.append(f'<dt>Email</dt><dd>{h(c["email"])} <span class="small">{src}</span></dd>' if c.get("email")
                       else '<dt>Email</dt><dd class="small">No generic company email was published in the source.</dd>')
        contact.append(f'<dt>Website</dt><dd><a href="{h(c["website"])}" rel="nofollow noopener">{h(c["website"])}</a></dd>' if c.get("website")
                       else '<dt>Website</dt><dd class="small">No company website was in the public record.</dd>')
        officers = ""
        if c.get("officers"):
            officers = ('<section style="margin-top:2rem"><h2>Officers named in the filing</h2><ul class="list">'
                        + "".join(f'<li style="padding:.5rem 0"><strong>{h(o["name"])}</strong> <span class="small">{h(", ".join(o["roles"]))} · from SEC Form D</span></li>'
                                  for o in c["officers"])
                        + '</ul><p class="small">Home addresses of officers are left off this page even when a filing includes them.</p></section>')
        facts = [("Legal name", c["name"]), ("Date", fmt_date(c["date"])), ("Record type", "SEC Form D fundraising notice, not a product launch")]
        if c.get("year", "").isdigit():
            facts.append(("Formed", f'Formed in {c["year"]}.'))
        elif c.get("year"):
            facts.append(("Formed", c.get("year", "")))
        facts += [("Entity", c.get("entity_type", "")), ("Incorporated", c.get("jurisdiction", "")),
                  ("Industry", c.get("industry", ""))]
        off = offering_text(c)
        if off:
            facts.append(("Offering, as stated on the filing", off))
        facts += [("Securities", ", ".join(c.get("securities", []))), ("Exemption", ", ".join(c.get("exemptions", []))),
                  ("Revenue range", c.get("revenue", "")),
                  ("First sale", fmt_date(c["first_sale"], False) if c.get("first_sale") else "Yet to occur"),
                  ("CIK", c.get("cik", ""))]
        link = f'<a class="btn outline" href="{h(c["url"])}" rel="nofollow noopener">View SEC Form D</a>'
        dl = "".join(f"<dt>{h(k)}</dt><dd>{h(v)}</dd>" for k, v in facts if v)
        related = self.by_state.get(c.get("state"), [])
        related = [x for x in related if x is not c][:4]
        rel = "".join(f'<li><a href="/company/{x["slug"]}/">{h(x["name"])}</a> <span class="small">{h(place(x))} · {h(x.get("industry") or "")}</span></li>' for x in related)
        return (
            f'<p class="crumbs">{" / ".join(crumbs)}</p>'
            f'<h1>{h(c["name"])}</h1><p class="meta">{" · ".join(h(x) for x in meta_bits)} {self.badges(c)}</p>'
            f'<p class="lead">{h(summary(c))}</p>'
            f'<div class="grid"><div><section class="card"><h2 style="margin-top:0">Public business contact</h2>'
            f'<p class="small">Copied from the source named on each line. Nothing here is guessed.</p>'
            f'<dl class="facts">{"".join(contact)}</dl></section>{officers}'
            f'<section style="margin-top:2rem"><h2>From the public record</h2><dl class="facts">{dl}</dl><p style="margin-top:1rem">{link}</p></section></div>'
            f'<div>{"<h2>Also in this directory</h2><ul class=list>" + rel + "</ul>" if rel else ""}{self.ad_slot("company")}'
            f'<p><a href="/industry/{slugify(c.get("industry") or "other")}/">More in {h(c.get("industry") or "this industry")}</a></p></div></div>'
        )

    def states(self):
        by = dict(self.by_state)
        rows = "".join(f'<li><a href="/state/{s.lower()}/">{h(STATES.get(s, s))}</a> <span class="small">{len(v)}</span></li>'
                       for s, v in sorted(by.items(), key=lambda kv: (-len(kv[1]), STATES.get(kv[0], kv[0]))))
        self.page("/states/", "US Startups by State: Launches and Funding Filings", f'<h1>States</h1><p class="lead">Business address state as written on a Form D, or a US place named in a launch post. '
                  "Launches without a stated US place are listed on Just launched and do not get a USA tag.</p><ul class=\"cols\">" + rows + "</ul>",
                  desc=f"Young US startups by state: launches and SEC Form D filings listed for {len(by)} states, updated daily.",
                  crumbs_ld=[("Today", "/"), ("States", "/states/")])
        for s, v in by.items():
            n = STATES.get(s, s)
            self.page(f"/state/{s.lower()}/", f"Startups in {n}: New Launches and Form D Filings",
                      f'<p class="crumbs"><a href="/states/">All states</a></p><h1>{h(n)}</h1><p class="lead">{len(v)} listings with a stated place in {h(n)}.</p>'
                      f'<ul class="list">{"".join(self.item(c, True) for c in v)}</ul>',
                      desc=f"{len(v)} young startups in {n}: recent product launches and SEC Form D fundraising filings with a stated {n} place. Updated daily.",
                      crumbs_ld=[("Today", "/"), ("States", "/states/"), (n, f"/state/{s.lower()}/")])

    def industries(self):
        by = {}
        for c in self.companies:
            by.setdefault(c.get("industry") or "Other", []).append(c)
        rows = "".join(f'<li><a href="/industry/{slugify(i)}/">{h(i)}</a> <span class="small">{len(v)}</span></li>'
                       for i, v in sorted(by.items(), key=lambda kv: (-len(kv[1]), kv[0])))
        self.page("/industries/", "US Startups by Industry: Launches and Funding Filings", f'<h1>Industries</h1><p class="lead">Industry group as stated on the Form D, or the category published by the launch source.</p><ul class="cols">{rows}</ul>',
                  desc=f"Young US startups by industry: launches and SEC Form D filings grouped into {len(by)} industries, updated daily.",
                  crumbs_ld=[("Today", "/"), ("Industries", "/industries/")])
        for i, v in by.items():
            self.page(f"/industry/{slugify(i)}/", f"{i} Startups: New Launches and Form D Filings",
                      f'<p class="crumbs"><a href="/industries/">All industries</a></p><h1>{h(i)}</h1><p class="lead">{len(v)} listings.</p>'
                      f'<ul class="list">{"".join(self.item(c, True) for c in v)}</ul>',
                      desc=f"{len(v)} young US startups in {i}: recent product launches and SEC Form D fundraising filings. Updated daily.",
                      crumbs_ld=[("Today", "/"), ("Industries", "/industries/"), (i, f"/industry/{slugify(i)}/")])

    def signup_form(self, source):
        return (f'<form action="https://formsubmit.co/{FORMSUBMIT_ID}" method="POST" style="max-width:28rem" referrerpolicy="origin">'
                f'<input type="hidden" name="_subject" value="LaunchedToday signup ({source})"><input type="hidden" name="_template" value="table">'
                f'<input type="hidden" name="_captcha" value="false"><input type="hidden" name="source" value="{source}">'
                f'<input type="hidden" name="_next" value="{SITE_URL}/subscribe/thanks/">'
                f'<div class="hidden" aria-hidden="true"><label>Leave this empty<input type="text" tabindex="-1" autocomplete="off" name="_honey"></label></div>'
                f'<label for="email-{source}"><strong>Email</strong></label><input id="email-{source}" type="email" name="email" required autocomplete="email" placeholder="you@company.com">'
                f'<p><button type="submit">Get the daily list</button></p>'
                f'<p class="small">Free. No account and no payment. The address you type is used only to send the daily list once it starts.</p></form>')

    def static_pages(self):
        self.page("/about/", "About the data", f"""<h1>About the data</h1>
<p class="lead">LaunchedToday USA is a daily directory of young US startups that just launched a product, and young US companies that just filed to raise money. {OWNER} of {BRAND} runs it as a side project. The pages are built from public records, and every listing links back to the record it came from. A scheduled job refreshes the site every morning.</p>
<h2>Just launched and just raised are not the same thing</h2>
<p>Just launched lists public product launch announcements. Just raised lists new SEC Form D filings. A Form D is a notice that a company is raising money. It is not a product launch, not a birth announcement, and it does not say the raise closed, or how much was actually raised, beyond what the filing itself states. Amounts appear on this site only when the filing states them.</p>
<h2>Launch sources</h2>
<p>Product launches are read from public, no-key feeds that allow this kind of use:</p>
<ul>
<li>Hacker News Show HN and Launch HN posts, through the official public Algolia search API at hn.algolia.com/api. Launch HN posts, which are YC company launches, are included regardless of score. Show HN posts are included when they link to a product and have reached at least 10 points, a public signal that the post drew attention.</li>
<li>The official public JSON feed for the Lobsters show tag, at lobste.rs. Posts are included when they link to a product and have a score of at least 3.</li>
<li>The official public product JSON feed and public product API from FoundrList, which states that the feeds may be used with a link back to the FoundrList product page.</li>
<li>The official public product JSON feed from YStartUps, which states that the feeds may be used in an app or newsletter with a link back to the YStartUps product page. That feed does not include a first-party company website, so this site links to the YStartUps listing and does not invent one.</li>
</ul>
<p>A post is left out when the source text names a foreign place. A USA tag is added only when the source text names a US place or the United States. English-language posts on these US-audience feeds with no place named can still appear, without a USA tag. What a product is comes from the source's own text. This site does not invent a description.</p>
<p>Product Hunt is not used. It offers a feed, but its terms are not a clear license to copy and republish listings, and its API requires a key. GitHub trending is not a launch source. LinkedIn, Crunchbase, Wellfound, Indeed, and Glassdoor are not used.</p>
<h2>What gets included from Form D</h2>
<p>A Form D issuer is included when the filing is a new Form D, the business address is in a US state or the District of Columbia, and the issuer was formed within five years of the filing or is not yet formed. Pooled investment funds, REITs, names that are a fund or SPV, business-combination filings, mineral-rights programs, and tenant-in-common syndications are left out. Those are offerings, not operating companies.</p>
<h2>Contact details</h2>
<p>Phone numbers and business addresses are copied from the issuer block of Form D. Officer and director names are copied from the related-person list, with the role the filing states. Their street addresses are not published here, because those lines are often a home. Email addresses are included only when a generic company inbox, such as hello@ or info@, is written in a launch post. The site does not guess an email from a person's name.</p>
<h2>What a date means</h2>
<p>The date on a Form D listing is the day the filing became public. The SEC daily index is published after the US business day, so a Tuesday filing usually appears here on Wednesday morning. The date on a launch listing is the day of the public announcement, in US Eastern time. Launches are kept for {LAUNCH_RETENTION_DAYS} days and Form D filings for {RETENTION_DAYS} days.</p>
<h2>Fair access</h2>
<p>EDGAR is a public-domain record of the US government. Automated reads send the user agent LaunchedTodayUSA {CONTACT_EMAIL} and stay at or below 4 requests per second, under the SEC limit of 10. Hacker News is read through the public Algolia search API. Lobsters, FoundrList, and YStartUps are read through the official public feeds named above.</p>""")
        self.page("/advertise/", "Advertise or sponsor this site", f"""<h1>Advertise or sponsor this site</h1>
<p class="lead">LaunchedToday USA is a daily directory of young US startups that just launched a product or just raised money. If you want to reach founders and the people who work with them, email {OWNER} at {CONTACT_EMAIL}. There is no checkout on the site. He will quote a rate.</p>
<h2>What you can buy now</h2>
<h3>Featured listing</h3>
<p>A company name, one short line, and a link at the top of the daily page. It is marked as a paid placement, so readers can tell it apart from the public-record list.</p>
<h3>Sponsorship</h3>
<p>A labeled mention or logo on the site, or a note in the daily email list once that list is sending. Terms are agreed by email.</p>
<h3>Direct ad slot</h3>
<p>A labeled slot on the home page, and a labeled slot on company pages. These stay blank until a placement is sold or an ad network ID is added in the site config. They do not show an empty box while they are unused.</p>
<h2>How to get in touch</h2>
<p>Email {CONTACT_EMAIL} with the subject line "LaunchedToday advertising". Say which placement you want and for how long.</p>
<p><a class="btn" href="mailto:{CONTACT_EMAIL}?subject=LaunchedToday%20advertising">Email {OWNER}</a></p>""")
        self.page("/privacy/", "Privacy", f"""<h1>Privacy</h1>
<p class="lead">This page explains what this site collects and what it does not. It is written for visitors, and it also covers the disclosures ad networks ask publishers to post.</p>
<h2>Who runs the site</h2>
<p>LaunchedToday USA is a side project by {OWNER} of {BRAND}. Questions go to {CONTACT_EMAIL}.</p>
<h2>What the site is</h2>
<p>The site is a public directory of young US startups that just launched a product, and young US companies that just filed a Form D. Listings repeat facts from those public records. Form D filings are fundraising notices, not product launches.</p>
<h2>What we collect</h2>
<p>You can read the directory without creating an account. We use Google Analytics (GA4) to measure aggregate traffic. It sets cookies or similar identifiers and collects anonymous usage data, such as the pages you view, your approximate location, and your device. You can opt out with the <a href="https://tools.google.com/dlpage/gaoptout">Google Analytics opt-out browser add-on</a>, or by blocking cookies. We do not set advertising cookies of our own.</p>
<p>If you submit the email signup form, FormSubmit collects the address you type and sends it to {CONTACT_EMAIL} so we can send the daily list. Do not use the form if you do not want that.</p>
<p>The site is hosted on Cloudflare Pages. Like most hosts, Cloudflare may process the IP address, browser, and time of each request in order to serve pages, keep the site up, and block abuse. We do not get a personal profile of you from that.</p>
<h2>Public records</h2>
<p>Company names, business addresses, phone numbers, and officer names on the fundraising listings come from public SEC filings. Launch names, descriptions, and links come from public Hacker News, Lobsters, FoundrList, or YStartUps posts. We copy them. We do not sell a contact list from this site.</p>
<h2>Ads and sponsorships</h2>
<p>The site does not currently show third-party advertising network ads. Paid featured listings and sponsorships, if any, are sold by email and are labeled. Empty ad slots are left blank until a listing or a network ID is set.</p>
<p>If third-party ads are added later, this policy will be updated before they go live, and the following will apply.</p>
<p>Third party vendors, including Google, use cookies to serve ads based on a user's prior visits to this website or other websites. Google's use of advertising cookies enables it and its partners to serve ads to users based on their visit to this site and/or other sites on the Internet. Users may opt out of personalized advertising by visiting <a href="https://adssettings.google.com">Google Ads Settings</a>, or by visiting <a href="https://www.aboutads.info">aboutads.info</a>.</p>
<p>If other ad vendors serve ads here, their names and opt-out links will be added to this page.</p>
<h2>Children</h2>
<p>This site is not directed at children under 13, and we do not knowingly collect personal information from them.</p>
<h2>Changes</h2>
<p>If this policy changes, the new text will be posted on this page. Last revised December 3, 2026.</p>
<h2>Contact</h2>
<p>Email {OWNER} at <a href="mailto:{CONTACT_EMAIL}">{CONTACT_EMAIL}</a>.</p>""")
        self.ads_txt()
        self.page("/subscribe/", "Daily list", f'<h1>Get the daily list by email</h1><p class="lead">A short weekday note of the products that launched and the companies that filed a Form D. Free while the list is getting started.</p>{self.signup_form("subscribe-page")}')
        self.page("/subscribe/thanks/", "Thanks", '<h1>Thanks</h1><p class="lead">Your address was sent. You will get the daily list once it starts.</p><p><a class="btn" href="/">Back to today</a></p>')
        prev = self.companies[:5]
        rows = "".join(f'<tr><td>{h(c["name"])}</td><td>{"Launch" if is_launch(c) else "Form D"}</td><td>{fmt_date(c["date"], False)}</td><td>{h(place(c))}</td><td>{h(c.get("industry") or "")}</td></tr>' for c in prev)
        self.page("/export/", "CSV export", f'<p class="kicker">Future premium feature</p><h1>CSV export</h1><p class="lead">A spreadsheet of the directory is planned as a paid download for recruiters and business development teams. The download is not switched on. The rows below are a preview of public facts already on the site.</p>'
                  f'<div style="overflow-x:auto"><table cellpadding="6"><tr><th align=left>Name</th><th align=left>Type</th><th align=left>Date</th><th align=left>Place</th><th align=left>Industry</th></tr>{rows}</table></div>'
                  f'<h2>Waitlist</h2><p>Ask to hear when the export exists.</p>{self.signup_form("export-waitlist")}')
        nf = self.page_html_404()
        self.write("/404.html", nf)
        self.write("/robots.txt", f"User-Agent: *\nAllow: /\n\nSitemap: {SITE_URL}/sitemap.xml\n")

    def ads_txt(self):
        src = os.path.join(DATA, "ads.txt")
        if os.path.exists(src):
            with open(src, encoding="utf-8") as f:
                body = f.read()
        else:
            body = "# No authorized sellers yet.\n"
        if not body.endswith("\n"):
            body += "\n"
        self.write("/ads.txt", body)

    def page_html_404(self):
        return ('<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
                '<title>Not found · LaunchedToday USA</title><link rel="stylesheet" href="/assets/site.css">' + GA_TAG + '</head><body><main><div class="wrap">'
                '<h1>Page not found</h1><p class="lead">Older listings roll off after a year, and launches roll off sooner.</p><p><a class="btn" href="/">Go to today</a></p></div></main></body></html>')

    def search_and_browse(self):
        idx = [{"n": c["name"], "s": c["slug"], "c": c.get("city", ""), "st": c.get("state") or "", "i": c.get("industry") or "",
                "d": c["date"], "t": "launch" if is_launch(c) else "raise",
                "o": " ".join(o["name"] for o in c.get("officers", []))} for c in self.companies]
        self.write("/search-index.json", json.dumps(idx, separators=(",", ":")))
        js = """<script>
(async()=>{const r=await fetch('/search-index.json');const all=await r.json();
const q=document.getElementById('q'),st=document.getElementById('st'),ind=document.getElementById('ind'),out=document.getElementById('out');
if(st){[...new Set(all.map(x=>x.st).filter(Boolean))].sort().forEach(v=>st.add(new Option(v,v)));[...new Set(all.map(x=>x.i).filter(Boolean))].sort().forEach(v=>ind.add(new Option(v,v)));}
const p=new URLSearchParams(location.search);if(p.get('q'))q.value=p.get('q');
const esc=s=>s.replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
function run(){const t=q.value.trim().toLowerCase();const S=st?st.value:'',I=ind?ind.value:'';
const res=all.filter(x=>(!t||(x.n+' '+x.c+' '+x.o+' '+x.i+' '+x.t).toLowerCase().includes(t))&&(!S||x.st===S)&&(!I||x.i===I)).slice(0,300);
out.innerHTML='<p class="small">'+res.length+(res.length===300?'+':'')+' results</p><ul class="list">'+res.map(x=>'<li style="padding:.75rem 0"><a href="/company/'+x.s+'/"><strong>'+esc(x.n)+'</strong></a> <span class="small">'+(x.t==='launch'?'Just launched':'Just raised')+' · '+esc(x.c)+(x.c?', ':'')+esc(x.st)+' · '+esc(x.i)+' · '+x.d+'</span></li>').join('')+'</ul>';}
[q,st,ind].forEach(e=>e&&e.addEventListener('input',run));run();})();
</script>"""
        self.page("/search/", "Search", '<h1>Search</h1><p><input type="search" id="q" placeholder="Company, product, city, or officer name"></p><div id="out" class="small">Loading…</div>' + js)
        self.page("/browse/", "Browse", '<h1>Browse</h1><p class="lead">Filter the directory by state, industry, or a name. Just launched and Just raised also have their own pages.</p>'
                  '<div style="display:grid;gap:.5rem;grid-template-columns:repeat(auto-fit,minmax(12rem,1fr))"><input type="search" id="q" placeholder="Name"><select id="st"><option value="">All states</option></select><select id="ind"><option value="">All industries</option></select></div>'
                  '<div id="out">Loading the directory…</div>' + js)

    def sitemap(self):
        ts = self.run.strftime("%Y-%m-%d")
        body = "".join(f"<url><loc>{SITE_URL}{u}</loc><lastmod>{ts}</lastmod></url>\n" for u in self.urls)
        self.write("/sitemap.xml", f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{body}</urlset>\n')

    def copy_root_static(self):
        """Copy static/ (GSC verification files, IndexNow key) into the site root."""
        static_dir = os.path.join(ROOT, "static")
        if os.path.isdir(static_dir):
            for name in os.listdir(static_dir):
                if name.startswith('.'):
                    continue
                src = os.path.join(static_dir, name)
                if os.path.isfile(src):
                    shutil.copy(src, os.path.join(OUT, name))
        key_path = os.path.join(DATA, "indexnow.key")
        if os.path.isfile(key_path):
            key = open(key_path, encoding="utf-8").read().strip()
            if key:
                dest = os.path.join(OUT, f"{key}.txt")
                with open(dest, "w", encoding="utf-8") as f:
                    f.write(key + "\n")


def _strip_suffix(name):
    import re
    return re.sub(r"[,\s]+(inc\.?|incorporated|corp\.?|corporation|llc|l\.l\.c\.|ltd\.?|co\.?|pbc|p\.b\.c\.)$", "", name.strip(), flags=re.I)


if __name__ == "__main__":
    Site().build()
