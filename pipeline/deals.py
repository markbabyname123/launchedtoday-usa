"""Fetch recent US merger and acquisition filings from SEC EDGAR.

Uses the public full-text search index and filing archives. Summaries are
copied from the filing text only; no figures or party names are invented.
Follows SEC fair-access rules via the shared User-Agent and rate limiter.
"""
from __future__ import annotations

import json
import os
import re
import sys
from datetime import timedelta
from html import unescape
from urllib.parse import urlencode

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import DATA, USER_AGENT, http_get, now_et, save_json, slugify  # noqa: E402

LOOKBACK_DAYS = int(os.environ.get("DEAL_LOOKBACK_DAYS", "14"))
OUT_PATH = os.path.join(DATA, "deals", "latest.json")
EFTS = "https://efts.sec.gov/LATEST/search-index"
ARCH = "https://www.sec.gov/Archives/edgar/data"

# Queries are intentionally specific so we do not download every 8-K.
QUERIES = [
    {"forms": "8-K", "q": '"Item 2.01"', "kind": "acquired"},
    {"forms": "8-K", "q": '"Completion of Acquisition or Disposition of Assets"', "kind": "acquired"},
    {"forms": "SC TO-T", "q": "", "kind": "acquired"},
    {"forms": "SC TO-T/A", "q": "", "kind": "acquired"},
    {"forms": "425", "q": "", "kind": "merged"},
    {"forms": "S-4", "q": "", "kind": "merged"},
    {"forms": "S-4/A", "q": "", "kind": "merged"},
    {"forms": "DEFM14A", "q": "", "kind": "merged"},
    {"forms": "8-K", "q": '"agreement and plan of merger"', "kind": "merged"},
    {"forms": "8-K", "q": '"merger agreement"', "kind": "merged"},
]

TARGET_PATTERNS = [
    re.compile(r"(?:agreement and plan of merger|merger agreement)\s+(?:with|between|among)\s+(.{3,120}?)(?:\s+and\s+|\.|,)", re.I),
    re.compile(r"(?:to acquire|will acquire|has acquired|acquired)\s+(.{3,120}?)(?:\s*\(|\.|,|;)", re.I),
    re.compile(r"(?:merger with|combine with|combination with)\s+(.{3,120}?)(?:\s*\(|\.|,|;)", re.I),
    re.compile(r"(?:tender offer (?:for|to purchase)\s+(?:all )?(?:the )?(?:outstanding )?(?:shares of )?)\s*(.{3,120}?)(?:\s*\(|\.|,|;)", re.I),
]
JUNK_TARGET = re.compile(
    r"\b(item\s+\d|the company|the registrant|certain|substantially all|the outstanding|a majority)\b",
    re.I,
)
SENTENCE = re.compile(r"([A-Z][^.!?]{40,400}[.!?])")


def _norm_space(s: str) -> str:
    return re.sub(r"\s+", " ", unescape(s or "")).strip()


COMPANY_NAME = re.compile(
    r"\b(inc|l\.?l\.?c|corp|corporation|ltd|limited|company|co\.?|l\.?p\.?|trust|plc|partners|holdings|group|ab|ag|sa|nv)\b",
    re.I,
)


def _clean_party(s: str) -> str:
    s = _norm_space(s)
    s = re.sub(r"^(the|a|an)\s+", "", s, flags=re.I)
    s = re.sub(
        r"^(all of the (issued and outstanding )?(common )?shares of)\s+",
        "",
        s,
        flags=re.I,
    )
    s = re.sub(r"^.*?\b(\d+%\s+)?equity interest in\s+", "", s, flags=re.I)
    s = re.sub(r"[\s,;:]+$", "", s)
    if len(s) < 3 or len(s) > 140 or JUNK_TARGET.search(s):
        return ""
    if re.search(r"\breal property\b|\blocated at\b|\bsecretary of state\b|\bmerger sub\b|\bproperty totaling\b", s, re.I):
        return ""
    if re.search(r"\b\d{1,6}\s+\S+\s+(street|st\.|avenue|ave\.|road|rd\.|boulevard|blvd|drive|dr\.|lane|ln\.)\b", s, re.I):
        return ""
    if s.lower() in {"inc", "llc", "corp", "corporation", "company", "ltd"}:
        return ""
    return s


def _party_ok(s: str) -> bool:
    return bool(s and COMPANY_NAME.search(s) and not re.search(r"\b(property|acre|assets of|located)\b", s, re.I))


def _strip_tags(html: str) -> str:
    text = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", html)
    text = re.sub(r"(?is)<br\s*/?>", "\n", text)
    text = re.sub(r"(?is)</p>", "\n", text)
    text = re.sub(r"(?is)<[^>]+>", " ", text)
    text = unescape(text)
    return re.sub(r"[ \t]+", " ", text)


def efts_search(forms: str, q: str, start: str, end: str, limit: int = 200):
    hits = []
    offset = 0
    page_size = 100
    while offset < limit:
        params = {
            "dateRange": "custom",
            "startdt": start,
            "enddt": end,
            "forms": forms,
            "from": str(offset),
            "size": str(min(page_size, limit - offset)),
        }
        if q:
            params["q"] = q
        url = EFTS + "?" + urlencode(params)
        status, body = http_get(url, min_interval=0.2, timeout=60,
                                headers={"Accept": "application/json", "User-Agent": USER_AGENT})
        if status != 200 or not body:
            print(f"  efts HTTP {status} forms={forms} q={q!r} from={offset}")
            break
        try:
            data = json.loads(body.decode("utf-8"))
        except json.JSONDecodeError:
            print("  efts non-JSON")
            break
        inner = (((data.get("hits") or {}).get("hits")) if isinstance(data, dict) else None) or []
        if not inner:
            break
        for h in inner:
            src = h.get("_source") or {}
            hits.append(src)
        if len(inner) < page_size:
            break
        offset += page_size
    return hits


def _accession(src) -> str:
    return str(src.get("adsh") or src.get("accession-number") or src.get("accession_number") or "").strip()


def _cik(src) -> str:
    ciks = src.get("ciks") or src.get("cik") or []
    if isinstance(ciks, list) and ciks:
        return str(ciks[0]).lstrip("0") or str(ciks[0])
    if isinstance(ciks, str) and ciks:
        return ciks.lstrip("0") or ciks
    return ""


def _filer(src) -> str:
    names = src.get("display_names") or src.get("display_name") or []
    if isinstance(names, str):
        names = [names]
    if not names:
        names = src.get("entity_names") or []
    raw = names[0] if names else ""
    # efts often uses "NAME (CIK 0000123456) (Filer)"
    raw = re.sub(r"\s*\(CIK[^)]+\)", "", raw)
    raw = re.sub(r"\s*\((?:Filer|Filed|Reporting).*?\)\s*$", "", raw, flags=re.I)
    return _norm_space(raw)


def _form(src) -> str:
    return str(src.get("form") or src.get("form_type") or src.get("forms") or "").strip()


def _filed(src) -> str:
    d = str(src.get("file_date") or src.get("period_ending") or src.get("fileDate") or "")[:10]
    return d if re.fullmatch(r"\d{4}-\d{2}-\d{2}", d) else ""


def filing_urls(cik: str, accession: str):
    acc = accession.replace("-", "")
    cik_i = str(int(cik)) if cik.isdigit() else cik
    index = f"{ARCH}/{cik_i}/{acc}/{accession}-index.htm"
    txt = f"{ARCH}/{cik_i}/{acc}/{accession}.txt"
    landing = f"{ARCH}/{cik_i}/{acc}/"
    return index, txt, landing


def fetch_filing_text(cik: str, accession: str, max_bytes: int = 200_000) -> str:
    _index, txt, _landing = filing_urls(cik, accession)
    status, body = http_get(txt, min_interval=0.15, timeout=60)
    if status != 200 or not body:
        return ""
    chunk = body[:max_bytes].decode("utf-8", errors="replace")
    if "<html" in chunk[:500].lower() or "<DOCUMENT>" in chunk:
        return _strip_tags(chunk)
    return chunk


def extract_target(text: str, filer: str) -> str:
    window = text[:8000]
    for rx in TARGET_PATTERNS:
        m = rx.search(window)
        if not m:
            continue
        name = _clean_party(m.group(1))
        if not name:
            continue
        if filer and name.lower() in filer.lower():
            continue
        if filer and filer.lower() in name.lower() and len(name) - len(filer) < 8:
            continue
        return name
    return ""


def extract_summary(text: str, form: str, filer: str, filed: str) -> str:
    window = text[:12000]
    # Prefer a sentence near merger/acquisition language.
    ranked = []
    for m in SENTENCE.finditer(window):
        s = _norm_space(m.group(1))
        if len(s) < 50:
            continue
        key = s.lower()
        score = 0
        for w in ("merger", "acquire", "acquired", "acquisition", "tender offer", "combination"):
            if w in key:
                score += 2
        if "item 2.01" in key or "item 1.01" in key:
            score += 1
        if score:
            ranked.append((score, s))
    if ranked:
        ranked.sort(key=lambda x: -x[0])
        # Keep at most two sentences, only from the filing.
        out = ranked[0][1]
        if len(ranked) > 1 and ranked[1][0] >= 2 and ranked[1][1] not in out:
            out = out + " " + ranked[1][1]
        return out[:600]
    return (
        f"{filer or 'The filer'} filed an SEC {form or 'form'} on {filed or 'the filing date'}. "
        "The short description below is limited to what the filing itself states. "
        "Open the official filing for the complete record."
    )


def build_deal(src, kind: str, text: str):
    accession = _accession(src)
    cik = _cik(src)
    filer = _filer(src)
    form = _form(src)
    filed = _filed(src)
    if not accession or not cik or not filed:
        return None
    target = extract_target(text, filer) if text else ""
    summary = extract_summary(text, form, filer, filed) if text else (
        f"{filer or 'The filer'} filed an SEC {form or 'form'} on {filed}. Open the official filing for the complete record."
    )
    index, _txt, _landing = filing_urls(cik, accession)
    if kind == "acquired":
        acquirer, other = filer, target
    else:
        acquirer, other = filer, target
    slug_bits = [slugify(acquirer or "filer"), slugify(other or accession[-6:]), filed.replace("-", "")]
    slug = "-".join(b for b in slug_bits if b)[:120]
    has_parties = bool(acquirer and other)
    return {
        "id": f"{cik}-{accession}",
        "kind": kind,
        "acquirer": acquirer,
        "target": other,
        "filer": filer,
        "form": form,
        "filed": filed,
        "cik": cik,
        "accession": accession,
        "filing_url": index,
        "summary": summary,
        "slug": slug,
        "has_parties": bool(acquirer and _party_ok(other)),
        "source": "SEC EDGAR",
    }


def fetch_deals(lookback: int = LOOKBACK_DAYS):
    today = now_et().date()
    start = (today - timedelta(days=lookback)).isoformat()
    end = today.isoformat()
    print(f"SEC deals {start} .. {end}")
    seen = {}
    # Later queries should not overwrite a completed-acquisition tag with a weaker one.
    kind_rank = {"acquired": 2, "merged": 1}
    hits_by_id = {}
    preferred_kind = {}
    for q in QUERIES:
        print(f"  search forms={q['forms']} q={q['q']!r}")
        hits = efts_search(q["forms"], q["q"], start, end)
        print(f"    {len(hits)} hits")
        for src in hits:
            acc = _accession(src)
            cik = _cik(src)
            if not acc or not cik:
                continue
            key = f"{cik}-{acc}"
            prev = preferred_kind.get(key)
            if prev and kind_rank[prev] >= kind_rank[q["kind"]]:
                continue
            preferred_kind[key] = q["kind"]
            hits_by_id[key] = src

    deals = []
    for key, src in hits_by_id.items():
        kind = preferred_kind[key]
        text = fetch_filing_text(_cik(src), _accession(src))
        rec = build_deal(src, kind, text)
        if not rec:
            continue
        deals.append(rec)

    deals.sort(key=lambda d: (d["filed"], d["form"], d["id"]), reverse=True)
    payload = {
        "generated_at": now_et().isoformat(),
        "lookback_days": lookback,
        "since": start,
        "until": end,
        "source": "SEC EDGAR full-text search and filing archives",
        "source_page": "https://www.sec.gov/search-filings",
        "count": len(deals),
        "merged": sum(1 for d in deals if d["kind"] == "merged"),
        "acquired": sum(1 for d in deals if d["kind"] == "acquired"),
        "records": deals,
    }
    save_json(OUT_PATH, payload)
    print(f"Wrote {payload['count']} deals ({payload['merged']} merged, {payload['acquired']} acquired)")
    return payload


def load_deals():
    if not os.path.isfile(OUT_PATH):
        return {"records": [], "merged": 0, "acquired": 0, "count": 0}
    with open(OUT_PATH, encoding="utf-8") as f:
        return json.load(f)


def main():
    fetch_deals()


if __name__ == "__main__":
    main()
