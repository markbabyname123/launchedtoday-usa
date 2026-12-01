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
MAX_COMPANY_PAGES = int(os.environ.get("MAX_COMPANY_PAGES", "15000"))  # Pages free plan: 20,000 files
OWNER = "Daniel Vahab"
BRAND = "DRV Staffing"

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
"""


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


ENTITY = {"Corporation": "a corporation", "Limited Liability Company": "a limited liability company",
          "Limited Partnership": "a limited partnership", "General Partnership": "a general partnership",
          "Business Trust": "a business trust"}


def place(c):
    st = STATES.get(c["state"], c["state"])
    return f'{c["city"]}, {st}' if c.get("city") else st


def summary(c):
    if c["source"] == "hn":
        s = f'{c["name"]} was announced in a {c["kind"]} post on Hacker News that names {place(c)}.'
        if c.get("tagline"):
            s += f' {c["tagline"]}.'
        return s
    ent = ENTITY.get(c.get("entity_type"), "a company")
    s = f'{c["name"]} is {ent} in {c["industry"]} with a business address in {c["city"]}, {c["state"]}.'
    if c.get("year", "").isdigit():
        s += f' Formed in {c["year"]}.'
    elif c.get("year"):
        s += " Not yet formed at filing."
    if c.get("jurisdiction"):
        s += f' Incorporated in {c["jurisdiction"]}.'
    m = money(c.get("amount"))
    s += f" Form D offering of {m}." if m else " Form D offering amount listed as indefinite."
    return s + " Contact details are copied from the public SEC filing."


class Site:
    def __init__(self):
        self.files = 0
        self.urls = []
        self.run = now_et()
        days = load_all_days()
        cutoff = date.fromordinal(self.run.date().toordinal() - RETENTION_DAYS).isoformat()
        self.days = {d: e for d, e in days.items() if d >= cutoff and e}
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
        self.by_state = {}
        for c in self.companies:
            self.by_state.setdefault(c["state"], []).append(c)
            c["phone"] = fmt_phone(c.get("phone", ""))
        self.featured = load_json(os.path.join(DATA, "featured.json"), {})
        self.ads = load_json(os.path.join(DATA, "ads.json"), {})

    # ---------- layout ----------
    def page(self, path, title, body, desc=None):
        desc = desc or ("A daily directory of young US startups that just raised money or launched, from SEC Form D filings and US launch "
                        "posts on Hacker News, with public business contacts and a link to each original record.")
        full_title = title if "LaunchedToday" in title else f"{title} · LaunchedToday USA"
        html = f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{h(full_title)}</title><meta name="description" content="{h(desc)}"><link rel="canonical" href="{SITE_URL}{path}">
<meta property="og:title" content="{h(full_title)}"><meta property="og:description" content="{h(desc)}"><meta property="og:site_name" content="LaunchedToday USA"><meta property="og:type" content="website"><meta name="twitter:card" content="summary">
<link rel="icon" href="/icon.svg" type="image/svg+xml"><link rel="stylesheet" href="/assets/site.css"></head><body>
<header class="site"><div class="wrap"><div class="top"><div><p class="kicker">US public record</p><a href="/" class="logo">LaunchedToday <span>USA</span></a></div>
<p class="tagline">Young US startups that just raised money or launched.</p></div>
<div class="navrow"><nav aria-label="Primary"><a href="/">Today</a><a href="/archive/">Archive</a><a href="/browse/">Browse</a><a href="/states/">States</a><a href="/about/">About</a><a href="/advertise/" class="ad">Advertise</a></nav>
<form class="search" role="search" action="/search/" method="get"><input type="search" name="q" placeholder="Search companies, cities, officers" aria-label="Search companies"><button type="submit">Search</button></form></div></div></header>
<main id="content"><div class="wrap">{body}</div></main>
<footer><div class="wrap fgrid"><div><p class="h">LaunchedToday USA</p><p>A side project by {OWNER} of {BRAND}. Public filings and launch posts only. Not an offer of securities and not investment advice.</p></div>
<div><p class="h">Directory</p><ul><li><a href="/archive/">Archive by date</a></li><li><a href="/states/">Filter by state</a></li><li><a href="/industries/">Filter by industry</a></li><li><a href="/export/">CSV export</a></li><li><a href="/about/">Sources and method</a></li><li><a href="/privacy/">Privacy</a></li></ul></div>
<div><p class="h">For the owner</p><ul><li><a href="/subscribe/">Daily email list</a></li><li><a href="/advertise/">Advertise or sponsor</a></li><li><a href="mailto:{CONTACT_EMAIL}">{CONTACT_EMAIL}</a></li></ul>
<p class="small">{len(self.companies)} companies in this build · data run {self.run.strftime("%b %-d, %Y")}. SEC requests use the contact above and stay under 10 per second.</p></div></div></footer>
</body></html>"""
        self.write(path, html)

    def write(self, path, content):
        rel = path.strip("/")
        fp = os.path.join(OUT, rel, "index.html") if not rel.endswith((".html", ".xml", ".txt", ".json", ".csv", ".svg")) else os.path.join(OUT, rel)
        os.makedirs(os.path.dirname(fp), exist_ok=True)
        with open(fp, "w", encoding="utf-8") as f:
            f.write(content)
        self.files += 1
        if fp.endswith("index.html"):
            self.urls.append(path)

    # ---------- fragments ----------
    def item(self, c, show_date=False):
        src = "SEC Form D" if c["source"] == "formd" else c.get("kind", "Hacker News")
        bits = []
        if show_date:
            bits.append(("Filed " if c["source"] == "formd" else "Posted ") + fmt_date(c["date"], False))
        if c.get("phone"):
            bits.append(h(c["phone"]))
        if c.get("year", "").isdigit():
            yr = f' · Formed in {c["year"]}'
        else:
            yr = ""
        return (f'<li><h3><a href="/company/{c["slug"]}/">{h(c["name"])}</a><span class="badge">{h(src)}</span></h3>'
                f'<p class="meta">{h(place(c))} · {h(c["industry"])}{yr}</p><p>{h(summary(c))}</p>'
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
        place = (ads.get("carbon_placement") or "").strip()
        if serve and place:
            src = h(f"https://cdn.carbonads.com/carbon.js?serve={serve}&placement={place}")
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
            groups.setdefault(c["industry"], []).append(c)
        out = []
        for ind in sorted(groups, key=lambda k: (-len(groups[k]), k)):
            out.append(f'<section><h2 class="ind">{h(ind)}</h2><ul class="list">'
                       + "".join(self.item(c) for c in sorted(groups[ind], key=lambda c: c["name"].lower())) + "</ul></section>")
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
        self.archive()
        for c in self.companies:
            self.company(c)
        self.states()
        self.industries()
        self.static_pages()
        self.search_and_browse()
        self.sitemap()
        self.copy_root_static()
        print(f"Built {len(self.companies)} companies across {len(self.days)} days; {self.files} files written to _site/")

    def home(self):
        if not self.days:
            self.page("/", "LaunchedToday USA · young startups that just raised money or launched", "<h1>No data yet</h1>")
            return
        formd_days = [d for d, e in self.days.items() if any(c["source"] == "formd" for c in e)]
        latest = max(formd_days or self.days)
        e = list(self.days[latest])
        # fold in launch posts from later days (weekends) so they are not hidden
        for d in self.days:
            if d > latest:
                e += self.days[d]
        nd = sum(1 for c in e if c["source"] == "formd")
        today = self.run.date().isoformat()
        note = ""
        if latest != today:
            note = (f'<p class="small">The SEC has not published a Form D index for today yet. This page shows {fmt_date(latest)}, '
                    'the newest day already in the public record. The daily job checks again the next morning.</p>')
        body = (f'<p class="kicker">Latest published day</p><h1>{fmt_date(latest)}</h1>'
                f'<p class="lead">{len(e)} young US {"startup" if len(e) == 1 else "startups"} with a public filing or a US launch post. '
                f'{nd} filed a Form D.</p>{note}{self.featured_block()}'
                f'<div class="grid"><div>{self.grouped(e)}</div><div>{self.ad_slot("home")}'
                f'<div class="card" style="margin-top:1rem"><strong>Get the daily list</strong><p class="small">A short weekday email of startups that just filed or launched.</p>'
                f'<a class="btn" href="/subscribe/">Sign up free</a></div></div></div>')
        self.page("/", "LaunchedToday USA · young startups that just raised money or launched", body)

    def archive(self):
        rows = "".join(f'<li><a href="/archive/{d}/">{fmt_date(d)}</a> <span class="small">{len(self.days[d])} companies</span></li>'
                       for d in sorted(self.days, reverse=True))
        self.page("/archive/", "Archive", f'<h1>Archive</h1><p class="lead">{len(self.companies)} companies across {len(self.days)} days. '
                  f'Each date is the filing day or the day of the public announcement.</p><ul class="list">{rows}</ul>')
        for d, e in self.days.items():
            self.page(f"/archive/{d}/", f"Young startups, {fmt_date(d, False)}",
                      f'<p class="crumbs"><a href="/archive/">Archive</a></p><h1>{fmt_date(d)}</h1>'
                      f'<p class="lead">{len(e)} companies.</p>{self.grouped(e)}')

    def company(self, c):
        st = STATES.get(c["state"], c["state"])
        src = "from SEC Form D" if c["source"] == "formd" else f'from the {c.get("kind", "Hacker News")} post'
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
        facts = [("Legal name", c["name"]), ("Date", fmt_date(c["date"]))]
        if c["source"] == "formd":
            facts += [("Formed", f'Formed in {c["year"]}.' if c.get("year", "").isdigit() else c.get("year", "")),
                      ("Entity", c.get("entity_type", "")), ("Incorporated", c.get("jurisdiction", "")),
                      ("Industry", c["industry"]), ("Offering", money(c.get("amount")) or "Indefinite"),
                      ("Securities", ", ".join(c.get("securities", []))), ("Exemption", ", ".join(c.get("exemptions", []))),
                      ("Revenue range", c.get("revenue", "")),
                      ("First sale", fmt_date(c["first_sale"], False) if c.get("first_sale") else "Yet to occur"),
                      ("CIK", c.get("cik", ""))]
            link = f'<a class="btn outline" href="{h(c["url"])}" rel="nofollow noopener">View SEC Form D</a>'
        else:
            facts += [("Source", c.get("kind", "")), ("Place named", place(c))]
            link = f'<a class="btn outline" href="{h(c["url"])}" rel="nofollow noopener">View the post on Hacker News</a>'
        dl = "".join(f"<dt>{h(k)}</dt><dd>{h(v)}</dd>" for k, v in facts if v)
        related = self.by_state.get(c["state"], [])
        related = [x for x in related if x is not c][:4]
        rel = "".join(f'<li><a href="/company/{x["slug"]}/">{h(x["name"])}</a> <span class="small">{h(place(x))} · {h(x["industry"])}</span></li>' for x in related)
        body = (f'<p class="crumbs"><a href="/">Today</a> / <a href="/state/{c["state"].lower()}/">{h(st)}</a> / <a href="/archive/{c["date"]}/">{fmt_date(c["date"], False)}</a></p>'
                f'<h1>{h(c["name"])}</h1><p class="meta">{h(place(c))} · {h(c["industry"])}</p><p class="lead">{h(summary(c))}</p>'
                f'<div class="grid"><div><section class="card"><h2 style="margin-top:0">Public business contact</h2><p class="small">Copied from the source named on each line. Nothing here is guessed.</p>'
                f'<dl class="facts">{"".join(contact)}</dl></section>{officers}'
                f'<section style="margin-top:2rem"><h2>From the public record</h2><dl class="facts">{dl}</dl><p style="margin-top:1rem">{link}</p></section></div>'
                f'<div>{"<h2>Also in this directory</h2><ul class=list>" + rel + "</ul>" if rel else ""}{self.ad_slot("company")}'
                f'<p><a href="/industry/{slugify(c["industry"])}/">More in {h(c["industry"])}</a></p></div></div>')
        self.page(f'/company/{c["slug"]}/', f'{c["name"]} · {place(c)}', body, desc=summary(c)[:300])

    def states(self):
        by = {}
        for c in self.companies:
            by.setdefault(c["state"], []).append(c)
        rows = "".join(f'<li><a href="/state/{s.lower()}/">{h(STATES.get(s, s))}</a> <span class="small">{len(v)}</span></li>'
                       for s, v in sorted(by.items(), key=lambda kv: (-len(kv[1]), STATES.get(kv[0], kv[0]))))
        self.page("/states/", "States", f'<h1>States</h1><p class="lead">Business address state, as written on the filing or identified in the launch post.</p><ul class="cols">{rows}</ul>')
        for s, v in by.items():
            n = STATES.get(s, s)
            self.page(f"/state/{s.lower()}/", f"Young startups in {n}",
                      f'<p class="crumbs"><a href="/states/">All states</a></p><h1>{h(n)}</h1><p class="lead">{len(v)} young startups with a business address in {h(n)}.</p>'
                      f'<ul class="list">{"".join(self.item(c, True) for c in v)}</ul>')

    def industries(self):
        by = {}
        for c in self.companies:
            by.setdefault(c["industry"], []).append(c)
        rows = "".join(f'<li><a href="/industry/{slugify(i)}/">{h(i)}</a> <span class="small">{len(v)}</span></li>'
                       for i, v in sorted(by.items(), key=lambda kv: (-len(kv[1]), kv[0])))
        self.page("/industries/", "Industries", f'<h1>Industries</h1><p class="lead">Industry group as stated on the Form D.</p><ul class="cols">{rows}</ul>')
        for i, v in by.items():
            self.page(f"/industry/{slugify(i)}/", f"Young startups in {i}",
                      f'<p class="crumbs"><a href="/industries/">All industries</a></p><h1>{h(i)}</h1><p class="lead">{len(v)} young startups.</p>'
                      f'<ul class="list">{"".join(self.item(c, True) for c in v)}</ul>')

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
<p class="lead">LaunchedToday USA is a daily directory of young US startups that just raised money or launched. {OWNER} of {BRAND} runs it as a side project. The pages are built from public records, and every listing links back to the record it came from. A scheduled job refreshes the site every morning.</p>
<h2>What you'll find here</h2>
<p>Most listings are young US companies, formed within the last five years or not yet formed, that just filed an SEC Form D notice saying they are raising money. The rest are US startups announcing a product launch on Hacker News, in a Show HN or Launch HN post.</p>
<p>This is not a list of every newly registered company. States do not publish new business registrations in one free daily feed.</p>
<p>A Form D means a company is raising money. It does not say the raise closed, or how much was actually raised, beyond what the filing states.</p>
<h2>What gets included</h2><p>A Form D issuer is included when the filing is a new Form D, the business address is in a US state or the District of Columbia, and the issuer was formed within five years of the filing or is not yet formed. Pooled investment funds, REITs, names that are a fund or SPV, business-combination filings, mineral-rights programs, and tenant-in-common syndications are left out. Those are offerings, not operating companies.</p>
<p>Hacker News Show HN and Launch HN posts are included when the post names a product and the text identifies a US place. A foreign place name keeps the post out, even if a US city is also mentioned.</p>
<h2>Contact details</h2><p>Phone numbers and business addresses are copied from the issuer block of Form D. Officer and director names are copied from the related-person list, with the role the filing states. Their street addresses are not published here, because those lines are often a home. Email addresses are included only when a generic company inbox, such as hello@ or info@, is written in the Hacker News post. The site does not guess an email from a person's name.</p>
<h2>What a filing date means</h2><p>Form D is a notice that a company is raising money, not a birth announcement. The date on the listing is the day the filing became public, or the day of the launch post. The SEC daily index is published after the US business day, so a Tuesday filing usually appears here on Wednesday morning.</p>
<h2>Fair access</h2><p>EDGAR is a public-domain record of the US government. Automated reads send the user agent LaunchedTodayUSA {CONTACT_EMAIL} and stay at or below 4 requests per second, under the SEC limit of 10. Hacker News is read through the public Algolia search API at hn.algolia.com/api.</p>""")
        self.page("/advertise/", "Advertise or sponsor this site", f"""<h1>Advertise or sponsor this site</h1>
<p class="lead">LaunchedToday USA is a daily directory of young US startups that just raised money or launched. If you want to reach founders and the people who work with them, email {OWNER} at {CONTACT_EMAIL}. There is no checkout on the site. He will quote a rate.</p>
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
<p>The site is a public directory of young US startups, built from SEC Form D filings and US launch posts on Hacker News. Listings repeat facts from those public records.</p>
<h2>What we collect</h2>
<p>You can read the directory without creating an account. We do not run a first-party analytics tool, and we do not set advertising cookies of our own.</p>
<p>If you submit the email signup form, FormSubmit collects the address you type and sends it to {CONTACT_EMAIL} so we can send the daily list. Do not use the form if you do not want that.</p>
<p>The site is hosted on Cloudflare Pages. Like most hosts, Cloudflare may process the IP address, browser, and time of each request in order to serve pages, keep the site up, and block abuse. We do not get a personal profile of you from that, and we have not turned on a separate analytics product.</p>
<h2>Public records</h2>
<p>Company names, business addresses, phone numbers, and officer names on the listings come from public SEC filings or from a public Hacker News post. We copy them. We do not sell a contact list from this site.</p>
<h2>Ads and sponsorships</h2>
<p>The site does not currently show third-party advertising network ads. Paid featured listings and sponsorships, if any, are sold by email and are labeled. Empty ad slots are left blank until a listing or a network ID is set.</p>
<p>If third-party ads are added later, this policy will be updated before they go live, and the following will apply.</p>
<p>Third party vendors, including Google, use cookies to serve ads based on a user's prior visits to this website or other websites. Google's use of advertising cookies enables it and its partners to serve ads to users based on their visit to this site and/or other sites on the Internet. Users may opt out of personalized advertising by visiting <a href="https://adssettings.google.com">Google Ads Settings</a>, or by visiting <a href="https://www.aboutads.info">aboutads.info</a>.</p>
<p>If other ad vendors serve ads here, their names and opt-out links will be added to this page.</p>
<h2>Children</h2>
<p>This site is not directed at children under 13, and we do not knowingly collect personal information from them.</p>
<h2>Changes</h2>
<p>If this policy changes, the new text will be posted on this page. Last revised November 30, 2026.</p>
<h2>Contact</h2>
<p>Email {OWNER} at <a href="mailto:{CONTACT_EMAIL}">{CONTACT_EMAIL}</a>.</p>""")
        self.ads_txt()
        self.page("/subscribe/", "Daily list", f'<h1>Get the daily list by email</h1><p class="lead">A short weekday note of the companies that filed or announced. Free while the list is getting started.</p>{self.signup_form("subscribe-page")}')
        self.page("/subscribe/thanks/", "Thanks", '<h1>Thanks</h1><p class="lead">Your address was sent. You will get the daily list once it starts.</p><p><a class="btn" href="/">Back to today</a></p>')
        prev = self.companies[:5]
        rows = "".join(f'<tr><td>{h(c["name"])}</td><td>{fmt_date(c["date"], False)}</td><td>{h(place(c))}</td><td>{h(c["industry"])}</td><td>{h(c.get("phone", ""))}</td></tr>' for c in prev)
        self.page("/export/", "CSV export", f'<p class="kicker">Future premium feature</p><h1>CSV export</h1><p class="lead">A spreadsheet of the directory is planned as a paid download for recruiters and business development teams. The download is not switched on. The rows below are a preview of public facts already on the site.</p>'
                  f'<div style="overflow-x:auto"><table cellpadding="6"><tr><th align=left>Company</th><th align=left>Date</th><th align=left>Place</th><th align=left>Industry</th><th align=left>Phone</th></tr>{rows}</table></div>'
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
                '<title>Not found · LaunchedToday USA</title><link rel="stylesheet" href="/assets/site.css"></head><body><main><div class="wrap">'
                '<h1>Page not found</h1><p class="lead">Older listings roll off after a year.</p><p><a class="btn" href="/">Go to today</a></p></div></main></body></html>')

    def search_and_browse(self):
        idx = [{"n": c["name"], "s": c["slug"], "c": c.get("city", ""), "st": c["state"], "i": c["industry"], "d": c["date"],
                "o": " ".join(o["name"] for o in c.get("officers", []))} for c in self.companies]
        self.write("/search-index.json", json.dumps(idx, separators=(",", ":")))
        js = """<script>
(async()=>{const r=await fetch('/search-index.json');const all=await r.json();
const q=document.getElementById('q'),st=document.getElementById('st'),ind=document.getElementById('ind'),out=document.getElementById('out');
if(st){[...new Set(all.map(x=>x.st))].sort().forEach(v=>st.add(new Option(v,v)));[...new Set(all.map(x=>x.i))].sort().forEach(v=>ind.add(new Option(v,v)));}
const p=new URLSearchParams(location.search);if(p.get('q'))q.value=p.get('q');
const esc=s=>s.replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
function run(){const t=q.value.trim().toLowerCase();const S=st?st.value:'',I=ind?ind.value:'';
const res=all.filter(x=>(!t||(x.n+' '+x.c+' '+x.o+' '+x.i).toLowerCase().includes(t))&&(!S||x.st===S)&&(!I||x.i===I)).slice(0,300);
out.innerHTML='<p class="small">'+res.length+(res.length===300?'+':'')+' results</p><ul class="list">'+res.map(x=>'<li style="padding:.75rem 0"><a href="/company/'+x.s+'/"><strong>'+esc(x.n)+'</strong></a> <span class="small">'+esc(x.c)+(x.c?', ':'')+x.st+' · '+esc(x.i)+' · '+x.d+'</span></li>').join('')+'</ul>';}
[q,st,ind].forEach(e=>e&&e.addEventListener('input',run));run();})();
</script>"""
        self.page("/search/", "Search", '<h1>Search</h1><p><input type="search" id="q" placeholder="Company, city, or officer name"></p><div id="out" class="small">Loading…</div>' + js)
        self.page("/browse/", "Browse", '<h1>Browse</h1><p class="lead">Filter the directory by state, industry, or a name. State and industry also have their own pages.</p>'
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
        # IndexNow key file named <key>.txt if data/indexnow.key exists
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
