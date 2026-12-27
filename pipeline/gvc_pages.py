"""Global VC Connect public directory pages for LaunchedToday USA.

Built from data/global-vc-connect.json on every site build, so daily refreshes keep the pages.
Public listing contacts only. Does not unlock paid investor emails.
"""
import json
import os
import re
from collections import Counter, defaultdict
from html import escape as h

DATA_NAME = "global-vc-connect.json"
LETTERS = ["0-9"] + [chr(c) for c in range(ord("a"), ord("z") + 1)] + ["other"]


def _letter_label(letter):
    if letter == "0-9":
        return "0-9"
    if letter == "other":
        return "Other"
    return letter.upper()


def _letter_path(kind, letter):
    slug = "0-9" if letter == "0-9" else letter
    return f"/global-vc-connect/{kind}/{slug}/"


def _display_url(url):
    return re.sub(r"^https?://(www\.)?", "", url or "").rstrip("/")


def _place(item):
    if item.get("location"):
        return item["location"]
    bits = [item.get("city"), item.get("region"), item.get("country")]
    return ", ".join(x for x in bits if x)


def _listing_html(item):
    name = h(item["name"])
    web = item.get("website") or ""
    title = f'<a href="{h(web)}" rel="nofollow noopener" target="_blank">{name}</a>' if web else name
    meta_bits = []
    if item["kind"] == "investor" and item.get("investor_type"):
        meta_bits.append(item["investor_type"])
    elif item["kind"] == "startup":
        meta_bits.append("Startup")
    for key in ("sector", "stage"):
        if item.get(key):
            meta_bits.append(item[key])
    place = _place(item)
    if place:
        meta_bits.append(place)
    if item.get("founded"):
        meta_bits.append("Founded " + item["founded"])
    bits = []
    if item.get("founders"):
        bits.append(f'<strong>Founders:</strong> {h(item["founders"])}')
    if item.get("people"):
        bits.append(f'<strong>People named in filings:</strong> {h(item["people"])}')
    if web:
        bits.append(f'<strong>Website:</strong> <a href="{h(web)}" rel="nofollow noopener" target="_blank">{h(_display_url(web))}</a>')
    if item.get("linkedin"):
        bits.append(f'<strong>LinkedIn:</strong> <a href="{h(item["linkedin"])}" rel="nofollow noopener" target="_blank">LinkedIn</a>')
    for email in item.get("emails") or []:
        if "globalvcconnect" in email.lower():
            continue
        bits.append(f'<strong>Email:</strong> <a href="mailto:{h(email)}">{h(email)}</a>')
    for phone in item.get("phones") or []:
        digits = re.sub(r"\D", "", phone)
        if digits.endswith("919109185469"):
            continue
        bits.append(f'<strong>Phone:</strong> <a href="tel:{h(phone)}">{h(phone)}</a>')
    if item.get("ticket"):
        bits.append(f'<strong>Ticket size:</strong> {h(item["ticket"])}')
    if item.get("form_d"):
        bits.append(f'<strong>Form D filing:</strong> {h(item["form_d"])}')
    if item.get("offering") and item["offering"].lower() != "not stated in the filing":
        bits.append(f'<strong>Offering amount:</strong> {h(item["offering"])}')
    if item.get("profile"):
        bits.append(f'<strong>Source:</strong> <a href="{h(item["profile"])}" rel="nofollow noopener" target="_blank">Global VC Connect profile</a>')
    search = " ".join([
        item.get("name") or "",
        item.get("founders") or "",
        item.get("people") or "",
        item.get("website") or "",
        item.get("linkedin") or "",
        " ".join(item.get("emails") or []),
        item.get("sector") or "",
        place,
        item.get("investor_type") or "",
    ]).lower()
    return (
        f'<li data-t="{h(search)}"><h3>{title}</h3>'
        + (f'<p class="meta">{h(" · ".join(meta_bits))}</p>' if meta_bits else "")
        + (f'<p class="small">{" · ".join(bits)}</p>' if bits else "")
        + "</li>"
    )


def _letter_nav(kind, letters_present, current=None):
    links = []
    for letter in LETTERS:
        if letter not in letters_present:
            continue
        label = _letter_label(letter)
        href = _letter_path(kind, letter)
        if letter == current:
            links.append(f'<strong>{h(label)}</strong>')
        else:
            links.append(f'<a href="{href}">{h(label)}</a>')
    return '<p class="small">Browse by name: ' + " · ".join(links) + "</p>"


def _filter_script(noun):
    return f"""<script>(function(){{var box=document.querySelector('[data-gvc-filter]');if(!box)return;var items=[].slice.call(box.querySelectorAll('ul.list>li'));
var q=document.getElementById('gvc-q'),count=box.querySelector('.fcount');
function run(){{var words=(q.value||'').toLowerCase().split(/\\s+/).filter(Boolean),n=0;items.forEach(function(li){{var ok=true,t=li.dataset.t||'';
for(var i=0;ok&&i<words.length;i++)if(t.indexOf(words[i])<0)ok=false;li.hidden=!ok;if(ok)n++}});
count.textContent=n+' of '+items.length+' {noun} shown';}}
q.addEventListener('input',run);}})();</script>"""


def add_gvc_pages(site):
    from common import CONTACT_EMAIL, DATA

    src = os.path.join(DATA, DATA_NAME)
    if not os.path.exists(src):
        return
    data = json.loads(open(src, encoding="utf-8").read())
    items = [i for i in data.get("items") or [] if i.get("name")]
    if not items:
        return

    by_kind = {"startups": [], "investors": []}
    for item in items:
        if item.get("kind") == "investor":
            by_kind["investors"].append(item)
        else:
            by_kind["startups"].append(item)

    def stats(rows):
        return {
            "n": len(rows),
            "emails": sum(1 for i in rows if i.get("emails")),
            "websites": sum(1 for i in rows if i.get("website")),
            "linkedin": sum(1 for i in rows if i.get("linkedin")),
            "founders": sum(1 for i in rows if i.get("founders")),
            "people": sum(1 for i in rows if i.get("people")),
            "phones": sum(1 for i in rows if i.get("phones")),
        }

    all_stats = stats(items)
    updated = data.get("updated") or "2026-12-27"
    source_note = (
        '<p class="small">Source: the public Global VC Connect directory at '
        '<a href="https://globalvcconnect.com/" rel="nofollow noopener" target="_blank">globalvcconnect.com</a>, '
        "added Dec 27, 2026. Details are shown as the public listing showed them and can change. "
        "Listing emails and phones are included only when the public page showed them. "
        "Global VC Connect's own support contact is not a listing contact. "
        "These listings are separate from the SEC Form D filings and launch posts elsewhere on this site, "
        "and they do not unlock paid Investor Database emails.</p>"
    )

    # Hub
    crumbs = [("Today", "/"), ("Global VC Connect directory", "/global-vc-connect/")]
    kind_links = []
    for kind, label in (("startups", "Startups"), ("investors", "Investors")):
        st = stats(by_kind[kind])
        kind_links.append(
            f'<li><a href="/global-vc-connect/{kind}/">{label}</a> '
            f'<span class="small">({st["n"]} listings, {st["websites"]} websites, {st["linkedin"]} LinkedIn, '
            f'{st["founders"]} with founder names, {st["people"]} with people named in filings, '
            f'{st["emails"]} listing emails)</span></li>'
        )
    body = (
        site.crumbs_html(crumbs)
        + '<p class="kicker">Public directory</p><h1>Global VC Connect directory</h1>'
        + f'<p class="lead">{all_stats["n"]} public startup and investor listings from Global VC Connect, '
        + f'with website, LinkedIn, founder names, people named in filings, and listing email or phone where the public page showed one. '
        + f'{all_stats["websites"]} list a website, {all_stats["linkedin"]} list LinkedIn, '
        + f'{all_stats["founders"]} name founders, {all_stats["people"]} name people in filings, '
        + f'and {all_stats["emails"]} show a listing email.</p>'
        + '<ul class="list">' + "".join(kind_links) + "</ul>"
        + source_note
        + f'<p class="small">Want a correction or removal? Email <a href="mailto:{CONTACT_EMAIL}">{CONTACT_EMAIL}</a>.</p>'
    )
    site.page(
        "/global-vc-connect/",
        "Global VC Connect Directory: Startups and Investors",
        body,
        desc=f'{all_stats["n"]} public Global VC Connect startup and investor listings with website, LinkedIn, founders, and other contact details the public pages showed.',
        crumbs_ld=crumbs,
        lastmod=updated,
    )

    for kind, label, noun in (("startups", "Startups", "startups"), ("investors", "Investors", "investors")):
        rows = by_kind[kind]
        grouped = defaultdict(list)
        for item in rows:
            grouped[item.get("letter") or "0-9"].append(item)
        present = [letter for letter in LETTERS if grouped.get(letter)]
        st = stats(rows)
        crumbs = [
            ("Today", "/"),
            ("Global VC Connect directory", "/global-vc-connect/"),
            (label, f"/global-vc-connect/{kind}/"),
        ]
        letter_items = "".join(
            f'<li><a href="{_letter_path(kind, letter)}">{h(_letter_label(letter))}</a> '
            f'<span class="small">({len(grouped[letter])})</span></li>'
            for letter in present
        )
        body = (
            site.crumbs_html(crumbs)
            + f'<p class="kicker">Global VC Connect directory</p><h1>Global VC Connect {label.lower()}</h1>'
            + f'<p class="lead">{st["n"]} public {noun} from Global VC Connect. '
            + f'{st["websites"]} list a website, {st["linkedin"]} list LinkedIn, '
            + f'{st["founders"]} name founders, {st["people"]} name people in filings, '
            + f'and {st["emails"]} show a listing email. Choose a letter to browse.</p>'
            + _letter_nav(kind, set(present))
            + f'<ul class="list">{letter_items}</ul>'
            + source_note
            + f'<p class="small">Want a correction or removal? Email <a href="mailto:{CONTACT_EMAIL}">{CONTACT_EMAIL}</a>.</p>'
        )
        site.page(
            f"/global-vc-connect/{kind}/",
            f"Global VC Connect {label}",
            body,
            desc=f'{st["n"]} public Global VC Connect {noun}, grouped by name, with website, LinkedIn, and other public contact details.',
            crumbs_ld=crumbs,
            lastmod=updated,
        )

        for letter in present:
            group = grouped[letter]
            label_letter = _letter_label(letter)
            crumbs = [
                ("Today", "/"),
                ("Global VC Connect directory", "/global-vc-connect/"),
                (label, f"/global-vc-connect/{kind}/"),
                (label_letter, _letter_path(kind, letter)),
            ]
            lis = "".join(_listing_html(i) for i in group)
            controls = f"""<div data-gvc-filter>
<label class="sr" for="gvc-q">Search these {noun}</label>
<input type="search" id="gvc-q" placeholder="Search name, founder, website, or contact" autocomplete="off">
<p class="small fcount" aria-live="polite">{len(group)} {noun}</p>
<ul class="list">{lis}</ul></div>
""" + _filter_script(noun)
            body = (
                site.crumbs_html(crumbs)
                + f'<p class="kicker">Global VC Connect {label.lower()}</p>'
                + f"<h1>Global VC Connect {label.lower()}: {h(label_letter)}</h1>"
                + f'<p class="lead">{len(group)} public {noun} whose names start with {h(label_letter)}, from Global VC Connect. '
                + "Website, LinkedIn, founder names, people named in filings, and any listing email or phone the public page showed are included.</p>"
                + _letter_nav(kind, set(present), current=letter)
                + controls
                + source_note
                + f'<p class="small">Want a correction or removal? Email <a href="mailto:{CONTACT_EMAIL}">{CONTACT_EMAIL}</a>.</p>'
            )
            ld = [{
                "@type": "ItemList",
                "name": f"Global VC Connect {label.lower()} {label_letter}",
                "numberOfItems": len(group),
                "itemListElement": [
                    {"@type": "ListItem", "position": k + 1, "name": i["name"], **({"url": i["website"]} if i.get("website") else {})}
                    for k, i in enumerate(group)
                ],
            }]
            site.page(
                _letter_path(kind, letter),
                f"Global VC Connect {label} {label_letter}",
                body,
                desc=f"Public Global VC Connect {noun} starting with {label_letter}, with website, LinkedIn, founders, and other contact details the public pages showed.",
                ld=ld,
                crumbs_ld=crumbs,
                lastmod=updated,
            )
