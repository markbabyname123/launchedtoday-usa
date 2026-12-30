"""Build the static site into _site/ from data/days/*.json. Standard library only."""
import hashlib
import json
import os
import re
import shutil
import sys
from datetime import date
from html import escape as h, unescape
from urllib.parse import urlparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import (CONTACT_EMAIL, FORMSUBMIT_ID, DATA, ROOT, SITE_URL, STATES, apply_street_suppressions, load_all_days, load_json,  # noqa: E402
                    now_et, slugify)
from registry_pages import add_registry_pages
from gvc_pages import add_gvc_pages
from freedata import add_freedata_pages, company_links_html, funding_menu, footer_funding_links, funding_row, prepare_freedata, section_counts
import hiring  # noqa: E402

OUT = os.path.join(ROOT, "_site")
RETENTION_DAYS = int(os.environ.get("RETENTION_DAYS", "365"))
LAUNCH_RETENTION_DAYS = int(os.environ.get("LAUNCH_RETENTION_DAYS", "120"))
MAX_COMPANY_PAGES = int(os.environ.get("MAX_COMPANY_PAGES", "15000"))  # Pages free plan: 20,000 files
STATE_INDEX_MIN = int(os.environ.get("STATE_INDEX_MIN", "5"))  # state pages with fewer listings stay noindex and out of the sitemap
SITEMAP_MAX_URLS = 45000
NOINDEX_PATHS = {"/subscribe/thanks/", "/export/", "/search/", "/app/", "/login/", "/register/", "/reset/", "/verify/"}
TOPIC_HUBS = {
    "healthcare": ("/healthcare-startups/", "Healthcare", "Healthcare, Biotech and Health Tech Startups"),
    "fintech": ("/fintech-startups/", "Fintech", "Fintech and Financial Services Startups"),
    "ai": ("/ai-startups/", "AI", "New AI Startups and Companies"),
}
OWNER = "Daniel Vahab"
BRAND = "DRV Staffing"
JOBS_BOARD_URL = "https://startupjobsusa.com"  # USA-only job board; verified live
# Job hubs on Startup Jobs USA (sister site). Links only; no jobs are stored in this repo or in D1.
SJ_HUBS = [
    ("/alerts", "Free startup job alerts by email"),
    ("/locations/remote", "Remote startup jobs (USA)"),
    ("/locations", "Startup jobs by US city and state"),
    ("/locations/california", "Startup jobs in California"),
    ("/locations/new-york", "Startup jobs in New York"),
    ("/locations/texas", "Startup jobs in Texas"),
    ("/locations/new-york-city", "Startup jobs in New York City"),
    ("/locations/san-francisco", "Startup jobs in San Francisco"),
    ("/locations/austin", "Startup jobs in Austin"),
    ("/roles/engineering", "Startup engineering jobs"),
    ("/roles/sales", "Startup sales jobs"),
    ("/roles/marketing", "Startup marketing jobs"),
    ("/roles/product", "Startup product jobs"),
    ("/roles/operations", "Startup operations jobs"),
    ("/roles/legal", "Startup legal and compliance jobs"),
    ("/guides/startup-internships", "Startup internships"),
    ("/guides/startup-jobs-with-no-experience", "Entry-level startup jobs"),
]
SJ_CACHE = os.path.join(DATA, "startboard-companies.json")


def norm_co(name):
    n = unescape(str(name or "")).lower()
    n = re.sub(r"[^a-z0-9& ]+", " ", n)
    n = re.sub(r"\b(inc|llc|ltd|corp|corporation|co|company|technologies|technology|labs|hq|the)\b", " ", n)
    return re.sub(r"\s+", " ", n).strip()


def load_startboard_companies():
    """Employers with open jobs on Startup Jobs USA, keyed by normalized name. Cached so a
    failed fetch never breaks the build. Read from the public /companies page once a day."""
    import urllib.request
    cos = None
    try:
        req = urllib.request.Request(JOBS_BOARD_URL + "/companies.json", headers={"User-Agent": f"LaunchedTodayUSA build ({CONTACT_EMAIL})"})
        data = json.loads(urllib.request.urlopen(req, timeout=20).read(4_000_000).decode("utf-8", "replace"))
        cos = {}
        for row in data.get("companies") or []:
            key = norm_co(row.get("name"))
            if int(row.get("open") or 0) > 0 and len(key) >= 4 and key not in cos:
                cos[key] = {"slug": row["slug"], "name": row["name"], "open": int(row["open"])}
        if len(cos) < 50:
            cos = None
    except Exception as e:
        print("Startboard companies.json skipped:", e)
    if cos is not None:
        with open(SJ_CACHE, "w", encoding="utf-8") as f:
            json.dump(cos, f, separators=(",", ":"), sort_keys=True)
        return cos
    try:
        req = urllib.request.Request(JOBS_BOARD_URL + "/companies", headers={"User-Agent": f"LaunchedTodayUSA build ({CONTACT_EMAIL})"})
        html = urllib.request.urlopen(req, timeout=20).read(4_000_000).decode("utf-8", "replace")
        cos = {}
        for slug, name, n in re.findall(r'href="/companies/([^"]+)"><h3>([^<]+?)(?: jobs)?</h3><div class="meta">(\d+) open', html):
            if int(n) <= 0:
                continue
            key = norm_co(name)
            if len(key) >= 4 and key not in cos:
                cos[key] = {"slug": slug, "name": unescape(name), "open": int(n)}
        if len(cos) >= 50:
            with open(SJ_CACHE, "w", encoding="utf-8") as f:
                json.dump(cos, f, separators=(",", ":"), sort_keys=True)
        else:
            cos = None
    except Exception as e:  # never fail the build on the sister site
        print("Startboard companies fetch skipped:", e)
    if cos is None:
        cos = load_json(SJ_CACHE, {})
    return cos


SJ_HUBS_CACHE = os.path.join(DATA, "startboard-hubs.json")


def load_startboard_hubs():
    """Indexable Startup Jobs USA hub paths (from its core sitemap), cached so a failed fetch never breaks the build."""
    import urllib.request
    try:
        req = urllib.request.Request(JOBS_BOARD_URL + "/sitemap-core.xml", headers={"User-Agent": f"LaunchedTodayUSA build ({CONTACT_EMAIL})"})
        xml = urllib.request.urlopen(req, timeout=20).read(4_000_000).decode("utf-8", "replace")
        paths = sorted({p for p in re.findall(r"<loc>https://startupjobsusa\.com(/[^<]*)</loc>", xml)})
        if len(paths) >= 20:
            with open(SJ_HUBS_CACHE, "w", encoding="utf-8") as f:
                json.dump(paths, f)
            return set(paths)
    except Exception as e:
        print("Startboard hubs fetch skipped:", e)
    return set(load_json(SJ_HUBS_CACHE, []))


SJ_TOPIC_JOBS = {
    "ai": ("/industries/ai-startups-hiring-engineers", "AI startups hiring engineers"),
    "fintech": ("/industries/remote-fintech-startup-jobs", "Remote fintech startup jobs"),
}


TOP_SIGNUP = (
    '<form class="top-signup" method="post" action="/api/auth/register-email" data-source="top">'
    '<label class="sr" for="top-email">Email</label>'
    '<input id="top-email" name="email" type="email" required autocomplete="email" placeholder="Your email address" inputmode="email">'
    '<button type="submit" class="btn">Get the daily list free</button>'
    '<p class="top-note">Free. Unsubscribe anytime. By continuing you agree to the <a href="/terms/">Terms</a> and <a href="/privacy/">Privacy Policy</a>.</p>'
    '<p class="hero-err" role="alert"></p></form>'
)


def sj_hub_links(paths=None):
    rows = [x for x in SJ_HUBS if paths is None or x[0] in paths]
    return "".join(f'<li><a href="{JOBS_BOARD_URL}{p}">{h(label)}</a></li>' for p, label in rows)
GA_MEASUREMENT_ID = "G-YFFJQ7Y29Z"
CSS_VERSION = "20261227-02"
HUB_LASTMOD = "2026-12-06"  # date the /investors/ hub went live; keeps sitemap lastmod fresh for /investors/ and /funders/

GA_TAG = (
    f'<script async src="https://www.googletagmanager.com/gtag/js?id={GA_MEASUREMENT_ID}"></script>'
    f"<script>window.dataLayer=window.dataLayer||[];function gtag(){{dataLayer.push(arguments);}}gtag('js',new Date());gtag('config','{GA_MEASUREMENT_ID}');</script>"
    '<script src="/assets/funnel.js" defer></script>'
    '<script src="/assets/amplitude.js" defer></script>'
)

CSS = """
.dfilter{display:flex;flex-wrap:wrap;gap:.6rem 1rem;align-items:flex-end;margin:1rem 0 .5rem;padding:.75rem;border:1px solid #e4ddd0;border-radius:.6rem;background:#fbf8f2}.dfilter label{display:flex;flex-direction:column;font-size:.85rem;gap:.2rem}.dfilter input,.dfilter select{min-width:10rem;padding:.35rem .45rem}.dsum{flex-basis:100%;margin:.2rem 0 0;font-size:.95rem}.dtable-wrap{overflow-x:auto;max-width:100%}.dtable{border-collapse:collapse;width:100%;font-size:.9rem}.dtable th,.dtable td{padding:.4rem .5rem;border-bottom:1px solid #eee6d8;text-align:left;vertical-align:top}.dtable .num{text-align:right;white-space:nowrap}.dtable tr[hidden]{display:none}
@font-face{font-family:"Source Sans 3";font-weight:400 700;font-display:swap;src:url(/assets/fonts/source-sans-3-latin.woff2) format("woff2")}
@font-face{font-family:Fraunces;font-weight:500 700;font-display:swap;src:url(/assets/fonts/fraunces-latin.woff2) format("woff2")}
:root{--bg:#f5f2ea;--fg:#251e15;--card:#fdfcf7;--primary:#204938;--pfg:#f7f5ee;--muted:#5c5449;--mutedbg:#eeebe2;--accent:#f9e3d5;--afg:#4c2817;--border:#d6d1c3}
*{box-sizing:border-box}html{-webkit-font-smoothing:antialiased;overflow-x:hidden;overflow-x:clip;max-width:100%;width:100%}
body{margin:0;background:var(--bg);color:var(--fg);font-family:"Source Sans 3",system-ui,sans-serif;line-height:1.5;display:flex;flex-direction:column;min-height:100vh;overflow-x:hidden;overflow-x:clip;max-width:100%;width:100%}
a{color:inherit}a:hover{color:var(--primary)}
.wrap{max-width:72rem;margin:0 auto;padding:0 1.5rem;width:100%}
.serif,h1,h2,h3{font-family:Fraunces,Georgia,serif;font-weight:500;letter-spacing:-.01em}
header.site{border-bottom:2px solid var(--fg)}
.top{display:flex;flex-wrap:wrap;justify-content:space-between;align-items:flex-end;gap:.75rem;border-bottom:1px solid var(--fg);padding:1rem 0 .75rem}
.kicker{font-size:.75rem;font-weight:600;letter-spacing:.18em;text-transform:uppercase;color:var(--primary);margin:0}
.logo{font-family:Fraunces,Georgia,serif;font-size:2.25rem;text-decoration:none}.logo span{color:var(--primary)}
.taglines{max-width:22rem}.tagline{max-width:22rem;font-size:.875rem;color:var(--muted);margin:0}
.tagline + .tagline{margin-top:.35rem}.tagline a{color:var(--primary);text-decoration:underline;text-underline-offset:.12em}
.top-signup{display:flex;flex-wrap:wrap;align-items:center;gap:.4rem .6rem;margin:.1rem 0 .4rem;max-width:42rem}.top-signup .sr{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0,0,0,0)}
.top-signup input[type=email]{flex:1 1 14rem;height:3rem;border:2px solid var(--fg);border-radius:.6rem;padding:0 1rem;font:inherit;font-size:1.05rem;background:var(--card);color:var(--fg);min-width:0}
.top-signup button.btn{height:3rem;padding:0 1.3rem;font-size:1.05rem;font-weight:700;border-radius:.6rem;background:var(--primary);color:var(--pfg);border:1.5px solid var(--primary);cursor:pointer;margin:0;white-space:nowrap}
.top-signup .top-note{flex:1 1 100%;margin:0;font-size:.78rem;color:var(--muted,#555)}.top-signup .hero-err{flex:1 1 100%;margin:0;min-height:0;font-size:.85rem;color:#8a1c1c}.top-signup .hero-err:empty{display:none}
@media(max-width:720px){.top-signup{flex-direction:column;align-items:stretch;margin:.1rem 0 .6rem}.top-signup input[type=email]{flex:0 0 auto;width:100%;height:2.9rem}.top-signup button.btn{width:100%;height:2.9rem}}
.fmenu{position:relative;display:flex;flex:0 1 auto;margin:0}.fmenu summary{font-weight:700;font-size:.95rem;cursor:pointer;list-style:none;min-height:2.5rem;padding:.5rem 1rem;border:1.5px solid var(--fg);border-radius:.5rem;background:var(--fg);color:var(--bg);display:inline-flex;align-items:center;justify-content:center;white-space:nowrap}.fmenu summary::-webkit-details-marker{display:none}.fmenu summary:after{content:" \\25BE"}.fmenu[open] summary:after{content:" \\25B4"}
.fmenu-list{position:absolute;z-index:30;left:0;top:calc(100% + .3rem);min-width:13rem;background:var(--bg);border:1.5px solid var(--fg);border-radius:.5rem;padding:.35rem;box-shadow:0 6px 20px rgba(0,0,0,.18);display:flex;flex-direction:column}
.fmenu-list a{padding:.55rem .7rem;margin:0;border-radius:.35rem;font-size:.95rem}.fmenu-list a:hover,.fmenu-list a:focus{background:var(--fg);color:var(--bg)}
.fund-btns{display:grid;gap:.75rem;grid-template-columns:repeat(auto-fit,minmax(13rem,1fr));margin-top:.75rem}
.fbtn{display:flex;flex-direction:column;gap:.2rem;padding:.9rem 1rem;border:2px solid var(--fg);border-radius:.6rem;background:var(--fg);color:var(--bg);text-decoration:none;min-height:3.25rem}.fbtn strong{font-size:1.05rem}.fbtn span{font-size:.82rem;opacity:.9}.fbtn:hover,.fbtn:focus{filter:brightness(1.12);color:var(--bg)}.fbtn:visited{color:var(--bg)}
@media(max-width:720px){.fmenu{display:block;flex:1 1 100%;width:100%}.fmenu summary{display:flex;min-height:2.75rem;padding:.45rem .7rem;line-height:1.2}.fmenu-list{position:static;box-shadow:none;margin-top:.75rem}.fbtn{min-height:3.5rem}}
.navrow{display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:.75rem 1rem;padding:.75rem 0 1rem;min-width:0;max-width:100%}
.nav-destinations{display:flex;flex-wrap:wrap;align-items:stretch;gap:.75rem;flex:1 1 100%;min-width:0;max-width:100%}
.nav-destinations a.btn{margin:0;min-height:2.5rem;height:auto;padding:.5rem 1rem;font-weight:700;font-size:.95rem;border-radius:.5rem;display:inline-flex;align-items:center;justify-content:center;white-space:nowrap;text-decoration:none;flex:0 1 auto}
.nav-destinations a.dest-launch,.nav-destinations a.dest-companies,.nav-destinations a.dest-merged,.nav-destinations a.dest-acquired,.nav-destinations a.dest-hiring,.nav-destinations a.dest-raise,.nav-destinations a.dest-established,.nav-destinations a.dest-invest{background:var(--fg);color:var(--bg);border:1.5px solid var(--fg)}
.nav-destinations a.dest-raise{margin-left:1.5rem}
.nav-destinations a.dest-invest{margin-left:1.5rem}
.nav-destinations a.dest-raise,.nav-destinations a.dest-invest{margin-left:0}
.nav-destinations a.btn:hover,.nav-destinations a.btn:focus,.nav-destinations a.btn:active{filter:brightness(1.08);color:var(--bg)}.nav-destinations a.btn:visited{color:var(--bg)}
.nav-destinations a.btn[aria-current="page"]{box-shadow:0 0 0 2px var(--bg),0 0 0 4px var(--fg)}
#content,#listings,#plans,#account,#established-startups{scroll-margin-top:1.25rem}
.navrow>nav{display:flex;flex-wrap:wrap;align-items:center;gap:.45rem .95rem;flex:1 1 100%;min-width:0;max-width:100%}
nav a{font-weight:600;font-size:.9rem;text-decoration:none;margin-right:0;white-space:nowrap;padding:.25rem .3rem;margin:.1rem -.3rem}nav a.ad{color:var(--afg)}
.nav-actions{display:flex;flex-wrap:wrap;align-items:center;gap:.85rem;margin-left:auto;padding-left:1.15rem;border-left:2px solid var(--fg)}
.nav-actions a.btn{margin:0;text-decoration:none;font-weight:600;font-size:.9rem;height:2.25rem;padding:0 1rem;border-radius:.5rem;display:inline-flex;align-items:center;white-space:nowrap;background:var(--primary);color:var(--pfg);border:1.5px solid var(--primary)}
.nav-actions a.btn:hover,.nav-actions a.btn:focus,.nav-actions a.btn:active{filter:brightness(1.08);color:var(--pfg)}.nav-actions a.btn:visited{color:var(--pfg)}
.nav-actions a.btn.outline{background:var(--bg);color:var(--fg);border:1.5px solid var(--fg)}
.nav-actions a.btn.outline:hover{filter:brightness(.97);color:var(--fg)}
@media(max-width:720px){
.nav-actions{border-left:0;padding-left:0;margin-left:0;width:100%;padding-top:.75rem;border-top:2px solid var(--fg);gap:.85rem}
.nav-actions a.btn{flex:1 1 calc(50% - .85rem);justify-content:center}
.nav-destinations{width:100%;gap:.75rem}
.nav-destinations a.btn{min-height:2.75rem;flex:1 1 calc(50% - .75rem);max-width:100%;margin-left:0;white-space:normal;line-height:1.2;padding:.45rem .7rem;text-align:center}
.nav-destinations a.dest-raise,.nav-destinations a.dest-invest{margin-left:0;margin-top:1.25rem}
.nav-destinations a.dest-raise,.nav-destinations a.dest-invest,.nav-destinations a.dest-launch,.nav-destinations a.dest-companies,.nav-destinations a.dest-merged,.nav-destinations a.dest-acquired,.nav-destinations a.dest-hiring{margin-top:0}
form.search{max-width:100%;min-width:0}
.logo{font-size:1.85rem}
h1{font-size:2rem}
}
img,svg,video,iframe,table,pre,code{max-width:100%;height:auto}
table{display:block;overflow-x:auto}
pre,code{overflow-x:auto;overflow-wrap:anywhere}
main{min-width:0;max-width:100%;overflow-wrap:anywhere}
header.site,.top,.navrow,.nav-actions,form.search,.grid,.card,.filters,.tabs,ul.list,ul.list>li,ul.list h3,footer,.fgrid,.hubs,.plans,.cols{min-width:0;max-width:100%}
form.search input{flex:1 1 0;min-width:0;width:auto;max-width:100%}
form.search button{flex:0 0 auto}
h1,h2,h3,p,li,td,dd{overflow-wrap:anywhere}
form.search{display:flex;gap:.5rem;width:100%;max-width:min(24rem,100%);min-width:0}
input[type=search],input[type=email],select{height:2.5rem;border:1px solid var(--border);border-radius:.5rem;padding:0 .6rem;background:var(--card);font:inherit;width:100%}
button,.btn{height:2.5rem;padding:0 1rem;border-radius:.5rem;border:0;background:var(--primary);color:var(--pfg);font:inherit;font-weight:600;cursor:pointer;text-decoration:none;display:inline-flex;align-items:center}
.btn.outline{background:var(--bg);color:var(--fg);border:1px solid var(--border)}
main{flex:1;padding:2rem 0}
h1{font-size:2.6rem;line-height:1.1;margin:.25rem 0}
.lead{font-size:1.1rem;color:var(--muted);max-width:42rem}.small{font-size:.875rem;color:var(--muted)}
.grid{display:grid;gap:2rem;margin-top:2rem}@media(min-width:1024px){.grid{grid-template-columns:minmax(0,1fr) 18rem}}
.card{background:var(--card);border-radius:.75rem;box-shadow:0 0 0 1px rgba(37,30,21,.1);padding:1rem}
h2.ind{color:var(--primary);font-size:1.25rem;margin:1.5rem 0 0}
ul.list{list-style:none;padding:0;margin:0}ul.list>li{padding:1.25rem 0;border-bottom:1px solid var(--border)}ul.list>li[hidden]{display:none}
ul.list h3{font-size:1.5rem;margin:0;line-height:1.2}ul.list h3 a{text-decoration:none}
.badge{display:inline-block;border:1px solid var(--border);border-radius:2rem;font-size:.75rem;font-weight:500;padding:.05rem .5rem;margin-left:.5rem;vertical-align:middle;font-family:"Source Sans 3",sans-serif}
.meta{color:var(--muted);font-size:.9rem;margin:.25rem 0}
dl.facts{display:grid;grid-template-columns:minmax(0,10rem) minmax(0,1fr);gap:.4rem 1rem;margin:0;max-width:100%}dl.facts dt{font-weight:600}dl.facts dd{margin:0}
.ad-slot{border:1px dashed var(--border);border-radius:.75rem;padding:1rem;font-size:.9rem}
.ad-slot .lbl{font-size:.7rem;font-weight:600;letter-spacing:.16em;text-transform:uppercase;color:var(--muted)}
.crumbs{font-size:.875rem;color:var(--muted)}
.cols{columns:2 14rem}.cols li{break-inside:avoid;padding:.2rem 0}
footer{border-top:2px solid var(--fg);padding:2rem 0;font-size:.9rem;margin-top:2rem}
.fgrid{display:grid;gap:1.5rem}@media(min-width:768px){.fgrid{grid-template-columns:2fr 1fr 1fr}}
footer ul{list-style:none;padding:0;margin:.5rem 0}footer p.h{font-weight:600;margin:0}
.hidden{display:none}

.tabs{display:flex;flex-wrap:wrap;gap:.5rem;margin:1.25rem 0 0;min-width:0;max-width:100%}
.tabs a{border:1px solid var(--border);border-radius:2rem;padding:.35rem .9rem;text-decoration:none;font-weight:600;background:var(--card)}
.tabs a:hover{border-color:var(--primary);color:var(--primary)}
.plans{display:grid;gap:1rem;margin-top:1.5rem;grid-template-columns:repeat(auto-fit,minmax(min(100%,16rem),1fr))}
.plan{background:var(--card);border:1px solid var(--border);border-radius:.75rem;padding:1.25rem}
.plan.feat{border:2px solid var(--primary)}
.plan .price{font-family:Fraunces,Georgia,serif;font-size:2rem;margin:.4rem 0}
.plan ul{padding-left:1.1rem;margin:.5rem 0 1rem}
.letter{display:inline-flex;min-width:2rem;height:2rem;align-items:center;justify-content:center;border:1px solid var(--border);border-radius:.4rem;text-decoration:none;margin:.15rem;padding:0 .35rem;font-weight:600}
.authbox{max-width:28rem}
.authbox label{display:block;font-weight:600;margin:0.8rem 0 0.25rem}
.msg{color:#8a1c1c;font-size:.9rem;min-height:1.2rem}

.badge.launch{background:var(--accent);border-color:transparent;color:var(--afg)}
.badge.raise{background:var(--mutedbg)}
.badge.usa{background:var(--primary);color:var(--pfg);border-color:transparent;margin-left:.35rem}
section.block{margin-top:2.5rem}
section.block>h2{margin-bottom:.35rem}
.more{margin-top:1rem}
.filters{display:grid;gap:.5rem;grid-template-columns:repeat(auto-fit,minmax(min(100%,10rem),1fr));margin:1.25rem 0 .5rem}
.hubs{display:grid;gap:1rem;grid-template-columns:repeat(auto-fit,minmax(min(100%,14rem),1fr));margin-top:1rem}
.links a{margin-right:.75rem}
@media(min-width:768px){footer .fgrid{grid-template-columns:2fr 1fr 1fr 1fr}}
.inv-cta{border:2px solid var(--primary);border-radius:.6rem;padding:.8rem 1rem;margin:1rem 0;max-width:60rem;background:var(--card)}.inv-cta p{margin:.3rem 0}
.inv-gate{border:1px solid var(--border);border-radius:.6rem;padding:.8rem 1rem;margin:1rem 0;background:var(--card)}
.inv-plan-grid{display:grid;gap:.8rem;grid-template-columns:repeat(auto-fit,minmax(min(100%,14rem),1fr))}.inv-plan{background:var(--card);border:1px solid var(--border);border-radius:.6rem;padding:.8rem 1rem;display:flex;flex-direction:column;gap:.4rem}.inv-plan h3{margin:0}.inv-plan .price{font-size:1.6rem;font-weight:700;margin:0}.inv-plan .price span{font-size:.9rem;font-weight:400;color:var(--muted)}.inv-plan ul{margin:0;padding-left:1.1rem;font-size:.9rem}.inv-plan-hi{border:2px solid var(--primary)}.inv-plan-soon{opacity:.75}
.inv-role{margin:0;font-weight:600;font-size:.9rem}.t-bg{background:#e6e1f5;border-color:#c3b9e3}.btn-lock{border-style:dashed;color:var(--muted)}
.inv-disc{background:var(--accent);color:var(--afg);border:1px solid var(--border);border-radius:.5rem;padding:.75rem 1rem;font-size:.9rem;max-width:60rem}
.inv-seg{display:flex;flex-wrap:wrap;gap:.4rem;align-items:center;margin:1rem 0 .75rem}
.chip,.btn-s,.btn-more{font:inherit;font-size:.85rem;border:1px solid var(--border);background:var(--card);color:var(--fg);border-radius:999px;padding:.3rem .75rem;cursor:pointer;text-decoration:none;display:inline-flex;align-items:center;min-height:2rem}
.btn-s{border-radius:.4rem}.btn-form{background:var(--primary);color:var(--pfg);border-color:var(--primary)}
.chip[aria-pressed=true]{background:var(--primary);color:var(--pfg);border-color:var(--primary)}
.chip:hover,.btn-s:hover{filter:brightness(.96)}.btn-more{border-radius:.5rem;padding:.6rem 1.5rem;background:var(--primary);color:var(--pfg);font-weight:600}
.inv-controls{display:grid;gap:.6rem;grid-template-columns:repeat(auto-fit,minmax(11rem,1fr));margin:.5rem 0}
.inv-f{display:flex;flex-direction:column;gap:.15rem;font-size:.8rem;color:var(--muted)}.inv-f select,.inv-f input{font:inherit;font-size:.95rem;padding:.45rem .5rem;border:1px solid var(--border);border-radius:.4rem;background:var(--card);color:var(--fg);min-height:2.4rem;width:100%}
.inv-q{grid-column:1/-1}.inv-fs{border:1px solid var(--border);border-radius:.5rem;margin:.6rem 0;padding:.4rem .7rem}.inv-fs legend{font-size:.8rem;color:var(--muted);padding:0 .3rem}
.chips{display:flex;flex-wrap:wrap;gap:.35rem}.inv-flags{display:flex;flex-wrap:wrap;gap:.4rem 1.1rem;margin:.6rem 0;font-size:.9rem}.chk{display:inline-flex;align-items:center;gap:.3rem;min-height:2rem}
.inv-bar{display:flex;gap:1rem;align-items:center;flex-wrap:wrap;margin:1rem 0 .5rem}
.inv-list{list-style:none;margin:0;padding:0;display:grid;gap:.8rem;grid-template-columns:repeat(auto-fill,minmax(min(100%,22rem),1fr))}
.inv-card{background:var(--card);border:1px solid var(--border);border-radius:.6rem;padding:.9rem 1rem;display:flex;flex-direction:column;gap:.45rem;min-width:0;overflow-wrap:anywhere}
.inv-h{display:flex;justify-content:space-between;gap:.5rem;align-items:flex-start}.inv-h h3{margin:0;font-size:1.05rem}.inv-meta,.inv-facts,.inv-src{margin:0}
.inv-tags{display:flex;flex-wrap:wrap;gap:.3rem}.tag{font-size:.72rem;border-radius:.3rem;padding:.12rem .45rem;background:var(--mutedbg);color:var(--fg);border:1px solid var(--border)}
.t-type{background:var(--primary);color:var(--pfg);border-color:var(--primary);white-space:nowrap}.t-stg{background:var(--accent);color:var(--afg)}.t-good{background:#dcefe3;border-color:#9bc7ae}.t-unk{color:var(--muted);font-style:italic}
.inv-btns{display:flex;flex-wrap:wrap;gap:.35rem}.inv-ev summary{cursor:pointer;font-size:.85rem;color:var(--primary)}.inv-ev p{margin:.3rem 0}
@media(max-width:600px){.inv-list{grid-template-columns:1fr}.btn-s,.chip{min-height:2.5rem}}
#x-investors,#linkedin-investors{margin:1.25rem 0 2.5rem;padding:1.5rem 0 2rem;border-top:2px solid var(--fg);border-bottom:2px solid var(--fg);max-width:60rem}
#x-investors h2,#linkedin-investors h2{margin:0 0 .5rem}
.xiv-url{font-size:.9rem;overflow-wrap:anywhere;word-break:break-all}
.xiv-jump{margin:.75rem 0 1.25rem}
.xiv-jump a.btn-more{font-size:1rem;min-height:2.75rem;padding:.7rem 1.35rem}
.xiv-back{margin-top:1.25rem;margin-bottom:0}
.hub-tabs{display:flex;flex-wrap:wrap;gap:.5rem;margin:.75rem 0 1rem}
.hub-tab{display:inline-flex;align-items:center;justify-content:center;min-height:2.75rem;padding:.55rem 1.2rem;border:2px solid var(--fg);border-radius:.5rem;background:var(--card);color:var(--fg);font-weight:700;text-decoration:none}
.hub-tab:hover{background:var(--mutedbg)}
.hub-tab[aria-selected="true"]{background:var(--primary);color:var(--pfg);border-color:var(--primary)}
.hub-panel[hidden]{display:none}
.hub-panel h2{margin:.25rem 0 .5rem}
@media(max-width:600px){.hub-tab{flex:1 1 100%}}
.hub-db{margin:.2rem 0 1rem;font-size:.95rem;max-width:60rem}

.hero-cta{display:flex;flex-wrap:wrap;align-items:center;gap:.55rem .65rem;margin:.7rem 0 1rem;max-width:38rem}
.hero-cta label.sr{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0,0,0,0)}
.hero-cta input[type=email]{flex:1 1 14rem;height:3.15rem;border:1.5px solid var(--fg);border-radius:.6rem;padding:0 1rem;font:inherit;font-size:1.05rem;background:var(--card);color:var(--fg);min-width:0}
.hero-cta button.hero-signup,.hero-cta a.btn.hero-signup{height:auto;min-height:3.15rem;padding:.7rem 1.35rem;font-size:1.15rem;font-weight:700;border-radius:.6rem;box-shadow:0 1px 0 rgba(37,30,21,.15);text-decoration:none;border:0;cursor:pointer}
.hero-note{flex:1 1 100%;margin:0;font-size:1rem;color:var(--muted);font-weight:600}
.hero-terms{flex:1 1 100%;margin:0;font-size:.85rem;color:var(--muted)}
.hero-err{flex:1 1 100%;margin:0;font-size:.9rem;color:#8a1c1c;min-height:1.2rem}
a.hero-secondary{font-weight:600;font-size:.95rem;color:var(--muted);text-decoration:underline;text-underline-offset:.14em}
a.hero-secondary:hover{color:var(--primary)}
.signup-bar{display:none}
@media(max-width:720px){
.taglines{display:none}
.top{padding:.4rem 0 .3rem;gap:.35rem}
.navrow{padding:.4rem 0 .55rem;gap:.45rem .75rem}
.navrow>nav{gap:.2rem .7rem}
nav a{font-size:.85rem;padding:.15rem .25rem}
.nav-actions{padding-top:.45rem;gap:.5rem}
.nav-actions a.btn{height:2.15rem;flex:1 1 calc(50% - .5rem);font-size:.85rem;padding:0 .7rem}
.nav-destinations{gap:.4rem}
.nav-destinations a.btn{min-height:2.15rem;padding:.3rem .5rem;font-size:.85rem;flex:1 1 calc(50% - .4rem)}
.nav-destinations a.dest-established{flex:1 1 100%;width:100%}
form.search{max-width:100%}
form.search input,form.search button{height:2.25rem}
main{padding:1rem 0}body.has-signup-bar{padding-bottom:3.5rem}
h1{font-size:1.7rem;line-height:1.15;margin:.15rem 0 .35rem}
.kicker{margin:0}
p.lead{font-size:1rem;margin:.4rem 0 .8rem}
.hero-cta button.hero-signup,.hero-cta a.btn.hero-signup{width:100%;justify-content:center;min-height:3rem;font-size:1.1rem}
.hero-cta input[type=email]{flex:1 1 100%;height:3rem}
.hero-cta{flex-direction:column;align-items:stretch;gap:.4rem;margin:.45rem 0 .7rem}
.hero-note,.hero-terms,a.hero-secondary{text-align:center}
.signup-bar{display:flex;position:fixed;left:0;right:0;bottom:0;z-index:20;align-items:center;justify-content:space-between;gap:.75rem;padding:.45rem .9rem calc(.45rem + env(safe-area-inset-bottom));background:var(--fg);color:var(--bg);box-shadow:0 -1px 0 rgba(37,30,21,.2)}
.signup-bar .note{font-size:.8rem;color:var(--bg);opacity:.9;margin:0}
.signup-bar a.btn{margin:0 0 0 auto;height:2.25rem;padding:0 1rem;font-size:.9rem;background:var(--primary);color:var(--pfg);border:0;text-decoration:none;white-space:nowrap}
.signup-bar a.btn:hover,.signup-bar a.btn:focus{color:var(--pfg)}
}
/* Listing pages opened from the alert email: on a phone, show the listing name and
   description first. The shared header and menu stay on the page, below the listing. */
@media(max-width:720px){
body.listing-page>main{order:1}
body.listing-page>header.site{order:2;border-bottom:0;border-top:2px solid var(--fg);margin-top:1.25rem}
body.listing-page>.signup-bar{order:3}
body.listing-page>footer{order:4}
body.listing-page main{padding-top:.75rem}
}

"""


def is_launch(c):
    return c.get("type") == "launch" or c.get("source") in ("hn", "lobsters", "foundrlist", "ystartups")


def is_raise(c):
    return c.get("source") == "formd"


def fmt_date(d, long=True):
    dt = date.fromisoformat(d)
    return dt.strftime("%A, %B %-d, %Y") if long else dt.strftime("%b %-d, %Y")


def family_key(name):
    """Shared name stem for related listings, e.g. Life Impact Partners 26 LLC -> life impact partners."""
    s = re.sub(r"[,.'’]", " ", (name or "").lower())
    s = re.sub(r"\b\d+\b", " ", s)
    s = re.sub(r"\b(inc|incorporated|corp|corporation|llc|l\.?l\.?c\.?|ltd|co|pbc|lp|l\.?p\.?|llp|limited|partnership|company|holdings?)\b", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def company_doc_title(c):
    """Company name first, then launched or Form D filed and the date. Pipe separators, no em or en dashes."""
    when = fmt_date(c["date"], False)
    if is_launch(c):
        core = f'{c["name"]}: launched {when}'
    else:
        core = f'{c["name"]}: Form D filed {when}'
    loc = place(c)
    if loc:
        core += f" | {loc}"
    return f"{core} | LaunchedToday USA"


def company_meta(c):
    """Meta description that leads with the company name so name queries can match."""
    name = c["name"]
    when = fmt_date(c["date"], False)
    loc = place(c)
    ind = c.get("industry") or ""
    if is_launch(c):
        lead = f"{name} launched {when}"
        if loc:
            lead += f", with a US place named in {loc}"
        lead += ". A public product launch listed in this daily directory of new websites and companies launched today in the USA."
        extra = (c.get("tagline") or "").strip()
        if extra:
            lead += " " + extra
    else:
        lead = f"{name} filed a Form D on {when}"
        if loc:
            lead += f" in {loc}"
        if ind and ind not in ("", "Other"):
            lead += f", in the {ind} industry group"
        lead += ". A Form D is a fundraising notice, not a product launch."
    text = re.sub(r"\s+", " ", lead).strip()
    return text[:300]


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


def clean_text(t):
    """Unescape HTML entities, drop tags, and collapse whitespace. Text stays exactly what the source said."""
    t = unescape(unescape(t or ""))
    t = re.sub(r"<[^>]+>", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def person_name(n):
    n = re.sub(r"^(N/?A|None)\s+", "", (n or "").strip(), flags=re.I)
    return "" if n.upper() in ("N/A", "NA", "NONE") else n

ENTITY_OFFICER_RE = re.compile(
    r"(?ix)(?:(?:^|[\s,;(/])(?:l\.?l\.?c\.?|inc(?:orporated|\.)?|corp(?:oration|\.)?|ltd\.?|limited|"
    r"l\.?l\.?p\.?|llp|lllp|l\.?p\.?|(?<![a-z])lp(?![a-z])|plc|p\.?l\.?l\.?c\.?|p\.?c\.?)(?=$|[\s,;)/])"
    r"|(?:,?\s+)(?:company|holdings|partners(?:hip)?|(?:business\s+)?trust)\.?$)"
)


def is_entity_officer(name):
    """True when a Form D related person is a company or placeholder, not a named individual."""
    n = re.sub(r"^(N/?A\.?\s+)+", "", (name or "").strip(), flags=re.I)
    n = re.sub(r"\s+", " ", n).strip(" ,")
    n = re.sub(r"[\s,]+n/?a\.?$", "", n, flags=re.I).strip(" ,")
    if not n or n.upper() in {"N/A", "NA", "NONE", "UNKNOWN", "TBD"}:
        return True
    return bool(ENTITY_OFFICER_RE.search(n))


def officer_display_name(n):
    return person_name(n) or re.sub(r"\s+", " ", (n or "").strip())


def _variant(c, n, salt=""):
    return int(hashlib.md5((c.get("id", "") + salt).encode()).hexdigest(), 16) % n


def amount_num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def offering_sentence(c):
    """Careful Form D wording: an offering notice, not proof of a closed raise."""
    raw = (c.get("amount") or "").strip()
    sold = amount_num(c.get("sold"))
    sold_txt = ""
    if sold is not None:
        sold_txt = (f"{money(sold)} sold as of the filing" if sold > 0 else "no securities sold yet as of the filing")
    if raw.lower() == "indefinite":
        s = "The Form D lists the total offering amount as indefinite"
        return s + (f", with {sold_txt}." if sold_txt else ".")
    amt = amount_num(raw)
    if amt is not None:
        return f"The Form D reports an offering of {money(amt)}" + (f", with {sold_txt}." if sold_txt else ".")
    if sold_txt:
        return f"The Form D does not state a total offering amount; it reports {sold_txt}."
    return "The Form D does not state a dollar amount."


EXEMPTION_NOTE = {
    "Rule 506(b)": "Rule 506(b), which generally does not allow general solicitation",
    "Rule 506(c)": "Rule 506(c), which allows general solicitation if every buyer is a verified accredited investor",
    "Rule 504": "Rule 504, which covers offerings of up to $10 million in 12 months",
    "Section 4(a)(5)": "Section 4(a)(5), for offerings sold only to accredited investors",
}


def _join(items):
    items = [x for x in items if x]
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " and " + items[-1]


def describe(c, short=False):
    """A unique description built only from fields in the record. Sentence order and phrasing vary by the facts present."""
    if is_launch(c):
        return _describe_launch(c, short)
    return _describe_formd(c, short)


def _describe_formd(c, short):
    name = c["name"]
    ent = ENTITY.get(c.get("entity_type"), "a company")
    loc = place(c)
    ind = c.get("industry") or ""
    ind_phrase = "" if ind in ("", "Other") else f" in the {ind} industry group"
    d = fmt_date(c["date"], False)
    v = _variant(c, 3)
    if v == 0:
        s1 = f"{name} is {ent}" + (f" based in {loc}" if loc else "") + f" that filed a Form D notice{ind_phrase} with the SEC on {d}."
    elif v == 1:
        s1 = f"On {d}, {name}, {ent}" + (f" with a business address in {loc}," if loc else "") + f" filed a Form D notice of an exempt securities offering{ind_phrase}."
    else:
        s1 = (f"{loc}-based " if loc else "") + f"{name} filed a Form D{ind_phrase} on {d}, telling the SEC it is offering securities under an exemption from registration."
    s_off = offering_sentence(c)
    if short:
        return f"{s1} {s_off}"
    extra = []
    secs = [x for x in c.get("securities", []) if x]
    exs = [EXEMPTION_NOTE.get(x, x) for x in c.get("exemptions", []) if x and x != "04.2"]
    if secs or exs:
        extra.append(("The offering covers " + _join([x.lower() if x != "Equity" else "equity" for x in secs]) if secs else "The filing claims")
                     + (f" under {_join(exs)}" if exs else "") + ".")
    fs = c.get("first_sale") or ""
    if fs:
        extra.append(f"It reports a first sale date of {fmt_date(fs, False)}.")
    else:
        extra.append("The filing says the first sale has yet to occur.")
    yr = c.get("year") or ""
    jur = c.get("jurisdiction") or ""
    if yr.isdigit():
        extra.append(f"The entity was formed in {yr}" + (f" under {jur} law." if jur else "."))
    elif yr:
        extra.append("The filing says the entity was not yet formed" + (f"; it is to be organized in {jur}." if jur else "."))
    elif jur:
        extra.append(f"It is organized in {jur}.")
    people = []
    for o in c.get("officers", []):
        n = person_name(o.get("name"))
        if n:
            people.append(f'{n} ({", ".join(o.get("roles", [])).lower() or "related person"})')
    if people:
        if len(people) == 1:
            extra.append(f"The only related person named on the filing is {people[0]}.")
        elif _variant(c, 2, "p"):
            extra.append(f"Related persons named on the filing include {_join(people[:3])}" + (f", plus {len(people) - 3} more." if len(people) > 3 else "."))
        else:
            extra.append(f"The filing names {len(people)} related persons, among them {_join(people[:3])}.")
    rev = c.get("revenue") or ""
    if rev == "No Revenues":
        extra.append("It reports no revenues.")
    elif rev.startswith("$") or rev.startswith("Over"):
        extra.append(f"It reports a revenue range of {rev}.")
    elif rev == "Decline to Disclose" and _variant(c, 2, "r"):
        extra.append("It declined to disclose a revenue range.")
    # vary the order of the supporting facts, but keep the offering sentence near the top
    k = _variant(c, 4, "o")
    extra = extra[k % max(1, len(extra)):] + extra[:k % max(1, len(extra))] if extra else []
    return " ".join([s1, s_off] + extra)


HN_KIND = {"Show HN": "a Show HN post on Hacker News", "Launch HN": "a Launch HN post (the Hacker News format for Y Combinator company launches)"}


def _describe_launch(c, short):
    name = clean_text(c["name"])
    d = fmt_date(c["date"], False)
    kind = c.get("kind") or source_label(c)
    tag = clean_text(c.get("tagline"))
    desc = clean_text(c.get("description"))
    cat = c.get("industry") if c.get("industry") not in ("", "Product launch", None) else ""
    where = HN_KIND.get(kind) or (f"a {kind} post" if c.get("source") == "lobsters" else f"a {kind} listing")
    v = _variant(c, 3)
    if v == 0:
        s1 = f"{name} appeared as {where} on {d}" + (f" in the {cat} category." if cat else ".")
    elif v == 1:
        s1 = f"On {d}, {name} was introduced in {where}" + (f", filed under {cat}." if cat else ".")
    else:
        s1 = f"{name} was announced through {where} dated {d}" + (f" ({cat})." if cat else ".")
    s2 = ""
    if tag and tag.lower() != name.lower():
        s2 = f'The post sums it up as "{tag.rstrip(".")}."' if _variant(c, 2, "t") else f'Its one-line pitch: "{tag.rstrip(".")}."'
    if short:
        return " ".join(x for x in [s1, s2] if x)
    extra = []
    if desc and desc != tag:
        ex = desc if len(desc) <= 320 else desc[:317].rsplit(" ", 1)[0] + "…"
        extra.append(f'From the launch text: "{ex}"')
    if c.get("points") and c.get("source") in ("hn", "lobsters"):
        extra.append(f'The post had {c["points"]} points when this site recorded it.')
    if c.get("usa") and place(c):
        extra.append(f"The source text names {place(c)}.")
    host = urlparse(c.get("website") or "").hostname or ""
    if host:
        extra.append(f"The listing links to {host[4:] if host.startswith('www.') else host}.")
    return " ".join(x for x in [s1, s2] + extra if x)


def summary(c):
    return describe(c, short=True)


# ---------- topic hubs: classification from real signals only ----------
HEALTH_INDUSTRIES = {"Biotechnology", "Other Health Care", "Pharmaceuticals", "Hospitals and Physicians", "Health Insurance",
                     "Health & Wellness", "Healthcare", "Health", "Medical"}
HEALTH_RE = re.compile(r"\b(health ?care|health ?tech|healthtech|medical|medicine|clinic|clinics|clinical|clinician\w*|patients?|"
                       r"biotech\w*|bio-?pharma\w*|pharma\w*|therapeutics?|hospitals?|telehealth|telemedicine|diagnostics?|"
                       r"oncology|genomics?|medtech|physicians?|nursing|dental)\b", re.I)
FIN_INDUSTRIES = {"Other Banking and Financial Services", "Commercial Banking", "Insurance", "Finance", "Fintech", "Payments"}
FIN_RE = re.compile(r"\b(fintech|payments?|banking|neobank|lending|lenders?|loans?|credit cards?|invoic\w+|bookkeeping|accounting|"
                    r"payroll|stablecoins?|crypto\w*|insurtech|brokerage|wealth management|personal finance|budgeting|"
                    r"expense management|tax filing|mortgages?|underwriting|treasury|remittances?)\b", re.I)
AI_RE_CS = re.compile(r"(?<![A-Za-z])(AI|LLMs?|GPT(-?\d)?|ML)(?![A-Za-z])")
AI_RE = re.compile(r"\b(artificial intelligence|machine learning|large language models?|generative|gen ?ai|agentic|ai agents?|"
                   r"neural (networks?|nets?)|computer vision|chatbots?|copilots?|deep learning|openai|anthropic|claude|"
                   r"ai-powered|ai-native|ai-first)\b", re.I)
# Investment vehicles are left out of every topic hub: a fund or a numbered series entity is not a startup.
VEHICLE_RE = re.compile(r"\b(fund|funds|trust|capital partners|aggregator|opportunities|investco|midco|spv|series of|partners \d+)\b|\bL\.?P\.?$", re.I)
# Fintech is stricter, since banking-group Form D filers are often investment or holding entities.
FIN_EXCLUDE_RE = re.compile(r"\b(holdings|investors|investments|capital)\b", re.I)
AI_RE_DESC = re.compile(r"\b(artificial intelligence|machine learning|large language models?|generative|gen ?ai|agentic|ai agents?|"
                        r"neural (networks?|nets?)|computer vision|chatbots?|deep learning|ai-powered|ai-native|ai-first)\b", re.I)


def _text(c, with_desc=True):
    bits = [c.get("name", ""), c.get("tagline", "")]
    if with_desc:
        bits.append(c.get("description", ""))
    return clean_text(" ".join(b for b in bits if b))


def topics(c):
    """Return {topic: reason} using only the record's own fields."""
    out = {}
    if is_raise(c) and (VEHICLE_RE.search(c.get("name", "")) or "Investment Company Act 3(c)" in c.get("exemptions", [])):
        return out
    ind = c.get("industry") or ""
    name_tag = _text(c, False)
    full = _text(c, True)
    # Healthcare
    if ind in HEALTH_INDUSTRIES:
        out["healthcare"] = f"industry listed as {ind}"
    elif HEALTH_RE.search(name_tag):
        out["healthcare"] = f'"{HEALTH_RE.search(name_tag).group(0)}" in the name or tagline'
    elif is_launch(c) and len({m.lower() for m in HEALTH_RE.findall(full)}) >= 2:
        out["healthcare"] = "health terms in the launch text"
    # Fintech and financial services (investment vehicles excluded)
    fund_like = bool(FIN_EXCLUDE_RE.search(c.get("name", ""))) and is_raise(c)
    if not fund_like:
        if FIN_RE.search(name_tag) or "fintech" in full.lower():
            m = FIN_RE.search(name_tag)
            out["fintech"] = f'"{m.group(0)}" in the name or tagline' if m else '"fintech" in the launch text'
        elif ind in FIN_INDUSTRIES:
            out["fintech"] = f"industry listed as {ind}"
        elif is_launch(c) and len({m.lower() for m in FIN_RE.findall(full)}) >= 2:
            out["fintech"] = "finance terms in the launch text"
    # AI
    host = (urlparse(c.get("website") or "").hostname or "")
    if ind == "AI":
        out["ai"] = "listed in the AI category by the launch source"
    elif AI_RE_CS.search(name_tag) or AI_RE.search(name_tag):
        m = AI_RE_CS.search(name_tag) or AI_RE.search(name_tag)
        out["ai"] = f'"{m.group(0)}" in the name or tagline'
    elif is_launch(c) and len(AI_RE_CS.findall(full)) + len(AI_RE_DESC.findall(full)) >= 2:
        m = AI_RE_CS.search(full) or AI_RE_DESC.search(full)
        out["ai"] = f'"{m.group(0)}" and other AI terms in the launch text'
    elif host.endswith(".ai"):
        out["ai"] = "the product website uses a .ai domain"
    return out


def edgar_company_url(c):
    cik = (c.get("cik") or "").strip()
    return f"https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK={cik}&type=D&dateb=&owner=include&count=40" if cik.isdigit() else ""


def iso_week(d):
    y, w, _ = date.fromisoformat(d).isocalendar()
    return f"{y}-w{w:02d}"


def week_bounds(wk):
    y, w = wk.split("-w")
    start = date.fromisocalendar(int(y), int(w), 1)
    return start, date.fromordinal(start.toordinal() + 6)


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
        # Removal requests (data/address-suppressions.json): drop the street and ZIP before anything is rendered.
        for entries in self.days.values():
            apply_street_suppressions(entries)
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
                apply_street_suppressions([c])  # also honor rules keyed by the final slug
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
        self.lastmod = {}
        self.noindex = set(NOINDEX_PATHS)
        self.topic = {k: [] for k in TOPIC_HUBS}
        for c in self.companies:
            c["topics"] = topics(c)
            for k in c["topics"]:
                self.topic[k].append(c)
        try:
            self.hiring_cache = hiring.verify(self.launches)
        except Exception as e:  # the build must never fail because a website was slow
            print("Careers check skipped:", e)
            self.hiring_cache = load_json(hiring.CACHE_PATH, {})
        for c in self.companies:
            entry = self.hiring_cache.get(hiring.own_host(c.get("website")), {}) if c.get("website") else {}
            c["careers"] = entry if entry.get("status") == "verified" else None
        self.featured = load_json(os.path.join(DATA, "featured.json"), {})
        self.ads = load_json(os.path.join(DATA, "ads.json"), {})
        self.sj_companies = load_startboard_companies()
        self.sj_hubs = load_startboard_hubs()

    def _x_investors_n(self):
        """Count of verified X handles; used in the header tagline and the /investors/ jump button."""
        if getattr(self, "_x_n", None) is None:
            src = os.path.join(DATA, "venture-investors-x.json")
            try:
                self._x_n = len(json.loads(open(src, encoding="utf-8").read())["items"])
            except (OSError, KeyError, TypeError, json.JSONDecodeError):
                self._x_n = 0
        return self._x_n

    # ---------- layout ----------
    def dest_nav(self, path):
        """Primary destination buttons, including Just launched and the three new section buttons beside it."""
        items = (
            ("/launches/", "dest-launch", "Just launched", "/launches/#listings"),
            ("/new-companies/", "dest-companies", "New companies", "/new-companies/#listings"),
            ("/just-merged/", "dest-merged", "Just merged", "/just-merged/#listings"),
            ("/just-acquired/", "dest-acquired", "Just acquired", "/just-acquired/#listings"),
            ("/startups-hiring/", "dest-hiring", "Just Announced Hiring", "/startups-hiring/#listings"),
            ("/raises/", "dest-raise", "Form D filings (Just Raised)", "/raises/#listings"),
            ("/established-startups/", "dest-established", "Established Startups", "/established-startups/#established-startups"),
            ("/investors/", "dest-invest", "Investors", "/investors/#listings"),
        )
        bits = []
        for prefix, cls, label, href in items:
            current = path == prefix or (prefix != "/" and path.startswith(prefix))
            aria = ' aria-current="page"' if current else ""
            bits.append(f'<a class="btn dest {cls}" href="{href}"{aria}>{label}</a>')
        return '<div class="nav-destinations" aria-label="Main destinations">' + "".join(bits) + funding_menu() + "</div>"

    def page(self, path, title, body, desc=None, ld=None, crumbs_ld=None, noindex=False, lastmod=None):

        if noindex:
            self.noindex.add(path)
        if lastmod:
            self.lastmod[path] = lastmod
        desc = desc or ("A daily directory of young US startups that just launched a product or just filed an SEC Form D offering notice. "
                        "Product launches come from public launch posts. Fundraising notices come from new SEC Form D filings. "
                        "Form D is not a launch, and amounts appear only when a filing states them.")
        full_title = title if "LaunchedToday" in title else f"{title} · LaunchedToday USA"
        graph = list(ld or [])
        if path == "/":
            graph += [{"@type": "WebSite", "@id": SITE_URL + "/#website", "name": "LaunchedToday USA", "url": SITE_URL + "/",
                       "description": "A daily directory of young US startups that just launched a product or just filed an SEC Form D offering notice."},
                      {"@type": "Organization", "name": "LaunchedToday USA", "url": SITE_URL + "/", "logo": SITE_URL + "/icon.svg"}]
        if crumbs_ld:
            graph.append({"@type": "BreadcrumbList", "itemListElement": [
                {"@type": "ListItem", "position": i + 1, "name": n, "item": SITE_URL + u} for i, (n, u) in enumerate(crumbs_ld)]})
        robots_meta = ("<meta name=\"robots\" content=\"noindex, follow\">" if path in self.noindex else "<meta name=\"robots\" content=\"index, follow, max-snippet:-1, max-image-preview:large\">")
        ld_html = ""
        if graph:
            ld_html = '<script type="application/ld+json">' + json.dumps({"@context": "https://schema.org", "@graph": graph}, separators=(",", ":")) + "</script>"
        n_x = self._x_investors_n()
        x_tagline = (
            f'<p class="tagline"><a href="/investors/#x-investors">Venture investors on X ({n_x} verified handles)</a></p>'
            if n_x else ""
        )
        classes = []
        if path not in ("/", "/signup", "/signup/", "/login/", "/register/", "/app/", "/reset/", "/verify/"):
            classes.append("has-signup-bar")
        # Product-launch and Form D description pages share /company/. On a phone the
        # homepage-style header fills the screen, so the listing itself starts below it.
        if path.startswith("/company/"):
            classes.append("listing-page")
        body_class = (' class="' + " ".join(classes) + '"') if classes else ""
        html = f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{h(full_title)}</title><meta name="description" content="{h(desc)}"><link rel="canonical" href="{SITE_URL}{path}">
<meta property="og:title" content="{h(full_title)}"><meta property="og:description" content="{h(desc)}"><meta property="og:url" content="{SITE_URL}{path}"><meta property="og:site_name" content="LaunchedToday USA"><meta property="og:type" content="website"><meta property="og:locale" content="en_US"><meta name="twitter:card" content="summary"><meta name="twitter:title" content="{h(full_title)}"><meta name="twitter:description" content="{h(desc)}">{robots_meta}
<link rel="icon" href="/icon.svg" type="image/svg+xml"><link rel="stylesheet" href="/assets/site.css?v={CSS_VERSION}">{ld_html}{GA_TAG}<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=ca-pub-7183370548251120" crossorigin="anonymous"></script><meta name="google-adsense-account" content="ca-pub-7183370548251120"></head><body{body_class}>
<header class="site"><div class="wrap"><div class="top"><div><p class="kicker">US public record</p><a href="/" class="logo">LaunchedToday <span>USA</span></a></div>
<div class="taglines"><p class="tagline">Young US startups that just launched, and young US companies that just filed a Form D offering notice.</p>
<p class="tagline"><a href="/investors/#emails">And a directory of venture backed funders, with emails.</a></p>
{x_tagline}</div></div>
{'' if path in ("/signup", "/signup/", "/login/", "/register/", "/app/", "/reset/", "/verify/") else TOP_SIGNUP}
<div class="navrow">{self.dest_nav(path)}
<nav aria-label="Primary"><a href="/recently-funded/">Recently funded</a><a href="/ai-startups/">AI</a><a href="/healthcare-startups/">Healthcare</a><a href="/fintech-startups/">Fintech</a><a href="/states/">States</a><a href="/roundups/">Roundups</a><a href="/founders/">Founders</a><a href="/investors/">Investors</a><a href="/advertise/" class="ad">Advertise</a></nav>
<div class="nav-actions" aria-label="Account and plans">
<a class="btn" href="/pricing/#plans">Pricing</a>
<a class="btn" href="/alerts/">Email alerts</a>
<a class="btn" href="/login/#account">Sign in</a>
<a class="btn" href="/signup">Sign up free</a>
</div>
<form class="search" role="search" action="/search/" method="get"><input type="search" name="q" placeholder="Search companies or cities" aria-label="Search companies, products, or cities"><button type="submit">Search</button></form></div></div></header>
<main id="content"><div class="wrap">{body}</div></main>
{'' if path in ("/", "/signup", "/signup/", "/login/", "/register/", "/app/", "/reset/", "/verify/") else '<div class="signup-bar" role="navigation" aria-label="Sign up"><p class="note">Free account. No card needed.</p><a class="btn" href="/signup">Sign up free</a></div>'}
<footer><div class="wrap fgrid"><div><p class="h">LaunchedToday USA</p><p>A side project by {OWNER} of {BRAND}. Public filings and launch posts only. Form D is a fundraising notice, not a product launch. Not an offer of securities and not investment advice.</p></div>
<div><p class="h">Directory</p><ul><li><a href="/launches/">Just launched</a></li><li><a href="/raises/">New Form D filings (Just Raised)</a></li><li><a href="/browse/">Browse and filter</a></li><li><a href="/new-companies/">New companies (state filings)</a></li><li><a href="/just-merged/">Just merged</a></li><li><a href="/just-acquired/">Just acquired</a></li><li><a href="/archive/">Archive by date</a></li><li><a href="/states/">Filter by state</a></li><li><a href="/industries/">Filter by industry</a></li><li><a href="/export/">CSV export</a></li><li><a href="/founders/">Founders directory</a></li><li><a href="/investors/">Investors hub (funders with emails, directory, X)</a></li><li><a href="/investors/#x-investors">Investors on X</a></li><li><a href="/funders/">Funders directory (with emails)</a></li><li><a href="/investor-database/">Investor Database (emails, paid)</a></li><li><a href="/pricing/">Pricing</a></li><li><a href="/about/">Sources and method</a></li><li><a href="/privacy/">Privacy</a></li><li><a href="/terms/">Terms</a></li></ul></div>
<div><p class="h">Hubs</p><ul><li><a href="/recently-funded/">Recently funded startups</a></li>{footer_funding_links()}<li><a href="/new-companies/">New companies</a></li><li><a href="/just-merged/">Just merged</a></li><li><a href="/just-acquired/">Just acquired</a></li><li><a href="/state/ny/">Startups in New York</a></li><li><a href="/established-startups/">Established Startups</a></li><li><a href="/state/ca/">Startups in California</a></li><li><a href="/ai-startups/">New AI startups</a></li><li><a href="/healthcare-startups/">Healthcare startups</a></li><li><a href="/fintech-startups/">Fintech startups</a></li><li><a href="/startups-hiring/">Just announced hiring</a></li><li><a href="/founders/">Startup founders directory</a></li><li><a href="/roundups/">Daily and weekly roundups</a></li></ul></div>
<div><p class="h">Startup jobs (Startup Jobs USA)</p><ul>{sj_hub_links(("/alerts", "/locations/remote", "/locations", "/locations/california", "/locations/new-york", "/locations/texas", "/roles/engineering", "/roles/sales", "/roles/legal", "/guides/startup-internships"))}</ul></div>
<div><p class="h">For the owner</p><ul><li><a href="/subscribe/">Daily email list</a></li><li><a href="/advertise/">Advertise or sponsor</a></li><li><a href="mailto:{CONTACT_EMAIL}">{CONTACT_EMAIL}</a></li></ul>
<p class="small">{len(self.launches)} launches · {len(self.raises)} Form D filings in this build · data run {self.run.strftime("%b %-d, %Y")}. SEC requests use the contact above and stay under 10 per second.</p></div></div></footer>
</body></html>"""
        self.write(path, html)

    def write(self, path, content):
        rel = path.strip("/")
        fp = os.path.join(OUT, rel, "index.html") if not rel.endswith((".html", ".xml", ".txt", ".json", ".csv", ".svg", ".js", ".css")) else os.path.join(OUT, rel)
        os.makedirs(os.path.dirname(fp), exist_ok=True)
        with open(fp, "w", encoding="utf-8") as f:
            f.write(content)
        self.files += 1
        if fp.endswith("index.html") and path not in self.noindex:
            self.urls.append(path)

    # ---------- fragments ----------
    def badges(self, c):
        if is_raise(c):
            src = '<span class="badge raise">Form D filed (Just Raised) · SEC</span>'
        else:
            src = f'<span class="badge launch">Just launched · {h(source_label(c))}</span>'
        if c.get("usa"):
            src += '<span class="badge usa">USA</span>'
        return src

    def item(self, c, show_date=False, note=""):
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
        sold = amount_num(c.get("sold"))
        attrs = (f' data-city="{h(c.get("city") or "")}" data-state="{h(STATES.get(c.get("state") or "", ""))}" data-ind="{h(c.get("industry") or "")}"'
                 f' data-type="{"Product launch" if is_launch(c) else "Form D filing"}" data-src="{h(source_label(c))}" data-date="{c["date"]}"'
                 f' data-sold="{"1" if sold and sold > 0 else "0"}"')
        return (f'<li{attrs}><h3><a href="/company/{c["slug"]}/">{h(c["name"])}</a> {self.badges(c)}</h3>'
                + (f'<p class="meta">{h(meta)}</p>' if meta else "")
                + f'<p>{h(summary(c))}</p>'
                + product
                + (f'<p class="small">{h(note)}</p>' if note else "")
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
        return (f'<section style="margin-top:2rem"><div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:baseline;gap:.5rem;min-width:0;max-width:100%">'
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
        prepare_freedata(self, norm_co)
        self.home()
        self.launches_page()
        self.raises_page()
        self.archive()
        for c in self.companies:
            self.company(c)
        self.states()
        self.industries()
        self.topic_hubs()
        self.recently_funded()
        self.roundups()
        self.collect_founders()
        self.hiring_page()
        self.founders_pages()
        self.investors_page()
        self.funders_page()
        self.filters_js()
        self.static_pages()
        self.app_pages()
        self.write_app_data()
        self.search_and_browse()
        self.nyc_startups_page()
        add_gvc_pages(self)
        add_registry_pages(self)
        add_freedata_pages(self)
        self.sitemap()
        self.copy_root_static()
        print(f"Built {len(self.launches)} launches and {len(self.raises)} Form D filings across {len(self.days)} days; {self.files} files written to _site/; {self.sitemap_count} URLs in the sitemap; "
              + ", ".join(f"{k}: {len(v)}" for k, v in self.topic.items()) + f"; verified hiring: {sum(1 for c in self.companies if c.get('careers'))}")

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
            note = (f'<p class="small">The SEC has not published a Form D index for today yet. New Form D filings (Just Raised) shows {fmt_date(latest_raise)}, '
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
            + '<p class="more"><a class="btn outline" href="/raises/">All Form D filings (Just Raised)</a></p>'
        )
        recent_body = (
            f'<p class="lead">The newest launches and fundraising notices together. Each item is labeled so the two are not mixed up.</p>'
            f'<ul class="list">{"".join(self.item(c, True) for c in mixed)}</ul>'
        )
        body = (
            f'<p class="kicker">Funding and launches · updated {fmt_date(today, False)}</p>'
            f'<h1>New websites launched today and new companies launched today in the USA</h1>'
            '<form class="hero-cta" id="hero-signup" method="post" action="/api/auth/register-email">'
            '<label class="sr" for="hero-email">Email</label>'
            '<input id="hero-email" name="email" type="email" required autocomplete="email" placeholder="you@company.com" inputmode="email">'
            '<button type="submit" class="btn hero-signup">Get the daily list free</button>'
            '<p class="hero-note">Free account included. No card needed.</p>'
            '<p class="hero-terms">Your free account includes the daily list of new US startups by email. By continuing you agree to the <a href="/terms/">Terms</a> and <a href="/privacy/">Privacy Policy</a>.</p>'
            '<p class="hero-err" role="alert"></p>'
            '<a class="hero-secondary" href="/signup">Or create your full account</a>'
            '</form>'
            f'<p class="lead">{n_l} product {"launch" if n_l == 1 else "launches"} and {n_r} Form D {"filing" if n_r == 1 else "filings"} in the current directory. '
            "This is a daily list of new websites launched today and new companies launched today in the USA, plus young US companies that just filed an SEC Form D fundraising notice. "
            "Form D filings are not product launches.</p>"
            f'<p><a class="btn dest dest-invest" href="/investors/">Browse the US investor directory</a></p>'
            f'{funding_row(section_counts(), "funding-data-top")}'
            f'<nav class="tabs" aria-label="On this page">'
            f'<a href="#just-launched">Just launched ({len(recent_launches)})</a>'
            f'<a href="#just-raised">New Form D filings (Just Raised) ({len(latest_raises)})</a>'
            f'<a href="#newest-profiles">Newest company profiles</a>'
            f'<a href="#recent">Recent</a>'
            f'<a href="/new-companies/">New companies</a>'
            f'<a href="/just-merged/">Just merged</a>'
            f'<a href="/just-acquired/">Just acquired</a>'
            f'<a href="/investors/">Investors</a></nav>'
            f'<div class="grid"><div>'
            f'<section class="block" id="just-launched"><h2>Just launched</h2>{launch_body}</section>'
            f'{funding_row(section_counts())}'
            f'<section class="block" id="just-raised"><h2>New Form D filings (Just Raised)</h2>{raise_body}</section>'
            f'{self.newest_profiles_html(12)}'
            f'<section class="block" id="recent"><h2>Recent</h2>{recent_body}</section>'
            f'</div><div>'
            '<div class="card"><strong>US investor directory</strong>'
            '<p class="small">Venture funds, accelerators, angel networks, and angels, plus verified venture investors on X.</p>'
            '<p><a class="btn dest dest-invest" href="/investors/">Browse investors</a></p></div>'
            f'{self.ad_slot("home")}{self.featured_block()}'
            f'<div class="card" style="margin-top:1rem"><strong>Daily list</strong>'
            f'<p class="small">A free account includes a short weekday email of products that just launched and companies that just filed a Form D. Use the form at the top of this page, or <a href="/signup">create your full account</a>.</p></div>'
            '<div class="card" style="margin-top:1rem"><strong>Explore</strong><ul class="list">'
            '<li style="padding:.3rem 0"><a href="/investors/">US investor directory</a></li>'
            '<li style="padding:.3rem 0"><a href="/browse/">Browse new companies launched today</a></li>'
            '<li style="padding:.3rem 0"><a href="/new-companies/">New companies (state filings)</a></li>'
            '<li style="padding:.3rem 0"><a href="/just-merged/">Just merged</a></li>'
            '<li style="padding:.3rem 0"><a href="/just-acquired/">Just acquired</a></li>'
            '<li style="padding:.3rem 0"><a href="/recently-funded/">Recently funded startups</a></li>'
            '<li style="padding:.3rem 0"><a href="/state/ny/">Startups in New York</a></li>'
            '<li style="padding:.3rem 0"><a href="/state/ca/">Startups in California</a></li>'
            '<li style="padding:.3rem 0"><a href="/ai-startups/">New AI startups</a></li>'
            '<li style="padding:.3rem 0"><a href="/healthcare-startups/">Healthcare and biotech</a></li>'
            '<li style="padding:.3rem 0"><a href="/fintech-startups/">Fintech</a></li>'
            '<li style="padding:.3rem 0"><a href="/startups-hiring/">Just announced hiring</a> on <a href="https://startupjobsusa.com">Startup Jobs USA</a></li>'
            '<li style="padding:.3rem 0"><a href="/founders/">Startup founders directory</a></li>'
            '<li style="padding:.3rem 0"><a href="/roundups/">Daily and weekly roundups</a></li></ul></div></div></div>'
        )
        self.page("/", "New Websites Launched Today and New Companies Launched Today USA | LaunchedToday USA", body,
                  desc="New websites launched today and new companies launched today in the USA. A free daily directory of public product launches and SEC Form D filings, updated from public records.",
                  lastmod=self.run.strftime("%Y-%m-%d"))

    def launches_page(self):
        n = len(self.launches)
        body = (
            '<section id="listings">'
            f'<h1>Just launched</h1>'
            f'<p class="lead">{n} public product {"launch" if n == 1 else "launches"} from Hacker News Show HN and Launch HN, '
            "Lobsters Show, FoundrList, and YStartUps. Form D offering notices are listed separately under New Form D filings and are not launches. "
            "A USA tag appears only when the source text names a US place.</p>"
            + (self.dated_list(self.launches) if self.launches else "<p>No launches in the current directory.</p>")
            + "</section>"
        )
        self.page("/launches/", "New Startup Product Launches Today", body,
                  desc=f"{n} recent US startup product launches from Hacker News Show HN, Lobsters, FoundrList and YStartUps. Updated daily. Form D filings are not included here.",
                  crumbs_ld=[("Today", "/"), ("Just launched", "/launches/")])

    def raises_page(self):
        n = len(self.raises)
        body = (
            '<section id="listings">'
            f'<h1>New Form D filings (Just Raised)</h1>'
            f'<p class="lead">{n} young US {"company" if n == 1 else "companies"} with a new SEC Form D filing. '
            "A Form D is a notice that a company is raising money, not a product launch, and not a statement that a raise closed. "
            "Amounts appear only when the filing states them.</p>"
            + (self.dated_list(self.raises) if self.raises else "<p>No Form D filings in the current directory.</p>")
            + "</section>"
        )
        self.page("/raises/", "Startups Raising Money: New SEC Form D Filings", body,
                  desc=f"{n} young US companies with a new SEC Form D fundraising notice, updated daily. A Form D is not a product launch and does not mean a raise closed.",
                  crumbs_ld=[("Today", "/"), ("Form D filings (Just Raised)", "/raises/")])

    def archive(self):
        rows = "".join(f'<li><a href="/archive/{d}/">{fmt_date(d)}</a> <span class="small">{len(self.days[d])} listings</span></li>'
                       for d in sorted(self.days, reverse=True))
        self.page("/archive/", "Archive", f'<h1>Archive</h1><p class="lead">{len(self.companies)} listings across {len(self.days)} days, mixing product launches and Form D filings. '
                  f'Each date is the filing day or the day of the public launch announcement.</p><ul class="list">{rows}</ul>',
                  desc=f"Archive of {len(self.companies)} US startup launches and SEC Form D filings across {len(self.days)} days, listed by date.",
                  crumbs_ld=[("Today", "/"), ("Archive", "/archive/")])
        ds = sorted(self.days)
        for i, d in enumerate(ds):
            e = self.days[d]
            nl = sum(1 for c in e if is_launch(c))
            nr = sum(1 for c in e if is_raise(c))
            crumbs = [("Today", "/"), ("Archive", "/archive/"), (fmt_date(d, False), f"/archive/{d}/")]
            nav = []
            if i > 0:
                nav.append(f'<a href="/archive/{ds[i - 1]}/">← {fmt_date(ds[i - 1], False)}</a>')
            nav.append(f'<a href="/roundups/week/{iso_week(d)}/">Weekly roundup</a>')
            if i + 1 < len(ds):
                nav.append(f'<a href="/archive/{ds[i + 1]}/">{fmt_date(ds[i + 1], False)} →</a>')
            summ = self.roundup_summary(e, fmt_date(d))
            launches = sorted([c for c in e if is_launch(c)], key=lambda c: c["name"].lower())
            raises = sorted([c for c in e if is_raise(c)], key=lambda c: c["name"].lower())
            self.page(f"/archive/{d}/", f"Startup Roundup for {fmt_date(d, False)}: Launches and Form D Filings",
                      self.crumbs_html(crumbs) + f'<p class="kicker">Daily roundup</p><h1>{fmt_date(d)}</h1>'
                      f'<p class="lead">{h(summ)}</p><p class="links">{" ".join(nav)}</p>'
                      + (f'<h2>Product launches ({nl})</h2><ul class="list">{"".join(self.item(c) for c in launches)}</ul>' if launches else "")
                      + (f'<h2>New Form D filings (Just Raised) ({nr})</h2><p class="small">Form D is a notice of an exempt securities offering, not proof of a launch or of money raised.</p>'
                         f'<ul class="list">{"".join(self.item(c) for c in raises)}</ul>' if raises else ""),
                      desc=summ[:300], crumbs_ld=crumbs, lastmod=d)

    def newest_companies(self, n=12):
        return sorted(self.companies, key=lambda c: (c["date"], c["name"].lower()), reverse=True)[:n]

    def newest_profiles_html(self, n=12, heading="Newest company profiles"):
        items = self.newest_companies(n)
        if not items:
            return ""
        lis = "".join(
            f'<li style="padding:.6rem 0"><a href="/company/{c["slug"]}/"><strong>{h(c["name"])}</strong></a> '
            f'<span class="small">{"Just launched" if is_launch(c) else "Form D filing"} · {fmt_date(c["date"], False)}</span></li>'
            for c in items
        )
        return f'<section class="block" id="newest-profiles"><h2>{h(heading)}</h2><ul class="list">{lis}</ul></section>'

    def related_companies(self, c, limit=8):
        """Other listings that share a name stem, then others in the same state and industry. Nothing is invented."""
        key = family_key(c["name"])
        family = []
        if key and len(key.split()) >= 2:
            family = [x for x in self.companies if x is not c and family_key(x["name"]) == key]
            family.sort(key=lambda x: (x["date"], x["name"].lower()), reverse=True)
        used = {id(c)} | {id(x) for x in family}
        same = [
            x for x in self.companies
            if id(x) not in used
            and c.get("state") and x.get("state") == c.get("state")
        ]
        same.sort(key=lambda x: (
            0 if (c.get("industry") and x.get("industry") == c.get("industry")) else 1,
            0 - int(x["date"].replace("-", "")),
            x["name"].lower(),
        ))
        return family[:limit], same[:limit]

    def related_html(self, c):
        family, same = self.related_companies(c)
        parts = []
        if family:
            label = family_key(c["name"]).title()
            lis = "".join(
                f'<li><a href="/company/{x["slug"]}/">{h(x["name"])}</a> <span class="small">{fmt_date(x["date"], False)}</span></li>'
                for x in family
            )
            parts.append(f'<h2>Other {h(label)} listings</h2><ul class="list">{lis}</ul>')
        if same:
            lis = "".join(
                f'<li><a href="/company/{x["slug"]}/">{h(x["name"])}</a> <span class="small">{h(place(x))} · {h(x.get("industry") or "")}</span></li>'
                for x in same
            )
            parts.append(f'<h2>Related company profiles</h2><ul class="list">{lis}</ul>')
        return "".join(parts)

    def company(self, c):

        st = STATES.get(c.get("state") or "", c.get("state") or "")
        crumbs = ['<a href="/">Today</a>']
        if is_launch(c):
            crumbs.append('<a href="/launches/">Just launched</a>')
        else:
            crumbs.append('<a href="/raises/">Form D filings (Just Raised)</a>')
        if c.get("state"):
            crumbs.append(f'<a href="/state/{c["state"].lower()}/">{h(st)}</a>')
        crumbs.append(f'<a href="/archive/{c["date"]}/">{fmt_date(c["date"], False)}</a>')
        loc = place(c)
        meta_bits = [x for x in [loc, c.get("industry") or ""] if x]
        if is_launch(c):
            body = self._launch_company(c, crumbs, meta_bits)
        else:
            body = self._raise_company(c, crumbs, meta_bits, st)
        sj = (getattr(self, "sj_companies", None) or {}).get(norm_co(c.get("name")))
        if sj:
            body += (f'<div class="card" style="margin-top:1rem"><strong>Hiring now:</strong> {sj["open"]} open US job{"s" if sj["open"] != 1 else ""} at '
                     f'<a href="{JOBS_BOARD_URL}/companies/{h(sj["slug"])}">{h(sj["name"])} on Startup Jobs USA</a>, '
                     'linked to the official postings. <span class="small">Matched by company name; check the employer before applying.</span></div>')
        body += company_links_html(self, c, norm_co)
        self.page(f'/company/{c["slug"]}/', company_doc_title(c), body, desc=company_meta(c), lastmod=c["date"],
                  crumbs_ld=[("Today", "/"), ("Just launched" if is_launch(c) else "Form D filings (Just Raised)", "/launches/" if is_launch(c) else "/raises/"),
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
                    f'<p>{h(clean_text(c["description"]))}</p></section>')
        links = []
        if c.get("website"):
            links.append(f'<a class="btn" href="{h(c["website"])}" rel="nofollow noopener">View the product</a>')
        links.append(f'<a class="btn outline" href="{h(c["url"])}" rel="nofollow noopener">View the source on {h(SOURCE_LABEL.get(c["source"], source_label(c)))}</a>')
        if not c.get("website"):
            m = re.search(r"https?://[^\s)\]>\"']+", clean_text(c.get("description")))
            if m:
                u = m.group(0).rstrip(".,;:!?")
                links.append(f'<a class="btn outline" href="{h(u)}" rel="nofollow noopener">Link named in the launch post</a>')
        if c.get("careers"):
            links.append(f'<a class="btn outline" href="{h(c["careers"]["url"])}" rel="nofollow noopener">Careers page</a>')
        if c.get("email"):
            contact = f'<p class="small">A generic company email published in the source: {h(c["email"])}</p>'
        else:
            contact = '<p class="small">No generic company email was published in the source.</p>'
        return (
            f'<p class="crumbs">{" / ".join(crumbs)}</p>'
            f'<h1>{h(c["name"])}</h1><p class="meta">{" · ".join(h(x) for x in meta_bits)} {self.badges(c)}</p>'
            f'<p class="lead">{h(describe(c))}</p>'
            f'<div class="grid"><div>{desc}<section style="margin-top:2rem"><h2>From the public record</h2>'
            f'<dl class="facts">{dl}</dl>{contact}<p style="margin-top:1rem">{" ".join(links)}</p>{self.careers_note(c)}</section></div>'
            f'<div>{self.topic_links(c)}{self.related_html(c)}{self.ad_slot("company")}</div></div>'
        )

    def _raise_company(self, c, crumbs, meta_bits, st):
        src = "from SEC Form D"
        contact = []
        contact.append(f'<dt>Phone</dt><dd>{h(c["phone"])} <span class="small">{src}</span></dd>' if c.get("phone")
                       else '<dt>Phone</dt><dd class="small">No phone was in the public record.</dd>')
        if c.get("street"):
            contact.append(f'<dt>Address</dt><dd>{h(c["street"])}, {h(c["city"])}, {h(c["state"])} {h(c.get("zip", ""))} <span class="small">{src}</span></dd>')
        elif c.get("street_suppressed") and (c.get("city") or c.get("state")):
            # Street removed on request; keep the city and state.
            contact.append(f'<dt>Address</dt><dd>{", ".join(h(x) for x in (c.get("city"), c.get("state")) if x)} <span class="small">{src}</span></dd>')
        contact.append(f'<dt>Email</dt><dd>{h(c["email"])} <span class="small">{src}</span></dd>' if c.get("email")
                       else '<dt>Email</dt><dd class="small">No generic company email was published in the source.</dd>')
        contact.append(f'<dt>Website</dt><dd><a href="{h(c["website"])}" rel="nofollow noopener">{h(c["website"])}</a></dd>' if c.get("website")
                       else '<dt>Website</dt><dd class="small">No company website was in the public record.</dd>')
        officers = ""
        if c.get("officers"):
            def _officer_li(o):
                nm = officer_display_name(o.get("name"))
                label = h(nm or o.get("name") or "")
                name_html = f'<a href="/founders/{h(o["slug"])}/">{label}</a>' if o.get("slug") else f"<strong>{label}</strong>"
                return f'<li style="padding:.5rem 0">{name_html} <span class="small">{h(", ".join(o.get("roles") or []))} · from SEC Form D</span></li>'
            officers = ('<section style="margin-top:2rem"><h2>Officers named in the filing</h2><ul class="list">'
                        + "".join(_officer_li(o) for o in c["officers"])
                        + '</ul><p class="small">Home addresses of officers are left off this page even when a filing includes them. Company entities named as related persons are listed here but are not included in the founders directory.</p></section>')
        facts = [("Legal name", c["name"]), ("Date", fmt_date(c["date"])), ("Record type", "SEC Form D notice of an exempt securities offering, not a product launch")]
        if c.get("year", "").isdigit():
            facts.append(("Formed", f'Formed in {c["year"]}.'))
        elif c.get("year"):
            facts.append(("Formed", c.get("year", "")))
        facts += [("Entity", c.get("entity_type", "")), ("Incorporated", c.get("jurisdiction", "")),
                  ("Industry", c.get("industry", ""))]
        off = offering_text(c)
        if off:
            facts.append(("Total offering amount, as stated on the filing", off))
        sold = amount_num(c.get("sold"))
        if sold is not None:
            facts.append(("Amount sold as of the filing", money(sold) if sold > 0 else "$0 (none sold yet, per the filing)"))
        facts += [("Securities", ", ".join(c.get("securities", []))), ("Exemption", ", ".join(c.get("exemptions", []))),
                  ("Revenue range", c.get("revenue", "")),
                  ("First sale", fmt_date(c["first_sale"], False) if c.get("first_sale") else "Yet to occur"),
                  ("CIK", c.get("cik", ""))]
        link = f'<a class="btn outline" href="{h(c["url"])}" rel="nofollow noopener">View SEC Form D</a>'
        if c.get("filing_index"):
            link += f' <a class="btn outline" href="{h(c["filing_index"])}" rel="nofollow noopener">Filing index on EDGAR</a>'
        if edgar_company_url(c):
            link += f' <a class="btn outline" href="{h(edgar_company_url(c))}" rel="nofollow noopener">All SEC filings by this company</a>'
        dl = "".join(f"<dt>{h(k)}</dt><dd>{h(v)}</dd>" for k, v in facts if v)
        return (
            f'<p class="crumbs">{" / ".join(crumbs)}</p>'
            f'<h1>{h(c["name"])}</h1><p class="meta">{" · ".join(h(x) for x in meta_bits)} {self.badges(c)}</p>'
            f'<p class="lead">{h(describe(c))}</p>'
            '<p class="small">A Form D is a notice of an exempt securities offering. It does not show that the company launched a product, '
            'and it does not show that the full offering amount was raised.</p>'
            f'<div class="grid"><div><section class="card"><h2 style="margin-top:0">Public business contact</h2>'
            f'<p class="small">Copied from the source named on each line. Nothing here is guessed.</p>'
            f'<dl class="facts">{"".join(contact)}</dl></section>{officers}'
            f'<section style="margin-top:2rem"><h2>From the public record</h2><dl class="facts">{dl}</dl><p style="margin-top:1rem">{link}</p></section></div>'
            f'<div>{self.topic_links(c)}{self.related_html(c)}{self.ad_slot("company")}'
            f'<p><a href="/industry/{slugify(c.get("industry") or "other")}/">More in {h(c.get("industry") or "this industry")}</a></p></div></div>'
        )

    # ---------- hubs ----------
    def crumbs_html(self, crumbs):
        return '<p class="crumbs">' + " / ".join(f'<a href="{u}">{h(n)}</a>' for n, u in crumbs[:-1]) + f' / {h(crumbs[-1][0])}</p>'

    def topic_links(self, c):
        bits = []
        for k, why in (c.get("topics") or {}).items():
            path, short, _ = TOPIC_HUBS[k]
            bits.append(f'<li><a href="{path}">{h(short)} startups</a> <span class="small">({h(why)})</span></li>')
        if c.get("state") and c["state"] in self.by_state and len(self.by_state[c["state"]]) >= STATE_INDEX_MIN:
            n = STATES.get(c["state"], c["state"])
            bits.append(f'<li><a href="/state/{c["state"].lower()}/">Startups in {h(n)}</a></li>')
        if is_raise(c):
            bits.append('<li><a href="/recently-funded/">Recently funded startups</a></li>')
        bits.append(f'<li><a href="/roundups/week/{iso_week(c["date"])}/">Weekly roundup for this date</a></li>')
        return '<h2>Related hubs</h2><ul class="list" style="margin-bottom:1.5rem">' + "".join(f'<li style="padding:.4rem 0">{b[4:]}' for b in bits) + "</ul>"

    def careers_note(self, c):
        if not c.get("careers"):
            return ""
        cr = c["careers"]
        return (f'<p class="small">Careers page verified by an automated HTTP check on {h(cr["checked"][:10])} '
                f'({h(cr.get("method", ""))}). Openings change; check the page for current roles.</p>')

    def filter_list(self, entries, keys, note=None):
        labels = {"city": "All cities", "state": "All states", "ind": "All industries", "type": "All record types",
                  "src": "All sources"}
        sels = []
        for k in keys:
            if k == "date":
                sels.append('<select data-key="date" aria-label="Date"><option value="">Any date</option><option value="7">Last 7 days</option>'
                            '<option value="30">Last 30 days</option></select>')
            elif k == "sold":
                sels.append('<select data-key="sold" aria-label="Amount sold"><option value="">Any amount sold</option>'
                            '<option value="1">Reports securities sold</option></select>')
            else:
                sels.append(f'<select data-key="{k}" aria-label="{labels[k]}"><option value="">{labels[k]}</option></select>')
        items = sorted(entries, key=lambda c: (c["date"], c["name"].lower()), reverse=True)
        lis = "".join(self.item(c, True, note=(note(c) if note else "")) for c in items)
        return (f'<div data-filter-list><div class="filters">{"".join(sels)}</div><p class="small fcount" aria-live="polite">{len(items)} listings</p>'
                f'<ul class="list">{lis}</ul></div><script src="/assets/filters.js" defer></script>')

    def stats_html(self, v, where=""):
        from collections import Counter
        nl = sum(1 for c in v if is_launch(c))
        nr = len(v) - nl
        dates = sorted(c["date"] for c in v)
        out = []
        if v:
            out.append(f'{len(v)} {"listing" if len(v) == 1 else "listings"}{where}: {nr} Form D {"filing" if nr == 1 else "filings"} and '
                       f'{nl} product {"launch" if nl == 1 else "launches"}, dated {fmt_date(dates[0], False)} to {fmt_date(dates[-1], False)}.')
        cities = Counter(place(c) for c in v if c.get("city") and c.get("state")).most_common(3)
        if cities:
            out.append("Most common places: " + _join([f"{p} ({n})" for p, n in cities]) + ".")
        inds = Counter(c.get("industry") for c in v if is_raise(c) and c.get("industry") not in ("", "Other", None)).most_common(3)
        if inds:
            out.append("Top Form D industry groups: " + _join([f"{i} ({n})" for i, n in inds]) + ".")
        if nr:
            stated = sum(1 for c in v if is_raise(c) and amount_num(c.get("amount")) is not None)
            sold = sum(1 for c in v if is_raise(c) and (amount_num(c.get("sold")) or 0) > 0)
            out.append(f"{stated} of the {nr} Form D filings state a total offering amount, and {sold} report securities sold as of filing.")
        return " ".join(out)

    def states(self):
        by = dict(self.by_state)
        rows = "".join(f'<li><a href="/state/{s.lower()}/">{h(STATES.get(s, s))}</a> <span class="small">{len(v)}</span></li>'
                       for s, v in sorted(by.items(), key=lambda kv: (-len(kv[1]), STATES.get(kv[0], kv[0]))))
        self.page("/states/", "US Startups by State: Launches and Form D Filings", f'<h1>Startups by state</h1><p class="lead">Business address state as written on a Form D, or a US place named in a launch post. '
                  "Launches without a stated US place are listed on Just launched and do not get a USA tag. "
                  f'Popular hubs: <a href="/state/ny/">New York</a> and <a href="/state/ca/">California</a>. '
                  f"States with at least {STATE_INDEX_MIN} listings get a full page with filters.</p><ul class=\"cols\">" + rows + "</ul>",
                  desc=f"Young US startups by state: launches and SEC Form D filings listed for {len(by)} states, updated daily.",
                  crumbs_ld=[("Today", "/"), ("States", "/states/")])
        for s, v in by.items():
            n = STATES.get(s, s)
            path = f"/state/{s.lower()}/"
            crumbs = [("Today", "/"), ("States", "/states/"), (n, path)]
            nt = {k: sum(1 for c in v if k in c.get("topics", {})) for k in TOPIC_HUBS}
            topic_line = " · ".join(f'<a href="{TOPIC_HUBS[k][0]}">{TOPIC_HUBS[k][1]}</a> ({nt[k]})' for k in TOPIC_HUBS if nt[k])
            intro = (f'<p class="lead">{h(n)} startups on this page come from SEC Form D filings that list a {h(n)} business address and from public launch posts '
                     f'that name a {h(n)} place. Use the filters to narrow the list by city, industry group, record type, or date. '
                     "A Form D is a notice of an exempt securities offering, not proof of a launch or of money raised.</p>"
                     f'<p>{h(self.stats_html(v, f" with a stated {n} place"))}</p>'
                     + (f'<p class="small">Topic matches in {h(n)}: {topic_line}</p>' if topic_line else ""))
            sj_path = "/locations/" + slugify(n)
            if sj_path in (getattr(self, "sj_hubs", None) or set()):
                intro += (f'<p class="small"><strong>Hiring in {h(n)}:</strong> <a href="{JOBS_BOARD_URL}{sj_path}">Startup jobs in {h(n)}</a> '
                          'on Startup Jobs USA, linked to official employer postings and updated daily.</p>')
            if s == "NY" and os.path.exists(os.path.join(DATA, "nyc-startups.json")):
                intro += '<p class="small"><strong>NYC startups:</strong> <a href="/established-startups/">Established Startups</a>, a list of New York City startups with industry, founders, stage, investors, and website.</p>'
            self.page(path, f"Startups in {n}: New Launches and Form D Filings",
                      self.crumbs_html(crumbs) + f'<h1>Startups in {h(n)}</h1>' + intro + self.filter_list(v, ["city", "ind", "type", "date"]),
                      desc=f"{len(v)} young startups in {n}: recent product launches and SEC Form D offering notices with a stated {n} place, with city, industry and date filters. Updated daily.",
                      crumbs_ld=crumbs, noindex=len(v) < STATE_INDEX_MIN)

    TOPIC_INTRO = {
        "healthcare": ("Emerging healthcare, biotech, and health technology companies: new SEC Form D filings in health care industry groups, "
                       "and product launches whose own name, tagline, or launch text uses health terms.",
                       "Listed when the Form D industry group is Biotechnology, Pharmaceuticals, Hospitals and Physicians, Health Insurance or Other Health Care; "
                       "when the launch source category is health; when the name or tagline contains a health term such as medical, clinical, patient, therapeutics or biotech; "
                       "or when a launch post uses at least two different health terms."),
        "fintech": ("New financial technology and financial services companies: product launches about payments, lending, accounting, crypto and similar, "
                    "plus Form D filers in banking, financial services and insurance industry groups. Investment vehicles such as funds, trusts and holding entities are left out.",
                    "Listed when the name or tagline uses a finance term (payments, lending, loans, banking, invoicing, accounting, payroll, crypto, insurtech and similar), "
                    "when the launch text says fintech or uses at least two finance terms, or when the Form D industry group is Other Banking and Financial Services, "
                    "Commercial Banking or Insurance. Names that look like funds, trusts, holdings or SPVs, and filings that claim the Investment Company Act 3(c) exclusion, are excluded."),
        "ai": ("Recently launched artificial intelligence products and companies, classified only from what they say about themselves.",
               "Listed when the launch source files it under AI; when the name or tagline contains AI, LLM, GPT, machine learning, generative, agentic or similar; "
               "when the launch post text uses those terms; or when the product website is on a .ai domain. Form D filings count only when the company name itself signals AI, "
               "because a Form D has no product description."),
    }

    def topic_hubs(self):
        for k, (path, short, title) in TOPIC_HUBS.items():
            v = self.topic[k]
            lead, method = self.TOPIC_INTRO[k]
            crumbs = [("Today", "/"), (f"{short} startups", path)]
            states = sorted({c["state"] for c in v if c.get("state")})
            st_links = " · ".join(f'<a href="/state/{s.lower()}/">{h(STATES.get(s, s))}</a>' for s in states
                                  if len(self.by_state.get(s, [])) >= STATE_INDEX_MIN)
            body = (self.crumbs_html(crumbs) + f'<p class="kicker">Topic hub · updated {fmt_date(self.run.date().isoformat(), False)}</p><h1>{h(title)}</h1>'
                    f'<p class="lead">{h(lead)}</p><p>{h(self.stats_html(v))}</p>'
                    f'<details class="card" style="margin:1rem 0"><summary><strong>How companies are classified</strong></summary><p class="small">{h(method)} '
                    "Each listing shows the reason it matched. Nothing is inferred beyond the record's own words.</p></details>"
                    + (f'<p class="small">By state: {st_links}</p>' if st_links else "")
                    + (f'<p class="small"><strong>Jobs:</strong> <a href="{JOBS_BOARD_URL}{SJ_TOPIC_JOBS[k][0]}">{h(SJ_TOPIC_JOBS[k][1])}</a> on Startup Jobs USA.</p>'
                       if k in SJ_TOPIC_JOBS and SJ_TOPIC_JOBS[k][0] in (getattr(self, "sj_hubs", None) or set()) else "")
                    + (self.filter_list(v, ["state", "ind", "type", "src", "date"], note=lambda c, k=k: "Why listed: " + c["topics"][k])
                       if v else "<p>No listings match this topic in the current build.</p>"))
            self.page(path, title, body,
                      desc=f"{len(v)} young US {short.lower()} startups from recent product launches and SEC Form D filings, with filters by state, industry, source and date. Updated daily.",
                      crumbs_ld=crumbs)

    def recently_funded(self):
        if not self.raises:
            latest = self.run.date().isoformat()
        else:
            latest = max(c["date"] for c in self.raises)
        cutoff = date.fromordinal(date.fromisoformat(latest).toordinal() - 29).isoformat()
        v = [c for c in self.raises if c["date"] >= cutoff]
        sold_any = [c for c in v if (amount_num(c.get("sold")) or 0) > 0]
        crumbs = [("Today", "/"), ("Recently funded", "/recently-funded/")]
        body = (self.crumbs_html(crumbs) + '<p class="kicker">Last 30 filing days</p><h1>Recently funded US startups</h1>'
                f'<p class="lead">Young US companies (formed within the last five years, per the filing) that filed a new SEC Form D between {fmt_date(cutoff, False)} and {fmt_date(latest, False)}. '
                "A Form D is a notice of an exempt securities offering. It does not prove a round closed, and the offering amount is not the amount raised. "
                f"Where a filing reports securities already sold, the listing says so. {len(sold_any)} of these {len(v)} filings report a nonzero amount sold as of filing; "
                'use the "Reports securities sold" filter to see only those.</p>'
                f'<p>{h(self.stats_html(v))}</p>'
                + self.filter_list(v, ["state", "ind", "sold", "date"]))
        self.page("/recently-funded/", "Recently Funded US Startups: New SEC Form D Offering Notices", body,
                  desc=f"{len(v)} young US companies with a new SEC Form D in the last 30 filing days; {len(sold_any)} report securities sold. Filter by state, industry and date. Form D is an offering notice, not proof of a closed round.",
                  crumbs_ld=crumbs)

    def roundup_summary(self, v, label):
        from collections import Counter
        nl = [c for c in v if is_launch(c)]
        nr = [c for c in v if is_raise(c)]
        p = [f"{label}: {len(nl)} product {'launch' if len(nl) == 1 else 'launches'} and {len(nr)} Form D {'filing' if len(nr) == 1 else 'filings'} in this directory."]
        if nr:
            st = Counter(STATES.get(c["state"], c["state"]) for c in nr if c.get("state")).most_common(3)
            if st:
                p.append(f"Form D filers listed business addresses in {len({c['state'] for c in nr if c.get('state')})} states, led by " + _join([f"{s} ({n})" for s, n in st]) + ".")
            ind = Counter(c["industry"] for c in nr if c.get("industry") not in ("", "Other", None)).most_common(3)
            if ind:
                p.append("The most common industry groups were " + _join([f"{i} ({n})" for i, n in ind]) + ".")
            amts = [c for c in nr if amount_num(c.get("amount")) is not None]
            if amts:
                top = max(amts, key=lambda c: amount_num(c["amount"]))
                sold = amount_num(top.get("sold"))
                p.append(f"{len(amts)} filings state a total offering amount; the largest stated offering is {money(top['amount'])} by {top['name']}"
                         + (f", which reports {money(sold)} sold as of filing." if sold and sold > 0 else "."))
            n_sold = sum(1 for c in nr if (amount_num(c.get("sold")) or 0) > 0)
            p.append(f"{n_sold} of the filings report securities sold so far.")
        if nl:
            src = Counter(source_label(c) for c in nl).most_common()
            p.append("Launch sources: " + _join([f"{s} ({n})" for s, n in src]) + ".")
            hn = [c for c in nl if c.get("points") and c.get("source") == "hn"]
            if hn:
                top = max(hn, key=lambda c: c["points"])
                p.append(f"The highest-scoring Hacker News launch was {clean_text(top['name'])} with {top['points']} points when recorded.")
        tc = {k: sum(1 for c in v if k in c.get("topics", {})) for k in TOPIC_HUBS}
        if any(tc.values()):
            p.append("Topic matches: " + _join([f"{TOPIC_HUBS[k][1]} ({n})" for k, n in tc.items() if n]) + ".")
        return " ".join(p)

    def roundups(self):
        weeks = {}
        for d in self.days:
            weeks.setdefault(iso_week(d), []).append(d)
        self.weeks = weeks
        wk_sorted = sorted(weeks, reverse=True)
        for i, wk in enumerate(wk_sorted):
            ds = sorted(weeks[wk], reverse=True)
            v = [c for d in ds for c in self.days[d]]
            start, end = week_bounds(wk)
            label = f"Week of {start.strftime('%B %-d')}–{end.strftime('%B %-d, %Y')}"
            path = f"/roundups/week/{wk}/"
            crumbs = [("Today", "/"), ("Roundups", "/roundups/"), (label, path)]
            hi = []
            hn = sorted([c for c in v if c.get("source") == "hn" and c.get("points")], key=lambda c: -c["points"])[:5]
            if hn:
                hi.append("<h2>Top Hacker News launches</h2><ul class=\"list\">" + "".join(
                    f'<li style="padding:.5rem 0"><a href="/company/{c["slug"]}/">{h(clean_text(c["name"]))}</a> <span class="small">{c["points"]} points · {fmt_date(c["date"], False)}</span></li>' for c in hn) + "</ul>")
            big = sorted([c for c in v if is_raise(c) and amount_num(c.get("amount")) is not None], key=lambda c: -amount_num(c["amount"]))[:5]
            if big:
                hi.append("<h2>Largest stated Form D offerings</h2><p class=\"small\">Offering amounts as stated on the filings, not amounts raised.</p><ul class=\"list\">" + "".join(
                    f'<li style="padding:.5rem 0"><a href="/company/{c["slug"]}/">{h(c["name"])}</a> <span class="small">{h(offering_sentence(c))} {h(place(c))}</span></li>' for c in big) + "</ul>")
            days_html = "".join(f'<li><a href="/archive/{d}/">{fmt_date(d)}</a> <span class="small">{len(self.days[d])} listings</span></li>' for d in ds)
            nav = []
            if i + 1 < len(wk_sorted):
                nav.append(f'<a href="/roundups/week/{wk_sorted[i + 1]}/">← Previous week</a>')
            if i > 0:
                nav.append(f'<a href="/roundups/week/{wk_sorted[i - 1]}/">Next week →</a>')
            body = (self.crumbs_html(crumbs) + f'<p class="kicker">Weekly roundup</p><h1>Startup roundup: {h(label)}</h1>'
                    f'<p class="lead">{h(self.roundup_summary(v, label))}</p>'
                    + "".join(hi) + f'<h2>Daily roundups this week</h2><ul class="list">{days_html}</ul>'
                    f'<h2>Every listing this week</h2>' + self.filter_list(v, ["state", "ind", "type", "date"])
                    + f'<p class="links" style="margin-top:1.5rem">{" ".join(nav)}</p>'
                    + f'<p class="small">Looking for work at a startup? See <a href="{JOBS_BOARD_URL}/">open startup jobs in the USA</a> and '
                      f'<a href="{JOBS_BOARD_URL}/locations/remote">remote startup jobs</a> on Startup Jobs USA.</p>')
            self.page(path, f"US Startup Roundup, {label}", body,
                      desc=self.roundup_summary(v, label)[:300], crumbs_ld=crumbs, lastmod=max(ds))
        rows_w = "".join(f'<li><a href="/roundups/week/{wk}/">Week of {week_bounds(wk)[0].strftime("%B %-d, %Y")}</a> '
                         f'<span class="small">{sum(len(self.days[d]) for d in weeks[wk])} listings</span></li>' for wk in wk_sorted)
        rows_d = "".join(f'<li><a href="/archive/{d}/">{fmt_date(d)}</a> <span class="small">{len(self.days[d])} listings</span></li>'
                         for d in sorted(self.days, reverse=True)[:30])
        latest = wk_sorted[0] if wk_sorted else None
        lead = self.roundup_summary([c for d in weeks[latest] for c in self.days[d]], "This week so far") if latest else ""
        crumbs = [("Today", "/"), ("Roundups", "/roundups/")]
        self.page("/roundups/", "Daily and Weekly US Startup Roundups",
                  self.crumbs_html(crumbs) + '<h1>Startup roundups</h1><p class="lead">Daily and weekly summaries of new US product launches and SEC Form D offering notices, '
                  f'generated from the records in this directory.</p><p>{h(lead)}</p>'
                  f'<div class="grid"><div><h2>Weekly roundups</h2><ul class="list">{rows_w}</ul></div><div><h2>Daily roundups</h2><ul class="list">{rows_d}</ul>'
                  '<p><a href="/archive/">Full daily archive</a></p></div></div>',
                  desc="Daily and weekly roundups of new US startup product launches and SEC Form D filings, with summaries generated from public records.",
                  crumbs_ld=crumbs)

    def hiring_page(self):
        crumbs = [("Today", "/"), ("Just announced hiring", "/startups-hiring/")]
        body = (
            self.crumbs_html(crumbs)
            + '<section id="listings">'
            + "<h1>Just Announced Hiring</h1>"
            + '<p class="lead">This directory does not keep its own jobs list. For current US startup roles, use Startup Jobs USA, a USA-only job board.</p>'
            + '<style>.sj-cta a.btn{display:inline-flex;align-items:center;justify-content:center;font-size:18px;font-weight:800;padding:16px 28px;border-radius:12px;min-height:52px;letter-spacing:-.01em;text-decoration:none}@media(max-width:720px){.sj-cta a.btn{width:100%;box-sizing:border-box;padding:18px 22px}}</style>'
            + f'<div class="sj-cta" style="border:1px solid #e6e8ec;background:#eff4ff;border-radius:16px;padding:18px 20px;margin:16px 0 18px"><strong style="display:block;font-size:18px;line-height:1.3">Get new startup jobs by email — free.</strong><span class="small" style="display:block;margin:6px 0 14px">One daily digest on days with new matches, from Startup Jobs USA. Confirm by email; unsubscribe any time.</span><a class="btn" href="{JOBS_BOARD_URL}/alerts?src=lt-hiring">Create a free job alert</a></div>'
            + f'<p><a class="btn" href="{JOBS_BOARD_URL}">Browse startup jobs</a></p>'
            + f'<p class="small">The board is at <a href="{JOBS_BOARD_URL}">{JOBS_BOARD_URL.replace("https://", "")}</a>. It lists startup jobs in the United States only. '
            "A listing in this directory, or a Form D filing, does not mean the company is hiring.</p>"
            + "<h2>Browse startup jobs by place and role</h2>"
            + '<p>Startup Jobs USA groups official openings from company hiring boards into hubs that refresh every day. Each hub links to the employer\'s own posting to apply.</p>'
            + f'<ul class="sj-hubs">{sj_hub_links()}</ul>'
            + "</section>"
        )
        self.page("/startups-hiring/", "Just Announced Hiring: Browse US Startup Jobs | LaunchedToday USA", body,
                  desc="Browse US startup jobs on Startup Jobs USA, a USA-only job board. LaunchedToday USA does not keep a separate jobs list.",
                  crumbs_ld=crumbs)

    def _inv_controls(self, paid):
        def sel(i, label):
            return f'<label class="inv-f"><span>{label}</span><select id="f-{i}"></select></label>'
        segs = ([("angels", "Angels (individuals and angel-group members)"), ("preseed", "Pre-seed"), ("proto", "Pre-seed / prototype / pre-revenue"), ("angelnet", "Angel networks")] if paid else
                [("proptech", "Real estate / Proptech"), ("legal", "Legal tech"), ("solo", "Solo-founder-friendly"), ("boot", "Bootstrapper-friendly"), ("preseed", "Pre-seed"), ("angels", "Individual angels")])
        segs += [("saas", "B2B SaaS"), ("legal", "Legal tech"), ("hr", "HR tech"), ("proptech", "Proptech"), ("fit", "$10K to $250K checks")] if paid else [("saas", "B2B SaaS"), ("hr", "HR tech"), ("fit", "$10K to $250K checks")]
        seen = set(); chips = ""
        for k, lab in segs:
            if k in seen: continue
            seen.add(k); chips += f'<button type="button" class="chip" data-seg="{k}" aria-pressed="false">{lab}</button>\n'
        sortlab = "Angels and pre-seed first" if paid else "Priority segments first"
        return f"""<div class="inv-seg" role="group" aria-label="Quick segments"><span class="small">Start here:</span>
{chips}</div>
<div class="inv-controls">
<label class="inv-f inv-q"><span>Search</span><input type="search" id="f-q" placeholder="Name, firm, title, city, state, sector, stage" autocomplete="off"></label>
<label class="inv-f"><span>Entity</span><select id="f-ent"><option value="">Firms and people</option><option value="Firm">Firm</option><option value="Person">Person</option></select></label>
{sel("ty", "Type")}{sel("rg", "Region")}{sel("st", "State")}{sel("geo", "Geographic focus")}
<label class="inv-f"><span>Invests pre-revenue</span><select id="f-pr"><option value="">Any</option><option value="Yes">Yes</option><option value="No">No</option><option value="Unknown">Unknown</option></select></label>
{sel("cs", "Published check size")}{sel("bg", "Background (where stated)")}
<label class="inv-f"><span>Sort</span><select id="f-sort"><option value="pri">{sortlab}</option><option value="az">A to Z</option><option value="st">State</option></select></label>
</div>
<fieldset class="inv-fs"><legend>Sector (pick any)</legend><div id="f-sec" class="chips"></div></fieldset>
<fieldset class="inv-fs"><legend>Stage (pick any)</legend><div id="f-stg" class="chips"></div></fieldset>
<div id="f-flags" class="inv-flags"></div>
<p class="inv-bar"><strong id="inv-count" aria-live="polite">Loading the directory…</strong> <button type="button" id="f-reset" class="btn-s">Reset filters</button>{' <button type="button" id="inv-export" class="btn-s btn-form" hidden>Download CSV</button>' if paid else ''}</p>
<ul id="inv-list" class="inv-list"></ul>
<p id="inv-empty" class="small" hidden>No investors match these filters. Try removing one.</p>
<p class="inv-morewrap"><button type="button" id="inv-more" class="btn-more" hidden>Show more</button></p>"""

    def _venture_investors_x_section(self):
        """Separate Venture investors on X section. Cards are inlined in the HTML so the list shows with no fetch."""
        src = os.path.join(DATA, "venture-investors-x.json")
        if not os.path.exists(src):
            return "", 0
        raw = open(src, encoding="utf-8").read()
        d = json.loads(raw)
        items = d["items"]
        self.write("/investors/x-investors.json", raw)
        n = len(items)
        updated = date.fromisoformat(d["updated"]).strftime("%B %-d, %Y")
        items_sorted = sorted(items, key=lambda i: (i.get("name") or "", i.get("handle") or ""))
        cards = "\n".join(self._xiv_card(i) for i in items_sorted)
        stg_order = ["Pre-seed", "Seed", "Series A", "Series B+"]
        stg_counts = {}
        for r in items:
            for s in r.get("stages") or []:
                if s:
                    stg_counts[s] = stg_counts.get(s, 0) + 1
        stg_keys = sorted(stg_counts, key=lambda a: (stg_order.index(a) if a in stg_order else 99, a))
        stg_opts = ['<option value="">All stages</option>'] + [
            f'<option value="{h(k)}">{h(k)} ({stg_counts[k]})</option>' for k in stg_keys
        ]
        json_blob = json.dumps({"items": items}, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
        html = (
            f'<section id="x-investors" class="hub-panel" role="tabpanel" aria-labelledby="tab-x-investors" hidden>\n'
            f'<h2 id="xiv-heading">Venture investors on X</h2>\n'
            f'<p class="lead">{n} venture investors relevant to US founders (firms, partners, and angels at pre-seed and seed firms, plus later stage firms that also back early companies), each with a verified X profile. Every link label is the full profile URL.</p>\n'
            f'<p class="inv-disc"><strong>Handles were checked with X public user lookup and kept only when the account exists and matches the person or firm.</strong> Last updated {updated}. Unmatched, suspended, missing, or ambiguous accounts were left out. Nothing here is guessed. Not investment advice and not an offer of securities. Built by {OWNER} of {BRAND}.</p>\n'
            f'<div class="inv-controls">\n'
            f'<label class="inv-f inv-q"><span>Search</span><input type="search" id="xiv-q" placeholder="Name, firm, stage, focus, or X URL" autocomplete="off"></label>\n'
            f'<label class="inv-f"><span>Listing</span><select id="xiv-ent"><option value="">Firms and people</option><option value="Firm">Firms</option><option value="Person">People</option></select></label>\n'
            f'<label class="inv-f"><span>Stage</span><select id="xiv-stg">{"".join(stg_opts)}</select></label>\n'
            f'</div>\n'
            f'<p class="inv-bar"><strong id="xiv-count" aria-live="polite">{n} of {n} investors match</strong> <button type="button" id="xiv-reset" class="btn-s">Reset filters</button></p>\n'
            f'<ul id="xiv-list" class="inv-list">\n{cards}\n</ul>\n'
            f'<p id="xiv-empty" class="small" hidden>No investors match these filters. Try removing one.</p>\n'
            '<script type="application/json" id="xiv-data">' + json_blob + '</script>\n'
            f'<p class="small">Want a correction or removal? Email <a href="mailto:{CONTACT_EMAIL}">{CONTACT_EMAIL}</a>.</p>\n'
            f'<p class="xiv-jump xiv-back"><a class="btn-s" href="#investors-top">Back to the top of this page</a> <a class="btn-s" href="#directory">US investor directory</a></p>\n'
            f'</section>'
        )
        return html, n

    def _xiv_card(self, i):
        """One Venture investors on X card, same markup the client filter script redraws."""
        typ = i.get("type") or ("Firm" if i.get("entity") == "Firm" else "Investor")
        parts = [f'<li class="inv-card"><div class="inv-h"><h3>{h(i.get("name") or "")}</h3><span class="tag t-type">{h(typ)}</span></div>']
        role = []
        if i.get("firm") and i["firm"] != i.get("name"):
            role.append(i["firm"])
        if i.get("focus"):
            role.append(i["focus"])
        if role:
            parts.append(f'<p class="inv-role">{h(". ".join(role))}</p>')
        tags = "".join(f'<span class="tag t-stg">{h(s)}</span>' for s in (i.get("stages") or []) if s)
        parts.append(f'<div class="inv-tags">{tags}</div>')
        url = i.get("url") or ""
        parts.append(
            f'<div class="inv-btns"><a class="btn-s xiv-url" href="{h(url)}" target="_blank" rel="noopener noreferrer nofollow">{h(url)}</a></div></li>'
        )
        return "".join(parts)

    def _investor_db_email_count(self, items=None):
        """Count of paid Investor Database listings that have a published email.

        Uses the contact-stripped flags in data/investors.json (has_em plus team_em),
        which are the in-repo projection of the paid D1 database. The addresses
        themselves are not in this file and must stay out of public HTML and JSON.
        This counts listings (a firm or person with an email, plus team members that
        exist only in the paid set), not unique addresses. Overlap with the 100 free
        funder emails cannot be measured exactly from public files, so callers must
        not phrase this as 'N more'.
        """
        if items is None:
            src = os.path.join(DATA, "investors.json")
            items = json.loads(open(src, encoding="utf-8").read())["items"]
        n = sum(1 for i in items if i.get("has_em")) + sum(i.get("team_em", 0) for i in items)
        if n < 1:
            raise SystemExit("investors.json has no has_em/team_em flags; cannot state an Investor Database email count")
        return n

    def _investor_db_line(self, n=None):
        if n is None:
            n = self._investor_db_email_count()
        return (f'<p class="hub-db" id="hub-db">{n:,} investors with a published email in the '
                f'<a href="/investor-database/">Investor Database</a>.</p>')

    def investors_page(self):
        """Free US investor directory: static shell, client-side filters over /investors/data.json. No emails or phones in public files."""
        src = os.path.join(DATA, "investors.json")
        if not os.path.exists(src):
            return
        raw = open(src, encoding="utf-8").read()
        d = json.loads(raw)
        items = d["items"]
        for i in items:
            if i.get("em") or i.get("ph") or i.get("es"):
                raise SystemExit("investors.json must not contain contact data (em/ph/es)")
        self.write("/investors/data.json", raw)
        self.inv_updated = d["updated"]
        updated = date.fromisoformat(d["updated"]).strftime("%B %-d, %Y")
        n = len(items)
        n_em = self._investor_db_email_count(items)
        x_section, n_x = self._venture_investors_x_section()
        f = self._funders_load()
        n_f, n_f_em = f["n"], f["n_with"]
        noscript = "<noscript><p>This directory needs JavaScript for search and filters. Listed investors: " + "; ".join(
            (f'<a href="{h(i["w"])}" rel="nofollow noopener">{h(i["n"])}</a>' if i["w"] else h(i["n"])) for i in items) + ".</p></noscript>"
        tabs = [("emails", f"With emails ({n_f_em:,})"), ("directory", f"Full directory ({n:,})")]
        if n_x:
            tabs.append(("x-investors", f"On X ({n_x:,})"))
        tabs_html = "".join(
            f'<a class="hub-tab" role="tab" id="tab-{k}" href="#{k}" aria-controls="{k}" aria-selected="{"true" if k == "emails" else "false"}">{lab}</a>'
            for k, lab in tabs)
        body = f"""<section id="listings"><h1 id="investors-top">US Investor Directory: VCs, Angels, and Funds for Early-Stage Founders</h1>
<div class="hub-tabs" id="hub-tabs" role="tablist" aria-label="Investor lists">{tabs_html}</div>
{self._investor_db_line(n_em)}
<noscript><style>.hub-panel[hidden]{{display:block}}</style></noscript>
<p class="lead">Three free lists of US investors for early-stage founders. <strong>With emails</strong> shows the {n_f_em} funders and angels that published an email on their own site, from a funders directory of {n_f:,} listings. <strong>Full directory</strong> has {n:,} US venture funds, accelerators, angel networks, and individual angels, tagged by sector, stage, location, check size, and whether they back pre-revenue or solo founders. <strong>On X</strong> lists {n_x} venture investors with verified X profile URLs.</p>
<section id="emails" class="hub-panel" role="tabpanel" aria-labelledby="tab-emails">
<h2>Funders with published emails</h2>
<p class="small">{n_f_em} of the {n_f:,} funders in the directory published an email on their own website. Each one links the page where it was found. Untick the box to browse all {n_f:,} listings. <a href="/funders/">Open this list as its own page</a>. For more published emails, see the paid <a href="/investor-database/">Investor Database</a>.</p>
{self._funders_disclaimer()}
{self._funders_app(True)}{f["noscript"]}
<p class="small">Want a correction or removal? Email <a href="mailto:{CONTACT_EMAIL}">{CONTACT_EMAIL}</a>. We remove any entry on request.</p>
</section>
<section id="directory" class="hub-panel" role="tabpanel" aria-labelledby="tab-directory" hidden>
<h2>Full US investor directory</h2>
<aside class="inv-cta"><p><strong>Need emails?</strong> The <a href="#emails">With emails tab</a> lists funders and angels with a published email, and the <a href="/funders/">funders directory</a> is the same list on its own page. The <a href="/investor-database/">Investor Database</a> is the paid set of published emails for {n_em:,} investors (firms, partners, angel-network leaders, and angels), plus CSV export. Emails and phone numbers are not shown in this directory.</p><p><a class="btn-s" href="#emails">See funders with emails</a> <a class="btn-more" href="/investor-database/">See the Investor Database</a></p></aside>
<p class="inv-disc"><strong>Compiled from public sources; verify before contacting.</strong> Last updated {updated}. Firm data comes from SEC Form ADV filings (firm name and main-office location) and from each firm&rsquo;s own website. Individual angels come from a public community list and their own sites. A field says &ldquo;Unknown&rdquo; or is blank when the firm does not state it. Nothing here is guessed. Individual angels&rsquo; locations are not published in our sources. Not investment advice and not an offer of securities. Built by {OWNER} of {BRAND}. See <a href="/about/">sources and method</a>.</p>
<div id="inv-app">
{self._inv_controls(False)}
</div>{noscript}
<p class="small">Pre-revenue, check size, and founder-fit notes quote the firm&rsquo;s own site and link the page. &ldquo;Unknown&rdquo; means the firm did not state it, not that the answer is no. Want a correction or removal? Email <a href="mailto:{CONTACT_EMAIL}">{CONTACT_EMAIL}</a>.</p>
</section>
{x_section}
</section>
<script src="/assets/funders.js?v={CSS_VERSION}" defer></script>
<script src="/assets/investors.js?v={CSS_VERSION}" defer></script>
<script src="/assets/venture-investors-x.js?v={CSS_VERSION}" defer></script>
<script src="/assets/investors-hub.js?v={CSS_VERSION}" defer></script>"""
        self.page("/investors/", "US Investor Directory: VCs, Angels, and Funds for Early-Stage Founders", body,
                  desc=f"US investor hub: {n_f_em} funders with published emails, a searchable directory of {n} US venture funds, accelerators, angel networks, and angels, and {n_x} venture investors with verified X profiles. Filter by sector, stage, state, and check size. Compiled from public sources.",
                  crumbs_ld=[("Home", "/"), ("Investors", "/investors/")], lastmod=max(d["updated"], HUB_LASTMOD))
        self.investor_database_page(d, n_em)

    def investor_database_page(self, d, n_em):
        """Paid Investor Database shell. All rows come from /api/investors/db after a server-side entitlement check; no data is in this HTML."""
        updated = date.fromisoformat(d["updated"]).strftime("%B %-d, %Y")
        body = f"""<h1>US Investor Database with Published Emails</h1>
<p class="lead">Search {n_em:,} US investors with a published email: individual angels, angel-network leaders, pre-seed and seed funds, and partners at venture firms. Filter by sector, stage, state, check size, pre-revenue policy, and background. Export to CSV.</p>
<p class="inv-disc"><strong>Compiled from public sources; verify before contacting.</strong> Last updated <span id="inv-updated">{updated}</span>. Every email was published by the investor on their own site or page (team, contact, or pitch pages, personal sites) and links to that page. Nothing is guessed or pattern-built, nothing comes from logged-in sites, and nothing comes from LinkedIn. Not investment advice and not an offer of securities. Built by {OWNER} of {BRAND}.</p>
<div id="inv-gate" class="inv-gate"><p id="inv-gate-msg">Checking your access…</p></div>
<section id="plans" class="inv-plans" aria-label="Plans">
<h2>Plans</h2>
<p class="small">Subscriptions are billed monthly in US dollars by Stripe and renew until you cancel. Cancel any time from Manage billing on this page.</p>
<div class="inv-plan-grid">
<div class="inv-plan"><h3>Free</h3><p class="price">$0</p><ul><li>Basic investor directory at <a href="/investors/">/investors/</a></li><li>Firms and angels with filters</li><li>A funders directory at <a href="/funders/">/funders/</a>, with published emails for 100 listings</li></ul><a class="btn-s" href="/funders/">Open the funders directory</a></div>
<div class="inv-plan"><h3>Investor Search</h3><p class="price">$19<span>/month</span></p><ul><li>Full database, including partners and angel-network leaders</li><li>Advanced search and filters</li><li>Emails shown as &ldquo;on file&rdquo;</li></ul><button type="button" class="btn-s btn-form" data-buy="inv_search">Choose Search</button></div>
<div class="inv-plan inv-plan-hi"><h3>Investor Contacts</h3><p class="price">$49<span>/month</span></p><ul><li>Everything in Search</li><li>Published emails and phones, with the source page for each</li><li>CSV export of any filtered list</li></ul><button type="button" class="btn-s btn-form" data-buy="inv_contacts">Choose Contacts</button></div>
<div class="inv-plan inv-plan-soon"><h3>Fundraising CRM</h3><p class="price">$99<span>/month</span></p><ul><li>Saved lists and investor alerts</li><li>Outreach tracker</li></ul><p class="small"><strong>Coming soon.</strong> Not for sale yet.</p></div>
</div>
<p class="msg" id="inv-buy-msg"></p>
</section>
<div id="inv-app" data-src="/api/investors/db" data-paid="1" hidden>
{self._inv_controls(True)}
</div>
<p class="small">Context: the University of New Hampshire&rsquo;s Center for Venture Research counted 445,535 active US angel investors in 2024 (<a href="https://paulcollege.unh.edu/sites/default/files/media/2025-12/FY%202024%20Analysis%20Report%20Final.pdf" rel="noopener">The Angel Market in 2024</a>). Most do not publish an email, so this database lists only those who do.</p>
<p class="small">Want a correction or removal? Email <a href="mailto:{CONTACT_EMAIL}">{CONTACT_EMAIL}</a>. We remove any entry on request.</p>
<script src="/assets/investors.js?v={CSS_VERSION}" defer></script><script src="/assets/investor-db.js?v={CSS_VERSION}" defer></script>"""
        self.page("/investor-database/", "US Investor Database with Published Emails (Angels, Pre-seed, VC Partners)", body,
                  desc=f"Paid database of {n_em:,} US investors with published emails: angels, angel networks, pre-seed funds, and VC partners. Filter by sector, stage, state, and check size, and export to CSV. Compiled from public sources.",
                  crumbs_ld=[("Home", "/"), ("Investors", "/investors/"), ("Investor Database", "/investor-database/")], lastmod=d["updated"])


    def _funders_load(self):
        """Validate data/funders.json once, write /funders/data.json, and return the numbers and shared HTML pieces used by /funders/ and the /investors/ hub."""
        if getattr(self, "_funders", None):
            return self._funders
        src = os.path.join(DATA, "funders.json")
        if not os.path.exists(src):
            raise SystemExit("data/funders.json is missing")
        raw = open(src, encoding="utf-8").read()
        d = json.loads(raw)
        items = d["items"]
        email_re = re.compile(r"^[A-Z0-9._%+\-]+@[A-Z0-9.\-]+\.[A-Z]{2,}$", re.I)
        seen_em = set()
        n_em = 0
        n_with = 0
        for i in items:
            if not (i.get("n") and i.get("w") and i.get("es")):
                raise SystemExit(f"funders.json item {i.get('id')} is missing name, website, or source link")
            ems = i.get("em") or []
            if ems:
                n_with += 1
            for em in ems:
                if not email_re.match(em.get("a") or "") or not (em.get("u") or "").startswith("http"):
                    raise SystemExit(f"funders.json item {i.get('id')} has a missing or invalid email or source URL")
                if em["a"].lower() in seen_em:
                    raise SystemExit(f"funders.json has a duplicate email: {em['a']}")
                seen_em.add(em["a"].lower())
                n_em += 1
            for u in i["es"]:
                if not (u or "").startswith("http"):
                    raise SystemExit(f"funders.json item {i.get('id')} has an invalid source URL")
        if n_em != 100 or n_with != 100:
            raise SystemExit(f"funders.json must include emails for exactly 100 listings, found {n_with} listings and {n_em} emails")
        # Public file must not contain any address beyond those 100.
        extra = re.findall(r"[A-Z0-9._%+\-]+@[A-Z0-9.\-]+\.[A-Z]{2,}", raw, re.I)
        if any(a.lower() not in seen_em for a in extra):
            raise SystemExit("funders.json contains an email that is not one of the 100 public addresses")
        self.write("/funders/data.json", raw)
        updated = date.fromisoformat(d["updated"]).strftime("%B %-d, %Y")
        n = len(items)
        n_firms = len({(i.get("f") or i["n"]).lower() for i in items})
        n_states = len({i["st"] for i in items if i.get("st")})
        firm_links = {}
        for i in items:
            firm_links.setdefault((i.get("f") or i["n"]), i["w"])
        noscript = "<noscript><p>This directory needs JavaScript for search and filters. Firms and investors listed: " + "; ".join(
            f'<a href="{h(w)}" rel="nofollow noopener">{h(nm)}</a>' for nm, w in sorted(firm_links.items(), key=lambda kv: kv[0].lower())) + ".</p></noscript>"
        self._funders = dict(d=d, n=n, n_em=n_em, n_with=n_with, n_firms=n_firms, n_states=n_states, updated=updated, noscript=noscript)
        return self._funders

    def _funders_app(self, only_emails):
        """Funders filter app markup (ids fd-*), driven by assets/funders.js. only_emails pre-checks the published-email filter."""
        f = self._funders_load()
        chk = " checked" if only_emails else ""
        return f"""<div id="fd-app" data-only-email="{1 if only_emails else 0}">
<div class="inv-controls">
<label class="inv-f inv-q"><span>Search</span><input type="search" id="fd-q" placeholder="Name, firm, focus, email, city, or state" autocomplete="off"></label>
<label class="inv-f"><span>Listing</span><select id="fd-ent"><option value="">Firms and people</option><option value="Firm">Firms</option><option value="Person">People at firms or angels</option></select></label>
<label class="inv-f"><span>Type</span><select id="fd-ty"><option value="">All types</option></select></label>
<label class="inv-f"><span>State</span><select id="fd-st"><option value="">All states</option></select></label>
</div>
<div class="inv-flags"><label class="chk"><input type="checkbox" id="fd-em"{chk}> Only listings with a published email ({f["n_with"]})</label></div>
<fieldset class="inv-fs"><legend>Sector (pick any)</legend><div id="fd-sec" class="chips"></div></fieldset>
<fieldset class="inv-fs"><legend>Stage (pick any)</legend><div id="fd-stg" class="chips"></div></fieldset>
<p class="inv-bar"><strong id="fd-count" aria-live="polite">Loading the directory…</strong> <button type="button" id="fd-reset" class="btn-s">Reset filters</button></p>
<ul id="fd-list" class="inv-list"></ul>
<p id="fd-empty" class="small" hidden>No funders match these filters. Try removing one.</p>
<p class="inv-morewrap"><button type="button" id="fd-more" class="btn-more" hidden>Show more</button></p>
</div>"""

    def _funders_disclaimer(self):
        f = self._funders_load()
        return f"""<p class="inv-disc"><strong>Compiled from public sources; verify before contacting.</strong> Last updated {f["updated"]}. Emails shown on this page were published on the firm or investor&rsquo;s own website and were found on the linked page when the list was checked. The remaining published emails are in the <a href="/investor-database/">Investor Database</a>, a paid product. Nothing is guessed, and nothing comes from logged-in sites, LinkedIn, or paid data tools used to invent an address. Only firms with a US location shown on their own site are listed. Follow anti-spam and consent laws if you write to anyone listed here. Not investment advice and not an offer of securities. Built by {OWNER} of {BRAND}. See <a href="/about/">sources and method</a>.</p>"""

    def funders_page(self):
        """US funders directory (own page). All listings are public; published emails appear only for 100 of them."""
        f = self._funders_load()
        d, n, n_em, n_firms, n_states = f["d"], f["n"], f["n_em"], f["n_firms"], f["n_states"]
        body = f"""{self.crumbs_html([("Today", "/"), ("Funders", "/funders/")])}
<h1>Directory of venture backed funders, with emails</h1>
<p class="lead">{n:,} listings from {n_firms:,} US venture funds, micro-VCs, accelerators, angel networks, and angels in {n_states} states and DC. Each listing has a name, firm, focus, website, and a link to the firm or investor&rsquo;s own page. Published emails are shown here for {n_em} of the listings. For the others, use Email in Investor Database. Search and filter by type, sector, stage, and state. This list is also the first tab of the <a href="/investors/">investors hub</a>.</p>
{self._investor_db_line()}
{self._funders_disclaimer()}
{self._funders_app(False)}{f["noscript"]}
<p class="small">Want a correction or removal? Email <a href="mailto:{CONTACT_EMAIL}">{CONTACT_EMAIL}</a>. We remove any entry on request.</p>
<script src="/assets/funders.js?v={CSS_VERSION}" defer></script>"""
        self.page("/funders/", "Directory of venture backed funders, with emails", body,
                  desc=f"Free, searchable US directory of {n:,} listings from {n_firms:,} venture funds, micro-VCs, accelerators, angel networks, and angels. Each listing has a name, firm, focus, website, and a source link. Published emails are shown for {n_em} listings; the rest are in the Investor Database. Compiled from public sources.",
                  crumbs_ld=[("Home", "/"), ("Funders", "/funders/")], lastmod=max(d["updated"], HUB_LASTMOD))

    def robots(self):
        self.write("/robots.txt", f"User-agent: *\nAllow: /\nDisallow: /api/\nDisallow: /app/\nDisallow: /login/\nDisallow: /register/\nDisallow: /reset/\nDisallow: /verify/\nDisallow: /app-data.json\n\nSitemap: {SITE_URL}/sitemap.xml\n")

    def filters_js(self):
        js = r"""(function(){document.querySelectorAll('[data-filter-list]').forEach(function(box){
var list=box.querySelector('ul.list');if(!list)return;var items=[].slice.call(list.children);
var sels=[].slice.call(box.querySelectorAll('select[data-key]'));var count=box.querySelector('.fcount');
sels.forEach(function(sel){var k=sel.dataset.key;if(k==='date'||k==='sold')return;var vals={};
items.forEach(function(li){var v=li.dataset[k];if(v)vals[v]=(vals[v]||0)+1});var keys=Object.keys(vals).sort();
keys.forEach(function(v){sel.add(new Option(v+' ('+vals[v]+')',v))});if(keys.length<2)sel.style.display='none';});
var latest=items.reduce(function(m,li){return li.dataset.date>m?li.dataset.date:m},'');
function back(n){var d=new Date(latest+'T12:00:00Z');d.setUTCDate(d.getUTCDate()-n+1);return d.toISOString().slice(0,10)}
function run(){var n=0,f={};sels.forEach(function(s){f[s.dataset.key]=s.value});
items.forEach(function(li){var ok=true;for(var k in f){var v=f[k];if(!v)continue;
if(k==='date'){if(li.dataset.date<back(+v))ok=false}else if(k==='sold'){if(li.dataset.sold!=='1')ok=false}else if(li.dataset[k]!==v)ok=false}
li.hidden=!ok;if(ok)n++});if(count)count.textContent=n+' of '+items.length+' listings shown';}
sels.forEach(function(s){s.addEventListener('change',run)});run();});})();
"""
        with open(os.path.join(OUT, "assets", "filters.js"), "w", encoding="utf-8") as f:
            f.write(js)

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
        return (f'<form action="/api/newsletter/subscribe" method="POST" style="max-width:28rem" referrerpolicy="origin">'
                f'<input type="hidden" name="_subject" value="LaunchedToday signup ({source})"><input type="hidden" name="_template" value="table">'
                f'<input type="hidden" name="_captcha" value="false"><input type="hidden" name="source" value="{source}">'
                f'<input type="hidden" name="_next" value="{SITE_URL}/subscribe/thanks/">'
                f'<div class="hidden" aria-hidden="true"><label>Leave this empty<input type="text" tabindex="-1" autocomplete="off" name="_honey"></label></div>'
                f'<label for="email-{source}"><strong>Email</strong></label><input id="email-{source}" type="email" name="email" required autocomplete="email" placeholder="you@company.com">'
                f'<p><button type="submit">Get the daily list</button></p>'
                f'<p class="small">Free. No account and no payment. The address you type is used only to send the daily list once it starts.</p></form>')

    def collect_founders(self):
        """People named as related persons on Form D filings already in this build. No invented names."""
        by_key = {}
        for c in self.raises:
            for o in c.get("officers") or []:
                raw = o.get("name") or ""
                if is_entity_officer(raw):
                    continue
                nm = officer_display_name(raw)
                if not nm or len(nm) < 2:
                    continue
                key = re.sub(r"[^a-z0-9]+", " ", nm.lower()).strip()
                if not key:
                    continue
                rec = by_key.setdefault(key, {"name": nm, "roles": set(), "companies": [], "last": c["date"], "key": key})
                rec["roles"].update(o.get("roles") or [])
                rec["companies"].append({
                    "slug": c["slug"], "name": c["name"], "date": c["date"],
                    "state": c.get("state") or "", "city": c.get("city") or "",
                    "industry": c.get("industry") or "",
                    "roles": list(o.get("roles") or []),
                })
                if c["date"] > rec["last"]:
                    rec["last"] = c["date"]
                    rec["name"] = nm
        used = {}
        founders = []
        for key, rec in sorted(by_key.items(), key=lambda kv: kv[1]["name"].lower()):
            base = slugify(rec["name"]) or "founder"
            slug = base
            n = 2
            while slug in used:
                slug = f"{base}-{n}"
                n += 1
            used[slug] = True
            rec["slug"] = slug
            rec["roles"] = sorted(rec["roles"])
            rec["companies"].sort(key=lambda x: x["date"], reverse=True)
            founders.append(rec)
        key_to_slug = {rec["key"]: rec["slug"] for rec in founders}
        for c in self.raises:
            for o in c.get("officers") or []:
                if is_entity_officer(o.get("name") or ""):
                    continue
                nm = officer_display_name(o.get("name"))
                k = re.sub(r"[^a-z0-9]+", " ", (nm or "").lower()).strip()
                if k in key_to_slug:
                    o["slug"] = key_to_slug[k]
        self.founders = founders

    def founders_pages(self):
        founders = getattr(self, "founders", [])
        letters = sorted({(f["name"][:1] or "#").upper() if f["name"][:1].isalpha() else "#" for f in founders})
        letter_nav = "".join(f'<a class="letter" href="#letter-{h(L)}">{h(L)}</a>' for L in letters)
        groups = {}
        for f in founders:
            L = (f["name"][:1] or "#").upper() if f["name"][:1].isalpha() else "#"
            groups.setdefault(L, []).append(f)
        blocks = []
        for L in letters:
            lis = []
            for f in groups[L]:
                n = len(f["companies"])
                roles = ", ".join(f["roles"])
                first = f["companies"][0] if f["companies"] else {}
                loc = place({"city": first.get("city"), "state": first.get("state")})
                loc_bit = f" · {h(loc)}" if loc else ""
                lis.append(
                    f'<li data-state="{h(first.get("state") or "")}" data-role="{h(roles)}" data-letter="{h(L)}">'
                    f'<h3><a href="/founders/{h(f["slug"])}/">{h(f["name"])}</a></h3>'
                    f'<p class="meta">{h(roles)} · {n} {"filing" if n == 1 else "filings"} in this directory{loc_bit}</p></li>'
                )
            blocks.append(f'<h2 id="letter-{h(L)}">{h(L)}</h2><ul class="list">{"".join(lis)}</ul>')
        crumbs = [("Today", "/"), ("Founders", "/founders/")]
        body = (
            self.crumbs_html(crumbs)
            + f'<p class="kicker">Public records · {len(founders)} people</p>'
            + "<h1>Startup Founders Directory</h1>"
            + '<p class="lead">People named as related persons on SEC Form D filings already in this directory: executive officers, directors, and promoters, using the labels the filing itself uses. '
            "Company entities named as related persons are left out. Names, roles, and companies are copied from those filings. Nothing here is invented. "
            "Launch posts in this directory do not include a structured founder field, so they are not used as a source. Home addresses are not published, even when a filing includes them. "
            "A Form D is a notice of an exempt securities offering, not proof that a raise closed.</p>"
            + (f'<p class="links" aria-label="Jump to a letter">{letter_nav}</p>' if founders else "<p>No named individuals are in the current filings.</p>")
            + "".join(blocks)
        )
        self.page("/founders/", "Startup Founders Directory: Officers Named on SEC Form D Filings", body,
                  desc=f"{len(founders)} people named as executive officers, directors, or promoters on recent US SEC Form D filings, copied from the public record. Updated daily.",
                  crumbs_ld=crumbs)
        for f in founders:
            self.founder_page(f)

    def founder_page(self, f):
        crumbs = [("Today", "/"), ("Founders", "/founders/"), (f["name"], f"/founders/{f['slug']}/")]
        n = len(f["companies"])
        roles = ", ".join(f["roles"])
        states = sorted({STATES.get(c["state"], c["state"]) for c in f["companies"] if c.get("state")})
        lead = (
            f'{h(f["name"])} is named as {h(roles) or "a related person"} on {n} SEC Form D {"filing" if n == 1 else "filings"} in this directory. '
            "The name, roles, and companies below are copied from those filings. This page does not add a biography, a job title beyond the filing, or a contact method."
        )
        lis = []
        for c in f["companies"]:
            loc = place({"city": c.get("city"), "state": c.get("state")})
            role = ", ".join(c.get("roles") or [])
            bits = [x for x in [role, loc, fmt_date(c["date"], False), c.get("industry") or ""] if x]
            lis.append(f'<li><h3><a href="/company/{h(c["slug"])}/">{h(c["name"])}</a></h3><p class="meta">{h(" · ".join(bits))}</p></li>')
        where = f" Filings in this list list business addresses in {_join(states)}." if states else ""
        body = (
            self.crumbs_html(crumbs)
            + f'<p class="kicker">From SEC Form D</p><h1>{h(f["name"])}</h1>'
            + f'<p class="lead">{lead}{h(where)}</p>'
            + f'<h2>{"Filing" if n == 1 else "Filings"} in this directory</h2><ul class="list">{"".join(lis)}</ul>'
            + '<p class="small">Issuer phone numbers, when a filing lists one, appear on the company page and, for signed-in Pro accounts, in the app. They are the issuer\'s number as filed, not a personal number we found elsewhere.</p>'
        )
        ld = [{
            "@type": "Person",
            "name": f["name"],
            "url": f"{SITE_URL}/founders/{f['slug']}/",
            "description": f'{f["name"]} is named as {roles or "a related person"} on {n} SEC Form D filing{"s" if n != 1 else ""} in the LaunchedToday USA directory.',
            "affiliation": [{"@type": "Organization", "name": c["name"], "url": f"{SITE_URL}/company/{c['slug']}/"} for c in f["companies"][:20]],
        }]
        last = max((c["date"] for c in f["companies"]), default=None)
        self.page(f"/founders/{f['slug']}/", f'{f["name"]}: Officer Named on SEC Form D Filings', body,
                  desc=f'{f["name"]} is named as {roles or "a related person"} on {n} SEC Form D filing{"s" if n != 1 else ""} in this US directory. Names and roles come from the filings.',
                  crumbs_ld=crumbs, ld=ld, lastmod=last)

    def write_app_data(self):
        companies = []
        for c in self.companies:
            companies.append({
                "id": c.get("id"), "slug": c.get("slug"), "name": c.get("name"),
                "type": "launch" if is_launch(c) else "raise", "date": c.get("date"),
                "state": c.get("state") or "", "city": c.get("city") or "",
                "industry": c.get("industry") or "", "source": c.get("source") or "",
                "cik": c.get("cik") or "", "year": c.get("year") or "",
                "entity_type": c.get("entity_type") or "", "jurisdiction": c.get("jurisdiction") or "",
                "website": c.get("website") or "", "url": c.get("url") or "",
                "filing_index": c.get("filing_index") or "",
                "amount": c.get("amount") or "", "sold": c.get("sold") or "",
                "exemptions": c.get("exemptions") or [], "securities": c.get("securities") or [],
                "revenue": c.get("revenue") or "", "first_sale": c.get("first_sale") or "",
                "phone": c.get("phone") or "", "email": c.get("email") or "",
                "officers": [{"name": officer_display_name(o.get("name")) or o.get("name"), "roles": o.get("roles") or [], "slug": o.get("slug") or ""}
                             for o in (c.get("officers") or [])],
            })
        founders = [{"slug": f["slug"], "name": f["name"], "roles": f["roles"], "companies": f["companies"]} for f in getattr(self, "founders", [])]
        self.write("/app-data.json", json.dumps({"generated": self.run.strftime("%Y-%m-%d"), "companies": companies, "founders": founders}, separators=(",", ":")))

    def pricing_body(self):
        return (
            '<section id="plans">'
            '<p class="kicker">Plans</p>'
            "<h1>Free to read, paid tools if you need them</h1>"
            '<p class="lead">The public directory, including company pages and the founders directory, stays free and open to search engines. '
            "Paid plans add saved searches, CSV export, digest preferences, full Form D details in the app, public contact fields from the filings, and API access on Pro. "
            "A free account is free forever, with no card, no trial and no expiry. "
            "Annual billing is 10 months' price (two months free). Payments are processed by Stripe. Email delivery of digests is off.</p>"
            '<div class="plans">'
            '<div class="plan"><h2>Free</h2><div class="price">$0</div><p class="small">The public site</p>'
            "<ul><li>Read the launches, Form D filings (Just Raised), state and industry hubs, and founders directory</li>"
            "<li>Three saved searches if you create a free account</li><li>No CSV export, digest preferences, or API</li></ul>"
            '<a class="btn outline" href="/signup">Create a free account</a></div>'
            '<div class="plan"><h2>Plus</h2><div class="price">$19<span class="small">/month</span></div><p class="small">$190 a year</p>'
            "<ul><li>Everything in Free</li><li>25 saved searches</li><li>CSV export, up to 500 rows</li>"
            "<li>Daily or weekly digest preferences by industry, state, or keyword (email is off until delivery is turned on)</li></ul>"
            '<a class="btn outline" href="/signup">Sign up free</a></div>'
            '<div class="plan feat"><h2>Pro</h2><div class="price">$39<span class="small">/month</span></div><p class="small">$390 a year</p>'
            "<ul><li>Everything in Plus</li><li>Full Form D details and filing history in the app and API</li>"
            "<li>Issuer phone and email where the public record lists them, labeled as such</li>"
            "<li>API access, 1,000 requests a day</li><li>CSV export up to 5,000 rows</li></ul>"
            '<a class="btn" href="/signup">Sign up free</a></div></div>'
            '<p class="small" style="margin-top:1.5rem">Prices are set below Crunchbase Pro, which was $49 per user per month when billed annually '
            "($99 month-to-month) on Crunchbase's published pages as of September 2026. This directory covers only US public records "
            "(SEC Form D and public launch posts), not a global commercial database, so Plus is $19 and Pro is $39. "
            "PitchBook and CB Insights are enterprise tools with quote-only pricing, typically far higher, and are a different category. "
            "Plus is $19 a month and Pro is $39 a month, with yearly billing at 10 months' price (two months free). Those prices are approved.</p>"
            '<p class="small">A Form D is a notice of an exempt securities offering, not proof that a raise closed. '
            "Contact fields are copied from the public filing or launch post when they are present. They are not skip-traced. "
            "Not investment advice and not an offer of securities.</p>"
            "</section>"
        )

    def app_pages(self):
        crumbs = [("Today", "/"), ("Pricing", "/pricing/")]
        self.page("/pricing/", "Pricing: Free, Plus and Pro", self.crumbs_html(crumbs) + self.pricing_body(),
                  desc="LaunchedToday USA plans: the public US startup directory stays free. Plus is $19 a month for saved searches, CSV export and digest preferences. Pro is $39 a month for full Form D history, public contact fields, and API access. Free account, no card.",
                  crumbs_ld=crumbs)
        self.page("/login/", "Sign in",
                  '<section id="account"><h1>Sign in</h1><p class="lead">Use the email and password for your LaunchedToday USA account.</p>'
                  '<form class="authbox" id="f">'
                  '<label for="email">Email</label><input id="email" name="email" type="email" autocomplete="username" required>'
                  '<label for="password">Password</label><input id="password" name="password" type="password" autocomplete="current-password" required>'
                  '<p class="msg" id="msg"></p><p><button type="submit">Sign in</button></p>'
                  '<p class="small"><a href="/signup">Create an account</a>. Free forever, no card.</p></form></section>'
                  '<script>function nextUrl(){const n=new URLSearchParams(location.search).get("next")||"";return /^\\/[a-z0-9]/i.test(n)?n:"/app/"}const f=document.getElementById("f"),msg=document.getElementById("msg");'
                  'f.onsubmit=async e=>{e.preventDefault();msg.textContent="";'
                  'const r=await fetch("/api/auth/login",{method:"POST",headers:{"content-type":"application/json"},credentials:"same-origin",body:JSON.stringify({email:f.email.value,password:f.password.value})});'
                  'const d=await r.json().catch(()=>({}));if(!r.ok){msg.textContent=d.error||"Could not sign in.";return;}location.href=nextUrl();};</script>',
                  noindex=True)
        self.page("/register/", "Create an account",
                  '<section id="account"><h1>Create an account</h1>'
                  '<p class="lead">The public directory stays free to read. A free account is free forever: no card, no trial and no expiry. Your free account includes the daily list of new US startups by email. Upgrade any time for more.</p>'
                  '<form class="authbox" id="f">'
                  '<label for="email">Email</label><input id="email" name="email" type="email" autocomplete="username" required>'
                  '<label for="password">Password</label><input id="password" name="password" type="password" autocomplete="new-password" minlength="10" required>'
                  '<p class="small">At least 10 characters.</p>'
                  '<p><label><input type="checkbox" name="accept_terms" required> I agree to the <a href="/terms/">Terms</a> and <a href="/privacy/">Privacy Policy</a>.</label></p>'
                  '<p class="msg" id="msg"></p><p><button type="submit">Create account</button></p>'
                  '<p class="small">Already have an account? <a href="/login/#account">Sign in</a>.</p></form></section>'
                  '<script>function nextUrl(){const n=new URLSearchParams(location.search).get("next")||"";return /^\\/[a-z0-9]/i.test(n)?n:"/app/"}const f=document.getElementById("f"),msg=document.getElementById("msg");const e0=new URLSearchParams(location.search).get("email");if(e0&&f&&f.email)f.email.value=e0;'
                  'f.onsubmit=async e=>{e.preventDefault();msg.textContent="";'
                  'const r=await fetch("/api/auth/register",{method:"POST",headers:{"content-type":"application/json"},credentials:"same-origin",body:JSON.stringify({email:f.email.value,password:f.password.value,accept_terms:f.accept_terms.checked})});'
                  'const d=await r.json().catch(()=>({}));if(!r.ok){msg.textContent=d.error||"Could not create the account.";return;}location.href=nextUrl();};</script>',
                  noindex=True)
        self.page("/app/", "Your workspace",
                  '<h1>Your workspace</h1><p class="lead" id="status">Loading your account…</p><p class="links" id="nav"></p><div id="out"></div>'
                  '<script src="/assets/app.js" defer></script>',
                  noindex=True)
        self.page("/reset/", "Reset password",
                  '<h1>Reset your password</h1>'
                  '<p class="lead">Email delivery is off, so a reset link cannot be sent yet. If you already have a token from a test, paste it below.</p>'
                  '<form class="authbox" id="f"><label for="token">Reset token</label><input id="token" name="token">'
                  '<label for="password">New password</label><input id="password" name="password" type="password" minlength="10">'
                  '<p class="msg" id="msg"></p><p><button type="submit">Set new password</button></p></form>'
                  '<script>const q=new URLSearchParams(location.search);if(q.get("t"))document.getElementById("token").value=q.get("t");'
                  'const f=document.getElementById("f"),msg=document.getElementById("msg");'
                  'f.onsubmit=async e=>{e.preventDefault();const r=await fetch("/api/auth/reset",{method:"POST",headers:{"content-type":"application/json"},credentials:"same-origin",body:JSON.stringify({token:f.token.value,password:f.password.value})});'
                  'const d=await r.json().catch(()=>({}));msg.textContent=r.ok?"Password updated. You can sign in.":(d.error||"Could not reset the password.");};</script>',
                  noindex=True)
        self.page("/verify/", "Confirm email",
                  '<h1>Confirm your email</h1><p class="lead" id="msg">Checking…</p>'
                  '<script>(async()=>{const t=new URLSearchParams(location.search).get("t")||"";'
                  'const r=await fetch("/api/auth/verify",{method:"POST",headers:{"content-type":"application/json"},credentials:"same-origin",body:JSON.stringify({token:t})});'
                  'const d=await r.json().catch(()=>({}));document.getElementById("msg").textContent=r.ok?"Email confirmed. You can use your account.":(d.error||"This link is invalid or has expired.");})();</script>',
                  noindex=True)

    def static_pages(self):
        self.page("/about/", "About the data", f"""<h1>About the data</h1>
<p class="lead">LaunchedToday USA is a daily directory of young US startups that just launched a product, and young US companies that just filed to raise money. {OWNER} of {BRAND} runs it as a side project. The pages are built from public records, and every listing links back to the record it came from. A scheduled job refreshes the site every morning.</p>
<h2>Just launched and Form D filings are not the same thing</h2>
<p>Just launched lists public product launch announcements. New Form D filings lists new SEC Form D filings. A Form D is a notice of an exempt securities offering. It is not a product launch, not a birth announcement, and it does not say the raise closed, or how much was actually raised, beyond what the filing itself states. Amounts appear on this site only when the filing states them.</p>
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
<h2>Startup Founders Directory</h2>
<p>The founders directory lists people named as related persons on Form D filings already on this site, using the name and role the filing states (executive officer, director, or promoter). Company entities on that list are left out. Launch posts here do not include a structured founder field, so they are not used as a source. No biography is written, and home addresses are not published.</p>
<h2>Funders directory</h2>
<p>The funders directory at <a href="/funders/">/funders/</a> lists US venture funds, accelerators, angel networks, and individual angels. Each listing has a name, firm, focus, website, and a link to the firm or investor&rsquo;s own page. Published emails are shown on that page for 100 listings. The other published emails are in the paid <a href="/investor-database/">Investor Database</a>. Nothing is guessed.</p>
<h2>Contact details</h2>
<p>Phone numbers and business addresses are copied from the issuer block of Form D. Officer and director names are copied from the related-person list, with the role the filing states. Their street addresses are not published here, because those lines are often a home. Email addresses are included only when a generic company inbox, such as hello@ or info@, is written in a launch post. The site does not guess an email from a person's name.</p>
<h2>What a date means</h2>
<p>The date on a Form D listing is the day the filing became public. The SEC daily index is published after the US business day, so a Tuesday filing usually appears here on Wednesday morning. The date on a launch listing is the day of the public announcement, in US Eastern time. Launches are kept for {LAUNCH_RETENTION_DAYS} days and Form D filings for {RETENTION_DAYS} days.</p>
<h2>New companies, just merged, and just acquired</h2>
<p>New companies lists newly registered LLCs, corporations, limited partnerships, and nonprofits from free official state data only. Florida uses the official Sunbiz daily files, the same public data path New Business Lead Alerts uses. Colorado, New York, Connecticut, Oregon, and Pennsylvania are included from those states' official open-data portals, whose terms allow reuse. Washington is not included, because the Secretary of State withdrew the corporations data extract and no longer offers a free programmatic bulk feed. Street addresses and individual owner names are not published in this section. A short link to <a href="https://newbusinessleadalerts.com">Get daily alerts</a> points to New Business Lead Alerts for people who want a fuller alert product.</p>
<p>Just merged and Just acquired are built from SEC EDGAR full-text search and filing archives: 8-K Item 2.01 completed acquisitions, 8-K merger agreements, Form 425, Form S-4, DEFM14A, and SC TO-T. Each deal page names the parties when the filing does, quotes a short summary from the filing only, and links to the official record. Nothing is invented.</p>
<p>These three sections are refreshed by the same morning GitHub Actions job that rebuilds the rest of the site and deploys to Cloudflare Pages. They do not depend on a local computer or on Grok Bot.</p>
<h2>Fair access</h2>
<p>EDGAR is a public-domain record of the US government. Automated reads send the user agent LaunchedTodayUSA {CONTACT_EMAIL} and stay at or below 4 requests per second, under the SEC limit of 10. Hacker News is read through the public Algolia search API. Lobsters, FoundrList, and YStartUps are read through the official public feeds named above. State open-data portals are read through their official JSON APIs. Florida Sunbiz daily files are read over HTTPS from the Division of Corporations official data-download host.</p>""")
        self.page("/advertise/", "Advertise or sponsor this site", f"""<h1>Advertise or sponsor this site</h1>
<p class="lead">LaunchedToday USA is a daily directory of young US startups that just launched a product or just filed a Form D offering notice. If you want to reach founders and the people who work with them, email {OWNER} at {CONTACT_EMAIL}. There is no checkout on the site. He will quote a rate.</p>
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
<h2>Accounts and paid plans</h2>
<p>If you create an account, we store the email and a hashed password you choose, a session cookie, any saved searches or digest preferences you set, API key hashes, and billing status. Paid plans are billed by Stripe. Stripe sees the email and the payment details you enter on Stripe's checkout page. Card numbers are not stored on this site. Email delivery of digests is off until it is turned on; until then, preferences are stored but no digest is sent. You can delete your account from the signed-in workspace.</p>
<p>The accounts service runs on Cloudflare Workers and stores account data in a Cloudflare D1 database.</p>
<h2>Public records</h2>
<p>Company names, business addresses, phone numbers, and officer names on the fundraising listings come from public SEC filings. Launch names, descriptions, and links come from public Hacker News, Lobsters, FoundrList, or YStartUps posts. We copy them. We do not sell a contact list from this site.</p>
<p>The funders directory shows contact emails for 100 listings, only when the firm or investor already published the address on their own website, and links to that page. The other published emails are in the paid Investor Database. Those addresses are public facts, not a license to send unlawful marketing.</p>
<h2>Ads and sponsorships</h2>
<p>The site does not currently show third-party advertising network ads. Paid featured listings and sponsorships, if any, are sold by email and are labeled. Empty ad slots are left blank until a listing or a network ID is set.</p>
<p>If third-party ads are added later, this policy will be updated before they go live, and the following will apply.</p>
<p>Third party vendors, including Google, use cookies to serve ads based on a user's prior visits to this website or other websites. Google's use of advertising cookies enables it and its partners to serve ads to users based on their visit to this site and/or other sites on the Internet. Users may opt out of personalized advertising by visiting <a href="https://adssettings.google.com">Google Ads Settings</a>, or by visiting <a href="https://www.aboutads.info">aboutads.info</a>.</p>
<p>If other ad vendors serve ads here, their names and opt-out links will be added to this page.</p>
<h2>Children</h2>
<p>This site is not directed at children under 13, and we do not knowingly collect personal information from them.</p>
<h2>Changes</h2>
<p>If this policy changes, the new text will be posted on this page. Last revised December 5, 2026.</p>
<h2>Contact</h2>
<p>Email {OWNER} at <a href="mailto:{CONTACT_EMAIL}">{CONTACT_EMAIL}</a>.</p>""")
        self.page("/terms/", "Terms of use", f"""<h1>Terms of use</h1>
<p class="lead">These terms apply to the LaunchedToday USA website and paid tools. They are not legal advice. They may change; the date below is the latest revision.</p>
<h2>The service</h2>
<p>The public directory lists young US companies from public product-launch posts and SEC Form D filings. A Form D is a notice of an exempt securities offering. It is not proof that a company just launched, that a raise closed, or that an amount was received, beyond what the filing itself states. Listings are not investment advice and are not an offer to sell securities.</p>
<p>Names, roles, addresses, and phone numbers come from those public records. We do not invent facts. We may leave out a record, shorten a page, or correct an obvious copy error.</p>
<h2>Accounts</h2>
<p>You must be at least 18, and provide a real email and a password you keep private. A new account is free forever on the Free plan, with no card, no trial and no expiry, unless you buy Plus or Pro. You may delete your account at any time from the workspace.</p>
<h2>Paid plans</h2>
<p>Plus and Pro are billed by Stripe, monthly or yearly. Yearly billing is 10 months' price. Fees, if any, are non-refundable except where the law requires otherwise. You can cancel from the billing portal; access continues until the end of the paid period.</p>
<h2>Investor Database</h2>
<p>The Investor Database is a separate monthly subscription ($19 Search, $49 Contacts) billed by Stripe in US dollars. It renews each month until you cancel from Manage billing on the Investor Database page; access continues until the end of the paid period. Fees are non-refundable except where the law requires otherwise. It is not included in the free plan, Plus or Pro. The emails and details are compiled from public sources that the investor or firm published; verify before contacting, follow anti-spam and consent laws, do not resell or republish the data, and do not share your login.</p>
<p>A funders directory is available without a subscription at <a href="/funders/">/funders/</a>. It shows published emails for 100 listings. The other published emails are in the Investor Database described above.</p>
<h2>Acceptable use</h2>
<p>Do not try to break the site, scrape it in a way that overloads it, share an account or API key, or use contact details from a filing to send unlawful marketing, including calls or texts that the federal Do Not Call rules or similar consent laws would not allow. Public-record phone numbers are issuer numbers as filed, not a license to contact someone.</p>
<h2>No warranty</h2>
<p>The site is provided as is. Filings can be late, incomplete, or amended. We are not liable for decisions you make from this information, or for downtime, to the extent the law allows.</p>
<h2>Contact</h2>
<p>Questions go to {OWNER} at <a href="mailto:{CONTACT_EMAIL}">{CONTACT_EMAIL}</a>. Last revised December 4, 2026.</p>""")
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
        self.robots()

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
                '<title>Not found · LaunchedToday USA</title><link rel="stylesheet" href="/assets/site.css?v=' + CSS_VERSION + '">' + GA_TAG + '<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=ca-pub-7183370548251120" crossorigin="anonymous"></script><meta name="google-adsense-account" content="ca-pub-7183370548251120">' + '</head><body><main><div class="wrap">'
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
out.innerHTML='<p class="small">'+res.length+(res.length===300?'+':'')+' results</p><ul class="list">'+res.map(x=>'<li style="padding:.75rem 0"><a href="/company/'+x.s+'/"><strong>'+esc(x.n)+'</strong></a> <span class="small">'+(x.t==='launch'?'Just launched':'Form D filing')+' · '+esc(x.c)+(x.c?', ':'')+esc(x.st)+' · '+esc(x.i)+' · '+x.d+'</span></li>').join('')+'</ul>';}
[q,st,ind].forEach(e=>e&&e.addEventListener('input',run));run();})();
</script>"""
        self.page("/search/", "Search", '<h1>Search</h1><p><input type="search" id="q" placeholder="Company, product, city, or officer name"></p><div id="out" class="small">Loading…</div>' + js)
        self.page("/browse/", "Browse New Websites and Companies Launched Today USA | LaunchedToday USA",
                  '<h1>Browse new websites and companies launched today in the USA</h1>'
                  '<p class="lead">Filter new websites launched today and new companies launched today in the USA by state, industry, or name. Just launched and New Form D filings also have their own pages.</p>'
                  '<h2>New registrations, mergers, and acquisitions</h2>'
                  '<p>Official state registrations and recent SEC deal filings have their own directories: '
                  '<a href="/new-companies/">New companies</a>, '
                  '<a href="/just-merged/">Just merged</a>, and '
                  '<a href="/just-acquired/">Just acquired</a>.</p>'
                  + self.newest_profiles_html(16, "Newest company profiles")
                  + '<h2>Filter the directory</h2>'
                  '<div style="display:grid;gap:.5rem;grid-template-columns:repeat(auto-fit,minmax(12rem,1fr))"><input type="search" id="q" placeholder="Name"><select id="st"><option value="">All states</option></select><select id="ind"><option value="">All industries</option></select></div>'
                  '<div id="out">Loading the directory…</div>' + js,
                  desc="Browse new websites launched today and new companies launched today in the USA. Filter the free directory by name, state, or industry.")

    # ---------- NYC startups (The New York Startup Map, added Dec 19, 2026) ----------
    def nyc_startups_page(self):
        """Static, crawlable directory of NYC startups from data/nyc-startups.json. Rebuilt on every run, so daily refreshes keep it."""
        # Moved Dec 27, 2026: the NYC startups are listed in the homepage Established Startups section.
        # /nyc-startups/ redirects there (static/_worker.js), so this page is no longer written.
        return
        src = os.path.join(DATA, "nyc-startups.json")
        if not os.path.exists(src):
            return
        d = json.loads(open(src, encoding="utf-8").read())
        items = [i for i in d.get("items") or [] if i.get("name")]
        if not items:
            return
        from collections import Counter
        inds = Counter(i.get("industry") or "" for i in items if i.get("industry"))
        stages = Counter(i.get("stage") or "" for i in items if i.get("stage"))
        n_vc = sum(1 for i in items if i.get("vc") == "Yes")
        n_em = sum(1 for i in items if i.get("email"))
        stage_order = ["Pre-Seed", "Seed", "Series A", "Series B", "Series C", "Growth"]

        def opts(counter, label, order=None):
            keys = [k for k in order if k in counter] if order else sorted(counter, key=str.lower)
            return f'<option value="">{label}</option>' + "".join(f'<option value="{h(k)}">{h(k)} ({counter[k]})</option>' for k in keys)

        lis = []
        for i in items:
            name, web = h(i["name"]), h(i.get("website") or "")
            title = f'<a href="{web}" rel="nofollow noopener" target="_blank">{name}</a>' if web else name
            meta = " · ".join(h(x) for x in ["New York City", i.get("industry"), i.get("stage"),
                                             "VC backed" if i.get("vc") == "Yes" else ("Not VC backed" if i.get("vc") == "No" else "")] if x)
            bits = []
            if i.get("founders"):
                bits.append(f'<strong>Founders:</strong> {h(i["founders"])}')
            if web:
                bits.append(f'<strong>Website:</strong> <a href="{web}" rel="nofollow noopener" target="_blank">{h(re.sub(r"^https?://(www\.)?", "", i["website"]).rstrip("/"))}</a>')
            if i.get("email"):
                bits.append(f'<strong>Company email:</strong> <a href="mailto:{h(i["email"])}">{h(i["email"])}</a>')
            if i.get("backed_by"):
                bits.append(f'<strong>Backed by:</strong> {h(i["backed_by"])}')
            extra = ""
            if i.get("existing"):
                extra = f'<p class="small">Also on LaunchedToday USA: <a href="{h(i["existing"])}">Form D filing page for {name}</a></p>'
            search = " ".join(str(i.get(k) or "") for k in ("name", "industry", "founders", "website", "backed_by", "stage")).lower()
            lis.append(f'<li data-ind="{h(i.get("industry") or "")}" data-stage="{h(i.get("stage") or "")}" data-vc="{h(i.get("vc") or "")}" data-t="{h(search)}">'
                       f'<h3>{title}</h3><p class="meta">{meta}</p>'
                       + (f'<p class="small">{" · ".join(bits)}</p>' if bits else "") + extra + "</li>")
        n = len(items)
        top_inds = ", ".join(f"{h(k)} ({v})" for k, v in inds.most_common(3))
        controls = f"""<div data-nyc-filter><div class="filters">
<label class="sr" for="nyc-q">Search NYC startups</label><input type="search" id="nyc-q" placeholder="Search name, founder, investor, or website" autocomplete="off">
<select id="nyc-ind" data-key="ind" aria-label="All industries">{opts(inds, "All industries")}</select>
<select id="nyc-stage" data-key="stage" aria-label="All stages">{opts(stages, "All stages", stage_order)}</select>
<select id="nyc-vc" data-key="vc" aria-label="VC backed"><option value="">VC backed: any</option><option value="Yes">VC backed ({n_vc})</option><option value="No">Not VC backed ({n - n_vc})</option></select>
</div><p class="small fcount" aria-live="polite">{n} startups</p>
<ul class="list" id="nyc-list">{"".join(lis)}</ul></div>
<script>(function(){{var box=document.querySelector('[data-nyc-filter]');if(!box)return;var items=[].slice.call(box.querySelectorAll('#nyc-list>li'));
var q=document.getElementById('nyc-q'),sels=[].slice.call(box.querySelectorAll('select[data-key]')),count=box.querySelector('.fcount');
function run(){{var words=(q.value||'').toLowerCase().split(/\\s+/).filter(Boolean),n=0;items.forEach(function(li){{var ok=true,t=li.dataset.t||'';
for(var i=0;ok&&i<words.length;i++)if(t.indexOf(words[i])<0)ok=false;
sels.forEach(function(s){{if(s.value&&li.dataset[s.dataset.key]!==s.value)ok=false}});li.hidden=!ok;if(ok)n++}});
count.textContent=n+' of '+items.length+' startups shown';}}
q.addEventListener('input',run);sels.forEach(function(s){{s.addEventListener('change',run)}});}})();</script>"""
        crumbs = [("Today", "/"), ("States", "/states/"), ("New York", "/state/ny/"), ("NYC startups", "/nyc-startups/")]
        body = (self.crumbs_html(crumbs) + '<p class="kicker">New York City startup directory</p><h1>NYC Startups</h1>'
                f'<p class="lead">{n} startups based in New York City, with industry, founders, funding stage, investors, website, and company email where listed. '
                f'{n_vc} are marked VC backed, and {n_em} list a company email. The largest industries are {top_inds}. '
                'Search by name, founder, investor, or website, or filter by industry, stage, and VC backing.</p>'
                '<p class="small">Source: The New York Startup Map, added Dec 19, 2026. Details are shown as listed in that source and can change. '
                'These listings are separate from the SEC Form D filings and launch posts elsewhere on this site. '
                'See also <a href="/state/ny/">Startups in New York</a>.</p>'
                + controls +
                f'<p class="small">Want a correction or removal? Email <a href="mailto:{CONTACT_EMAIL}">{CONTACT_EMAIL}</a>.</p>')
        ld = [{"@type": "ItemList", "name": "NYC Startups", "numberOfItems": n,
               "itemListElement": [{"@type": "ListItem", "position": k + 1, "name": i["name"], **({"url": i["website"]} if i.get("website") else {})}
                                   for k, i in enumerate(items)]}]
        self.page("/nyc-startups/", "NYC Startups: New York City Startup Directory", body,
                  desc=f"{n} New York City startups with industry, founders, funding stage, investors, website, and company email where listed. Search and filter by industry, stage, and VC backing.",
                  ld=ld, crumbs_ld=crumbs, lastmod=d.get("updated") or "2026-12-19")

    def sitemap(self):
        """sitemap.xml with lastmod; becomes a sitemap index with sitemap-N.xml files above 45,000 URLs."""
        ts = self.run.strftime("%Y-%m-%d")
        urls = list(dict.fromkeys(u for u in self.urls if u not in self.noindex))
        rows = [f"<url><loc>{h(SITE_URL + u)}</loc><lastmod>{self.lastmod.get(u, ts)}</lastmod></url>\n" for u in urls]
        head = '<?xml version="1.0" encoding="UTF-8"?>\n'
        if len(rows) <= SITEMAP_MAX_URLS:
            self.write("/sitemap.xml", head + '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "".join(rows) + "</urlset>\n")
        else:
            parts = []
            for i in range(0, len(rows), SITEMAP_MAX_URLS):
                name = f"/sitemap-{i // SITEMAP_MAX_URLS + 1}.xml"
                self.write(name, head + '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "".join(rows[i:i + SITEMAP_MAX_URLS]) + "</urlset>\n")
                parts.append(name)
            self.write("/sitemap.xml", head + '<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                       + "".join(f"<sitemap><loc>{SITE_URL}{n}</loc><lastmod>{ts}</lastmod></sitemap>\n" for n in parts) + "</sitemapindex>\n")
        self.sitemap_count = len(rows)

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
