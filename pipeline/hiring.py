"""Verify careers pages for listed companies. Standard library only.

A company is marked verified only when one of these real HTTP checks passes:
  1. Its own homepage links to an applicant tracking system board (Greenhouse, Lever, Ashby, Workable,
     Breezy, BambooHR, Recruitee, SmartRecruiters, Wellfound, Y Combinator jobs) and that board answers 200.
  2. Its own homepage links to a careers/jobs page on its own domain, and that page answers 200 with
     careers wording.
  3. A /careers or /jobs page on its own domain answers 200, was not redirected away to another page,
     is not a copy of the homepage (single-page apps answer 200 for every path), and has careers wording
     in its title or headings.

Results are cached in data/hiring-cache.json so the daily job checks only a few new or stale domains per run,
at most one request per second, with a short timeout and a User-Agent that names a contact address.
"""
import hashlib
import os
import re
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from html import unescape
from urllib.parse import urljoin, urlparse

from common import CONTACT_EMAIL, DATA, load_json, save_json

CACHE_PATH = os.path.join(DATA, "hiring-cache.json")
UA = f"LaunchedTodayUSA careers-page check (+https://launchedtodayusa.com/startups-hiring/; {CONTACT_EMAIL})"
TIMEOUT = 10
MAX_BYTES = 1_500_000
MIN_INTERVAL = 1.0
VERIFIED_TTL_DAYS = 30
NEGATIVE_TTL_DAYS = 30
ERROR_TTL_DAYS = 7

# Hosts that are platforms, not a company's own domain. A careers check there says nothing about the company.
PLATFORM_HOSTS = (
    "github.com", "gitlab.com", "bitbucket.org", "github.io", "gitlab.io", "vercel.app", "netlify.app", "pages.dev",
    "workers.dev", "herokuapp.com", "fly.dev", "onrender.com", "replit.app", "repl.co", "glitch.me", "itch.io",
    "steampowered.com", "apple.com", "google.com", "youtube.com", "youtu.be", "x.com", "twitter.com", "medium.com",
    "substack.com", "notion.site", "notion.so", "npmjs.com", "pypi.org", "crates.io", "huggingface.co", "vercel.com",
    "producthunt.com", "ycombinator.com", "lobste.rs", "foundrlist.com", "ystartups.com", "reddit.com", "linkedin.com",
    "facebook.com", "instagram.com", "tiktok.com", "discord.gg", "discord.com", "chromewebstore.google.com",
    "addons.mozilla.org", "marketplace.visualstudio.com", "wordpress.com", "blogspot.com", "framer.website",
    "webflow.io", "carrd.co", "gumroad.com", "streamlit.app", "web.app", "firebaseapp.com", "sourceforge.net",
    "codeberg.org", "sr.ht", "arxiv.org", "wikipedia.org", "bsky.app",
)

ATS_PATTERNS = [
    re.compile(r"^https?://(boards|job-boards)\.greenhouse\.io/[A-Za-z0-9_-]+", re.I),
    re.compile(r"^https?://jobs\.lever\.co/[A-Za-z0-9_.-]+", re.I),
    re.compile(r"^https?://jobs\.ashbyhq\.com/[A-Za-z0-9_.%-]+", re.I),
    re.compile(r"^https?://apply\.workable\.com/[A-Za-z0-9_-]+", re.I),
    re.compile(r"^https?://[A-Za-z0-9-]+\.breezy\.hr", re.I),
    re.compile(r"^https?://[A-Za-z0-9-]+\.bamboohr\.com/(careers|jobs)", re.I),
    re.compile(r"^https?://[A-Za-z0-9-]+\.recruitee\.com", re.I),
    re.compile(r"^https?://(jobs|careers)\.smartrecruiters\.com/[A-Za-z0-9_-]+", re.I),
    re.compile(r"^https?://wellfound\.com/company/[A-Za-z0-9_-]+/jobs", re.I),
    re.compile(r"^https?://(www\.)?ycombinator\.com/companies/[A-Za-z0-9_-]+/jobs", re.I),
]
CAREER_PATH = re.compile(r"^/(careers?|jobs|join-us|join|work-with-us|hiring|open-roles|positions)(/|\.html?)?$", re.I)
# A careers page names itself as one in its <title> or <h1>. "Jobs" alone is not enough (news sites and forums
# have job-board sections), so it also needs hiring wording on the page and no "post a job" form.
STRONG_HEAD = re.compile(r"\b(careers?|join (us|our team|the team)|work (with|at) us|we'?re hiring|now hiring|open (roles|positions)|jobs at)\b", re.I)
JOBS_HEAD = re.compile(r"\bjobs\b", re.I)
HIRING_BODY = re.compile(r"\b(join (our|the) team|we'?re hiring|open (roles|positions)|apply now|benefits)\b", re.I)
JOB_BOARD = re.compile(r"\bpost a job\b", re.I)

_last = [0.0]


def own_host(website):
    """Return the company's own host for a website URL, or '' for platforms and non-http links."""
    try:
        u = urlparse(website or "")
    except ValueError:
        return ""
    if u.scheme not in ("http", "https") or not u.hostname:
        return ""
    host = u.hostname.lower()
    if re.fullmatch(r"[\d.]+", host):
        return ""
    bare = host[4:] if host.startswith("www.") else host
    for p in PLATFORM_HOSTS:
        if bare == p or bare.endswith("." + p):
            return ""
    return host


def _base(host):
    return host[4:] if host.startswith("www.") else host


def _same_site(a, b):
    a, b = _base(a or ""), _base(b or "")
    return a == b or a.endswith("." + b) or b.endswith("." + a)


def _get(url):
    wait = _last[0] + MIN_INTERVAL - time.monotonic()
    if wait > 0:
        time.sleep(wait)
    _last[0] = time.monotonic()
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/html,application/xhtml+xml",
                                               "Accept-Encoding": "identity"})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            body = r.read(MAX_BYTES)
            return r.status, r.geturl(), body.decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, url, ""
    except Exception:
        return 0, url, ""


def _hrefs(page, base_url):
    out = []
    for m in re.finditer(r"""<a\b[^>]*?href\s*=\s*["']([^"'#]+)["']""", page, re.I):
        try:
            out.append(urljoin(base_url, unescape(m.group(1).strip())))
        except ValueError:
            continue
    return out


def _title_and_heads(page):
    bits = re.findall(r"<(title|h1)\b[^>]*>(.*?)</\1>", page, re.I | re.S)
    return " ".join(re.sub(r"<[^>]+>", " ", unescape(t)) for _, t in bits)


def _fingerprint(page):
    text = re.sub(r"\s+", " ", re.sub(r"<script.*?</script>|<[^>]+>", " ", page, flags=re.S | re.I)).strip()
    return hashlib.sha1(text.encode("utf-8", "replace")).hexdigest(), len(text)


def check_host(host):
    home_url = f"https://{host}/"
    status, final, home = _get(home_url)
    if status != 200 or not home:
        return {"status": "error" if status in (0, 429) or status >= 500 else "none", "detail": f"homepage HTTP {status}"}
    final_host = urlparse(final).hostname or host
    links = _hrefs(home, final)
    home_fp = _fingerprint(home)
    # 1) ATS board linked from the homepage
    for link in links:
        if any(p.match(link) for p in ATS_PATTERNS):
            s, f, _ = _get(link)
            if s == 200:
                return {"status": "verified", "url": f, "method": "ATS job board linked from the company homepage"}
            break
    # 2) Careers link on the company's own domain, found on the homepage
    candidates = []
    for link in links:
        u = urlparse(link)
        if u.hostname and _same_site(u.hostname, final_host) and CAREER_PATH.match(u.path or ""):
            candidates.append((link, "careers page linked from the company homepage", False))
            break
    # 3) Guessed /careers and /jobs on the own domain
    for path in ("/careers", "/jobs"):
        candidates.append((f"https://{final_host}{path}", f"{path} page on the company's own domain", True))
    seen = set()
    for url, method, strict in candidates[:3]:
        if url in seen:
            continue
        seen.add(url)
        s, f, page = _get(url)
        if s != 200 or not page:
            continue
        fu = urlparse(f)
        if not fu.hostname:
            continue
        if any(p.match(f) for p in ATS_PATTERNS):
            return {"status": "verified", "url": f, "method": "careers link redirects to an ATS job board"}
        if not _same_site(fu.hostname, final_host) or not CAREER_PATH.match(fu.path or ""):
            continue
        if _fingerprint(page) == home_fp:
            continue
        heads = _title_and_heads(page)
        text = re.sub(r"<script.*?</script>|<style.*?</style>|<[^>]+>", " ", page[:300000], flags=re.S | re.I)
        if JOB_BOARD.search(text):
            continue
        if not (STRONG_HEAD.search(heads) or (JOBS_HEAD.search(heads) and HIRING_BODY.search(text))):
            continue
        return {"status": "verified", "url": f, "method": method}
    return {"status": "none", "detail": "no careers page found"}


def _fresh(entry, now):
    try:
        checked = datetime.fromisoformat(entry["checked"])
    except (KeyError, ValueError):
        return False
    ttl = {"verified": VERIFIED_TTL_DAYS, "none": NEGATIVE_TTL_DAYS}.get(entry.get("status"), ERROR_TTL_DAYS)
    return now - checked < timedelta(days=ttl)


def verify(companies, max_checks=None, log=print):
    """Check up to max_checks new or stale company domains. Returns {host: cache entry}."""
    if max_checks is None:
        max_checks = int(os.environ.get("HIRING_MAX_CHECKS", "25"))
    cache = load_json(CACHE_PATH, {})
    now = datetime.now(timezone.utc)
    hosts = []
    for c in companies:
        host = own_host(c.get("website"))
        if host and host not in hosts:
            hosts.append(host)
    todo = [x for x in hosts if not _fresh(cache.get(x, {}), now)]
    done = 0
    for host in todo[:max(0, max_checks)]:
        try:
            res = check_host(host)
        except Exception as e:  # never break the build on a network oddity
            res = {"status": "error", "detail": type(e).__name__}
        res["checked"] = now.replace(microsecond=0).isoformat()
        cache[host] = res
        done += 1
    if done:
        save_json(CACHE_PATH, cache)
    verified = sum(1 for x in hosts if cache.get(x, {}).get("status") == "verified")
    log(f"Careers check: {done} domains checked this run, {len(todo) - done} still pending, {verified} verified of {len(hosts)} company domains")
    return cache
